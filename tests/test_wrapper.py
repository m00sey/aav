"""Phase 2, xSAID + Foreign Artifact Wrapper.

Builds the trust chain, wraps the sample PDF (issued by the signer, issuee-less),
and confirms the committed ``content_digest`` is the PDF's xSAID and that an
independent replay sees the wrapper issued.
"""

from pathlib import Path

from aav import cesr, keystore, schemas as schema_mod, wrapper, xsaid
from aav import trust_chain as tc

SAMPLE_PDF = Path(__file__).resolve().parents[1] / "samples" / "contract-2026-001.pdf"


def test_xsaid_is_deterministic_and_byte_sensitive():
    raw = SAMPLE_PDF.read_bytes()
    said = xsaid.xsaid_of_bytes(raw)
    assert said == xsaid.xsaid_of_file(SAMPLE_PDF)      # deterministic
    assert len(said) == 44 and said.startswith("E")     # CESR Blake3-256
    assert xsaid.xsaid_of_bytes(raw + b"x") != said      # one extra byte -> different


def test_wrapper_commits_pdf_xsaid_and_replays():
    schema_mod.saidify_all()
    with keystore.open_environment(name="p2-wrap", temp=True) as (hby, rgy):
        chain, chain_creders = tc.build_trust_chain(hby, rgy)
        signer = hby.habByName("signer")

        wrap = wrapper.issue_wrapper(hby, rgy, signer, SAMPLE_PDF)

        # The wrapper commits exactly the PDF's xSAID, issuee-less (issuer = signer).
        assert wrap.content_digest == xsaid.xsaid_of_file(SAMPLE_PDF)
        assert wrap.issuer == chain.signer
        creder = rgy.reger.creds.get(keys=(wrap.said,))
        assert "i" not in creder.sad["a"], "wrapper must have no issuee"
        assert creder.sad["a"]["content_type"] == "application/pdf"

        stream = cesr.emit_chain(hby, rgy.reger, [chain.signer], [wrap_creder(rgy, wrap)])

    with cesr.replay(stream, name="p2-verify") as state:
        assert chain.signer in state.kevery.kevers
        assert cesr.is_issued(cesr.vc_state(state, wrap.regk, wrap.said))


def wrap_creder(rgy, wrap):
    return rgy.reger.creds.get(keys=(wrap.said,))
