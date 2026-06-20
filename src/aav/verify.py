"""Phase 4, verification algorithm with an explicit acceptance policy.

A fresh, independent verifier: ingest the CESR stream into a clean datastore
(:func:`aav.cesr.replay`), then run the validation steps under an explicit
:class:`Policy` and re-hash the on-disk documents. The result is a three-valued
verdict (per the OVC/VVP verifier model, see
``docs/implementation-guide.md``):

  - **VALID**         — every check passes and every credential's schema is governed.
  - **INVALID**       — a check definitively fails (bad SAID/signature, chain does
                        not reach a trusted root, revoked/expired, tampered doc).
  - **INDETERMINATE** — the structure and crypto are fine, but a credential in the
                        graph carries a schema SAID the verifier does not govern,
                        so it cannot decide.

The acceptance policy is explicit configuration, not implied by which schemas
happen to be loaded:
  - **governed schema SAIDs** — the allowlist GLEIF honours (wrapper, dossier, QVI,
    LE, ECR). A target whose ``s`` is outside this set yields INDETERMINATE.
  - **trusted root AID(s)**   — the AID(s) the authority chain must terminate at.
  - **reference time**        — the instant revocation/validity is evaluated at.

Steps (in order): ingest, graph-root, governance, said, signature, edges→root,
revocation, documents.
"""

from __future__ import annotations

from dataclasses import dataclass

from pathlib import Path

from keri.core import coring
from keri.db import dbing
from keri.help import helping

from . import cesr, schemas as schema_mod, xsaid


class Verdict:
    VALID = "VALID"
    INVALID = "INVALID"
    INDETERMINATE = "INDETERMINATE"


@dataclass(frozen=True)
class Policy:
    """Explicit verifier acceptance policy."""
    schemas: frozenset      # governed schema SAID allowlist
    roots: frozenset        # trusted root AID(s) the chain must terminate at
    reference_time: str     # ISO-8601 instant revocation/validity is evaluated at


def default_policy(roots, *, reference_time: str | None = None,
                   schemas=None) -> Policy:
    """Build a policy from the local governed schema set and the given root(s).

    For GLEIF, which is both the root of trust and the relying party, the governed
    set is simply its own schemas and ``roots`` its own root AID(s).
    """
    if isinstance(roots, str):
        roots = [roots]
    if schemas is None:
        schemas = [schema_mod.load_said(p) for p in schema_mod.ALL_SCHEMAS]
    return Policy(schemas=frozenset(schemas), roots=frozenset(roots),
                  reference_time=reference_time or helping.nowIso8601())


@dataclass
class Step:
    name: str
    status: str   # "pass" | "fail" | "indeterminate"
    detail: str


_MARK = {"pass": "PASS", "fail": "FAIL", "indeterminate": "INDET"}


@dataclass
class Report:
    steps: list

    @property
    def verdict(self) -> str:
        if not self.steps:
            return Verdict.INVALID
        last = self.steps[-1].status  # checks short-circuit, so the last is decisive
        if last == "indeterminate":
            return Verdict.INDETERMINATE
        if last == "fail":
            return Verdict.INVALID
        return Verdict.VALID

    @property
    def decisive(self):
        """The step that determined a non-VALID verdict (or None when VALID)."""
        return self.steps[-1] if self.steps and self.steps[-1].status != "pass" else None

    def trace(self) -> str:
        lines = [f"  {_MARK[s.status]:<5} {s.name:<22} {s.detail}" for s in self.steps]
        return "\n".join(lines) + f"\n  ----\n  RESULT: {self.verdict}"


def _recompute_said(creder) -> str:
    saider, _ = coring.Saider.saidify(sad=dict(creder.sad), label=coring.Saids.d)
    return saider.qb64


def _reachable(dossier, cred) -> dict:
    """Credentials reachable from the dossier by walking ``e`` edges (by SAID)."""
    seen: dict = {}
    stack = [dossier]
    while stack:
        c = stack.pop()
        if c is None or c.said in seen:
            continue
        seen[c.said] = c
        for key, node in (c.sad.get("e") or {}).items():
            if isinstance(node, dict) and "n" in node:
                stack.append(cred(node["n"]))
    return seen


def _problem_asof(st, c, ref_dt) -> str | None:
    """Return a reason string if credential ``c`` is not valid as of ``ref_dt``."""
    issued = c.sad.get("a", {}).get("dt")
    if issued and helping.fromIso8601(issued) > ref_dt:
        return "not yet valid as of reference time"
    cs = cesr.vc_state(st, c.regi, c.said)
    if cs is None:
        return "no TEL state"
    if cs.et in (coring.Ilks.rev, coring.Ilks.brv) and helping.fromIso8601(cs.dt) <= ref_dt:
        return "revoked as of reference time"
    return None


def verify_dossier(stream: bytes, docs_dir, *, policy: Policy) -> Report:
    """Verify a dossier bundle against on-disk documents under ``policy``.

    ``docs_dir`` holds the component documents by filename. Returns a
    :class:`Report` whose ``.verdict`` is VALID / INVALID / INDETERMINATE.
    """
    docs_dir = Path(docs_dir)
    steps: list = []

    def add(name, status, detail):
        steps.append(Step(name, status, detail))
        return status == "pass"

    with cesr.replay(stream, name="verifier") as st:
        reger, kvy = st.reger, st.kevery
        dossier_schema = schema_mod.load_said(schema_mod.DOSSIER_SCHEMA)

        # Credential content comes from the stream itself (independent of keripy's
        # all-or-nothing save), so a revoked-chain dossier is still inspectable.
        acdcs = cesr.extract_acdcs(stream)

        def cred(said):
            return acdcs.get(said) or reger.creds.get(keys=(said,))

        # 1. Ingest, locate the dossier (its schema must be the governed dossier type).
        dossier = next((c for c in acdcs.values() if c.sad["s"] == dossier_schema), None)
        if dossier is None:
            add("ingest", "fail", "no dossier credential found in stream")
            return Report(steps)
        add("ingest", "pass",
            f"dossier {dossier.said[:16]}… found; {len(kvy.kevers)} KELs, {len(acdcs)} ACDCs")

        # 2. Graph-root invariant, the dossier must be the unique "source-only" node
        #    — never the target of any edge. This is the structural form of
        #    issuee-less / issuer-centric (the dossier points down at LE, role, and
        #    artifacts and is never pointed at), and matches how a VVP verifier
        #    derives the dossier root (build_credential_graph: roots = nodes that are
        #    not any edge's target). See docs/implementation-guide.md.
        targets = set()
        for c in acdcs.values():
            for key, node in (c.sad.get("e") or {}).items():
                if isinstance(node, dict) and "n" in node:
                    targets.add(node["n"])
        sources = {s for s in acdcs if s not in targets}
        if not add("graph-root", "pass" if sources == {dossier.said} else "fail",
                   "dossier is the unique source-only node (issuer-centric root)"
                   if sources == {dossier.said}
                   else f"expected the dossier as sole graph root; "
                        f"{len(sources)} source-only node(s)"):
            return Report(steps)

        # 3. Governance, every credential reachable from the dossier must carry a
        #    schema SAID on the governed allowlist, else the verdict is INDETERMINATE.
        reachable = _reachable(dossier, cred)
        ungoverned = sorted({c.sad["s"] for c in reachable.values()
                             if c.sad["s"] not in policy.schemas})
        if ungoverned:
            add("governance", "indeterminate",
                f"{len(ungoverned)} ungoverned schema SAID(s): "
                + ", ".join(s[:12] + "…" for s in ungoverned))
            return Report(steps)
        add("governance", "pass", f"{len(reachable)} credential(s); all schemas governed")

        # 4. SAID, independently recompute and compare.
        recomputed = _recompute_said(dossier)
        if not add("said", "pass" if recomputed == dossier.said else "fail",
                   f"recomputed {recomputed[:16]}… == claimed d"):
            return Report(steps)

        # 5. Signature, issuance anchored in the issuer's (signer's) KEL key state.
        signer = dossier.issuer
        kever = kvy.kevers.get(signer)
        dstate = cesr.vc_state(st, dossier.regi, dossier.said)
        kel_said = dstate.a["d"] if dstate else None
        anc_present = (kever is not None and kel_said is not None
                       and kvy.db.getEvt(dbing.dgKey(signer, kel_said)) is not None)
        if not add("signature", "pass" if anc_present else "fail",
                   f"anchored in {signer[:16]}… KEL @ sn={dstate.a['s'] if dstate else '?'} "
                   f"(event {kel_said[:12] + '…' if kel_said else '?'}); "
                   f"keys={len(kever.verfers) if kever else 0} sith={kever.tholder.sith if kever else '?'}"):
            return Report(steps)

        # 6. Edge traversal: artifacts resolve, and the authority chain walks
        #    ECR → LE → QVI, terminating at a trusted root (the QVI cred's issuer).
        #
        #    Deliberate divergence from VVP: VVP surfaces two sibling edges off the
        #    dossier root — `vetting` (the LE) and `delsig` (the signing authority).
        #    AAV carries a single `authority` edge to the ECR and reaches the LE by
        #    traversing the ECR's own `le` edge (already normative in the vLEI ECR
        #    schema), rather than naming the LE directly. The traversal below makes
        #    that explicit: authority → ECR → `le` → LE → `qvi` → QVI → GLEIF.
        ed = dossier.sad["e"]
        wrap_saids = [node["n"] for key, node in ed.items()
                      if key not in ("d", "authority")]
        ecr_said = ed["authority"]["n"]
        arts_ok = all(st.verifier.verifyChain(w, None, signer) is not None for w in wrap_saids)
        auth = st.verifier.verifyChain(ecr_said, None, signer)

        ecr = cred(ecr_said)
        le_said = ecr.sad["e"]["le"]["n"] if ecr is not None else None
        le_link = st.verifier.verifyChain(le_said, None, ecr.issuer) if le_said else None
        le = cred(le_said) if le_said else None
        qvi_said = le.sad["e"]["qvi"]["n"] if le is not None else None
        qvi_link = st.verifier.verifyChain(qvi_said, None, le.issuer) if qvi_said else None
        qvi = cred(qvi_said) if qvi_said else None
        roots_ok = qvi is not None and qvi.issuer in policy.roots
        ok = (arts_ok and auth is not None and le_link is not None
              and qvi_link is not None and roots_ok)
        if not add("edges→root", "pass" if ok else "fail",
                   f"{len(wrap_saids)} artifact→wrapper edge(s), authority→ECR→LE→QVI; "
                   f"QVI.issuer=={(qvi.issuer[:16]+'…') if qvi else '?'} "
                   f"{'== trusted root (GLEIF)' if roots_ok else '!= trusted root'}"):
            return Report(steps)

        # 7. Revocation/validity, every credential valid as of the reference time.
        graph = {"dossier": dossier, "ECR": ecr, "LE": le, "QVI": qvi}
        graph.update({f"wrapper[{i}]": cred(w) for i, w in enumerate(wrap_saids)})
        ref_dt = helping.fromIso8601(policy.reference_time)
        bad = []
        for name, c in graph.items():
            problem = "missing" if c is None else _problem_asof(st, c, ref_dt)
            if problem:
                bad.append(f"{name} ({problem})")
        if not add("revocation", "pass" if not bad else "fail",
                   f"all valid as of {policy.reference_time[:19]}" if not bad
                   else "; ".join(bad)):
            return Report(steps)

        # 8. Document digests, every component re-hashes to its wrapper's commitment.
        mismatches, missing = [], []
        for w in wrap_saids:
            a = cred(w).sad["a"]
            path = docs_dir / a["filename"]
            if not path.exists():
                missing.append(a["filename"])
            elif xsaid.xsaid_of_file(path) != a["content_digest"]:
                mismatches.append(a["filename"])
        ok = not mismatches and not missing
        detail = f"{len(wrap_saids)} document(s) re-hashed: all match" if ok else \
            f"MISMATCH: {', '.join(mismatches)}" + (f"; MISSING: {', '.join(missing)}" if missing else "")
        add("documents", "pass" if ok else "fail", detail)

    return Report(steps)
