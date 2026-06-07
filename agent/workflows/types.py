from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping


@dataclass(frozen=True)
class WorkflowDefinition:
    workflow_id: str
    namespace: str
    description: str
    handler: str
    triggers: tuple[str, ...] = ()


@dataclass(frozen=True)
class WorkflowEvent:
    source: str
    text: str = ""
    media_paths: tuple[Path, ...] = ()
    metadata: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class PreflightResult:
    ok: bool
    checks: Mapping[str, bool]
    errors: tuple[str, ...] = ()


@dataclass(frozen=True)
class WorkflowRunReport:
    workflow_id: str
    run_id: str
    status: str
    message: str
    details: Mapping[str, object] = field(default_factory=dict)
