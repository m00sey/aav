"""Phase 0, schema SAIDification is wired and deterministic."""

import json

from aav.schemas import DOSSIER_SCHEMA, WRAPPER_SCHEMA, saidify_file


def test_saidify_is_idempotent_and_sets_id():
    for path in (WRAPPER_SCHEMA, DOSSIER_SCHEMA):
        said1, _ = saidify_file(path)
        said2, _ = saidify_file(path)
        assert said1 == said2, "SAID must be stable across runs"
        assert json.loads(path.read_text())["$id"] == said1
        # KERI SAIDs are 44-char CESR-encoded Blake3-256 digests.
        assert len(said1) == 44


def test_wrapper_and_dossier_have_distinct_saids():
    wrapper_said, _ = saidify_file(WRAPPER_SCHEMA)
    dossier_said, _ = saidify_file(DOSSIER_SCHEMA)
    assert wrapper_said != dossier_said
