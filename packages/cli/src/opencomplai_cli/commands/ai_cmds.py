"""`opencomplai ai` commands and the optional AI plugin helpers."""

from __future__ import annotations

import sys

import typer
from rich.markup import escape


def _require_ai_plugin() -> None:
    from opencomplai_cli import main as _m

    try:
        import opencomplai_ai  # noqa: F401
    except ImportError:
        _m.err_console.print(
            "[red]Error:[/red] opencomplai-ai is not installed.\n"
            "  Basic:  pip install opencomplai-ai\n"
            "  Full:   pip install 'opencomplai-ai\\[deep]'"
        )
        sys.exit(1)


def _ensure_saas_egress_consent(chosen: str) -> None:
    """
    Gate the cloud backend behind an explicit, recorded opt-in (AI-EGRESS).

    The ``saas`` model sends source snippets to a third party — materially
    different from every other entry in the catalog, all of which run locally
    and send nothing. Picking it from a list is not consent, so this shows what
    would leave the machine and requires a yes.

    Non-interactive runs are refused rather than defaulted either way: silently
    granting would manufacture consent nobody gave, and silently proceeding
    without it would send data anyway.
    """
    from opencomplai_cli import main as _m

    if chosen != "saas":
        return

    from opencomplai_ai.egress import (
        CONSENT_NOTICE,
        has_consent,
        is_offline,
        record_consent,
        stdin_is_interactive,
    )

    if is_offline():
        _m.err_console.print(
            "[red]Error:[/red] OPENCOMPLAI_OFFLINE is set, so the 'saas' model "
            "can never run. Choose a local model instead."
        )
        sys.exit(2)

    if has_consent():
        return

    _m.console.print(f"\n[bold]Data egress notice[/bold]\n\n{CONSENT_NOTICE}\n")

    if not stdin_is_interactive():
        _m.err_console.print(
            "[red]Error:[/red] The 'saas' model requires a one-time data-egress "
            "consent, and stdin is not interactive so it cannot be given here.\n"
            "Run 'opencomplai ai configure --model saas' on an interactive "
            "terminal, or choose a local model."
        )
        sys.exit(2)

    import questionary

    if not questionary.confirm(
        "Send source snippets to api.opencomplai.com?", default=False
    ).ask():
        _m.err_console.print("[yellow]Not configured.[/yellow] No consent recorded.")
        sys.exit(1)

    record = record_consent()
    _m.console.print(f"[green]Consent recorded[/green] at {record.granted_at}")


def ai_configure_cmd(
    model: str | None = typer.Option(
        None, "--model", help="Model ID to set as default"
    ),
    set_default: bool = typer.Option(
        False, "--set-default", help="Save the chosen model"
    ),
) -> None:
    """Configure the active AI intent model (interactive or via --model)."""
    from opencomplai_cli import main as _m

    _require_ai_plugin()
    from opencomplai_ai.config import set_active_model
    from opencomplai_ai.models import MODEL_CATALOG

    if model:
        if model not in MODEL_CATALOG:
            _m.err_console.print(
                f"[red]Error:[/red] Unknown model '{model}'. "
                f"Valid: {', '.join(MODEL_CATALOG)}"
            )
            sys.exit(2)
        chosen = model
        _ensure_saas_egress_consent(chosen)
    else:
        import questionary

        from opencomplai_cli.ai_status import spec_size_label

        choices = []
        for mid, spec in MODEL_CATALOG.items():
            label = f"{mid:<28} [{spec_size_label(spec.size_mb)},  {spec.license},  {spec.runtime}]"
            if mid == "qwen2.5-coder-1.5b":
                label += "  ← local LLM, needs [deep]"
            if mid == "codebert-onnx":
                label += "  ← default, no download"
            choices.append(questionary.Choice(title=label, value=mid))

        chosen = questionary.select(
            "Choose an AI intent model:",
            choices=choices,
            default="codebert-onnx",
        ).ask()
        if chosen is None:
            sys.exit(0)

        _ensure_saas_egress_consent(chosen)

        if set_default or questionary.confirm("Save as default?", default=True).ask():
            set_active_model(chosen)
            _m.console.print(f"[green]Default model set to:[/green] {chosen}")
            return

    if set_default:
        set_active_model(chosen)
        _m.console.print(f"[green]Default model set to:[/green] {chosen}")
    else:
        _m.console.print(
            f"Selected model: {chosen}  (not saved — pass --set-default to persist)"
        )


def ai_status_cmd() -> None:
    """Show the active AI intent model, cache location, and disk usage."""
    from opencomplai_cli import main as _m

    _require_ai_plugin()
    from opencomplai_ai.config import get_active_model, get_cache_dir
    from opencomplai_ai.models import MODEL_CATALOG

    from opencomplai_cli.ai_status import (
        cache_files,
        format_cache_size,
        spec_size_label,
    )

    active = get_active_model()
    spec = MODEL_CATALOG.get(active)
    cache_dir = get_cache_dir()

    _m.console.print("\n[bold]AI Intent Plugin Status[/bold]")
    _m.console.print(f"  active model  : {active}")
    if spec:
        _m.console.print(f"  display name  : {spec.display_name}")
        _m.console.print(f"  size          : {spec_size_label(spec.size_mb)}")
        _m.console.print(f"  runtime       : {spec.runtime}")
        _m.console.print(f"  license       : {spec.license}")
        deep_status = (
            "[green]installed[/green]"
            if _deep_installed()
            else "[yellow]not installed[/yellow] (run: pip install 'opencomplai-ai\\[deep]')"
        )
        if spec.requires_deep:
            _m.console.print(f"  llama-cpp     : {deep_status}")
    _m.console.print(f"  cache dir     : {cache_dir}")

    files = cache_files(cache_dir)
    if files:
        from rich.markup import escape

        _m.console.print(
            f"  cache size    : {format_cache_size(sum(n for _, n in files))}"
        )
        _m.console.print(f"  cached files  : {', '.join(escape(p) for p, _ in files)}")
    elif spec is None or spec.needs_preload:
        # codebert-onnx (deterministic matcher) and saas (cloud client) have no
        # local artifact, so an empty cache is not a missing download. Models
        # downloaded earlier are still listed above when the cache exists.
        _m.console.print("  cache dir     : (empty — model not yet downloaded)")
    elif cache_dir.exists():
        _m.console.print("  cache size    : 0 MB")
    _m.console.print()


def _deep_installed() -> bool:
    try:
        import llama_cpp  # noqa: F401

        return True
    except ImportError:
        return False


def _preload_ai_model(model_id: str | None) -> bool:
    """Ensure a downloadable AI model is cached before Rich's live display starts.

    The interactive download prompt must be shown BEFORE progress bars are
    active; Rich's live renderer hides console.input() on most terminals.
    Backends with no local artifact (codebert-onnx, saas) return True without
    calling ``ensure_model``. Returns False if the user cancels or a hard
    dependency is missing (caller should set ai_intent=False so the scan still
    completes without AI).
    """
    from opencomplai_cli import main as _m

    try:
        from opencomplai_ai.config import get_active_model
        from opencomplai_ai.models import MODEL_CATALOG

        resolved = model_id or get_active_model()
        spec = MODEL_CATALOG.get(resolved)
        if spec is not None and not spec.needs_preload:
            # codebert-onnx and saas classify with no local artifact at all;
            # calling ensure_model here routed codebert-onnx into the
            # separate, optional ONNX-export path — an interactive ~440 MB
            # download prompt (or, non-interactively, a RuntimeError that
            # silently disabled --ai-intent) for a backend that needs zero
            # setup.
            return True
        from opencomplai_ai.downloader import ensure_model

        ensure_model(resolved)
        return True
    except ImportError:
        return True  # plugin not installed; run_scan will emit the warning
    except RuntimeError as exc:
        # escape(): the message carries "pip install 'opencomplai-ai[deep]'",
        # and Rich would otherwise read "[deep]" as a style tag and drop it.
        _m.err_console.print(f"[yellow]AI intent skipped:[/yellow] {escape(str(exc))}")
        return False
