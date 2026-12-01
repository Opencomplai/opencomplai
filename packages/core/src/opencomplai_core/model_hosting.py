"""Suggested ``models[].hosting`` values from scan findings.

A suggestion, never a verdict: it is read from the SDKs and local runtimes the
scan found, and it never replaces a value the manifest declares. A declared
value that differs is reported as a difference and kept. No rule reads the
result; it appears in ``opencomplai agents`` output only.

Heuristic limits: a vendor SDK can be pointed at a self-hosted server
(an OpenAI-compatible vLLM, say), and a local runtime can sit behind a private
cloud, so the text always asks a person to confirm.
"""

from __future__ import annotations

from typing import Any

from opencomplai_core.agent_inventory import AgentInventory
from opencomplai_core.agent_sources import _NON_SHIPPING, _same_provider
from opencomplai_core.models import CorroborationReport, SignalCategory

# Normalised package token (separators as "_", casefolded) -> suggested value.
_SUGGESTED = {
    # Vendor SDKs that call the vendor's public API by default.
    **dict.fromkeys(
        (
            "openai",
            "anthropic",
            "google_genai",
            "google_generativeai",
            "cohere",
            "mistralai",
            "groq",
            "together",
            "replicate",
            "fireworks_ai",
            "perplexityai",
            "ai21",
        ),
        "third_party_api",
    ),
    # Runtimes that load or serve the model on your own machine.
    **dict.fromkeys(
        (
            "ollama",
            "vllm",
            "llama_cpp_python",
            "transformers",
            "sentence_transformers",
        ),
        "self_hosted",
    ),
}
_CLOUD_HOSTS = ("azure", "bedrock", "vertex")
_CATEGORIES = (SignalCategory.AI_SDK, SignalCategory.ML_FRAMEWORK)


def _norm(text: str) -> str:
    return text.strip().casefold().replace("-", "_").replace(".", "_")


def detected_hosting(report: CorroborationReport) -> dict[str, str]:
    """Normalised token -> suggested hosting, for shipping-scope findings only."""
    labels = {e.evidence_id: e.token_label for e in report.evidence}
    found: dict[str, str] = {}
    for f in report.findings:
        if f.scope in _NON_SHIPPING or f.signal_category not in _CATEGORIES:
            continue
        for eid in f.evidence_ids:
            token = _norm((labels.get(eid) or "").split("@")[0])
            if token in _SUGGESTED:
                found[token] = _SUGGESTED[token]
    return found


def hosting_suggestions(
    inventory: AgentInventory, report: CorroborationReport
) -> list[dict[str, Any]]:
    """One row per declared model whose provider matches scan evidence.

    ``kind`` is ``hosting_suggested`` (nothing declared) or ``hosting_differs``
    (declared value differs; kept). No row when the evidence is absent or the
    model's provider matches tokens that suggest different values.
    """
    found = detected_hosting(report)
    rows: list[dict[str, Any]] = []
    for agent in inventory.agents:
        for m in agent.models:
            provider = _norm(m.provider)
            # A cloud host (Azure OpenAI, Bedrock, Vertex) may be a private
            # deployment or a shared API: the scan cannot tell, so no guess.
            if any(host in provider for host in _CLOUD_HOSTS):
                continue
            hits = {h for t, h in found.items() if _same_provider(t, provider)}
            if len(hits) != 1:
                continue
            (suggested,) = hits
            if m.hosting == suggested:
                continue
            rows.append(
                {
                    "kind": "hosting_suggested"
                    if m.hosting is None
                    else "hosting_differs",
                    "agent_id": agent.id,
                    "model": f"{m.provider}/{m.model}",
                    "declared": m.hosting,
                    "suggested": suggested,
                }
            )
    return rows


def describe(row: dict[str, Any]) -> str:
    """One line for a suggestion row (callers escape it with ``plain_text``)."""
    who = f"agent '{row['agent_id']}' model {row['model']}"
    if row["declared"] is None:
        return (
            f"{who}: no hosting declared; the scan suggests {row['suggested']}. "
            "A suggestion only: confirm it, then set models[].hosting."
        )
    return (
        f"{who}: declares hosting {row['declared']} (kept); the scan suggests "
        f"{row['suggested']}. A suggestion only: confirm which is right."
    )
