"""Phase 3, Dossier ACDC (the assembled AAV submission).

Assemble the **issuee-less** dossier whose ``e`` edges link every component-document
Foreign Artifact Wrapper (``questionnaire``, ``financials``, … — named by AAV checklist
line item) and the signer's role credential (``authority`` → ECR). The signer is the
issuer/assembler; issuance is
anchored in the signer's KEL (the "signature", not a detached sig). The ``a``
block carries proximate metadata only; all evidence lives in the edges.

Edge operators are left to keripy's defaults, which are exactly right here:
- each ``artifact`` → wrapper (issuee-less) ⇒ NI2I: only that it is issued.
- ``authority`` → ECR (issuee = signer) ⇒ I2I: requires the dossier's issuer
  (signer) to equal the ECR's issuee (signer), true because the assembler holds
  the role credential they are asserting.
"""

from __future__ import annotations

from dataclasses import dataclass

from keri.core import coring
from keri.help import helping

from . import keystore, schemas as schema_mod

DOSSIER_REGISTRY = "signer-reg"  # the signer's registry also holds the wrappers


@dataclass
class Dossier:
    """Result of assembling a dossier."""
    said: str                  # dossier ACDC SAID
    schema: str                # dossier schema SAID
    regk: str                  # signer registry (TEL) SAID
    issuer: str                # signer AID (assembler; no issuee)
    artifact_saids: list       # wrapper ACDC SAIDs (e.artifact_*)
    artifact_names: list       # edge keys, parallel to artifact_saids (e.g. "artifact_1")
    authority_said: str        # ECR ACDC SAID (e.authority)


def assemble_dossier(hby, rgy, signer, *, artifacts, authority_said, authority_schema,
                     cover, dt=None, limit: float = 60.0) -> Dossier:
    """Issue the dossier ACDC linking the component wrappers and the role credential.

    ``artifacts`` is a list of ``(wrapper_said, wrapper_schema)`` pairs — optionally
    ``(said, schema, edge_name)`` triples to name each edge by its AAV component
    (e.g. ``artifact_1``); without a name an edge falls back to ``artifact{i}``.
    Objects with ``.said`` / ``.schema`` are also accepted. ``cover`` is the AAV
    cover-sheet/attestation metadata for the ``a`` block (see :mod:`aav.coversheet`);
    ``d``/``dt`` are added by issuance. Returns a :class:`Dossier`.
    """
    def _art(i, a):
        if hasattr(a, "said"):
            return (a.said, a.schema, f"artifact{i}")
        t = tuple(a)
        return (t[0], t[1], t[2] if len(t) > 2 else f"artifact{i}")
    arts = [_art(i, a) for i, a in enumerate(artifacts)]
    timestamp = dt or helping.nowIso8601()

    def work(doers):
        keystore.load_schemas(hby.db)
        schema = schema_mod.load_said(schema_mod.DOSSIER_SCHEMA)
        edges = {"d": "", "authority": {"n": authority_said, "s": authority_schema}}
        for said, sch, name in arts:
            edges[name] = {"n": said, "s": sch}
        _, edges = coring.Saider.saidify(sad=edges)
        data = {"dt": timestamp, **cover}  # the AAV cover sheet + attestation
        # recp=None -> issuee-less; source=edges -> the e section.
        creder = yield from keystore.issue(
            signer, rgy, doers.registrar, doers.credentialer,
            DOSSIER_REGISTRY, schema, data, recp=None, source=edges)
        return creder

    creder = keystore.drive(hby, rgy, work, limit=limit)
    return Dossier(said=creder.said, schema=creder.sad["s"], regk=creder.regi,
                   issuer=signer.pre, artifact_saids=[s for s, _, _ in arts],
                   artifact_names=[n for _, _, n in arts],
                   authority_said=authority_said)
