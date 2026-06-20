"""SAIDification of the local JSON Schemas.

Schema SAIDs are computed by injecting the canonical SAID of each schema into its
``$id`` field (keripy ``Schemer``). This is the Phase 0 build step the rest of the
pipeline depends on: wrapper/dossier ACDCs reference these schema SAIDs in their
``s`` field and in dossier edges' ``s`` fields.
"""

from __future__ import annotations

import json
from pathlib import Path

from keri.core.scheming import Schemer

from .paths import SCHEMAS_DIR

WRAPPER_SCHEMA = SCHEMAS_DIR / "foreign_artifact.json"
DOSSIER_SCHEMA = SCHEMAS_DIR / "dossier.json"
QVI_SCHEMA = SCHEMAS_DIR / "qualified_vlei_issuer.json"
LE_SCHEMA = SCHEMAS_DIR / "legal_entity.json"
ECR_SCHEMA = SCHEMAS_DIR / "engagement_context_role.json"

# All schemas the pipeline issues or verifies against, in dependency order.
ALL_SCHEMAS = (WRAPPER_SCHEMA, DOSSIER_SCHEMA, QVI_SCHEMA, LE_SCHEMA, ECR_SCHEMA)


def load_into(db) -> dict[str, str]:
    """Load every SAIDified schema into a keripy datastore's schema cache.

    Both the issuer and the independent verifier must resolve these local
    schemas by SAID (keripy ``CacheResolver`` reads from ``db.schema``).
    Returns a ``{filename: said}`` map. Assumes schemas are already SAIDified.
    """
    from keri.core.scheming import Schemer

    saids: dict[str, str] = {}
    for path in ALL_SCHEMAS:
        schemer = Schemer(raw=path.read_bytes())
        db.schema.pin(keys=(schemer.said,), val=schemer)
        saids[path.name] = schemer.said
    return saids


def saidify_file(path: Path) -> tuple[str, bytes]:
    """SAIDify the schema at ``path`` in place; return (said, raw bytes).

    Idempotent: re-running yields the same SAID for unchanged schema content.
    """
    sed = json.loads(path.read_text())
    schemer = Schemer(sed=sed)
    path.write_bytes(schemer.raw)
    return schemer.said, schemer.raw


def saidify_all() -> dict[str, str]:
    """SAIDify every schema in place; return ``{filename: said}``."""
    return {p.name: saidify_file(p)[0] for p in ALL_SCHEMAS}


def load_said(path: Path) -> str:
    """Return the SAID (``$id``) of an already-SAIDified schema file."""
    return json.loads(path.read_text())["$id"]
