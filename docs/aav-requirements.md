# vLEI Signing for AAV, Requirements

Requirements for the vLEI Signing for AAV service, structured to the GLEIF
Requirement Definition template (Requirement List: ID · Type · What · Why · How;
Test Case: ID · Type · Requirement · Steps · Expected). Each requirement is stated
to be **atomic and verifiable**, one capability, in terms a test can pass or fail
— per the template's Quality Criteria (Verifiable, Unambiguous, Complete,
Traceable). The "How" column gives the intended specification, not an
implementation. CSVs for direct paste: `aav-requirements.csv`,
`aav-test-cases.csv`. A lineage from the prior draft's six requirements is at the
end.

## Requirement List, Functional

**F1, Portal-independent, integrable capability.** The signing and verification
capability shall operate independently of the GLEIF communications portal and be
integrable into different business workflows and applications.
*Why:* reusable across workflows; not tied to any one channel, application, or UI.
*How:* the capability is exposed as a reusable component operating over a
self-contained submission artifact, decoupled from any portal or application.

**F2, Commit a document without altering it.** The system shall commit each
component document by a digest computed over its exact, unmodified bytes; wrapping
shall not modify the document.
*Why:* injecting an identifier would corrupt the artifact (e.g. a PDF xref) and the
digest it commits to.
*How:* the component's identifier is an externalized SAID, a CESR-encoded digest
over the file's raw bytes, carried in its wrapper and filename, never injected.

**F3, One wrapper per component, any file type.** Each component document shall be
committed by a distinct attestation carrying its content digest, MIME type, and
filename, for documents of arbitrary type.
*Why:* a submission is a heterogeneous document set.
*How:* one Foreign Artifact Wrapper attestation per document, issued by the signer.

**F4, One bound submission object.** An entire submission, all component wrappers
plus the signer's authority, shall be represented as exactly one self-addressed
credential (the dossier); adding, removing, or substituting any component shall
change the dossier's identifier.
*Why:* removes any ambiguity over which files were submitted under which authority;
no manual checklist reconciliation.
*How:* a Dossier attestation whose edges carry one artifact edge per wrapper plus
an authority edge; the dossier's SAID is a function of its edge set.

**F5, Signature is a KEL anchor, not a detached signature.** Signing a submission
shall be the anchoring of the dossier's issuance into the signer's Key Event Log
via a key event; the system shall not rely on a detached signature over a hash.
*Why:* binds the signature to authenticated key history, not a bare key.
*How:* the dossier's issuance is sealed into the signer's KEL by an anchoring key
event.

**F6, Verify the signing key state at the signing event.** Verification shall
identify the exact KEL event (sequence number and SAID) that anchors the submission
and shall confirm the keys established at that event satisfied the signer's signing
threshold.
*Why:* proves the signer was authoritative when they signed.
*How:* the verifier resolves the anchoring KEL event and checks the establishment
key state and signing threshold in force at that sequence number.

**F7, Authority must chain to GLEIF.** The signer's authority shall be a vLEI
credential chain, an Engagement Context Role credential held by the signer, issued
by a QVI (or the Legal Entity), with its authorization edge to the LOU's Legal
Entity credential, that terminates at GLEIF, and verification shall reject any
submission whose chain does not terminate at the GLEIF root supplied to the verifier
out-of-band.
*Why:* authority must be cryptographic and traceable to GLEIF, not asserted, and the
root must not be self-declared by the submission.
*How:* authority is an ACDC edge chain from the ECR to the LE; the issuing party's
(QVI or LE) credentials root at GLEIF; the verifier is configured with the trusted
GLEIF root out-of-band and rejects chains terminating elsewhere.

**F8, Bind the signer to the asserted role.** Verification shall confirm that the
dossier's signer is the holder (issuee) of the Engagement Context Role credential
the dossier asserts as its authority.
*Why:* prevents asserting a role credential the signer does not hold.
*How:* the authority edge is validated issuer-to-issuee (the dossier's issuer equals
the role credential's issuee).

**F9, Enforce revocation at verification time.** Verification shall fail if any
credential in the authority chain or the document set is revoked as of the
verification time.
*Why:* validity is required both at signing (F6) and now.
*How:* each credential's status is checked against its Transaction Event Log at
verification.

**F10, Per-document integrity, localized.** Verification shall re-hash every
submitted document and shall fail, naming the specific file(s), if any document's
bytes do not match its committed digest.
*Why:* tamper-evidence must be total and pinpointed.
*How:* the verifier recomputes each document's digest and compares it to the value
committed in that document's wrapper.

**F11, Offline, self-contained, CA-free verification.** A submission shall be a
single artifact containing every KEL, TEL, and credential required to verify it;
verification shall succeed with no network access and no certificate authority.
*Why:* verifier independence; no PKI dependency.
*How:* the submission is one self-contained CESR stream replayed into an isolated
datastore; trust is reconstructed from key state and rooted at GLEIF.

**F12, Deterministic, step-attributed verdict.** Verification shall yield a
deterministic PASS/FAIL and, on FAIL, shall name the first failing check among
{SAID integrity, signature/key-state, authority chain, revocation, document
integrity}.
*Why:* an unambiguous, actionable result.
*How:* verification runs the checks in a fixed order and reports the first failure.

**F13, Auditable verification record.** Each verification shall emit a per-check
record capturing the identifiers checked and each step's outcome, suitable as an
audit log entry.
*Why:* accountability.
*How:* verification emits an ordered, per-check result record.

**F14, Authenticated submission.** The submission shall be presented to GLEIF as an
IPEX grant signed by the authorized representative, which GLEIF admits; the act of
submission shall be authenticated and non-repudiable.
*Why:* the submitter and the fact of submission must be provable, not merely a file
that appeared, and presentation should use the ecosystem's standard
credential-exchange protocol.
*How:* the representative sends a signed IPEX `grant` conveying the dossier and its
provenance (key/transaction event logs, chained credentials), with the documents
alongside; GLEIF replies `admit` and verifies the admitted bundle. This mirrors the
existing IPEX grant flow used by the vLEI reporting API.

**F15, Bound submission metadata / attestation.** The dossier shall carry submission
metadata binding the package to the reporting period, the LOU/LEI, and the
representative's attestation.
*Why:* the submission must self-describe what is being attested, by whom, and for
which reporting period, not just which files were included.
*How:* the dossier's attributes block carries the full AAV cover sheet (v2.5) —
LOU/LEI, reporting period, scope, submitter and authorized-representative contacts,
the seven additional confirmations, the attestation statement, and a per-component
checklist with status — with the document evidence (digests) in the edges. Field
set defined in `schemas/dossier.json` and built by `aav.coversheet`.

## Requirement List, Non-functional

**N1, Trust from key state, no CA.** Trust shall be derived from independently
reconstructed KEL key state, not from a certificate authority.
*How:* verification reconstructs key state from the submission and roots to GLEIF;
no CA is consulted.

**N2, Witnessed finality.** Every issuance event shall be witnessed and shall meet
the configured witness threshold before being treated as final.
*How:* key events are receipted by the controller's witness pool to threshold.

**N3, Determinism / reproducibility.** Identical inputs shall yield identical
SAIDs, and a submission shall verify identically regardless of where or when it is
checked.
*How:* SAIDs are content-derived; verification depends only on the submission and
the configured trusted root.

**N4, Ecosystem compliance.** Constructs shall be ACDC / KERI / CESR using the
published normative vLEI role-credential schemas.
*Other:* dependency, published vLEI LE and ECR schemas.

**N5, Information resources.** The service requires the credential schemas (Foreign
Artifact Wrapper, Dossier, Legal Entity, Engagement Context Role) and the AAV
checklist as the component manifest.
*Other:* supporting material.

**N6, Operational targets (availability, processing time, backup/RTO).** TBD —
business/IT to define. *Other:* open.

## Lineage, from the prior draft's six requirements

| Prior draft requirement | Replaced / sharpened by |
| --- | --- |
| 1, portal-independent signing capability | F1 |
| 2, sign any file type, demonstrate on checklist documents | F2, F3 |
| 3, link signature to credential + KEL key state | F5, F6, F8 |
| 4, validity at signing and at verification | F6, F9 |
| 5, "robust verification and audit capabilities" | F7, F10, F11, F12, F13 (decomposed into atomic, testable checks) |
| 6, capture pilot lessons learned | retained as a process item, not a system requirement |

## Test Cases

| ID | Req | Test steps | Expected result |
| --- | --- | --- | --- |
| TC1 | F11,F12 | Assemble and sign a valid submission; verify it | PASS, all checks pass |
| TC2 | F3,F4 | Sign a submission of several mixed-type documents (incl. a spreadsheet); verify | One artifact edge per document; every document re-hashes; PASS |
| TC3 | F4 | Re-assemble a submission after removing one component | The submission identifier differs from the full-set submission |
| TC4 | F6 | Verify a submission; inspect the signature check | The anchoring KEL event (sequence/SAID) and the signing threshold are reported |
| TC5 | F7 | Verify with the correct GLEIF root, then with a wrong root | Correct root: PASS to trusted root. Wrong root: FAIL at the authority-chain check |
| TC6 | F8 | Verify a submission whose signer holds the asserted ECR | The authority chain validates (signer is the ECR's holder) |
| TC7 | F10 | Alter one byte of one component document; verify | FAIL at the document-integrity check; the offending file is named |
| TC8 | F9 | Revoke the signer's ECR; verify the submission | FAIL at the revocation check, identifying the revoked credential |
| TC9 | F11,N1 | Verify a submission with no network access and no CA | Key state is reconstructed from the submission alone; PASS |
| TC10 | N2 | Issue the credential chain against a witness pool; verify | Every key event carries witness receipts meeting the threshold |
| TC11 | F2 | Commit a document, then compare its on-disk bytes before and after | Bytes unchanged; the committed digest equals the digest of those bytes |
| TC12 | F13 | Verify any submission | A deterministic per-check PASS/FAIL record is produced |
| TC13 | F14 | Present a submission to GLEIF as an IPEX grant; GLEIF admits it | The grant is signed by the representative; GLEIF admits and the admitted bundle verifies |
| TC14 | F15 | Inspect a verified submission's dossier metadata | The reporting period, LOU/LEI, and attestation reference are present and bound into the dossier |
