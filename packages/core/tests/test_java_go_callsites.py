"""
Java and Go call-site extraction.

Call sites are read like the Python extractor reads them (every call, by its last
name segment), but only from a file that holds an SDK import, so a first-party
``creditScore()`` with no AI library near it adds nothing.
"""

from __future__ import annotations

import time
from pathlib import Path

import pytest
from opencomplai_core.models import EvidenceKind, EvidenceScope
from opencomplai_core.scan_engine import run_scan
from opencomplai_core.scanner.ai_usage_gate import is_ai_usage_callsite
from opencomplai_core.scanner.extractors.java_go import (
    parse_go_calls,
    parse_java_calls,
)
from opencomplai_core.scanner.feature_types import CallsiteRef
from opencomplai_core.scanner.file_ai_context import FileAiContext


def java(source: str) -> list[tuple[str, int]]:
    return [
        (c.name, int(c.location.rpartition(":")[2]))
        for c in parse_java_calls(source, "App.java", EvidenceScope.PROD)
    ]


def go(source: str) -> list[tuple[str, int]]:
    return [
        (c.name, int(c.location.rpartition(":")[2]))
        for c in parse_go_calls(source, "main.go", EvidenceScope.PROD)
    ]


def test_java_method_chain_and_constructor_calls_with_line_numbers():
    source = (
        "class App {\n"
        "  void run() {\n"
        "    var c = new CreditModel(path);\n"
        "    double p = c.predict(applicant);\n"
        "    Decision d = scorer\n"
        "        .assessCreditRisk(p)\n"
        "        .toDecision();\n"
        "  }\n"
        "}\n"
    )

    assert java(source) == [
        ("CreditModel", 3),
        ("predict", 4),
        ("assessCreditRisk", 6),
        ("toDecision", 7),
    ]


def test_java_declarations_keywords_and_annotations_are_not_calls():
    source = (
        "public class A {\n"
        "  A(int x) {}\n"
        '  @GetMapping("/x")\n'
        "  public double creditScore(Applicant a) throws Exception {\n"
        "    if (a != null) { return helper(a); }\n"
        "    while (more()) { synchronized (lock) { } }\n"
        "  }\n"
        "  List<Foo> others(int q) { return null; }\n"
        "  int[] sizes() { return null; }\n"
        "}\n"
    )

    # `A(int x)` has no modifier, so it reads as a call; that noise is accepted.
    assert java(source) == [("A", 2), ("helper", 5), ("more", 6)]


def test_java_comments_strings_and_text_blocks_are_not_code():
    source = (
        "// predict(1)\n"
        "/* score(2)\n"
        "   still a comment predict(3) */\n"
        'String s = "predict(4)";\n'
        'String t = """\n'
        "  predict(5)\n"
        '  """;\n'
        "char c = '(';\n"
        "real(6);\n"
    )

    assert java(source) == [("real", 9)]


def test_go_function_method_and_package_calls_with_line_numbers():
    source = (
        "package main\n"
        "\n"
        "func main() {\n"
        '\tclient := openai.NewClient("k")\n'
        "\tresp, _ := client.CreateChatCompletion(ctx, req)\n"
        "\tdefer cleanup()\n"
        "\tgo watch()\n"
        "\t_ = scoring.CreditScore(resp)\n"
        "}\n"
    )

    assert go(source) == [
        ("NewClient", 4),
        ("CreateChatCompletion", 5),
        ("cleanup", 6),
        ("watch", 7),
        ("CreditScore", 8),
    ]


def test_go_declarations_keywords_and_raw_strings_are_not_calls():
    source = (
        "package main\n"
        "import (\n"
        '\t"fmt"\n'
        ")\n"
        "type Svc struct{}\n"
        "func (s *Svc) Score(a int) int {\n"
        "\tif (a > 1) { return compute(a) }\n"
        "\tfmt.Println(`raw(1)`)\n"
        "\treturn 0\n"
        "}\n"
        "func helper() {}\n"
    )

    assert go(source) == [("compute", 7), ("Println", 8)]


def test_unterminated_openers_stay_fast():
    # A run of openers with no closer must not make the blanking pass quadratic.
    for opener in ("/*", '"""', "`", '"', "'"):
        started = time.monotonic()
        java(opener * 50_000 + "\nfoo(1);\n")
        go(opener * 50_000 + "\nfoo(1)\n")
        assert time.monotonic() - started < 5, opener


JAVA_SCORER = (
    "import ai.onnxruntime.OrtSession;\n\n"
    "public class Scorer {\n"
    "  boolean decide(float[] f) throws Exception {\n"
    "    double s = scorer.creditScore(f);\n"
    "    return s > 0.5;\n"
    "  }\n"
    "}\n"
)
GO_SCORER = (
    "package main\n\n"
    "import (\n"
    '\tort "github.com/yalue/onnxruntime_go"\n'
    ")\n\n"
    "func main() {\n"
    "\ts := ort.NewSession()\n"
    "\t_ = scoring.CreditScore(s)\n"
    "}\n"
)


def _intent_areas(tmp_path: Path, rel: str, text: str) -> set[tuple[str, int | None]]:
    """(call name, Annex III area) for every call-site finding of the intent scan."""
    path = tmp_path / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    report = run_scan(
        "fixture-sys",
        "HEAD",
        tmp_path,
        "consumer credit scoring",
        ai_intent=True,
        ai_model="codebert-onnx",
    )
    return {
        (e.token_label, e.intent_annotation.annex_iii_area)
        for e in report.evidence
        if e.detector_id == "DET_INTENT_V1"
        and e.locations[0].startswith(f"{rel}:")
        and e.intent_annotation is not None
        and e.evidence_kind is EvidenceKind.CALLSITE
    }


def test_java_call_into_a_credit_scoring_name_is_an_area_5_call_site(tmp_path: Path):
    pytest.importorskip("opencomplai_ai")

    found = _intent_areas(tmp_path, "src/Scorer.java", JAVA_SCORER)

    assert ("creditScore", 5) in found


def test_go_call_into_a_credit_scoring_name_is_an_area_5_call_site(tmp_path: Path):
    pytest.importorskip("opencomplai_ai")

    found = _intent_areas(tmp_path, "main.go", GO_SCORER)

    assert ("CreditScore", 5) in found


def test_a_java_file_without_an_sdk_import_has_no_call_site(tmp_path: Path):
    pytest.importorskip("opencomplai_ai")
    text = JAVA_SCORER.replace(
        "import ai.onnxruntime.OrtSession;", "import java.util.List;"
    )

    assert _intent_areas(tmp_path, "src/Scorer.java", text) == set()


@pytest.mark.parametrize(
    ("name", "reaches_gate"),
    [("creditScore", True), ("loanDecision", True), ("toString", False)],
)
def test_gate_splits_a_camel_case_java_name_like_a_snake_case_one(
    name: str, reaches_gate: bool
):
    pytest.importorskip("opencomplai_ai")
    ref = CallsiteRef(name=name, location="Scorer.java:5", scope=EvidenceScope.PROD)
    ctx = FileAiContext(
        file_path="Scorer.java", ai_imports=["onnxruntime"], has_ml_sdk=True
    )

    match = is_ai_usage_callsite(ref, "", ctx)

    assert (match is not None) is reaches_gate
