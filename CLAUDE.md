# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A proof of concept that submits and verifies a LOU **Annual Accreditation
Verification (AAV)** as a **Verifiable Dossier** — component documents wrapped as
Foreign Artifact Wrappers, bound with the signer's vLEI authority into one
issuee-less Dossier ACDC, anchored in a real KEL with witnesses, and verified
against key state rather than a CA. Python + keripy (pinned `1.2.x`, resolved
`1.2.13`); CLI-driven, file-based, reproducible from clean.

**`docs/implementation-guide.md` is the source of truth** for the design, the
schemas, the verification algorithm + acceptance policy, the data shapes, and the
**keripy implementation notes (§6)** — read it before changing the credential or
verify machinery. The other durable deliverables are `docs/aav-requirements.md`
(+ the two CSVs) and `schemas/dossier.json`. Everything else here is the reference
implementation backing the guide.

## Current state

Complete and tested end to end. `make demo` (witnesses required) runs:
trust chain (root → **QVI** → LE → **ECR**, witnessed) → wrap **N component
documents** (`aav wrap samples/aav/*`, one Foreign Artifact Wrapper per file) →
dossier (issuee-less; `a` = the full AAV cover sheet v2.5; `e` = `authority`→ECR +
one `artifact{i}` edge per wrapper; self-contained CESR bundle + the documents) →
**verifier** under an explicit `verify.Policy` (ingest → graph-root → governance →
SAID → signature → edges→root → revocation → documents; verdict **VALID / INVALID
/ INDETERMINATE**) → negative cases (tamper → INVALID at `documents`; revoke ECR →
INVALID at `revocation`; ungoverned schema → INDETERMINATE at `governance`).
`uv run pytest` = 14 passed.

## Commands

`uv` manages everything (the venv pins keri `1.2.x`, isolated from the system `kli`).

| Task | Command |
|------|---------|
| Install / sync venv | `make install` |
| SAIDify schemas | `make schemas` |
| Demo witness pool (leave running) | `make witnesses` |
| End-to-end demo (witnesses up) | `make demo` |
| Tests | `make test` |
| Single test | `uv run pytest tests/test_schemas.py::test_saidify_is_idempotent_and_sets_id` |
| Wipe emitted artifacts | `make clean` |
| CLI | `uv run aav --help` |

## Key facts when editing code

- **Schemas are flat Draft-7, no `allOf`/`$ref`/`definitions`.** keripy validates
  with `Schemer(resolver=None)`, so any `$ref` rejects the credential. Re-run
  `make schemas` after any `schemas/*.json` edit — the SAID shifts and downstream
  `s` references move. (Base-schema conformance is a swap-time concern; guide §3/§6.)
- **Trust chain is QVI-tiered:** GLEIF-stub root → QVI cred → LE cred (LE-issued
  ECR variant). Edge operators are keripy defaults — wrapper edges NI2I, the ECR/
  LE/QVI edges I2I by natural issuer-to-issuee match. Verification roots at GLEIF
  via `QVI.issuer ∈ policy.roots`.
- **CLI phases share a persistent env + `artifacts/manifest.json`** (`keystore.open_environment`
  reopens state). Re-running an inception phase fails with `Already incepted`;
  `demo.sh` wipes `artifacts/` first. Single issuances (wrapper, dossier) go
  through `keystore.drive`; the chain through `trust_chain.ChainBuilder`.
- **Witnessed runs need the demo pool up** (`make witnesses`, HTTP 5642/3/4).
  `--witnessed` / `test_trust_chain_witnessed.py` exercise it (auto-skips when the
  pool is down). Without it, issuance is KEL-anchored but not receipted.
- **The verifier** (`verify.py`) takes a `Policy` (governed schema SAIDs, trusted
  roots, reference time) and returns a tri-state `Report`; it sources credential
  content from the stream (`cesr.extract_acdcs`) and state from a fresh Tevery.
  Deep mechanics in guide §5/§6.

## Layout

```
docs/    implementation-guide.md · aav-requirements.md (+ .csv ×2) · diagrams/
schemas/ dossier · foreign_artifact · qualified_vlei_issuer · legal_entity · engagement_context_role
src/aav/ keystore trust_chain xsaid wrapper dossier coversheet cesr verify manifest schemas cli
scripts/ run_witnesses.sh · demo.sh · saidify_schemas.py
tests/   happy_path (single+multi) · tampered · revoked · ungoverned · trust_chain (+witnessed) · schemas · wrapper · dossier
samples/ contract-2026-001.pdf · aav/ (mixed-type AAV components)
```

Inputs (not code): `0_AAV Checklist v2.5.xlsx`, the `RequirementDefinition…v0.1.xlsx`.
`artifacts/` is gitignored emitted state.
