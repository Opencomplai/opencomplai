"""`scan` with scan.ai_endpoint_policy: exit code, output, and no change without it."""

from __future__ import annotations

import json
from pathlib import Path

from opencomplai_cli.main import app
from typer.testing import CliRunner

runner = CliRunner()
POLICY = "scan:\n  ai_endpoint_policy:\n    approved_providers: []\n"


def _repo(tmp_path: Path, yaml_text: str | None) -> tuple[Path, Path]:
    manifest = tmp_path / "system-manifest.json"
    result = runner.invoke(
        app,
        [
            "init",
            "--system-id",
            "ep",
            "--intended-purpose",
            "customer support chatbot",
            "--output",
            str(manifest),
        ],
    )
    assert result.exit_code == 0
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "llm.py").write_text("import openai\n", encoding="utf-8")
    if yaml_text is not None:
        (tmp_path / "opencomplai.yaml").write_text(yaml_text, encoding="utf-8")
    return manifest, tmp_path


def _scan(manifest: Path, repo: Path, *extra: str):
    return runner.invoke(
        app,
        [
            "scan",
            "--manifest",
            str(manifest),
            "--repo-root",
            str(repo),
            "--no-ocignore-bootstrap",
            *extra,
        ],
    )


def test_policy_hit_fails_scan_and_prints_file_line(tmp_path):
    manifest, repo = _repo(tmp_path, POLICY)
    result = _scan(manifest, repo)
    assert result.exit_code == 1
    assert "Unapproved AI endpoints" in result.stdout
    assert "src/llm.py:1" in result.stdout.replace("\\", "/")


def test_policy_json_output_carries_rows(tmp_path):
    manifest, repo = _repo(tmp_path, POLICY)
    result = _scan(manifest, repo, "--output", "json")
    assert result.exit_code == 1
    report = json.loads(result.stdout[result.stdout.index("{") :])["payload"]
    assert report["unapproved_ai_endpoints"][0]["location"] == "src/llm.py:1"


def test_approved_provider_passes(tmp_path):
    yaml_text = "scan:\n  ai_endpoint_policy:\n    approved_providers: [openai]\n"
    manifest, repo = _repo(tmp_path, yaml_text)
    assert _scan(manifest, repo).exit_code == 0


def test_manifest_self_hosted_declaration_approves_sdk_import(tmp_path):
    manifest, repo = _repo(tmp_path, POLICY)
    data = json.loads(manifest.read_text(encoding="utf-8"))
    data["agent_inventory"] = {
        "agents": [
            {
                "id": "a",
                "name": "a",
                "models": [
                    {"provider": "openai", "model": "x", "hosting": "self_hosted"}
                ],
            }
        ]
    }
    manifest.write_text(json.dumps(data), encoding="utf-8")
    assert _scan(manifest, repo).exit_code == 0


def test_without_policy_exit_zero_and_no_section(tmp_path):
    manifest, repo = _repo(tmp_path, None)
    result = _scan(manifest, repo)
    assert result.exit_code == 0
    assert "Unapproved AI endpoints" not in result.stdout
    jsn = _scan(manifest, repo, "--output", "json")
    assert "unapproved_ai_endpoints" not in jsn.stdout
