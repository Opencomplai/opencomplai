"""Unapproved AI endpoint check: opt-in, shipping code only, no change without it."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from opencomplai_core.project_config import load_project_config
from opencomplai_core.scan_engine import run_scan
from opencomplai_core.scanner.feature_types import ScanConfig

SDK = "import openai\n\nclient = openai.OpenAI()\n"
URL = 'BASE = "https://api.anthropic.com/v1/messages"\n'


def _scan(root: Path, **cfg):
    return run_scan(
        system_id="s",
        commit_ref="HEAD",
        repo_root=root,
        declared_purpose="customer support chatbot",
        config=ScanConfig(use_cache=False, **cfg),
    )


def _write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _rows(report):
    return {(r.location, r.provider, r.kind) for r in report.unapproved_ai_endpoints}


def test_sdk_import_and_public_url_flagged_with_file_line(tmp_path):
    _write(tmp_path, "app/llm.py", SDK)
    _write(tmp_path, "app/client.py", "x = 1\n" + URL)
    report = _scan(tmp_path, approved_ai_providers=frozenset())
    assert _rows(report) == {
        ("app/llm.py:1", "openai", "sdk_import"),
        ("app/client.py:2", "anthropic", "public_api_url"),
    }


def test_approved_provider_not_flagged(tmp_path):
    _write(tmp_path, "app/llm.py", SDK)
    _write(tmp_path, "app/client.py", URL)
    report = _scan(tmp_path, approved_ai_providers=frozenset({"OpenAI"}))
    assert _rows(report) == {("app/client.py:1", "anthropic", "public_api_url")}


def test_empty_policy_with_nothing_found_is_empty_list_not_none(tmp_path):
    _write(tmp_path, "app/main.py", "print('hi')\n")
    report = _scan(tmp_path, approved_ai_providers=frozenset())
    assert report.unapproved_ai_endpoints == []
    assert json.loads(report.model_dump_json())["unapproved_ai_endpoints"] == []


def test_self_hosted_declaration_approves_sdk_import_not_public_url(tmp_path):
    _write(tmp_path, "app/llm.py", SDK + 'U = "https://api.openai.com/v1"\n')
    report = _scan(
        tmp_path,
        approved_ai_providers=frozenset(),
        self_hosted_ai_providers=frozenset({"openai"}),
    )
    assert _rows(report) == {("app/llm.py:4", "openai", "public_api_url")}


@pytest.mark.parametrize(
    "rel",
    [
        "tests/test_llm.py",
        "app/tests/helpers.py",
        "examples/demo.py",
        "demo/run.py",
        "samples/chat.py",
        "docs/usage.py",
        "vendor/sdk.py",
    ],
)
def test_non_shipping_paths_not_flagged(tmp_path, rel):
    _write(tmp_path, rel, SDK + URL)
    report = _scan(tmp_path, approved_ai_providers=frozenset())
    assert report.unapproved_ai_endpoints == []


def test_markdown_mentions_not_flagged(tmp_path):
    _write(tmp_path, "README.md", "Call https://api.openai.com/v1/chat\n")
    report = _scan(tmp_path, approved_ai_providers=frozenset())
    assert report.unapproved_ai_endpoints == []


def test_javascript_sdk_flagged(tmp_path):
    _write(tmp_path, "src/chat.ts", 'import Anthropic from "@anthropic-ai/sdk";\n')
    report = _scan(tmp_path, approved_ai_providers=frozenset())
    assert _rows(report) == {("src/chat.ts:1", "anthropic", "sdk_import")}


def test_local_runtime_not_flagged(tmp_path):
    _write(tmp_path, "app/llm.py", "import ollama\nimport vllm\n")
    _write(tmp_path, "app/cfg.py", 'URL = "http://localhost:11434/api"\n')
    report = _scan(tmp_path, approved_ai_providers=frozenset())
    assert report.unapproved_ai_endpoints == []


def test_no_policy_changes_nothing(tmp_path):
    _write(tmp_path, "app/llm.py", SDK)
    _write(tmp_path, "app/client.py", URL)
    plain = _scan(tmp_path)
    assert plain.unapproved_ai_endpoints is None
    assert "unapproved_ai_endpoints" not in plain.model_dump_json()
    enforced = _scan(tmp_path, approved_ai_providers=frozenset())
    # Same hash and same other output with the policy on: it only adds the field.
    assert enforced.report_hash == plain.report_hash
    a = json.loads(plain.model_dump_json())
    b = json.loads(enforced.model_dump_json())
    b.pop("unapproved_ai_endpoints")
    a.pop("generated_at"), b.pop("generated_at")
    assert a == b


def test_project_config_parses_policy(tmp_path):
    def load(text: str):
        path = tmp_path / "opencomplai.yaml"
        path.write_text(text, encoding="utf-8")
        return load_project_config(path)

    assert load("scan: {fail_on: major}\n").approved_ai_providers is None
    assert load("scan:\n  ai_endpoint_policy: {}\n").approved_ai_providers == []
    cfg = load(
        "scan:\n  ai_endpoint_policy:\n    approved_providers: [openai, mistral]\n"
    )
    assert cfg.approved_ai_providers == ["openai", "mistral"]
    with pytest.raises(ValueError, match="approved_providers"):
        load("scan:\n  ai_endpoint_policy:\n    approved_providers: openai\n")
