"""Phase 1 (witnessed), build the chain against the live demo pool and confirm
every controller event is witnessed to threshold, then replays independently.

Skipped automatically when the demo witness pool is not running. Start it with
``scripts/run_witnesses.sh`` (or ``make witnesses``) to exercise this test.
"""

from keri.db import dbing

from aav import cesr, keystore, schemas as schema_mod
from aav import trust_chain as tc

from conftest import requires_witnesses


@requires_witnesses
def test_witnessed_chain_is_receipted_and_replays():
    schema_mod.saidify_all()
    wits = keystore.demo_witness_aids()
    with keystore.open_environment(name="p1-wit", temp=True) as (hby, rgy):
        chain, creders = tc.build_trust_chain(hby, rgy, wits=wits, toad=2, limit=90.0)
        stream = cesr.emit_chain(hby, rgy.reger, chain.pres, creders)

    with cesr.replay(stream, name="p1-wit-verify") as state:
        for pre in chain.pres:
            kever = state.kevery.kevers.get(pre)
            assert kever is not None, f"missing KEL for {pre}"
            assert kever.wits == wits, "AID not configured with the demo witnesses"
            # Latest event meets the witness threshold (toad).
            wigs = state.hby.db.getWigs(dbing.dgKey(pre, kever.serder.said))
            assert len(wigs) >= kever.toader.num, \
                f"{pre[:12]} has {len(wigs)} receipts, toad={kever.toader.num}"

        assert cesr.is_issued(cesr.vc_state(state, chain.qvi_regk, chain.qvi_said))
        assert cesr.is_issued(cesr.vc_state(state, chain.le_regk, chain.le_said))
        assert cesr.is_issued(cesr.vc_state(state, chain.ecr_regk, chain.ecr_said))
