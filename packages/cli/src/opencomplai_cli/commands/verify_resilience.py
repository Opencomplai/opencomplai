"""
`opencomplai verify --kind resilience-results` (decision E-7).

Registers the `resilience-results` kind with the `verify` dispatcher on import. The
file is written by the SDK resilience harness (`python -m opencomplai.resilience
run`); this mirrors the SDK's `verify_results` with core primitives only, since the
CLI does not depend on the SDK. The content hash is checked first, so a changed
file is invalid even when unsigned; then the Ed25519 signature under the
resilience-results domain. The agent log the verdicts point at is a separate file:
check it with `--kind agent-log`.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from opencomplai_core.agent_attestation import key_id_for_public_pem
from opencomplai_core.signing import (
    SigningDomain,
    canonical_json_bytes,
    verify_bundle_bytes,
)

from opencomplai_cli.commands.verify import (
    VerifyInputError,
    VerifyResult,
    register_kind,
)

KIND = "resilience-results"
SCHEMA = "opencomplai.resilience-results/v1"  # opencomplai.resilience.SCHEMA


def verify_resilience_results(path: Path, pub_key: Path | None) -> VerifyResult:
    try:
        raw = json.loads(path.read_bytes())
    except OSError as exc:
        raise VerifyInputError(f"cannot read {path}: {exc.strerror or exc}") from None
    except ValueError:
        raise VerifyInputError(f"{path} is not valid JSON") from None
    if not isinstance(raw, dict):
        raw = {}
    integrity = raw.get("integrity")
    if (
        raw.get("schema") != SCHEMA
        or not isinstance(integrity, dict)
        or not isinstance(integrity.get("sha256"), str)
    ):
        raise VerifyInputError(f"{path} is not a valid resilience results file")

    data = canonical_json_bytes({k: v for k, v in raw.items() if k != "integrity"})
    if hashlib.sha256(data).hexdigest() != integrity["sha256"]:
        return VerifyResult(KIND, "invalid", "content hash mismatch")
    sig = integrity.get("signature")
    # Must come first: a failed verify cannot tell unsigned from tampered.
    if sig is None:
        return VerifyResult(KIND, "unsigned", "hash matches, no signature present")

    from opencomplai_cli import main as _main

    key = pub_key or _main._SIGNING_PUB
    if not key.is_file():
        raise VerifyInputError(f"public key file not found: {key}")
    try:
        if integrity.get("signer_key_id") not in (
            None,
            key_id_for_public_pem(key.read_bytes()),
        ):
            return VerifyResult(
                KIND, "invalid", "signer_key_id does not match public key"
            )
        ok = verify_bundle_bytes(data, sig, key, SigningDomain.RESILIENCE_RESULTS)
    except Exception:
        return VerifyResult(KIND, "invalid", "malformed signature or public key")
    if ok:
        return VerifyResult(KIND, "verified", "hash and signature match")
    return VerifyResult(KIND, "invalid", "signature does not match")


register_kind(KIND, verify_resilience_results)
