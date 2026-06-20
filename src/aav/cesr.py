"""CESR stream emission and independent replay.

Phase 1 needs to emit the trust chain (KELs + registry/credential TELs + the
ACDCs with their issuer-KEL seals) as one self-contained CESR stream, and to
prove an independent party can replay it. The full verification algorithm
(Phase 4) builds on :func:`replay`, here we expose emission plus a minimal
replay that reconstructs key state and credential status.
"""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass

from keri.app import habbing, signing
from keri.core import coring, eventing, parsing, serdering
from keri.vdr import eventing as veventing, verifying, viring

from . import schemas as schema_mod


def emit_chain(hby, reger, pres: list[str], creders) -> bytes:
    """Serialize KELs, registry/credential TELs, and ACDCs into one CESR stream.

    Order matters for replay: KELs first (so key state exists), then registry
    inception (vcp) TELs, then credential issuance (iss) TELs, then the ACDCs
    each carrying a SealSourceTriples back to the anchoring KEL event.
    """
    stream = bytearray()
    for pre in pres:
        for msg in hby.db.clonePreIter(pre=pre):
            stream.extend(msg)

    regks = list(dict.fromkeys(c.regi for c in creders))
    for regk in regks:
        for msg in reger.clonePreIter(pre=regk):
            stream.extend(msg)
    for c in creders:
        for msg in reger.clonePreIter(pre=c.said):
            stream.extend(msg)

    for c in creders:
        creder, prefixer, seqner, saider = reger.cloneCred(c.said)
        stream.extend(signing.serialize(creder, prefixer, seqner, saider))
    return bytes(stream)


@dataclass
class ReplayState:
    """Reconstructed state from an independently replayed CESR stream."""
    kevery: object
    tevery: object
    verifier: object
    hby: object
    reger: object


@contextmanager
def replay(stream: bytes, *, name: str = "verifier"):
    """Parse ``stream`` into a FRESH datastore as an independent verifier would.

    Context manager yielding a :class:`ReplayState`; the temporary datastore is
    cleaned up on exit. Reconstructs key state (Kevery) and credential/registry
    state (Tevery) from the stream alone, no issuer in-memory state.
    """
    with habbing.openHby(name=name, temp=True) as hby:
        schema_mod.load_into(hby.db)
        reger = viring.Reger(name=name, db=hby.db, temp=True, reopen=True)
        verifier = verifying.Verifier(hby=hby, reger=reger)
        kvy = eventing.Kevery(db=hby.db, lax=True, local=False)
        tvy = veventing.Tevery(reger=reger, db=hby.db, local=False)
        parser = parsing.Parser(kvy=kvy, tvy=tvy, vry=verifier)
        parser.parse(ims=bytearray(stream))
        for _ in range(5):
            kvy.processEscrows()
            tvy.processEscrows()
            verifier.processEscrows()
        yield ReplayState(kevery=kvy, tevery=tvy, verifier=verifier, hby=hby, reger=reger)


def extract_acdcs(stream: bytes) -> dict:
    """Return ``{said: SerderACDC}`` for every ACDC in the CESR stream.

    Independent of keripy's credential processing, an invalid/revoked-chain
    credential is still extracted here so the verifier can inspect it and report
    a precise failing step (keripy's ``processCredential`` would refuse to save
    it, hiding the reason). ACDCs are self-delimiting JSON (size in the version
    string), so we scan for ACDC message starts and parse each.
    """
    out: dict = {}
    needle = b'{"v":"ACDC'
    pos = stream.find(needle)
    while pos != -1:
        creder = serdering.SerderACDC(raw=bytes(stream[pos:]))
        out[creder.said] = creder
        pos = stream.find(needle, pos + creder.size)
    return out


def vc_state(state: ReplayState, regk: str, said: str):
    """Return the TEL credential state (or None) for ``said`` in registry ``regk``."""
    tever = state.tevery.tevers.get(regk)
    return tever.vcState(said) if tever is not None else None


def is_issued(cstate) -> bool:
    """True if a credential state is issued (and not revoked)."""
    return cstate is not None and cstate.et in (coring.Ilks.iss, coring.Ilks.bis)
