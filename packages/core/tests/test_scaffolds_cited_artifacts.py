"""The scaffolds for the risk register, instructions for use and human oversight record."""

from __future__ import annotations

from pathlib import Path

import pytest
from opencomplai_core.gap_probes import (
    SCAFFOLD_PLACEHOLDER,
    artifact_gap_status,
    corroboration_status,
    supporting_gap_status,
)
from opencomplai_core.models import GapStatus
from opencomplai_core.pack_scaffolds import list_scaffolds, write_scaffolds

PACKS = {
    "risk_register": (
        "DORA",
        "EIOPA_AI",
        "ETSI_EN_304_223",
        "ISO_IEC_27001",
        "ISO_IEC_42001",
        "NIST_AI_RMF",
        "SOC_2",
    ),
    "deployer_instructions": (
        "EIOPA_AI",
        "ETSI_EN_304_223",
        "ISO_IEC_42001",
        "NIST_AI_RMF",
    ),
    "human_oversight": (
        "EIOPA_AI",
        "ETSI_EN_304_223",
        "GDPR",
        "ISO_IEC_42001",
        "NIST_AI_RMF",
    ),
}
PROBES = {
    "risk_register": "risk_register",
    "deployer_instructions": "deployer_instructions",
    "human_oversight": "human_oversight_construct",
}
CASES = [(doc, key) for doc, keys in PACKS.items() for key in keys]


@pytest.mark.parametrize(("doc", "key"), CASES)
def test_the_pack_lists_the_document_with_its_probe(doc: str, key: str):
    entry = list_scaffolds(key)[doc]
    assert entry["probe"] == PROBES[doc]
    assert entry["shared"].startswith("ai_lifecycle/")


@pytest.mark.parametrize(("doc", "key"), CASES)
def test_an_unfilled_scaffold_never_makes_the_row_met(
    doc: str, key: str, tmp_path: Path
):
    ((path, state),) = write_scaffolds(key, [doc], tmp_path)
    assert state == "created"
    assert SCAFFOLD_PLACEHOLDER in Path(path).read_text(encoding="utf-8")
    ref = PROBES[doc]
    row = artifact_gap_status(ref, tmp_path)
    assert row.status == GapStatus.PARTIAL
    assert row.confidence == pytest.approx(0.35)
    assert "unfilled" in row.rationale
    corroboration = corroboration_status(ref, tmp_path)
    assert corroboration is not None
    assert corroboration[1] is False  # never evidences an attestation
    assert supporting_gap_status(ref, tmp_path) is None


@pytest.mark.parametrize("doc", sorted(PROBES))
def test_a_filled_file_is_not_refused_as_a_template(doc: str, tmp_path: Path):
    (path,) = [p for p, _ in write_scaffolds("NIST_AI_RMF", [doc], tmp_path)]
    text = Path(path).read_text(encoding="utf-8").replace(SCAFFOLD_PLACEHOLDER, "Done.")
    Path(path).write_text(text, encoding="utf-8")
    assert artifact_gap_status(PROBES[doc], tmp_path).status != GapStatus.MET
