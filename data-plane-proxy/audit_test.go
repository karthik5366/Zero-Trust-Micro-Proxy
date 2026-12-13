package main

import (
	"bufio"
	"bytes"
	"errors"
	"os"
	"path/filepath"
	"sync"
	"testing"
	"time"
)

type failedSink struct{}

func (failedSink) Write([]byte) (int, error) { return 0, errors.New("simulated storage failure") }

func TestFailedWriteLeavesLedgerAtSyncedTip(t *testing.T) {
	path := filepath.Join(t.TempDir(), "audit.jsonl")
	a, err := NewAuditLogger(path)
	if err != nil {
		t.Fatal(err)
	}
	ch, unsubscribe := a.Subscribe()
	defer unsubscribe()
	a.Log(AuditEntry{Decision: "ALLOW", PolicyRevision: "first"})
	select {
	case row := <-ch:
		if row.Index != 1 {
			t.Fatal(row)
		}
	case <-time.After(3 * time.Second):
		t.Fatal("expected first event")
	}
	a.mu.Lock()
	a.writer = bufio.NewWriter(failedSink{})
	a.mu.Unlock()
	a.Log(AuditEntry{Decision: "DENY", PolicyRevision: "second"})
	if err := a.Close(); err == nil {
		t.Fatal("writer error hidden")
	}
	if _, ok := <-ch; ok {
		t.Fatal("subscriber received uncommitted event")
	}
	state := a.ledgerStatus()
	if state["intact"] != false || state["written_records"] != uint64(1) || state["error_msg"] == "" {
		t.Fatal(state)
	}
	m := a.GetMetrics()
	if m["dropped"] != 1 || m["write_errors"] != 1 {
		t.Fatal(m)
	}
	if count, err := VerifyAuditFile(path); err != nil || count != 1 {
		t.Fatalf("expected first record only, got %d %v", count, err)
	}
}

func TestLedgerRestartAndInterruptedTail(t *testing.T) {
	path := filepath.Join(t.TempDir(), "audit.jsonl")
	for pass := 0; pass < 2; pass++ {
		a, err := NewAuditLogger(path)
		if err != nil {
			t.Fatal(err)
		}
		for i := 0; i < 62; i++ {
			e := AuditEntry{Decision: "ALLOW"}
			if pass == 1 {
				e.PolicyRevision = "bbabcdef1234"
			}
			a.Log(e)
		}
		if err := a.Close(); err != nil {
			t.Fatal(err)
		}
	}
	count, err := VerifyAuditFile(path)
	if err != nil || count != 124 {
		t.Fatal(count, err)
	}
	a, err := NewAuditLogger(path)
	if err != nil {
		t.Fatal(err)
	}
	recent, err := a.GetRecentEntries(100)
	if err != nil || len(recent) != 100 || recent[0].Index != 25 || recent[99].Index != 124 {
		t.Fatal("recent entry order or size")
	}
	if err := a.Close(); err != nil {
		t.Fatal(err)
	}
	raw, err := os.ReadFile(path)
	if err != nil {
		t.Fatal(err)
	}
	for _, bad := range [][]byte{raw[:len(raw)-1], append(append([]byte{}, raw...), []byte("{")...), bytes.Replace(raw, []byte("bbabcdef1234"), []byte("ccabcdef1234"), 1)} {
		if err := os.WriteFile(path, bad, 0600); err != nil {
			t.Fatal(err)
		}
		if a, err := NewAuditLogger(path); err == nil {
			a.Close()
			t.Fatal("unsafe tail accepted")
		}
		after, err := os.ReadFile(path)
		if err != nil || !bytes.Equal(after, bad) {
			t.Fatal("original evidence changed")
		}
	}
}

func TestQueueDropsAndConcurrentShutdown(t *testing.T) {
	paused := &AuditLogger{entryChan: make(chan AuditEntry, 1)}
	paused.Log(AuditEntry{})
	paused.Log(AuditEntry{})
	if m := paused.GetMetrics(); m["dropped"] != 1 || m["queue_depth"] != 1 {
		t.Fatal(m)
	}
	path := filepath.Join(t.TempDir(), "audit.jsonl")
	a, err := NewAuditLogger(path)
	if err != nil {
		t.Fatal(err)
	}
	var wg sync.WaitGroup
	for i := 0; i < 4; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for i := 0; i < 50; i++ {
				_, cancel := a.Subscribe()
				a.Log(AuditEntry{Decision: "DENY"})
				if i%10 == 0 {
					a.verify()
				}
				cancel()
			}
		}()
	}
	if err := a.Close(); err != nil {
		t.Fatal(err)
	}
	wg.Wait()
	if err := a.Close(); err != nil {
		t.Fatal(err)
	}
	if _, err := VerifyAuditFile(path); err != nil {
		t.Fatal(err)
	}
}

func TestVerificationDetectsRemovedSuffix(t *testing.T) {
	path := filepath.Join(t.TempDir(), "audit.jsonl")
	a, err := NewAuditLogger(path)
	if err != nil {
		t.Fatal(err)
	}
	ch, unsubscribe := a.Subscribe()
	defer unsubscribe()
	a.Log(AuditEntry{Decision: "DENY"})
	select {
	case <-ch:
	case <-time.After(3 * time.Second):
		t.Fatal("write did not complete")
	}
	if err := os.Truncate(path, 0); err != nil {
		t.Fatal(err)
	}
	a.verify()
	if a.ledgerStatus()["intact"] != false {
		t.Fatal("loss of the known tip was not reported")
	}
	if err := a.Close(); err == nil {
		t.Fatal("verification failure lost on close")
	}
}
