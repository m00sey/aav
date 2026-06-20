"""Phase 2, Foreign Artifact Wrapper ACDCs (one per component document).

An AAV submission is a *collection* of documents (the checklist components). Each
opaque file gets its own **issuee-less** wrapper credential committing that file's
xSAID, MIME type, and carrier filename. The signer AID is the issuer; there is no
issuee, a wrapper is an affidavit about an artifact, not a credential about a
subject. Issuance is anchored in the signer's KEL (and witnessed when applicable).
"""

from __future__ import annotations

import mimetypes
from dataclasses import dataclass
from pathlib import Path

from keri.help import helping

from . import keystore, schemas as schema_mod, xsaid

WRAPPER_REGISTRY = "signer-reg"


def content_type_of(path: Path) -> str:
    """Best-effort MIME type for a component document."""
    return mimetypes.guess_type(str(path))[0] or "application/octet-stream"


@dataclass
class Wrapper:
    """Result of wrapping one component document."""
    said: str            # wrapper ACDC SAID
    schema: str          # wrapper schema SAID
    regk: str            # signer registry (TEL) SAID
    issuer: str          # signer AID (issuer; no issuee)
    content_digest: str  # xSAID committed in the wrapper
    content_type: str
    filename: str


def issue_wrappers(hby, rgy, signer, paths, *, dt=None, limit: float = 120.0) -> list[Wrapper]:
    """Issue one Foreign Artifact Wrapper per file in ``paths`` (all by ``signer``).

    All wrappers are issued in a single Doist run from the signer's registry.
    Returns a list of :class:`Wrapper` in input order.
    """
    paths = [Path(p) for p in paths]
    specs = [(p.name, content_type_of(p), xsaid.xsaid_of_file(p)) for p in paths]
    timestamp = dt or helping.nowIso8601()

    def work(doers):
        keystore.load_schemas(hby.db)
        schema = schema_mod.load_said(schema_mod.WRAPPER_SCHEMA)
        creders = []
        for filename, ctype, digest in specs:
            data = {"dt": timestamp, "content_digest": digest,
                    "content_type": ctype, "filename": filename}
            creder = yield from keystore.issue(  # recp=None -> issuee-less
                signer, rgy, doers.registrar, doers.credentialer,
                WRAPPER_REGISTRY, schema, data, recp=None)
            creders.append(creder)
        return creders

    creders = keystore.drive(hby, rgy, work, limit=limit)
    return [Wrapper(said=c.said, schema=c.sad["s"], regk=c.regi, issuer=signer.pre,
                    content_digest=spec[2], content_type=spec[1], filename=spec[0])
            for c, spec in zip(creders, specs)]


def issue_wrapper(hby, rgy, signer, pdf_path, *, dt=None, limit: float = 60.0) -> Wrapper:
    """Convenience: wrap a single document. See :func:`issue_wrappers`."""
    return issue_wrappers(hby, rgy, signer, [pdf_path], dt=dt, limit=limit)[0]
