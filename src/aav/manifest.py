"""Cross-command manifest (``artifacts/manifest.json``).

The CLI phases run as separate invocations against the persistent environment.
The manifest records the SAIDs each phase produces (chain AIDs/credentials, the
wrapper, later the dossier) so subsequent phases can assemble edges and the
verifier knows what to check, without re-deriving anything.
"""

from __future__ import annotations

import json
from dataclasses import asdict, is_dataclass

from .paths import ARTIFACTS_DIR, ensure_artifacts

MANIFEST = ARTIFACTS_DIR / "manifest.json"


def load() -> dict:
    return json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {}


def _conv(val):
    if is_dataclass(val):
        return asdict(val)
    if isinstance(val, (list, tuple)):
        return [_conv(v) for v in val]
    return val


def update(**entries) -> dict:
    """Merge ``entries`` into the manifest and write it. Dataclass values (and
    lists of them) are stored as plain dicts."""
    data = load()
    for key, val in entries.items():
        data[key] = _conv(val)
    ensure_artifacts()
    MANIFEST.write_text(json.dumps(data, indent=2))
    return data
