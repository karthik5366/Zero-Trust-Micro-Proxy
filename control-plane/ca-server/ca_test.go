package main

import (
	"bytes"
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/rand"
	"crypto/sha256"
	"crypto/x509"
	"crypto/x509/pkix"
	"encoding/base64"
	"encoding/json"
	"encoding/pem"
	"net/http"
	"net/http/httptest"
	"net/url"
	"os"
	"path/filepath"
	"sync"
	"sync/atomic"
	"testing"
	"time"
)

func setupTestCA(t *testing.T, gatewayControlURL string) (*CAServer, string) {
	t.Helper()
	tempDir := t.TempDir()
	adminToken := "test-ca-admin-token"
	cfg := Config{
		CACertPath:         filepath.Join(tempDir, "ca.pem"),
		CAKeyPath:          filepath.Join(tempDir, "ca-key.pem"),
		AutoInitCA:         true,
		AdminToken:         adminToken,
		GatewayControlURL:  gatewayControlURL,
		DefaultTokenWindow: 5 * time.Minute,
		DefaultTTLHours:    24,
	}
	ca, err := NewCAServer(cfg)
	if err != nil {
		t.Fatalf("NewCAServer failed: %v", err)
	}
	return ca, adminToken
}

func makeTestCSR(t *testing.T, commonName string, spoofedURIs []string) (*ecdsa.PrivateKey, string) {
	t.Helper()
	key, err := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	if err != nil {
		t.Fatalf("failed to generate workload ECDSA key: %v", err)
	}
	var uris []*url.URL
	for _, raw := range spoofedURIs {
		u, _ := url.Parse(raw)
		uris = append(uris, u)
	}
	tmpl := &x509.CertificateRequest{
		Subject:  pkix.Name{CommonName: commonName},
		DNSNames: []string{"spoofed-evil.internal"},
		URIs:     uris,
	}
	der, err := x509.CreateCertificateRequest(rand.Reader, tmpl, key)
	if err != nil {
		t.Fatalf("failed to create CSR: %v", err)
	}
	csrPEM := string(pem.EncodeToMemory(&pem.Block{Type: "CERTIFICATE REQUEST", Bytes: der}))
	return key, csrPEM
}

func mintTokenViaHTTP(t *testing.T, handler http.Handler, adminToken, service string) string {
	t.Helper()
	body, _ := json.Marshal(map[string]any{
		"service":   service,
		"ttl_hours": 24,
	})
	req := httptest.NewRequest(http.MethodPost, "/ca/v1/tokens", bytes.NewReader(body))
	req.Header.Set("Content-Type", "application/json")
	if adminToken != "" {
		req.Header.Set("X-ZetaShield-Admin-Token", adminToken)
	}
	rec := httptest.NewRecorder()
	handler.ServeHTTP(rec, req)
	if rec.Code != http.StatusOK {
		t.Fatalf("mint token expected 200, got %d: %s", rec.Code, rec.Body.String())
	}
	var resp struct {
		Token string `json:"token"`
	}
	if err := json.Unmarshal(rec.Body.Bytes(), &resp); err != nil {
		t.Fatalf("decode mint response failed: %v", err)
	}
	return resp.Token
}

func TestValidBootstrapEnrollment(t *testing.T) {
	ca, adminToken := setupTestCA(t, "")
	h := ca.Handler()

	tok := mintTokenViaHTTP(t, h, adminToken, "billing-service")
	_, csrPEM := makeTestCSR(t, "billing-service", nil)

	signBody, _ := json.Marshal(map[string]string{
		"token":   tok,
		"csr_pem": csrPEM,
	})
	req := httptest.NewRequest(http.MethodPost, "/ca/v1/sign", bytes.NewReader(signBody))
	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, req)

	if rec.Code != http.StatusOK {
		t.Fatalf("expected /ca/v1/sign -> 200, got %d: %s", rec.Code, rec.Body.String())
	}

	var resp struct {
		CertPEM  string `json:"cert_pem"`
		CAPEM    string `json:"ca_pem"`
		SpiffeID string `json:"spiffe_id"`
		Serial   string `json:"serial"`
	}
	if err := json.Unmarshal(rec.Body.Bytes(), &resp); err != nil {
		t.Fatalf("decode sign response: %v", err)
	}

	expectedSPIFFE := "spiffe://zetashield.local/ns/default/sa/billing-service"
	if resp.SpiffeID != expectedSPIFFE {
		t.Fatalf("expected spiffe_id %q, got %q", expectedSPIFFE, resp.SpiffeID)
	}

	// Verify returned cert cryptographically chains to returned Root CA
	pool := x509.NewCertPool()
	if !pool.AppendCertsFromPEM([]byte(resp.CAPEM)) {
		t.Fatalf("failed to append returned CA PEM")
	}
	block, _ := pem.Decode([]byte(resp.CertPEM))
	if block == nil {
		t.Fatalf("failed to decode signed SVID PEM")
	}
	cert, err := x509.ParseCertificate(block.Bytes)
	if err != nil {
		t.Fatalf("parse signed SVID: %v", err)
	}
	if _, err := cert.Verify(x509.VerifyOptions{Roots: pool, KeyUsages: []x509.ExtKeyUsage{x509.ExtKeyUsageClientAuth}}); err != nil {
		t.Fatalf("signed SVID failed Root CA verification: %v", err)
	}
	if len(cert.URIs) != 1 || cert.URIs[0].String() != expectedSPIFFE {
		t.Fatalf("expected SVID URI %q, got %v", expectedSPIFFE, cert.URIs)
	}
	ttl := cert.NotAfter.Sub(cert.NotBefore)
	if ttl < 23*time.Hour || ttl > 25*time.Hour {
		t.Errorf("expected ~24h SVID TTL, got %v", ttl)
	}

	// Confirm registry lists issued certificate
	issuedReq := httptest.NewRequest(http.MethodGet, "/ca/v1/issued", nil)
	issuedReq.Header.Set("X-ZetaShield-Admin-Token", adminToken)
	issuedRec := httptest.NewRecorder()
	h.ServeHTTP(issuedRec, issuedReq)
	if issuedRec.Code != http.StatusOK {
		t.Fatalf("GET /ca/v1/issued returned %d", issuedRec.Code)
	}
	var issuedResp struct {
		Count int `json:"count"`
	}
	_ = json.Unmarshal(issuedRec.Body.Bytes(), &issuedResp)
	if issuedResp.Count != 1 {
		t.Errorf("expected 1 issued SVID in registry, got %d", issuedResp.Count)
	}
}

func TestConcurrentTokenReplayAttack(t *testing.T) {
	ca, adminToken := setupTestCA(t, "")
	h := ca.Handler()

	tok := mintTokenViaHTTP(t, h, adminToken, "orders-service")
	_, csrPEM := makeTestCSR(t, "orders-service", nil)
	signBody, _ := json.Marshal(map[string]string{
		"token":   tok,
		"csr_pem": csrPEM,
	})

	const workers = 10
	var okCount atomic.Int32
	var unauthCount atomic.Int32
	var wg sync.WaitGroup
	wg.Add(workers)

	startGate := make(chan struct{})
	for i := 0; i < workers; i++ {
		go func() {
			defer wg.Done()
			<-startGate
			req := httptest.NewRequest(http.MethodPost, "/ca/v1/sign", bytes.NewReader(signBody))
			rec := httptest.NewRecorder()
			h.ServeHTTP(rec, req)
			switch rec.Code {
			case http.StatusOK:
				okCount.Add(1)
			case http.StatusUnauthorized:
				unauthCount.Add(1)
			default:
				t.Errorf("unexpected status code during replay race: %d (%s)", rec.Code, rec.Body.String())
			}
		}()
	}
	close(startGate)
	wg.Wait()

	if okCount.Load() != 1 || unauthCount.Load() != 9 {
		t.Fatalf("CONCURRENT REPLAY BREACH: expected 1 OK and 9 401s, got %d OK and %d 401s",
			okCount.Load(), unauthCount.Load())
	}
}

func TestCSRSANSpoofingNeutralized(t *testing.T) {
	ca, adminToken := setupTestCA(t, "")
	h := ca.Handler()

	// Token strictly attested to orders-service
	tok := mintTokenViaHTTP(t, h, adminToken, "orders-service")

	// Malicious CSR claiming frontend-service Subject + SAN URI + spoofed DNS
	_, maliciousCSR := makeTestCSR(t, "frontend-service", []string{
		"spiffe://zetashield.local/ns/default/sa/frontend-service",
	})

	signBody, _ := json.Marshal(map[string]string{
		"token":   tok,
		"csr_pem": maliciousCSR,
	})
	req := httptest.NewRequest(http.MethodPost, "/ca/v1/sign", bytes.NewReader(signBody))
	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, req)

	if rec.Code != http.StatusOK {
		t.Fatalf("expected signing to succeed with attested identity, got %d: %s", rec.Code, rec.Body.String())
	}

	var resp struct {
		CertPEM string `json:"cert_pem"`
	}
	_ = json.Unmarshal(rec.Body.Bytes(), &resp)
	block, _ := pem.Decode([]byte(resp.CertPEM))
	cert, err := x509.ParseCertificate(block.Bytes)
	if err != nil {
		t.Fatalf("parse signed cert failed: %v", err)
	}

	if cert.Subject.CommonName != "orders-service" {
		t.Errorf("SECURITY VIOLATION: CN spoofed to %q, want 'orders-service'", cert.Subject.CommonName)
	}
	if len(cert.URIs) != 1 || cert.URIs[0].String() != "spiffe://zetashield.local/ns/default/sa/orders-service" {
		t.Errorf("SECURITY VIOLATION: SPIFFE SAN spoofed to %v", cert.URIs)
	}
	if len(cert.DNSNames) != 0 {
		t.Errorf("SECURITY VIOLATION: malicious CSR DNSNames leaked into signed cert: %v", cert.DNSNames)
	}
}

func TestExpiredTokenAndUnauthorizedMint(t *testing.T) {
	ca, _ := setupTestCA(t, "")
	h := ca.Handler()

	// 1. Mint without valid admin token -> 401
	unauthReq := httptest.NewRequest(http.MethodPost, "/ca/v1/tokens", bytes.NewBufferString(`{"service":"orders-service"}`))
	unauthRec := httptest.NewRecorder()
	h.ServeHTTP(unauthRec, unauthReq)
	if unauthRec.Code != http.StatusUnauthorized {
		t.Errorf("expected unauthenticated mint -> 401, got %d", unauthRec.Code)
	}

	// 2. Expired token -> 401
	ca.mu.Lock()
	ca.tokens["zs_join_expired_test"] = JoinToken{
		Token:       "zs_join_expired_test",
		ServiceName: "orders-service",
		SpiffeURI:   "spiffe://zetashield.local/ns/default/sa/orders-service",
		TTLHours:    24,
		ExpiresAt:   time.Now().UTC().Add(-1 * time.Minute),
	}
	ca.mu.Unlock()

	_, csrPEM := makeTestCSR(t, "orders-service", nil)
	signBody, _ := json.Marshal(map[string]string{
		"token":   "zs_join_expired_test",
		"csr_pem": csrPEM,
	})
	expReq := httptest.NewRequest(http.MethodPost, "/ca/v1/sign", bytes.NewReader(signBody))
	expRec := httptest.NewRecorder()
	h.ServeHTTP(expRec, expReq)
	if expRec.Code != http.StatusUnauthorized {
		t.Errorf("expected expired token -> 401, got %d (%s)", expRec.Code, expRec.Body.String())
	}
}

func TestRenewalAndRevocationBlock(t *testing.T) {
	var gatewayRevoked atomic.Bool
	var invalidReply atomic.Bool
	mockGateway := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/api/v1/revocations" || r.Header.Get("X-ZetaShield-Admin-Token") != "test-ca-admin-token" {
			http.NotFound(w, r)
			return
		}
		if invalidReply.Load() {
			w.Write([]byte("{}"))
			return
		}
		revoked := []string{}
		if gatewayRevoked.Load() {
			revoked = append(revoked, "spiffe://zetashield.local/ns/default/sa/payments-service")
		}
		w.Header().Set("Content-Type", "application/json")
		_ = json.NewEncoder(w).Encode(map[string]any{"revoked_identities": revoked})
	}))
	defer mockGateway.Close()

	ca, adminToken := setupTestCA(t, mockGateway.URL)
	h := ca.Handler()

	// Bootstrap initial cert for payments-service
	tok := mintTokenViaHTTP(t, h, adminToken, "payments-service")
	currentKey, csr1 := makeTestCSR(t, "payments-service", nil)
	signBody, _ := json.Marshal(map[string]string{"token": tok, "csr_pem": csr1})
	signReq := httptest.NewRequest(http.MethodPost, "/ca/v1/sign", bytes.NewReader(signBody))
	signRec := httptest.NewRecorder()
	h.ServeHTTP(signRec, signReq)
	if signRec.Code != http.StatusOK {
		t.Fatalf("bootstrap sign failed: %d", signRec.Code)
	}
	var bootResp struct {
		CertPEM string `json:"cert_pem"`
	}
	_ = json.Unmarshal(signRec.Body.Bytes(), &bootResp)

	certBlock, _ := pem.Decode([]byte(bootResp.CertPEM))
	current, err := x509.ParseCertificate(certBlock.Bytes)
	if err != nil {
		t.Fatal(err)
	}
	nextKey, csr2 := makeTestCSR(t, "payments-service", nil)
	_, csr3 := makeTestCSR(t, "payments-service", nil)
	proof := func(key *ecdsa.PrivateKey, csrPEM string) string {
		req, err := parseAndVerifyCSR(csrPEM)
		if err != nil {
			t.Fatal(err)
		}
		m := sha256.Sum256(renewalMessage(current, req))
		sig, err := ecdsa.SignASN1(rand.Reader, key, m[:])
		if err != nil {
			t.Fatal(err)
		}
		return base64.StdEncoding.EncodeToString(sig)
	}
	renew := func(csr, signature string, want int) *httptest.ResponseRecorder {
		t.Helper()
		body, _ := json.Marshal(map[string]string{"current_cert_pem": bootResp.CertPEM, "csr_pem": csr, "proof_b64": signature})
		res := httptest.NewRecorder()
		h.ServeHTTP(res, httptest.NewRequest(http.MethodPost, "/ca/v1/renew", bytes.NewReader(body)))
		if res.Code != want {
			t.Fatalf("renewal wanted HTTP %d, got %d: %s", want, res.Code, res.Body.String())
		}
		return res
	}
	valid := proof(currentKey, csr2)
	renew(csr2, "", 401)
	renew(csr2, proof(nextKey, csr2), 401)
	renew(csr3, valid, 401)
	gatewayRevoked.Store(true)
	renew(csr2, valid, 403)
	gatewayRevoked.Store(false)
	invalidReply.Store(true)
	renew(csr2, valid, 503)
	invalidReply.Store(false)
	res := renew(csr2, valid, 200)
	var reply struct {
		CertPEM string `json:"cert_pem"`
	}
	if err := json.Unmarshal(res.Body.Bytes(), &reply); err != nil {
		t.Fatal(err)
	}
	blk, _ := pem.Decode([]byte(reply.CertPEM))
	leaf, err := x509.ParseCertificate(blk.Bytes)
	if err != nil || !nextKey.PublicKey.Equal(leaf.PublicKey) || leaf.URIs[0].String() != current.URIs[0].String() {
		t.Fatal("replacement certificate did not preserve identity and take new key")
	}
	renew(csr2, valid, 409)

	// Restart with a pending join, then prove the audit registry survives but the token does not.
	pending := mintTokenViaHTTP(t, h, adminToken, "next-service")
	b, err := os.ReadFile(ca.registryPath())
	if err != nil || bytes.Contains(b, []byte(pending)) || bytes.Contains(b, []byte(tok)) || bytes.Contains(b, []byte(adminToken)) {
		t.Fatal("unexpected registry content")
	}
	reopened, err := NewCAServer(ca.cfg)
	if err != nil {
		t.Fatal(err)
	}
	h = reopened.Handler()
	if len(reopened.tokens) != 0 || len(reopened.issued) != 2 || reopened.issued[1].Type != "renewal" || reopened.issued[1].ExpiresAtTime.IsZero() {
		t.Fatal("restart did not retain only issuance metadata")
	}
	reqBody, _ := json.Marshal(map[string]string{"token": pending, "csr_pem": csr3})
	signAfter := httptest.NewRecorder()
	h.ServeHTTP(signAfter, httptest.NewRequest(http.MethodPost, "/ca/v1/sign", bytes.NewReader(reqBody)))
	if signAfter.Code != 401 {
		t.Fatal("pending join survived a restart")
	}
	renew(csr2, valid, 409)
	mockGateway.Close()
	renew(csr3, proof(currentKey, csr3), 503)
}

func TestRegistryErrorsAndConfiguration(t *testing.T) {
	ca, admin := setupTestCA(t, "")
	if _, status, err := ca.isIdentityRevoked(spiffePrefix+"app", "app"); err == nil || status != 503 {
		t.Fatal("renewal check silently bypassed when gateway missing")
	}
	cfg := ca.cfg
	cfg.AdminToken = ""
	if _, err := NewCAServer(cfg); err == nil {
		t.Fatal("server permitted missing admin token")
	}
	for _, name := range []string{"spiffe://elsewhere/ns/default/sa/worker", "a/b", "a?extra", "../billing"} {
		if _, _, err := normalizeServiceAndSPIFFE(name); err == nil {
			t.Errorf("invalid identity %q accepted", name)
		}
	}
	dir := ca.cfg.StateDir
	if err := os.Remove(dir); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(dir, []byte("unavailable"), 0600); err != nil {
		t.Fatal(err)
	}
	tok := mintTokenViaHTTP(t, ca.Handler(), admin, "example")
	_, csr := makeTestCSR(t, "example", nil)
	body, _ := json.Marshal(map[string]string{"token": tok, "csr_pem": csr})
	sign := httptest.NewRecorder()
	ca.Handler().ServeHTTP(sign, httptest.NewRequest(http.MethodPost, "/ca/v1/sign", bytes.NewReader(body)))
	if sign.Code != 500 || len(ca.issued) != 0 || bytes.Contains(sign.Body.Bytes(), []byte("BEGIN CERTIFICATE")) {
		t.Fatal("issued despite registry write failure")
	}
	if err := os.Remove(dir); err != nil {
		t.Fatal(err)
	}
	if err := os.Mkdir(dir, 0700); err != nil {
		t.Fatal(err)
	}
	for _, broken := range []string{"[", "null", "[{}]"} {
		if err := os.WriteFile(ca.registryPath(), []byte(broken), 0600); err != nil {
			t.Fatal(err)
		}
		if _, err := NewCAServer(ca.cfg); err == nil {
			t.Fatalf("accepted invalid registry %q", broken)
		}
	}
}
