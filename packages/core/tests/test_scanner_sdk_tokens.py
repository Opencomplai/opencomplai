"""Agent SDK, gateway and Azure inference tokens: import and manifest coverage."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from opencomplai_core.models import SignalCategory
from opencomplai_core.scanner.features import extract_features
from opencomplai_core.scanner.inventory import build_repo_inventory
from opencomplai_core.scanner.registry import DETECTOR_REGISTRY

AGENT = SignalCategory.AGENT_FRAMEWORK
SDK = SignalCategory.AI_SDK


def _evidence(root: Path, det_id: str):
    features = extract_features(build_repo_inventory(root))
    det = next(d for d in DETECTOR_REGISTRY if d.detector_id == det_id)
    return det.detect(features)


def _write(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


@pytest.mark.parametrize(
    ("rel", "source", "category"),
    [
        ("a.py", "from pydantic_ai import Agent\n", AGENT),
        ("a.py", "import pydantic_ai\n", AGENT),
        ("a.py", "from google.adk.agents import Agent\n", AGENT),
        ("a.py", "import litellm\nlitellm.completion(model='m')\n", SDK),
        ("a.py", "from litellm import completion\n", SDK),
        ("a.py", "from azure.ai.inference import ChatCompletionsClient\n", SDK),
        ("a.ts", 'import { Mastra } from "@mastra/core/mastra";\n', AGENT),
        ("a.js", 'const { Agent } = require("@mastra/core");\n', AGENT),
        ("a.ts", 'import ModelClient from "@azure-rest/ai-inference";\n', SDK),
        ("a.ts", 'import { completion } from "litellm";\n', SDK),
    ],
)
def test_import_detected(tmp_path: Path, rel, source, category):
    _write(tmp_path, rel, source)
    ev = _evidence(tmp_path, "DET_AST_V1")
    assert category in {e.category for e in ev}


@pytest.mark.parametrize(
    ("rel", "text", "category"),
    [
        ("requirements.txt", "pydantic-ai[openai]>=0.1\n", AGENT),
        ("requirements.txt", "google-adk==1.0\n", AGENT),
        ("requirements.txt", "litellm\n", SDK),
        ("requirements.txt", "azure-ai-inference~=1.0\n", SDK),
        (
            "pyproject.toml",
            '[project]\nname = "x"\ndependencies = ["pydantic-ai>=0.1", "requests"]\n',
            AGENT,
        ),
        (
            "pyproject.toml",
            '[project]\nname = "x"\n[project.optional-dependencies]\n'
            'gcp = ["google-adk>=1"]\n',
            AGENT,
        ),
        (
            "pyproject.toml",
            '[dependency-groups]\ndev = ["litellm>=1.40"]\n',
            SDK,
        ),
        (
            "pyproject.toml",
            '[tool.poetry.dependencies]\npython = "^3.11"\nazure-ai-inference = "^1"\n',
            SDK,
        ),
        (
            "package.json",
            json.dumps({"dependencies": {"@mastra/core": "^0.1.0"}}),
            AGENT,
        ),
        (
            "package.json",
            json.dumps({"devDependencies": {"@azure-rest/ai-inference": "^1.0.0"}}),
            SDK,
        ),
        ("package.json", json.dumps({"dependencies": {"litellm": "^1"}}), SDK),
    ],
)
def test_manifest_detected(tmp_path: Path, rel, text, category):
    _write(tmp_path, rel, text)
    ev = _evidence(tmp_path, "DET_AI_DEP_V1")
    assert category in {e.category for e in ev}


def test_pyproject_without_ai_packages_is_quiet(tmp_path: Path):
    _write(
        tmp_path,
        "pyproject.toml",
        '[project]\nname = "x"\ndependencies = ["requests", "flask>=3"]\n'
        "[tool.ruff]\nline-length = 88\n",
    )
    assert _evidence(tmp_path, "DET_AI_DEP_V1") == []


def test_invalid_pyproject_is_ignored(tmp_path: Path):
    _write(tmp_path, "pyproject.toml", "[project\ndependencies = [")
    assert _evidence(tmp_path, "DET_AI_DEP_V1") == []


def test_unrelated_look_alike_names_do_not_match(tmp_path: Path):
    _write(tmp_path, "requirements.txt", "pydantic\nadk-tools\nazure-storage-blob\n")
    assert _evidence(tmp_path, "DET_AI_DEP_V1") == []
