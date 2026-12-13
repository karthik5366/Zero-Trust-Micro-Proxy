// Package ledger defines the shared on-disk format for the gateway and CLI.
package ledger

import (
	"bufio"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
)

const GenesisHash = "0000000000000000000000000000000000000000000000000000000000000000"

type Entry struct {
	Index          uint64 `json:"index"`
	Timestamp      string `json:"timestamp"`
	ClientIP       string `json:"client_ip"`
	Identity       string `json:"identity"`
	TargetBackend  string `json:"target_backend"`
	Method         string `json:"method"`
	Path           string `json:"path"`
	StatusCode     int    `json:"status_code"`
	Decision       string `json:"decision"` // ALLOW, DENY, SHADOW_DENY, RATE_LIMITED, TLS_REJECT, ERROR
	Reason         string `json:"reason"`
	DurationUS     int64  `json:"duration_us"`
	PolicyRevision string `json:"policy_revision,omitempty"`
	PrevHash       string `json:"prev_hash"`
	EntryHash      string `json:"entry_hash"`
}

// Hash covers the full JSON record with entry_hash cleared for revisioned
// events. Older records retain their original V2.3 digest so upgrades can
// continue a verified ledger without rewriting its history.
func Hash(e Entry) string {
	if e.PolicyRevision != "" {
		e.EntryHash = ""
		data, _ := json.Marshal(e) // Entry contains only strings and integers.
		h := sha256.Sum256(data)
		return hex.EncodeToString(h[:])
	}
	payload := fmt.Sprintf("%d|%s|%s|%s|%s|%s|%s|%d|%s|%s|%d|%s",
		e.Index, e.Timestamp, e.ClientIP, e.Identity, e.TargetBackend,
		e.Method, e.Path, e.StatusCode, e.Decision, e.Reason, e.DurationUS, e.PrevHash)
	h := sha256.Sum256([]byte(payload))
	return hex.EncodeToString(h[:])
}

type Tip struct {
	Index uint64
	Hash  string
}

const MaxRecordSize = 2 << 20

// Verify accepts only complete newline-terminated records. The prefix remains
// untouched if the final record was interrupted or an interior record is bad.
func Verify(r io.Reader, visit func(Entry)) (Tip, error) {
	tip := Tip{Hash: GenesisHash}
	scanner := bufio.NewScanner(r)
	scanner.Buffer(make([]byte, 64<<10), MaxRecordSize)
	scanner.Split(func(data []byte, atEOF bool) (int, []byte, error) {
		n, token, err := bufio.ScanLines(data, atEOF)
		if atEOF && n > 0 && data[n-1] != '\n' {
			return 0, nil, fmt.Errorf("unterminated record after index %d", tip.Index)
		}
		return n, token, err
	})
	for scanner.Scan() {
		var e Entry
		if err := json.Unmarshal(scanner.Bytes(), &e); err != nil {
			return tip, fmt.Errorf("index %d: invalid JSON: %w", tip.Index+1, err)
		}
		if e.Index != tip.Index+1 || e.PrevHash != tip.Hash || e.EntryHash != Hash(e) {
			return tip, fmt.Errorf("index %d: invalid sequence, previous hash or entry digest", tip.Index+1)
		}
		tip = Tip{Index: e.Index, Hash: e.EntryHash}
		if visit != nil {
			visit(e)
		}
	}
	return tip, scanner.Err()
}
