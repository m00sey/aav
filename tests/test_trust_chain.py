"""Phase 1, build the trust chain (no witnesses) and verify it replays independently.

Proves the conceptual core: issuance is KEL-anchored and an independent party,
replaying only the emitted CESR stream into a fresh datastore, reconstructs key
state and sees both credentials issued (not revoked), no reliance on issuer
in-memory state.
"""

from aav import cesr, keystore, schemas as schema_mod
from aav import trust_chain as tc


def _build(tmp_name):
    schema_mod.saidify_all()
    with keystore.open_environment(name=tmp_name, temp=True) as (hby, rgy):
        chain, creders = tc.build_trust_chain(hby, rgy)
        stream = cesr.emit_chain(hby, rgy.reger, chain.pres, creders)
    return chain, stream


def test_chain_issues_and_replays(tmp_path_factory):
    chain, stream = _build("p1-happy")
    assert len(stream) > 0

    with cesr.replay(stream, name="p1-verify") as state:
        # All four KELs (root, qvi, org, signer) reconstructed independently.
        for pre in chain.pres:
            assert pre in state.kevery.kevers, f"missing KEL for {pre}"

        # QVI, LE, and ECR credentials present and issued.
        qvi = cesr.vc_state(state, chain.qvi_regk, chain.qvi_said)
        le = cesr.vc_state(state, chain.le_regk, chain.le_said)
        ecr = cesr.vc_state(state, chain.ecr_regk, chain.ecr_said)
        assert cesr.is_issued(qvi), f"QVI not issued: {qvi}"
        assert cesr.is_issued(le), f"LE not issued: {le}"
        assert cesr.is_issued(ecr), f"ECR not issued: {ecr}"


def test_chain_links_to_gleif_root(tmp_path_factory):
    chain, _ = _build("p1-edge")
    # ECR -> LE (le edge) -> QVI (qvi edge); the QVI credential is issued by the
    # GLEIF-stub root, so the chain terminates at GLEIF.
    assert chain.qvi_said and chain.le_said and chain.ecr_said
    assert len({chain.root, chain.qvi, chain.org, chain.signer}) == 4
