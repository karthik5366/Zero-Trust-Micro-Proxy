package main

import (
	"bufio"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log"
	"os"
	"sync"
	"sync/atomic"
	"time"

	"github.com/karthik5366/Zero-Trust-Micro-Proxy/data-plane-proxy/internal/ledger"
)

type AuditEntry = ledger.Entry

const GenesisHash = ledger.GenesisHash

func computeEntryHash(e AuditEntry) string { return ledger.Hash(e) }

const recentLimit = 100

// The worker publishes an entry to the dashboard only after a successful
// flush and sync. An I/O failure latches a degraded state. The worker will not
// append to a possibly partial record until an operator checks the file.
type AuditLogger struct {
	entryChan chan AuditEntry
	file      *os.File
	writer    *bufio.Writer

	mu       sync.Mutex
	tip      ledger.Tip
	writeErr error
	recent   [recentLimit]AuditEntry

	verifyMu   sync.Mutex
	verified   ledger.Tip
	verifiedAt time.Time
	verifyErr  error

	subscribers []chan AuditEntry
	subMu       sync.RWMutex

	dropped      atomic.Uint64
	writeErrors  atomic.Uint64
	done         chan struct{}
	stopVerify   chan struct{}
	verifierDone chan struct{}
	sendMu       sync.RWMutex
	closed       bool
	closeOnce    sync.Once
	closeErr     error

	totalReqs      atomic.Uint64
	allowReqs      atomic.Uint64
	denyReqs       atomic.Uint64
	shadowDenyReqs atomic.Uint64
	tlsRejectReqs  atomic.Uint64
	rateLimitReqs  atomic.Uint64
	errorReqs      atomic.Uint64
}

var globalAuditLogger *AuditLogger

func NewAuditLogger(path string) (*AuditLogger, error) {
	file, err := os.OpenFile(path, os.O_CREATE|os.O_RDWR|os.O_APPEND, 0600)
	if err != nil {
		return nil, err
	}
	al := &AuditLogger{
		entryChan: make(chan AuditEntry, 10000), file: file, writer: bufio.NewWriter(file),
		done: make(chan struct{}), stopVerify: make(chan struct{}), verifierDone: make(chan struct{}),
	}
	tip, err := ledger.Verify(file, func(e AuditEntry) { al.recent[(e.Index-1)%recentLimit] = e })
	if err != nil {
		file.Close()
		return nil, fmt.Errorf("audit log %s left untouched, restore a verified copy before restart: %w", path, err)
	}
	al.tip, al.verified, al.verifiedAt = tip, tip, time.Now().UTC()
	go al.workerLoop()
	go al.verifierLoop()
	return al, nil
}

func (al *AuditLogger) verifierLoop() {
	defer close(al.verifierDone)
	ticker := time.NewTicker(30 * time.Second)
	defer ticker.Stop()
	for {
		select {
		case <-al.stopVerify:
			return
		case <-ticker.C:
			al.verify()
		}
	}
}

// Verify a stable byte range against the tip captured under the writer lock.
// New appends can continue during verification, even for large files.
func (al *AuditLogger) verify() {
	al.verifyMu.Lock()
	defer al.verifyMu.Unlock()
	al.mu.Lock()
	fi, err := al.file.Stat()
	expected := al.tip
	al.mu.Unlock()
	var tip ledger.Tip
	if err == nil {
		var current os.FileInfo
		current, err = os.Stat(al.file.Name())
		if err == nil && !os.SameFile(fi, current) {
			err = errors.New("audit file replaced while open")
		}
	}
	if err == nil {
		tip, err = ledger.Verify(io.NewSectionReader(al.file, 0, fi.Size()), nil)
		if err == nil && tip != expected {
			err = errors.New("on-disk tip disagrees with last synced write")
		}
	}
	al.mu.Lock()
	al.verified, al.verifyErr, al.verifiedAt = tip, err, time.Now().UTC()
	al.mu.Unlock()
}

func (al *AuditLogger) ledgerStatus() map[string]any {
	if al == nil {
		return map[string]any{"intact": false, "error_msg": "audit unavailable"}
	}
	al.mu.Lock()
	defer al.mu.Unlock()
	message := ""
	switch {
	case al.writeErr != nil:
		message = al.writeErr.Error()
	case al.verifyErr != nil:
		message = al.verifyErr.Error()
	case al.dropped.Load() > 0:
		message = "audit events dropped, history may be incomplete"
	}
	return map[string]any{
		"intact": message == "", "error_msg": message,
		"written_records": al.tip.Index, "latest_hash": al.tip.Hash,
		"verified_records": al.verified.Index, "verified_hash": al.verified.Hash,
		"last_verified_at": al.verifiedAt.Format(time.RFC3339Nano),
	}
}

func (al *AuditLogger) workerLoop() {
	defer close(al.done)
	var buffer [128]AuditEntry
	for first := range al.entryChan {
		buffer[0] = first
		n := 1
		for n < len(buffer) && len(al.entryChan) > 0 {
			buffer[n] = <-al.entryChan
			n++
		}
		batch := buffer[:n]
		al.mu.Lock()
		empty := al.tip.Index == 0
		if al.writeErr == nil && al.verifyErr == nil {
			if err := al.appendBatch(batch); err != nil {
				al.writeErr = fmt.Errorf("audit write failed: %w", err)
				al.writeErrors.Add(1)
				log.Printf("[audit] %v. Further writes suspended pending recovery", al.writeErr)
			}
		}
		failed := al.writeErr != nil || al.verifyErr != nil
		al.mu.Unlock()
		if failed {
			al.dropped.Add(uint64(n))
			continue
		}
		if empty {
			al.verify()
		}
		for _, e := range batch {
			al.broadcast(e)
		}
	}
}

func (al *AuditLogger) appendBatch(batch []AuditEntry) error {
	tip := al.tip
	for i := range batch {
		e := &batch[i]
		e.Index = tip.Index + 1
		e.PrevHash = tip.Hash
		e.EntryHash = ledger.Hash(*e)
		data, err := json.Marshal(e)
		if err != nil {
			return err
		}
		if len(data)+1 >= ledger.MaxRecordSize {
			return errors.New("audit record exceeds supported size")
		}
		if _, err := al.writer.Write(append(data, '\n')); err != nil {
			return err
		}
		tip = ledger.Tip{Index: e.Index, Hash: e.EntryHash}
	}
	if err := al.writer.Flush(); err != nil {
		return err
	}
	if err := al.file.Sync(); err != nil {
		return err
	}
	al.tip = tip
	for _, e := range batch {
		al.recent[(e.Index-1)%recentLimit] = e
	}
	return nil
}

func (al *AuditLogger) broadcast(e AuditEntry) {
	al.subMu.RLock()
	defer al.subMu.RUnlock()
	for _, ch := range al.subscribers {
		select {
		case ch <- e:
		default:
		}
	}
}

// Counters describe decisions accepted by Log, including any that cannot be
// committed. The dropped and write_errors counters distinguish those cases.
func (al *AuditLogger) Log(e AuditEntry) {
	if al == nil {
		return
	}
	al.sendMu.RLock()
	defer al.sendMu.RUnlock()
	if al.closed {
		return
	}
	al.totalReqs.Add(1)
	switch e.Decision {
	case "ALLOW":
		al.allowReqs.Add(1)
	case "DENY":
		al.denyReqs.Add(1)
	case "SHADOW_DENY":
		al.shadowDenyReqs.Add(1)
	case "TLS_REJECT":
		al.tlsRejectReqs.Add(1)
	case "RATE_LIMITED":
		al.rateLimitReqs.Add(1)
	case "ERROR":
		al.errorReqs.Add(1)
	}
	select {
	case al.entryChan <- e:
	default:
		al.dropped.Add(1)
	}
}

func (al *AuditLogger) Subscribe() (chan AuditEntry, func()) {
	ch := make(chan AuditEntry, 100)
	if al != nil {
		al.sendMu.RLock()
		defer al.sendMu.RUnlock()
	}
	if al == nil || al.closed {
		close(ch)
		return ch, func() {}
	}
	al.subMu.Lock()
	al.subscribers = append(al.subscribers, ch)
	al.subMu.Unlock()
	return ch, func() {
		al.subMu.Lock()
		defer al.subMu.Unlock()
		for i, sub := range al.subscribers {
			if ch == sub {
				al.subscribers = append(al.subscribers[:i], al.subscribers[i+1:]...)
				close(ch)
				return
			}
		}
	}
}

func (al *AuditLogger) Close() error {
	if al == nil {
		return nil
	}
	al.closeOnce.Do(func() {
		al.sendMu.Lock()
		al.closed = true
		close(al.entryChan)
		close(al.stopVerify)
		al.sendMu.Unlock()
		<-al.done
		<-al.verifierDone
		al.subMu.Lock()
		for _, ch := range al.subscribers {
			close(ch)
		}
		al.subscribers = nil
		al.subMu.Unlock()
		al.verifyMu.Lock()
		al.mu.Lock()
		al.closeErr = errors.Join(al.writeErr, al.verifyErr, al.file.Close())
		if dropped := al.dropped.Load(); dropped > 0 {
			al.closeErr = errors.Join(al.closeErr, fmt.Errorf("%d audit events dropped", dropped))
		}
		al.mu.Unlock()
		al.verifyMu.Unlock()
	})
	return al.closeErr
}

func (al *AuditLogger) LatestHash() string {
	if al == nil {
		return ""
	}
	al.mu.Lock()
	defer al.mu.Unlock()
	return al.tip.Hash
}

func (al *AuditLogger) GetMetrics() map[string]uint64 {
	if al == nil {
		al = &AuditLogger{}
	}
	return map[string]uint64{
		"total": al.totalReqs.Load(), "allow": al.allowReqs.Load(), "deny": al.denyReqs.Load(),
		"shadow_deny": al.shadowDenyReqs.Load(), "tls_reject": al.tlsRejectReqs.Load(),
		"rate_limited": al.rateLimitReqs.Load(), "error": al.errorReqs.Load(),
		"dropped": al.dropped.Load(), "write_errors": al.writeErrors.Load(), "queue_depth": uint64(len(al.entryChan)),
	}
}

func (al *AuditLogger) GetRecentEntries(limit int) ([]AuditEntry, error) {
	if al == nil {
		return []AuditEntry{}, nil
	}
	if limit <= 0 || limit > recentLimit {
		limit = recentLimit
	}
	al.mu.Lock()
	defer al.mu.Unlock()
	n := min(al.tip.Index, uint64(limit))
	result := make([]AuditEntry, n)
	for i := range result {
		result[i] = al.recent[(al.tip.Index-n+uint64(i))%recentLimit]
	}
	return result, nil
}

func VerifyAuditFile(path string) (int, error) {
	f, err := os.Open(path)
	if err != nil {
		return 0, err
	}
	defer f.Close()
	tip, err := ledger.Verify(f, nil)
	return int(tip.Index), err
}
