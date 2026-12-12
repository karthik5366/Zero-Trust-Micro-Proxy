package main

import (
	"context"
	"fmt"
	"log"
	"net/http"
	"os"
	"os/signal"
	"strings"
	"syscall"
	"time"
)

func getEnv(key, fallback string) string {
	if v, ok := os.LookupEnv(key); ok && strings.TrimSpace(v) != "" {
		return strings.TrimSpace(v)
	}
	return fallback
}

func main() {
	fmt.Println("ZetaShield Micro-CA | one-time joins and authenticated renewal")

	cfg := Config{
		CACertPath:         getEnv("ZS_CA_CERT_PATH", "../../certs/ca.pem"),
		CAKeyPath:          getEnv("ZS_CA_KEY_PATH", "../../certs/ca-key.pem"),
		AutoInitCA:         strings.EqualFold(getEnv("ZS_AUTO_INIT_CA", "false"), "true"),
		AdminToken:         getEnv("ZS_ADMIN_TOKEN", ""),
		GatewayControlURL:  getEnv("ZS_GATEWAY_CONTROL_URL", "http://127.0.0.1:8444"),
		StateDir:           getEnv("ZS_CA_STATE_DIR", ""),
		DefaultTokenWindow: 5 * time.Minute,
		DefaultTTLHours:    24,
	}

	caServer, err := NewCAServer(cfg)
	if err != nil {
		log.Fatalf("FATAL: Micro-CA initialization failed: %v", err)
	}

	listenAddr := getEnv("ZS_CA_LISTEN_ADDR", "127.0.0.1:8445")
	srv := &http.Server{
		Addr:              listenAddr,
		Handler:           caServer.Handler(),
		ReadTimeout:       10 * time.Second,
		ReadHeaderTimeout: 3 * time.Second,
		IdleTimeout:       30 * time.Second,
		MaxHeaderBytes:    32 << 10,
		WriteTimeout:      10 * time.Second,
	}

	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()

	go func() {
		fmt.Printf("[ca] Loaded Root CA (%s), listening on %s\n", cfg.CACertPath, listenAddr)
		if err := srv.ListenAndServe(); err != nil && err != http.ErrServerClosed {
			log.Fatalf("FATAL: CA HTTP server error: %v", err)
		}
	}()

	<-ctx.Done()
	fmt.Println("\n[ca] Shutting down Micro-CA Server...")
	shutdownCtx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()
	_ = srv.Shutdown(shutdownCtx)
}
