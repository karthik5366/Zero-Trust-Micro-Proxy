package main

import (
	"bytes"
	"context"
	"crypto/tls"
	"crypto/x509"
	"net/http"
	"net/http/httptest"
	"os"
	"os/exec"
	"path/filepath"
	"testing"
	"time"
)

// Full client round trip against disposable HTTP listeners and fresh, temporary keys.
func TestEnrollmentClient(t *testing.T) {
	python, err := exec.LookPath("python")
	if err != nil {
		python, err = exec.LookPath("python3")
	}
	if err != nil {
		t.Skip("Python not installed")
	}
	if _, err := exec.LookPath("openssl"); err != nil {
		if _, err := os.Stat(`C:\Program Files\Git\usr\bin\openssl.exe`); err != nil {
			t.Skip("OpenSSL not installed")
		}
	}
	gw := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/api/v1/revocations" || r.Header.Get("X-ZetaShield-Admin-Token") != "test-ca-admin-token" {
			w.WriteHeader(401)
			return
		}
		writeJSON(w, 200, map[string]any{"revoked_identities": []string{}})
	}))
	defer gw.Close()
	server, admin := setupTestCA(t, gw.URL)
	ca := httptest.NewServer(server.Handler())
	defer ca.Close()
	first := t.TempDir()
	second := filepath.Join(first, "replacement")
	invoke := func(ok bool, args ...string) []byte {
		t.Helper()
		ctx, stop := context.WithTimeout(context.Background(), 30*time.Second)
		defer stop()
		cmd := exec.CommandContext(ctx, python, append([]string{"../enroll.py", "--ca-url", ca.URL, "--out", first}, args...)...)
		out, err := cmd.CombinedOutput()
		if (err == nil) != ok || ctx.Err() != nil {
			t.Fatalf("enrollment result %v, want success=%v, output: %s", err, ok, out)
		}
		return out
	}
	load := func(dir string) *x509.Certificate {
		t.Helper()
		pair, err := tls.LoadX509KeyPair(filepath.Join(dir, "reader.pem"), filepath.Join(dir, "reader-key.pem"))
		if err != nil {
			t.Fatal(err)
		}
		cert, err := x509.ParseCertificate(pair.Certificate[0])
		if err != nil {
			t.Fatal(err)
		}
		if _, err = cert.Verify(x509.VerifyOptions{Roots: server.caPool, KeyUsages: []x509.ExtKeyUsage{x509.ExtKeyUsageClientAuth}}); err != nil {
			t.Fatal(err)
		}
		return cert
	}
	join := mintTokenViaHTTP(t, server.Handler(), admin, "reader")
	out := invoke(true, "--token", join, "--name", "reader", "--trust-ca", server.cfg.CACertPath)
	if bytes.Contains(out, []byte(join)) {
		t.Fatal("printed join token")
	}
	initial := load(first)
	out = invoke(false, "--token", join, "--name", "different")
	if !bytes.Contains(out, []byte("401")) {
		t.Fatalf("expected consumed token rejection, got %s", out)
	}
	// Invalid token with an existing file prefix used to overwrite its key.
	invoke(false, "--token", join, "--name", "reader")
	// A mismatched leaf response cannot create a half-published credential.
	other := mintTokenViaHTTP(t, server.Handler(), admin, "wrong-id")
	invoke(false, "--token", other, "--name", "test-id")
	if _, err := os.Stat(filepath.Join(first, "test-id-key.pem")); !os.IsNotExist(err) {
		t.Fatal("unexpected key after failed enrollment")
	}
	invoke(true, "--renew", "--name", "reader", "--destination", second)
	rotated := load(second)
	if initial.SerialNumber.Cmp(rotated.SerialNumber) == 0 || bytes.Equal(initial.RawSubjectPublicKeyInfo, rotated.RawSubjectPublicKeyInfo) || initial.URIs[0].String() != rotated.URIs[0].String() {
		t.Fatal("renewal must retain identity with a fresh key and serial")
	}
	invoke(false, "--renew", "--name", "reader", "--destination", second)
	ca.Close()
	offline := filepath.Join(first, "offline")
	invoke(false, "--renew", "--name", "reader", "--destination", offline)
	if _, err := os.Stat(offline); !os.IsNotExist(err) {
		t.Fatal("published an incomplete revision")
	}
	if !initial.Equal(load(first)) || !rotated.Equal(load(second)) {
		t.Fatal("previous credential changed after enrollment retry")
	}
}
