"""Phase 1, GLEIF-stub trust chain (QVI-tiered).

Mirrors the vLEI issuance hierarchy:
  - a root AID standing in for GLEIF issues a QVI credential to a Qualified vLEI
    Issuer AID;
  - the QVI issues an LE credential to the LOU/org AID, chained to the QVI
    credential via the ``qvi`` edge;
  - the LE (org) issues an ECR credential to the signer AID, chained to the LE
    credential via the ``le`` edge.

Every issuance is anchored in the issuer's KEL. Each edge is a natural
issuer-to-issuee link (QVI.issuer == QVI-cred.issuee; ECR.issuer == LE.issuee), so
keripy's default I2I edge operators validate the whole chain to the GLEIF root. The
chain is emitted as a self-contained CESR stream an independent verifier can replay.

The actual issuance runs inside an ``hio`` Doist (the credential machinery is
doer-based); :func:`build_trust_chain` hides that behind a synchronous call.
"""

from __future__ import annotations

from dataclasses import dataclass

from hio.base import doing
from keri.core import coring
from keri.help import helping

from . import keystore, schemas as schema_mod


@dataclass
class TrustChain:
    """Identifiers and SAIDs produced by the trust chain."""
    root: str          # GLEIF-stub root AID
    qvi: str           # Qualified vLEI Issuer AID
    org: str           # legal entity / LOU AID
    signer: str        # signer (role holder) AID
    qvi_said: str      # QVI credential SAID
    le_said: str       # LE credential SAID
    ecr_said: str      # ECR credential SAID
    qvi_schema: str    # QVI schema SAID
    le_schema: str     # LE schema SAID
    ecr_schema: str    # ECR schema SAID
    qvi_regk: str      # root's registry (TEL) SAID
    le_regk: str       # QVI's registry (TEL) SAID
    ecr_regk: str      # org's registry (TEL) SAID

    @property
    def pres(self) -> list[str]:
        return [self.root, self.qvi, self.org, self.signer]


class ChainBuilder(doing.DoDoer):
    """DoDoer that mints the AIDs and issues the LE -> ECR chain.

    After the Doist completes, read ``.chain`` (a :class:`TrustChain`) and
    ``.creders`` (the issued ``SerderACDC`` list, for CESR emission).
    """

    def __init__(self, hby, rgy, *, wits=None, toad=None, lei="STUB-LEI-0001",
                 person="Jane Signer", role="Contract Signatory"):
        self.hby = hby
        self.rgy = rgy
        self.wits = wits or []
        self.toad = toad
        self.lei = lei
        self.person = person
        self.role = role
        self.chain: TrustChain | None = None
        self.creders: list = []

        self._d = keystore.build_doers(hby, rgy)
        self.registrar = self._d.registrar
        self.credentialer = self._d.credentialer
        # Everything to tear down when the build finishes so this DoDoer signals
        # done and the Doist returns immediately (rather than running to its limit).
        # Oobiery doers are appended here when added in witnessed mode.
        self.toRemove = list(self._d.doers)
        super().__init__(doers=self._d.doers + [doing.doify(self.buildDo)])

    def _make_hab(self, name):
        """Make a (optionally witnessed) transferable AID, collecting receipts."""
        hab = self.hby.makeHab(name=name, transferable=True, wits=self.wits, toad=self.toad)
        if self.wits:
            yield from self._d.receiptor.receipt(hab.pre, sn=0)
        return hab

    def buildDo(self, tymth, tock=0.0, **kwa):
        self.wind(tymth)
        self.tock = tock
        yield self.tock

        keystore.load_schemas(self.hby.db)
        qvi_schema = schema_mod.load_said(schema_mod.QVI_SCHEMA)
        le_schema = schema_mod.load_said(schema_mod.LE_SCHEMA)
        ecr_schema = schema_mod.load_said(schema_mod.ECR_SCHEMA)

        # Witnessed mode: learn the witnesses' KELs + endpoints before inception.
        if self.wits:
            self.extend(self._d.oobiery.doers)
            self.toRemove.extend(self._d.oobiery.doers)  # tear these down at the end too
            yield from keystore.resolve_oobis(self.hby, self._d.oobiery,
                                              list(keystore.demo_witness_oobis().values()))

        root = yield from self._make_hab("root")
        qvi = yield from self._make_hab("qvi")
        org = yield from self._make_hab("org")
        signer = yield from self._make_hab("signer")
        dt = helping.nowIso8601()

        # root (GLEIF stub) -> QVI credential to the Qualified vLEI Issuer
        qvi_cred = yield from keystore.issue(
            root, self.rgy, self.registrar, self.credentialer, "root-reg", qvi_schema,
            {"dt": dt, "LEI": self.lei}, recp=qvi.pre)

        # QVI -> LE credential to org, edged to the QVI credential
        _, qedge = coring.Saider.saidify(sad=dict(d="", qvi=dict(n=qvi_cred.said, s=qvi_schema)))
        le = yield from keystore.issue(
            qvi, self.rgy, self.registrar, self.credentialer, "qvi-reg", le_schema,
            {"dt": dt, "LEI": self.lei}, recp=org.pre, source=qedge)

        # org (LE) -> ECR credential to signer, edged to the LE credential
        _, ledge = coring.Saider.saidify(sad=dict(d="", le=dict(n=le.said, s=le_schema)))
        ecr = yield from keystore.issue(
            org, self.rgy, self.registrar, self.credentialer, "org-reg", ecr_schema,
            {"dt": dt, "LEI": self.lei, "personLegalName": self.person,
             "engagementContextRole": self.role},
            recp=signer.pre, source=ledge)

        self.creders = [qvi_cred, le, ecr]
        self.chain = TrustChain(
            root=root.pre, qvi=qvi.pre, org=org.pre, signer=signer.pre,
            qvi_said=qvi_cred.said, le_said=le.said, ecr_said=ecr.said,
            qvi_schema=qvi_schema, le_schema=le_schema, ecr_schema=ecr_schema,
            qvi_regk=qvi_cred.regi, le_regk=le.regi, ecr_regk=ecr.regi)
        self.remove(self.toRemove)


def build_trust_chain(hby, rgy, *, wits=None, toad=None, limit: float = 60.0):
    """Synchronously build the trust chain; returns ``(TrustChain, creders)``."""
    builder = ChainBuilder(hby, rgy, wits=wits, toad=toad)
    keystore.run_doers([builder], limit=limit)
    if builder.chain is None:
        raise RuntimeError("trust chain did not complete within the Doist limit")
    return builder.chain, builder.creders
