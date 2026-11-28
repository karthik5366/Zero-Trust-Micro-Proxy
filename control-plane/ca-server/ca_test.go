package main

import (
	"bytes"
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/rand"
	"crypto/x509"
	"crypto/x509/pkix"
	"encoding/json"
	"encoding/pem"
	"net/http"
	"net/http/httptest"
	"net/url"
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
	mockGateway := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/api/v1/status" {
			http.NotFound(w, r)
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
	_, csr1 := makeTestCSR(t, "payments-service", nil)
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

	// 1. Valid renewal while unrevoked -> 200 OK
	_, csr2 := makeTestCSR(t, "payments-service", nil)
	renewBody, _ := json.Marshal(map[string]string{
		"current_cert_pem": bootResp.CertPEM,
		"csr_pem":          csr2,
	})
	renewReq := httptest.NewRequest(http.MethodPost, "/ca/v1/renew", bytes.NewReader(renewBody))
	renewRec := httptest.NewRecorder()
	h.ServeHTTP(renewRec, renewReq)
	if renewRec.Code != http.StatusOK {
		t.Fatalf("expected renewal to succeed while active, got %d (%s)", renewRec.Code, renewRec.Body.String())
	}

	// 2. Revoke identity on Gateway -> /ca/v1/renew MUST fail closed with 403 Forbidden
	gatewayRevoked.Store(true)
	_, csr3 := makeTestCSR(t, "payments-service", nil)
	revokedRenewBody, _ := json.Marshal(map[string]string{
		"current_cert_pem": bootResp.CertPEM,
		"csr_pem":          csr3,
	})
	revReq := httptest.NewRequest(http.MethodPost, "/ca/v1/renew", bytes.NewReader(revokedRenewBody))
	revRec := httptest.NewRecorder()
	h.ServeHTTP(revRec, revReq)
	if revRec.Code != http.StatusForbidden {
		t.Fatalf("SECURITY VIOLATION: expected revoked renewal -> 403 Forbidden, got %d (%s)", revRec.Code, revRec.Body.String())
	}
}
