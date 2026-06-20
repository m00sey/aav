"""Habery/Regery setup, witness configuration, and the issuance orchestration.

This is the shared keripy plumbing for every later phase: a Habery + credential
Regery rooted under ``artifacts/keri`` (see :mod:`aav.paths`), the standard doer
set the credential machinery needs (Registrar / Credentialer / Verifier and their
supporting mailbox/postman/counselor), and an ``issue`` generator that creates a
registry and issues one KEL-anchored credential.

The ``issue`` generator yields inside its wait loops so a running ``hio`` Doist
advances the registrar/witness doers, call it via ``yield from`` from inside a
DoDoer (see :class:`aav.trust_chain.ChainBuilder`).
"""

from __future__ import annotations

import os
from contextlib import contextmanager, redirect_stdout
from dataclasses import dataclass

from hio.base import doing
from keri.app import agenting, forwarding, grouping, habbing, indirecting, notifying, oobiing
from keri.core import coring, serdering
from keri.core.eventing import SealEvent
from keri.db import basing
from keri.help import helping
from keri.peer import exchanging
from keri.vdr import credentialing, verifying, viring

from . import schemas as schema_mod
from .paths import ARTIFACTS_DIR, ensure_artifacts

# Standard keripy demo witness pool (kli witness demo), the canonical published
# wan/wil/wes AIDs served by the running demo pool. Non-transferable (B-prefix).
DEMO_WITNESS_AIDS = {
    "wan": "BBilc4-L3tFUnfM_wJr4S4OJanAv_VmF_dJNN6vkf2Ha",
    "wil": "BLskRTInXnMxWaGqcpSyMgo0nYbalW99cGZESrz3zapM",
    "wes": "BIKKuvBwpmDVA4Ds-EpL5bt9OqPzWPja2LigFYZN2YfX",
}
# HTTP / TCP ports for the demo pool (wan/wil/wes).
DEMO_WITNESS_PORTS = {
    "wan": {"http": 5642, "tcp": 5632},
    "wil": {"http": 5643, "tcp": 5633},
    "wes": {"http": 5644, "tcp": 5634},
}


def demo_witness_aids() -> list[str]:
    """The wan/wil/wes AIDs as a witness list for ``makeHab(wits=...)``."""
    return list(DEMO_WITNESS_AIDS.values())


def demo_witness_oobis() -> dict[str, str]:
    """``{aid: controller-OOBI-url}`` for resolving witness KELs + endpoints."""
    return {aid: f"http://localhost:{DEMO_WITNESS_PORTS[n]['http']}/oobi/{aid}/controller"
            for n, aid in DEMO_WITNESS_AIDS.items()}


def resolve_oobis(hby, oobiery, urls):
    """Generator: resolve each OOBI URL, yielding until all are loaded.

    The caller must have extended ``oobiery.doers`` into the running DoDoer so
    the HTTP fetches advance. After this completes, the resolved AIDs' KELs and
    endpoint locations are in ``hby`` (needed before witnessed ``makeHab``).
    """
    for url in urls:
        hby.db.oobis.put(keys=(url,), val=basing.OobiRecord(date=helping.nowIso8601()))
    for url in urls:
        while not hby.db.roobi.get(keys=(url,)):
            yield 0.25


@contextmanager
def open_environment(name: str = "aav", *, temp: bool = False):
    """Open a Habery + credential Regery rooted under ``artifacts/keri``.

    Both the keystore/KEL (Habery) and the registry/TEL (Reger) are placed under
    ``artifacts/`` so a run is self-contained and ``make clean`` wipes it. Yields
    ``(hby, rgy)``.
    """
    ensure_artifacts()
    head = str(ARTIFACTS_DIR)
    hby = habbing.Habery(name=name, base="keri", temp=temp, headDirPath=head)
    try:
        reger = viring.Reger(name=name, base="keri", db=hby.db, temp=temp,
                             reopen=True, headDirPath=head)
        rgy = credentialing.Regery(hby=hby, name=name, base="keri", temp=temp, reger=reger)
        yield hby, rgy
    finally:
        hby.close(clear=False)


@dataclass
class Doers:
    """The credential issuance doer set for an environment."""
    registrar: object
    credentialer: object
    verifier: object
    receiptor: object       # HTTP witness receipt collector (for AID inceptions)
    oobiery: object         # OOBI resolver (for learning witness endpoints)
    doers: list             # full list to register with a Doist


def build_doers(hby, rgy) -> "Doers":
    """Construct the credential issuance doer set for ``(hby, rgy)``."""
    counselor = grouping.Counselor(hby=hby)
    registrar = credentialing.Registrar(hby=hby, rgy=rgy, counselor=counselor)
    verifier = verifying.Verifier(hby=hby, reger=rgy.reger)
    credentialer = credentialing.Credentialer(hby=hby, rgy=rgy, registrar=registrar,
                                              verifier=verifier)
    notifier = notifying.Notifier(hby)
    mux = grouping.Multiplexor(hby, notifier=notifier)
    exc = exchanging.Exchanger(hby=hby, handlers=[])
    grouping.loadHandlers(exc, mux)
    postman = forwarding.Poster(hby=hby)
    mbx = indirecting.MailboxDirector(hby=hby, topics=["/receipt", "/multisig", "/credential"],
                                      verifier=verifier, exc=exc)
    receiptor = agenting.Receiptor(hby=hby)
    oobiery = oobiing.Oobiery(hby=hby)
    doers = [habbing.HaberyDoer(habery=hby), counselor, registrar, credentialer,
             postman, mbx, receiptor]
    return Doers(registrar=registrar, credentialer=credentialer, verifier=verifier,
                 receiptor=receiptor, oobiery=oobiery, doers=doers)


def issue(hab, rgy, registrar, credentialer, regname, schema, data, *,
          recp=None, source=None, rules=None):
    """Generator: create registry ``regname`` (once) + issue one credential.

    The registry inception (vcp) and the credential issuance (iss) are each
    anchored into ``hab``'s KEL via an interaction event carrying the TEL seal.
    Yields inside the completion-wait loops; returns the issued ``SerderACDC``.
    """
    registry = rgy.registryByName(regname)
    if registry is None:
        registry = rgy.makeRegistry(name=regname, prefix=hab.pre, noBackers=True)
        rseal = SealEvent(registry.regk, "0", registry.regd)._asdict()
        anc = hab.interact(data=[rseal])
        registrar.incept(iserder=registry.vcp, anc=serdering.SerderKERI(raw=bytes(anc)))
        while not registrar.complete(pre=registry.regk, sn=0):
            rgy.processEscrows()
            yield 0.125

    creder = credentialer.create(regname=regname, recp=recp, schema=schema,
                                 source=source, rules=rules, data=data)
    iserder = registry.issue(said=creder.said, dt=data["dt"])
    rseal = SealEvent(iserder.pre, iserder.snh, iserder.said)._asdict()
    anc = hab.interact(data=[rseal])
    credentialer.issue(creder, iserder)
    registrar.issue(creder, iserder, serdering.SerderKERI(raw=bytes(anc)))
    while not credentialer.complete(said=creder.said):
        rgy.processEscrows()
        yield 0.125
    return creder


class _Issuance(doing.DoDoer):
    """Drives a single issuance ``work`` generator under the credential doer set.

    ``work`` is ``callable(doers: Doers) -> generator`` that performs the issuance
    (typically via :func:`issue`) and returns a result; that result is stashed on
    ``.result``. All support doers are removed when ``work`` finishes so the Doist
    returns immediately rather than running to its time limit.
    """

    def __init__(self, hby, rgy, work):
        self.hby = hby
        self.rgy = rgy
        self.d = build_doers(hby, rgy)
        self._work = work
        self.result = None
        self.toRemove = list(self.d.doers)
        super().__init__(doers=self.d.doers + [doing.doify(self._run)])

    def _run(self, tymth, tock=0.0, **kwa):
        self.wind(tymth)
        self.tock = tock
        yield self.tock
        self.result = yield from self._work(self.d)
        self.remove(self.toRemove)


def drive(hby, rgy, work, *, limit: float = 60.0):
    """Run a single issuance ``work`` generator to completion; return its result.

    ``work(doers)`` receives the :class:`Doers` set and should ``yield from``
    :func:`issue`. Use for issuances from an already-incepted Hab (wrapper,
    dossier); witness receipts for anchoring events are collected automatically by
    the Registrar when the issuing Hab has witnesses and their endpoints are known.
    """
    doer = _Issuance(hby, rgy, work)
    run_doers([doer], limit=limit)
    return doer.result


def revoke(hab, rgy, registrar, regname, said, *, dt=None):
    """Generator: revoke credential ``said`` in ``regname``, anchored in ``hab``'s KEL.

    Mirrors :func:`issue`: create the rev TEL event, anchor it via an interaction
    event carrying the seal, then pump escrows until complete. Yields in the wait
    loop. The issuing AID (``hab``) is the credential's issuer.
    """
    registry = rgy.registryByName(regname)
    creder = rgy.reger.creds.get(keys=(said,))
    rserder = registry.revoke(said=creder.said, dt=dt or helping.nowIso8601())
    rseq = coring.Seqner(snh=rserder.sad["s"])
    rseal = SealEvent(rserder.sad["i"], rseq.snh, rserder.said)._asdict()
    anc = hab.interact(data=[rseal])
    registrar.revoke(creder, rserder, serdering.SerderKERI(raw=bytes(anc)))
    while not registrar.complete(creder.said, sn=1):
        rgy.processEscrows()
        yield 0.125
    return rserder


def revoke_credential(hby, rgy, issuer_hab, regname, said, *, limit: float = 60.0):
    """Synchronously revoke a credential; returns the rev event Serder."""
    def work(doers):
        return (yield from revoke(issuer_hab, rgy, doers.registrar, regname, said))
    return drive(hby, rgy, work, limit=limit)


def run_doers(doers, *, limit: float = 60.0, tock: float = 0.03125, quiet: bool = True):
    """Run ``doers`` to completion in a fresh Doist.

    ``quiet`` suppresses keripy's internal progress prints (e.g. "Waiting for TEL
    event witness receipts") so callers control their own output. Errors raise
    exceptions rather than print, so they are unaffected.
    """
    def _run():
        doing.Doist(tock=tock, real=True, limit=limit).do(doers=doers)

    if quiet:
        with open(os.devnull, "w") as devnull, redirect_stdout(devnull):
            _run()
    else:
        _run()


def load_schemas(db):
    """Load all SAIDified local schemas into ``db`` so credentials validate."""
    return schema_mod.load_into(db)
