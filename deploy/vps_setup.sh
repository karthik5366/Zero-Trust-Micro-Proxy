#!/usr/bin/env bash
# Compatibility entry point. All settings, checks and deploy logic live in ec2.py.
set -euo pipefail
umask 077
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
exec python3 -I deploy/ec2.py "$@"
