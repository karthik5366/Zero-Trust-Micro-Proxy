package main

import (
	"crypto/subtle"
	"encoding/json"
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
			DurationUS:    10,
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

// enableCORS wraps a handler to permit cross-origin access from dashboards and tools.
func enableCORS(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Access-Control-Allow-Origin", "*")
		w.Header().Set("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
		w.Header().Set("Access-Control-Allow-Headers", "Content-Type, Authorization, X-Requested-With, X-ZetaShield-Admin-Token")

		if r.Method == http.MethodOptions {
			w.WriteHeader(http.StatusOK)
			return
		}
		next.ServeHTTP(w, r)
	})
}

// startControlServer starts the embedded Control Plane & Telemetry server on ZS_CONTROL_ADDR.
func startControlServer(addr, auditPath, dashboardDir string) *http.Server {
	adminToken := getEnv("ZS_ADMIN_TOKEN", "zetashield-admin-secret-2026")
	mux := http.NewServeMux()

	// 1. Cluster Status & Health Endpoint
	mux.HandleFunc("/api/v1/status", func(w http.ResponseWriter, r *http.Request) {
		snap := activeSnapshot.Load()
		mode := getActiveMode()

		// Real-time ledger verification
		count, err := VerifyAuditFile(auditPath)
		ledgerStatus := map[string]any{
			"verified_records": count,
			"latest_hash":      globalAuditLogger.LatestHash(),
			"intact":           err == nil,
			"error_msg":        "",
		}
		if err != nil {
			ledgerStatus["error_msg"] = err.Error()
		}

		// Collect revoked identities (static YAML + dynamic 1-click)
		revokedMap := make(map[string]bool)
		routes := map[string]string{}
		rules := []PolicyRule{}
		if snap != nil {
			for _, id := range snap.Policy.RevokedIdentities {
				revokedMap[id] = true
			}
			routes = snap.Policy.Routes
			rules = snap.Policy.Rules
		}
		dynamicRevoked.Range(func(key, value any) bool {
			revokedMap[key.(string)] = true
			return true
		})

		revokedList := make([]string, 0, len(revokedMap))
		for id := range revokedMap {
			revokedList = append(revokedList, id)
		}

		discovered := getDiscoveredRules()

		// Generate candidate YAML snippet from discovered rules
		var yamlSnippet strings.Builder
		if len(discovered) > 0 {
			yamlSnippet.WriteString("# Auto-Generated Rules from Learning Mode\n")
			for _, r := range discovered {
				yamlSnippet.WriteString(fmt.Sprintf("- identity: %s\n  path_prefix: %s\n  methods: %v\n",
					r.Identity, r.PathPrefix, r.Methods))
			}
		}

		resp := map[string]any{
			"version":            "2.3-enterprise",
			"uptime_sec":         int(time.Since(controlStartTime).Seconds()),
			"mode":               mode,
			"metrics":            globalAuditLogger.GetMetrics(),
			"ledger":             ledgerStatus,
			"routes":             routes,
			"rules":              rules,
			"revoked_identities": revokedList,
			"discovered_rules":   discovered,
			"discovered_yaml":    yamlSnippet.String(),
		}

		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(resp)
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
		if action != "revoke" && action != "unrevoke" {
			action = "revoke"
		}

		if action == "revoke" {
			dynamicRevoked.Store(id, true)
		} else {
			dynamicRevoked.Delete(id)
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
			DurationUS:    10,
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
			DurationUS:    10,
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
			cfg := getActivePolicySnapshot()
			rawYAML, err := yaml.Marshal(&cfg)
			if err != nil {
				writeJSONError(w, http.StatusInternalServerError, fmt.Sprintf("failed to serialize policy: %v", err))
				return
			}
			w.Header().Set("Content-Type", "application/json")
			json.NewEncoder(w).Encode(map[string]any{
				"yaml":         string(rawYAML),
				"routes_count": len(cfg.Routes),
				"rules_count":  len(cfg.Rules),
			})

		case http.MethodPost:
			if !checkAdminAuth(r, adminToken) {
				rejectUnauthorizedAdmin(w, r)
				return
			}

			rawBody, err := io.ReadAll(io.LimitReader(r.Body, 1<<20))
			if err != nil {
				writeJSONError(w, http.StatusBadRequest, "failed to read request body")
				return
			}

			trimmed := strings.TrimSpace(string(rawBody))
			if trimmed == "" {
				writeJSONError(w, http.StatusBadRequest, "policy payload cannot be empty")
				return
			}

			yamlInput := trimmed
			ct := strings.ToLower(r.Header.Get("Content-Type"))
			if strings.Contains(ct, "application/json") || strings.HasPrefix(trimmed, "{") {
				var payload struct {
					YAML string `json:"yaml"`
				}
				if err := json.Unmarshal(rawBody, &payload); err != nil {
					writeJSONError(w, http.StatusBadRequest, fmt.Sprintf("invalid JSON payload: %v", err))
					return
				}
				yamlInput = payload.YAML
			}

			if strings.TrimSpace(yamlInput) == "" {
				writeJSONError(w, http.StatusBadRequest, "yaml content cannot be empty")
				return
			}

			var candidate PolicyConfig
			if err := yaml.Unmarshal([]byte(yamlInput), &candidate); err != nil {
				writeJSONError(w, http.StatusBadRequest, fmt.Sprintf("invalid YAML syntax (retaining active policy): %v", err))
				return
			}

			if err := applyAndPersistPolicy(candidate, getPolicyPath()); err != nil {
				writeJSONError(w, http.StatusBadRequest, fmt.Sprintf("policy rejected (retaining active policy): %v", err))
				return
			}

			// Sync runtime mode if specified cleanly in candidate
			updated := getActivePolicySnapshot()
			if candidate.Mode == "enforce" || candidate.Mode == "learning" {
				setActiveMode(candidate.Mode)
				updated.Mode = candidate.Mode
			}

			globalAuditLogger.Log(AuditEntry{
				Timestamp:     time.Now().UTC().Format(time.RFC3339Nano),
				ClientIP:      r.RemoteAddr,
				Identity:      "control-plane-admin",
				TargetBackend: "none",
				Method:        "CONTROL",
				Path:          "/api/v1/policy",
				StatusCode:    http.StatusOK,
				Decision:      "POLICY_UPDATE",
				Reason:        fmt.Sprintf("hot-deployed policy (%d routes, %d rules)", len(updated.Routes), len(updated.Rules)),
				DurationUS:    10,
			})

			w.Header().Set("Content-Type", "application/json")
			json.NewEncoder(w).Encode(map[string]any{
				"status":       "ok",
				"routes_count": len(updated.Routes),
				"rules_count":  len(updated.Rules),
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
			DurationUS:    10,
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
		caProxy.ModifyResponse = func(resp *http.Response) error {
			// Prevent duplicate CORS headers alongside outer enableCORS middleware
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
		Addr:    addr,
		Handler: enableCORS(mux),
	}

	go func() {
		fmt.Printf("  Control Plane API & SOC Dashboard listening on %s\n", addr)
		if err := server.ListenAndServe(); err != nil && err != http.ErrServerClosed {
			log.Printf("[control] server error: %v", err)
		}
	}()

	return server
}
