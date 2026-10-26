// Package server holds the app's HTTP handlers.
package server

import (
	"encoding/json"
	"io/fs"
	"net/http"
	"path"
	"strings"
)

// New returns the app's handler: health endpoints, the API under /api/, and the web
// UI from static (nil for a backend-only app).
func New(cfg Config, static fs.FS) http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /healthz", func(w http.ResponseWriter, _ *http.Request) {
		_, _ = w.Write([]byte("ok"))
	})
	mux.HandleFunc("GET /readyz", func(w http.ResponseWriter, _ *http.Request) {
		// Check dependencies (database, ...) here and answer 503 while one is down.
		_, _ = w.Write([]byte("ok"))
	})
	mux.HandleFunc("GET /api/info", func(w http.ResponseWriter, r *http.Request) {
		writeJSON(w, map[string]any{
			"base_url":  cfg.BaseURL,
			"https":     IsHTTPS(r, cfg.TrustedProxies),
			"client_ip": ClientIP(r, cfg.TrustedProxies).String(),
		})
	})
	if static != nil {
		mux.Handle("/", spa(static))
	}
	return mux
}

// spa serves the built UI; unknown paths get index.html so client-side routes work.
func spa(static fs.FS) http.Handler {
	files := http.FileServerFS(static)
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		name := strings.TrimPrefix(path.Clean(r.URL.Path), "/")
		if name == "" {
			name = "."
		}
		if _, err := fs.Stat(static, name); err != nil {
			r = r.Clone(r.Context())
			r.URL.Path = "/"
		}
		files.ServeHTTP(w, r)
	})
}

func writeJSON(w http.ResponseWriter, v any) {
	w.Header().Set("Content-Type", "application/json")
	_ = json.NewEncoder(w).Encode(v)
}
