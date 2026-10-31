// Command app serves the HTTP API, and the embedded web UI when built from the
// app-web template. Plain HTTP only: a reverse proxy terminates TLS.
package main

import (
	"cmp"
	"context"
	"errors"
	"fmt"
	"io/fs"
	"log/slog"
	"net/http"
	"os"
	"os/signal"
	"slices"
	"strings"
	"syscall"
	"time"

	"example.com/app/internal/server"
	"example.com/app/internal/store"
)

// static is the embedded web UI; nil for a backend-only build (web.go sets it).
var static fs.FS

// commands are the sub-commands (`app <name> [args]`) run instead of the server;
// reset.go registers reset-password. They return the exit code.
var commands = map[string]func(args []string) int{}

func main() {
	if len(os.Args) > 1 {
		if os.Args[1] == "healthcheck" {
			os.Exit(healthcheck())
		}
		if cmd, ok := commands[os.Args[1]]; ok {
			os.Exit(cmd(os.Args[2:]))
		}
		usage()
		os.Exit(2)
	}
	if err := run(); err != nil {
		slog.Error("exit", "err", err)
		os.Exit(1)
	}
}

// usage lists the sub-commands; with no arguments the app runs the server.
func usage() {
	names := []string{"healthcheck"}
	for name := range commands {
		names = append(names, name)
	}
	slices.Sort(names)
	fmt.Fprintf(os.Stderr, "usage: app [%s]   (no arguments starts the server)\n", strings.Join(names, "|"))
}

func run() error {
	cfg, err := server.LoadConfig(os.Getenv)
	if err != nil {
		return err
	}
	slog.SetDefault(slog.New(slog.NewJSONHandler(os.Stdout, &slog.HandlerOptions{Level: cfg.LogLevel})))

	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()

	app := server.New(cfg, static)
	srv := &http.Server{Addr: ":" + cfg.Port, Handler: app, ReadHeaderTimeout: 10 * time.Second}

	errc := make(chan error, 1)
	go func() {
		slog.Info("listening", "addr", srv.Addr, "base_url", cfg.BaseURL)
		errc <- srv.ListenAndServe()
	}()

	// The server is up before the database: /healthz answers while we retry.
	dbDone := make(chan *store.Store, 1)
	go func() { dbDone <- connect(ctx, cfg.DatabaseURL, app) }()

	select {
	case err := <-errc:
		return err
	case <-ctx.Done():
	}

	shutdown, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()
	if err := srv.Shutdown(shutdown); err != nil {
		return err
	}
	if err := <-errc; !errors.Is(err, http.ErrServerClosed) {
		return err
	}
	if st := <-dbDone; st != nil { // jobs stop with ctx; wait for the pool owner
		st.Close()
	}
	return nil
}

// connect retries the database with backoff, then attaches it to the server
// and starts the background jobs. It returns the store (nil if ctx ended first)
// after ctx is cancelled.
func connect(ctx context.Context, url string, app *server.Server) *store.Store {
	wait := time.Second
	for {
		var st *store.Store
		err := errors.New("DATABASE_URL is not set")
		if url != "" {
			octx, cancel := context.WithTimeout(ctx, 10*time.Second)
			st, err = store.Open(octx, url)
			cancel()
		}
		if err == nil {
			slog.Info("database ready")
			app.SetStore(st)
			go app.ReapSessions(ctx)
			// An app starts its own background jobs here (they stop with ctx).
			<-ctx.Done()
			return st
		}
		slog.Warn("database not ready", "err", err, "retry_in", wait.String())
		select {
		case <-ctx.Done():
			return nil
		case <-time.After(wait):
		}
		wait = min(wait*2, 30*time.Second)
	}
}

// healthcheck backs the image's HEALTHCHECK.
func healthcheck() int {
	client := http.Client{Timeout: 2 * time.Second}
	resp, err := client.Get("http://127.0.0.1:" + cmp.Or(os.Getenv("PORT"), "8080") + "/healthz")
	if err != nil {
		return 1
	}
	_ = resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		return 1
	}
	return 0
}
