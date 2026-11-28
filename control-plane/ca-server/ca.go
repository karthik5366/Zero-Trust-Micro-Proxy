package main

import (
	"crypto"
	"crypto/rand"
	"crypto/rsa"
	"crypto/subtle"
	"crypto/x509"
	"crypto/x509/pkix"
	"encoding/hex"
	"encoding/json"
	"encoding/pem"
	"errors"
	"fmt"
	"math/big"
	"net"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"time"
)

const spiffePrefix = "spiffe://zetashield.local/ns/default/sa/"

// Config configures the ZetaShield Micro-CA & Workload Attestation Server.
type Config struct {
	CACertPath         string
	CAKeyPath          string
	AutoInitCA         bool
	AdminToken         string
	GatewayControlURL  string
	DefaultTokenWindow time.Duration
	DefaultTTLHours    int
}

// JoinToken represents a single-use bootstrap workload attestation token.
type JoinToken struct {
	Token       string    `json:"token"`
	ServiceName string    `json:"service"`
	SpiffeURI   string    `json:"spiffe_id"`
	TTLHours    int       `json:"ttl_hours"`
	ExpiresAt   time.Time `json:"expires_at"`
	ExtraDNS    []string  `json:"extra_dns,omitempty"`
	ExtraIPs    []string  `json:"extra_ips,omitempty"`
}

// IssuedRecord tracks every SVID signed by the Micro-CA for audit & dashboard visibility.
type IssuedRecord struct {
	Serial          string    `json:"serial"`
	SpiffeID        string    `json:"spiffe_id"`
	Service         string    `json:"service"`
	IssuedAt        string    `json:"issued_at"`
	ExpiresAt       string    `json:"expires_at"`
	ExpiresAtTime   time.Time `json:"-"`
	TTLRemainingSec int64     `json:"ttl_remaining_sec"`
	Type            string    `json:"type"` // "bootstrap" or "renewal"
}

// CAServer implements a zero-dependency SPIFFE-aware PKI & attestation server.
type CAServer struct {
	cfg       Config
	caCert    *x509.Certificate
	caKey     crypto.Signer
	caCertPEM []byte
	caPool    *x509.CertPool

	mu     sync.Mutex
	tokens map[string]JoinToken
	issued []IssuedRecord

	httpClient *http.Client
}

// NewCAServer loads (or optionally initializes) the Root CA and constructs a CAServer.
func NewCAServer(cfg Config) (*CAServer, error) {
	if cfg.DefaultTokenWindow <= 0 {
		cfg.DefaultTokenWindow = 5 * time.Minute
	}
	if cfg.DefaultTTLHours <= 0 {
		cfg.DefaultTTLHours = 24
	}

	if cfg.AutoInitCA {
		if _, err := os.Stat(cfg.CACertPath); errors.Is(err, os.ErrNotExist) {
			if err := initRootCA(cfg.CACertPath, cfg.CAKeyPath); err != nil {
				return nil, fmt.Errorf("auto-init root CA failed: %w", err)
			}
		}
	}

	caCertPEM, err := os.ReadFile(cfg.CACertPath)
	if err != nil {
		return nil, fmt.Errorf("read CA certificate %s: %w", cfg.CACertPath, err)
	}
	block, _ := pem.Decode(caCertPEM)
	if block == nil || block.Type != "CERTIFICATE" {
		return nil, fmt.Errorf("invalid CA certificate PEM in %s", cfg.CACertPath)
	}
	caCert, err := x509.ParseCertificate(block.Bytes)
	if err != nil {
		return nil, fmt.Errorf("parse CA certificate: %w", err)
	}

	caKeyPEM, err := os.ReadFile(cfg.CAKeyPath)
	if err != nil {
		return nil, fmt.Errorf("read CA private key %s: %w", cfg.CAKeyPath, err)
	}
	caKey, err := parsePrivateKeyPEM(caKeyPEM)
	if err != nil {
		return nil, fmt.Errorf("parse CA private key: %w", err)
	}

	pool := x509.NewCertPool()
	pool.AddCert(caCert)

	return &CAServer{
		cfg:        cfg,
		caCert:     caCert,
		caKey:      caKey,
		caCertPEM:  caCertPEM,
		caPool:     pool,
		tokens:     make(map[string]JoinToken),
		httpClient: &http.Client{Timeout: 2 * time.Second},
	}, nil
}

func initRootCA(certPath, keyPath string) error {
	key, err := rsa.GenerateKey(rand.Reader, 4096)
	if err != nil {
		return err
	}
	serial, err := randomSerial()
	if err != nil {
		return err
	}
	now := time.Now().UTC()
	tmpl := &x509.Certificate{
		SerialNumber:          serial,
		Subject:               pkix.Name{CommonName: "ZetaShield Root CA"},
		NotBefore:             now.Add(-1 * time.Minute),
		NotAfter:              now.Add(3650 * 24 * time.Hour),
		KeyUsage:              x509.KeyUsageCertSign | x509.KeyUsageCRLSign,
		BasicConstraintsValid: true,
		IsCA:                  true,
	}
	der, err := x509.CreateCertificate(rand.Reader, tmpl, tmpl, &key.PublicKey, key)
	if err != nil {
		return err
	}

	if err := os.MkdirAll(filepath.Dir(certPath), 0755); err != nil {
		return err
	}
	if err := os.MkdirAll(filepath.Dir(keyPath), 0755); err != nil {
		return err
	}

	certPEM := pem.EncodeToMemory(&pem.Block{Type: "CERTIFICATE", Bytes: der})
	if err := os.WriteFile(certPath, certPEM, 0644); err != nil {
		return err
	}

	keyDER, err := x509.MarshalPKCS8PrivateKey(key)
	if err != nil {
		return err
	}
	keyPEM := pem.EncodeToMemory(&pem.Block{Type: "PRIVATE KEY", Bytes: keyDER})
	return os.WriteFile(keyPath, keyPEM, 0600)
}

func parsePrivateKeyPEM(keyPEM []byte) (crypto.Signer, error) {
	block, _ := pem.Decode(keyPEM)
	if block == nil {
		return nil, fmt.Errorf("no PEM block found")
	}
	if k, err := x509.ParsePKCS8PrivateKey(block.Bytes); err == nil {
		signer, ok := k.(crypto.Signer)
		if !ok {
			return nil, fmt.Errorf("PKCS#8 key does not implement crypto.Signer")
		}
		return signer, nil
	}
	if k, err := x509.ParsePKCS1PrivateKey(block.Bytes); err == nil {
		return k, nil
	}
	if k, err := x509.ParseECPrivateKey(block.Bytes); err == nil {
		return k, nil
	}
	return nil, fmt.Errorf("unsupported private key format %q", block.Type)
}

func randomSerial() (*big.Int, error) {
	b := make([]byte, 16)
	if _, err := rand.Read(b); err != nil {
		return nil, err
	}
	b[0] &= 0x7F // Ensure non-negative ASN.1 INTEGER
	if b[0] == 0 {
		b[0] = 0x01
	}
	return new(big.Int).SetBytes(b), nil
}

func normalizeServiceAndSPIFFE(raw string) (serviceName, spiffeURI string, err error) {
	s := strings.TrimSpace(raw)
	if s == "" {
		return "", "", fmt.Errorf("service identity cannot be empty")
	}
	if strings.HasPrefix(s, spiffePrefix) {
		serviceName = strings.TrimPrefix(s, spiffePrefix)
		spiffeURI = s
	} else if strings.HasPrefix(s, "spiffe://") {
		idx := strings.LastIndex(s, "/")
		if idx < 0 || idx == len(s)-1 {
			return "", "", fmt.Errorf("invalid SPIFFE URI %q", s)
		}
		serviceName = s[idx+1:]
		spiffeURI = s
	} else {
		serviceName = s
		spiffeURI = spiffePrefix + s
	}

	if serviceName == "" || strings.ContainsAny(serviceName, " /\\..\t\n\r") {
		return "", "", fmt.Errorf("invalid service name %q", serviceName)
	}
	if _, err := url.Parse(spiffeURI); err != nil {
		return "", "", fmt.Errorf("invalid SPIFFE URI %q: %w", spiffeURI, err)
	}
	return serviceName, spiffeURI, nil
}

func checkAdminAuth(r *http.Request, adminToken string) bool {
	if adminToken == "" {
		return true
	}
	token := r.Header.Get("X-ZetaShield-Admin-Token")
	if token != "" && subtle.ConstantTimeCompare([]byte(token), []byte(adminToken)) == 1 {
		return true
	}
	authHeader := r.Header.Get("Authorization")
	if strings.HasPrefix(authHeader, "Bearer ") {
		bearer := strings.TrimPrefix(authHeader, "Bearer ")
		if subtle.ConstantTimeCompare([]byte(bearer), []byte(adminToken)) == 1 {
			return true
		}
	}
	return false
}

func writeJSON(w http.ResponseWriter, status int, payload any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	json.NewEncoder(w).Encode(payload)
}

func writeErr(w http.ResponseWriter, status int, msg string) {
	writeJSON(w, status, map[string]string{"error": msg})
}

func enableCORS(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Access-Control-Allow-Origin", "*")
		w.Header().Set("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
		w.Header().Set("Access-Control-Allow-Headers", "Content-Type, Authorization, X-ZetaShield-Admin-Token")
		if r.Method == http.MethodOptions {
			w.WriteHeader(http.StatusOK)
			return
		}
		next.ServeHTTP(w, r)
	})
}

// Handler returns the HTTP router for all /ca/v1/* endpoints.
func (s *CAServer) Handler() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("/ca/v1/health", s.handleHealth)
	mux.HandleFunc("/ca/v1/tokens", s.handleMintToken)
	mux.HandleFunc("/ca/v1/sign", s.handleSign)
	mux.HandleFunc("/ca/v1/renew", s.handleRenew)
	mux.HandleFunc("/ca/v1/issued", s.handleIssued)
	return enableCORS(mux)
}

func (s *CAServer) handleHealth(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodGet {
		http.Error(w, "method not allowed", http.StatusMethodNotAllowed)
		return
	}
	s.mu.Lock()
	activeTokens := len(s.tokens)
	issuedCount := len(s.issued)
	s.mu.Unlock()

	writeJSON(w, http.StatusOK, map[string]any{
		"status":        "ok",
		"ca_subject":    s.caCert.Subject.CommonName,
		"ca_expires_at": s.caCert.NotAfter.UTC().Format(time.RFC3339),
		"active_tokens": activeTokens,
		"issued_count":  issuedCount,
	})
}

func (s *CAServer) handleMintToken(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		http.Error(w, "method not allowed", http.StatusMethodNotAllowed)
		return
	}
	if !checkAdminAuth(r, s.cfg.AdminToken) {
		writeErr(w, http.StatusUnauthorized, "unauthorized: invalid or missing admin token")
		return
	}

	var req struct {
		Service  string   `json:"service"`
		TTLHours int      `json:"ttl_hours"`
		ExtraDNS []string `json:"extra_dns"`
		ExtraIPs []string `json:"extra_ips"`
	}
	if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
		writeErr(w, http.StatusBadRequest, "invalid JSON payload")
		return
	}

	serviceName, spiffeURI, err := normalizeServiceAndSPIFFE(req.Service)
	if err != nil {
		writeErr(w, http.StatusBadRequest, err.Error())
		return
	}

	for _, rawIP := range req.ExtraIPs {
		if net.ParseIP(strings.TrimSpace(rawIP)) == nil {
			writeErr(w, http.StatusBadRequest, fmt.Sprintf("invalid IP SAN %q", rawIP))
			return
		}
	}

	ttlHours := req.TTLHours
	if ttlHours <= 0 {
		ttlHours = s.cfg.DefaultTTLHours
	}
	if ttlHours > 8760 {
		ttlHours = 8760
	}

	rawTokenBytes := make([]byte, 32)
	if _, err := rand.Read(rawTokenBytes); err != nil {
		writeErr(w, http.StatusInternalServerError, "entropy generation failed")
		return
	}
	tokenStr := "zs_join_" + hex.EncodeToString(rawTokenBytes)
	expiresAt := time.Now().UTC().Add(s.cfg.DefaultTokenWindow)

	tok := JoinToken{
		Token:       tokenStr,
		ServiceName: serviceName,
		SpiffeURI:   spiffeURI,
		TTLHours:    ttlHours,
		ExpiresAt:   expiresAt,
		ExtraDNS:    req.ExtraDNS,
		ExtraIPs:    req.ExtraIPs,
	}

	s.mu.Lock()
	s.tokens[tokenStr] = tok
	s.mu.Unlock()

	writeJSON(w, http.StatusOK, map[string]any{
		"token":      tok.Token,
		"service":    tok.ServiceName,
		"spiffe_id":  tok.SpiffeURI,
		"ttl_hours":  tok.TTLHours,
		"expires_at": tok.ExpiresAt.Format(time.RFC3339),
	})
}

func (s *CAServer) handleSign(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		http.Error(w, "method not allowed", http.StatusMethodNotAllowed)
		return
	}

	var req struct {
		Token  string `json:"token"`
		CSRPEM string `json:"csr_pem"`
	}
	if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
		writeErr(w, http.StatusBadRequest, "invalid JSON payload")
		return
	}

	tokenStr := strings.TrimSpace(req.Token)
	if tokenStr == "" {
		writeErr(w, http.StatusUnauthorized, "join token is required")
		return
	}

	// Atomic single-use burn BEFORE CSR parsing/signing so replay races always fail closed.
	s.mu.Lock()
	tok, exists := s.tokens[tokenStr]
	if exists {
		delete(s.tokens, tokenStr)
	}
	s.mu.Unlock()

	if !exists {
		writeErr(w, http.StatusUnauthorized, "invalid or already consumed join token")
		return
	}
	if time.Now().UTC().After(tok.ExpiresAt) {
		writeErr(w, http.StatusUnauthorized, "join token has expired")
		return
	}

	csr, err := parseAndVerifyCSR(req.CSRPEM)
	if err != nil {
		writeErr(w, http.StatusBadRequest, err.Error())
		return
	}

	certPEM, rec, err := s.signSVID(csr, tok.ServiceName, tok.SpiffeURI, tok.ExtraDNS, tok.ExtraIPs, tok.TTLHours, "bootstrap")
	if err != nil {
		writeErr(w, http.StatusInternalServerError, err.Error())
		return
	}

	writeJSON(w, http.StatusOK, map[string]any{
		"cert_pem":   string(certPEM),
		"ca_pem":     string(s.caCertPEM),
		"spiffe_id":  rec.SpiffeID,
		"service":    rec.Service,
		"serial":     rec.Serial,
		"issued_at":  rec.IssuedAt,
		"expires_at": rec.ExpiresAt,
	})
}

func (s *CAServer) handleRenew(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		http.Error(w, "method not allowed", http.StatusMethodNotAllowed)
		return
	}

	var req struct {
		CurrentCertPEM string `json:"current_cert_pem"`
		CSRPEM         string `json:"csr_pem"`
	}
	if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
		writeErr(w, http.StatusBadRequest, "invalid JSON payload")
		return
	}

	block, _ := pem.Decode([]byte(req.CurrentCertPEM))
	if block == nil || block.Type != "CERTIFICATE" {
		writeErr(w, http.StatusUnauthorized, "invalid current_cert_pem")
		return
	}
	currentCert, err := x509.ParseCertificate(block.Bytes)
	if err != nil {
		writeErr(w, http.StatusUnauthorized, fmt.Sprintf("malformed certificate: %v", err))
		return
	}

	// Verify certificate chains to this Root CA and is currently within validity window
	verifyOpts := x509.VerifyOptions{
		Roots:       s.caPool,
		CurrentTime: time.Now().UTC(),
		KeyUsages:   []x509.ExtKeyUsage{x509.ExtKeyUsageAny},
	}
	if _, err := currentCert.Verify(verifyOpts); err != nil {
		writeErr(w, http.StatusUnauthorized, fmt.Sprintf("certificate verification failed: %v", err))
		return
	}

	if len(currentCert.URIs) == 0 || !strings.HasPrefix(currentCert.URIs[0].String(), "spiffe://") {
		writeErr(w, http.StatusUnauthorized, "certificate lacks valid SPIFFE URI SAN")
		return
	}
	attestedSPIFFE := currentCert.URIs[0].String()
	serviceName, _, err := normalizeServiceAndSPIFFE(attestedSPIFFE)
	if err != nil {
		writeErr(w, http.StatusUnauthorized, err.Error())
		return
	}

	// Revocation-aware renewal guard against live Data Plane Control API
	if revoked, statusCode, revErr := s.isIdentityRevoked(attestedSPIFFE, serviceName); revErr != nil {
		writeErr(w, statusCode, revErr.Error())
		return
	} else if revoked {
		writeErr(w, http.StatusForbidden, "identity is revoked: renewal denied")
		return
	}

	csr, err := parseAndVerifyCSR(req.CSRPEM)
	if err != nil {
		writeErr(w, http.StatusBadRequest, err.Error())
		return
	}

	var extraIPs []string
	for _, ip := range currentCert.IPAddresses {
		extraIPs = append(extraIPs, ip.String())
	}

	certPEM, rec, err := s.signSVID(csr, serviceName, attestedSPIFFE, currentCert.DNSNames, extraIPs, s.cfg.DefaultTTLHours, "renewal")
	if err != nil {
		writeErr(w, http.StatusInternalServerError, err.Error())
		return
	}

	writeJSON(w, http.StatusOK, map[string]any{
		"cert_pem":   string(certPEM),
		"ca_pem":     string(s.caCertPEM),
		"spiffe_id":  rec.SpiffeID,
		"service":    rec.Service,
		"serial":     rec.Serial,
		"issued_at":  rec.IssuedAt,
		"expires_at": rec.ExpiresAt,
	})
}

func (s *CAServer) handleIssued(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodGet {
		http.Error(w, "method not allowed", http.StatusMethodNotAllowed)
		return
	}
	if !checkAdminAuth(r, s.cfg.AdminToken) {
		writeErr(w, http.StatusUnauthorized, "unauthorized: invalid or missing admin token")
		return
	}

	now := time.Now().UTC()
	s.mu.Lock()
	out := make([]IssuedRecord, 0, len(s.issued))
	for i := len(s.issued) - 1; i >= 0; i-- {
		rec := s.issued[i]
		rem := int64(rec.ExpiresAtTime.Sub(now).Seconds())
		if rem < 0 {
			rem = 0
		}
		rec.TTLRemainingSec = rem
		out = append(out, rec)
	}
	s.mu.Unlock()

	writeJSON(w, http.StatusOK, map[string]any{
		"issued": out,
		"count":  len(out),
	})
}

func (s *CAServer) isIdentityRevoked(spiffeID, shortName string) (bool, int, error) {
	if strings.TrimSpace(s.cfg.GatewayControlURL) == "" {
		return false, http.StatusOK, nil
	}

	statusURL := strings.TrimRight(s.cfg.GatewayControlURL, "/") + "/api/v1/status"
	resp, err := s.httpClient.Get(statusURL)
	if err != nil {
		return false, http.StatusServiceUnavailable, fmt.Errorf("gateway revocation check unavailable: %w", err)
	}
	defer resp.Body.Close()

	if resp.StatusCode != http.StatusOK {
		return false, http.StatusServiceUnavailable, fmt.Errorf("gateway status returned HTTP %d", resp.StatusCode)
	}

	var statusPayload struct {
		RevokedIdentities []string `json:"revoked_identities"`
	}
	if err := json.NewDecoder(resp.Body).Decode(&statusPayload); err != nil {
		return false, http.StatusServiceUnavailable, fmt.Errorf("invalid gateway status JSON: %w", err)
	}

	for _, r := range statusPayload.RevokedIdentities {
		trimmed := strings.TrimSpace(r)
		if trimmed == spiffeID || trimmed == shortName {
			return true, http.StatusForbidden, nil
		}
	}
	return false, http.StatusOK, nil
}

func parseAndVerifyCSR(csrPEM string) (*x509.CertificateRequest, error) {
	block, _ := pem.Decode([]byte(csrPEM))
	if block == nil || block.Type != "CERTIFICATE REQUEST" {
		return nil, fmt.Errorf("invalid CSR PEM (expected CERTIFICATE REQUEST)")
	}
	csr, err := x509.ParseCertificateRequest(block.Bytes)
	if err != nil {
		return nil, fmt.Errorf("failed to parse CSR: %w", err)
	}
	if err := csr.CheckSignature(); err != nil {
		return nil, fmt.Errorf("CSR Proof-of-Possession signature check failed: %w", err)
	}
	return csr, nil
}

func (s *CAServer) signSVID(
	csr *x509.CertificateRequest,
	serviceName string,
	attestedSPIFFE string,
	extraDNS []string,
	extraIPs []string,
	ttlHours int,
	issueType string,
) ([]byte, IssuedRecord, error) {
	spiffeURL, err := url.Parse(attestedSPIFFE)
	if err != nil {
		return nil, IssuedRecord{}, fmt.Errorf("invalid SPIFFE URI %q: %w", attestedSPIFFE, err)
	}

	var parsedIPs []net.IP
	for _, rawIP := range extraIPs {
		if ip := net.ParseIP(strings.TrimSpace(rawIP)); ip != nil {
			parsedIPs = append(parsedIPs, ip)
		}
	}

	serialNum, err := randomSerial()
	if err != nil {
		return nil, IssuedRecord{}, fmt.Errorf("serial generation failed: %w", err)
	}

	now := time.Now().UTC()
	notBefore := now.Add(-1 * time.Minute)
	notAfter := now.Add(time.Duration(ttlHours) * time.Hour)

	// Strict Anti-Spoofing: All Subject/SAN fields come exclusively from server-attested
	// token/certificate metadata; any spoofed SAN/Subject inside csr is completely ignored.
	tmpl := &x509.Certificate{
		SerialNumber:          serialNum,
		Subject:               pkix.Name{CommonName: serviceName},
		NotBefore:             notBefore,
		NotAfter:              notAfter,
		KeyUsage:              x509.KeyUsageDigitalSignature | x509.KeyUsageKeyEncipherment,
		ExtKeyUsage:           []x509.ExtKeyUsage{x509.ExtKeyUsageClientAuth, x509.ExtKeyUsageServerAuth},
		BasicConstraintsValid: true,
		URIs:                  []*url.URL{spiffeURL},
		DNSNames:              extraDNS,
		IPAddresses:           parsedIPs,
	}

	derBytes, err := x509.CreateCertificate(rand.Reader, tmpl, s.caCert, csr.PublicKey, s.caKey)
	if err != nil {
		return nil, IssuedRecord{}, fmt.Errorf("certificate signing failed: %w", err)
	}

	certPEM := pem.EncodeToMemory(&pem.Block{Type: "CERTIFICATE", Bytes: derBytes})
	serialHex := fmt.Sprintf("%x", serialNum)

	rec := IssuedRecord{
		Serial:        serialHex,
		SpiffeID:      attestedSPIFFE,
		Service:       serviceName,
		IssuedAt:      now.Format(time.RFC3339),
		ExpiresAt:     notAfter.Format(time.RFC3339),
		ExpiresAtTime: notAfter,
		Type:          issueType,
	}

	s.mu.Lock()
	s.issued = append(s.issued, rec)
	s.mu.Unlock()

	return certPEM, rec, nil
}
