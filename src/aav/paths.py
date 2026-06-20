"""Filesystem layout for the PoC.

All emitted KERI state (keystores, KELs, TELs, ACDCs, CESR streams) lands under
``artifacts/`` so a run is reproducible and ``artifacts/`` can be wiped clean
between runs. Nothing here touches the user's global ``~/.keri``.
"""

from __future__ import annotations

from pathlib import Path

# Repo root = two levels up from this file (src/aav/paths.py -> repo root).
REPO_ROOT = Path(__file__).resolve().parents[2]

SCHEMAS_DIR = REPO_ROOT / "schemas"
ARTIFACTS_DIR = REPO_ROOT / "artifacts"

# keripy keystore base; point Habery at this so state is self-contained.
KERI_BASE = ARTIFACTS_DIR / "keri"


def ensure_artifacts() -> Path:
    """Create the artifacts tree if absent and return its path."""
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    KERI_BASE.mkdir(parents=True, exist_ok=True)
    return ARTIFACTS_DIR
