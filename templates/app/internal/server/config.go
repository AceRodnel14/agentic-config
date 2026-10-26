package server

import (
	"cmp"
	"fmt"
	"log/slog"
	"net/netip"
	"strings"
)

// Config comes only from environment variables (documented in .env.example).
type Config struct {
	Port           string
	BaseURL        string
	TrustedProxies []netip.Prefix
	LogLevel       slog.Level
}

// LoadConfig reads the config through getenv (os.Getenv, or a map in tests).
func LoadConfig(getenv func(string) string) (Config, error) {
	cfg := Config{
		Port:    cmp.Or(getenv("PORT"), "8080"),
		BaseURL: getenv("BASE_URL"),
	}
	if cfg.BaseURL == "" {
		cfg.BaseURL = "http://localhost:" + cfg.Port
	}
	for _, cidr := range strings.Split(getenv("TRUSTED_PROXIES"), ",") {
		if cidr = strings.TrimSpace(cidr); cidr == "" {
			continue
		}
		prefix, err := netip.ParsePrefix(cidr)
		if err != nil {
			return Config{}, fmt.Errorf("TRUSTED_PROXIES: %w", err)
		}
		cfg.TrustedProxies = append(cfg.TrustedProxies, prefix)
	}
	if err := cfg.LogLevel.UnmarshalText([]byte(cmp.Or(getenv("LOG_LEVEL"), "info"))); err != nil {
		return Config{}, fmt.Errorf("LOG_LEVEL: %w", err)
	}
	return cfg, nil
}
