package main

import (
	"context"
	"flag"
	"fmt"
	"os"
	"os/signal"
	"time"
)

func main() {
	listen := flag.String("listen", "127.0.0.54:53", "loopback listen address (host:port)")
	timeout := flag.Duration("timeout", defaultIOTimeout, "finite upstream and client I/O timeout (100ms to 30s)")
	flag.Parse()
	if flag.NArg() != 0 {
		fatalf("unexpected positional arguments")
	}
	if err := validateLoopbackAddress(*listen); err != nil {
		fatalf("%v", err)
	}
	if *timeout < 100*time.Millisecond || *timeout > 30*time.Second {
		fatalf("timeout must be between 100ms and 30s")
	}

	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt)
	defer stop()
	if err := run(ctx, *listen, newRelay(upstreamTCP, *timeout, maxInflight)); err != nil {
		fatalf("DNS relay stopped: %v", err)
	}
}

func fatalf(format string, args ...any) {
	fmt.Fprintf(os.Stderr, format+"\n", args...)
	os.Exit(1)
}
