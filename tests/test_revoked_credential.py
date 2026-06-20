"""Phase 5, revoking the ECR credential in its TEL must FAIL at the revocation step.

The org revokes the ECR it issued; the bundle is re-emitted (now carrying the rev
event). On replay the chain still resolves structurally, but the ECR's TEL state
is `rev`, so verification fails specifically at revocation.
"""

from aav import keystore, schemas as schema_mod, verify

from conftest import SAMPLE_PDF, build_pipeline, emit_bundle


def test_revoked_ecr_fails_at_revocation_step():
    schema_mod.saidify_all()
    with keystore.open_environment(name="p5-revoke", temp=True) as (hby, rgy):
        chain, wraps, doss, _ = build_pipeline(hby, rgy)
        org = hby.habByName("org")

        # The org revokes the ECR it issued (from org-reg).
        keystore.revoke_credential(hby, rgy, org, "org-reg", chain.ecr_said)
        assert rgy.reger.tevers[chain.ecr_regk].vcState(chain.ecr_said).et == "rev"

        stream = emit_bundle(hby, rgy, chain, wraps, doss)

    # Reference time = now (after the revocation), so the revocation counts.
    report = verify.verify_dossier(stream, SAMPLE_PDF.parent,
                                   policy=verify.default_policy(chain.root))
    assert report.verdict == verify.Verdict.INVALID
    assert report.decisive.name == "revocation"
    assert "ECR" in report.decisive.detail
