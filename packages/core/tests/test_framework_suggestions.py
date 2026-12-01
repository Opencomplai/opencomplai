"""Suggestions read from the manifest: scope answers, prefill. Never applied."""

from __future__ import annotations

from datetime import date, timedelta

from opencomplai_core.agent_inventory import AgentInventory
from opencomplai_core.framework_suggestions import (
    prefill_suggestions,
    suggest_scope,
    suggestions,
)
from opencomplai_core.frameworks import (
    FRAMEWORKS,
    evaluate_targets,
    load_requirements_map,
)
from opencomplai_core.models import (
    Attestation,
    FrameworkInputs,
    FrameworkScope,
    SystemManifest,
)

ISO = "ISO_IEC_27090"
TRAINING_ROWS = {f"{ISO}:{c}" for c in ("6.4", "6.6", "7.6", "7.9", "B.6")}


def _inventory(*hosting: str | None) -> AgentInventory:
    return AgentInventory.model_validate(
        {
            "agents": [
                {
                    "id": f"a{i}",
                    "name": f"Agent {i}",
                    "models": [{"provider": "acme", "model": "m", "hosting": h}],
                }
                for i, h in enumerate(hosting)
            ]
        }
    )


def _manifest(**kw: object) -> SystemManifest:
    return SystemManifest(system_id="sys", intended_purpose="support bot", **kw)


def test_hosted_models_and_no_training_suggest_trains_models_false():
    found = suggest_scope(
        ISO, _manifest(agent_inventory=_inventory("third_party_api", "third_party_api"))
    )
    assert [(s.key, s.answer) for s in found] == [("trains_models", False)]
    assert set(found[0].would_take_out) == TRAINING_ROWS
    assert "not applied" in found[0].describe(ISO).lower()


def test_suggestion_is_never_applied():
    manifest = _manifest(agent_inventory=_inventory("third_party_api"))
    report = evaluate_targets(manifest, [ISO], commit_ref="HEAD")[ISO]
    assert report.excluded == {}
    assert TRAINING_ROWS <= {row.article for row in report.report.articles}


def test_no_suggestion_without_clear_evidence():
    for manifest in (
        _manifest(),
        _manifest(agent_inventory=_inventory(None)),
        _manifest(agent_inventory=_inventory("third_party_api", "self_hosted")),
        _manifest(
            agent_inventory=_inventory("third_party_api"),
            training_data_description="Fine-tuned on our tickets.",
        ),
    ):
        assert suggest_scope(ISO, manifest) == []
        assert suggestions(ISO, manifest) == {}


def test_an_answer_the_person_gave_wins():
    for answer in (True, False):
        manifest = _manifest(
            agent_inventory=_inventory("third_party_api"),
            framework_inputs={
                ISO: FrameworkInputs(scope=FrameworkScope(trains_models=answer))
            },
        )
        assert suggest_scope(ISO, manifest) == []


def test_an_attested_row_is_not_listed_as_taken_out():
    attestation = Attestation(
        statement="Held.", attested_by="ciso", attested_at="2026-11-02"
    )
    manifest = _manifest(
        agent_inventory=_inventory("third_party_api"),
        framework_inputs={ISO: FrameworkInputs(attested={f"{ISO}:7.9": attestation})},
    )
    (found,) = suggest_scope(ISO, manifest)
    assert f"{ISO}:7.9" not in found.would_take_out


def test_derived_and_unknown_frameworks_have_none():
    manifest = _manifest(agent_inventory=_inventory("third_party_api"))
    assert suggest_scope("NIST_AI_RMF", manifest) == []
    assert suggest_scope("NO_SUCH_PACK", manifest) == []


# --- prefill from a customer's ISO 27001 / SOC 2 attestations -----------------

TODAY = date(2026, 11, 30)


def _attestation(**kw: object) -> Attestation:
    return Attestation(
        statement="Operated all year.",
        attested_by="ciso@example.com",
        attested_at="2026-10-01",
        **kw,
    )


def _held(**by_pack: dict[str, Attestation]) -> dict[str, FrameworkInputs]:
    return {pack: FrameworkInputs(attested=a) for pack, a in by_pack.items()}


def _prefill(manifest: SystemManifest):
    return {p.row: p for p in prefill_suggestions(ISO, manifest, TODAY)}


def test_attested_iso_27001_and_soc2_controls_prefill_the_mapped_rows():
    rows = load_requirements_map(FRAMEWORKS[ISO].requirements)
    manifest = _manifest(
        framework_inputs=_held(
            ISO_IEC_27001={"ISO_IEC_27001:A.8.5": _attestation()},
            SOC_2={"SOC_2:CC6.1": _attestation()},
        )
    )
    found = _prefill(manifest)
    want = {
        rid
        for rid, row in rows.items()
        if "A.8.5" in row.get("iso_27001", []) or "CC6.1" in row.get("soc2", [])
    }
    assert want
    assert set(found) == want
    five_three = found[f"{ISO}:5.3"]
    assert [s["control"] for s in five_three.sources] == [
        "ISO_IEC_27001:A.8.5",
        "SOC_2:CC6.1",
    ]
    assert five_three.mapped == len(rows[f"{ISO}:5.3"]["iso_27001"]) + len(
        rows[f"{ISO}:5.3"]["soc2"]
    )
    text = five_three.describe(ISO)
    assert "prefill from ISO_IEC_27001:A.8.5, SOC_2:CC6.1" in text
    assert "Not applied" in text


def test_prefill_changes_no_status_and_makes_nothing_met():
    plain = _manifest()
    held = _manifest(
        framework_inputs=_held(
            ISO_IEC_27001={"ISO_IEC_27001:A.8.5": _attestation()},
            SOC_2={"SOC_2:CC6.1": _attestation()},
        )
    )
    before = evaluate_targets(plain, [ISO], commit_ref="HEAD")[ISO]
    after = evaluate_targets(held, [ISO], commit_ref="HEAD")[ISO]
    assert [r.model_dump() for r in after.report.articles] == [
        r.model_dump() for r in before.report.articles
    ]
    assert after.excluded == before.excluded
    assert all(row.status.value != "met" for row in after.report.articles)


def test_expired_attestation_does_not_prefill_and_last_day_counts():
    key = "ISO_IEC_27001:A.8.5"

    def held(valid_until: date) -> SystemManifest:
        return _manifest(
            framework_inputs=_held(
                ISO_IEC_27001={key: _attestation(valid_until=valid_until)}
            )
        )

    assert _prefill(held(TODAY - timedelta(days=1))) == {}
    assert _prefill(held(TODAY))


def test_a_row_with_its_own_attestation_or_exclusion_is_left_out():
    # A.8.27 is mapped by 5.1, 5.3 and more rows.
    inputs = _held(ISO_IEC_27001={"ISO_IEC_27001:A.8.27": _attestation()})
    assert {f"{ISO}:5.1", f"{ISO}:5.3"} <= set(
        _prefill(_manifest(framework_inputs=inputs))
    )
    inputs[ISO] = FrameworkInputs(
        attested={f"{ISO}:5.3": _attestation()},
        excluded={f"{ISO}:5.1": "Not our model."},
    )
    found = _prefill(_manifest(framework_inputs=inputs))
    assert f"{ISO}:5.3" not in found
    assert f"{ISO}:5.1" not in found
    assert found


def test_prefill_is_for_27090_only_and_needs_an_attestation():
    held = _manifest(
        framework_inputs=_held(
            ISO_IEC_27001={"ISO_IEC_27001:A.8.5": _attestation()},
        )
    )
    assert prefill_suggestions("ISO_IEC_42001", held, TODAY) == []
    assert prefill_suggestions("NO_SUCH_PACK", held, TODAY) == []
    assert prefill_suggestions(ISO, _manifest(), TODAY) == []
    assert suggestions(ISO, _manifest(), TODAY) == {}
    assert set(suggestions(ISO, held, TODAY)) == {"prefill"}
