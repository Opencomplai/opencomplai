"""Smoke tests for the FLI compliance checker engine."""

from __future__ import annotations

from opencomplai_core.compliance_checker.catalog import (
    load_help_content,
    load_obligations,
    load_status_changes,
)
from opencomplai_core.compliance_checker.engine import CHECKER_VERSION, evaluate
from opencomplai_core.compliance_checker.models import CheckerSession, EntityType


def test_checker_version_constant():
    assert CHECKER_VERSION == "checker-2026-10-26"


def test_catalogs_load():
    obligations = load_obligations()
    status_changes = load_status_changes()
    help_content = load_help_content()
    assert "ai_literacy" in obligations
    assert "out_of_scope" in status_changes
    assert "ai_system_definition" in help_content


def test_not_ai_system_out_of_scope():
    result = evaluate(CheckerSession(answers={"gate_is_ai_system": False}))
    assert result.in_scope is False
    assert [item.id for item in result.status_changes] == ["out_of_scope"]
    assert result.obligations == []


def test_authorised_rep_only_obligation():
    result = evaluate(
        CheckerSession(
            answers={
                "gate_is_ai_system": True,
                "e1_entity_type": EntityType.AUTHORISED_REP.value,
            }
        )
    )
    assert result.in_scope is True
    assert [item.id for item in result.obligations] == ["authorised_representative"]
    assert result.status_changes == []


def test_provider_high_risk_gets_literacy_and_provider_obligations():
    result = evaluate(
        CheckerSession(
            answers={
                "gate_is_ai_system": True,
                "e1_entity_type": "provider",
                "hr2_annex_iii": True,
                "s1_in_scope": True,
            }
        )
    )
    obligation_ids = [item.id for item in result.obligations]
    assert "ai_literacy" in obligation_ids
    assert "provider_high_risk" in obligation_ids
    assert result.is_high_risk is True


def test_distributor_obligations_only_when_high_risk():
    low_risk = evaluate(
        CheckerSession(
            answers={
                "gate_is_ai_system": True,
                "e1_entity_type": "distributor",
                "s1_in_scope": True,
            }
        )
    )
    high_risk = evaluate(
        CheckerSession(
            answers={
                "gate_is_ai_system": True,
                "e1_entity_type": "distributor",
                "hr2_annex_iii": True,
                "s1_in_scope": True,
            }
        )
    )
    assert "distributor" not in [item.id for item in low_risk.obligations]
    assert "distributor" in [item.id for item in high_risk.obligations]


def test_become_provider_on_deployer_modification():
    result = evaluate(
        CheckerSession(
            answers={
                "gate_is_ai_system": True,
                "e1_entity_type": "deployer",
                "e2_modifications": True,
                "hr2_annex_iii": True,
                "s1_in_scope": True,
            }
        )
    )
    assert result.effective_entity == EntityType.PROVIDER
    assert "become_provider" in [item.id for item in result.status_changes]
    assert "provider_high_risk" in [item.id for item in result.obligations]


def test_deterministic_json_hash():
    session = CheckerSession(
        answers={
            "gate_is_ai_system": True,
            "e1_entity_type": "deployer",
            "hr2_annex_iii": True,
            "s1_in_scope": True,
            "s1_scope_region": "eu",
        }
    )
    first = evaluate(session)
    second = evaluate(session)
    assert first.model_dump_json() == second.model_dump_json()


def test_transparency_obligation_survives_high_risk():
    """H-09 regression: Art. 50 duties apply in addition to high-risk obligations."""
    result = evaluate(
        CheckerSession(
            answers={
                "gate_is_ai_system": True,
                "e1_entity_type": "provider",
                "hr2_annex_iii": True,
                "s1_in_scope": True,
                "r4_transparency": True,
            }
        )
    )
    assert result.is_high_risk is True
    assert "transparency" in [item.id for item in result.obligations]
    # transparency_only communicates "sole obligation tier" and must not fire
    # once high-risk obligations are also present.
    assert "transparency_only" not in [item.id for item in result.status_changes]


def test_transparency_only_status_still_gated_on_not_high_risk():
    result = evaluate(
        CheckerSession(
            answers={
                "gate_is_ai_system": True,
                "e1_entity_type": "provider",
                "s1_in_scope": True,
                "r4_transparency": True,
            }
        )
    )
    assert result.is_high_risk is False
    assert [item.id for item in result.obligations] == ["ai_literacy", "transparency"]
    assert "transparency_only" in [item.id for item in result.status_changes]


def test_annex_iii_profiling_overrides_art_6_3_exceptions():
    """H-10 golden case: profiling forces high-risk even if all four exceptions apply."""
    result = evaluate(
        CheckerSession(
            answers={
                "gate_is_ai_system": True,
                "e1_entity_type": "provider",
                "hr2_annex_iii": True,
                "hr7_profiling": True,
                "hr3_art_6_3": True,
                "hr4_narrow_task": True,
                "hr5_no_significant_risk": True,
                "hr6_accessory": True,
                "s1_in_scope": True,
            }
        )
    )
    assert result.is_high_risk is True


def test_annex_iii_exceptions_still_apply_without_profiling():
    """Negative case: without profiling, the Art. 6(3) exceptions still negate high-risk."""
    result = evaluate(
        CheckerSession(
            answers={
                "gate_is_ai_system": True,
                "e1_entity_type": "provider",
                "hr2_annex_iii": True,
                "hr7_profiling": False,
                "hr3_art_6_3": True,
                "hr4_narrow_task": True,
                "hr5_no_significant_risk": True,
                "hr6_accessory": True,
                "s1_in_scope": True,
            }
        )
    )
    assert result.is_high_risk is False


def test_profiling_override_requires_annex_iii():
    """Profiling alone (without Annex III applying) must not force high-risk."""
    result = evaluate(
        CheckerSession(
            answers={
                "gate_is_ai_system": True,
                "e1_entity_type": "provider",
                "hr2_annex_iii": False,
                "hr7_profiling": True,
                "s1_in_scope": True,
            }
        )
    )
    assert result.is_high_risk is False


def test_prohibited_short_circuits_other_obligations():
    result = evaluate(
        CheckerSession(
            answers={
                "gate_is_ai_system": True,
                "e1_entity_type": "provider",
                "hr2_annex_iii": True,
                "s1_in_scope": True,
                "r3_prohibited": True,
            }
        )
    )
    assert result.is_prohibited is True
    assert [item.id for item in result.obligations] == ["prohibited"]


def test_annex_i_alone_without_conformity_assessment_is_not_high_risk():
    """Art. 6(1) is conjunctive: a self-certified Annex I product (safety
    component present, but no required third-party conformity assessment) is
    not high-risk."""
    result = evaluate(
        CheckerSession(
            answers={
                "gate_is_ai_system": True,
                "e1_entity_type": "provider",
                "hr1_annex_i": True,
                "hr8_conformity_assessment": False,
                "s1_in_scope": True,
            }
        )
    )
    assert result.is_high_risk is False


def test_annex_i_with_conformity_assessment_is_high_risk():
    """Both Art. 6(1) prongs true (safety component + required third-party
    conformity assessment) triggers high-risk with no Art. 6(3) derogation
    available, since that derogation is Annex III-only."""
    result = evaluate(
        CheckerSession(
            answers={
                "gate_is_ai_system": True,
                "e1_entity_type": "provider",
                "hr1_annex_i": True,
                "hr8_conformity_assessment": True,
                "s1_in_scope": True,
            }
        )
    )
    assert result.is_high_risk is True


def test_art_6_3_exceptions_do_not_apply_to_annex_i_trigger():
    """The Art. 6(3)(a)-(d) exceptions are an Annex III derogation only; they
    must not excuse a high-risk Annex I trigger even when all four are set."""
    result = evaluate(
        CheckerSession(
            answers={
                "gate_is_ai_system": True,
                "e1_entity_type": "provider",
                "hr1_annex_i": True,
                "hr8_conformity_assessment": True,
                "hr3_art_6_3": True,
                "hr4_narrow_task": True,
                "hr5_no_significant_risk": True,
                "hr6_accessory": True,
                "s1_in_scope": True,
            }
        )
    )
    assert result.is_high_risk is True


def test_art_6_3_exceptions_still_apply_to_annex_iii_only_trigger():
    """Regression guard: the fix that scopes the Art. 6(3) derogation to
    Annex III must not also block it for a system with no Annex I trigger."""
    result = evaluate(
        CheckerSession(
            answers={
                "gate_is_ai_system": True,
                "e1_entity_type": "provider",
                "hr2_annex_iii": True,
                "hr3_art_6_3": True,
                "s1_in_scope": True,
            }
        )
    )
    assert result.is_high_risk is False


def _provider_derogation(**extra):
    answers = {
        "gate_is_ai_system": True,
        "e1_entity_type": "provider",
        "hr2_annex_iii": True,
        "s1_in_scope": True,
        **extra,
    }
    return evaluate(CheckerSession(answers=answers))


def test_provider_derogation_yields_registration_duty():
    for key in (
        "hr3_art_6_3",
        "hr4_narrow_task",
        "hr5_no_significant_risk",
        "hr6_accessory",
    ):
        result = _provider_derogation(**{key: True})
        assert result.is_high_risk is False, key
        assert "provider_art_6_4_registration" in [o.id for o in result.obligations]
        assert "hr:derogation_registration" in result.determination_path


def test_derogation_registration_not_for_deployer_or_profiling():
    deployer = evaluate(
        CheckerSession(
            answers={
                "gate_is_ai_system": True,
                "e1_entity_type": "deployer",
                "hr2_annex_iii": True,
                "hr3_art_6_3": True,
            }
        )
    )
    profiling = _provider_derogation(hr3_art_6_3=True, hr7_profiling=True)
    for result in (deployer, profiling):
        assert "provider_art_6_4_registration" not in [o.id for o in result.obligations]


def test_fria_requires_annex_iii():
    result = evaluate(
        CheckerSession(
            answers={
                "gate_is_ai_system": True,
                "e1_entity_type": "deployer",
                "hr1_annex_i": True,
                "hr8_conformity_assessment": True,
                "r5_fria": True,
            }
        )
    )
    assert result.is_high_risk is True
    assert "fria" not in [o.id for o in result.obligations]


# Consistency review 2026-10-26 (CF-01, CF-02, CF-04/06, CF-09, PC-07).


def _ids(**answers) -> list[str]:
    base = {"gate_is_ai_system": True, "s1_in_scope": True}
    result = evaluate(CheckerSession(answers={**base, **answers}))
    return [item.id for item in result.obligations]


def test_product_manufacturer_keeps_its_obligation_after_modification():
    ids = _ids(
        e1_entity_type="product_manufacturer",
        e3_product_integration="integrated",
        e2_modifications=True,
        hr1_annex_i=True,
        hr8_conformity_assessment=True,
    )
    assert ids == ["ai_literacy", "provider_high_risk", "product_manufacturer"]


def test_product_manufacturer_with_ai_built_in_gets_ai_literacy():
    ids = _ids(
        e1_entity_type="product_manufacturer", e3_product_integration="integrated"
    )
    assert ids == ["ai_literacy", "product_manufacturer"]


def test_deployer_gets_one_art_26_entry_and_only_when_high_risk():
    assert _ids(e1_entity_type="deployer") == ["ai_literacy"]
    high = _ids(e1_entity_type="deployer", hr2_annex_iii=True, hr7_profiling=True)
    assert high == ["ai_literacy", "deployer_high_risk"]


def test_transparency_items_split_by_paragraph_and_role():
    items = ["interaction", "synthetic_content", "emotion_biometric", "deepfake"]
    answers = {"r4_transparency": True, "r4_transparency_items": items}
    assert _ids(e1_entity_type="provider", **answers) == [
        "ai_literacy",
        "transparency_interaction",
        "transparency_synthetic",
    ]
    assert _ids(e1_entity_type="deployer", **answers) == [
        "ai_literacy",
        "transparency_emotion_biometric",
        "transparency_deepfake",
    ]
    assert _ids(e1_entity_type="distributor", **answers) == []


def test_obligation_basis_names_the_answers_behind_each_obligation():
    result = evaluate(
        CheckerSession(
            answers={
                "gate_is_ai_system": True,
                "e1_entity_type": "deployer",
                "e2_modifications": True,
                "hr2_annex_iii": True,
                "hr7_profiling": True,
                "s1_in_scope": True,
                "s1_gpai": True,
            }
        )
    )
    assert result.obligation_basis == {
        "ai_literacy": ["e1_entity_type", "e2_modifications"],
        "gpai_provider": ["s1_gpai"],
        "provider_high_risk": [
            "e1_entity_type",
            "e2_modifications",
            "hr2_annex_iii",
            "hr7_profiling",
        ],
    }


def _provider_modified(**extra):
    answers = {
        "gate_is_ai_system": True,
        "e1_entity_type": "provider",
        "e2_modifications": True,
        "s1_in_scope": True,
        **extra,
    }
    return evaluate(CheckerSession(answers=answers))


def test_handover_note_only_for_a_high_risk_system():
    """Art. 25(2) is about high-risk systems: no handover note otherwise."""
    high = _provider_modified(hr2_annex_iii=True, hr7_profiling=True)
    assert [s.id for s in high.status_changes] == ["handover", "high_risk"]
    low = _provider_modified()
    assert low.is_high_risk is False
    assert [s.id for s in low.status_changes] == []
    assert "e2:handover" in low.determination_path


def test_handover_note_names_the_original_provider_as_the_one_who_cooperates():
    body = load_status_changes()["handover"].body
    assert "you, as the original provider, must cooperate" in body
    assert "Article 25(2)" in body


def test_gpai_note_explains_chapter_v_next_to_a_lower_tier():
    body = load_status_changes()["gpai"].body
    assert "Chapter V" in body
    assert "covers the AI system only" in body


def test_catalogs_carry_no_em_or_en_dashes():
    for catalog in (load_obligations(), load_status_changes(), load_help_content()):
        assert not [c for c in str(catalog) if c in "\u2013\u2014"]
