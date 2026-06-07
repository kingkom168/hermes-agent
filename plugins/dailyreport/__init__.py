from __future__ import annotations

from pathlib import Path

from agent.workflows.dailyreport import (
    DailyreportWorkflowConfig,
    collect_status,
    dry_run_photos,
    dry_run_text,
    dry_run_today,
)
from hermes_cli.config import load_config


def _load_dailyreport_config() -> DailyreportWorkflowConfig | None:
    config = load_config()
    workflows = config.get("workflows", {})
    dailyreport = workflows.get("dailyreport", {}) if isinstance(workflows, dict) else {}
    root = dailyreport.get("root") if isinstance(dailyreport, dict) else None
    if not root:
        return None
    return DailyreportWorkflowConfig(root=Path(root))


def _format_status(status: dict[str, object]) -> str:
    pending = status.get("pending_photo_files") or []
    lines = [
        "dailyreport status",
        f"root: {status.get('root')}",
        f"photos: {status.get('photo_count')}",
        f"manifest: {status.get('manifest_count')}",
        f"pending photos: {status.get('pending_photo_count')}",
    ]
    if pending:
        lines.append("pending files:")
        lines.extend(f"- {name}" for name in pending)
    return "\n".join(lines)


def _format_dry_run(report: dict[str, object]) -> str:
    lines = ["dailyreport dry-run"]
    for label, workflow_name in (("photo", "photo-record"), ("text", "text-log")):
        item = report.get(label) or {}
        if item.get("would_run"):
            lines.append(f"{workflow_name}: would run ({item.get('pending_count')} pending)")
        else:
            lines.append(f"{workflow_name}: nothing pending")
    return "\n".join(lines)


def _handle_dailyreport(raw_args: str = "") -> str:
    args = (raw_args or "").strip().split()
    subcommand = args[0] if args else "status"
    config = _load_dailyreport_config()
    if config is None:
        return (
            "dailyreport root is not configured.\n"
            "Set config: workflows.dailyreport.root"
        )

    if subcommand == "status":
        status = collect_status(config)
        return _format_status(status)

    if subcommand == "photos":
        return _format_dry_run({
            "photo": dry_run_photos(config),
            "text": {"would_run": False, "pending_count": 0},
        })

    if subcommand == "text":
        return _format_dry_run({
            "photo": {"would_run": False, "pending_count": 0},
            "text": dry_run_text(config),
        })

    if subcommand == "today":
        return _format_dry_run(dry_run_today(config))

    return "Usage: /dailyreport status | photos | text | today"


def register(ctx) -> None:
    ctx.register_command(
        "dailyreport",
        _handle_dailyreport,
        description="Run dailyreport workflow commands.",
        args_hint="[status|photos|text|today]",
    )
