"""Phase 5, flipping a byte in a component document must FAIL at the documents step.

The dossier/wrappers/chain are unchanged and valid; only one on-disk document
differs from the bytes that were committed. Every cryptographic step passes; the
failure is isolated to the final re-hash and names the offending file.
"""

import shutil

from aav import keystore, schemas as schema_mod, verify

from conftest import SAMPLE_PDF, build_pipeline, emit_bundle


def test_tampered_document_fails_at_documents_step(tmp_path):
    schema_mod.saidify_all()
    with keystore.open_environment(name="p5-tamper", temp=True) as (hby, rgy):
        chain, wraps, doss, _ = build_pipeline(hby, rgy)
        stream = emit_bundle(hby, rgy, chain, wraps, doss)

    # Copy the document(s) into a verify dir, then tamper one of them in place.
    docs_dir = tmp_path / "docs"
    docs_dir.mkdir()
    shutil.copy(SAMPLE_PDF, docs_dir / SAMPLE_PDF.name)
    raw = bytearray((docs_dir / SAMPLE_PDF.name).read_bytes())
    raw[-50] ^= 0x01
    (docs_dir / SAMPLE_PDF.name).write_bytes(raw)

    report = verify.verify_dossier(stream, docs_dir,
                                   policy=verify.default_policy(chain.root))
    assert report.verdict == verify.Verdict.INVALID
    assert report.decisive.name == "documents"
    assert SAMPLE_PDF.name in report.decisive.detail
    assert [s.name for s in report.steps if s.status == "pass"] == \
        ["ingest", "graph-root", "governance", "said", "signature", "edges→root", "revocation"]
