# Signing a PDF with vLEI Keys

*Why a detached signature isn't enough, and what to do instead*

## The short version

vLEI credentials don't produce ordinary PDF signatures. The keys live in KERI, not in a PKI certificate, so you have to bridge the two worlds. The important thing is **how** you bridge them. A plain signature over the PDF using KERI keys gives you nothing that traditional PKI doesn't already give you, it's just a public key you're asked to trust. The value of KERI only shows up when the signature is anchored in the controller's key event log (KEL).

## The core idea: anchor, don't just sign

In KERI, the authoritative record of an identifier is its KEL, an ordered, witnessed, tamper-evident log of every key event for that identifier. "Signing" something only matters if a verifier can tie it back to that log.

So instead of leaving a signature floating next to the file, you place a **seal**, a commitment to the document's digest, into an event in the KEL. Now the controller's own key history contains a permanent, ordered, witnessed commitment to that exact document, made under keys that were provably authoritative at that moment.

Verification stops being "does this signature check out against a key I'm told to trust" and becomes "is there a commitment to this document in the identifier's key log, made under valid key state, and does the document's hash match." That's the property PKI cannot give you.

## Why a detached signature is the wrong answer

- A bare signature over the PDF's hash uses KERI keys but doesn't bind to key state, a verifier who doesn't resolve the KEL is just trusting a public key.
- That's the exact failure mode of traditional PKI, reintroduced. No improvement.
- It also doesn't carry the "why": who signed, in what role, under which organization.

## The recommended approach

The Verifiable Dossier specification already defines exactly how to do this. A PDF is what the spec calls an *opaque file artifact*, and the method is a **Foreign Artifact Wrapper**:

- Give the PDF a cryptographic identity (a SAID). Because a PDF's internal cross-reference table breaks if you modify its bytes, use the **externalized SAID (xSAID)** method, the identifier is carried in the filename rather than injected into the file, instead of the bytewise method used for things like JPEGs.
- Issue a small ACDC, the Foreign Artifact Wrapper, that attests to that artifact. It carries `content_digest` (the SAID) and `content_type` (the PDF's MIME type), and has no issuee.
- Assemble a **dossier**: an ACDC, issued by the party curating the evidence, whose `e` (edges) section links to the wrapper and to your role credentials. Issue it under your OOR/ECR credential so it chains back through the Legal Entity credential to GLEIF's root of trust.
- Sign the dossier with your AID's keys and anchor the issuance in your KEL, the normal ACDC flow. The PDF's digest is now committed to the key log by construction.
- The PDF itself travels alongside as the referenced file; the wrapper and dossier are the verifiable artifacts that point at it.

Note the dossier's own framing here: it has **no issuee**. It's a signed attestation about the *composition* of an evidence collection, closer to a notarized affidavit than a credential about a subject. The signer is asserting "this is the exact set of evidence I assembled," not making a claim about a recipient.

## What you hand the verifier: the dossier

The unit of presentation is a **Verifiable Dossier**, defined in its own Trust over IP specification (*Verifiable Dossiers*, kswg-dossier-specification). A dossier is an ACDC issued by the party assembling the evidence, a cryptographically signed bundle that links to a graph of evidence through its edges, each link independently verifiable. It's a single artifact a verifier can replay from end to end. The spec's own verification algorithm walks it like this:

- Fetch the dossier and confirm its SAID matches the citation.
- Verify the issuer's signature against the keys that were authoritative in their KEL at the relevant time.
- Recursively traverse each edge, the Foreign Artifact Wrapper (and the PDF hash behind it), plus the role credential chain Legal Entity → OOR/ECR.
- Check revocation state for the dossier and every node in the graph, as it stood at the verification time.
- Apply any application-specific rules once the cryptographic checks pass.

Because KERI keeps a full, ordered history of key state, this works at any point in time, a verifier can confirm the document was valid as of when it was signed, even years later, with no live channel back to the signer.

## One-line summary to reuse

> We don't "sign" the PDF with a loose signature, we commit its digest into a credential issued under our vLEI role, which is anchored in our KEL and chains back to GLEIF. The verifier replays the dossier and confirms the document against key state, not against a CA.

## References

- **Verifiable Dossiers**, Trust over IP, `kswg-dossier-specification` (D. Hardman, author). Defines the dossier data model, the Foreign Artifact Wrapper for opaque files like PDFs, and the verification algorithm. <https://trustoverip.github.io/kswg-dossier-specification/>
- **ACDC (Authentic Chained Data Containers)**, the credential format the dossier is built on. <https://trustoverip.github.io/kswg-acdc-specification/>
- **KERI (Key Event Receipt Infrastructure)**, key event logs, seals, and anchoring. <https://trustoverip.github.io/kswg-keri-specification/>
- **CESR (Composable Event Streaming Representation)**, the encoding. <https://trustoverip.github.io/kswg-cesr-specification/>
- **vLEI Ecosystem Governance Framework (GLEIF)**, the Legal Entity → OOR/ECR credential chain with GLEIF as the root of trust.
