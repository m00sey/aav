"""``aav`` command-line entrypoint.

Phase 0 wires the ``saidify-schemas`` command (working) and registers the
later-phase commands as stubs so the surface is visible from the start.
"""

from __future__ import annotations

import click

import shutil
from pathlib import Path

from . import schemas as schema_mod
from . import cesr, coversheet, dossier as dossier_mod, keystore, manifest, verify as verify_mod, wrapper as wrapper_mod
from . import trust_chain as trust_chain_mod
from .paths import ARTIFACTS_DIR, ensure_artifacts


@click.group()
@click.version_option()
def main() -> None:
    """AAV PoC, PDF signing via Verifiable Dossier."""


@main.command("saidify-schemas")
def saidify_schemas() -> None:
    """SAIDify the local JSON Schemas in place and print their SAIDs."""
    for name, said in schema_mod.saidify_all().items():
        click.echo(f"{name}: {said}")


@main.command("trust-chain")
@click.option("--name", default="aav", help="keystore name under artifacts/keri")
@click.option("--witnessed/--no-witnessed", default=False,
              help="configure AIDs against the demo witness pool (must be running)")
def trust_chain(name: str, witnessed: bool) -> None:
    """Phase 1, mint root (GLEIF stub) -> QVI -> LE -> ECR, anchored and emitted as CESR."""
    wits = list(keystore.DEMO_WITNESS_AIDS.values()) if witnessed else None
    toad = 2 if witnessed else None
    with keystore.open_environment(name=name) as (hby, rgy):
        chain, creders = trust_chain_mod.build_trust_chain(hby, rgy, wits=wits, toad=toad)
        stream = cesr.emit_chain(hby, rgy.reger, chain.pres, creders)
        ensure_artifacts()
        out = ARTIFACTS_DIR / "trust_chain.cesr"
        out.write_bytes(stream)
        manifest.update(name=name, chain=chain)

    click.echo(f"root (GLEIF stub): {chain.root}")
    click.echo(f"qvi  (QVI)       : {chain.qvi}")
    click.echo(f"org  (LE/LOU)    : {chain.org}")
    click.echo(f"signer (ECR)     : {chain.signer}")
    click.echo(f"QVI credential   : {chain.qvi_said}")
    click.echo(f"LE  credential   : {chain.le_said}")
    click.echo(f"ECR credential   : {chain.ecr_said}")
    click.echo(f"CESR stream      : {out} ({len(stream)} bytes)")


@main.command("wrap")
@click.argument("docs", nargs=-1, type=click.Path(exists=True), required=True)
@click.option("--name", default="aav", help="keystore name under artifacts/keri")
def wrap(docs: tuple, name: str) -> None:
    """Phase 2, issue a Foreign Artifact Wrapper ACDC per component document."""
    with keystore.open_environment(name=name) as (hby, rgy):
        signer = hby.habByName("signer")
        if signer is None:
            raise click.ClickException(
                "no 'signer' AID found, run `aav trust-chain` first")
        wraps = wrapper_mod.issue_wrappers(hby, rgy, signer, list(docs))
        creders = [rgy.reger.creds.get(keys=(w.said,)) for w in wraps]
        stream = cesr.emit_chain(hby, rgy.reger, [signer.pre], creders)
        ensure_artifacts()
        out = ARTIFACTS_DIR / "wrapper.cesr"
        out.write_bytes(stream)
        # Copy each document into the bundle so artifacts/ is self-contained.
        for d in docs:
            shutil.copy(d, ARTIFACTS_DIR / Path(d).name)
        manifest.update(wrappers=wraps)

    click.echo(f"wrapped {len(wraps)} component document(s), issued by signer {wraps[0].issuer}:")
    for w in wraps:
        click.echo(f"  {w.filename:<40} {w.content_type:<12} xSAID={w.content_digest[:16]}… wrapper={w.said[:16]}…")
    click.echo(f"CESR stream      : {out} ({len(stream)} bytes)")


@main.command("dossier")
@click.option("--name", default="aav", help="keystore name under artifacts/keri")
@click.option("--ref", default="AAV-POC-001", help="local reference id")
@click.option("--reporting-period", default="2025", help="AAV reporting period")
def dossier(name: str, ref: str, reporting_period: str) -> None:
    """Phase 3, assemble the AAV dossier (cover sheet + edges) and emit the bundle."""
    man = manifest.load()
    if "chain" not in man or "wrappers" not in man:
        raise click.ClickException("run `aav trust-chain` and `aav wrap` first")
    chain, wraps = man["chain"], man["wrappers"]
    cover = coversheet.demo_cover_sheet([w["filename"] for w in wraps],
                                        reporting_period=reporting_period, ref=ref)

    with keystore.open_environment(name=name) as (hby, rgy):
        signer = hby.habByName("signer")
        if signer is None:
            raise click.ClickException("no 'signer' AID found, run `aav trust-chain` first")

        assigns = coversheet.assign_components([w["filename"] for w in wraps])
        doss = dossier_mod.assemble_dossier(
            hby, rgy, signer,
            artifacts=[(w["said"], w["schema"], name)
                       for w, (_, name) in zip(wraps, assigns)],
            authority_said=chain["ecr_said"], authority_schema=chain["ecr_schema"],
            cover=cover)

        # Single self-contained stream: all KELs + every registry/credential TEL +
        # all ACDCs (LE, ECR, every wrapper, dossier).
        saids = [chain["qvi_said"], chain["le_said"], chain["ecr_said"]] + [w["said"] for w in wraps] + [doss.said]
        creders = [rgy.reger.creds.get(keys=(s,)) for s in saids]
        pres = [chain["root"], chain["qvi"], chain["org"], chain["signer"]]
        stream = cesr.emit_chain(hby, rgy.reger, pres, creders)
        ensure_artifacts()
        out = ARTIFACTS_DIR / "dossier.cesr"
        out.write_bytes(stream)
        manifest.update(dossier=doss)

    click.echo(f"dossier ACDC     : {doss.said}  (issuee-less)")
    click.echo(f"  e.authority    : {doss.authority_said}  (ECR)")
    for name, said, w in zip(doss.artifact_names, doss.artifact_saids, wraps):
        click.echo(f"  e.{name}    : {said}  ({w['filename']})")
    click.echo(f"assembler (signer): {doss.issuer}")
    click.echo(f"LOU / LEI        : {cover['lou']} / {cover['LEI']}")
    click.echo(f"reporting period : {cover['reportingPeriod']}  (ref {cover['ref']})")
    click.echo(f"bundle           : {out} ({len(stream)} bytes) + {len(wraps)} documents")


@main.command("revoke")
@click.option("--name", default="aav", help="keystore name under artifacts/keri")
def revoke(name: str) -> None:
    """Phase 5 demo, revoke the ECR credential and re-emit the bundle.

    After this, `aav verify` FAILs at the revocation step.
    """
    man = manifest.load()
    if "chain" not in man or "dossier" not in man:
        raise click.ClickException("run the full pipeline first")
    chain, wraps, doss = man["chain"], man["wrappers"], man["dossier"]
    with keystore.open_environment(name=name) as (hby, rgy):
        org = hby.habByName("org")
        keystore.revoke_credential(hby, rgy, org, "org-reg", chain["ecr_said"])
        saids = [chain["qvi_said"], chain["le_said"], chain["ecr_said"]] + [w["said"] for w in wraps] + [doss["said"]]
        creders = [rgy.reger.creds.get(keys=(s,)) for s in saids]
        pres = [chain["root"], chain["qvi"], chain["org"], chain["signer"]]
        (ARTIFACTS_DIR / "dossier.cesr").write_bytes(cesr.emit_chain(hby, rgy.reger, pres, creders))
    click.echo(f"revoked ECR {chain['ecr_said']} and re-emitted dossier.cesr")


@main.command("verify")
@click.argument("stream", type=click.Path(exists=True), required=False)
@click.argument("docs_dir", type=click.Path(exists=True, file_okay=False), required=False)
@click.option("--root", default=None, help="trusted GLEIF-stub root AID (default: from manifest)")
@click.option("--reference-time", default=None,
              help="ISO-8601 instant to evaluate revocation/validity at (default: now)")
def verify(stream: str, docs_dir: str, root: str, reference_time: str) -> None:
    """Phase 4, replay STREAM, validate under the acceptance policy, re-hash documents.

    With no args, verifies the bundle in artifacts/ (dossier.cesr + the wrapped
    documents) against the governed schema set and the trust root in the manifest.
    Result is VALID / INVALID / INDETERMINATE.
    """
    man = manifest.load()
    stream = stream or str(ARTIFACTS_DIR / "dossier.cesr")
    docs_dir = docs_dir or str(ARTIFACTS_DIR)
    root = root or man.get("chain", {}).get("root")
    if not stream or not docs_dir or not root:
        raise click.ClickException("need a stream, a docs dir, and a trusted root "
                                   "(run the pipeline, or pass them explicitly)")

    policy = verify_mod.default_policy(root, reference_time=reference_time)
    stream_bytes = open(stream, "rb").read()
    report = verify_mod.verify_dossier(stream_bytes, docs_dir, policy=policy)
    click.echo(f"Verifying {stream}")
    click.echo(f"  trusted root(s): {', '.join(policy.roots)}")
    click.echo(f"  governed schemas: {len(policy.schemas)}")
    click.echo(f"  reference time : {policy.reference_time}")
    click.echo(f"  documents in   : {docs_dir}")
    click.echo(report.trace())
    if report.verdict != verify_mod.Verdict.VALID:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
