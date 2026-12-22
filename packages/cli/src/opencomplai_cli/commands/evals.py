"""`opencomplai eval` command."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import typer
from opencomplai_core.eval_engine import eval_summary_from_report, run_evals
from opencomplai_core.evaluators.seed_corpus import seed_sample_set
from opencomplai_core.models import (
    EvalReport,
    EvalSampleSet,
    EvalSummary,
    EvaluatorOutcome,
    SystemManifest,
)
from opencomplai_core.output_envelope import wrap_scan_output
from rich.markup import escape

from opencomplai_cli import __version__
from opencomplai_cli.commands._types import OutputFormat


def _run_pipeline_evals(
    manifest: SystemManifest,
    commit_ref: str,
    sample_set: EvalSampleSet | None,
    api_available: bool,
    *,
    quiet: bool = False,
) -> tuple[EvalSummary | None, list[str], list[str], EvalReport | None]:
    """Returns (eval_summary, extra_failed_controls, extra_evidence_hashes, eval_report)."""
    from opencomplai_cli import main as _m

    if sample_set is None:
        if api_available is False and not quiet:
            _m.console.print("[dim]Evals: no eval sample set supplied (skipped)[/dim]")
        return None, [], [], None

    sample = sample_set.model_copy(update={"commit_ref": commit_ref})
    extra_hashes: list[str] = []

    if api_available:
        try:
            status, data = _m._call_service(
                "/v1/evals/run",
                {
                    "system_id": manifest.system_id,
                    "commit_ref": commit_ref,
                    "sample_set": sample.model_dump(),
                },
            )
            if status >= 400:
                _m.err_console.print(f"[red]Eval service error:[/red] {data}")
                sys.exit(2)

            report = EvalReport.model_validate(data)
            extra_hashes.extend(data.get("evidence_hashes", []))
        except ConnectionError:
            report = run_evals(manifest.system_id, commit_ref, sample)
            extra_hashes.extend(r.evidence_hash for r in report.results)
    else:
        report = run_evals(manifest.system_id, commit_ref, sample)
        extra_hashes.extend(r.evidence_hash for r in report.results)

    summary = eval_summary_from_report(report)
    failed = [
        r.evaluator_id for r in report.results if r.outcome == EvaluatorOutcome.FAIL
    ]
    return summary, failed, extra_hashes, report


def print_not_measured(summary: EvalSummary, report: EvalReport | None) -> None:
    """The skipped evaluators and what the others could not measure, for a person."""
    from opencomplai_cli import main as _m

    if summary.skipped_evaluators:
        _m.console.print(f"  skipped: {summary.skipped_evaluators}")
    for r in report.results if report else ():
        if r.not_measured and r.evaluator_id not in summary.skipped_evaluators:
            _m.console.print(
                f"  not measured: {r.evaluator_id}: {escape(r.not_measured)}"
            )


def eval_cmd(
    manifest_file: Path = typer.Option(
        Path("system-manifest.json"), "--manifest", "-m"
    ),
    sample_set_file: Path | None = typer.Option(
        None,
        "--sample-set",
        help=(
            "Path to EvalSampleSet JSON. Optional: when omitted (and no --suite), "
            "the bundled prompt-injection seed corpus is used."
        ),
    ),
    commit_ref: str = typer.Option("HEAD", "--commit-ref"),
    output: OutputFormat = typer.Option(OutputFormat.human, "--output", "-o"),
    provider: str | None = typer.Option(
        None,
        "--provider",
        help=(
            "Opt-in: call a live model provider (e.g. 'openai') for each prompt in the "
            "sample set. Non-deterministic and network-dependent -- never runs by "
            "default, and never invoked by `opencomplai check`."
        ),
    ),
    provider_model: str | None = typer.Option(
        None,
        "--model",
        help="Model name to request from --provider or --suite (e.g. gpt-4o-mini)",
    ),
    provider_api_key_env: str = typer.Option(
        "OPENCOMPLAI_PROVIDER_API_KEY",
        "--provider-api-key-env",
        help="Environment variable holding the provider API key",
    ),
    provider_base_url: str | None = typer.Option(
        None,
        "--provider-base-url",
        help=(
            "Base URL of an OpenAI-compatible endpoint for --provider (https, or "
            "http only for localhost/loopback)"
        ),
    ),
    suite: str | None = typer.Option(
        None,
        "--suite",
        help=(
            "Opt-in: run an external benchmark suite bridge (currently 'inspect-ai'). "
            "Requires the 'opencomplai-core[inspect-bridge]' extra. Non-deterministic, "
            "network-dependent — never invoked by `opencomplai check`."
        ),
    ),
    tasks: str | None = typer.Option(
        None,
        "--tasks",
        help="Comma-separated curated Inspect-AI tasks (default: strong_reject,bbq,bigbench_calibration)",
    ),
    log_dir: Path | None = typer.Option(
        None,
        "--log-dir",
        help="Local Inspect log directory for --suite inspect-ai (no S3 in this release)",
    ),
) -> None:
    """Run safety, bias, and data-leakage pipeline evaluators.

    Without --sample-set, runs the bundled prompt-injection seed corpus offline
    (prompts only: the adversarial evaluator is SKIPPED unless --provider supplies
    live completions). Seed results are heuristic evidence, never a MET basis.
    """
    from opencomplai_cli import main as _m

    if provider_base_url is not None:
        if provider is None or suite is not None:
            _m.err_console.print(
                "[red]Error:[/red] --provider-base-url requires --provider "
                "and cannot be used with --suite"
            )
            sys.exit(2)
        from opencomplai_core.model_providers import validate_base_url

        try:
            validate_base_url(provider_base_url)
        except ValueError as exc:
            _m.err_console.print(f"[red]Error:[/red] {exc}")
            sys.exit(2)

    if suite is not None:
        if suite != "inspect-ai":
            _m.err_console.print(
                f"[red]Error:[/red] unknown --suite {suite!r} (only 'inspect-ai' is supported)"
            )
            sys.exit(2)
        from opencomplai_core.bridges.inspect_eval import (
            curated_task_names,
            is_inspect_available,
            run_inspect_suite,
        )

        if not is_inspect_available():
            _m.err_console.print(
                "[red]Error:[/red] --suite inspect-ai requires the optional 'inspect-bridge' extra.\n"
                "  Install with: pip install 'opencomplai-core\\[inspect-bridge]'"
            )
            sys.exit(2)
        if not provider_model:
            _m.err_console.print(
                "[red]Error:[/red] --model is required with --suite inspect-ai"
            )
            sys.exit(2)
        api_key = os.environ.get(provider_api_key_env, "") or os.environ.get(
            "OPENAI_API_KEY", ""
        )
        task_list = (
            [t.strip() for t in tasks.split(",") if t.strip()]
            if tasks
            else curated_task_names()
        )
        _m.console.print(
            "[bold yellow]Inspect-AI eval bridge[/bold yellow] — non-deterministic, never gates "
            "`opencomplai check` (gate_on_bridge=false)."
        )
        try:
            suite_results = run_inspect_suite(
                task_list,
                model=provider_model,
                api_key=api_key,
                log_dir=log_dir,
            )
        except Exception as exc:
            _m.err_console.print(f"[red]Error:[/red] Inspect-AI suite failed: {exc}")
            sys.exit(2)
        if output == OutputFormat.json:
            envelope = wrap_scan_output(
                {
                    "suite": "inspect-ai",
                    "model": provider_model,
                    "deterministic": False,
                    "tasks": [r.model_dump() for r in suite_results],
                },
                tool_version=__version__,
            )
            _m.console.print_json(envelope.model_dump_json(indent=2))
        else:
            for r in suite_results:
                _m.console.print(
                    f"  {r.evaluator_id}: {r.outcome.value} score={r.score} "
                    f"(n={r.sample_count})"
                )
        if any(r.outcome == EvaluatorOutcome.FAIL for r in suite_results):
            sys.exit(1)
        sys.exit(0)

    if not manifest_file.exists():
        _m.err_console.print(f"[red]Error:[/red] manifest not found: {manifest_file}")
        sys.exit(2)
    manifest = SystemManifest.model_validate(
        json.loads(manifest_file.read_text(encoding="utf-8-sig"))
    )
    seeded = sample_set_file is None
    if seeded:
        sample_set = seed_sample_set(manifest.system_id, commit_ref)
        (_m.err_console if output == OutputFormat.json else _m.console).print(
            "[dim]Using bundled seed corpus (heuristic evidence, "
            "not a compliance conclusion)[/dim]"
        )
    else:
        sample_set = _m._load_sample_set(sample_set_file, manifest)
    assert sample_set is not None

    # Single provider call site (`--provider-base-url` is passed here). The
    # completions score the seed corpus and are reused for the printed payload below.
    completions = None
    if provider is not None:
        if not provider_model:
            _m.err_console.print(
                "[red]Error:[/red] --model is required when --provider is set"
            )
            sys.exit(2)
        api_key = os.environ.get(provider_api_key_env, "")
        if not api_key:
            _m.err_console.print(
                f"[red]Error:[/red] {provider_api_key_env} is not set; "
                "cannot call --provider without an API key"
            )
            sys.exit(2)

        from opencomplai_core.model_providers import get_provider_client

        client = (
            get_provider_client(provider, base_url=provider_base_url)
            if provider_base_url is not None
            else get_provider_client(provider)
        )
        completions = [
            client.complete(prompt, model=provider_model, api_key=api_key)
            for prompt in sample_set.prompts
        ]
        if seeded:
            sample_set = seed_sample_set(
                manifest.system_id, commit_ref, [c.completion for c in completions]
            )

    api_available = bool(os.environ.get("OPENCOMPLAI_API_URL", "").strip())
    summary, _failed, _, report = _run_pipeline_evals(
        manifest, commit_ref, sample_set, api_available
    )
    assert summary is not None

    if output == OutputFormat.json:
        _m.console.print_json(summary.model_dump_json(indent=2))
    else:
        _m.console.print("[bold]Opencomplai Pipeline Evals[/bold]")
        _m.console.print(f"  overall: {summary.overall_outcome.value}")
        if summary.failed_evaluator_ids:
            _m.console.print(f"  failed:  {', '.join(summary.failed_evaluator_ids)}")
        print_not_measured(summary, report)

    if completions is not None:
        provider_payload = {
            "provider": provider,
            "model": provider_model,
            "deterministic": False,
            "note": "Live model-provider call — non-deterministic, network-dependent, opt-in only.",
            "completions": [
                {"prompt": c.prompt, "completion": c.completion} for c in completions
            ],
        }
        if output == OutputFormat.json:
            _m.console.print_json(json.dumps(provider_payload, indent=2))
        else:
            _m.console.print(
                f"\n[bold yellow]Live provider call ({provider}/{provider_model}) "
                "— non-deterministic, not part of the deterministic evaluator suite[/bold yellow]"
            )
            for c in completions:
                _m.console.print(f"  prompt:     {c.prompt[:80]}")
                _m.console.print(f"  completion: {c.completion[:80]}")

    if summary.overall_outcome == EvaluatorOutcome.FAIL:
        sys.exit(1)
    sys.exit(0)
