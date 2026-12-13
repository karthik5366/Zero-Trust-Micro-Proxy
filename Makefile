.PHONY: help certs test race vet build up down logs demo lab-down bench steady verify-ledger verify-all

PYTHON ?= python3
GO_DIR := data-plane-proxy
CA_DIR := control-plane/ca-server

help:
	@echo "ZetaShield 2.4 | make up / down for the four-service deployment"
	@echo "make verify-all / demo / bench / steady / lab-down for the separate lab"
	@echo "make test / race / vet / build for development"

certs:
	$(PYTHON) scripts/setup.py

vet:
	cd $(GO_DIR) && go vet ./...
	cd $(CA_DIR) && go vet ./...

build:
	cd $(GO_DIR) && go build ./...
	cd $(CA_DIR) && go build ./...

test:
	cd $(GO_DIR) && go test -count=1 ./...
	cd $(CA_DIR) && go test -count=1 ./...
	$(PYTHON) -m unittest discover -s scripts
	node --test telemetry-dashboard/model.test.cjs

race:
	cd $(GO_DIR) && go test -race -count=1 ./...
	cd $(CA_DIR) && go test -race -count=1 ./...

up: certs
	docker compose up --build -d

down:
	docker compose down

logs:
	docker compose logs -f gateway

demo:
	$(PYTHON) scripts/review.py demo --open

lab-down:
	$(PYTHON) scripts/review.py down

bench:
	$(PYTHON) scripts/review.py bench

steady:
	$(PYTHON) scripts/review.py up
	$(PYTHON) scripts/steady.py

verify-ledger:
	docker compose exec -T gateway /app/verifyaudit -file /app/logs/audit.log.jsonl

verify-all:
	$(PYTHON) scripts/review.py verify
