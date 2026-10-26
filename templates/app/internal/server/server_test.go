package server

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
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
	if cfg.Port != "8080" || cfg.BaseURL != "http://localhost:8080" || len(cfg.TrustedProxies) != 0 {
		t.Errorf("defaults: %+v", cfg)
	}
	if _, err := LoadConfig(func(k string) string { return map[string]string{"TRUSTED_PROXIES": "nope"}[k] }); err == nil {
		t.Error("bad TRUSTED_PROXIES accepted")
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

func TestForwardedHeaders(t *testing.T) {
	h := New(testConfig(t, map[string]string{"TRUSTED_PROXIES": "10.0.0.0/8"}), nil)
	tests := []struct {
		name, remote string
		wantHTTPS    bool
		wantIP       string
	}{
		{"trusted proxy", "10.0.0.5:4000", true, "203.0.113.7"},
		{"untrusted caller", "198.51.100.9:4000", false, "198.51.100.9"},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			req := httptest.NewRequest(http.MethodGet, "/api/info", nil)
			req.RemoteAddr = tt.remote
			req.Header.Set("X-Forwarded-For", "203.0.113.7, 10.0.0.6")
			req.Header.Set("X-Forwarded-Proto", "https")
			rec := httptest.NewRecorder()
			h.ServeHTTP(rec, req)
			var got struct {
				HTTPS    bool   `json:"https"`
				ClientIP string `json:"client_ip"`
			}
			if err := json.NewDecoder(rec.Body).Decode(&got); err != nil {
				t.Fatal(err)
			}
			if got.HTTPS != tt.wantHTTPS || got.ClientIP != tt.wantIP {
				t.Errorf("got %+v", got)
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
