"""A025: the documented air-gap path for a GGUF model, checked without a download.

`docs/src/deployment/airgap.md` tells operators to copy the model file into the
plugin cache and set `OPENCOMPLAI_OFFLINE=1`. These tests pin each claim that
page makes about `ensure_model`: a staged file is used with no Hugging Face call,
a wrong file is rejected and deleted, and a missing file fails closed.
"""

from __future__ import annotations

import hashlib
import sys
import types
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import pytest
from opencomplai_ai import downloader
from opencomplai_ai.egress import OfflineModeError
from opencomplai_ai.integrity import ModelIntegrityError
from opencomplai_ai.models import MODEL_CATALOG

_REPO = Path(__file__).resolve().parents[3]
MODEL_ID = "qwen2.5-coder-0.5b"
CONTENT = b"not a real gguf, only bytes with a known hash"


@pytest.fixture
def airgap(tmp_path, monkeypatch):
    """Offline mode, a temp cache, a stub llama_cpp, and a download that fails the test."""
    monkeypatch.setenv("OPENCOMPLAI_OFFLINE", "1")
    monkeypatch.setitem(sys.modules, "llama_cpp", types.ModuleType("llama_cpp"))
    spec = replace(MODEL_CATALOG[MODEL_ID], sha256=hashlib.sha256(CONTENT).hexdigest())
    monkeypatch.setitem(MODEL_CATALOG, MODEL_ID, spec)
    monkeypatch.setattr(downloader, "get_cache_dir", lambda: tmp_path)

    def no_download(*_a, **_k):
        raise AssertionError("hf_hub_download called in air-gap mode")

    with patch("huggingface_hub.hf_hub_download", no_download):
        yield tmp_path, spec


def test_staged_model_is_used_without_any_download(airgap):
    cache, spec = airgap
    (cache / spec.filename).write_bytes(CONTENT)
    assert downloader.ensure_model(MODEL_ID) == cache / spec.filename


def test_staged_file_with_wrong_content_is_rejected_and_deleted(airgap):
    cache, spec = airgap
    staged = cache / spec.filename
    staged.write_bytes(b"truncated copy")
    with pytest.raises(ModelIntegrityError):
        downloader.ensure_model(MODEL_ID)
    assert not staged.exists()


def test_airgap_page_names_every_downloadable_model_file():
    """The staging table must list the repo and file the catalog actually fetches."""
    page = (_REPO / "docs/src/deployment/airgap.md").read_text(encoding="utf-8")
    for spec in MODEL_CATALOG.values():
        if spec.requires_deep:
            assert f"`{spec.model_id}`" in page, spec.model_id
            assert f"`{spec.hf_repo}`" in page, spec.hf_repo
            assert f"`{spec.filename}`" in page, spec.filename


def test_missing_model_fails_closed_instead_of_downloading(airgap):
    with pytest.raises(OfflineModeError, match="OPENCOMPLAI_OFFLINE"):
        downloader.ensure_model(MODEL_ID)
