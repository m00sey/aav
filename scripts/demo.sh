#!/usr/bin/env bash
#
# End-to-end happy path: schemas -> trust chain -> wrapper -> dossier -> verify PASS,
# then the two negative cases (tampered PDF, revoked credential).
#
# PREREQUISITE: the demo witness pool MUST already be running in another terminal:
#
#     scripts/run_witnesses.sh      # or:  make witnesses
#
# (wan/wil/wes on HTTP 5642/5643/5644). The trust chain is witnessed, so this demo
# fails fast if the pool is not up.
#
set -euo pipefail
cd "$(dirname "$0")/.."

if ! nc -z localhost 5642 2>/dev/null; then
  echo "ERROR: demo witness pool not reachable on localhost:5642." >&2
  echo "Start it first:  scripts/run_witnesses.sh   (or: make witnesses)" >&2
  exit 1
fi

# Reproducible from clean: wipe prior emitted state (keystores/KELs/TELs/CESR)
# so AIDs/registries can be re-incepted. State lives under artifacts/, never ~/.keri.
echo "==> Reset artifacts/"
rm -rf artifacts

echo "==> SAIDify schemas"
uv run aav saidify-schemas

echo
echo "==> Trust chain (Phase 1): root (GLEIF stub) -> QVI -> LE -> ECR, witnessed + emitted as CESR"
uv run aav trust-chain --name demo --witnessed

echo
echo "==> Wrap documents (Phase 2): xSAID + issuee-less Foreign Artifact Wrapper per AAV component"
uv run aav wrap samples/aav/* --name demo

echo
echo "==> Assemble dossier (Phase 3): edges -> wrapper + ECR, emit self-contained bundle"
uv run aav dossier --name demo

echo
echo "==> Verify (Phase 4): independent replay under acceptance policy -> VALID (key state, not a CA)"
uv run aav verify

echo
echo "================  Phase 5: negative cases (each must FAIL)  ================"

echo
echo "==> Negative 1: tamper one component document (flip a byte) -> verify must FAIL at documents"
mkdir -p artifacts/tampered_docs
cp samples/aav/* artifacts/tampered_docs/
uv run python -c "import glob; p=sorted(glob.glob('artifacts/tampered_docs/*.pdf'))[0]; b=bytearray(open(p,'rb').read()); b[-50]^=1; open(p,'wb').write(b); print('tampered:', p)"
if uv run aav verify artifacts/dossier.cesr artifacts/tampered_docs; then
  echo "UNEXPECTED PASS"; exit 1; else echo "   ^ FAILed as expected (tampered document)"; fi

echo
echo "==> Negative 2: revoke the ECR credential -> verify must FAIL at revocation"
uv run aav revoke --name demo
if uv run aav verify; then
  echo "UNEXPECTED PASS"; exit 1; else echo "   ^ FAILed as expected (revoked ECR)"; fi

echo
echo "Phases 0-5 complete: happy path PASS, both negative cases FAIL as expected."
