.PHONY: help certs test race vet build up down logs demo redteam bench verify-ledger

GO_DIR := data-plane-proxy
MOCK_DIR := mock-apps
CTL := python control-plane/zetashield_ctl.py

help:
	@echo "ZetaShield V2.2 Enterprise — Operator Makefile"
	@echo ""
	@echo "Targets:"
	@echo "  make certs          Generate Root CA, workload certs, proxy cert, and Test 6 attacker cert"
	@echo "  make vet            Run go vet across data-plane-proxy"
	@echo "  make build          Build gateway, loadtest, and verifyaudit binaries"
	@echo "  make test           Run Go unit tests"
	@echo "  make race           Run Go unit tests with -race (Race Detector)"
	@echo "  make up             Build and start 3-bridge Docker Compose mesh"
	@echo "  make down           Stop and tear down Docker Compose containers"
	@echo "  make logs           Follow gateway container logs"
	@echo "  make demo           Run the 7-test adversarial verification suite"
	@echo "  make redteam        Fire 20 mixed traffic/attack requests via redteam_sim.py"
	@echo "  make bench          Run V2.2 concurrent 50-worker / 2000-request stress benchmark"
	@echo "  make verify-ledger  Verify SHA-256 cryptographic audit hash chain inside zeta-gateway"

certs:
	cd certs && MSYS_NO_PATHCONV=1 bash generate_ca.sh
	cd certs && MSYS_NO_PATHCONV=1 bash issue_cert.sh frontend-service 90
	cd certs && MSYS_NO_PATHCONV=1 bash issue_cert.sh orders-service 90
	cd certs && MSYS_NO_PATHCONV=1 bash issue_cert.sh payments-service 90
	cd certs && MSYS_NO_PATHCONV=1 bash issue_cert.sh proxy 90
	cd certs && MSYS_NO_PATHCONV=1 openssl req -x509 -newkey rsa:2048 -nodes -keyout attacker-key.pem -out attacker.pem -days 30 -subj "/CN=frontend-service" -addext "subjectAltName=URI:spiffe://zetashield.local/ns/default/sa/frontend-service"

vet:
	cd $(GO_DIR) && go vet ./...

build:
	cd $(GO_DIR) && go build ./...

test:
	cd $(GO_DIR) && go test -v -count=1 ./...

race:
	cd $(GO_DIR) && go test -v -race -count=1 ./...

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
