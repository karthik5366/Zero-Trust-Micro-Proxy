package main

import (
	"bytes"
	"crypto/hmac"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"testing"
)

const testSeed = `version: '1.0'
mode: learning
routes:
  /reports/: http://blue.invalid
rules:
  - identity: reader
    path_prefix: /reports/
    methods: [GET]
`

func initializedState(t *testing.T) (string, string) {
	t.Helper()
	old := activeSnapshot.Load()
	priorPath := getPolicyPath()
	priorMode := getActiveMode()
	t.Cleanup(func() {
		activeSnapshot.Store(old)
		setPolicyPath(priorPath)
		setActiveMode(priorMode)
		dynamicRevoked.Range(func(k, v any) bool { dynamicRevoked.Delete(k); return true })
	})
	root := t.TempDir()
	seed, dir := filepath.Join(root, "seed.yaml"), filepath.Join(root, "state")
	if err := os.WriteFile(seed, []byte(testSeed), 0600); err != nil {
		t.Fatal(err)
	}
	if err := initAccessState(seed, dir); err != nil {
		t.Fatal(err)
	}
	return seed, dir
}

func TestEmergencyStateSurvivesPromotionRestartAndPolicyRollback(t *testing.T) {
	seed, dir := initializedState(t)
	initial := activeSnapshot.Load()
	if getActiveMode() != "enforce" || initial.Policy.Mode != "enforce" {
		t.Fatal("legacy file activated Learning on startup")
	}
	id := expandSPIFFEIdentity("summary-reader")
	setActiveMode("learning")
	if _, _, err := promoteDiscoveredRule(id, "/reports/", []string{"GET"}); err != nil {
		t.Fatal(err)
	}
	setActiveMode("enforce")
	if err := changeRevocation(id, true); err != nil {
		t.Fatal(err)
	}
	dynamicRevoked.Delete(id)
	activeSnapshot.Store(nil)
	if err := initAccessState(seed, dir); err != nil {
		t.Fatal(err)
	}
	if getActiveMode() != "enforce" || activeSnapshot.Load().Policy.Mode != "enforce" {
		t.Fatal("learning restored after restart")
	}
	if len(activeSnapshot.Load().Policy.Rules) != 2 {
		t.Fatal("promoted rule missing after restart")
	}
	if m, ok := checkPolicy(id, "GET", "/reports/summary"); ok || m != "revoked" {
		t.Fatalf("emergency revocation lost, match %q", m)
	}
	if err := applyAndPersistPolicy(initial.Policy, getPolicyPath()); err != nil {
		t.Fatal(err)
	}
	if m, ok := checkPolicy(id, "GET", "/reports/summary"); ok || m != "revoked" {
		t.Fatal("policy rollback cleared emergency revocation")
	}
	if err := changeRevocation(id, false); err != nil {
		t.Fatal(err)
	}
	if err := initAccessState(seed, dir); err != nil {
		t.Fatal(err)
	}
	if m, ok := checkPolicy(id, "GET", "/reports/summary"); ok || m == "revoked" {
		t.Fatal("wrong behavior after rollback and emergency release")
	}
	raw, err := os.ReadFile(seed)
	if err != nil || string(raw) != testSeed {
		t.Fatal("read-only seed changed")
	}
}

func TestFailedWritesAndStaleDrafts(t *testing.T) {
	seed, dir := initializedState(t)
	initial := activeSnapshot.Load()
	green := clonePolicyConfig(initial.Policy)
	green.Routes["/reports/"] = "http://green.invalid"
	if err := applyAndPersistPolicy(green, dir); err == nil {
		t.Fatal("rename to a directory must fail")
	}
	if activeSnapshot.Load() != initial {
		t.Fatal("published despite failed save")
	}
	if err := initAccessState(seed, dir); err != nil {
		t.Fatal(err)
	}
	if activeSnapshot.Load().Revision != initial.Revision {
		t.Fatal("restart changed revision")
	}
	next, err := savePolicy(green, getPolicyPath(), initial.Revision)
	if err != nil {
		t.Fatal(err)
	}
	if _, err := savePolicy(initial.Policy, getPolicyPath(), initial.Revision); !errors.Is(err, errStalePolicy) {
		t.Fatalf("stale draft accepted: %v", err)
	}
	if next != activeSnapshot.Load() {
		t.Fatal("stale draft published")
	}
	setPolicyPath(filepath.Join(dir, "missing", "policy.yaml"))
	id := expandSPIFFEIdentity("reader")
	if err := changeRevocation(id, true); err == nil {
		t.Fatal("revocation write should fail")
	}
	if _, ok := checkPolicy(id, "GET", "/reports/summary"); !ok {
		t.Fatal("failed revocation write changed memory")
	}
}

func TestCorruptRevocationsPreventStartup(t *testing.T) {
	seed, dir := initializedState(t)
	if err := os.WriteFile(revocationPath(), []byte("["), 0600); err != nil {
		t.Fatal(err)
	}
	if err := initAccessState(seed, dir); err == nil {
		t.Fatal("corrupt emergency revocations accepted")
	}
}

func TestPinnedPolicyAcrossReload(t *testing.T) {
	initializedState(t)
	first := activeSnapshot.Load()
	if _, ok := first.checkPolicy("reader", "GET", "/reports/data"); !ok {
		t.Fatal("fixture grant absent")
	}
	changed := clonePolicyConfig(first.Policy)
	changed.Rules = nil
	changed.Routes["/reports/"] = "http://green.invalid"
	if err := applyAndPersistPolicy(changed, getPolicyPath()); err != nil {
		t.Fatal(err)
	}
	if _, target, ok := first.getProxyForRoute("/reports/data"); !ok || target != "http://blue.invalid" {
		t.Fatal("old request used a new route")
	}
	if _, ok := activeSnapshot.Load().checkPolicy("reader", "GET", "/reports/data"); ok {
		t.Fatal("new request retained old permissions")
	}
}

func TestConcurrentReadersAndPolicySaves(t *testing.T) {
	initializedState(t)
	blue := activeSnapshot.Load().Policy
	green := clonePolicyConfig(blue)
	green.Rules = nil
	green.Routes["/reports/"] = "http://green.invalid"
	var wg sync.WaitGroup
	for _, cfg := range []PolicyConfig{green, blue} {
		wg.Add(1)
		go func(c PolicyConfig) {
			defer wg.Done()
			for i := 0; i < 10; i++ {
				if err := applyAndPersistPolicy(c, getPolicyPath()); err != nil {
					t.Error(err)
					return
				}
			}
		}(cfg)
	}
	for r := 0; r < 4; r++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for i := 0; i < 500; i++ {
				s := activeSnapshot.Load()
				_, allow := s.checkPolicy("reader", "GET", "/reports/data")
				_, target, ok := s.getProxyForRoute("/reports/data")
				if !ok || allow != (target == "http://blue.invalid") {
					t.Error("mixed decisions")
					return
				}
			}
		}()
	}
	wg.Wait()
	want := activeSnapshot.Load().Revision
	if err := loadPolicy(getPolicyPath()); err != nil {
		t.Fatal(err)
	}
	if activeSnapshot.Load().Revision != want {
		t.Fatal("disk and memory revisions diverged")
	}
}

func TestAdminRevocationLookupAndConflict(t *testing.T) {
	initializedState(t)
	t.Setenv("ZS_ADMIN_TOKEN", "example-token")
	srv := startControlServer("127.0.0.1:0", "", t.TempDir())
	defer srv.Close()
	request := func(method, path, body, token string, expected int) []byte {
		t.Helper()
		req := httptest.NewRequest(method, "/api/v1/"+path, strings.NewReader(body))
		req.Header.Set("Content-Type", "application/json")
		req.Header.Set("X-ZetaShield-Admin-Token", token)
		rec := httptest.NewRecorder()
		srv.Handler.ServeHTTP(rec, req)
		if rec.Code != expected {
			t.Fatalf("%s got %d: %s", path, rec.Code, rec.Body.String())
		}
		return rec.Body.Bytes()
	}
	request("GET", "revocations", "", "", 401)
	request("POST", "revoke", `{"identity":"reader","action":"revoke"}`, "example-token", 200)
	data := request("GET", "revocations", "", "example-token", 200)
	if !bytes.Contains(data, []byte(expandSPIFFEIdentity("reader"))) || bytes.Contains(data, []byte("ledger")) {
		t.Fatalf("unexpected revocation payload %s", data)
	}
	body, _ := json.Marshal(map[string]string{"yaml": strings.Replace(testSeed, "learning", "enforce", 1), "base_revision": "outdated"})
	request("POST", "policy", string(body), "example-token", 409)
	request("POST", "policy", `{"yaml":"mode: learning"}`, "example-token", 400)
	if checkAdminAuth(httptest.NewRequest("GET", "/", nil), "") {
		t.Fatal("empty admin token enabled mutations")
	}
}

func TestSignedTargetIncludesRawQueryAndEscaping(t *testing.T) {
	t.Setenv("ZS_HMAC_SECRET", "fixture")
	const identity = "spiffe://zetashield.local/ns/default/sa/reader"
	upstream := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		mac := hmac.New(sha256.New, []byte("fixture"))
		io.WriteString(mac, "GET|"+r.RequestURI+"|"+identity)
		if got := r.Header.Get("X-ZetaShield-Signature"); got != hex.EncodeToString(mac.Sum(nil)) {
			t.Errorf("wrong forwarded signature on %s", r.RequestURI)
		}
		if r.Header.Get("X-ZetaShield-Identity") != identity || r.Header.Get("X-Identity-Internal") != "" {
			t.Error("unexpected identity headers")
		}
		io.WriteString(w, r.RequestURI)
	}))
	defer upstream.Close()
	proxy, err := buildReverseProxy(upstream.URL)
	if err != nil {
		t.Fatal(err)
	}
	for _, target := range []string{"/orders/list", "/orders/list?limit=10", "/orders/a%20b?status=one&status=two&q=x%2Fy"} {
		req := httptest.NewRequest("GET", target, nil)
		req.Header.Set("X-Identity-Internal", identity)
		rec := httptest.NewRecorder()
		proxy.ServeHTTP(rec, req)
		if rec.Code != 200 || rec.Body.String() != target {
			t.Fatalf("request target changed: %d %q", rec.Code, rec.Body.String())
		}
	}
}

func TestIncompleteManagedStateStopsStartup(t *testing.T) {
	for _, name := range []string{"policy.yaml", "revocations.json"} {
		t.Run(name, func(t *testing.T) {
			seed, dir := initializedState(t)
			if err := os.Remove(filepath.Join(dir, name)); err != nil {
				t.Fatal(err)
			}
			if err := initAccessState(seed, dir); err == nil {
				t.Fatal("missing managed state silently replaced from seed")
			}
		})
	}
}

func TestBenchmarkOverrideRemainsTemporary(t *testing.T) {
	t.Setenv("ZS_DEFAULT_BURST", "10000")
	seed, dir := initializedState(t)
	before := activeSnapshot.Load()
	if before.EffectiveBurst != 10000 || before.Policy.DefaultBurst != 1000 {
		t.Fatal("benchmark setting leaked into persisted policy")
	}
	t.Setenv("ZS_DEFAULT_BURST", "")
	if err := initAccessState(seed, dir); err != nil {
		t.Fatal(err)
	}
	after := activeSnapshot.Load()
	if after.EffectiveBurst != 1000 || before.Revision != after.Revision {
		t.Fatal("benchmark burst remained after restart")
	}
}
