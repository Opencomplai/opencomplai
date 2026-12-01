"""`opencomplai risk classify` and `opencomplai verify-output` commands."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import typer
from opencomplai_core.engine import assess
from opencomplai_core.models import AssessmentInput, ModelMetadata

from opencomplai_cli.commands._types import OutputFormat


def risk_classify_cmd(
    system_id: str = typer.Option(..., "--system-id"),
    intended_purpose: str = typer.Option(..., "--intended-purpose"),
    output: OutputFormat = typer.Option(OutputFormat.human, "--output", "-o"),
) -> None:
    """Classify a system's risk level under EU AI Act Annex III."""
    from opencomplai_cli import main as _m

    try:
        status, data = _m._call_service(
            "/v1/risk/classify",
            {"system_id": system_id, "intended_purpose": intended_purpose},
        )
        if status >= 400:
            _m.err_console.print(f"[red]Service error ({status}):[/red] {data}")
            sys.exit(2 if status == 422 else 3)
        if output == OutputFormat.json:
            _m.console.print_json(json.dumps(data))
        else:
            color = (
                "red" if data.get("risk_class") in ("high", "unacceptable") else "green"
            )
            _m.console.print(
                f"Risk class: [bold {color}]{str(data.get('risk_class', '')).upper()}[/bold {color}]"
            )
        sys.exit(0)
    except ConnectionError:
        pass

    assessment_input = AssessmentInput(
        model=ModelMetadata(
            name=system_id,
            version="1.0.0",
            modality="text",
            use_case=intended_purpose,
            deployment_context="classification",
        )
    )
    result = assess(assessment_input)
    if output == OutputFormat.json:
        _m.console.print_json(result.model_dump_json(indent=2))
    else:
        color = "red" if result.rules_failed else "green"
        _m.console.print(
            f"Risk level: [bold {color}]{result.risk_level.value.upper()}[/bold {color}]"
        )
        _m.console.print(result.evidence_summary)


def verify_output_cmd(
    system_id: str = typer.Option(..., "--system-id"),
    claim_ref: str = typer.Option("manual", "--claim-ref"),
    source_ref: str = typer.Option("offline://manual", "--source-ref"),
    expected_value: str | None = typer.Option(None, "--expected-value"),
    claim_file: Path | None = typer.Option(None, "--claim-file"),
) -> None:
    """Verify an AI output claim against ground-truth sources (REQ-GTVG-001)."""
    from opencomplai_cli import main as _m

    if claim_file is not None:
        claim_ref = claim_file.name
        source_ref = str(claim_file)

    payload: dict = {
        "system_id": system_id,
        "claim_ref": claim_ref,
        "source_ref": source_ref,
    }
    if expected_value is not None:
        payload["expected_value"] = expected_value

    try:
        status, data = _m._call_service("/v1/verify/claims", payload)
        if status >= 400:
            _m.err_console.print(f"[red]Service error ({status}):[/red] {data}")
            sys.exit(2 if status == 422 else 3)
        _m.console.print_json(json.dumps(data))
        sys.exit(0)
    except ConnectionError:
        _m.err_console.print(
            "[yellow]verify-output requires the risk-engine service.[/yellow]\n"
            "Set OPENCOMPLAI_API_URL and ensure the Docker Compose stack is running."
        )
        sys.exit(3)
