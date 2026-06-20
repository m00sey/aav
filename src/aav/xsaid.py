"""Phase 2, externalized SAID (xSAID) over a file's bytes.

A PDF is an *opaque file artifact*: its xref table breaks if bytes are injected,
so the cryptographic identifier is computed over the raw bytes and carried
*externally* (in the wrapper ACDC's ``content_digest`` and, by convention, in the
filename) rather than embedded in the file. The value is a CESR-encoded
Blake3-256 digest, the same SAID alphabet used everywhere else in KERI, so it is
self-describing and re-derivable by anyone holding the bytes.
"""

from __future__ import annotations

from pathlib import Path

from keri.core import coring


def xsaid_of_bytes(raw: bytes) -> str:
    """Return the CESR-encoded Blake3-256 digest (qb64) of ``raw``."""
    return coring.Diger(ser=raw).qb64


def xsaid_of_file(path: str | Path) -> str:
    """Return the xSAID of the file at ``path`` (digest over its raw bytes)."""
    return xsaid_of_bytes(Path(path).read_bytes())
