.PHONY: help certs test race vet build up down logs demo redteam bench verify-ledger verify-all

GO_DIR := data-plane-proxy
CA_DIR := control-plane/ca-server
MOCK_DIR := mock-apps
CTL := python control-plane/zetashield_ctl.py

help:
	@echo "ZetaShield V2.3 Enterprise — Operator Makefile"
	@echo ""
	@echo "Targets:"
	@echo "  make certs          Generate Root CA, workload certs, proxy cert, and Test 6 attacker cert"
	@echo "  make vet            Run go vet across data-plane-proxy and control-plane/ca-server"
	@echo "  make build          Build gateway, ca-server, loadtest, and verifyaudit binaries"
	@echo "  make test           Run Go unit tests across all modules"
	@echo "  make race           Run Go unit tests with -race (Race Detector) across all modules"
	@echo "  make up             Build and start 4-container Docker Compose mesh"
	@echo "  make down           Stop and tear down Docker Compose containers"
	@echo "  make logs           Follow gateway container logs"
	@echo "  make demo           Run the 7-test adversarial verification suite"
	@echo "  make redteam        Fire 20 mixed traffic/attack requests via redteam_sim.py"
	@echo "  make bench          Run concurrent 50-worker / 2000-request stress benchmark"
	@echo "  make verify-ledger  Verify SHA-256 cryptographic audit hash chain inside zeta-gateway"
	@echo "  make verify-all     Run 6-pillar 1-command master enterprise verifier"

certs:
	cd certs && MSYS_NO_PATHCONV=1 bash generate_ca.sh
	cd certs && MSYS_NO_PATHCONV=1 bash issue_cert.sh frontend-service 90
	cd certs && MSYS_NO_PATHCONV=1 bash issue_cert.sh orders-service 90
	cd certs && MSYS_NO_PATHCONV=1 bash issue_cert.sh payments-service 90
	cd certs && MSYS_NO_PATHCONV=1 bash issue_cert.sh proxy 90
	cd certs && MSYS_NO_PATHCONV=1 openssl req -x509 -newkey rsa:2048 -nodes -keyout attacker-key.pem -out attacker.pem -days 30 -subj "/CN=frontend-service" -addext "subjectAltName=URI:spiffe://zetashield.local/ns/default/sa/frontend-service"

vet:
	cd $(GO_DIR) && go vet ./...
	cd $(CA_DIR) && go vet ./...

build:
	cd $(GO_DIR) && go build ./...
	cd $(CA_DIR) && go build ./...

test:
	cd $(GO_DIR) && go test -v -count=1 ./...
	cd $(CA_DIR) && go test -v -count=1 ./...

race:
	cd $(GO_DIR) && go test -v -race -count=1 ./...
	cd $(CA_DIR) && go test -v -race -count=1 ./...

up:
	docker compose up --build -d

down:
	docker compose down

logs:
	docker logs -f zeta-gateway

demo:
	cd $(MOCK_DIR) && python client.py

redteam:
	python $(MOCK_DIR)/redteam_sim.py --count 20

bench:
	cd $(GO_DIR) && go run ./cmd/loadtest -n 2000 -c 50

verify-ledger:
	docker exec zeta-gateway /app/verifyaudit -file /app/logs/audit.log.jsonl

verify-all:
	python scripts/verify_enterprise.py
