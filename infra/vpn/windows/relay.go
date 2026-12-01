package main

import (
	"context"
	"encoding/binary"
	"errors"
	"fmt"
	"io"
	"net"
	"strconv"
	"time"
)

const (
	loopbackIP       = "127.0.0.54"
	upstreamTCP      = "10.77.0.1:8443"
	maxDNSMessage    = 65535
	maxUDPMessage    = 65507
	maxInflight      = 128
	defaultIOTimeout = 3 * time.Second
)

type relay struct {
	upstream string
	timeout  time.Duration
	inflight chan struct{}
}

func newRelay(upstream string, timeout time.Duration, limit int) *relay {
	return &relay{upstream: upstream, timeout: timeout, inflight: make(chan struct{}, limit)}
}

func (r *relay) acquire() bool {
	select {
	case r.inflight <- struct{}{}:
		return true
	default:
		return false
	}
}

func (r *relay) release() { <-r.inflight }

// listenAddress fixes the host to IPv4 loopback; only the port is selectable.
func listenAddress(port int) (string, error) {
	if port < 1 || port > 65535 {
		return "", fmt.Errorf("listen port must be between 1 and 65535")
	}
	addr := net.JoinHostPort(loopbackIP, strconv.Itoa(port))
	if err := validateLoopbackAddress(addr); err != nil {
		return "", err
	}
	return addr, nil
}

func validateLoopbackAddress(addr string) error {
	host, portText, err := net.SplitHostPort(addr)
	if err != nil {
		return fmt.Errorf("invalid listen address %q: %w", addr, err)
	}
	ip := net.ParseIP(host)
	if ip == nil || !ip.IsLoopback() {
		return fmt.Errorf("DNS relay may bind to loopback addresses only")
	}
	port, err := strconv.Atoi(portText)
	if err != nil || port < 1 || port > 65535 {
		return fmt.Errorf("listen port must be between 1 and 65535")
	}
	return nil
}

func (r *relay) serveUDP(ctx context.Context, conn *net.UDPConn) error {
	buf := make([]byte, maxDNSMessage)
	for {
		n, client, err := conn.ReadFromUDP(buf)
		if err != nil {
			if ctx.Err() != nil || errors.Is(err, net.ErrClosed) {
				return nil
			}
			return err
		}
		if n < 12 || !r.acquire() {
			continue
		}
		query := append([]byte(nil), buf[:n]...)
		clientCopy := &net.UDPAddr{IP: append(net.IP(nil), client.IP...), Port: client.Port, Zone: client.Zone}
		go func() {
			defer r.release()
			answer, err := r.exchangeTCP(ctx, query)
			if err != nil || len(answer) < 12 {
				return
			}
			if len(answer) > maxUDPMessage {
				answer = append([]byte(nil), answer[:maxUDPMessage]...)
				answer[2] |= 0x02 // DNS TC bit: the UDP reply was truncated.
			}
			_, _ = conn.WriteToUDP(answer, clientCopy)
		}()
	}
}

func (r *relay) serveTCP(ctx context.Context, listener *net.TCPListener) error {
	for {
		conn, err := listener.AcceptTCP()
		if err != nil {
			if ctx.Err() != nil || errors.Is(err, net.ErrClosed) {
				return nil
			}
			return err
		}
		if !r.acquire() {
			_ = conn.Close()
			continue
		}
		go func() {
			defer r.release()
			_ = r.handleTCP(ctx, conn)
		}()
	}
}

func (r *relay) handleTCP(ctx context.Context, conn *net.TCPConn) error {
	defer conn.Close()
	for {
		_ = conn.SetDeadline(time.Now().Add(r.timeout))
		var header [2]byte
		if _, err := io.ReadFull(conn, header[:]); err != nil {
			if errors.Is(err, io.EOF) || errors.Is(err, io.ErrUnexpectedEOF) || ctx.Err() != nil {
				return nil
			}
			return err
		}
		messageLen := int(binary.BigEndian.Uint16(header[:]))
		if messageLen < 12 {
			return fmt.Errorf("invalid DNS-over-TCP message length %d", messageLen)
		}
		query := make([]byte, messageLen)
		if _, err := io.ReadFull(conn, query); err != nil {
			return err
		}
		answer, err := r.exchangeTCP(ctx, query)
		if err != nil {
			return err
		}
		if len(answer) < 12 || len(answer) > maxDNSMessage {
			return fmt.Errorf("invalid upstream DNS response length %d", len(answer))
		}
		binary.BigEndian.PutUint16(header[:], uint16(len(answer)))
		_ = conn.SetDeadline(time.Now().Add(r.timeout))
		if err := writeAll(conn, header[:]); err != nil {
			return err
		}
		if err := writeAll(conn, answer); err != nil {
			return err
		}
	}
}

func (r *relay) exchangeTCP(ctx context.Context, query []byte) ([]byte, error) {
	if len(query) < 12 || len(query) > maxDNSMessage {
		return nil, fmt.Errorf("invalid DNS message length %d", len(query))
	}
	dialer := net.Dialer{Timeout: r.timeout}
	conn, err := dialer.DialContext(ctx, "tcp", r.upstream)
	if err != nil {
		return nil, fmt.Errorf("connect to private DNS upstream: %w", err)
	}
	defer conn.Close()
	if err := conn.SetDeadline(time.Now().Add(r.timeout)); err != nil {
		return nil, err
	}

	var header [2]byte
	binary.BigEndian.PutUint16(header[:], uint16(len(query)))
	if err := writeAll(conn, header[:]); err != nil {
		return nil, err
	}
	if err := writeAll(conn, query); err != nil {
		return nil, err
	}
	if _, err := io.ReadFull(conn, header[:]); err != nil {
		return nil, fmt.Errorf("read private DNS response header: %w", err)
	}
	answerLen := int(binary.BigEndian.Uint16(header[:]))
	if answerLen < 12 {
		return nil, fmt.Errorf("invalid upstream DNS response length %d", answerLen)
	}
	answer := make([]byte, answerLen)
	if _, err := io.ReadFull(conn, answer); err != nil {
		return nil, fmt.Errorf("read private DNS response: %w", err)
	}
	return answer, nil
}

func writeAll(w io.Writer, data []byte) error {
	for len(data) > 0 {
		n, err := w.Write(data)
		if err != nil {
			return err
		}
		if n == 0 {
			return io.ErrShortWrite
		}
		data = data[n:]
	}
	return nil
}

func run(ctx context.Context, listenAddr string, r *relay) error {
	if err := validateLoopbackAddress(listenAddr); err != nil {
		return err
	}
	udpAddr, err := net.ResolveUDPAddr("udp", listenAddr)
	if err != nil {
		return err
	}
	tcpAddr, err := net.ResolveTCPAddr("tcp", listenAddr)
	if err != nil {
		return err
	}
	udpConn, err := net.ListenUDP("udp", udpAddr)
	if err != nil {
		return err
	}
	defer udpConn.Close()
	tcpListener, err := net.ListenTCP("tcp", tcpAddr)
	if err != nil {
		return err
	}
	defer tcpListener.Close()

	errCh := make(chan error, 2)
	go func() { errCh <- r.serveUDP(ctx, udpConn) }()
	go func() { errCh <- r.serveTCP(ctx, tcpListener) }()
	select {
	case <-ctx.Done():
		return nil
	case err := <-errCh:
		return err
	}
}
