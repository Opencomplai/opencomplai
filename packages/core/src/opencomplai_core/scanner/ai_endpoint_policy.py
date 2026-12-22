"""Unapproved AI endpoint check (opt-in, ``scan.ai_endpoint_policy``).

Reports a public AI vendor SDK import or a public AI API host in shipping code
when the project did not approve that provider. Heuristic: it reads imports and
hosts named in files, not the network calls a program makes, and a vendor SDK
can be pointed at a self-hosted server. A person confirms each row.
"""

from __future__ import annotations

from pathlib import PurePosixPath

from opencomplai_core.agent_sources import _NON_SHIPPING
from opencomplai_core.models import UnapprovedAiEndpoint
from opencomplai_core.scanner.feature_types import FeatureStore

# SDK module (casefolded, or a dotted/sub-path prefix of it) -> provider name.
_SDK_PROVIDERS = {
    "openai": "openai",
    "anthropic": "anthropic",
    "google.generativeai": "google",
    "google.genai": "google",
    "cohere": "cohere",
    "mistralai": "mistral",
    "groq": "groq",
    "together": "together",
    "replicate": "replicate",
    "fireworks": "fireworks",
    "perplexityai": "perplexity",
    "ai21": "ai21",
    "@anthropic-ai/sdk": "anthropic",
    "@google/generative-ai": "google",
    "@google/genai": "google",
    "cohere-ai": "cohere",
    "@mistralai/mistralai": "mistral",
    "groq-sdk": "groq",
    "together-ai": "together",
}
# Public API host (as the config extractor lower-cases it) -> provider name.
# Cloud hosts (Bedrock, Vertex, Azure OpenAI) are left out: they may be a
# private deployment, and the scan cannot tell.
_PUBLIC_HOSTS = {
    "api.openai.com": "openai",
    "api.anthropic.com": "anthropic",
    "generativelanguage.googleapis.com": "google",
    "api.mistral.ai": "mistral",
    "api.cohere.com": "cohere",
    "api.cohere.ai": "cohere",
    "api.groq.com": "groq",
    "api.together.xyz": "together",
    "api.together.ai": "together",
    "api.replicate.com": "replicate",
    "api.fireworks.ai": "fireworks",
    "api.perplexity.ai": "perplexity",
    "api.ai21.com": "ai21",
    "api-inference.huggingface.co": "huggingface",
    "api.stability.ai": "stability",
    "api.elevenlabs.io": "elevenlabs",
    "api.deepgram.com": "deepgram",
    "api.assemblyai.com": "assemblyai",
}
# Other scan labels -> provider name: credential variables (as the config extractor
# lower-cases them), one more host, and package names the SDK table spells otherwise.
# Only `label_provider` reads it; nothing is flagged from it. Cloud variables are left
# out for the same reason as cloud hosts.
_LABEL_PROVIDERS = {
    "openai_api_key": "openai",
    "anthropic_api_key": "anthropic",
    "gemini_api_key": "google",
    "google_api_key": "google",
    "hf_token": "huggingface",
    "huggingface_api_key": "huggingface",
    "huggingface_api_token": "huggingface",
    "huggingfacehub_api_key": "huggingface",
    "huggingfacehub_api_token": "huggingface",
    "co_api_key": "cohere",
    "cohere_api_key": "cohere",
    "mistral_api_key": "mistral",
    "groq_api_key": "groq",
    "together_api_key": "together",
    "replicate_api_token": "replicate",
    "fireworks_api_key": "fireworks",
    "perplexity_api_key": "perplexity",
    "ai21_api_key": "ai21",
    "stability_key": "stability",
    "stability_api_key": "stability",
    "eleven_api_key": "elevenlabs",
    "elevenlabs_api_key": "elevenlabs",
    "eleven_labs_api_key": "elevenlabs",
    "deepgram_api_key": "deepgram",
    "assemblyai_api_key": "assemblyai",
    "xai_api_key": "xai",
    "api.x.ai": "xai",
    "google-genai": "google",
    "google-generativeai": "google",
    "huggingface_hub": "huggingface",
    "fireworks-ai": "fireworks",
    "stability-sdk": "stability",
}
# Docs-like files are not shipping code even where the folder says otherwise.
_DOC_SUFFIXES = {".md", ".rst", ".txt"}


def _sdk_provider(module: str) -> str | None:
    m = module.casefold()
    for key, provider in _SDK_PROVIDERS.items():
        if m == key or m.startswith((key + ".", key + "/")):
            return provider
    return None


def label_provider(label: str) -> str | None:
    """The provider behind a scan label: an SDK, a host or a credential variable.

    None when the tables do not know it: a local runtime, a cloud host that may be
    a private deployment, a model name.
    """
    key = label.casefold()
    return _PUBLIC_HOSTS.get(key) or _LABEL_PROVIDERS.get(key) or _sdk_provider(key)


def find_unapproved_ai_endpoints(
    features: FeatureStore,
    approved: frozenset[str],
    self_hosted: frozenset[str] = frozenset(),
) -> list[UnapprovedAiEndpoint]:
    """Shipping-code imports and hosts of public AI vendors not in ``approved``.

    ``self_hosted`` providers (declared ``hosting: self_hosted`` in the
    manifest) approve their SDK imports but not a literal public API host.
    """
    from opencomplai_core.uk_agentic import _UK_NON_SHIPPING_DIRS

    def ships(location: str, scope) -> bool:
        if scope in _NON_SHIPPING:
            return False
        path = PurePosixPath(location.replace("\\", "/").rsplit(":", 1)[0])
        return path.suffix.casefold() not in _DOC_SUFFIXES and not any(
            p.casefold() in _UK_NON_SHIPPING_DIRS for p in path.parts[:-1]
        )

    approved = frozenset(p.casefold() for p in approved)
    self_hosted = frozenset(p.casefold() for p in self_hosted)
    found: dict[tuple[str, str, str], UnapprovedAiEndpoint] = {}

    for imp in features.imports:
        provider = _sdk_provider(imp.module)
        if (
            provider is None
            or provider in approved
            or provider in self_hosted
            or not ships(imp.location, imp.scope)
        ):
            continue
        found[(imp.location, provider, "sdk_import")] = UnapprovedAiEndpoint(
            provider=provider,
            kind="sdk_import",
            location=imp.location,
            detail=imp.module,
        )
    for cfg in features.configs:
        provider = _PUBLIC_HOSTS.get(cfg.key) if cfg.kind == "endpoint" else None
        if (
            provider is None
            or provider in approved
            or not ships(cfg.location, cfg.scope)
        ):
            continue
        found[(cfg.location, provider, "public_api_url")] = UnapprovedAiEndpoint(
            provider=provider,
            kind="public_api_url",
            location=cfg.location,
            detail=cfg.key,
        )

    def order(row: UnapprovedAiEndpoint) -> tuple[str, int, str, str]:
        file, _, line = row.location.rpartition(":")
        return file, int(line) if line.isdigit() else 0, row.provider, row.kind

    return sorted(found.values(), key=order)
