"""Phase 3, dossier assembly.

Builds the chain, wraps the document(s), assembles the issuee-less dossier (edges
-> wrapper(s) + ECR), emits the single self-contained CESR stream, and confirms an
independent replay reconstructs everything and traverses every edge:
- artifact edges -> wrappers (NI2I): issued
- authority edge -> ECR (I2I): issued and issuer==issuee (signer)
"""

from aav import cesr, keystore, schemas as schema_mod

from conftest import build_pipeline, emit_bundle


def test_dossier_links_wrappers_and_ecr_and_replays():
    schema_mod.saidify_all()
    with keystore.open_environment(name="p3", temp=True) as (hby, rgy):
        chain, wraps, doss, _ = build_pipeline(hby, rgy)
        creder = rgy.reger.creds.get(keys=(doss.said,))

        # Issuee-less; one authority edge + one artifact edge per wrapper.
        a = creder.sad["a"]
        assert "i" not in a
        e = creder.sad["e"]
        assert e["authority"]["n"] == chain.ecr_said
        artifact_edges = {k: v for k, v in e.items() if k not in ("d", "authority")}
        assert {v["n"] for v in artifact_edges.values()} == {w.said for w in wraps}

        # The 'a' block carries the full AAV cover sheet + attestation (evidence
        # stays in 'e'): identity, contacts, the 7 confirmations, the attestation,
        # and a per-component checklist referencing the wrappers.
        assert a["LEI"] and a["lou"] and a["reportingPeriod"]
        assert set(a["submitter"]) == {"name", "title", "email", "telephone"}
        assert a["authorizedRepresentative"]["title"]
        assert a["attestation"]["confirmed"] is True and a["attestation"]["statement"]
        assert len(a["additionalQuestions"]) == 7 and all(a["additionalQuestions"].values())
        # Every wrapped document appears in the checklist as 'uploaded' with an
        # artifact edge reference; the committed digest itself lives in 'e'.
        uploaded = [c for c in a["checklist"].values() if c["status"] == "uploaded"]
        assert len(uploaded) == len(wraps)
        assert {c["artifact"] for c in uploaded} == {k for k in artifact_edges}

        stream = emit_bundle(hby, rgy, chain, wraps, doss)

    with cesr.replay(stream, name="p3-verify") as state:
        for w in wraps:
            assert cesr.is_issued(cesr.vc_state(state, w.regk, w.said))
        assert cesr.is_issued(cesr.vc_state(state, doss.regk, doss.said))
        # Every edge resolves from the dossier.
        for w in wraps:
            assert state.verifier.verifyChain(w.said, None, doss.issuer) is not None
        assert state.verifier.verifyChain(chain.ecr_said, None, doss.issuer) is not None
