"""Display labels for gap statuses that differ from the status enum.

Haytham, Option A (3 Dec 2026, pending legal review): "No Met in the beta" applies only to
UK_AGENTIC. A UK_FCA_AI_CONTROLS row that reaches Met by attestation (the attestation-only
rows, and a hybrid row lifted by an attestation) is labelled "Met (attested)" wherever a
person reads it. Display only: the status enum stays ``met`` in JSON, CSV, SARIF and JUnit,
and every other framework prints as before.
"""

from __future__ import annotations

from opencomplai_core.models import ArticleGapSource, ArticleGapStatus, GapStatus

#: Frameworks whose attested Met rows carry the "Met (attested)" label (beta).
MET_ATTESTED_FRAMEWORKS = frozenset({"UK_FCA_AI_CONTROLS"})
MET_ATTESTED_LABEL = "Met (attested)"


def is_met_attested(framework: str, row: ArticleGapStatus) -> bool:
    """True for a Met row of a labelled framework that an attestation decided."""
    return (
        framework in MET_ATTESTED_FRAMEWORKS
        and row.status is GapStatus.MET
        and row.source is ArticleGapSource.ATTESTATION
    )


def status_label(framework: str, row: ArticleGapStatus) -> str:
    """The human-facing status: "Met (attested)" or the enum value in capitals."""
    if is_met_attested(framework, row):
        return MET_ATTESTED_LABEL
    return row.status.value.upper()


__all__ = [
    "MET_ATTESTED_FRAMEWORKS",
    "MET_ATTESTED_LABEL",
    "is_met_attested",
    "status_label",
]
