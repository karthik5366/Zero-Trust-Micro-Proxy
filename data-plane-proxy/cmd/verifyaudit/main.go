// cmd/verifyaudit/main.go — ZetaShield Cryptographic Audit Ledger Verifier
//
// Verifies the unbroken SHA-256 hash chain of audit.log.jsonl
package main

import (
	"flag"
	"fmt"
	"os"

	"github.com/karthik5366/Zero-Trust-Micro-Proxy/data-plane-proxy/internal/ledger"
)

func main() {
	filePath := flag.String("file", "audit.log.jsonl", "Path to audit.log.jsonl file")
	flag.Parse()

	// Check environment variable fallback
	if *filePath == "audit.log.jsonl" {
		if envPath := os.Getenv("ZS_AUDIT_PATH"); envPath != "" {
			*filePath = envPath
		}
	}

	fmt.Printf("ZetaShield Cryptographic Ledger Verifier\n")
	fmt.Printf("Auditing file: %s\n\n", *filePath)

	file, err := os.Open(*filePath)
	if err != nil {
		fmt.Printf("[ERROR] Cannot open audit file: %v\n", err)
		os.Exit(1)
	}
	defer file.Close()

	tip, err := ledger.Verify(file, nil)
	if err != nil {
		fmt.Printf("[ERROR] Audit verification failed after %d records: %v\n", tip.Index, err)
		os.Exit(1)
	}
	count, expectedPrevHash := tip.Index, tip.Hash
	if count == 0 {
		fmt.Println("[WARNING] Audit log is empty (0 records verified).")
		return
	}

	fmt.Printf("✅ [OK] Verified %d tamper-evident audit records.\n", count)
	fmt.Printf("   Latest block index: #%d\n", count)
	fmt.Printf("   Latest block hash:  %s\n", expectedPrevHash)
	fmt.Println("   SHA-256 chain verified for all records present in this file.")
}
