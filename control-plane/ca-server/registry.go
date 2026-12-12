package main

import (
	"crypto/sha256"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"runtime"
	"time"
)

var errRepeatedRenewal = errors.New("this renewal request was already used")

// This small single-writer registry persists metadata only, never tokens, CSRs
// or key material. A new trust root starts a separate issuance history.
func (s *CAServer) registryPath() string {
	return filepath.Join(s.cfg.StateDir, fmt.Sprintf("issued-%x.json", sha256.Sum256(s.caCert.Raw)))
}

func (s *CAServer) loadRegistry() error {
	if err := os.MkdirAll(s.cfg.StateDir, 0700); err != nil {
		return err
	}
	b, err := os.ReadFile(s.registryPath())
	if errors.Is(err, os.ErrNotExist) {
		return nil
	}
	if err != nil {
		return err
	}
	if err = json.Unmarshal(b, &s.issued); err != nil {
		return err
	}
	if s.issued == nil {
		return errors.New("expected an array of issued records")
	}
	seen := make(map[string]bool, len(s.issued))
	for i := range s.issued {
		rec := &s.issued[i]
		issuedAt, err := time.Parse(time.RFC3339, rec.IssuedAt)
		if err != nil {
			return err
		}
		rec.ExpiresAtTime, err = time.Parse(time.RFC3339, rec.ExpiresAt)
		if err != nil {
			return err
		}
		if rec.Serial == "" || seen[rec.Serial] || !servicePattern.MatchString(rec.Service) ||
			rec.SpiffeID != spiffePrefix+rec.Service || !rec.ExpiresAtTime.After(issuedAt) {
			return fmt.Errorf("invalid issuance record at index %d", i)
		}
		seen[rec.Serial] = true
		switch rec.Type {
		case "bootstrap":
			if rec.RenewalID != "" {
				return errors.New("unexpected bootstrap renewal ID")
			}
		case "renewal":
			if len(rec.RenewalID) != 64 || s.renewals[rec.RenewalID] {
				return errors.New("invalid renewal ID")
			}
			s.renewals[rec.RenewalID] = true
		default:
			return errors.New("unknown issuance type")
		}
	}
	return nil
}

// An unsuccessful write leaves the previous file and visible registry intact.
// The same-directory rename is the commit point.
func (s *CAServer) recordIssued(rec IssuedRecord) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.renewals[rec.RenewalID] {
		return errRepeatedRenewal
	}
	next := append(s.issued, rec)
	f, err := os.CreateTemp(s.cfg.StateDir, ".issuing-*")
	if err != nil {
		return errors.New("cannot open issuance registry for writing")
	}
	defer os.Remove(f.Name())
	err = json.NewEncoder(f).Encode(next)
	if err == nil {
		err = f.Sync()
	}
	if closeErr := f.Close(); err == nil {
		err = closeErr
	}
	if err != nil || os.Rename(f.Name(), s.registryPath()) != nil {
		return errors.New("could not commit issuance registry")
	}
	s.issued = next
	if rec.RenewalID != "" {
		s.renewals[rec.RenewalID] = true
	}
	if runtime.GOOS != "windows" {
		dir, err := os.Open(s.cfg.StateDir)
		if err != nil {
			return errors.New("cannot open registry directory for sync")
		}
		defer dir.Close()
		if err = dir.Sync(); err != nil {
			return errors.New("cannot sync registry directory")
		}
	}
	return nil
}
