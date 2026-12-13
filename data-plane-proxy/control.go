package main

import (
	"crypto/subtle"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log"
	"net/http"
	"net/http/httputil"
	"net/url"
	"os"
	"path/filepath"
	"strings"
	"time"

	"gopkg.in/yaml.v3"
)

var controlStartTime = time.Now()

// checkAdminAuth verifies the admin bearer token or X-ZetaShield-Admin-Token header.
func checkAdminAuth(r *http.Request, adminToken string) bool {
	if strings.TrimSpace(adminToken) == "" {
		return false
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

func rejectUnauthorizedAdmin(w http.ResponseWriter, r *http.Request) {
	if globalAuditLogger != nil {
		globalAuditLogger.Log(AuditEntry{
			Timestamp:     time.Now().UTC().Format(time.RFC3339Nano),
			ClientIP:      r.RemoteAddr,
			Identity:      "unauthorized-admin",
			TargetBackend: "none",
			Method:        "CONTROL",
			Path:          r.URL.Path,
			StatusCode:    http.StatusUnauthorized,
			Decision:      "CONTROL_DENY",
			Reason:        "missing or invalid admin token",
		})
	}
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(http.StatusUnauthorized)
	json.NewEncoder(w).Encode(map[string]string{
		"error": "unauthorized: invalid or missing admin token",
	})
}

func writeJSONError(w http.ResponseWriter, statusCode int, msg string) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(statusCode)
	json.NewEncoder(w).Encode(map[string]string{
		"error": msg,
	})
}

// Keep the control plane same-origin. CLI clients send no Origin header.
func controlHeaders(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Cache-Control", "no-store")
		w.Header().Set("X-Content-Type-Options", "nosniff")
		w.Header().Set("X-Frame-Options", "DENY")
		origin := "http://" + r.Host
		if r.TLS != nil {
			origin = "https://" + r.Host
		}
		if incoming := r.Header.Get("Origin"); incoming != "" && incoming != origin {
			writeJSONError(w, http.StatusForbidden, "control plane requires same-origin access")
			return
		}
		w.Header().Set("Access-Control-Allow-Origin", origin)
		r.Body = http.MaxBytesReader(w, r.Body, 1<<20)
		if r.Method == http.MethodOptions {
			w.WriteHeader(http.StatusOK)
			return
		}
		next.ServeHTTP(w, r)
	})
}

// startControlServer starts the embedded Control Plane & Telemetry server on ZS_CONTROL_ADDR.
func startControlServer(addr, auditPath, dashboardDir string) *http.Server {
	adminToken := os.Getenv("ZS_ADMIN_TOKEN")
	mux := http.NewServeMux()

	// 1. Cluster Status & Health Endpoint
	mux.HandleFunc("/api/v1/status", func(w http.ResponseWriter, r *http.Request) {
		snap := activeSnapshot.Load()
		mode := getActiveMode()

		revokedList, static, emergency := revokedLists(snap)
		routes := map[string]string{}
		rules := []PolicyRule{}
		revision := ""
		if snap != nil {
			routes = snap.Policy.Routes
			if snap.Policy.Rules != nil {
				rules = snap.Policy.Rules
			}
			revision = snap.Revision
		}

		discovered := getDiscoveredRules()

		snippet := ""
		if len(discovered) > 0 {
			data, err := yaml.Marshal(discovered)
			if err == nil {
				snippet = string(data)
			}
		}

		resp := map[string]any{
			"version":                      "2.4.0",
			"policy_revision":              revision,
			"static_revoked_identities":    static,
			"emergency_revoked_identities": emergency,
			"uptime_sec":                   int(time.Since(controlStartTime).Seconds()),
			"mode":                         mode,
			"metrics":                      globalAuditLogger.GetMetrics(),
			"ledger":                       globalAuditLogger.ledgerStatus(),
			"routes":                       routes,
			"rules":                        rules,
			"revoked_identities":           revokedList,
			"discovered_rules":             discovered,
			"discovered_yaml":              snippet,
		}

		if snap != nil {
			resp["effective_rate_limit"] = snap.EffectiveRate
			resp["effective_burst"] = snap.EffectiveBurst
		}
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(resp)
	})

	// Renewal checks need only a current revocation list, independent of log size.
	mux.HandleFunc("/api/v1/revocations", func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodGet {
			writeJSONError(w, http.StatusMethodNotAllowed, "GET required")
			return
		}
		if !checkAdminAuth(r, adminToken) {
			rejectUnauthorizedAdmin(w, r)
			return
		}
		ids, _, _ := revokedLists(activeSnapshot.Load())
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]any{"revoked_identities": ids})
	})
	mux.HandleFunc("/api/v1/audit/verify", func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodPost {
			writeJSONError(w, http.StatusMethodNotAllowed, "POST required")
			return
		}
		if !checkAdminAuth(r, adminToken) {
			rejectUnauthorizedAdmin(w, r)
			return
		}
		if globalAuditLogger == nil {
			writeJSONError(w, http.StatusServiceUnavailable, "audit unavailable")
			return
		}
		globalAuditLogger.verify()
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(globalAuditLogger.ledgerStatus())
	})

	// 2. Recent Audit Stream Query
	mux.HandleFunc("/api/v1/audit", func(w http.ResponseWriter, r *http.Request) {
		entries, err := globalAuditLogger.GetRecentEntries(100)
		if err != nil {
			http.Error(w, fmt.Sprintf(`{"error": "%v"}`, err), http.StatusInternalServerError)
			return
		}
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(entries)
	})

	// 3. Server-Sent Events (SSE) Live Feed
	mux.HandleFunc("/api/v1/events", func(w http.ResponseWriter, r *http.Request) {
		flusher, ok := w.(http.Flusher)
		if !ok {
			http.Error(w, "streaming unsupported", http.StatusInternalServerError)
			return
		}

		w.Header().Set("Content-Type", "text/event-stream")
		w.Header().Set("Cache-Control", "no-cache")
		w.Header().Set("Connection", "keep-alive")

		// Handshake event
		fmt.Fprintf(w, "data: {\"type\":\"connected\",\"time\":\"%s\"}\n\n", time.Now().UTC().Format(time.RFC3339))
		flusher.Flush()

		ch, unsubscribe := globalAuditLogger.Subscribe()
		defer unsubscribe()

		ctx := r.Context()
		for {
			select {
			case <-ctx.Done():
				return
			case entry, ok := <-ch:
				if !ok {
					return
				}
				data, err := json.Marshal(entry)
				if err == nil {
					fmt.Fprintf(w, "data: %s\n\n", data)
					flusher.Flush()
				}
			}
		}
	})

	// 4. Instant 1-Click Identity Kill-Switch
	mux.HandleFunc("/api/v1/revoke", func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodPost {
			http.Error(w, "method not allowed", http.StatusMethodNotAllowed)
			return
		}

		if !checkAdminAuth(r, adminToken) {
			rejectUnauthorizedAdmin(w, r)
			return
		}

		var payload struct {
			Identity string `json:"identity"`
			Action   string `json:"action"` // "revoke" or "unrevoke"
		}
		if err := json.NewDecoder(r.Body).Decode(&payload); err != nil {
			writeJSONError(w, http.StatusBadRequest, "invalid json payload")
			return
		}

		id := expandSPIFFEIdentity(payload.Identity)
		if id == "" {
			writeJSONError(w, http.StatusBadRequest, "identity required")
			return
		}

		action := strings.ToLower(strings.TrimSpace(payload.Action))
		if action == "" {
			action = "revoke"
		}
		if action != "revoke" && action != "unrevoke" {
			writeJSONError(w, http.StatusBadRequest, "invalid revocation action")
			return
		}
		if err := changeRevocation(id, action == "revoke"); err != nil {
			log.Printf("[state] revocation save failed: %v", err)
			writeJSONError(w, http.StatusInternalServerError, "cannot persist emergency revocation change")
			return
		}

		// Log control-plane administrative event in audit ledger
		globalAuditLogger.Log(AuditEntry{
			Timestamp:     time.Now().UTC().Format(time.RFC3339Nano),
			ClientIP:      r.RemoteAddr,
			Identity:      "control-plane-admin",
			TargetBackend: "none",
			Method:        "CONTROL",
			Path:          "/api/v1/revoke",
			StatusCode:    http.StatusOK,
			Decision:      strings.ToUpper(action) + "D",
			Reason:        fmt.Sprintf("kill-switch %sd %s", action, id),
		})

		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]any{
			"status":   "ok",
			"identity": id,
			"action":   action,
		})
	})

	// 5. Dynamic Mode Switch (Enforce vs Learning)
	mux.HandleFunc("/api/v1/mode", func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodPost {
			http.Error(w, "method not allowed", http.StatusMethodNotAllowed)
			return
		}

		if !checkAdminAuth(r, adminToken) {
			rejectUnauthorizedAdmin(w, r)
			return
		}

		var payload struct {
			Mode string `json:"mode"`
		}
		if err := json.NewDecoder(r.Body).Decode(&payload); err != nil {
			writeJSONError(w, http.StatusBadRequest, "invalid json payload")
			return
		}

		mode := strings.ToLower(strings.TrimSpace(payload.Mode))
		if mode != "enforce" && mode != "learning" {
			writeJSONError(w, http.StatusBadRequest, "mode must be 'enforce' or 'learning'")
			return
		}

		setActiveMode(mode)

		// Record mode change event
		globalAuditLogger.Log(AuditEntry{
			Timestamp:     time.Now().UTC().Format(time.RFC3339Nano),
			ClientIP:      r.RemoteAddr,
			Identity:      "control-plane-admin",
			TargetBackend: "none",
			Method:        "CONTROL",
			Path:          "/api/v1/mode",
			StatusCode:    http.StatusOK,
			Decision:      "MODE_CHANGE",
			Reason:        fmt.Sprintf("gateway mode set to %s", mode),
		})

		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]any{
			"status": "ok",
			"mode":   mode,
		})
	})

	// 5b. Live Policy Retrieval & Hot-Deploy Push (GET / POST /api/v1/policy)
	mux.HandleFunc("/api/v1/policy", func(w http.ResponseWriter, r *http.Request) {
		switch r.Method {
		case http.MethodGet:
			snap := activeSnapshot.Load()
			if snap == nil {
				writeJSONError(w, http.StatusServiceUnavailable, "policy unavailable")
				return
			}
			cfg := snap.Policy
			rawYAML, err := yaml.Marshal(&cfg)
			if err != nil {
				writeJSONError(w, http.StatusInternalServerError, fmt.Sprintf("failed to serialize policy: %v", err))
				return
			}
			w.Header().Set("Content-Type", "application/json")
			json.NewEncoder(w).Encode(map[string]any{
				"yaml":            string(rawYAML),
				"policy_revision": snap.Revision,
				"routes_count":    len(cfg.Routes),
				"rules_count":     len(cfg.Rules),
			})

		case http.MethodPost:
			if !checkAdminAuth(r, adminToken) {
				rejectUnauthorizedAdmin(w, r)
				return
			}

			rawBody, err := io.ReadAll(r.Body)
			if err != nil {
				writeJSONError(w, http.StatusBadRequest, "failed to read request body")
				return
			}

			trimmed := strings.TrimSpace(string(rawBody))
			if trimmed == "" {
				writeJSONError(w, http.StatusBadRequest, "policy payload cannot be empty")
				return
			}

			baseRevision := ""
			yamlInput := trimmed
			ct := strings.ToLower(r.Header.Get("Content-Type"))
			if strings.Contains(ct, "application/json") || strings.HasPrefix(trimmed, "{") {
				var payload struct {
					YAML         string `json:"yaml"`
					BaseRevision string `json:"base_revision"`
				}
				if err := json.Unmarshal(rawBody, &payload); err != nil {
					writeJSONError(w, http.StatusBadRequest, fmt.Sprintf("invalid JSON payload: %v", err))
					return
				}
				yamlInput = payload.YAML
				baseRevision = payload.BaseRevision
			}

			if strings.TrimSpace(yamlInput) == "" {
				writeJSONError(w, http.StatusBadRequest, "yaml content cannot be empty")
				return
			}

			candidate, err := parsePolicy([]byte(yamlInput))
			if err != nil {
				writeJSONError(w, http.StatusBadRequest, fmt.Sprintf("invalid policy YAML: %v", err))
				return
			}
			if strings.EqualFold(strings.TrimSpace(candidate.Mode), "learning") {
				writeJSONError(w, http.StatusBadRequest, "learning is temporary, use the mode endpoint")
				return
			}
			snap, err := savePolicy(candidate, getPolicyPath(), baseRevision)
			if err != nil {
				code := http.StatusBadRequest
				var ioErr *os.PathError
				var renameErr *os.LinkError
				if errors.Is(err, errStalePolicy) {
					code = http.StatusConflict
				}
				if errors.As(err, &ioErr) || errors.As(err, &renameErr) {
					code = http.StatusInternalServerError
				}
				writeJSONError(w, code, fmt.Sprintf("policy rejected (retaining active policy): %v", err))
				return
			}
			updated := snap.Policy

			globalAuditLogger.Log(AuditEntry{
				Timestamp:      time.Now().UTC().Format(time.RFC3339Nano),
				ClientIP:       r.RemoteAddr,
				Identity:       "control-plane-admin",
				TargetBackend:  "none",
				Method:         "CONTROL",
				Path:           "/api/v1/policy",
				StatusCode:     http.StatusOK,
				Decision:       "POLICY_UPDATE",
				PolicyRevision: snap.Revision,
				Reason:         fmt.Sprintf("hot-deployed policy (%d routes, %d rules)", len(updated.Routes), len(updated.Rules)),
			})

			w.Header().Set("Content-Type", "application/json")
			json.NewEncoder(w).Encode(map[string]any{
				"status":          "ok",
				"routes_count":    len(updated.Routes),
				"policy_revision": snap.Revision,
				"rules_count":     len(updated.Rules),
			})

		default:
			http.Error(w, "method not allowed", http.StatusMethodNotAllowed)
		}
	})

	// 5c. 1-Click Learning Mode Rule Promotion (POST /api/v1/policy/approve)
	mux.HandleFunc("/api/v1/policy/approve", func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodPost {
			http.Error(w, "method not allowed", http.StatusMethodNotAllowed)
			return
		}

		if !checkAdminAuth(r, adminToken) {
			rejectUnauthorizedAdmin(w, r)
			return
		}

		var payload struct {
			Identity   string   `json:"identity"`
			PathPrefix string   `json:"path_prefix"`
			Methods    []string `json:"methods"`
		}
		if err := json.NewDecoder(r.Body).Decode(&payload); err != nil {
			writeJSONError(w, http.StatusBadRequest, "invalid json payload")
			return
		}

		rule, updated, err := promoteDiscoveredRule(payload.Identity, payload.PathPrefix, payload.Methods)
		if err != nil {
			writeJSONError(w, http.StatusBadRequest, err.Error())
			return
		}

		globalAuditLogger.Log(AuditEntry{
			Timestamp:     time.Now().UTC().Format(time.RFC3339Nano),
			ClientIP:      r.RemoteAddr,
			Identity:      "control-plane-admin",
			TargetBackend: "none",
			Method:        "CONTROL",
			Path:          "/api/v1/policy/approve",
			StatusCode:    http.StatusOK,
			Decision:      "POLICY_PROMOTED",
			Reason:        fmt.Sprintf("approved rule %s -> %s %v", rule.Identity, rule.PathPrefix, rule.Methods),
		})

		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]any{
			"status":      "ok",
			"rule":        rule,
			"rules_count": len(updated.Rules),
		})
	})

	// 5d. Micro-CA Server Passthrough Proxy (/api/v1/ca/* -> ZS_CA_SERVER_URL/ca/v1/*)
	caServerURL := getEnv("ZS_CA_SERVER_URL", "http://127.0.0.1:8445")
	if caTarget, err := url.Parse(caServerURL); err == nil && caTarget.Host != "" {
		caProxy := httputil.NewSingleHostReverseProxy(caTarget)
		origDirector := caProxy.Director
		caProxy.Director = func(req *http.Request) {
			origDirector(req)
			subPath := strings.TrimPrefix(req.URL.Path, "/api/v1/ca/")
			req.URL.Path = "/ca/v1/" + subPath
			req.URL.RawPath = ""
			req.Host = caTarget.Host
		}
		caProxy.Transport = sharedTransport
		caProxy.ModifyResponse = func(resp *http.Response) error {
			// Prevent duplicate CORS headers alongside outer controlHeaders middleware
			resp.Header.Del("Access-Control-Allow-Origin")
			resp.Header.Del("Access-Control-Allow-Methods")
			resp.Header.Del("Access-Control-Allow-Headers")
			return nil
		}
		caProxy.ErrorHandler = func(w http.ResponseWriter, r *http.Request, err error) {
			writeJSONError(w, http.StatusServiceUnavailable, "CA server offline")
		}
		mux.Handle("/api/v1/ca/", caProxy)
	}

	// 6. Embedded SOC Telemetry Dashboard File Server
	fileServer := http.FileServer(http.Dir(dashboardDir))
	mux.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path == "/" || !strings.Contains(r.URL.Path, ".") {
			indexPath := filepath.Join(dashboardDir, "index.html")
			if _, err := os.Stat(indexPath); err == nil {
				http.ServeFile(w, r, indexPath)
				return
			}
		}
		fileServer.ServeHTTP(w, r)
	})

	server := &http.Server{
		Addr:              addr,
		Handler:           controlHeaders(mux),
		ReadHeaderTimeout: 5 * time.Second,
		ReadTimeout:       15 * time.Second,
		IdleTimeout:       60 * time.Second,
	}

	go func() {
		fmt.Printf("  Control Plane API & SOC Dashboard listening on %s\n", addr)
		if err := server.ListenAndServe(); err != nil && err != http.ErrServerClosed {
			log.Printf("[control] server error: %v", err)
		}
	}()

	return server
}
