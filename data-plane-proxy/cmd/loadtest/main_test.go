package main

import (
	"net/http"
	"net/http/httptest"
	"testing"
	"time"
)

func TestFailedRequestsAreNotSuccessfulWork(t *testing.T) {
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { w.WriteHeader(429) }))
	defer srv.Close()
	result := runConcurrentBench("refused", srv.Client(), srv.URL, 8, 2)
	if result.ok200 != 0 || result.rps != 0 || result.p50 != 0 || result.rate429 != 8 {
		t.Fatal(result)
	}
}

func TestNearestRank(t *testing.T) {
	values := make([]time.Duration, 100)
	for i := range values {
		values[i] = time.Duration(i + 1)
	}
	_, a, b, c := computePercentiles(values)
	if a != 50 || b != 95 || c != 99 {
		t.Fatal(a, b, c)
	}
}
