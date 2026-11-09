package server

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"testing/fstest"
)

func testConfig(t *testing.T, env map[string]string) Config {
	t.Helper()
	cfg, err := LoadConfig(func(k string) string { return env[k] })
	if err != nil {
		t.Fatal(err)
	}
	return cfg
}

func TestLoadConfig(t *testing.T) {
	cfg := testConfig(t, nil)
	if cfg.Port != "8080" || cfg.BaseURL != "http://localhost:8080" {
		t.Errorf("defaults: %+v", cfg)
	}
}

func TestHealth(t *testing.T) {
	h := New(testConfig(t, nil), nil)
	for _, p := range []string{"/healthz", "/readyz"} {
		rec := httptest.NewRecorder()
		h.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, p, nil))
		if rec.Code != http.StatusOK {
			t.Errorf("%s: %d", p, rec.Code)
		}
	}
}

func TestInfo(t *testing.T) {
	for name, tt := range map[string]struct {
		env  map[string]string
		want string
	}{
		"default": {nil, "http://localhost:8080"},
		"custom":  {map[string]string{"BASE_URL": "https://app.example.com"}, "https://app.example.com"},
	} {
		t.Run(name, func(t *testing.T) {
			rec := httptest.NewRecorder()
			New(testConfig(t, tt.env), nil).ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/api/info", nil))
			var got map[string]string
			if err := json.NewDecoder(rec.Body).Decode(&got); err != nil {
				t.Fatal(err)
			}
			if len(got) != 1 || got["base_url"] != tt.want {
				t.Errorf("got %v", got)
			}
		})
	}
}

func TestSPAFallback(t *testing.T) {
	static := fstest.MapFS{"index.html": {Data: []byte("<h1>app</h1>")}, "app.js": {Data: []byte("js")}}
	h := New(testConfig(t, nil), static)
	for path, want := range map[string]string{"/": "<h1>app</h1>", "/settings": "<h1>app</h1>", "/app.js": "js"} {
		rec := httptest.NewRecorder()
		h.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, path, nil))
		if rec.Code != http.StatusOK || rec.Body.String() != want {
			t.Errorf("%s: %d %q", path, rec.Code, rec.Body.String())
		}
	}
}

func TestAPIRoutesWithSPA(t *testing.T) {
	static := fstest.MapFS{"index.html": {Data: []byte("<h1>app</h1>")}}
	h := New(testConfig(t, nil), static)
	for _, tt := range []struct {
		method, path string
		code         int
	}{
		{http.MethodPost, "/api/info", http.StatusMethodNotAllowed},
		{http.MethodGet, "/api/nope", http.StatusNotFound},
		{http.MethodGet, "/api/info", http.StatusOK},
	} {
		rec := httptest.NewRecorder()
		h.ServeHTTP(rec, httptest.NewRequest(tt.method, tt.path, nil))
		if rec.Code != tt.code || strings.Contains(rec.Body.String(), "<h1>") {
			t.Errorf("%s %s: %d %q", tt.method, tt.path, rec.Code, rec.Body)
		}
	}
	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, httptest.NewRequest(http.MethodPost, "/api/info", nil))
	if got := rec.Header().Get("Allow"); got != "GET" {
		t.Errorf("Allow = %q", got)
	}
}
