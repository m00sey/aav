#!/usr/bin/env bash
#
# Bring up the standard keripy demo witness pool (wan / wil / wes) on their
# usual ports (5642-5644 + 5621-5623 TCP). Leave this running in its own
# terminal; the issuer/verifier reference these witnesses' AIDs and OOBIs.
#
# Verify a witness is reachable once it's up, e.g.:
#   curl -s http://localhost:5642/oobi/BBilc4-L3tFUnfM_wJr4S4OJanAv_VmF_dJNN6vkf2Ha
#
set -euo pipefail

# Use the project venv's kli so the witness pool runs keri 1.2.x (the system
# kli may be a different line). uv run resolves the locked environment.
cd "$(dirname "$0")/.."

echo "Starting keripy demo witness pool (wan/wil/wes), Ctrl-C to stop..."
exec uv run kli witness demo
