from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

from agent.workflows.types import PreflightResult


class WorkflowRuntime:
    def __init__(self, root: Path) -> None:
        self.root = Path(root)

    def preflight_required_paths(
        self,
        *,
        required_dirs: Iterable[str] = (),
        required_files: Iterable[str] = (),
    ) -> PreflightResult:
        checks: dict[str, bool] = {}
        errors: list[str] = []

        for rel in required_dirs:
            path = self.root / rel
            ok = path.is_dir()
            checks[f"dir:{rel}"] = ok
            if not ok:
                errors.append(f"Missing directory: {path}")

        for rel in required_files:
            path = self.root / rel
            ok = path.is_file()
            checks[f"file:{rel}"] = ok
            if not ok:
                errors.append(f"Missing file: {path}")

        return PreflightResult(ok=not errors, checks=checks, errors=tuple(errors))

    def create_run_ledger(self, workflow_name: str, run_id: str) -> Path:
        run_dir = self.root / "runs" / workflow_name / run_id
        run_dir.mkdir(parents=True, exist_ok=False)
        return run_dir

    def write_json(self, path: Path, data: object) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
