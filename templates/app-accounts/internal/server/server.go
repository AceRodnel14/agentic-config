// Package server holds the app's HTTP handlers.
package server

import (
	"context"
	"io/fs"
	"log/slog"
	"net/http"
	"path"
	"strings"
	"sync/atomic"
	"time"

	"example.com/app/internal/store"
)

const (
	sessionCookie = "app_session"
	sessionTTL    = 14 * 24 * time.Hour
)

// extensions let optional overlays (e.g. app-backup-all) add routes. An overlay
// appends one from its own init(); it runs once per New, before the catch-all
// /api/ route, and may register limiters with AddSweeper.
var extensions []func(*Server, *http.ServeMux)

// Server is the HTTP handler. The database may attach after start: until then
// /healthz works, /readyz is 503 and database-backed routes answer 503.
type Server struct {
	cfg   Config
	store atomic.Pointer[store.Store]

	limiter *limiter // failed password / master-key attempts
	kdf     sem      // concurrent Argon2 work (memory)

	sweepers []func() // expire old limiter entries hourly
	handler  http.Handler
}

// AddSweeper registers a function ReapSessions calls hourly (limiter.sweep).
func (s *Server) AddSweeper(f func()) { s.sweepers = append(s.sweepers, f) }

// New returns the app's handler; static is the web UI (nil for API only).
func New(cfg Config, static fs.FS) *Server {
	s := &Server{
		cfg:     cfg,
		limiter: newLimiter(maxFails, failWindow),
		kdf:     make(sem, 2),
	}
	s.AddSweeper(s.limiter.sweep)
	s.handler = securityHeaders(sameOrigin(cfg.BaseURL, limitBody(s.routes(static))))
	return s
}

// ServeHTTP implements http.Handler.
func (s *Server) ServeHTTP(w http.ResponseWriter, r *http.Request) { s.handler.ServeHTTP(w, r) }

// SetStore attaches the database once it is ready.
func (s *Server) SetStore(st *store.Store) { s.store.Store(st) }

// ReapSessions deletes expired sessions hourly until ctx ends.
func (s *Server) ReapSessions(ctx context.Context) {
	t := time.NewTicker(time.Hour)
	defer t.Stop()
	for {
		select {
		case <-ctx.Done():
			return
		case <-t.C:
			for _, sweep := range s.sweepers {
				sweep()
			}
			if st := s.store.Load(); st != nil {
				if err := st.ReapSessions(ctx); err != nil && ctx.Err() == nil {
					slog.Error("reap sessions", "err", err)
				}
			}
		}
	}
}

func (s *Server) routes(static fs.FS) http.Handler {
	mux := http.NewServeMux()
	// route registers a "METHOD /path" handler and records the path's methods so a wrong
	// method gets a JSON 405 with Allow (ServeMux only does that when no pattern matches the
	// path, and the /api/ 404 below always matches). Extensions get the plain mux: routes
	// they register with a method need their own 405; method-less ones handle every method.
	allowed := map[string][]string{}
	route := func(pattern string, h http.HandlerFunc) {
		method, path, _ := strings.Cut(pattern, " ")
		if method == http.MethodGet {
			method = "GET, HEAD"
		}
		allowed[path] = append(allowed[path], method)
		mux.HandleFunc(pattern, h)
	}
	route("GET /healthz", func(w http.ResponseWriter, _ *http.Request) { _, _ = w.Write([]byte("ok")) })
	route("GET /readyz", s.handleReady)
	route("GET /api/info", func(w http.ResponseWriter, _ *http.Request) {
		writeJSON(w, http.StatusOK, map[string]string{"base_url": s.cfg.BaseURL})
	})

	route("GET /api/state", s.open(s.handleState))
	route("POST /api/setup", s.open(s.handleSetup))
	route("POST /api/register", s.open(s.handleRegister))
	route("POST /api/login", s.open(s.handleLogin))
	route("POST /api/logout", s.open(s.handleLogout))

	route("POST /api/account/password", s.user(s.handleChangePassword))
	route("PUT /api/account/theme", s.user(s.handleTheme))

	route("GET /api/admin/users", s.admin(s.handleAdminUsers))
	route("POST /api/admin/users/{id}/password", s.admin(s.handleAdminReset))

	for _, ext := range extensions {
		ext(s, mux)
	}

	for path, methods := range allowed {
		allow := strings.Join(methods, ", ")
		mux.HandleFunc(path, func(w http.ResponseWriter, _ *http.Request) {
			w.Header().Set("Allow", allow)
			writeError(w, http.StatusMethodNotAllowed, "Method not allowed.")
		})
	}
	mux.HandleFunc("/api/", func(w http.ResponseWriter, _ *http.Request) { writeError(w, http.StatusNotFound, "Not found.") })
	if static != nil {
		mux.Handle("/", spa(static))
	}
	return mux
}

func (s *Server) handleReady(w http.ResponseWriter, r *http.Request) {
	st := s.store.Load()
	if st == nil {
		http.Error(w, "database not connected", http.StatusServiceUnavailable)
		return
	}
	ctx, cancel := context.WithTimeout(r.Context(), 2*time.Second)
	defer cancel()
	if err := st.Ping(ctx); err != nil {
		http.Error(w, "database unavailable", http.StatusServiceUnavailable)
		return
	}
	_, _ = w.Write([]byte("ok"))
}

// handler types: open routes need only the database, user routes a session.
type (
	openHandler func(http.ResponseWriter, *http.Request, *store.Store)
	userHandler func(http.ResponseWriter, *http.Request, *store.Store, *Session)
)

func (s *Server) open(h openHandler) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		st := s.store.Load()
		if st == nil {
			writeError(w, http.StatusServiceUnavailable, "Database not available yet. Try again shortly.")
			return
		}
		h(w, r, st)
	}
}

func (s *Server) user(h userHandler) http.HandlerFunc {
	return s.open(func(w http.ResponseWriter, r *http.Request, st *store.Store) {
		sess, err := s.currentSession(r, st)
		if err != nil {
			serverError(w, r, err)
			return
		}
		if sess == nil {
			s.clearCookie(w)
			writeError(w, http.StatusUnauthorized, "Your session has expired. Please log in again.")
			return
		}
		h(w, r, st, sess)
	})
}

func (s *Server) admin(h userHandler) http.HandlerFunc {
	return s.user(func(w http.ResponseWriter, r *http.Request, st *store.Store, sess *Session) {
		if !sess.IsAdmin {
			writeError(w, http.StatusForbidden, "Admins only.")
			return
		}
		h(w, r, st, sess)
	})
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
