// cmd/loadtest/main.go — ZetaShield V2.4 Concurrent Stress Benchmark
//
// Measures real multi-worker throughput (RPS) and tail latency (P50 / P95 / P99):
//
//	direct-to-backend latency  vs  through-gateway mTLS enforcement
package main

import (
	"crypto/tls"
	"crypto/x509"
	"flag"
	"fmt"
	"io"
	"net/http"
	"os"
	"sort"
	"sync"
	"sync/atomic"
	"time"
)

type benchResult struct {
	mode        string
	concurrency int
	total       int
	ok200       int64
	rate429     int64
	errors      int64
	wallTime    time.Duration
	rps         float64
	mean        time.Duration
	p50         time.Duration
	p95         time.Duration
	p99         time.Duration
}

func newDirectClient(concurrency int) *http.Client {
	poolSize := concurrency * 2
	if poolSize < 16 {
		poolSize = 16
	}
	return &http.Client{
		Timeout: 10 * time.Second,
		Transport: &http.Transport{
			MaxIdleConns:        poolSize,
			MaxIdleConnsPerHost: poolSize,
			IdleConnTimeout:     90 * time.Second,
		},
	}
}

func newMTLSClient(concurrency int) *http.Client {
	certsDir := os.Getenv("ZS_CERTS_DIR")
	if certsDir == "" {
		certsDir = "../certs"
	}

	caPEM, err := os.ReadFile(certsDir + "/ca.pem")
	if err != nil {
		panic("cannot read CA cert: " + err.Error())
	}
	pool := x509.NewCertPool()
	pool.AppendCertsFromPEM(caPEM)

	cert, err := tls.LoadX509KeyPair(certsDir+"/frontend-service.pem", certsDir+"/frontend-service-key.pem")
	if err != nil {
		panic("cannot load client cert: " + err.Error())
	}

	poolSize := concurrency * 2
	if poolSize < 16 {
		poolSize = 16
	}

	return &http.Client{
		Timeout: 10 * time.Second,
		Transport: &http.Transport{
			MaxIdleConns:        poolSize,
			MaxIdleConnsPerHost: poolSize,
			IdleConnTimeout:     90 * time.Second,
			TLSClientConfig: &tls.Config{
				RootCAs:      pool,
				Certificates: []tls.Certificate{cert},
			},
		},
	}
}

func runConcurrentBench(mode string, client *http.Client, targetURL string, totalReqs, concurrency int) benchResult {
	// Warm up connection pool briefly
	for i := 0; i < concurrency && i < 10; i++ {
		if resp, err := client.Get(targetURL); err == nil {
			io.Copy(io.Discard, resp.Body)
			resp.Body.Close()
		}
	}

	latencies := make([]time.Duration, totalReqs)
	var nextIdx atomic.Int64
	var ok200 atomic.Int64
	var rate429 atomic.Int64
	var errCount atomic.Int64

	var wg sync.WaitGroup
	wg.Add(concurrency)

	startWall := time.Now()
	for w := 0; w < concurrency; w++ {
		go func() {
			defer wg.Done()
			for {
				idx := int(nextIdx.Add(1) - 1)
				if idx >= totalReqs {
					return
				}

				t0 := time.Now()
				resp, err := client.Get(targetURL)
				if err != nil {
					errCount.Add(1)
					continue
				}
				_, readErr := io.Copy(io.Discard, resp.Body)
				resp.Body.Close()
				if readErr != nil {
					errCount.Add(1)
					continue
				}

				if resp.StatusCode == http.StatusOK {
					latencies[idx] = time.Since(t0)
					ok200.Add(1)
				} else if resp.StatusCode == http.StatusTooManyRequests {
					rate429.Add(1)
				} else {
					errCount.Add(1)
				}
			}
		}()
	}
	wg.Wait()
	wall := time.Since(startWall)

	success := latencies[:0]
	for _, d := range latencies {
		if d > 0 {
			success = append(success, d)
		}
	}
	mean, p50, p95, p99 := computePercentiles(success)
	rps := float64(ok200.Load()) / wall.Seconds()

	return benchResult{
		mode:        mode,
		concurrency: concurrency,
		total:       totalReqs,
		ok200:       ok200.Load(),
		rate429:     rate429.Load(),
		errors:      errCount.Load(),
		wallTime:    wall,
		rps:         rps,
		mean:        mean,
		p50:         p50,
		p95:         p95,
		p99:         p99,
	}
}

func computePercentiles(l []time.Duration) (mean, p50, p95, p99 time.Duration) {
	if len(l) == 0 {
		return 0, 0, 0, 0
	}
	sorted := make([]time.Duration, len(l))
	copy(sorted, l)
	sort.Slice(sorted, func(i, j int) bool { return sorted[i] < sorted[j] })

	var sum time.Duration
	for _, d := range sorted {
		sum += d
	}

	idx := func(pct int) int {
		i := (len(sorted)*pct+99)/100 - 1
		if i >= len(sorted) {
			i = len(sorted) - 1
		}
		return i
	}

	return sum / time.Duration(len(sorted)), sorted[idx(50)], sorted[idx(95)], sorted[idx(99)]
}

func main() {
	defaultDirect := os.Getenv("ZS_DIRECT_URL")
	if defaultDirect == "" {
		defaultDirect = "http://127.0.0.1:9091/orders/list"
	}
	defaultGW := os.Getenv("ZS_GATEWAY_URL")
	if defaultGW == "" {
		defaultGW = "https://127.0.0.1:8443/orders/list"
	}

	totalReqs := flag.Int("n", 2000, "Total requests per mode")
	concurrency := flag.Int("c", 50, "Concurrent worker goroutines")
	directURL := flag.String("direct", defaultDirect, "Direct backend URL")
	gwURL := flag.String("gateway", defaultGW, "Zero-Trust gateway URL")
	flag.Parse()

	if *totalReqs <= 0 {
		*totalReqs = 2000
	}
	if *concurrency <= 0 {
		*concurrency = 50
	}
	if *concurrency > *totalReqs {
		*concurrency = *totalReqs
	}

	directClient := newDirectClient(*concurrency)
	gatewayClient := newMTLSClient(*concurrency)

	fmt.Printf("ZetaShield V2.4 — Concurrent Stress Benchmark (%d requests, %d workers)\n", *totalReqs, *concurrency)
	fmt.Printf("Direct URL:  %s\n", *directURL)
	fmt.Printf("Gateway URL: %s\n\n", *gwURL)

	directRes := runConcurrentBench("Direct to backend", directClient, *directURL, *totalReqs, *concurrency)
	directClient.CloseIdleConnections()

	gwRes := runConcurrentBench("Through ZetaShield", gatewayClient, *gwURL, *totalReqs, *concurrency)
	gatewayClient.CloseIdleConnections()

	fmt.Println("────────────────────────────────────────────────────────────────────────────────────────────────────")
	fmt.Printf("%-20s | %-7s | %-6s | %-8s | %-6s | %-10s | %-10s | %-10s | %-10s\n",
		"MODE", "WORKERS", "REQS", "200 OK%", "ERRS", "200 RPS", "P50", "P95", "P99")
	fmt.Println("────────────────────────────────────────────────────────────────────────────────────────────────────")
	for _, r := range []benchResult{directRes, gwRes} {
		if r.ok200 == 0 {
			fmt.Printf("%-20s | 0/%d successful. Latency unavailable.\n", r.mode, r.total)
			continue
		}
		okPct := (float64(r.ok200) / float64(r.total)) * 100.0
		fmt.Printf("%-20s | %-7d | %-6d | %6.2f%%  | %-6d | %-10.1f | %-10s | %-10s | %-10s\n",
			r.mode, r.concurrency, r.total, okPct, r.errors+r.rate429, r.rps,
			r.p50.Round(time.Microsecond), r.p95.Round(time.Microsecond), r.p99.Round(time.Microsecond))
	}
	fmt.Println("────────────────────────────────────────────────────────────────────────────────────────────────────")
	if gwRes.ok200 == 0 || directRes.ok200 == 0 {
		fmt.Println("Overhead unavailable. Both targets require successful responses.")
		if gwRes.ok200 == 0 {
			os.Exit(1)
		}
		return
	}
	fmt.Printf("\nDirect Mean Latency:          %s (wall: %s)\n", directRes.mean.Round(time.Microsecond), directRes.wallTime.Round(time.Millisecond))
	fmt.Printf("ZetaShield Mean Latency:      %s (wall: %s)\n", gwRes.mean.Round(time.Microsecond), gwRes.wallTime.Round(time.Millisecond))
	fmt.Printf("Median difference:            %s (P50 diff)\n", (gwRes.p50 - directRes.p50).Round(time.Microsecond))
	if directRes.rate429 > 0 || gwRes.rate429 > 0 {
		fmt.Printf("Rate-Limited (429):           Direct=%d, Gateway=%d\n", directRes.rate429, gwRes.rate429)
	}
	fmt.Println("\nOnly complete HTTP 200 responses contribute to percentiles and throughput.")
}
