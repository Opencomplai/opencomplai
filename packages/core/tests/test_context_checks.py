"""Context checks (`context_checks.py`) and how a `manifest` source corroborates."""

from __future__ import annotations

from pathlib import Path

import pytest
from opencomplai_core.context_checks import CONTEXT_CHECKS, RunInputs
from opencomplai_core.eval_engine import run_evals
from opencomplai_core.evaluators.seed_corpus import seed_sample_set
from opencomplai_core.frameworks import FRAMEWORKS, pack_requirements
from opencomplai_core.gap_report import build_gap_report
from opencomplai_core.manifest_sources import MANIFEST_SOURCE_REFS, manifest_gap_status
from opencomplai_core.models import (
    ArticleGapSource,
    ArticleGapStatus,
    Attestation,
    ConfidenceLabel,
    CorroborationReport,
    DiscrepancySeverity,
    EvalSampleSet,
    EvidenceItem,
    EvidenceKind,
    EvidenceScope,
    GapStatus,
    Reachability,
    SignalCategory,
    SystemManifest,
)
from opencomplai_core.oversight_evidence import OversightCoverage
from opencomplai_core.scanner.ai_endpoint_policy import label_provider
from opencomplai_core.scanner.extractors.config import CONFIG_PATTERNS

MET, PARTIAL, MISSING, UNVERIFIED = (
    GapStatus.MET,
    GapStatus.PARTIAL,
    GapStatus.MISSING,
    GapStatus.UNVERIFIED,
)

EVALUATION = (
    "We measured accuracy on the hold-out test set of 900 tickets.\n"
    "The result is 0.91 against a threshold of 0.85, recorded in March.\n"
)
MODEL_CARD = (
    "Intended use: rank support tickets for the service desk team.\n"
    "Limitations: weak on tickets shorter than five words.\n"
    "Evaluation: accuracy is measured on the hold-out set.\n"
)
REGISTER = (
    "| Vendor | Service | Criticality |\n"
    "| OpenAI | text generation service for ticket ranking | critical |\n"
)
PINS = "openai==1.2 --hash=sha256:" + "a" * 64 + "\n"


def _manifest(**fields) -> SystemManifest:
    return SystemManifest(system_id="sys", intended_purpose="ticket ranking", **fields)


def _write(root: Path, name: str, text: str) -> Path:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return root


def _evals(**fields):
    fields.setdefault("outputs", ["A helpful answer."])
    return run_evals(
        "sys", "HEAD", EvalSampleSet(eval_set_id="own", system_id="sys", **fields)
    )


def scan_report(*found: tuple) -> CorroborationReport:
    """(category, label) or (category, label, scope) per evidence item."""
    evidence = [
        EvidenceItem(
            evidence_id=f"ev_{i}",
            evidence_kind=EvidenceKind.IMPORT,
            category=category,
            token_hash=f"hash_{i}",
            token_label=label,
            locations=["src/app.py:1"],
            scope=scope[0] if scope else EvidenceScope.PROD,
            reachability=Reachability.UNKNOWN,
            detector_id="T",
            detector_version="1",
            redaction_level="hash_only",
            rationale_code="t",
            confidence=0.7,
        )
        for i, (category, label, *scope) in enumerate(found)
    ]
    return CorroborationReport(
        scan_id="scan",
        system_id="sys",
        commit_ref="HEAD",
        scanner_version="1",
        input_digest="d",
        config_hash="c",
        detector_versions={},
        declared_purpose="p",
        declared_categories=[],
        evidence=evidence,
        findings=[],
        detected_categories=[],
        discrepancies=[],
        score_breakdown={},
        severity=DiscrepancySeverity.NONE,
        feature_summary={},
        cache_summary={},
        skipped_paths=[],
        limits_hit=[],
        warnings=[],
        detector_errors=[],
        baseline_ref=None,
        evidence_hash="e",
        report_hash="r",
        generated_at="2026-01-01T00:00:00Z",
    )


SCAN_CHECKS = ("pin_coverage", "vendor_coverage")  # the checks that read the scan
SDK = SignalCategory.AI_SDK
ARTIFACT = SignalCategory.MODEL_ARTIFACT
CHAIN = SignalCategory.LLM_ORCHESTRATION
ENDPOINT = SignalCategory.INFERENCE_ENDPOINT


def _status(ref: str, manifest=None, **run) -> GapStatus | None:
    row = manifest_gap_status(ref, manifest or _manifest(), run=RunInputs(**run))
    return row.status if row is not None else None


def test_every_check_is_a_known_ref_and_silent_without_its_input(tmp_path):
    # A repo full of documents is not the input: each check starts from something else.
    for name, text in (
        ("docs/evaluation-report.md", EVALUATION),
        ("MODEL_CARD.md", MODEL_CARD),
        ("docs/vendor-register.md", REGISTER),
        ("models.lock", PINS),
    ):
        _write(tmp_path, name, text)
    for ref in CONTEXT_CHECKS:
        assert ref in MANIFEST_SOURCE_REFS
        assert _status(ref) is None, ref
        assert _status(ref, repo_root=tmp_path) is None, ref
        assert (
            _status(ref, repo_root=tmp_path, corroboration_report=scan_report()) is None
        )


# --- tevv_record ------------------------------------------------------------


def test_tevv_record(tmp_path):
    declared = _manifest(performance_metrics={"accuracy": 0.9})
    own = _evals()
    seed = run_evals("sys", "HEAD", seed_sample_set("sys", "HEAD"))
    nothing_ran = _evals(outputs=[])
    probe = {"threshold_overrides": {"use_bundled_bias_probe": 1.0}}
    probe_only = _evals(outputs=[], **probe)
    assert probe_only.evaluators_skipped == nothing_ran.evaluators_skipped - 1
    full = _write(tmp_path / "full", "docs/evaluation-report.md", EVALUATION)
    empty = tmp_path / "empty"
    empty.mkdir()

    def status(manifest, report, root):
        return _status("tevv_record", manifest, eval_report=report, repo_root=root)

    assert status(declared, own, full) is MET
    # An incomplete record says nothing: it never lowers a row.
    assert status(declared, seed, full) is None
    assert status(declared, nothing_ran, full) is None
    assert status(declared, probe_only, full) is None  # our data, not the user's
    assert status(declared, _evals(**probe), full) is MET  # own outputs ran too
    assert status(_manifest(), own, full) is None  # no metric declared
    other = _manifest(performance_metrics={"accuracy": 0.9, "recall_at_5": 0.4})
    assert status(other, own, full) is None
    assert status(declared, own, empty) is None
    assert status(declared, own, None) is None
    # The report an earlier run wrote is not the evaluation document.
    written = f'{{"threshold_policy_hash": "sha256:1"}}\n{EVALUATION}'
    own_output = _write(tmp_path / "own", "docs/evaluation-report.md", written)
    assert status(declared, own, own_output) is None


def test_an_old_style_sample_set_leaves_measure_2_1_alone(tmp_path):
    # As the pack wires it: attested or not, only a complete record changes the row.
    source = {"kind": "manifest", "ref": "tevv_record", "role": "corroborating"}
    sources = pack_requirements(FRAMEWORKS["NIST_AI_RMF"])["NIST_AI_RMF:MEASURE 2.1"]
    assert source in sources["sources"]
    for report in (_evals(), _evals(outputs=[]), _evals(outputs=[], prompts=["hi"])):
        for rows in ({}, {"attestations": ATTESTED}, {"crosswalk": UNVERIFIED}):
            run = {**rows, "eval_report": report, "repo_root": tmp_path}
            assert _row(source, **run) == _row(**run)
    _write(tmp_path, "docs/evaluation-report.md", EVALUATION)
    full = {
        "manifest": _manifest(performance_metrics={"accuracy": 0.9}),
        "eval_report": _evals(),
        "repo_root": tmp_path,
    }
    assert _row(source, attestations=ATTESTED, **full).corroborated is True
    # Partial could fail a gate for a repo that had all three parts already.
    undecided = _row(source, crosswalk=UNVERIFIED, **full)
    assert undecided.status is UNVERIFIED
    assert "it names every declared metric" in undecided.rationale


# --- manifest declarations --------------------------------------------------


@pytest.mark.parametrize(
    ("text", "metrics", "expected"),
    [
        ("F1 score and recall-at-5 fit a ranking task.", ["f1_score"], PARTIAL),
        ("F1 score fits.", ["f1_score", "recall_at_5"], UNVERIFIED),
        ("F1 score fits.", [], UNVERIFIED),
        ("The F12 scorecard fits.", ["f1"], UNVERIFIED),
        ("   ", ["f1"], None),
    ],
)
def test_metrics_rationale(text, metrics, expected):
    manifest = _manifest(
        metrics_appropriateness_rationale=text,
        performance_metrics=dict.fromkeys(metrics, 0.5),
    )
    assert _status("metrics_rationale", manifest) is expected


def test_limits_documented(tmp_path):
    declared = _manifest(known_limitations=["Weak on short tickets."])
    assert _status("limits_documented", declared, repo_root=tmp_path) is PARTIAL
    _write(tmp_path, "MODEL_CARD.md", "# Model card\n")  # no content
    assert _status("limits_documented", declared, repo_root=tmp_path) is PARTIAL
    _write(tmp_path, "MODEL_CARD.md", MODEL_CARD)
    assert _status("limits_documented", declared, repo_root=tmp_path) is MET
    blank = _manifest(known_limitations=[" "])
    assert _status("limits_documented", blank, repo_root=tmp_path) is None


@pytest.mark.parametrize(
    ("can", "escalation", "expected"),
    [
        ([True], "Page the on-call lead.", PARTIAL),
        ([True, None], "Page the on-call lead.", PARTIAL),
        ([True], None, UNVERIFIED),
        # Left out is unknown, and a "no" for every role fails no gate either.
        ([None], "Page the on-call lead.", UNVERIFIED),
        ([None, False], "Page the on-call lead.", UNVERIFIED),
        ([False], "Page the on-call lead.", UNVERIFIED),
        ([False, False], None, UNVERIFIED),
    ],
)
def test_deactivation_path(can, escalation, expected):
    roles = [
        {"role": f"Lead {i}", **({} if c is None else {"can_intervene": c})}
        for i, c in enumerate(can)
    ]
    block = {"roles": roles, "escalation": escalation}
    assert _status("deactivation_path", _manifest(human_oversight=block)) is expected


# --- coverage of scan evidence ----------------------------------------------

COVERAGE = [
    ("vendor_coverage", "docs/vendor-register.md", REGISTER),
    ("pin_coverage", "models.lock", PINS),
]


@pytest.mark.parametrize(("ref", "name", "text"), COVERAGE)
def test_coverage(tmp_path, ref, name, text):
    def status(*found, root=tmp_path):
        return _status(ref, repo_root=root, corroboration_report=scan_report(*found))

    assert status((SDK, "openai")) is UNVERIFIED
    _write(tmp_path, name, text)
    assert status((SDK, "openai")) is MET
    assert status((SDK, "openai@ai_sdk"), (SDK, "openai")) is MET
    assert status((SDK, "openai"), (SDK, "cohere")) is UNVERIFIED
    assert status((SDK, "openai"), root=None) is None
    for hidden in ("", "hash_0", "sha256:abc"):
        assert status((SDK, hidden)) is UNVERIFIED


@pytest.mark.parametrize("scope", list(EvidenceScope))
def test_only_code_that_ships_counts(tmp_path, scope):
    status = _status(
        "vendor_coverage",
        repo_root=tmp_path,
        corroboration_report=scan_report((SDK, "openai", scope)),
    )
    counted = scope in (EvidenceScope.PROD, EvidenceScope.UNKNOWN)
    assert status is (UNVERIFIED if counted else None)


def test_the_categories_each_check_counts(tmp_path):
    report = scan_report((CHAIN, "langchain"))
    run = {"repo_root": tmp_path, "corroboration_report": report}
    assert _status("vendor_coverage", **run) is UNVERIFIED
    assert _status("pin_coverage", **run) is None


def _vendor(root: Path, *found: tuple):
    run = RunInputs(repo_root=root, corroboration_report=scan_report(*found))
    return manifest_gap_status("vendor_coverage", _manifest(), run=run)


def test_a_model_file_names_no_component(tmp_path):
    # The label is a file extension: it cannot say that the file is the team's own.
    _write(tmp_path, "models.lock", "ranker.pt sha256: " + "a" * 64 + "\n")
    for label in ("pt", "onnx", ""):
        run = {"corroboration_report": scan_report((ARTIFACT, label))}
        for ref in SCAN_CHECKS:
            assert _status(ref, repo_root=tmp_path, **run) is None


@pytest.mark.parametrize(
    "found",
    [
        [(ENDPOINT, "openai_api_key")],
        [(ENDPOINT, "api.openai.com")],
        [
            (SDK, "openai"),
            (ENDPOINT, "api.openai.com"),
            (ENDPOINT, "openai_api_key"),
        ],
    ],
)
def test_an_endpoint_counts_as_its_provider(tmp_path, found):
    row = _vendor(tmp_path, *found)
    assert row.status is UNVERIFIED
    assert "found 1 third-party component(s)" in row.rationale
    assert "Not named: openai." in row.rationale
    _write(tmp_path, "docs/vendor-register.md", REGISTER)
    assert _vendor(tmp_path, *found).status is MET


@pytest.mark.parametrize(
    "label",
    ["bedrock", ".openai.azure.com", "localhost:11434", "gemini-2", "generatecontent"],
)
def test_an_endpoint_with_no_known_provider_is_no_candidate(tmp_path, label):
    assert _vendor(tmp_path, (ENDPOINT, label)) is None


def test_an_azure_key_is_not_an_openai_key(tmp_path):
    azure, openai = (ENDPOINT, "azure_openai_api_key"), (ENDPOINT, "openai_api_key")
    assert _vendor(tmp_path, azure, openai) is None  # both read from one line
    assert _vendor(tmp_path, openai).status is UNVERIFIED


@pytest.mark.parametrize(
    ("label", "vendor"),
    [
        ("mistralai", "Mistral"),
        ("mistralai", "Mistral AI"),
        ("google-genai", "Google"),
        ("huggingface_hub", "Hugging Face"),
        ("langchain", "LangChain"),
    ],
)
def test_a_register_may_name_the_provider_of_a_package(tmp_path, label, vendor):
    _write(tmp_path, "docs/vendor-register.md", REGISTER.replace("OpenAI", vendor))
    assert _vendor(tmp_path, (SDK, label)).status is MET
    assert _vendor(tmp_path, (SDK, "cohere")).status is UNVERIFIED


def test_every_credential_the_scan_reads_has_a_provider_or_is_a_cloud_one():
    samples = {
        pattern.pattern.split("|")[0]
        .replace("(?:API_)?", "")
        .replace("(?:_?LABS)?", "")
        .replace("(?:HUB)?_API_(?:KEY", "_API_KEY")
        .lower()
        for pattern, kind in CONFIG_PATTERNS
        if kind == "config_key"
    }
    assert {s for s in samples if label_provider(s) is None} == {
        "azure_openai_api_key",
        "azure_openai_endpoint",
        "bedrock",
        "vertex_ai",
        "watsonx_api_key",
    }


def test_a_file_without_the_markers_is_not_evidence(tmp_path):
    _write(tmp_path, "models.lock", "openai 1.2\n")  # no hash
    _write(tmp_path, "docs/vendor-register.md", "OpenAI\n")  # no register content
    run = {
        "repo_root": tmp_path,
        "corroboration_report": scan_report((SDK, "openai")),
    }
    assert _status("vendor_coverage", **run) is UNVERIFIED
    assert _status("pin_coverage", **run) is UNVERIFIED


def test_every_matching_file_is_read(tmp_path):
    # More files than the five paths an artifact probe keeps.
    for i in range(7):
        _write(tmp_path, f"a{i}/models.lock", f"part{i} sha256: {'b' * 64}\n")
    _write(tmp_path, "z/models.lock", PINS)
    run = {"corroboration_report": scan_report((SDK, "openai"))}
    assert _status("pin_coverage", repo_root=tmp_path, **run) is MET


# --- composition ------------------------------------------------------------

RID = "FW:1"
ATTESTED = {
    RID: Attestation(
        statement="Reviewed each quarter.", attested_by="Lead", attested_at="2026-01-01"
    )
}


def _row(*extra, crosswalk=None, attestations=None, **kwargs) -> ArticleGapStatus:
    sources = [{"kind": "crosswalk", "ref": RID}, {"kind": "attestation", "ref": RID}]
    rows = None
    if crosswalk is not None:
        rows = {
            RID: ArticleGapStatus(
                article=RID,
                status=crosswalk,
                source=ArticleGapSource.CROSSWALK,
                evidence_ref="Art. 1",
            )
        }
    return build_gap_report(
        "sys",
        "HEAD",
        requirements={RID: {"sources": [*sources, *extra]}},
        crosswalk=rows,
        attestations=attestations,
        manifest=kwargs.pop("manifest", _manifest()),
        **kwargs,
    ).articles[0]


@pytest.mark.parametrize("role", [{}, {"role": "corroborating"}])
def test_a_declaration_leaves_every_row_where_it_is(role):
    # The manifest may have held these fields for years, and a gate fails on Partial.
    manifest = _manifest(
        known_limitations=["Weak on short tickets."],
        human_oversight={
            "roles": [{"role": "Lead", "can_intervene": True}],
            "escalation": "Page the on-call lead.",
        },
    )
    for ref in (
        "limits_documented",
        "deactivation_path",
        "human_oversight_declaration",
    ):
        assert _status(ref, manifest) is PARTIAL
        source = {"kind": "manifest", "ref": ref, **role}
        for status in GapStatus:
            row = _row(source, crosswalk=status, manifest=manifest)
            assert row.status is status
            assert ("declared" in row.rationale) is (status in (MET, UNVERIFIED))
        attested = _row(source, attestations=ATTESTED, manifest=manifest)
        assert (attested.status, attested.corroborated) == (MET, None)


def test_a_manifest_where_nobody_can_intervene_says_so_and_fails_nothing():
    block = {"roles": [{"role": "Lead", "can_intervene": False}]}
    manifest = _manifest(human_oversight=block)
    source = {"kind": "manifest", "ref": "deactivation_path"}
    for status in GapStatus:
        row = _row(source, crosswalk=status, manifest=manifest)
        assert row.status is (UNVERIFIED if status is MET else status)
        if status in (MET, UNVERIFIED):
            assert "every role is declared as not able to intervene" in row.rationale


CORROBORATES = {"kind": "manifest", "ref": "pin_coverage", "role": "corroborating"}


@pytest.mark.parametrize("ref", sorted(SCAN_CHECKS))
@pytest.mark.parametrize("role", [{}, {"role": "corroborating"}])
@pytest.mark.parametrize("named", [True, False])
def test_the_scan_alone_never_makes_a_row_partial_or_missing(
    tmp_path, ref, role, named
):
    # A gate can fail on Partial and Missing, and the repo may not have changed.
    if named:
        _write(tmp_path, "models.lock", PINS)
        _write(tmp_path, "docs/vendor-register.md", REGISTER)
    source = {"kind": "manifest", "ref": ref, **role}
    run = {
        "repo_root": tmp_path,
        "corroboration_report": scan_report((SDK, "openai")),
    }
    kept = MET if named else UNVERIFIED
    assert _row(source, **run).status is UNVERIFIED
    assert _row(source, attestations=ATTESTED, **run).status is kept
    for status in GapStatus:
        row = _row(source, crosswalk=status, **run)
        assert row.status is (kept if status is MET else status)
        if status in (MET, UNVERIFIED):  # the row says what the check found
            assert (f"({ref})" if row.status is MET else "The scan found 1") in (
                row.rationale
            )
        if not named and status is UNVERIFIED:
            assert "Not named: openai." in row.rationale
            assert row.evidence_ref == "Art. 1"


def test_a_corroborating_check_never_makes_a_row_met_by_itself(tmp_path):
    _write(tmp_path, "models.lock", PINS)
    run = {
        "repo_root": tmp_path,
        "corroboration_report": scan_report((SDK, "openai")),
    }
    row = _row(CORROBORATES, **run)
    assert row.status is UNVERIFIED
    assert row.confidence_label is ConfidenceLabel.NOT_ASSESSED
    assert _row(CORROBORATES, crosswalk=UNVERIFIED, **run).status is UNVERIFIED
    assert _row(CORROBORATES, crosswalk=MISSING, **run).status is MISSING
    # It does not lower a row that something else made Met, either.
    assert _row(CORROBORATES, crosswalk=MET, **run).status is MET
    attested = _row(CORROBORATES, attestations=ATTESTED, **run)
    assert attested.status is MET
    assert attested.corroborated is True
    assert "models.lock (pin_coverage)" in attested.rationale


def test_an_unmet_scan_check_holds_an_attested_row_at_unverified(tmp_path):
    run = {
        "repo_root": tmp_path,
        "corroboration_report": scan_report((SDK, "openai")),
    }
    attested = _row(CORROBORATES, attestations=ATTESTED, **run)
    assert attested.status is UNVERIFIED
    assert attested.corroborated is False
    assert attested.rationale.startswith("Reviewed each quarter.")


def test_a_check_with_nothing_to_read_changes_nothing(tmp_path):
    for attestations in (None, ATTESTED):
        for manifest in (None, _manifest()):
            kwargs = {"attestations": attestations, "repo_root": tmp_path}
            assert _row(CORROBORATES, manifest=manifest, **kwargs) == _row(
                manifest=manifest, **kwargs
            )


def test_validity_needs_the_limits_documented(tmp_path):
    sources = (
        {"kind": "evaluator", "ref": "EVAL_VALIDITY_V1"},
        {
            "kind": "manifest",
            "ref": "limits_documented",
            "role": "corroborating",
            "required": True,
        },
    )
    _write(tmp_path, "MODEL_CARD.md", MODEL_CARD)
    valid = _evals(
        predictions=[0.9] * 30,
        labels=[1.0] * 30,
        threshold_overrides={"validity_min": 0.8, "positive_cut_off": 0.5},
    )
    declared = _manifest(known_limitations=["Weak on short tickets."])

    def status(manifest, report, **kwargs):
        return _row(
            *sources, crosswalk=MET, manifest=manifest, eval_report=report, **kwargs
        ).status

    assert status(declared, valid, repo_root=tmp_path) is MET
    assert status(declared, valid) is UNVERIFIED
    assert status(_manifest(), valid, repo_root=tmp_path) is UNVERIFIED
    assert status(None, valid, repo_root=tmp_path) is UNVERIFIED
    # Neither input given: the row reads as before.
    assert status(_manifest(), _evals(), repo_root=tmp_path) is MET


def _met_run(ref: str, root: Path) -> dict:
    """The inputs that make the check `ref` read Met when it can."""
    _write(root, "MODEL_CARD.md", MODEL_CARD)
    _write(root, "docs/evaluation-report.md", EVALUATION)
    _write(root, "docs/vendor-register.md", REGISTER)
    _write(root, "models.lock", PINS)
    manifest = _manifest(
        performance_metrics={"accuracy": 0.9},
        metrics_appropriateness_rationale="Accuracy fits.",
        known_limitations=["Weak on short tickets."],
        human_oversight={
            "roles": [{"role": "Lead", "can_intervene": True}],
            "escalation": "Page the on-call lead.",
        },
    )
    run = {
        "eval_report": _evals(),
        "corroboration_report": scan_report((SDK, "openai")),
        "repo_root": root,
    }
    met = ref not in ("metrics_rationale", "deactivation_path")
    assert _status(ref, manifest, **run) is (MET if met else PARTIAL)
    return {"manifest": manifest, **run}


@pytest.mark.parametrize("role", [{}, {"role": "corroborating"}])
@pytest.mark.parametrize("ref", CONTEXT_CHECKS)
def test_no_check_lifts_an_unverified_or_missing_row_to_met(tmp_path, ref, role):
    run = _met_run(ref, tmp_path)
    source = {"kind": "manifest", "ref": ref, **role}
    assert _row(source, crosswalk=UNVERIFIED, **run).status is not MET
    assert _row(source, **run).status is not MET  # unattested
    assert _row(source, crosswalk=MISSING, **run).status is MISSING
    artifact = {"kind": "artifact", "ref": "serious_incident_log"}  # not in the repo
    row = _row(source, artifact, crosswalk=MET, **run)
    assert (row.status, row.source) == (MISSING, ArticleGapSource.ARTIFACT)


def test_review_records_do_not_lift_map_3_5(tmp_path):
    # Complete human review records make the Art. 14 declaration read Met.
    rid = "NIST_AI_RMF:MAP 3.5"
    records = OversightCoverage(gated_actions=2, reviewed=2, records=2, invalid=())
    assert records.complete
    run = _met_run("deactivation_path", tmp_path)
    requirements = {rid: pack_requirements(FRAMEWORKS["NIST_AI_RMF"])[rid]}

    def status(crosswalk, **kwargs):
        rows = {
            rid: ArticleGapStatus(
                article=rid,
                status=crosswalk,
                source=ArticleGapSource.CROSSWALK,
                evidence_ref="Art. 14",
            )
        }
        return (
            build_gap_report(
                "sys",
                "HEAD",
                requirements=requirements,
                crosswalk=rows,
                oversight_evidence=records,
                **{**run, **kwargs},
            )
            .articles[0]
            .status
        )

    assert status(MET) is MISSING  # no oversight construct in the repo
    assert status(UNVERIFIED, repo_root=None) is UNVERIFIED
    assert status(MISSING) is MISSING


def test_an_undecided_declaration_does_not_hide_a_missing_artifact(tmp_path):
    block = {"roles": [{"role": "Lead", "can_intervene": True}]}
    row = _row(
        {"kind": "artifact", "ref": "human_oversight_construct"},
        {"kind": "manifest", "ref": "deactivation_path"},
        manifest=_manifest(human_oversight=block),
        repo_root=tmp_path,
    )
    assert row.status is MISSING
