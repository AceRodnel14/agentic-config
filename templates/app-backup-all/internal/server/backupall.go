package server

import (
	"archive/zip"
	"bytes"
	"context"
	"errors"
	"fmt"
	"log/slog"
	"net/http"
	"net/netip"
	"sort"
	"strings"
	"time"
	"unicode/utf8"

	// yeka/zip writes AES-256 encrypted zips (the standard library cannot). It has
	// had no release since 2023, so go.mod pins a pseudo-version.
	yzip "github.com/yeka/zip"

	"example.com/app/internal/crypto"
	"example.com/app/internal/store"
)

const (
	backupMaxFails    = 5
	backupWindow      = 15 * time.Minute
	minBackupPassword = 16 // one password protects every user's data

	// backupName starts the download's file name: set it to the repo name.
	backupName = "app"
)

// BackupAllFiles is the app's hook: it returns the files (name -> content) that
// go into one user's zip, given that user and their data key. Decrypt the user's
// data here. The default has no files, so each user's zip is empty. A returned
// error aborts the whole backup.
var BackupAllFiles = func(ctx context.Context, st *store.Store, u *store.User, dek []byte) (map[string][]byte, error) {
	return nil, nil
}

// backupAllIPsKey is where the allow-list lives in Config.Ext.
const backupAllIPsKey = "backupall.ips"

// backupAllIPs are the direct callers allowed to POST /api/backup-all (masked
// prefixes); empty disables the endpoint.
func backupAllIPs(cfg Config) []netip.Prefix {
	ips, _ := cfg.Ext[backupAllIPsKey].([]netip.Prefix)
	return ips
}

// created is called with each endpoint's state; tests set it to reach the
// limiters. Nil in production.
var created func(*Server, *backupAll)

// backupAll is the per-server state of the endpoint.
type backupAll struct {
	s          *Server
	run        sem      // at most one backup-all run at a time
	ipLimiter  *limiter // master-key attempts per peer IP
	allLimiter *limiter // ... and across all peers
}

func init() {
	configLoaders = append(configLoaders, func(getenv func(string) string, cfg *Config) error {
		ips, err := parsePrefixes(getenv("BACKUP_ALL_ALLOWED_IPS"))
		if err != nil {
			return fmt.Errorf("BACKUP_ALL_ALLOWED_IPS: %w", err)
		}
		cfg.Ext[backupAllIPsKey] = ips
		return nil
	})
	extensions = append(extensions, func(s *Server, mux *http.ServeMux) {
		b := &backupAll{
			s:          s,
			run:        make(sem, 1),
			ipLimiter:  newLimiter(backupMaxFails, backupWindow),
			allLimiter: newLimiter(backupMaxFails, backupWindow),
		}
		if created != nil {
			created(s, b)
		}
		s.AddSweeper(b.ipLimiter.sweep)
		s.AddSweeper(b.allLimiter.sweep)
		// No method on purpose: every method gets 404 so the endpoint can't be discovered.
		mux.HandleFunc("/api/backup-all", b.handle)
	})
}

// parsePrefixes parses a comma-separated list of IPs and CIDRs; a bare IP
// becomes /32 or /128. IPv4-mapped IPv6 entries are stored as IPv4.
func parsePrefixes(s string) ([]netip.Prefix, error) {
	var out []netip.Prefix
	for _, part := range strings.Split(s, ",") {
		part = strings.TrimSpace(part)
		if part == "" {
			continue
		}
		if strings.Contains(part, "/") {
			p, err := netip.ParsePrefix(part)
			if err != nil {
				return nil, fmt.Errorf("invalid CIDR %q", part)
			}
			p = p.Masked()
			if p.Addr().Is4In6() && p.Bits() >= 96 {
				p = netip.PrefixFrom(p.Addr().Unmap(), p.Bits()-96)
			}
			out = append(out, p)
			continue
		}
		a, err := netip.ParseAddr(part)
		if err != nil {
			return nil, fmt.Errorf("invalid IP or CIDR %q", part)
		}
		a = a.Unmap().WithZone("")
		out = append(out, netip.PrefixFrom(a, a.BitLen()))
	}
	return out, nil
}

// forwardingHeaders mark a request that was relayed by a proxy.
var forwardingHeaders = []string{"X-Forwarded-For", "X-Forwarded-Host", "X-Forwarded-Proto", "X-Real-Ip", "Forwarded"}

// handle returns every user's data in one AES-256 zip, unlocked with the master key. It only serves direct connections from the
// allow-list and answers 404 otherwise (any method), so it can't be discovered.
func (b *backupAll) handle(w http.ResponseWriter, r *http.Request) {
	s := b.s
	notFound := func() { writeError(w, http.StatusNotFound, "Not found.") }
	if len(backupAllIPs(s.cfg)) == 0 {
		notFound()
		return
	}
	peer := netip.Addr{}
	if ap, err := netip.ParseAddrPort(r.RemoteAddr); err == nil {
		peer = ap.Addr().Unmap()
	}
	ip := "unknown"
	if peer.IsValid() {
		ip = peer.String()
	}
	logf := func(level slog.Level, result string, args ...any) {
		slog.Log(r.Context(), level, "backup-all", append([]any{"result", result, "ip", ip}, args...)...)
	}
	// Presence only: header values are never used.
	for _, h := range forwardingHeaders {
		if len(r.Header.Values(h)) > 0 {
			logf(slog.LevelWarn, "denied", "reason", "proxy")
			notFound()
			return
		}
	}
	if !peer.IsValid() || !inPrefixes(peer, backupAllIPs(s.cfg)) || r.Method != http.MethodPost {
		logf(slog.LevelWarn, "denied", "reason", "ip-or-method")
		notFound()
		return
	}
	st := s.store.Load()
	if st == nil {
		logf(slog.LevelWarn, "unavailable")
		writeError(w, http.StatusServiceUnavailable, "Database not available yet. Try again shortly.")
		return
	}
	var req struct {
		MasterKey      string `json:"masterKey"`
		BackupPassword string `json:"backupPassword"`
	}
	if !readJSON(w, r, &req) {
		logf(slog.LevelWarn, "bad-request")
		return
	}
	req.MasterKey = strings.TrimSpace(req.MasterKey)
	if req.MasterKey == "" || utf8.RuneCountInString(req.BackupPassword) < minBackupPassword {
		logf(slog.LevelWarn, "bad-request")
		writeError(w, http.StatusBadRequest, fmt.Sprintf("masterKey is required and backupPassword must be at least %d characters.", minBackupPassword))
		return
	}
	if !b.run.tryAcquire() {
		logf(slog.LevelWarn, "busy")
		writeError(w, http.StatusTooManyRequests, "Busy, try again.")
		return
	}
	defer b.run.release()
	// Attempts are recorded before the slow unlock so concurrent guesses are
	// counted; they are released again on success or server error.
	if !b.ipLimiter.take(ip) {
		logf(slog.LevelWarn, "throttled")
		writeError(w, http.StatusTooManyRequests, "Too many failed attempts. Try again later.")
		return
	}
	if !b.allLimiter.take("*") {
		b.ipLimiter.release(ip)
		logf(slog.LevelWarn, "throttled")
		writeError(w, http.StatusTooManyRequests, "Too many failed attempts. Try again later.")
		return
	}
	zipped, users, err := buildBackupAll(r.Context(), st, req.MasterKey, req.BackupPassword)
	if errors.Is(err, crypto.ErrBadMasterKey) || errors.Is(err, ErrNotSetUp) {
		logf(slog.LevelWarn, "bad-key")
		writeError(w, http.StatusUnauthorized, "That master key is not correct.")
		return
	} else if err != nil {
		b.ipLimiter.release(ip)
		b.allLimiter.release("*")
		logf(slog.LevelError, "error")
		serverError(w, r, err)
		return
	}
	b.ipLimiter.release(ip)
	b.allLimiter.release("*")
	logf(slog.LevelInfo, "ok", "users", users)
	w.Header().Set("Content-Type", "application/zip")
	w.Header().Set("Content-Disposition", `attachment; filename="`+backupName+`-backup-all_`+time.Now().Format("2006-01-02")+`.zip"`)
	_, _ = w.Write(zipped)
}

// inPrefixes reports whether a is inside any of list.
func inPrefixes(a netip.Addr, list []netip.Prefix) bool {
	a = a.Unmap().WithZone("")
	for _, p := range list {
		if p.Contains(a) {
			return true
		}
	}
	return false
}

// buildBackupAll recovers every user's DEK through escrow and returns the
// AES-256 zip holding all.zip, which holds one <username>.zip per user with the
// files BackupAllFiles returns for them. Any failure aborts the whole run.
func buildBackupAll(ctx context.Context, st *store.Store, masterKey, backupPassword string) (zipped []byte, users int, err error) {
	priv, err := UnlockEscrow(ctx, st, masterKey)
	if err != nil {
		return nil, 0, err
	}
	all, err := st.AllUsers(ctx)
	if err != nil {
		return nil, 0, err
	}
	perUser := map[string][]byte{}
	for _, u := range all {
		dek, err := crypto.EscrowOpen(priv, u.EscrowDEK, crypto.DEKAAD(u.Username))
		if err != nil {
			return nil, 0, fmt.Errorf("recover key for user %d: %w", u.ID, err)
		}
		files, err := BackupAllFiles(ctx, st, u, dek)
		if err != nil {
			return nil, 0, fmt.Errorf("collect files of user %d: %w", u.ID, err)
		}
		b, err := plainZip(files)
		if err != nil {
			return nil, 0, fmt.Errorf("zip user %d: %w", u.ID, err)
		}
		perUser[u.Username+".zip"] = b
	}
	inner, err := plainZip(perUser)
	if err != nil {
		return nil, 0, err
	}
	// The inner zip is the only entry, so usernames and sizes stay hidden
	// without the backup password.
	var buf bytes.Buffer
	zw := yzip.NewWriter(&buf)
	fw, err := zw.Encrypt("all.zip", backupPassword, yzip.AES256Encryption)
	if err != nil {
		return nil, 0, err
	}
	if _, err := fw.Write(inner); err != nil {
		return nil, 0, err
	}
	if err := zw.Close(); err != nil {
		return nil, 0, err
	}
	return buf.Bytes(), len(all), nil
}

// plainZip packs files into an unencrypted zip, in name order.
func plainZip(files map[string][]byte) ([]byte, error) {
	names := make([]string, 0, len(files))
	for n := range files {
		names = append(names, n)
	}
	sort.Strings(names)
	var buf bytes.Buffer
	zw := zip.NewWriter(&buf)
	for _, n := range names {
		fw, err := zw.Create(n)
		if err != nil {
			return nil, err
		}
		if _, err := fw.Write(files[n]); err != nil {
			return nil, err
		}
	}
	if err := zw.Close(); err != nil {
		return nil, err
	}
	return buf.Bytes(), nil
}
