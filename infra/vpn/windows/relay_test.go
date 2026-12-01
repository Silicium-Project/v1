package main

import (
	"context"
	"encoding/binary"
	"errors"
	"io"
	"net"
	"testing"
	"time"
)

func TestLoopbackValidation(t *testing.T) {
	for _, addr := range []string{"127.0.0.54:53", "127.0.0.1:1054", "[::1]:1054"} {
		if err := validateLoopbackAddress(addr); err != nil {
			t.Errorf("validateLoopbackAddress(%q): %v", addr, err)
		}
	}
	for _, addr := range []string{"0.0.0.0:53", "10.77.0.1:53", "localhost:53", "127.0.0.54:0", "127.0.0.54:65536"} {
		if err := validateLoopbackAddress(addr); err == nil {
			t.Errorf("validateLoopbackAddress(%q) unexpectedly succeeded", addr)
		}
	}
	got, err := listenAddress(1054)
	if err != nil || got != "127.0.0.54:1054" {
		t.Fatalf("listenAddress(1054) = %q, %v", got, err)
	}
}

func TestUDPRequestUsesTCPUpstreamAndRelaysBytes(t *testing.T) {
	upstream, closeUpstream := startTCPUpstream(t, func(conn *net.TCPConn) {
		query, err := readDNSFrame(conn)
		if err != nil {
			t.Errorf("read upstream query: %v", err)
			return
		}
		if !bytesEqual(query, testQuery(0x1234)) {
			t.Errorf("upstream query bytes = %v", query)
		}
		if err := writeDNSFrame(conn, testAnswer(0x1234)); err != nil {
			t.Errorf("write upstream answer: %v", err)
		}
	})
	defer closeUpstream()

	proxy, err := net.ListenUDP("udp", &net.UDPAddr{IP: net.IPv4(127, 0, 0, 1)})
	if err != nil {
		t.Fatal(err)
	}
	defer proxy.Close()
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	r := newRelay(upstream, time.Second, 4)
	serveDone := make(chan error, 1)
	go func() { serveDone <- r.serveUDP(ctx, proxy) }()

	client, err := net.DialUDP("udp", nil, proxy.LocalAddr().(*net.UDPAddr))
	if err != nil {
		t.Fatal(err)
	}
	defer client.Close()
	if _, err := client.Write(testQuery(0x1234)); err != nil {
		t.Fatal(err)
	}
	_ = client.SetReadDeadline(time.Now().Add(2 * time.Second))
	buf := make([]byte, 1024)
	n, err := client.Read(buf)
	if err != nil {
		t.Fatalf("read UDP relay reply: %v", err)
	}
	if !bytesEqual(buf[:n], testAnswer(0x1234)) {
		t.Fatalf("UDP relay reply bytes = %v", buf[:n])
	}
	cancel()
	_ = proxy.Close()
	select {
	case err := <-serveDone:
		if err != nil {
			t.Fatalf("UDP relay returned: %v", err)
		}
	case <-time.After(time.Second):
		t.Fatal("UDP relay did not stop after close")
	}
}

func TestTCPClientSupportsMultipleQueriesAndCleanClose(t *testing.T) {
	upstream, closeUpstream := startTCPUpstream(t, func(conn *net.TCPConn) {
		query, err := readDNSFrame(conn)
		if err != nil {
			t.Errorf("read upstream query: %v", err)
			return
		}
		id := binary.BigEndian.Uint16(query[:2])
		if err := writeDNSFrame(conn, testAnswer(id)); err != nil {
			t.Errorf("write upstream answer: %v", err)
		}
	})
	defer closeUpstream()

	downstream, err := net.ListenTCP("tcp", &net.TCPAddr{IP: net.IPv4(127, 0, 0, 1)})
	if err != nil {
		t.Fatal(err)
	}
	defer downstream.Close()
	accepted := make(chan error, 1)
	go func() {
		conn, err := downstream.AcceptTCP()
		if err != nil {
			accepted <- err
			return
		}
		accepted <- newRelay(upstream, time.Second, 2).handleTCP(context.Background(), conn)
	}()

	client, err := net.DialTCP("tcp", nil, downstream.Addr().(*net.TCPAddr))
	if err != nil {
		t.Fatal(err)
	}
	for _, id := range []uint16{0x1101, 0x2202} {
		if err := writeDNSFrame(client, testQuery(id)); err != nil {
			t.Fatal(err)
		}
		answer, err := readDNSFrame(client)
		if err != nil {
			t.Fatalf("read downstream response %04x: %v", id, err)
		}
		if !bytesEqual(answer, testAnswer(id)) {
			t.Fatalf("response %04x bytes = %v", id, answer)
		}
	}
	_ = client.Close()
	select {
	case err := <-accepted:
		if err != nil {
			t.Fatalf("downstream handler returned after close: %v", err)
		}
	case <-time.After(time.Second):
		t.Fatal("downstream connection handler did not exit after client close")
	}
}

func TestTCPUpstreamDeadlineAndClose(t *testing.T) {
	t.Run("deadline", func(t *testing.T) {
		upstream, closeUpstream := startTCPUpstream(t, func(conn *net.TCPConn) {
			_, _ = readDNSFrame(conn)
			// Hold the connection open without producing a DNS reply.
			<-time.After(300 * time.Millisecond)
		})
		defer closeUpstream()
		r := newRelay(upstream, 100*time.Millisecond, 1)
		start := time.Now()
		_, err := r.exchangeTCP(context.Background(), testQuery(1))
		if err == nil {
			t.Fatal("exchange unexpectedly succeeded")
		}
		if time.Since(start) > time.Second {
			t.Fatalf("exchange exceeded finite deadline: %v", time.Since(start))
		}
	})

	t.Run("upstream closes", func(t *testing.T) {
		listener, err := net.ListenTCP("tcp", &net.TCPAddr{IP: net.IPv4(127, 0, 0, 1)})
		if err != nil {
			t.Fatal(err)
		}
		defer listener.Close()
		go func() {
			conn, err := listener.AcceptTCP()
			if err == nil {
				_ = conn.Close()
			}
		}()
		r := newRelay(listener.Addr().String(), time.Second, 1)
		if _, err := r.exchangeTCP(context.Background(), testQuery(2)); err == nil {
			t.Fatal("exchange succeeded after upstream closed")
		}
	})
}

func TestInflightLimit(t *testing.T) {
	r := newRelay("127.0.0.1:1", time.Second, 1)
	if !r.acquire() {
		t.Fatal("first request was rejected")
	}
	if r.acquire() {
		t.Fatal("request beyond the configured bound was accepted")
	}
	r.release()
	if !r.acquire() {
		t.Fatal("request was rejected after capacity was released")
	}
	r.release()
}

func startTCPUpstream(t *testing.T, handler func(*net.TCPConn)) (string, func()) {
	t.Helper()
	listener, err := net.ListenTCP("tcp", &net.TCPAddr{IP: net.IPv4(127, 0, 0, 1)})
	if err != nil {
		t.Fatal(err)
	}
	stop := make(chan struct{})
	go func() {
		for {
			conn, err := listener.AcceptTCP()
			if err != nil {
				return
			}
			go func() {
				defer conn.Close()
				handler(conn)
			}()
		}
	}()
	return listener.Addr().String(), func() {
		close(stop)
		_ = listener.Close()
		<-stop
	}
}

func testQuery(id uint16) []byte {
	return []byte{byte(id >> 8), byte(id), 0x01, 0x00, 0, 1, 0, 0, 0, 0, 0, 0, 0x07, 'e', 'x', 'a', 'm', 'p', 'l', 'e', 0, 0, 1, 0, 1}
}

func testAnswer(id uint16) []byte {
	return []byte{byte(id >> 8), byte(id), 0x81, 0x80, 0, 1, 0, 1, 0, 0, 0, 0, 0x07, 'e', 'x', 'a', 'm', 'p', 'l', 'e', 0, 0, 1, 0, 1, 0xc0, 0x0c, 0, 1, 0, 1, 0, 0, 0, 60, 0, 4, 10, 77, 0, 1}
}

func writeDNSFrame(w io.Writer, message []byte) error {
	var frame = make([]byte, 2+len(message))
	binary.BigEndian.PutUint16(frame[:2], uint16(len(message)))
	copy(frame[2:], message)
	return writeAll(w, frame)
}

func readDNSFrame(r io.Reader) ([]byte, error) {
	var header [2]byte
	if _, err := io.ReadFull(r, header[:]); err != nil {
		return nil, err
	}
	length := int(binary.BigEndian.Uint16(header[:]))
	if length < 12 {
		return nil, errors.New("short DNS frame")
	}
	message := make([]byte, length)
	_, err := io.ReadFull(r, message)
	return message, err
}

func bytesEqual(a, b []byte) bool {
	if len(a) != len(b) {
		return false
	}
	for i := range a {
		if a[i] != b[i] {
			return false
		}
	}
	return true
}
