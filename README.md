# AAV PoC, Signing an Accreditation Package via Verifiable Dossier

Prove that an **AAV**, a Local Operating Unit's Annual Accreditation Verification
submission to GLEIF, a *collection* of documents, can be "signed" by committing
each document's digest into a **Verifiable Dossier**: an ACDC issued under a vLEI
role credential, anchored in a real KEL with witnesses, and verified end-to-end
against **key state rather than a CA**.

The three durable deliverables:

- **[Implementation guide](./docs/implementation-guide.md)** — the model, the
  end-to-end flow, the dossier/schemas, the edge model, the verification algorithm
  + acceptance policy, and the keripy implementation notes.
- **[Requirements](./docs/aav-requirements.md)** (`aav-requirements.csv`,
  `aav-test-cases.csv`) — structured to the GLEIF Requirement Definition template.
- **[Dossier schema](./schemas/dossier.json)** (+ the supporting vLEI/wrapper
  schemas under `schemas/`).

The rest of this repo is the **reference implementation** (`src/`, `tests/`,
`scripts/`, `samples/`) that backs the guide; `CLAUDE.md` is the agent build-brief.

## What's real vs. stubbed

**Real KERI throughout:** transferable AIDs, a local witness pool, KELs and TELs,
ACDC issuance anchored and witnessed, and a verifier that reconstructs key state
by replaying a CESR stream, not by trusting issuer in-memory state.

**Stubbed for the PoC** (each flagged where it occurs):

- The **GLEIF root** is a locally minted AID standing in for GLEIF.
- **Schemas** (`schemas/foreign_artifact.json`, `schemas/dossier.json`) are
  minimal local schemas of the right *shape* (issuer / no-issuee / edges), not
  the full normative vLEI field set. To move toward production, swap these for
  the published vLEI ACDC schemas and resolve them by SAID.
- Resolution is local-file / local-HTTP; no OOBI citation tokens or VVP passports.

The Foreign Artifact Wrapper and the Dossier are both **issuee-less**, they are
affidavits about a collection, not credentials about a subject.

## Requirements

- Python **>= 3.12.2**
- [`uv`](https://docs.astral.sh/uv/) for environment management
- **keripy `1.2.x`** (pinned in `pyproject.toml`; resolved to `1.2.13` in `uv.lock`)

## Setup

```bash
make install        # uv sync, creates .venv with keri 1.2.x + dev deps
make schemas        # SAIDify the JSON Schemas in place
```

## Running

> **Start the witness pool first.** The trust chain is witnessed, so the demo and
> the witnessed tests need the demo pool (wan/wil/wes) running in its own terminal.
> Leave it up for the duration.

```bash
make witnesses      # terminal 1: demo witness pool, leave running
make demo           # terminal 2: end-to-end pipeline (witnessed)
make test           # run the test suite (witnessed tests auto-skip if the pool is down)
```

Run a single test:

```bash
uv run pytest tests/test_schemas.py::test_saidify_is_idempotent_and_sets_id
```

The `aav` CLI is also available directly:

```bash
uv run aav --help
uv run aav saidify-schemas
```

## Status

- **Phase 0**, scaffold, schema SAIDification, witness/demo scripts. ✅
- **Phase 1**, GLEIF-stub trust chain (root → QVI → LE → ECR), KEL-anchored and
  **witnessed** against the live demo pool, emitted as a self-contained CESR stream
  and independently replayed in a fresh datastore (every controller event carries
  witness receipts to threshold). ✅
  Run it with `uv run aav trust-chain --witnessed` (writes `artifacts/trust_chain.cesr`).
  Omit `--witnessed` for a fast, pool-free run (KEL-anchored but not receipted).
- **Phase 2**, an xSAID over each component document's bytes (CESR Blake3-256
  digest, carried externally per the xSAID convention) + one **issuee-less**
  Foreign Artifact Wrapper ACDC per document, issued by the signer. ✅
  Run it with `uv run aav wrap samples/aav/*` (after `trust-chain`).
- **Phase 3**, issuee-less **Dossier** ACDC whose `a` block carries the full **AAV
  cover sheet (v2.5)** — LOU/LEI, reporting period, submitter + authorized-rep
  contacts, the seven confirmations, the attestation, and a per-component checklist
  — and whose `e` edges link every component wrapper (`artifact0…N`) and the
  signer's **ECR** role credential (`authority`), issued and KEL-anchored by the
  signer. Emits one self-contained CESR bundle (`artifacts/dossier.cesr`) plus the
  documents. ✅
  Run it with `uv run aav dossier` (after `wrap`).
- **Phase 4**, independent **verifier** under an explicit acceptance **policy**
  (governed schema-SAID allowlist, trusted root AID(s), reference time): replays
  the bundle into a fresh datastore and runs ingest → graph-root → governance →
  SAID → signature → edge traversal to a trusted root → revocation (as-of
  reference time) → re-hash **every** on-disk document. The verdict is **VALID / INVALID /
  INDETERMINATE** (an ungoverned schema SAID yields INDETERMINATE), with a per-step
  trace. ✅
  Run it with `uv run aav verify` (after `dossier`).
- **Phase 5**, negative cases: a **tampered component** → INVALID at `documents`
  (naming the file); a **revoked ECR** → INVALID at `revocation`; an **ungoverned
  schema** → INDETERMINATE at `governance`. `make demo` runs the happy path then
  the negatives; `uv run pytest` covers all of it (14 tests). ✅

The verification trace establishes trust by **reconstructing the signer's
authoritative key state from the KEL and rooting to the GLEIF-stub root AID, not
a CA**.

> The role credential is an **ECR** (Engagement Context Role), fitting a contract
> signatory, issued by the LE org to the signer and chained to the LE credential.

CLI phases share the persistent keystore under `artifacts/` and a small
`artifacts/manifest.json` recording each phase's output SAIDs.
