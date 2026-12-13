package main

import (
	"bytes"
	"crypto/sha256"
	"errors"
	"fmt"
	"io"
	"log"
	"math"
	"net/http/httputil"
	"net/url"
	"os"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"time"

	"gopkg.in/yaml.v3"
)

// PolicyConfig defines the declarative rules, routes, and operational modes.
type PolicyConfig struct {
	Version           string            `yaml:"version"`
	Mode              string            `yaml:"mode,omitempty"` // "enforce" (default) or "learning"
	DefaultRateLimit  float64           `yaml:"default_rate_limit,omitempty"`
	DefaultBurst      float64           `yaml:"default_burst,omitempty"`
	RevokedIdentities []string          `yaml:"revoked_identities,omitempty"`
	Routes            map[string]string `yaml:"routes"`
	Rules             []PolicyRule      `yaml:"rules"`
}

// PolicyRule defines an authorization grant for a specific identity.
type PolicyRule struct {
	Identity   string   `yaml:"identity"`
	PathPrefix string   `yaml:"path_prefix"`
	Methods    []string `yaml:"methods"`
	RateLimit  float64  `yaml:"rate_limit,omitempty"`
	Burst      float64  `yaml:"burst,omitempty"`
}

// GatewaySnapshot holds an immutable, atomic snapshot of the active configuration.
type GatewaySnapshot struct {
	Revision       string
	Policy         PolicyConfig
	EffectiveRate  float64
	EffectiveBurst float64
	Proxies        map[string]*httputil.ReverseProxy
	RevokedSet     map[string]bool
}

var (
	// activeSnapshot provides lock-free, zero-downtime pointer swaps for policy reading.
	activeSnapshot atomic.Pointer[GatewaySnapshot]

	// dynamicRevoked enables real-time 1-click revocation from the Control Plane API.
	dynamicRevoked sync.Map

	// Legacy global state preserved for backward compatibility with existing unit tests.
	policy   PolicyConfig
	policyMu sync.RWMutex

	// activeMode dynamically tracks "enforce" vs "learning" (Shadow Mode).
	activeMode atomic.Value

	// discoveredRules maps "identity|prefix" -> PolicyRule observed during Learning Mode.
	discoveredRules sync.Map
	discoveryMu     sync.Mutex

	// policyApplyMu serializes Control Plane policy mutations and disk persistence.
	policyApplyMu    sync.Mutex
	activePolicyPath atomic.Pointer[string]
	policyLastModMu  sync.Mutex
	policyLastMod    time.Time
)

func setPolicyPath(path string) {
	if strings.TrimSpace(path) == "" {
		activePolicyPath.Store(nil)
		return
	}
	p := path
	activePolicyPath.Store(&p)
}

func getPolicyPath() string {
	p := activePolicyPath.Load()
	if p == nil {
		return ""
	}
	return *p
}

func getEnvFloat(key string, fallback float64) float64 {
	raw, ok := os.LookupEnv(key)
	if !ok || strings.TrimSpace(raw) == "" {
		return fallback
	}
	val, err := strconv.ParseFloat(strings.TrimSpace(raw), 64)
	if err != nil || val <= 0 || math.IsInf(val, 0) || math.IsNaN(val) {
		return fallback
	}
	return val
}

func updatePolicyLastMod(path string) {
	if path == "" {
		return
	}
	if fi, err := os.Stat(path); err == nil {
		policyLastModMu.Lock()
		policyLastMod = fi.ModTime()
		policyLastModMu.Unlock()
	}
}

func getActiveMode() string {
	v := activeMode.Load()
	if v == nil {
		return "enforce"
	}
	return v.(string)
}

func setActiveMode(m string) {
	if m != "learning" {
		m = "enforce"
	}
	activeMode.Store(m)
}

func extractPrefix(path string) string {
	parts := strings.Split(strings.Trim(path, "/"), "/")
	if len(parts) > 0 && parts[0] != "" {
		return "/" + parts[0] + "/"
	}
	return "/"
}

func recordDiscoveredRule(identity, method, path string) {
	discoveryMu.Lock()
	defer discoveryMu.Unlock()
	prefix := extractPrefix(path)
	key := fmt.Sprintf("%s|%s", identity, prefix)
	if existing, ok := discoveredRules.Load(key); ok {
		rule := existing.(PolicyRule)
		methodFound := false
		for _, m := range rule.Methods {
			if m == method {
				methodFound = true
				break
			}
		}
		if !methodFound {
			rule.Methods = append(append([]string(nil), rule.Methods...), method)
			discoveredRules.Store(key, rule)
		}
		return
	}
	discoveredRules.Store(key, PolicyRule{
		Identity:   identity,
		PathPrefix: prefix,
		Methods:    []string{method},
	})
}

func getDiscoveredRules() []PolicyRule {
	rules := []PolicyRule{}
	discoveredRules.Range(func(key, value any) bool {
		rules = append(rules, value.(PolicyRule))
		return true
	})
	return rules
}

// isSafePath validates against path traversal, backslashes, and null bytes.
func isSafePath(rawPath string) bool {
	if strings.Contains(rawPath, "..") || strings.Contains(rawPath, "\\") || strings.Contains(rawPath, "\x00") {
		return false
	}
	unescaped, err := url.PathUnescape(rawPath)
	if err != nil {
		return false
	}
	if strings.Contains(unescaped, "..") || strings.Contains(unescaped, "\\") || strings.Contains(unescaped, "\x00") {
		return false
	}
	return true
}

// matchPathPrefix checks segment-boundary matching (/orders matches /orders and /orders/list, but NOT /orders-secret).
func matchPathPrefix(reqPath, rulePrefix string) bool {
	if reqPath == rulePrefix {
		return true
	}
	if strings.HasSuffix(rulePrefix, "/") {
		return strings.HasPrefix(reqPath, rulePrefix)
	}
	if strings.HasPrefix(reqPath, rulePrefix) {
		if len(reqPath) > len(rulePrefix) && reqPath[len(rulePrefix)] == '/' {
			return true
		}
	}
	return false
}

func expandSPIFFEIdentity(id string) string {
	id = strings.TrimSpace(id)
	if id == "" {
		return ""
	}
	if !strings.HasPrefix(id, "spiffe://") {
		return "spiffe://zetashield.local/ns/default/sa/" + id
	}
	return id
}

func normalizeAndValidatePolicy(candidate *PolicyConfig) error {
	if strings.TrimSpace(candidate.Version) == "" {
		candidate.Version = "1.0"
	}

	candidate.Mode = strings.ToLower(strings.TrimSpace(candidate.Mode))
	if candidate.Mode == "" {
		candidate.Mode = "enforce"
	}
	if candidate.Mode != "enforce" && candidate.Mode != "learning" {
		return fmt.Errorf("invalid mode %q: must be 'enforce' or 'learning'", candidate.Mode)
	}

	// Learning may be activated only by the runtime endpoint. Legacy
	// learning files load with enforcement enabled, even after a restart.
	candidate.Mode = "enforce"
	if math.IsNaN(candidate.DefaultRateLimit) || math.IsNaN(candidate.DefaultBurst) || math.IsInf(candidate.DefaultRateLimit, 0) || math.IsInf(candidate.DefaultBurst, 0) {
		return fmt.Errorf("rate limit and burst must be finite")
	}

	if candidate.DefaultRateLimit <= 0 {
		candidate.DefaultRateLimit = 5000
	}
	if candidate.DefaultBurst <= 0 {
		candidate.DefaultBurst = 1000
	}
	if len(candidate.Routes) == 0 {
		return fmt.Errorf("policy validation failed: routes cannot be empty")
	}

	cleanRoutes := make(map[string]string, len(candidate.Routes))
	for prefix, target := range candidate.Routes {
		p := strings.TrimSpace(prefix)
		t := strings.TrimSpace(target)
		if !strings.HasPrefix(p, "/") {
			return fmt.Errorf("invalid route prefix %q: must start with '/'", prefix)
		}
		u, err := url.Parse(t)
		if err != nil || (u.Scheme != "http" && u.Scheme != "https") || u.Hostname() == "" || u.User != nil || u.Fragment != "" {
			return fmt.Errorf("invalid upstream URL for route %s: %q", p, target)
		}
		if _, ok := cleanRoutes[p]; ok {
			return fmt.Errorf("duplicate normalized route %q", p)
		}
		cleanRoutes[p] = t
	}
	candidate.Routes = cleanRoutes

	for i := range candidate.Rules {
		candidate.Rules[i].Identity = strings.TrimSpace(candidate.Rules[i].Identity)
		if candidate.Rules[i].Identity == "" {
			return fmt.Errorf("rule[%d] validation failed: identity cannot be empty", i)
		}
		candidate.Rules[i].PathPrefix = strings.TrimSpace(candidate.Rules[i].PathPrefix)
		if !strings.HasPrefix(candidate.Rules[i].PathPrefix, "/") {
			return fmt.Errorf("rule[%d] validation failed: path_prefix %q must start with '/'", i, candidate.Rules[i].PathPrefix)
		}
		if len(candidate.Rules[i].Methods) == 0 {
			return fmt.Errorf("rule[%d] validation failed: methods cannot be empty", i)
		}
		seenMethods := make(map[string]bool, len(candidate.Rules[i].Methods))
		cleanMethods := make([]string, 0, len(candidate.Rules[i].Methods))
		for _, m := range candidate.Rules[i].Methods {
			upper := strings.ToUpper(strings.TrimSpace(m))
			if upper == "" {
				return fmt.Errorf("rule[%d] validation failed: method cannot be empty", i)
			}
			if !seenMethods[upper] {
				seenMethods[upper] = true
				cleanMethods = append(cleanMethods, upper)
			}
		}
		candidate.Rules[i].Methods = cleanMethods
	}

	return nil
}

func buildSnapshot(candidate PolicyConfig) (*GatewaySnapshot, error) {
	revokedSet := make(map[string]bool)
	for _, id := range candidate.RevokedIdentities {
		trimmed := strings.TrimSpace(id)
		if trimmed != "" {
			revokedSet[expandSPIFFEIdentity(trimmed)] = true
		}
	}

	proxies := make(map[string]*httputil.ReverseProxy, len(candidate.Routes))
	for prefix, target := range candidate.Routes {
		proxy, err := buildReverseProxy(target)
		if err != nil {
			return nil, fmt.Errorf("failed to pre-warm proxy for route %s -> %s: %w", prefix, target, err)
		}
		proxies[prefix] = proxy
	}

	canonical, err := yaml.Marshal(candidate)
	if err != nil {
		return nil, err
	}
	digest := sha256.Sum256(canonical)
	return &GatewaySnapshot{
		Revision:       fmt.Sprintf("%x", digest[:6]),
		EffectiveRate:  getEnvFloat("ZS_DEFAULT_RATE_LIMIT", candidate.DefaultRateLimit),
		EffectiveBurst: getEnvFloat("ZS_DEFAULT_BURST", candidate.DefaultBurst),
		Policy:         candidate,
		Proxies:        proxies,
		RevokedSet:     revokedSet,
	}, nil
}

func clonePolicyConfig(src PolicyConfig) PolicyConfig {
	out := src
	if src.Routes != nil {
		out.Routes = make(map[string]string, len(src.Routes))
		for k, v := range src.Routes {
			out.Routes[k] = v
		}
	}
	if src.RevokedIdentities != nil {
		out.RevokedIdentities = append([]string(nil), src.RevokedIdentities...)
	}
	if src.Rules != nil {
		out.Rules = make([]PolicyRule, len(src.Rules))
		for i, r := range src.Rules {
			copied := r
			if r.Methods != nil {
				copied.Methods = append([]string(nil), r.Methods...)
			}
			out.Rules[i] = copied
		}
	}
	return out
}

func cloneActivePolicyLocked() PolicyConfig {
	snap := activeSnapshot.Load()
	if snap != nil {
		return clonePolicyConfig(snap.Policy)
	}
	policyMu.RLock()
	defer policyMu.RUnlock()
	return clonePolicyConfig(policy)
}

var errStalePolicy = errors.New("policy changed since this draft was loaded, refresh and compare before saving")

func parsePolicy(data []byte) (PolicyConfig, error) {
	var cfg PolicyConfig
	decoder := yaml.NewDecoder(bytes.NewReader(data))
	decoder.KnownFields(true)
	if err := decoder.Decode(&cfg); err != nil {
		return cfg, err
	}
	if err := decoder.Decode(new(any)); err != io.EOF {
		return cfg, errors.New("expected a single YAML policy document")
	}
	return cfg, nil
}

// buildSnapshot and validation complete before the rename. Publication is the
// only operation remaining after commit, and cannot fail.
func publishPolicy(snap *GatewaySnapshot, path string) {
	activeSnapshot.Store(snap)
	policyMu.Lock()
	policy = snap.Policy
	policyMu.Unlock()
	setPolicyPath(path)
	updatePolicyLastMod(path)
}

func applyAndPersistPolicy(candidate PolicyConfig, policyPath string) error {
	_, err := savePolicy(candidate, policyPath, "")
	return err
}

func savePolicy(candidate PolicyConfig, path, baseRevision string) (*GatewaySnapshot, error) {
	policyApplyMu.Lock()
	defer policyApplyMu.Unlock()
	if baseRevision != "" {
		current := activeSnapshot.Load()
		if current == nil || current.Revision != baseRevision {
			return nil, errStalePolicy
		}
	}
	if err := applyAndPersistPolicyLocked(candidate, path); err != nil {
		return nil, err
	}
	return activeSnapshot.Load(), nil
}

func applyAndPersistPolicyLocked(candidate PolicyConfig, path string) error {
	if strings.TrimSpace(path) == "" {
		return errors.New("policy path required")
	}
	candidate = clonePolicyConfig(candidate)
	if err := normalizeAndValidatePolicy(&candidate); err != nil {
		return err
	}
	snap, err := buildSnapshot(candidate)
	if err != nil {
		return err
	}
	data, err := yaml.Marshal(candidate)
	if err != nil {
		return err
	}
	if err := commitFile(path, data); err != nil {
		return fmt.Errorf("failed to commit policy: %w", err)
	}
	publishPolicy(snap, path)
	return nil
}

func promoteDiscoveredRule(identity, pathPrefix string, methods []string) (PolicyRule, PolicyConfig, error) {
	policyApplyMu.Lock()
	defer policyApplyMu.Unlock()

	fullID := expandSPIFFEIdentity(identity)
	if fullID == "" {
		return PolicyRule{}, PolicyConfig{}, fmt.Errorf("identity cannot be empty")
	}

	prefix := strings.TrimSpace(pathPrefix)
	if prefix == "" || !strings.HasPrefix(prefix, "/") {
		return PolicyRule{}, PolicyConfig{}, fmt.Errorf("path_prefix %q must start with '/'", pathPrefix)
	}

	seenM := make(map[string]bool)
	cleanMethods := make([]string, 0, len(methods))
	for _, m := range methods {
		u := strings.ToUpper(strings.TrimSpace(m))
		if u != "" && !seenM[u] {
			seenM[u] = true
			cleanMethods = append(cleanMethods, u)
		}
	}
	if len(cleanMethods) == 0 {
		return PolicyRule{}, PolicyConfig{}, fmt.Errorf("at least one HTTP method is required")
	}

	candidate := cloneActivePolicyLocked()
	candidate.Mode = "enforce"

	promotedIdx := -1
	for i := range candidate.Rules {
		rID := candidate.Rules[i].Identity
		if expandSPIFFEIdentity(rID) == fullID && candidate.Rules[i].PathPrefix == prefix {
			existingM := make(map[string]bool)
			for _, em := range candidate.Rules[i].Methods {
				existingM[strings.ToUpper(strings.TrimSpace(em))] = true
			}
			for _, nm := range cleanMethods {
				if !existingM[nm] {
					candidate.Rules[i].Methods = append(candidate.Rules[i].Methods, nm)
					existingM[nm] = true
				}
			}
			promotedIdx = i
			break
		}
	}

	if promotedIdx == -1 {
		candidate.Rules = append(candidate.Rules, PolicyRule{
			Identity:   fullID,
			PathPrefix: prefix,
			Methods:    cleanMethods,
		})
		promotedIdx = len(candidate.Rules) - 1
	}

	if err := applyAndPersistPolicyLocked(candidate, getPolicyPath()); err != nil {
		return PolicyRule{}, PolicyConfig{}, err
	}

	// Remove matching discovered flows once promoted
	discoveryMu.Lock()
	defer discoveryMu.Unlock()
	normDiscPrefix := extractPrefix(prefix)
	var keysToDelete []any
	discoveredRules.Range(func(key, value any) bool {
		dr := value.(PolicyRule)
		idMatch := expandSPIFFEIdentity(dr.Identity) == fullID
		prefixMatch := dr.PathPrefix == prefix || dr.PathPrefix == normDiscPrefix
		if idMatch && prefixMatch {
			keysToDelete = append(keysToDelete, key)
		}
		return true
	})
	for _, k := range keysToDelete {
		discoveredRules.Delete(k)
	}

	return candidate.Rules[promotedIdx], candidate, nil
}

// loadPolicy unmarshals YAML safely into an isolated struct before performing an atomic swap.
func loadPolicy(path string) error {
	policyApplyMu.Lock()
	defer policyApplyMu.Unlock()

	data, err := os.ReadFile(path)
	if err != nil {
		return fmt.Errorf("cannot read policy file %s: %w", path, err)
	}

	candidate, err := parsePolicy(data)
	if err != nil {
		return fmt.Errorf("yaml parse error (retaining existing active policy): %w", err)
	}

	if err := normalizeAndValidatePolicy(&candidate); err != nil {
		return err
	}

	snapshot, err := buildSnapshot(candidate)
	if err != nil {
		return err
	}

	publishPolicy(snapshot, path)
	return nil
}

// startPolicyWatcher polls file modtime and reloads safely in the background.
func startPolicyWatcher(path string) {
	if _, err := os.Stat(path); err != nil {
		return
	}
	updatePolicyLastMod(path)

	go func() {
		ticker := time.NewTicker(1 * time.Second)
		defer ticker.Stop()
		for range ticker.C {
			fi, err := os.Stat(path)
			if err != nil {
				continue
			}
			policyLastModMu.Lock()
			changed := !fi.ModTime().Equal(policyLastMod)
			policyLastModMu.Unlock()

			if changed {
				if err := loadPolicy(path); err != nil {
					updatePolicyLastMod(path)
					log.Printf("[policy] hot-reload rejected: %v", err)
				} else {
					fmt.Printf("[policy] hot-reloaded %s (%s)\n", path, time.Now().UTC().Format(time.RFC3339))
				}
			}
		}
	}()
}

// checkPolicy evaluates whether an identity is authorized for method + path.
func checkPolicy(identity, method, path string) (string, bool) {
	return activeSnapshot.Load().checkPolicy(identity, method, path)
}

func (snap *GatewaySnapshot) checkPolicy(identity, method, path string) (string, bool) {
	if !isSafePath(path) {
		return "", false
	}

	// Check dynamic revocation list (from Control Plane API)
	if _, isRevoked := dynamicRevoked.Load(expandSPIFFEIdentity(identity)); isRevoked {
		return "revoked", false
	}

	var rules []PolicyRule

	if snap != nil {
		rules = snap.Policy.Rules
		if snap.RevokedSet[expandSPIFFEIdentity(identity)] {
			return "revoked", false
		}
	} else {
		// Fallback for tests modifying global `policy` directly
		policyMu.RLock()
		rules = policy.Rules
		policyMu.RUnlock()
	}

	for _, rule := range rules {
		idMatch := expandSPIFFEIdentity(rule.Identity) == expandSPIFFEIdentity(identity)
		if !idMatch {
			continue
		}
		if !matchPathPrefix(path, rule.PathPrefix) {
			continue
		}
		for _, m := range rule.Methods {
			if m == method || m == "*" {
				return rule.Identity, true
			}
		}
	}

	return "", false // DENY BY DEFAULT
}

// routeFor performs longest-prefix matching to locate the target backend URL.
func routeFor(path string) (string, bool) {
	if !isSafePath(path) {
		return "", false
	}

	var routes map[string]string
	snap := activeSnapshot.Load()
	if snap != nil {
		routes = snap.Policy.Routes
	} else {
		policyMu.RLock()
		routes = policy.Routes
		policyMu.RUnlock()
	}

	bestPrefix := ""
	bestTarget := ""
	for prefix, target := range routes {
		if matchPathPrefix(path, prefix) && len(prefix) > len(bestPrefix) {
			bestPrefix = prefix
			bestTarget = target
		}
	}
	if bestTarget != "" {
		return bestTarget, true
	}
	return "", false
}

// getProxyForRoute retrieves the pre-warmed ReverseProxy instance for a given path.
func getProxyForRoute(path string) (*httputil.ReverseProxy, string, bool) {
	return activeSnapshot.Load().getProxyForRoute(path)
}

func (snap *GatewaySnapshot) getProxyForRoute(path string) (*httputil.ReverseProxy, string, bool) {
	if !isSafePath(path) {
		return nil, "", false
	}

	if snap == nil {
		target, ok := routeFor(path)
		if !ok {
			return nil, "", false
		}
		p, err := buildReverseProxy(target)
		if err != nil {
			return nil, "", false
		}
		return p, target, true
	}

	bestPrefix := ""
	var bestProxy *httputil.ReverseProxy
	bestTarget := ""

	for prefix, proxy := range snap.Proxies {
		if matchPathPrefix(path, prefix) && len(prefix) > len(bestPrefix) {
			bestPrefix = prefix
			bestProxy = proxy
			bestTarget = snap.Policy.Routes[prefix]
		}
	}

	if bestProxy != nil {
		return bestProxy, bestTarget, true
	}

	return nil, "", false
}
