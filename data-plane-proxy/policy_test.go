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
	"math/big"
	"net"
	"net/http"
	"net/http/httptest"
	"net/http/httputil"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

// ---------- Existing 19 Tests (Preserved 100% for Regression Prevention) ----------

func TestCheckPolicy(t *testing.T) {
	// Reset activeSnapshot to nil to ensure fallback to legacy policy variable works
	activeSnapshot.Store(nil)

	policy = PolicyConfig{
		Rules: []PolicyRule{
			{Identity: "spiffe://zetashield.local/ns/default/sa/frontend-service", PathPrefix: "/orders/", Methods: []string{"GET"}},
			{Identity: "spiffe://zetashield.local/ns/default/sa/frontend-service", PathPrefix: "/payments/", Methods: []string{"GET", "POST"}},
			{Identity: "spiffe://zetashield.local/ns/default/sa/frontend-service", PathPrefix: "/inventory/", Methods: []string{"GET"}},
			{Identity: "spiffe://zetashield.local/ns/default/sa/orders-service", PathPrefix: "/orders/", Methods: []string{"GET"}},
			{Identity: "spiffe://zetashield.local/ns/default/sa/payments-service", PathPrefix: "/payments/", Methods: []string{"GET", "POST"}},
		},
	}

	tests := []struct {
		name     string
		identity string
		method   string
		path     string
		want     bool
	}{
		{"frontend reads orders", "spiffe://zetashield.local/ns/default/sa/frontend-service", "GET", "/orders/list", true},
		{"frontend posts payments", "spiffe://zetashield.local/ns/default/sa/frontend-service", "POST", "/payments/charge", true},
		{"frontend reads inventory", "spiffe://zetashield.local/ns/default/sa/frontend-service", "GET", "/inventory/status", true},
		{"orders reads own domain", "spiffe://zetashield.local/ns/default/sa/orders-service", "GET", "/orders/list", true},
		{"payments reads own domain", "spiffe://zetashield.local/ns/default/sa/payments-service", "GET", "/payments/balance", true},
		{"orders blocked from payments", "spiffe://zetashield.local/ns/default/sa/orders-service", "GET", "/payments/balance", false},
		{"payments blocked from orders", "spiffe://zetashield.local/ns/default/sa/payments-service", "GET", "/orders/list", false},
		{"orders blocked from inventory", "spiffe://zetashield.local/ns/default/sa/orders-service", "GET", "/inventory/status", false},
		{"frontend wrong method on orders", "spiffe://zetashield.local/ns/default/sa/frontend-service", "POST", "/orders/create", false},
		{"frontend delete on payments", "spiffe://zetashield.local/ns/default/sa/frontend-service", "DELETE", "/payments/x", false},
		{"unknown service", "spiffe://zetashield.local/ns/default/sa/attacker-service", "GET", "/orders/list", false},
		{"empty identity", "", "GET", "/orders/list", false},
		{"admin path probe", "spiffe://zetashield.local/ns/default/sa/frontend-service", "GET", "/admin/delete", false},
		{"root path probe", "spiffe://zetashield.local/ns/default/sa/frontend-service", "GET", "/", false},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			_, got := checkPolicy(tt.identity, tt.method, tt.path)
			if got != tt.want {
				t.Errorf("checkPolicy(%q, %q, %q) = %v, want %v",
					tt.identity, tt.method, tt.path, got, tt.want)
			}
		})
	}
}

func TestRouteFor(t *testing.T) {
	activeSnapshot.Store(nil)

	policy = PolicyConfig{
		Routes: map[string]string{
			"/orders/":    "http://127.0.0.1:9091",
			"/payments/":  "http://127.0.0.1:9092",
			"/inventory/": "http://127.0.0.1:9099",
		},
	}

	tests := []struct {
		name    string
		path    string
		wantURL string
		wantOK  bool
	}{
		{"orders route", "/orders/list", "http://127.0.0.1:9091", true},
		{"payments route", "/payments/balance", "http://127.0.0.1:9092", true},
		{"inventory route", "/inventory/status", "http://127.0.0.1:9099", true},
		{"unknown path", "/admin/delete", "", false},
		{"root path", "/", "", false},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			url, ok := routeFor(tt.path)
			if ok != tt.wantOK || url != tt.wantURL {
				t.Errorf("routeFor(%q) = (%q, %v), want (%q, %v)",
					tt.path, url, ok, tt.wantURL, tt.wantOK)
			}
		})
	}
}

// ---------- Track 1 Hardening Tests (New L7 & Defense Invariants) ----------

func TestPathTraversalRejection(t *testing.T) {
	unsafePaths := []string{
		"/orders/../admin",
		"/orders/%2e%2e/admin",
		"/orders/..",
		"/orders/..\\admin",
		"/orders\x00admin",
		"/payments/..%2fadmin",
	}

	for _, path := range unsafePaths {
		t.Run("unsafe_"+path, func(t *testing.T) {
			if isSafePath(path) {
				t.Errorf("isSafePath(%q) = true, want false (path traversal vulnerability!)", path)
			}
			if _, allowed := checkPolicy("spiffe://zetashield.local/ns/default/sa/frontend-service", "GET", path); allowed {
				t.Errorf("checkPolicy allowed unsafe path %q", path)
			}
			if _, routable := routeFor(path); routable {
				t.Errorf("routeFor routed unsafe path %q", path)
			}
		})
	}
}

func TestSegmentBoundaryPrefixMatching(t *testing.T) {
	policy = PolicyConfig{
		Rules: []PolicyRule{
			{Identity: "spiffe://zetashield.local/ns/default/sa/frontend-service", PathPrefix: "/orders", Methods: []string{"GET"}},
		},
		Routes: map[string]string{
			"/orders": "http://127.0.0.1:9091",
		},
	}
	activeSnapshot.Store(nil)

	// Legitimate paths under /orders
	if _, ok := checkPolicy("spiffe://zetashield.local/ns/default/sa/frontend-service", "GET", "/orders"); !ok {
		t.Errorf("expected /orders to be allowed")
	}
	if _, ok := checkPolicy("spiffe://zetashield.local/ns/default/sa/frontend-service", "GET", "/orders/list"); !ok {
		t.Errorf("expected /orders/list to be allowed")
	}

	// Sibling prefix bypass attempt (/orders-secret must NEVER match rule for /orders)
	if _, ok := checkPolicy("spiffe://zetashield.local/ns/default/sa/frontend-service", "GET", "/orders-secret"); ok {
		t.Errorf("CRITICAL: checkPolicy matched /orders-secret against /orders prefix rule!")
	}
	if _, ok := routeFor("/orders-secret"); ok {
		t.Errorf("CRITICAL: routeFor matched /orders-secret against /orders route!")
	}
}

func TestIdentityRevocationKillSwitch(t *testing.T) {
	identity := "spiffe://zetashield.local/ns/default/sa/compromised-service"

	snap := &GatewaySnapshot{
		Policy: PolicyConfig{
			Rules: []PolicyRule{
				{Identity: identity, PathPrefix: "/orders/", Methods: []string{"GET"}},
			},
			Routes: map[string]string{"/orders/": "http://127.0.0.1:9091"},
		},
		RevokedSet: map[string]bool{
			identity: true, // Static revocation in YAML
		},
		Proxies: make(map[string]*httputil.ReverseProxy),
	}
	activeSnapshot.Store(snap)

	// Verify static revocation
	matchedRule, allowed := checkPolicy(identity, "GET", "/orders/list")
	if allowed || matchedRule != "revoked" {
		t.Errorf("checkPolicy on statically revoked identity returned allowed=%v, matched=%q; want allowed=false, matched=revoked", allowed, matchedRule)
	}

	// Verify real-time dynamic revocation via sync.Map (Control Plane API Kill-Switch)
	activeIdentity := "spiffe://zetashield.local/ns/default/sa/valid-service"
	snap2 := &GatewaySnapshot{
		Policy: PolicyConfig{
			Rules: []PolicyRule{
				{Identity: activeIdentity, PathPrefix: "/orders/", Methods: []string{"GET"}},
			},
			Routes: map[string]string{"/orders/": "http://127.0.0.1:9091"},
		},
		RevokedSet: make(map[string]bool),
		Proxies:    make(map[string]*httputil.ReverseProxy),
	}
	activeSnapshot.Store(snap2)

	// Should be allowed initially
	if _, ok := checkPolicy(activeIdentity, "GET", "/orders/list"); !ok {
		t.Errorf("activeIdentity should be allowed before dynamic revocation")
	}

	// Admin executes 1-click revocation
	dynamicRevoked.Store(activeIdentity, true)
	defer dynamicRevoked.Delete(activeIdentity)

	matchedRule, allowed = checkPolicy(activeIdentity, "GET", "/orders/list")
	if allowed || matchedRule != "revoked" {
		t.Errorf("checkPolicy on dynamically revoked identity returned allowed=%v, matched=%q; want allowed=false, matched=revoked", allowed, matchedRule)
	}
}

func TestTokenBucketRateLimiter(t *testing.T) {
	tb := newTokenBucket(5, 5) // 5 tokens capacity, 5 refill/sec

	// Exhaust burst
	for i := 0; i < 5; i++ {
		if !tb.Allow() {
			t.Fatalf("token #%d should have been allowed from burst", i+1)
		}
	}

	// 6th request must be rate limited immediately
	if tb.Allow() {
		t.Errorf("request after burst exhausted should be rate limited")
	}

	// Sleep 250ms -> refills ~1.25 tokens
	time.Sleep(250 * time.Millisecond)
	if !tb.Allow() {
		t.Errorf("request after refill interval should be allowed")
	}
}

func TestCryptographicAuditHashChainVerification(t *testing.T) {
	tempDir := t.TempDir()
	logPath := filepath.Join(tempDir, "test_audit.log.jsonl")

	// Create and write 5 legitimate chained audit entries
	prevHash := GenesisHash
	file, err := os.Create(logPath)
	if err != nil {
		t.Fatalf("failed to create temp file: %v", err)
	}

	for i := uint64(1); i <= 5; i++ {
		entry := AuditEntry{
			Index:         i,
			Timestamp:     time.Now().UTC().Format(time.RFC3339),
			ClientIP:      "127.0.0.1",
			Identity:      "spiffe://zetashield.local/ns/default/sa/frontend-service",
			TargetBackend: "http://127.0.0.1:9091",
			Method:        "GET",
			Path:          "/orders/list",
			StatusCode:    200,
			Decision:      "ALLOW",
			Reason:        "matched allow rule",
			DurationUS:    450,
			PrevHash:      prevHash,
		}
		entry.EntryHash = computeEntryHash(entry)
		prevHash = entry.EntryHash

		bytes, _ := json.Marshal(entry)
		file.Write(bytes)
		file.WriteString("\n")
	}
	file.Close()

	// 1. Verify valid file
	count, err := VerifyAuditFile(logPath)
	if err != nil {
		t.Fatalf("VerifyAuditFile failed on pristine chain: %v", err)
	}
	if count != 5 {
		t.Errorf("expected 5 verified entries, got %d", count)
	}

	// 2. Tamper Test: Modify 1 single character
	tamperedPath := filepath.Join(tempDir, "tampered_audit.log.jsonl")
	data, _ := os.ReadFile(logPath)
	tamperedStr := string(data)
	tamperedStr = tamperedStr[:len(tamperedStr)/2] + "X" + tamperedStr[len(tamperedStr)/2+1:]
	os.WriteFile(tamperedPath, []byte(tamperedStr), 0644)

	// Verification MUST catch the tampering
	_, err = VerifyAuditFile(tamperedPath)
	if err == nil {
		t.Errorf("CRITICAL: VerifyAuditFile failed to detect tampered audit log!")
	} else {
		t.Logf("Successfully caught tampered audit record: %v", err)
	}
}

// ---------- Track 3 & 3.5 Enterprise Hardening Unit Tests ----------

func TestLearningModeAndAutoDiscovery(t *testing.T) {
	// 1. Verify Mode Toggle
	setActiveMode("learning")
	if getActiveMode() != "learning" {
		t.Fatalf("expected mode 'learning', got %s", getActiveMode())
	}
	defer setActiveMode("enforce")

	// 2. Discover unmapped flow
	testID := "spiffe://zetashield.local/ns/default/sa/test-discovery-service"
	recordDiscoveredRule(testID, "GET", "/payments/balance")
	recordDiscoveredRule(testID, "POST", "/payments/charge")

	discovered := getDiscoveredRules()
	found := false
	for _, r := range discovered {
		if r.Identity == testID && r.PathPrefix == "/payments/" {
			found = true
			if len(r.Methods) != 2 {
				t.Errorf("expected 2 methods discovered, got %v", r.Methods)
			}
		}
	}
	if !found {
		t.Errorf("failed to discover rule for %s", testID)
	}

	// 3. Security Invariant: Revoked identities are STILL blocked in Learning Mode
	dynamicRevoked.Store(testID, true)
	defer dynamicRevoked.Delete(testID)

	matchedRule, allowed := checkPolicy(testID, "GET", "/orders/list")
	if allowed || matchedRule != "revoked" {
		t.Errorf("SECURITY INVARIANT VIOLATED: Revoked identity must be blocked in learning mode! got allowed=%v, rule=%s", allowed, matchedRule)
	}

	// 4. Security Invariant: Path Traversal is STILL blocked in Learning Mode
	if isSafePath("/orders/../secret") {
		t.Errorf("SECURITY INVARIANT VIOLATED: Path traversal must be blocked regardless of mode!")
	}
}

func TestControlPlaneAdminTokenAuth(t *testing.T) {
	adminToken := "test-admin"

	// 1. Check checkAdminAuth unit logic
	req1 := httptest.NewRequest(http.MethodPost, "/api/v1/mode", nil)
	if checkAdminAuth(req1, adminToken) {
		t.Errorf("expected unauthenticated request to fail admin check")
	}

	req2 := httptest.NewRequest(http.MethodPost, "/api/v1/mode", nil)
	req2.Header.Set("X-ZetaShield-Admin-Token", "wrong-secret")
	if checkAdminAuth(req2, adminToken) {
		t.Errorf("expected wrong token to fail admin check")
	}

	req3 := httptest.NewRequest(http.MethodPost, "/api/v1/mode", nil)
	req3.Header.Set("X-ZetaShield-Admin-Token", adminToken)
	if !checkAdminAuth(req3, adminToken) {
		t.Errorf("expected valid X-ZetaShield-Admin-Token to pass admin check")
	}

	req4 := httptest.NewRequest(http.MethodPost, "/api/v1/mode", nil)
	req4.Header.Set("Authorization", "Bearer "+adminToken)
	if !checkAdminAuth(req4, adminToken) {
		t.Errorf("expected valid Bearer token to pass admin check")
	}

	// 2. Integration test against startControlServer handler
	tempDir := t.TempDir()
	t.Setenv("ZS_ADMIN_TOKEN", adminToken)
	setPolicyPath(filepath.Join(tempDir, "policy.yaml"))
	defer setPolicyPath("")
	auditFile := filepath.Join(tempDir, "control_audit.log.jsonl")
	srv := startControlServer(":0", auditFile, tempDir)
	defer srv.Close()

	// Unauthenticated POST /api/v1/revoke MUST return 401 Unauthorized
	body := bytes.NewBufferString(`{"identity":"frontend-service","action":"revoke"}`)
	unauthReq := httptest.NewRequest(http.MethodPost, "/api/v1/revoke", body)
	rec := httptest.NewRecorder()
	srv.Handler.ServeHTTP(rec, unauthReq)

	if rec.Code != http.StatusUnauthorized {
		t.Errorf("expected unauthenticated revoke to return 401, got %d", rec.Code)
	}
	if !strings.Contains(rec.Body.String(), "unauthorized") {
		t.Errorf("expected body to contain 'unauthorized', got %q", rec.Body.String())
	}

	// Authenticated POST /api/v1/revoke MUST return 200 OK
	authBody := bytes.NewBufferString(`{"identity":"frontend-service","action":"revoke"}`)
	authReq := httptest.NewRequest(http.MethodPost, "/api/v1/revoke", authBody)
	authReq.Header.Set("X-ZetaShield-Admin-Token", adminToken)
	recAuth := httptest.NewRecorder()
	srv.Handler.ServeHTTP(recAuth, authReq)

	if recAuth.Code != http.StatusOK {
		t.Errorf("expected authenticated revoke to return 200, got %d (%s)", recAuth.Code, recAuth.Body.String())
	}

	// Cleanup revocation
	dynamicRevoked.Delete("spiffe://zetashield.local/ns/default/sa/frontend-service")
}

func generateEphemeralTestCerts(t *testing.T, dir string) (certPath, keyPath, caPath string) {
	t.Helper()

	caKey, err := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	if err != nil {
		t.Fatalf("failed to generate ephemeral CA key: %v", err)
	}
	caSerial, _ := rand.Int(rand.Reader, new(big.Int).Lsh(big.NewInt(1), 62))
	caTmpl := &x509.Certificate{
		SerialNumber:          caSerial,
		Subject:               pkix.Name{CommonName: "ZetaShield Ephemeral Test CA"},
		NotBefore:             time.Now().Add(-1 * time.Minute),
		NotAfter:              time.Now().Add(24 * time.Hour),
		KeyUsage:              x509.KeyUsageCertSign | x509.KeyUsageCRLSign,
		BasicConstraintsValid: true,
		IsCA:                  true,
	}
	caDER, err := x509.CreateCertificate(rand.Reader, caTmpl, caTmpl, &caKey.PublicKey, caKey)
	if err != nil {
		t.Fatalf("failed to create ephemeral CA cert: %v", err)
	}
	caCert, _ := x509.ParseCertificate(caDER)

	caPath = filepath.Join(dir, "ca.pem")
	caPEM := pem.EncodeToMemory(&pem.Block{Type: "CERTIFICATE", Bytes: caDER})
	if err := os.WriteFile(caPath, caPEM, 0644); err != nil {
		t.Fatalf("failed to write ephemeral ca.pem: %v", err)
	}

	leafKey, err := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	if err != nil {
		t.Fatalf("failed to generate ephemeral leaf key: %v", err)
	}
	leafSerial, _ := rand.Int(rand.Reader, new(big.Int).Lsh(big.NewInt(1), 62))
	leafTmpl := &x509.Certificate{
		SerialNumber: leafSerial,
		Subject:      pkix.Name{CommonName: "proxy"},
		NotBefore:    time.Now().Add(-1 * time.Minute),
		NotAfter:     time.Now().Add(24 * time.Hour),
		KeyUsage:     x509.KeyUsageDigitalSignature | x509.KeyUsageKeyEncipherment,
		ExtKeyUsage:  []x509.ExtKeyUsage{x509.ExtKeyUsageServerAuth, x509.ExtKeyUsageClientAuth},
		DNSNames:     []string{"localhost", "zeta-gateway"},
		IPAddresses:  []net.IP{net.ParseIP("127.0.0.1")},
	}
	leafDER, err := x509.CreateCertificate(rand.Reader, leafTmpl, caCert, &leafKey.PublicKey, caKey)
	if err != nil {
		t.Fatalf("failed to sign ephemeral leaf cert: %v", err)
	}

	certPath = filepath.Join(dir, "proxy.pem")
	leafPEM := pem.EncodeToMemory(&pem.Block{Type: "CERTIFICATE", Bytes: leafDER})
	if err := os.WriteFile(certPath, leafPEM, 0644); err != nil {
		t.Fatalf("failed to write ephemeral proxy.pem: %v", err)
	}

	keyDER, err := x509.MarshalECPrivateKey(leafKey)
	if err != nil {
		t.Fatalf("failed to marshal ephemeral leaf key: %v", err)
	}
	keyPath = filepath.Join(dir, "proxy-key.pem")
	keyPEM := pem.EncodeToMemory(&pem.Block{Type: "EC PRIVATE KEY", Bytes: keyDER})
	if err := os.WriteFile(keyPath, keyPEM, 0600); err != nil {
		t.Fatalf("failed to write ephemeral proxy-key.pem: %v", err)
	}

	return certPath, keyPath, caPath
}

func TestAtomicTLSBundleReload(t *testing.T) {
	tempDir := t.TempDir()
	certPath, keyPath, caPath := generateEphemeralTestCerts(t, tempDir)
	defer activeTLSBundle.Store(nil)

	// 1. Test load valid ephemeral bundle (100% independent of ../certs/)
	bundle1, err := loadTLSBundle(certPath, keyPath, caPath)
	if err != nil {
		t.Fatalf("loadTLSBundle failed on valid ephemeral certs: %v", err)
	}
	if bundle1 == nil || bundle1.CAPool == nil {
		t.Fatalf("expected non-nil bundle and CAPool")
	}

	// 2. Test initial atomic swap
	activeTLSBundle.Store(bundle1)
	if loaded := activeTLSBundle.Load(); loaded != bundle1 {
		t.Errorf("atomic.Pointer mismatch on initial TLSBundle store")
	}

	// 3. Rotate/rewrite a second valid ephemeral cert into tempDir and atomically reload
	certPath2, keyPath2, caPath2 := generateEphemeralTestCerts(t, tempDir)
	bundle2, err := loadTLSBundle(certPath2, keyPath2, caPath2)
	if err != nil {
		t.Fatalf("loadTLSBundle failed on rotated ephemeral certs: %v", err)
	}
	activeTLSBundle.Store(bundle2)
	if loaded := activeTLSBundle.Load(); loaded != bundle2 || loaded == bundle1 {
		t.Errorf("expected activeTLSBundle to update atomically to rotated bundle2")
	}

	// 4. Corrupt cert file on disk -> error returned, previous activeTLSBundle remains intact
	if err := os.WriteFile(certPath2, []byte("-----BEGIN CERTIFICATE-----\ncorrupted\n"), 0644); err != nil {
		t.Fatalf("failed to write corrupt cert: %v", err)
	}
	if _, err := loadTLSBundle(certPath2, keyPath2, caPath2); err == nil {
		t.Errorf("expected error when loading corrupted cert, got nil")
	}
	if activeTLSBundle.Load() != bundle2 {
		t.Errorf("activeTLSBundle should remain intact (bundle2) when candidate load fails")
	}

	// 5. Missing file -> error returned, activeTLSBundle remains intact
	if _, err := loadTLSBundle(filepath.Join(tempDir, "missing.pem"), keyPath2, caPath2); err == nil {
		t.Errorf("expected error on non-existent cert, got nil")
	}
	if activeTLSBundle.Load() != bundle2 {
		t.Errorf("activeTLSBundle should remain untouched when a candidate file is missing")
	}
}

// ---------- Track 4A Control Plane Policy Push & 1-Click Promotion Tests ----------

func TestControlPlanePolicyPushAndValidation(t *testing.T) {
	tempDir := t.TempDir()
	tempPolicyPath := filepath.Join(tempDir, "policy.yaml")
	auditFile := filepath.Join(tempDir, "policy_push_audit.log.jsonl")

	initialYAML := `version: "1.0"
routes:
  /orders/: http://127.0.0.1:9091
  /payments/: http://127.0.0.1:9092
rules:
  - identity: spiffe://zetashield.local/ns/default/sa/frontend-service
    path_prefix: /orders/
    methods: [GET]
`
	if err := os.WriteFile(tempPolicyPath, []byte(initialYAML), 0644); err != nil {
		t.Fatalf("failed to write temp policy: %v", err)
	}
	if err := loadPolicy(tempPolicyPath); err != nil {
		t.Fatalf("loadPolicy failed: %v", err)
	}
	defer func() {
		setPolicyPath("")
		activeSnapshot.Store(nil)
	}()

	adminToken := "test-admin"
	t.Setenv("ZS_ADMIN_TOKEN", adminToken)
	srv := startControlServer(":0", auditFile, tempDir)
	defer srv.Close()

	// 1. GET /api/v1/policy returns serialized active policy
	getReq := httptest.NewRequest(http.MethodGet, "/api/v1/policy", nil)
	getRec := httptest.NewRecorder()
	srv.Handler.ServeHTTP(getRec, getReq)
	if getRec.Code != http.StatusOK {
		t.Fatalf("GET /api/v1/policy failed: %d (%s)", getRec.Code, getRec.Body.String())
	}
	var getResp struct {
		YAML        string `json:"yaml"`
		RoutesCount int    `json:"routes_count"`
		RulesCount  int    `json:"rules_count"`
	}
	if err := json.Unmarshal(getRec.Body.Bytes(), &getResp); err != nil {
		t.Fatalf("invalid JSON from GET /api/v1/policy: %v", err)
	}
	if getResp.RoutesCount != 2 || getResp.RulesCount != 1 {
		t.Errorf("expected 2 routes and 1 rule, got %d routes and %d rules", getResp.RoutesCount, getResp.RulesCount)
	}

	// 2. Unauthenticated POST /api/v1/policy MUST return 401
	unauthReq := httptest.NewRequest(http.MethodPost, "/api/v1/policy", bytes.NewBufferString(`{"yaml":"version: '1.0'"}`))
	unauthRec := httptest.NewRecorder()
	srv.Handler.ServeHTTP(unauthRec, unauthReq)
	if unauthRec.Code != http.StatusUnauthorized {
		t.Errorf("expected unauthenticated POST /api/v1/policy -> 401, got %d", unauthRec.Code)
	}

	// 3. Malformed YAML MUST return 400 and retain previous policy
	badPayload, _ := json.Marshal(map[string]string{"yaml": "routes: [not_a_map\nrules: :::invalid"})
	badReq := httptest.NewRequest(http.MethodPost, "/api/v1/policy", bytes.NewReader(badPayload))
	badReq.Header.Set("Content-Type", "application/json")
	badReq.Header.Set("X-ZetaShield-Admin-Token", adminToken)
	badRec := httptest.NewRecorder()
	srv.Handler.ServeHTTP(badRec, badReq)
	if badRec.Code != http.StatusBadRequest {
		t.Errorf("expected malformed YAML -> 400, got %d (%s)", badRec.Code, badRec.Body.String())
	}
	if _, ok := checkPolicy("spiffe://zetashield.local/ns/default/sa/frontend-service", "GET", "/orders/list"); !ok {
		t.Errorf("previous active policy was corrupted after malformed YAML push")
	}

	// 4. Valid YAML hot-swap succeeds, enforces new rule, and persists to disk
	updatedYAML := `version: "1.0"
routes:
  /orders/: http://127.0.0.1:9091
  /payments/: http://127.0.0.1:9092
rules:
  - identity: spiffe://zetashield.local/ns/default/sa/frontend-service
    path_prefix: /orders/
    methods: [GET]
  - identity: spiffe://zetashield.local/ns/default/sa/orders-service
    path_prefix: /payments/
    methods: [GET]
`
	validPayload, _ := json.Marshal(map[string]string{"yaml": updatedYAML})
	okReq := httptest.NewRequest(http.MethodPost, "/api/v1/policy", bytes.NewReader(validPayload))
	okReq.Header.Set("Content-Type", "application/json")
	okReq.Header.Set("X-ZetaShield-Admin-Token", adminToken)
	okRec := httptest.NewRecorder()
	srv.Handler.ServeHTTP(okRec, okReq)
	if okRec.Code != http.StatusOK {
		t.Fatalf("expected valid YAML push -> 200, got %d (%s)", okRec.Code, okRec.Body.String())
	}

	if _, ok := checkPolicy("spiffe://zetashield.local/ns/default/sa/orders-service", "GET", "/payments/balance"); !ok {
		t.Errorf("newly pushed policy rule was not enforced immediately")
	}

	persistedBytes, err := os.ReadFile(tempPolicyPath)
	if err != nil {
		t.Fatalf("failed to read persisted policy file: %v", err)
	}
	if !strings.Contains(string(persistedBytes), "orders-service") || !strings.Contains(string(persistedBytes), "/payments/") {
		t.Errorf("persisted policy file on disk does not contain updated rule:\n%s", string(persistedBytes))
	}
}

func TestControlPlaneApproveDiscoveredRule(t *testing.T) {
	tempDir := t.TempDir()
	tempPolicyPath := filepath.Join(tempDir, "policy.yaml")
	auditFile := filepath.Join(tempDir, "approve_audit.log.jsonl")

	initialYAML := `version: "1.0"
routes:
  /orders/: http://127.0.0.1:9091
  /payments/: http://127.0.0.1:9092
rules:
  - identity: spiffe://zetashield.local/ns/default/sa/frontend-service
    path_prefix: /orders/
    methods: [GET]
`
	if err := os.WriteFile(tempPolicyPath, []byte(initialYAML), 0644); err != nil {
		t.Fatalf("failed to write temp policy: %v", err)
	}
	if err := loadPolicy(tempPolicyPath); err != nil {
		t.Fatalf("loadPolicy failed: %v", err)
	}
	defer func() {
		setPolicyPath("")
		setActiveMode("enforce")
		activeSnapshot.Store(nil)
	}()

	ordersID := "spiffe://zetashield.local/ns/default/sa/orders-service"
	if _, ok := checkPolicy(ordersID, "GET", "/payments/balance"); ok {
		t.Fatalf("orders-service should be denied from /payments/ before approval")
	}

	// Switch to Learning Mode and record discovered unmapped flow
	setActiveMode("learning")
	recordDiscoveredRule(ordersID, "GET", "/payments/balance")

	adminToken := "test-admin"
	t.Setenv("ZS_ADMIN_TOKEN", adminToken)
	srv := startControlServer(":0", auditFile, tempDir)
	defer srv.Close()

	// Approve via Control Plane API using short identity name
	approveBody := bytes.NewBufferString(`{"identity":"orders-service","path_prefix":"/payments/","methods":["GET"]}`)
	req := httptest.NewRequest(http.MethodPost, "/api/v1/policy/approve", approveBody)
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("X-ZetaShield-Admin-Token", adminToken)
	rec := httptest.NewRecorder()
	srv.Handler.ServeHTTP(rec, req)

	if rec.Code != http.StatusOK {
		t.Fatalf("expected POST /api/v1/policy/approve -> 200, got %d (%s)", rec.Code, rec.Body.String())
	}

	// Verify activeMode remained "learning" during rule promotion
	if getActiveMode() != "learning" {
		t.Errorf("expected active mode to stay 'learning' during approve, got %q", getActiveMode())
	}

	// Switch back to enforce mode and confirm promoted flow is now ALLOW
	setActiveMode("enforce")
	if _, ok := checkPolicy(ordersID, "GET", "/payments/balance"); !ok {
		t.Errorf("expected orders-service GET /payments/balance to be ALLOW after promotion")
	}

	// Confirm discovered flow was removed from discovery list
	for _, dr := range getDiscoveredRules() {
		if dr.Identity == ordersID && dr.PathPrefix == "/payments/" {
			t.Errorf("promoted rule should be cleared from discoveredRules")
		}
	}

	// Reload from disk to prove durability
	if err := loadPolicy(tempPolicyPath); err != nil {
		t.Fatalf("failed to reload persisted policy from disk: %v", err)
	}
	if _, ok := checkPolicy(ordersID, "GET", "/payments/balance"); !ok {
		t.Errorf("promoted rule missing after reloading persisted policy from disk")
	}
}

func TestControlPlaneMicroCAPassthrough(t *testing.T) {
	// 1. Live mock CA server
	mockCA := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path == "/ca/v1/health" {
			w.Header().Set("Content-Type", "application/json")
			w.Header().Set("Access-Control-Allow-Origin", "*")
			_, _ = w.Write([]byte(`{"status":"ok","ca_subject":"ZetaShield Root CA"}`))
			return
		}
		http.NotFound(w, r)
	}))

	tempDir := t.TempDir()
	auditFile := filepath.Join(tempDir, "ca_proxy_audit.log.jsonl")
	t.Setenv("ZS_CA_SERVER_URL", mockCA.URL)
	srv := startControlServer(":0", auditFile, tempDir)
	defer srv.Close()

	req := httptest.NewRequest(http.MethodGet, "/api/v1/ca/health", nil)
	rec := httptest.NewRecorder()
	srv.Handler.ServeHTTP(rec, req)

	if rec.Code != http.StatusOK {
		t.Fatalf("expected /api/v1/ca/health -> 200, got %d (%s)", rec.Code, rec.Body.String())
	}
	if !strings.Contains(rec.Body.String(), "ZetaShield Root CA") {
		t.Errorf("unexpected CA passthrough response body: %s", rec.Body.String())
	}
	if len(rec.Header().Values("Access-Control-Allow-Origin")) != 1 {
		t.Errorf("expected deduplicated CORS header count 1, got %v", rec.Header().Values("Access-Control-Allow-Origin"))
	}

	// 2. When CA server is offline -> fail closed cleanly with 503 {"error":"CA server offline"}
	mockCA.Close()
	offlineReq := httptest.NewRequest(http.MethodGet, "/api/v1/ca/health", nil)
	offlineRec := httptest.NewRecorder()
	srv.Handler.ServeHTTP(offlineRec, offlineReq)
	if offlineRec.Code != http.StatusServiceUnavailable {
		t.Errorf("expected 503 when CA offline, got %d", offlineRec.Code)
	}
	if !strings.Contains(offlineRec.Body.String(), "CA server offline") {
		t.Errorf("expected 'CA server offline' error JSON, got %s", offlineRec.Body.String())
	}
}
