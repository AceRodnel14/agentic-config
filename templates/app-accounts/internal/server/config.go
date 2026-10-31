package server

import (
	"cmp"
	"fmt"
	"log/slog"
	"strings"
)

// Config comes only from environment variables (documented in .env.example).
type Config struct {
	Port        string
	BaseURL     string
	DatabaseURL string
	LogLevel    slog.Level
	// Ext holds settings of optional overlays (e.g. app-backup-all), keyed by
	// the overlay; see configLoaders.
	Ext map[string]any
}

// configLoaders let an overlay read its own environment variables. An overlay
// appends one from its own init(); a returned error aborts LoadConfig.
var configLoaders []func(getenv func(string) string, cfg *Config) error

// SecureCookie reports whether session cookies get the Secure flag.
func (c Config) SecureCookie() bool { return strings.HasPrefix(c.BaseURL, "https://") }

// LoadConfig reads the config through getenv (os.Getenv, or a map in tests).
// DATABASE_URL may be empty: the server still starts and reports /readyz 503.
func LoadConfig(getenv func(string) string) (Config, error) {
	cfg := Config{
		Port:        cmp.Or(getenv("PORT"), "8080"),
		BaseURL:     getenv("BASE_URL"),
		DatabaseURL: getenv("DATABASE_URL"),
		Ext:         map[string]any{},
	}
	if cfg.BaseURL == "" {
		cfg.BaseURL = "http://localhost:" + cfg.Port
	}
	if err := cfg.LogLevel.UnmarshalText([]byte(cmp.Or(getenv("LOG_LEVEL"), "info"))); err != nil {
		return Config{}, fmt.Errorf("LOG_LEVEL: %w", err)
	}
	for _, load := range configLoaders {
		if err := load(getenv, &cfg); err != nil {
			return Config{}, err
		}
	}
	return cfg, nil
}
