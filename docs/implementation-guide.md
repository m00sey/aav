# AAV Verifiable Dossier — Implementation Guide

How to implement, and verify, a LOU Annual Accreditation Verification (AAV)
submission as a **Verifiable Dossier**: a single object, signed by the LOU's
authorized representative, that commits every component document and carries its
own authority chain to GLEIF. Distilled from a working keripy proof of concept
(this repository), so every design choice below is one that has been built and
exercised end to end.

Companion artifacts: the [requirements](./aav-requirements.md) (`aav-requirements.csv`,
`aav-test-cases.csv`) and the dossier [schema](../schemas/dossier.json). Based on
the [Verifiable Dossiers specification][dossier].

---

## 1. The model

Submit and verify the AAV as one **Verifiable Dossier** ACDC. The authorized
representative wraps each AAV component document in a [Foreign Artifact
Wrapper][faw], binds those wrappers and their ECR authority into one Dossier,
signs by anchoring the dossier's issuance in their KEL, and presents it to GLEIF
as a signed **IPEX grant**. GLEIF verifies by replaying the package: the signing
key state at the anchoring event, the ECR → LE → QVI → GLEIF authority chain,
revocation status, and each document's committed digest, all from the submitted
package alone, against key state rather than a CA.

### Who issues what

Authority flows down the vLEI hierarchy from GLEIF, so the representative's right
to sign is rooted at GLEIF, not asserted.

```mermaid
flowchart TD
    GLEIF["GLEIF<br/>root of trust"]
    QVI["Qualified vLEI Issuer<br/>(QVI)"]
    LOU["Legal Entity<br/>(the LOU)"]
    REP["Authorized Representative<br/>(the signer)"]
    GLEIF -- "QVI credential" --> QVI
    QVI -- "LE credential" --> LOU
    LOU -- "ECR role credential" --> REP
```

### AAV → construct mapping

| AAV concept | Construct |
| --- | --- |
| Each component document (questionnaire, financials, registry docs, the checklist itself, …) | a Foreign Artifact Wrapper — `content_digest` (xSAID), `content_type`, `filename` |
| The LOU | its Legal Entity (LE) credential |
| The Authorized Representative | an Engagement Context Role (ECR) credential, issued by a QVI (or the LE), chained to the LE |
| The cover sheet + attestation statement | the dossier's `a` (attributes) block — the full AAV cover sheet (§3) |
| The checklist's enumeration of components | the dossier's `e` edges — one per document wrapper, plus the `authority` edge to the ECR |
| GLEIF | the root the authority chain terminates at |

---

## 2. End-to-end flow

```mermaid
sequenceDiagram
    autonumber
    participant GLEIF
    participant QVI as Qualified vLEI Issuer
    participant LOU as Legal Entity (LOU)
    participant REP as Authorized Representative

    Note over GLEIF,REP: Credential setup (periodic)
    GLEIF->>QVI: Issue QVI credential
    QVI->>LOU: Issue LE credential
    LOU->>REP: Issue ECR role credential

    Note over REP: Prepare and sign the AAV
    REP->>REP: Wrap each document (commit its digest)
    REP->>REP: Bind documents + cover sheet + authority into one Dossier
    REP->>REP: Sign by anchoring it in own key log

    REP->>GLEIF: IPEX grant — present the Dossier (documents alongside)
    GLEIF-->>REP: IPEX admit (received)

    Note over GLEIF: Verify offline, from the package alone
    GLEIF->>GLEIF: Signature and signing authority
    GLEIF->>GLEIF: Authority chain to GLEIF
    GLEIF->>GLEIF: Nothing revoked
    GLEIF->>GLEIF: Re-hash every document
    GLEIF-->>REP: VALID / INVALID / INDETERMINATE
```

1. **Identity & authority.** GLEIF is the root; the QVI holds a QVI credential;
   the LOU holds an LE credential edged to the QVI credential; the authorized
   representative holds an ECR, issued by the LOU/QVI and edged to the LE.
2. **Wrap each component.** One issuee-less Foreign Artifact Wrapper *attestation*
   per document, committing an externalized SAID (xSAID), a CESR-encoded digest
   over the file's raw bytes. The identifier is carried externally, in the wrapper
   and the filename, never injected; injection would break a PDF's xref and the
   digest.
3. **Assemble.** One Dossier attestation: the `a` block carries the AAV cover
   sheet + attestation (§3); the `e` edges enumerate the ECR (`authority`) and
   every wrapper, each named for its AAV checklist line item, e.g.
   `questionnaire`, `financials`.
4. **Sign.** The representative anchors the dossier's issuance in their KEL,
   witnessed. The signature *is* the anchoring key event, not a detached signature.
5. **Submit.** Present the dossier to GLEIF as a signed **IPEX grant**, conveying
   the dossier, the wrappers, the credential chain, and the supporting event logs
   as one self-contained CESR stream, with the documents alongside. GLEIF admits
   it. The grant is signed by the representative's AID, so the submission itself is
   authenticated and non-repudiable. This mirrors the existing grant flow to the
   vLEI reporting API.

---

## 3. The dossier and schemas

The dossier graph: authority flows down (issuance arrows), and the signed Dossier
binds the representative's authority and every component document into one object.

```mermaid
flowchart TB
    classDef root fill:#51DAC5,stroke:#003336,stroke-width:2.5px,color:#003336
    classDef role fill:#DFFBC0,stroke:#027361,stroke-width:2px,color:#003336
    classDef dossier fill:#E5DCE6,stroke:#403E78,stroke-width:2.5px,color:#003336
    classDef artifact fill:#FFFFFF,stroke:#19A5FF,stroke-width:2px,color:#003336
    classDef file fill:#FFFFFF,stroke:#FFA300,stroke-width:2px,color:#003336

    GLEIF["GLEIF<br/>root of trust"]:::root
    QVIc["QVI credential"]:::role
    LEc["Legal Entity credential<br/>(the LOU)"]:::role
    ECRc["ECR role credential<br/>(the signer)"]:::role

    GLEIF -- issues --> QVIc
    QVIc -- issues --> LEc
    LEc -- issues --> ECRc

    D["Verifiable Dossier<br/>signed and anchored by the signer"]:::dossier
    W1["Foreign Artifact Wrapper"]:::artifact
    Wn["Foreign Artifact Wrapper<br/>(one per component)"]:::artifact
    P1["Questionnaire"]:::file
    Pn["each AAV document"]:::file

    D -- "authority edge" --> ECRc
    D -- "artifact edge" --> W1
    D -- "artifact edge" --> Wn
    W1 -- "commits digest of" --> P1
    Wn -- "commits digest of" --> Pn
```

Each credential is anchored in its *issuer's* own key log, and the dossier's
signature is its issuance anchored in the signer's key log; the events are not
all in one log.

### The dossier ACDC

Issuee-less, i.e. an *attestation* with no `a.i`: the dossier is an affidavit
about a collection, not a credential about a subject. The ACDC envelope plus:

- **`a` — the AAV cover sheet.** Proximate metadata only; evidence stays in `e`.
  Mapped to the GLEIF AAV checklist (v2.5): `lou`, `LEI`,
  `accreditationCertificateDate`, `scope`, `reportingPeriod`, `ref`, `submitter`
  and `authorizedRepresentative` contact blocks, `attestation` (statement +
  confirmed), `additionalQuestions` (the seven yes/no confirmations), and
  `checklist`, the full v2.5 catalogue keyed by checklist id (`1`..`12`,
  `8a`..`8k`); every component is addressed with a `status` (`uploaded` /
  `to_be_provided` / `not_applicable` / `not_being_provided`), optional
  `reason` / `dueDate` / `files`, and (when provided) an `artifact` reference to
  the edge holding that component's committed digest.
- **`e` — the evidence edges.** `authority` → the ECR, plus one line-item edge
  per *provided* component-document wrapper, named for its checklist component
  (`questionnaire`, `financials`, …); the dossier schema enumerates a slot per
  component. Edge names are free-form: the verifier reserves only `d` and
  `authority` and resolves every other edge by SAID.

Schema: [`schemas/dossier.json`](../schemas/dossier.json); cover-sheet builder:
`src/aav/coversheet.py`, which holds the v2.5 component catalogue and the
attestation text.

### Supporting schemas

`foreign_artifact.json` (the wrapper), `qualified_vlei_issuer.json`,
`legal_entity.json` (with a `qvi` edge), `engagement_context_role.json` (with a
`le` edge). The PoC's vLEI schemas are minimal local **stubs of the right shape**;
production swaps them for the published normative vLEI schemas.

### Data shapes (reference)

**Foreign Artifact Wrapper** — `a` block, issuee-less (no `a.i`):

```json
{
  "d": "<attributes SAID>",
  "dt": "<ISO-8601 issuance timestamp>",
  "content_digest": "<xSAID of the file's raw bytes, CESR-encoded>",
  "content_type": "application/pdf",
  "filename": "LOU_2026-06-16_Accreditation-Questionnaire.pdf"
}
```

**Dossier** — envelope `{v, d, i, ri, s, a, e}`, issuee-less; `a` is the cover sheet
(above), evidence is `e`:

```json
{
  "a": { "d": "...", "dt": "...", "LEI": "...", "lou": "...", "reportingPeriod": "...",
         "submitter": { "name": "...", "title": "...", "email": "...", "telephone": "..." },
         "authorizedRepresentative": { "...": "..." },
         "attestation": { "statement": "...", "confirmed": true },
         "additionalQuestions": { "...": true },
         "checklist": { "1": { "name": "...", "status": "uploaded", "artifact": "questionnaire" } } },
  "e": { "d": "...",
         "authority":     { "n": "<ECR ACDC SAID>",     "s": "<ECR schema SAID>" },
         "questionnaire": { "n": "<wrapper ACDC SAID>",  "s": "<wrapper schema SAID>" },
         "financials":    { "n": "...",                  "s": "..." } }
}
```

Both the wrapper and the dossier are **issuee-less**: affidavits about a
collection, not credentials about a subject. Keep that correct; it is the most
common conceptual error.

### Schema design constraints (important)

The schemas are intentionally **flat Draft-07 with no `allOf`/`$ref` and no
`definitions`**; §6 explains why keripy's validator forces this. Under the dossier
spec, a schema IS-A dossier *iff* its `allOf` contains a `$ref` to the base
dossier SAID (`draft/2020-12`); that conformance is therefore a **schema-swap
concern**, adopted with the published normative schemas + a dossier-conformant
validator rather than retrofitted onto the keripy-validated stubs. Recognition in
the meantime is the **governed-schema-SAID allowlist** in the verifier policy (§5).

---

## 4. Edge model

### One `authority` edge (a deliberate divergence from VVP)

A real VVP dossier verifier (the OVC reference, `app/vvp/dossier/validator.py`)
surfaces two sibling edges off the dossier root: `vetting` (the LE) and `delsig`
(the signing authority). AAV instead carries a **single `authority` edge** to the
ECR and reaches the LE by traversing the ECR's own `le` edge. That edge is
already normative in the vLEI ECR schema, so a direct `vetting` edge would
duplicate a link the verifier must traverse anyway. The chain is:

```
dossier --authority--> ECR --le--> LE --qvi--> QVI --(issued by)--> GLEIF
```

Make the traversal explicit in the verifier (it is, §5). Record the choice so a
reviewer doesn't read the missing `vetting` edge as an omission.

### Edge operators

Leave operators to the ACDC default (keripy `vdr/verifying.py:verifyChain`):

- An **issuee-less** target (the wrappers) defaults to **NI2I**: only "is it
  issued."
- A target **with an issuee** (the ECR, whose issuee is the signer) defaults to
  **I2I**, which requires the referring credential's issuer to equal the target's
  issuee. The dossier's issuer *is* the signer, who *is* the ECR's issuee, so it
  validates by construction. Likewise ECR→LE (`ECR.issuer == LE.issuee`, the LOU)
  and LE→QVI (`LE.issuer == QVI-cred.issuee`, the QVI). So `{n, s}` edges need no
  explicit `o`. This is why the PoC models the *LE-issued ECR* variant: it keeps
  every hop a natural issuer-to-issuee match.

### Graph-root invariant

The dossier must be the unique **source-only** node: never the target of any edge
across the ACDCs in the package. This is the structural form of issuer-centric:
the dossier points down at LE/role/artifacts and is never pointed at. It matches
how a VVP verifier derives the dossier root (`build_credential_graph`: roots =
nodes that are no edge's target). Enforce it (§5).

---

## 5. Verification algorithm and acceptance policy

An independent verifier ingests the CESR package into a **fresh** datastore and
reconstructs all key state from the stream alone: no live contact with the LOU,
no CA. The verdict is three-valued (per the OVC/VVP model):

- **VALID** — every check passes and every credential's schema is governed.
- **INVALID** — a check definitively fails: bad SAID/signature, a chain that does
  not reach a trusted root, revoked/expired credentials, a tampered document, a
  violated graph-root.
- **INDETERMINATE** — the structure and crypto are fine, but a credential in the
  graph carries a schema SAID the verifier does not govern, so it cannot decide.

### Explicit acceptance policy (configuration, not implied)

- **Governed schema SAIDs** — the allowlist GLEIF honours (wrapper, dossier, QVI,
  LE, ECR). A reachable credential whose `s` is outside this set → INDETERMINATE.
- **Trusted root AID(s)** — the AID(s) the authority chain must terminate at.
- **Reference time** — the instant revocation/validity is evaluated at; a
  revocation counts only if it occurred at/before it.

> **GLEIF is both root and relying party.** Unlike in VVP, where the verifier is
> a downstream carrier trusting *other* parties' roots, in AAV GLEIF is
> simultaneously the root the chain terminates at and the party verifying. So the
> policy is not a third-party judgment call; it is GLEIF asserting *its own*
> governed schema set and *its own* root, and rejecting anything that does not
> chain to it. This makes the governed allowlist trivial to populate
> authoritatively, and makes INDETERMINATE the correct verdict for any credential
> minted under a non-GLEIF schema.

### The checks, in order

```mermaid
flowchart TD
    S(["Submission received"]) --> C1{"Signature valid and<br/>authoritative at signing?"}
    C1 -- no --> F["FAIL<br/>(names the failing step)"]
    C1 -- yes --> C2{"Authority chains<br/>to GLEIF?"}
    C2 -- no --> F
    C2 -- yes --> C3{"Nothing revoked?"}
    C3 -- no --> F
    C3 -- yes --> C4{"Every document<br/>matches its digest?"}
    C4 -- no --> F
    C4 -- yes --> P(["VALID — accept the submission"])
```

1. **ingest** — locate the dossier by its schema, the governed dossier type.
2. **graph-root** — the dossier is the unique source-only node (§4).
3. **governance** — every credential reachable from the dossier carries a governed
   schema SAID; otherwise INDETERMINATE.
4. **said** — independently recompute the dossier's SAID and compare to its `d`.
5. **signature** — the issuance is anchored in the signer's KEL key state; resolve
   the exact anchoring event and confirm the keys/threshold in force there.
6. **edges→root** — traverse `authority → ECR → le → LE → qvi → QVI`; require
   `QVI.issuer ∈ trusted roots`, and every `artifact` edge to resolve.
7. **revocation** — every credential in the graph is valid as of the reference
   time (not revoked, not issued-after).
8. **documents** — re-hash every on-disk component against its wrapper's committed
   digest; a mismatch fails, naming the file.

Verdict is decided by the first non-pass step (checks short-circuit). The result
is a deterministic, per-step trace suitable as an audit record.

Reference implementation: `src/aav/verify.py` (`Policy`, `default_policy`,
`verify_dossier`, `Verdict`).

---

## 6. keripy implementation notes

The PoC is built on keripy 1.2.x. These are the non-obvious, hard-won facts: the
things that cost time, verified against the installed source.

- **Issuance is doer-driven.** Registry inception and credential issuance run
  through `credentialing.Registrar` + `Credentialer` as `hio` DoDoers under a
  `Doist`. The issue helper is a **generator** that `yield`s inside its
  `while not complete:` loops so the Doist advances the registrar/witness doers; a
  plain blocking loop deadlocks.
- **A DoDoer must remove every doer it adds**, or the Doist runs to its full time
  `limit` before returning, which looks like a 60–90 s hang. When the work generator
  removes them all and returns, the DoDoer signals done and the Doist exits
  immediately.
- **Anchoring pattern.** `makeRegistry` → `hab.interact(data=[SealEvent(...)])` →
  `registrar.incept(...)`; credential: `credentialer.create` → `registry.issue` →
  `hab.interact([seal])` → `credentialer.issue` + `registrar.issue`; then pump
  `rgy.processEscrows()` until `complete()`.
- **Signing is a KEL anchor.** The dossier's issuance is sealed into the signer's
  KEL by an interaction event. The KEL anchor for the verifier's *signature* check
  comes from `vcState(...).a` = `{s: KEL-sn, d: KEL-event-said}`, **not**
  `reger.cancs`/`cloneCred`, which hold the SealSourceTriples (prefixer ≠ issuer).
- **Schema validation is Draft-7 with `resolver=None`.** Both
  `Credentialer.validate` and `Verifier.processCredential` build
  `core.scheming.Schemer(raw=…)` whose resolver defaults to `None`, so **any
  `$ref` is unresolved and the credential is rejected at issuance/verification.**
  The Schemer is also `Draft7Validator`-only. Hence: **flat schemas, no
  `allOf`/`$ref`, no `definitions`** (inline repeated shapes). This is why
  base-schema conformance (§3) is swap-time, not a stub edit.
- **Schemas must be loaded into the datastore** (`db.schema.pin(said, Schemer)`)
  on **both** issuer and verifier sides, so validation can resolve them by SAID.
  SAIDify writes the schema file in place as compact single-line JSON with the
  SAID in `$id`; re-run after any schema edit (the SAID shifts and downstream `s`
  references move).
- **Witnessing.** Configure AIDs with `wits=[…], toad=N`. Resolve the witnesses'
  controller OOBIs first (`oobiing.Oobiery`), then collect inception receipts with
  `agenting.Receiptor` and anchoring-event receipts via the Registrar's
  `WitnessReceiptor`. The standard demo pool (`kli witness demo`) serves the
  canonical wan/wil/wes AIDs on HTTP 5642/5643/5644; trust the live OOBI over
  salt-derivation when they disagree.
- **CESR package, emit and replay.** Emit KELs → registry (vcp) TELs → credential
  (iss) TELs → ACDCs (each with a `SealSourceTriples`). Replay stands up a fresh
  `Kevery`+`Tevery`+`Verifier` over a temp datastore and parses with
  `Parser(kvy=, tvy=, vry=)`. keripy's save is all-or-nothing: `processCredential`
  refuses to save a credential whose edge target is revoked. To stay robust to
  that, source credential *content* by scanning the stream for `{"v":"ACDC`
  message starts (ACDCs are self-delimiting JSON) and use the live Tevery only
  for *state*.
- **`openHby` is a context manager.** Keep it open for the lifetime of any state
  you read; a GC'd generator closes the db.
- **State under `artifacts/`.** Root the Habery (and a hand-built `viring.Reger`)
  with `headDirPath` so a run is self-contained and `make clean`-able; never touch
  `~/.keri`.

---

## 7. Reference implementation

The PoC backing this guide:

```
src/aav/      keystore, trust_chain, xsaid, wrapper, dossier, coversheet,
              cesr, verify, manifest, schemas, cli
schemas/      dossier + foreign_artifact + qualified_vlei_issuer + legal_entity
              + engagement_context_role  (SAIDified JSON Schema)
scripts/      run_witnesses.sh, demo.sh, saidify_schemas.py
tests/        happy path (single + multi-doc), tampered, revoked, ungoverned,
              trust chain (incl. witnessed)
```

Run it (witness pool required for the witnessed demo):

```bash
make install        # uv sync (keri 1.2.x)
make witnesses      # terminal 1: demo witness pool — leave running
make demo           # terminal 2: trust-chain -> wrap -> dossier -> verify (VALID),
                    #             then tampered -> INVALID, revoked -> INVALID
make test           # full suite (witnessed tests auto-skip if the pool is down)
```

CLI: `aav trust-chain | wrap <docs…> | dossier | verify | revoke`. The pipeline is
file-driven and emits a single self-contained `artifacts/dossier.cesr` bundle plus
the documents.

---

## 8. Path to production

The PoC's KERI layer (AIDs, witnesses, KELs/TELs, ACDCs, CESR, anchoring, and the
verification algorithm) is real and unchanged toward production. The deliberate
stubs and their swaps:

- **GLEIF root** — a locally minted root AID stands in for GLEIF's real root of
  trust; the verifier's trusted-root policy points at it.
- **vLEI schemas** — minimal local stubs of the right shape; swap for the published
  normative QVI/LE/ECR schemas and **base-schema-conformant dossier/wrapper
  schemas** (`allOf`/`$ref`, `draft/2020-12`), validated by a dossier-conformant
  validator. Then update the governed-schema-SAID allowlist to the new SAIDs, the
  policy mechanism that makes the swap meaningful.
- **Transport** — submission is an **IPEX grant** in production (keripy
  `vc/protocoling`, `kli ipex grant/admit`); the PoC emits the equivalent
  self-contained CESR bundle as a file.
- **Attestation field set** — the cover-sheet `a` block tracks AAV checklist v2.5;
  re-map when the checklist revises.

---

## References

- [Verifiable Dossiers specification][dossier] (ToIP KSWG): [Foreign Artifact
  Wrappers][faw], [base schema][dossier-base]
- [Verifiable Voice Protocol draft-05][vvp]; [OVC VVP verifier][ovc]
  (`app/vvp/dossier/validator.py`, `app/vvp/acdc/graph.py`)
- [Requirements](./aav-requirements.md) · [Dossier schema](../schemas/dossier.json)

[dossier]: https://trustoverip.github.io/kswg-dossier-specification/
[faw]: https://trustoverip.github.io/kswg-dossier-specification/#foreign-artifact-wrappers
[dossier-base]: https://github.com/trustoverip/kswg-dossier-specification/blob/main/schemas/dossier-base.json
[vvp]: https://www.ietf.org/archive/id/draft-hardman-verifiable-voice-protocol-05.html
[ovc]: https://github.com/Rich-Connexions-Ltd/OVC-VVP-Verifier
