"""Shared test fixtures/helpers."""

import socket
from pathlib import Path

import pytest

from aav import cesr, coversheet, dossier, keystore, wrapper
from aav import trust_chain as tc

SAMPLE_PDF = Path(__file__).resolve().parents[1] / "samples" / "contract-2026-001.pdf"


def build_pipeline(hby, rgy, docs=(SAMPLE_PDF,)):
    """Build chain → wrappers → dossier in an open env.

    Returns (chain, wraps, doss, signer) where ``wraps`` is a list (one wrapper
    per document in ``docs``)."""
    chain, _ = tc.build_trust_chain(hby, rgy)
    signer = hby.habByName("signer")
    wraps = wrapper.issue_wrappers(hby, rgy, signer, list(docs))
    filenames = [w.filename for w in wraps]
    cover = coversheet.demo_cover_sheet(filenames)
    assigns = coversheet.assign_components(filenames)
    doss = dossier.assemble_dossier(
        hby, rgy, signer,
        artifacts=[(w.said, w.schema, name) for w, (_, name) in zip(wraps, assigns)],
        authority_said=chain.ecr_said, authority_schema=chain.ecr_schema, cover=cover)
    return chain, wraps, doss, signer


def emit_bundle(hby, rgy, chain, wraps, doss):
    """Emit the self-contained CESR stream for a built pipeline."""
    saids = [chain.qvi_said, chain.le_said, chain.ecr_said] + [w.said for w in wraps] + [doss.said]
    creders = [rgy.reger.creds.get(keys=(s,)) for s in saids]
    return cesr.emit_chain(hby, rgy.reger, chain.pres, creders)


def _witness_up(host="localhost") -> bool:
    """True if the first demo witness (wan) is accepting connections."""
    port = keystore.DEMO_WITNESS_PORTS["wan"]["http"]
    try:
        with socket.create_connection((host, port), timeout=1):
            return True
    except OSError:
        return False


requires_witnesses = pytest.mark.skipif(
    not _witness_up(),
    reason="demo witness pool not running (start it: scripts/run_witnesses.sh)",
)
