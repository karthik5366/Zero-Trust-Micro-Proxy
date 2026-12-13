package main

import (
	"encoding/json"
	"errors"
	"fmt"
	"log"
	"os"
	"path/filepath"
	"runtime"
	"sort"
	"strings"
	"sync"
)

// The rename is the commit point. A failed preparatory operation cannot
// truncate the current file. Directory mounts support same-directory renames.
func commitFile(path string, data []byte) error {
	dir := filepath.Dir(path)
	f, err := os.CreateTemp(dir, ".zetashield-*")
	if err != nil {
		return err
	}
	tmp := f.Name()
	defer os.Remove(tmp)
	if _, err = f.Write(data); err == nil {
		err = f.Sync()
	}
	if closeErr := f.Close(); err == nil {
		err = closeErr
	}
	if err != nil {
		return err
	}
	if err = os.Rename(tmp, path); err != nil {
		return err
	}
	// Windows does not support fsync on directories. On other platforms
	// report an unavailable metadata barrier without reversing a committed rename.
	if runtime.GOOS != "windows" {
		d, err := os.Open(dir)
		if err == nil {
			err = d.Sync()
			d.Close()
		}
		if err != nil {
			log.Printf("[state] committed %s, directory sync unavailable: %v", path, err)
		}
	}
	return nil
}

// With a configured state directory the seed stays read-only. Subsequent
// restarts use only the committed policy, even when a different image boots.
func initAccessState(seed, dir string) error {
	path := seed
	if dir != "" {
		if err := os.MkdirAll(dir, 0700); err != nil {
			return err
		}
		path = filepath.Join(dir, "policy.yaml")
		// A committed store must contain both files. Silently returning to
		// the seed after partial data loss could re-enable revoked access.
		marker := filepath.Join(dir, ".initialized")
		if _, err := os.Stat(marker); err == nil {
			for _, name := range []string{path, filepath.Join(dir, "revocations.json")} {
				if _, err := os.Stat(name); err != nil {
					return fmt.Errorf("incomplete access state: %w", err)
				}
			}
		} else if !errors.Is(err, os.ErrNotExist) {
			return err
		}
		if _, err := os.Stat(path); errors.Is(err, os.ErrNotExist) {
			data, err := os.ReadFile(seed)
			if err != nil {
				return err
			}
			cfg, err := parsePolicy(data)
			if err != nil {
				return err
			}
			if err := applyAndPersistPolicy(cfg, path); err != nil {
				return err
			}
		} else if err != nil {
			return err
		}
	}
	if err := loadPolicy(path); err != nil {
		return err
	}
	setActiveMode("enforce")
	if err := restoreRevocations(); err != nil {
		return err
	}
	if dir != "" {
		if _, err := os.Stat(revocationPath()); errors.Is(err, os.ErrNotExist) {
			if err := commitFile(revocationPath(), []byte("[]\n")); err != nil {
				return err
			}
		} else if err != nil {
			return err
		}
		marker := filepath.Join(dir, ".initialized")
		if _, err := os.Stat(marker); errors.Is(err, os.ErrNotExist) {
			return commitFile(marker, []byte("1\n"))
		} else if err != nil {
			return err
		}
	}
	return nil
}

var revocationMu sync.Mutex

func revocationPath() string {
	return filepath.Join(filepath.Dir(getPolicyPath()), "revocations.json")
}

// Only used on process startup, before accepting requests.
func restoreRevocations() error {
	revocationMu.Lock()
	defer revocationMu.Unlock()
	data, err := os.ReadFile(revocationPath())
	ids := []string{}
	if err == nil {
		if err := json.Unmarshal(data, &ids); err != nil || ids == nil {
			return fmt.Errorf("invalid emergency revocation store %s", revocationPath())
		}
		for _, id := range ids {
			if strings.TrimSpace(id) == "" || id != expandSPIFFEIdentity(id) {
				return fmt.Errorf("invalid emergency identity in %s", revocationPath())
			}
		}
	} else if !errors.Is(err, os.ErrNotExist) {
		return err
	}
	dynamicRevoked.Range(func(k, v any) bool { dynamicRevoked.Delete(k); return true })
	for _, id := range ids {
		dynamicRevoked.Store(id, true)
	}
	return nil
}

func emergencySet() map[string]bool {
	ids := make(map[string]bool)
	dynamicRevoked.Range(func(k, v any) bool { ids[k.(string)] = true; return true })
	return ids
}

func sortedIDs(ids map[string]bool) []string {
	out := make([]string, 0, len(ids))
	for id := range ids {
		out = append(out, id)
	}
	sort.Strings(out)
	return out
}

func changeRevocation(id string, revoke bool) error {
	revocationMu.Lock()
	defer revocationMu.Unlock()
	if getPolicyPath() == "" {
		return errors.New("policy path unavailable")
	}
	ids := emergencySet()
	if revoke {
		ids[id] = true
	} else {
		delete(ids, id)
	}
	data, err := json.Marshal(sortedIDs(ids))
	if err != nil {
		return err
	}
	if err := commitFile(revocationPath(), append(data, '\n')); err != nil {
		return err
	}
	if revoke {
		dynamicRevoked.Store(id, true)
	} else {
		dynamicRevoked.Delete(id)
	}
	return nil
}

func revokedLists(snap *GatewaySnapshot) (all, static, emergency []string) {
	ids := emergencySet()
	emergency = sortedIDs(ids)
	static = []string{}
	if snap != nil {
		static = sortedIDs(snap.RevokedSet)
		for _, id := range static {
			ids[id] = true
		}
	}
	return sortedIDs(ids), static, emergency
}
