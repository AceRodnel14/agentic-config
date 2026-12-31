package server

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net"
	"net/http"
	"net/http/httptest"
	"strings"
	"syscall"
	"testing"
	"testing/fstest"
	"time"

	"example.com/app/internal/crypto"
	"example.com/app/internal/store"
	"example.com/app/internal/storetest"

	"github.com/jackc/pgx/v5/pgconn"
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
	if cfg.Port != "8080" || cfg.BaseURL != "http://localhost:8080" || cfg.SecureCookie() {
		t.Errorf("defaults: %+v", cfg)
	}
	if !testConfig(t, map[string]string{"BASE_URL": "https://app.example.com"}).SecureCookie() {
		t.Error("https base URL must set Secure cookies")
	}
}

func TestWithoutDatabase(t *testing.T) {
	h := New(testConfig(t, nil), nil)
	for path, want := range map[string]int{"/healthz": 200, "/readyz": 503, "/api/info": 200, "/api/state": 503, "/api/nope": 404} {
		rec := httptest.NewRecorder()
		h.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, path, nil))
		if rec.Code != want {
			t.Errorf("%s: %d, want %d", path, rec.Code, want)
		}
	}
	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/api/info", nil))
	if strings.TrimSpace(rec.Body.String()) != `{"base_url":"http://localhost:8080"}` {
		t.Errorf("info body %q", rec.Body)
	}
}

func TestHeadersAndSPA(t *testing.T) {
	static := fstest.MapFS{"index.html": {Data: []byte("<h1>app</h1>")}, "app.js": {Data: []byte("js")}}
	h := New(testConfig(t, nil), static)
	for path, want := range map[string]string{"/": "<h1>app</h1>", "/settings": "<h1>app</h1>", "/app.js": "js"} {
		rec := httptest.NewRecorder()
		h.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, path, nil))
		if rec.Code != 200 || rec.Body.String() != want {
			t.Errorf("%s: %d %q", path, rec.Code, rec.Body.String())
		}
		hd := rec.Header()
		if hd.Get("Content-Security-Policy") != "default-src 'self'; img-src 'self' data:; style-src 'self'; frame-ancestors 'none'" ||
			hd.Get("X-Content-Type-Options") != "nosniff" || hd.Get("Referrer-Policy") != "no-referrer" || hd.Get("Access-Control-Allow-Origin") != "" {
			t.Errorf("%s headers: %v", path, hd)
		}
	}
	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/api/missing", nil))
	if rec.Code != 404 || !strings.Contains(rec.Body.String(), `"error"`) {
		t.Errorf("unknown api: %d %s", rec.Code, rec.Body)
	}
}

// --- integration harness (needs TEST_DATABASE_URL) ---

type env struct {
	t   *testing.T
	srv *Server
	st  *store.Store
	hs  *httptest.Server
}

func newEnv(t *testing.T) *env {
	t.Helper()
	st := storetest.New(t)
	srv := New(testConfig(t, nil), nil)
	srv.SetStore(st)
	e := &env{t: t, srv: srv, st: st}
	e.hs = httptest.NewServer(srv)
	t.Cleanup(e.hs.Close)
	return e
}

// client is a cookie-keeping API client.
type client struct {
	e      *env
	cookie *http.Cookie
}

func (e *env) client() *client { return &client{e: e} }

func (c *client) do(method, path string, body any) (int, []byte, http.Header) {
	c.e.t.Helper()
	var rd io.Reader
	if body != nil {
		b, _ := json.Marshal(body)
		rd = bytes.NewReader(b)
	}
	req, _ := http.NewRequest(method, c.e.hs.URL+path, rd)
	if body != nil {
		req.Header.Set("Content-Type", "application/json")
	}
	if c.cookie != nil {
		req.AddCookie(c.cookie)
	}
	resp, err := http.DefaultClient.Do(req)
	if err != nil {
		c.e.t.Fatal(err)
	}
	defer func() { _ = resp.Body.Close() }()
	for _, ck := range resp.Cookies() {
		if ck.Name == sessionCookie {
			if ck.MaxAge < 0 {
				c.cookie = nil
			} else {
				c.cookie = ck
			}
		}
	}
	b, _ := io.ReadAll(resp.Body)
	return resp.StatusCode, b, resp.Header
}

func (c *client) expect(want int, method, path string, body any) map[string]any {
	c.e.t.Helper()
	code, b, _ := c.do(method, path, body)
	if code != want {
		c.e.t.Fatalf("%s %s: %d (want %d): %s", method, path, code, want, b)
	}
	var m map[string]any
	_ = json.Unmarshal(b, &m)
	return m
}

func (c *client) list(path string) []map[string]any {
	c.e.t.Helper()
	code, b, _ := c.do("GET", path, nil)
	if code != 200 {
		c.e.t.Fatalf("GET %s: %d %s", path, code, b)
	}
	var out []map[string]any
	_ = json.Unmarshal(b, &out)
	return out
}

// setup runs first-run setup and returns the master key.
func (e *env) setup(adminPass string) string {
	e.t.Helper()
	m := e.client().expect(201, "POST", "/api/setup", map[string]string{"password": adminPass, "confirm": adminPass})
	return m["masterKey"].(string)
}

func (e *env) register(name, pass string) *client {
	e.t.Helper()
	c := e.client()
	c.expect(201, "POST", "/api/register", map[string]string{"username": name, "password": pass, "confirm": pass})
	return c
}

func (e *env) login(name, pass string) *client {
	e.t.Helper()
	c := e.client()
	c.expect(200, "POST", "/api/login", map[string]string{"username": name, "password": pass})
	return c
}

// signedIn reports whether the client's session is valid.
func (c *client) signedIn() bool {
	c.e.t.Helper()
	return c.expect(200, "GET", "/api/state", nil)["user"] != nil
}

// dek unwraps the user's data key with the password (what a login does).
func (e *env) dek(name, pass string) []byte {
	e.t.Helper()
	u, err := e.st.UserByName(context.Background(), name)
	if err != nil {
		e.t.Fatal(err)
	}
	dek, err := crypto.UnwrapDEK(u.Username, pass, u.KEKSalt, u.WrappedDEK)
	if err != nil {
		e.t.Fatal(err)
	}
	return dek
}

func TestSetupRegisterLogin(t *testing.T) {
	e := newEnv(t)
	anon := e.client()
	if m := anon.expect(200, "GET", "/api/state", nil); m["setupDone"] != false || m["user"] != nil {
		t.Errorf("fresh state %v", m)
	}
	anon.expect(409, "POST", "/api/register", map[string]string{"username": "alice", "password": "password1", "confirm": "password1"})
	anon.expect(400, "POST", "/api/setup", map[string]string{"password": "short", "confirm": "short"})
	anon.expect(400, "POST", "/api/setup", map[string]string{"password": "password1", "confirm": "password2"})

	mk := e.setup("adminpass1")
	if len(mk) != 20 {
		t.Errorf("master key %q", mk)
	}
	anon.expect(409, "POST", "/api/setup", map[string]string{"password": "adminpass1", "confirm": "adminpass1"})
	if m := anon.expect(200, "GET", "/api/state", nil); m["setupDone"] != true || m["user"] != nil {
		t.Errorf("state after setup (no session expected) %v", m)
	}

	alice := e.register("Alice", "password1")
	m := alice.expect(200, "GET", "/api/state", nil)
	u := m["user"].(map[string]any)
	if u["username"] != "Alice" || u["isAdmin"] != false || u["theme"].(map[string]any)["mode"] != "default" {
		t.Errorf("state user %v", u)
	}
	for _, bad := range []string{"ab", "has space", "a/b", strings.Repeat("x", 33), "admin", "ALICE", "alice"} {
		code, _, _ := e.client().do("POST", "/api/register", map[string]string{"username": bad, "password": "password1", "confirm": "password1"})
		if code != 400 && code != 409 {
			t.Errorf("username %q: %d", bad, code)
		}
	}
	e.client().expect(401, "POST", "/api/login", map[string]string{"username": "alice", "password": "nope-nope"})
	e.client().expect(401, "POST", "/api/login", map[string]string{"username": "ghost", "password": "nope-nope"})
	a2 := e.login("ALICE", "password1")
	a2.expect(204, "POST", "/api/logout", nil)
	if a2.signedIn() || !alice.signedIn() { // logout ends only its own session
		t.Error("logout scope")
	}
}

func TestCookieAttributes(t *testing.T) {
	e := newEnv(t)
	e.setup("adminpass1")
	c := e.register("bob", "password1")
	if !c.cookie.HttpOnly || c.cookie.SameSite != http.SameSiteLaxMode || c.cookie.Path != "/" || c.cookie.Secure {
		t.Errorf("cookie %+v", c.cookie)
	}
	if d := time.Until(c.cookie.Expires); d < 14*24*time.Hour-time.Hour || d > 14*24*time.Hour+time.Minute {
		t.Errorf("ttl %v", d)
	}
}

func TestLoginThrottle(t *testing.T) {
	e := newEnv(t)
	e.setup("adminpass1")
	e.register("carol", "password1")
	bad := map[string]string{"username": "carol", "password": "wrong-pass"}
	for i := range 5 {
		e.client().expect(401, "POST", "/api/login", bad)
		_ = i
	}
	e.client().expect(429, "POST", "/api/login", bad)
	// Even the right password is refused while locked.
	e.client().expect(429, "POST", "/api/login", map[string]string{"username": "carol", "password": "password1"})
	// Another user is unaffected; successful logins do not count.
	e.register("dave", "password1")
	for range 7 {
		e.login("dave", "password1")
	}
}

func TestChangePassword(t *testing.T) {
	e := newEnv(t)
	e.setup("adminpass1")
	c1 := e.register("erin", "password1")
	c2 := e.login("erin", "password1")
	dek := e.dek("erin", "password1")

	c1.expect(401, "POST", "/api/account/password", map[string]string{"currentPassword": "wrong-one", "password": "newpassword", "confirm": "newpassword"})
	c1.expect(400, "POST", "/api/account/password", map[string]string{"currentPassword": "password1", "password": "short", "confirm": "short"})
	c1.expect(204, "POST", "/api/account/password", map[string]string{"currentPassword": "password1", "password": "newpassword", "confirm": "newpassword"})

	if c2.signedIn() || !c1.signedIn() { // other sessions revoked, current kept
		t.Error("session revocation")
	}
	e.client().expect(401, "POST", "/api/login", map[string]string{"username": "erin", "password": "password1"})
	e.login("erin", "newpassword")
	if !bytes.Equal(e.dek("erin", "newpassword"), dek) { // same DEK, so stored data stays readable
		t.Error("data key changed with the password")
	}
}

func TestChangePasswordThrottle(t *testing.T) {
	e := newEnv(t)
	e.setup("adminpass1")
	c := e.register("fay", "password1")
	body := map[string]string{"currentPassword": "wrong-one", "password": "newpassword", "confirm": "newpassword"}
	for range 5 {
		c.expect(401, "POST", "/api/account/password", body)
	}
	c.expect(429, "POST", "/api/account/password", body)
	body["currentPassword"] = "password1"
	c.expect(429, "POST", "/api/account/password", body)
}

func TestAdminResetAndUsers(t *testing.T) {
	e := newEnv(t)
	mk := e.setup("adminpass1")
	admin := e.login("admin", "adminpass1")
	gus := e.register("gus", "password1")
	dek := e.dek("gus", "password1")

	users := admin.list("/api/admin/users")
	if len(users) != 2 || users[0]["username"] != "admin" || users[1]["username"] != "gus" {
		t.Errorf("users %v", users)
	}
	gus.expect(403, "GET", "/api/admin/users", nil)
	gus.expect(403, "POST", "/api/admin/users/1/password", map[string]string{})
	e.client().expect(401, "GET", "/api/admin/users", nil)

	gid := int(users[1]["id"].(float64))
	path := "/api/admin/users/" + itoa(gid) + "/password"
	good := map[string]string{"masterKey": mk, "password": "resetpass1", "confirm": "resetpass1"}
	admin.expect(404, "POST", "/api/admin/users/9999/password", good)
	admin.expect(400, "POST", path, map[string]string{"masterKey": mk, "password": "x", "confirm": "x"})
	admin.expect(403, "POST", path, map[string]string{"masterKey": "wrongwrongwrongwrong", "password": "resetpass1", "confirm": "resetpass1"})
	if !gus.signedIn() {
		t.Error("session lost before the reset")
	}
	admin.expect(204, "POST", path, good)
	if gus.signedIn() { // sessions revoked
		t.Error("session survived the reset")
	}
	e.client().expect(401, "POST", "/api/login", map[string]string{"username": "gus", "password": "password1"})
	e.login("gus", "resetpass1")
	if !bytes.Equal(e.dek("gus", "resetpass1"), dek) { // the escrow recovered the same DEK
		t.Error("data key not recovered through escrow")
	}
}

func TestAdminResetThrottle(t *testing.T) {
	e := newEnv(t)
	e.setup("adminpass1")
	admin := e.login("admin", "adminpass1")
	e.register("hal", "password1")
	path := "/api/admin/users/2/password"
	bad := map[string]string{"masterKey": "wrongwrongwrongwrong", "password": "resetpass1", "confirm": "resetpass1"}
	for range 5 {
		admin.expect(403, "POST", path, bad)
	}
	admin.expect(429, "POST", path, bad)
}

func TestCSRFAndBodyRules(t *testing.T) {
	e := newEnv(t)
	e.setup("adminpass1")
	c := e.register("ivy", "password1")
	post := func(hdr map[string]string, ct string, body string) int {
		req, _ := http.NewRequest("POST", e.hs.URL+"/api/account/password", strings.NewReader(body))
		if ct != "" {
			req.Header.Set("Content-Type", ct)
		}
		for k, v := range hdr {
			req.Header.Set(k, v)
		}
		req.AddCookie(c.cookie)
		resp, err := http.DefaultClient.Do(req)
		if err != nil {
			t.Fatal(err)
		}
		_ = resp.Body.Close()
		return resp.StatusCode
	}
	if code := post(map[string]string{"Origin": "https://evil.test"}, "application/json", "{}"); code != 403 {
		t.Errorf("cross origin: %d", code)
	}
	if code := post(map[string]string{"Sec-Fetch-Site": "cross-site"}, "application/json", "{}"); code != 403 {
		t.Errorf("cross-site: %d", code)
	}
	if code := post(nil, "text/plain", "{}"); code != 415 {
		t.Errorf("text/plain: %d", code)
	}
	if code := post(nil, "application/json", strings.Repeat(" ", 70<<10)+"{}"); code != 400 {
		t.Errorf("oversize: %d", code)
	}
	if code := post(map[string]string{"Origin": e.hs.URL}, "application/json", "{bad"); code != 400 {
		t.Errorf("same origin bad json: %d", code)
	}
}

func TestTheme(t *testing.T) {
	e := newEnv(t)
	e.setup("adminpass1")
	c := e.register("joe", "password1")
	c.expect(204, "PUT", "/api/account/theme", map[string]any{"mode": "dark", "color": "#2563EB"})
	c.expect(400, "PUT", "/api/account/theme", map[string]any{"mode": "blue"})
	c.expect(400, "PUT", "/api/account/theme", map[string]any{"mode": "dark", "color": "#123"})
	c.expect(400, "PUT", "/api/account/theme", map[string]any{"mode": "dark", "color": "2563eb"})
	c.expect(400, "PUT", "/api/account/theme", map[string]any{"mode": "dark", "color": "#zzzzzz"})
	th := e.login("joe", "password1").expect(200, "GET", "/api/state", nil)["user"].(map[string]any)["theme"].(map[string]any)
	if th["mode"] != "dark" || th["color"] != "#2563eb" {
		t.Errorf("theme %v", th)
	}
	c.expect(204, "PUT", "/api/account/theme", map[string]any{"mode": "default", "color": nil})
	if th := c.expect(200, "GET", "/api/state", nil)["user"].(map[string]any)["theme"].(map[string]any); th["mode"] != "default" || th["color"] != nil {
		t.Errorf("theme not reset: %v", th)
	}
}

func itoa(i int) string { b, _ := json.Marshal(i); return string(b) }

func TestOriginBehindProxy(t *testing.T) {
	e := newEnv(t)
	e.srv.handler = securityHeaders(sameOrigin("https://app.example.com", limitBody(e.srv.routes(nil))))
	post := func(origin string) int {
		req, _ := http.NewRequest("POST", e.hs.URL+"/api/logout", nil)
		req.Header.Set("Origin", origin)
		resp, err := http.DefaultClient.Do(req)
		if err != nil {
			t.Fatal(err)
		}
		_ = resp.Body.Close()
		return resp.StatusCode
	}
	if code := post("https://app.example.com"); code != 204 {
		t.Errorf("BASE_URL origin: %d", code)
	}
	for _, o := range []string{"http://app.example.com", "https://evil.example.com", "https://app.example.com.evil.test"} {
		if code := post(o); code != 403 {
			t.Errorf("origin %s: %d", o, code)
		}
	}
}

func TestLimiterSweep(t *testing.T) {
	l := newLimiter(5, time.Minute)
	clock := time.Now()
	l.now = func() time.Time { return clock }
	l.take("a")
	l.take("b")
	clock = clock.Add(2 * time.Minute)
	l.take("c")
	l.sweep()
	if len(l.fails) != 1 {
		t.Errorf("keys after sweep: %d", len(l.fails))
	}
}

func TestDatabaseErrorsAre503(t *testing.T) {
	for name, tt := range map[string]struct {
		err  error
		want int
	}{
		"connect":  {fmt.Errorf("query: %w", &pgconn.ConnectError{}), 503},
		"net":      {fmt.Errorf("query: %w", &net.OpError{Op: "read", Err: syscall.ECONNRESET}), 503},
		"deadline": {fmt.Errorf("acquire: %w", context.DeadlineExceeded), 503},
		"shutdown": {&pgconn.PgError{Code: "57P01"}, 503},
		"too many": {&pgconn.PgError{Code: "53300"}, 503},
		"sql bug":  {&pgconn.PgError{Code: "42P01"}, 500},
		"other":    {errors.New("boom"), 500},
	} {
		rec := httptest.NewRecorder()
		serverError(rec, httptest.NewRequest(http.MethodGet, "/api/state", nil), tt.err)
		if rec.Code != tt.want || !strings.Contains(rec.Body.String(), `"error"`) {
			t.Errorf("%s: %d %s", name, rec.Code, rec.Body)
		}
	}
}

func TestAPIMethodAndNotFound(t *testing.T) {
	h := New(testConfig(t, nil), nil)
	do := func(method, path string) *httptest.ResponseRecorder {
		rec := httptest.NewRecorder()
		h.ServeHTTP(rec, httptest.NewRequest(method, path, nil))
		return rec
	}
	for _, c := range []struct{ method, path, allow string }{
		{"GET", "/api/login", "POST"},
		{"POST", "/api/info", "GET, HEAD"},
		{"DELETE", "/api/account/theme", "PUT"},
		{"GET", "/api/admin/users/7/password", "POST"},
		{"PUT", "/api/admin/users", "GET, HEAD"},
	} {
		rec := do(c.method, c.path)
		if rec.Code != http.StatusMethodNotAllowed || rec.Header().Get("Allow") != c.allow {
			t.Errorf("%s %s: %d Allow %q, want 405 %q", c.method, c.path, rec.Code, rec.Header().Get("Allow"), c.allow)
		}
		if body := rec.Body.String(); !strings.Contains(body, `"error"`) || strings.Contains(body, "<html") {
			t.Errorf("%s %s: body %q, want JSON error", c.method, c.path, body)
		}
	}
	if rec := do("GET", "/api/nope"); rec.Code != http.StatusNotFound || strings.Contains(rec.Body.String(), "<html") {
		t.Errorf("unknown api path: %d %q", rec.Code, rec.Body)
	}
	if rec := do("GET", "/api/info"); rec.Code != http.StatusOK {
		t.Errorf("GET /api/info: %d", rec.Code)
	}
	if rec := do("POST", "/api/login"); rec.Code == http.StatusMethodNotAllowed || rec.Code == http.StatusNotFound {
		t.Errorf("POST /api/login: %d", rec.Code)
	}
}
