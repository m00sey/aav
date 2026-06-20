"""Phase 4/5, end-to-end happy path verifies VALID (single and multi-document).

Builds the full pipeline (chain → wrappers → dossier), emits the self-contained
bundle, and runs the independent verifier under an explicit policy against the
on-disk documents. The verdict is VALID and the chain roots at the GLEIF-stub root.
"""

from aav import keystore, schemas as schema_mod, verify

from conftest import SAMPLE_PDF, build_pipeline, emit_bundle

DOCS_DIR = SAMPLE_PDF.parent
STEPS = ["ingest", "graph-root", "governance", "said", "signature",
         "edges→root", "revocation", "documents"]


def _make_docs(tmp_path, n):
    """Create n distinct minimal documents in tmp_path; return their paths."""
    paths = []
    base = SAMPLE_PDF.read_bytes()
    for i in range(n):
        p = tmp_path / f"LOU_2026-06-16_component-{i}.pdf"
        p.write_bytes(base + f"\n% component {i}\n".encode())
        paths.append(p)
    return paths


def test_happy_path_verifies_valid():
    schema_mod.saidify_all()
    with keystore.open_environment(name="p4-happy", temp=True) as (hby, rgy):
        chain, wraps, doss, _ = build_pipeline(hby, rgy)
        stream = emit_bundle(hby, rgy, chain, wraps, doss)

    report = verify.verify_dossier(stream, DOCS_DIR,
                                   policy=verify.default_policy(chain.root))
    assert report.verdict == verify.Verdict.VALID, "verification failed:\n" + report.trace()
    assert [s.name for s in report.steps] == STEPS


def test_multi_document_aav_verifies_valid(tmp_path):
    schema_mod.saidify_all()
    docs = _make_docs(tmp_path, 4)
    with keystore.open_environment(name="p4-multi", temp=True) as (hby, rgy):
        chain, wraps, doss, _ = build_pipeline(hby, rgy, docs=docs)
        stream = emit_bundle(hby, rgy, chain, wraps, doss)

    assert len(wraps) == 4 and len(doss.artifact_saids) == 4
    report = verify.verify_dossier(stream, tmp_path,
                                   policy=verify.default_policy(chain.root))
    assert report.verdict == verify.Verdict.VALID, report.trace()
    assert "4 document(s)" in report.steps[-1].detail


def test_wrong_root_is_invalid_at_edges():
    schema_mod.saidify_all()
    with keystore.open_environment(name="p4-root", temp=True) as (hby, rgy):
        chain, wraps, doss, _ = build_pipeline(hby, rgy)
        stream = emit_bundle(hby, rgy, chain, wraps, doss)

    report = verify.verify_dossier(stream, DOCS_DIR,
                                   policy=verify.default_policy("E" + "A" * 43))
    assert report.verdict == verify.Verdict.INVALID
    assert report.decisive.name == "edges→root"


def test_ungoverned_schema_is_indeterminate():
    """A credential whose schema SAID is not on the governed allowlist yields
    INDETERMINATE, even though the structure and crypto are sound."""
    schema_mod.saidify_all()
    with keystore.open_environment(name="p4-gov", temp=True) as (hby, rgy):
        chain, wraps, doss, _ = build_pipeline(hby, rgy)
        stream = emit_bundle(hby, rgy, chain, wraps, doss)

    # Governed set omits the wrapper schema, so the wrappers are ungoverned.
    governed = [chain.qvi_schema, chain.le_schema, chain.ecr_schema,
                schema_mod.load_said(schema_mod.DOSSIER_SCHEMA)]
    policy = verify.default_policy(chain.root, schemas=governed)
    report = verify.verify_dossier(stream, DOCS_DIR, policy=policy)
    assert report.verdict == verify.Verdict.INDETERMINATE
    assert report.decisive.name == "governance"
