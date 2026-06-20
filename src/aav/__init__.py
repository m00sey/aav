"""AAV PoC, PDF signing via Verifiable Dossier (KERI/ACDC).

The pipeline gives a PDF a cryptographic identity (xSAID), commits that digest
into a KEL-anchored, witnessed ACDC chain (Foreign Artifact Wrapper -> Dossier),
and verifies it end-to-end against reconstructed KEL key state rather than a CA.

See CLAUDE.md for the full brief and phased build plan.
"""

__version__ = "0.1.0"
