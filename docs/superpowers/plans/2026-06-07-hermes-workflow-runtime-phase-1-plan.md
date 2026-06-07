# Hermes Workflow Runtime 第一阶段执行计划

> **给执行 Agent 的要求：** 实施本计划前，必须使用 `superpowers:subagent-driven-development`（推荐）或 `superpowers:executing-plans`。本计划使用 checkbox（`- [ ]`）跟踪进度。每完成一个 checkpoint，都必须暂停，展示测试结果，并等待用户确认后再继续。

**目标：** 先做一个最小可验证的 Hermes 工作流运行骨架，让 dailyreport 的两个现有流程能被 Hermes 识别、状态检查和 dry-run，但第一阶段不做真实飞书写入、不改微信 gateway。

**架构：** 新增 `agent/workflows/` 放通用 workflow registry、runtime、dailyreport 状态逻辑；新增 `plugins/dailyreport/` 注册 `/dailyreport` 命令。dailyreport 只是第一个业务 namespace，内部包含 `photo-record`、`text-log`、`today` 三个入口。

**技术栈：** Python、pytest、Hermes plugin command、JSON run ledger、本地 CSV fixture。第一阶段不调用真实飞书写接口。

---

## 执行纪律

每个任务完成后必须满足：

1. 当前任务的测试通过。
2. 已有相关测试仍通过。
3. 能展示用户可理解的命令输出或 dry-run 报告。
4. 用户确认结果 OK 后，再进入下一任务。

如果任何一步暴露设计问题，立即暂停，先调整计划，不继续硬写。

## 第一阶段边界

第一阶段只做：

- 通用 workflow 类型和 registry。
- runtime 的 preflight 和 run ledger。
- dailyreport 状态检测。
- `/dailyreport status`。
- `/dailyreport photos`、`/dailyreport text`、`/dailyreport today` 的 dry-run 报告。
- 真实 dailyreport 目录的只读 smoke test。

第一阶段不做：

- 不真实创建飞书 Base 记录。
- 不真实追加飞书 Doc。
- 不改 `gateway/run.py`。
- 不改 `gateway/platforms/weixin.py`。
- 不改 Hermes 核心大文件 `run_agent.py`、`cli.py`。
- 不自动处理微信图片。

## 计划新增 / 修改文件

```text
agent/workflows/__init__.py
agent/workflows/types.py
agent/workflows/registry.py
agent/workflows/runtime.py
agent/workflows/dailyreport.py

hermes_cli/config.py

plugins/dailyreport/plugin.yaml
plugins/dailyreport/__init__.py

tests/agent/workflows/test_registry.py
tests/agent/workflows/test_runtime.py
tests/agent/workflows/test_dailyreport.py
tests/plugins/test_dailyreport_plugin.py
```

## Task 1：建立 Workflow 类型和 Registry

**目的：** Hermes 先能注册和查找 workflow，不涉及 dailyreport 业务逻辑。

**文件：**

- 新建：`agent/workflows/__init__.py`
- 新建：`agent/workflows/types.py`
- 新建：`agent/workflows/registry.py`
- 新建测试：`tests/agent/workflows/test_registry.py`

- [x] **Step 1：先写失败测试**

创建 `tests/agent/workflows/test_registry.py`，测试：

```python
import pytest

from agent.workflows.registry import WorkflowRegistry
from agent.workflows.types import WorkflowDefinition


def test_registry_registers_and_gets_workflow():
    registry = WorkflowRegistry()
    workflow = WorkflowDefinition(
        workflow_id="dailyreport.photo-record",
        namespace="dailyreport",
        description="Photo records",
        handler="agent.workflows.dailyreport:dry_run_photos",
        triggers=("处理照片",),
    )

    registry.register(workflow)

    assert registry.get("dailyreport.photo-record") == workflow
    assert registry.list_ids() == ["dailyreport.photo-record"]


def test_registry_rejects_duplicate_workflow_id():
    registry = WorkflowRegistry()
    workflow = WorkflowDefinition(
        workflow_id="dailyreport.text-log",
        namespace="dailyreport",
        description="Text log",
        handler="agent.workflows.dailyreport:dry_run_text",
        triggers=("整理今天日志",),
    )

    registry.register(workflow)

    with pytest.raises(ValueError, match="already registered"):
        registry.register(workflow)
```

- [x] **Step 2：运行测试，确认失败原因正确**

运行：

```powershell
python -m pytest tests/agent/workflows/test_registry.py -v
```

预期：

```text
ModuleNotFoundError: No module named 'agent.workflows'
```

- [x] **Step 3：实现最小代码**

创建 `agent/workflows/types.py`：

```python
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
```

创建 `agent/workflows/registry.py`：

```python
from __future__ import annotations

from collections import OrderedDict

from agent.workflows.types import WorkflowDefinition


class WorkflowRegistry:
    def __init__(self) -> None:
        self._workflows: OrderedDict[str, WorkflowDefinition] = OrderedDict()

    def register(self, workflow: WorkflowDefinition) -> None:
        if workflow.workflow_id in self._workflows:
            raise ValueError(f"Workflow {workflow.workflow_id!r} already registered")
        self._workflows[workflow.workflow_id] = workflow

    def get(self, workflow_id: str) -> WorkflowDefinition | None:
        return self._workflows.get(workflow_id)

    def list_ids(self) -> list[str]:
        return list(self._workflows)
```

创建 `agent/workflows/__init__.py`：

```python
from agent.workflows.registry import WorkflowRegistry
from agent.workflows.types import (
    PreflightResult,
    WorkflowDefinition,
    WorkflowEvent,
    WorkflowRunReport,
)

__all__ = [
    "PreflightResult",
    "WorkflowDefinition",
    "WorkflowEvent",
    "WorkflowRegistry",
    "WorkflowRunReport",
]
```

- [x] **Step 4：运行测试，确认通过**

运行：

```powershell
python -m pytest tests/agent/workflows/test_registry.py -v
```

预期：

```text
2 passed
```

- [x] **Checkpoint 1：暂停确认**

向用户汇报：

```text
Checkpoint 1 完成：
- Workflow registry 已建立
- registry 测试通过
- 没有改 gateway / Hermes 核心大文件
```

等待用户确认后再进入 Task 2。

## Task 2：实现 Runtime 预检和 Run Ledger

**目的：** 所有 workflow 都先有统一的 preflight 和运行记录目录，后续才能避免“飞书成功但本地失败”的半完成状态。

**文件：**

- 新建：`agent/workflows/runtime.py`
- 新建测试：`tests/agent/workflows/test_runtime.py`

- [x] **Step 1：先写失败测试**

创建 `tests/agent/workflows/test_runtime.py`：

```python
import json

from agent.workflows.runtime import WorkflowRuntime


def test_preflight_checks_required_paths(tmp_path):
    root = tmp_path / "dailyreport"
    runtime = WorkflowRuntime(root=root)

    result = runtime.preflight_required_paths(
        required_dirs=("photo", "runs"),
        required_files=("device_daily_records.csv",),
    )

    assert result.ok is False
    assert result.checks["dir:photo"] is False
    assert result.checks["dir:runs"] is False
    assert result.checks["file:device_daily_records.csv"] is False


def test_create_run_ledger_writes_preflight_json(tmp_path):
    root = tmp_path / "dailyreport"
    (root / "runs" / "photo").mkdir(parents=True)
    runtime = WorkflowRuntime(root=root)

    run_dir = runtime.create_run_ledger("photo", "20260607-120000")
    runtime.write_json(run_dir / "preflight.json", {"ok": True})

    data = json.loads((run_dir / "preflight.json").read_text(encoding="utf-8"))
    assert data == {"ok": True}
```

- [x] **Step 2：运行测试，确认失败原因正确**

运行：

```powershell
python -m pytest tests/agent/workflows/test_runtime.py -v
```

预期：

```text
ModuleNotFoundError: No module named 'agent.workflows.runtime'
```

- [x] **Step 3：实现最小 Runtime**

创建 `agent/workflows/runtime.py`：

```python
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
```

- [x] **Step 4：运行测试，确认通过**

运行：

```powershell
python -m pytest tests/agent/workflows/test_runtime.py -v
```

预期：

```text
2 passed
```

- [x] **Checkpoint 2：暂停确认**

向用户汇报：

```text
Checkpoint 2 完成：
- Runtime preflight 可识别缺失目录和缺失文件
- run ledger 可写入 JSON
- 测试使用临时目录，没有碰真实 dailyreport 数据
```

等待用户确认后再进入 Task 3。

## Task 3：实现 Dailyreport 状态检测

**目的：** 先只读 dailyreport 结构，能判断照片总数、manifest 数量和待处理照片，不做任何写入。

**文件：**

- 新建：`agent/workflows/dailyreport.py`
- 新建测试：`tests/agent/workflows/test_dailyreport.py`

- [x] **Step 1：先写失败测试**

创建 `tests/agent/workflows/test_dailyreport.py`：

```python
from pathlib import Path

from agent.workflows.dailyreport import DailyreportWorkflowConfig, collect_status


def write_csv(path: Path, lines: list[str]) -> None:
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_collect_status_counts_pending_photos(tmp_path):
    root = tmp_path / "dailyreport"
    photo = root / "photo"
    photo.mkdir(parents=True)
    (root / "runs").mkdir()
    (photo / "a.jpg").write_bytes(b"\xff\xd8\xff")
    (photo / "b.jpg").write_bytes(b"\xff\xd8\xff")
    write_csv(root / "processed_photo_manifest.csv", [
        '"照片文件名","处理状态","设备记录时间","照片角色","铭牌照片文件名"',
        '"a.jpg","已处理","2026-06-07 10:00","铭牌","a.jpg"',
    ])
    write_csv(root / "device_daily_records.csv", [
        "设备巡检登记表",
        '"序号","记录时间","地点","设备名称","设备型号","设备编号","设备生产日期","铭牌照片文件名"',
    ])

    config = DailyreportWorkflowConfig(root=root)
    status = collect_status(config)

    assert status["photo_count"] == 2
    assert status["manifest_count"] == 1
    assert status["pending_photo_files"] == ["b.jpg"]
```

- [x] **Step 2：运行测试，确认失败原因正确**

运行：

```powershell
python -m pytest tests/agent/workflows/test_dailyreport.py -v
```

预期：

```text
ModuleNotFoundError: No module named 'agent.workflows.dailyreport'
```

- [x] **Step 3：实现状态检测**

创建 `agent/workflows/dailyreport.py`：

```python
from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class DailyreportWorkflowConfig:
    root: Path
    photo_dir: str = "photo"
    runs_dir: str = "runs"
    device_records_csv: str = "device_daily_records.csv"
    photo_manifest_csv: str = "processed_photo_manifest.csv"
    text_manifest_csv: str = "processed_text_manifest.csv"


def _read_manifest_names(path: Path) -> set[str]:
    if not path.exists():
        return set()
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        return {
            row.get("照片文件名", "").strip()
            for row in reader
            if row.get("照片文件名", "").strip()
        }


def _photo_files(photo_dir: Path) -> list[str]:
    if not photo_dir.exists():
        return []
    allowed = {".jpg", ".jpeg", ".png", ".webp"}
    return sorted(
        item.name
        for item in photo_dir.iterdir()
        if item.is_file() and item.suffix.lower() in allowed
    )


def collect_status(config: DailyreportWorkflowConfig) -> dict[str, object]:
    root = Path(config.root)
    photo_files = _photo_files(root / config.photo_dir)
    manifest_names = _read_manifest_names(root / config.photo_manifest_csv)
    pending = [name for name in photo_files if name not in manifest_names]

    return {
        "root": str(root),
        "photo_count": len(photo_files),
        "manifest_count": len(manifest_names),
        "pending_photo_files": pending,
        "pending_photo_count": len(pending),
        "device_records_exists": (root / config.device_records_csv).exists(),
        "photo_manifest_exists": (root / config.photo_manifest_csv).exists(),
        "text_manifest_exists": (root / config.text_manifest_csv).exists(),
    }
```

- [x] **Step 4：运行测试，确认通过**

运行：

```powershell
python -m pytest tests/agent/workflows/test_dailyreport.py -v
```

预期：

```text
1 passed
```

- [x] **Checkpoint 3：暂停确认**

向用户汇报：

```text
Checkpoint 3 完成：
- dailyreport 状态检测可识别待处理照片
- 测试使用临时目录
- 没有写真实 CSV
```

等待用户确认后再进入 Task 4。

## Task 4：注册 Dailyreport Plugin 命令

**目的：** Hermes 能出现 `/dailyreport` 命令，并支持 `status` 的格式化输出。

**文件：**

- 修改：`hermes_cli/config.py`
- 新建：`plugins/dailyreport/plugin.yaml`
- 新建：`plugins/dailyreport/__init__.py`
- 新建测试：`tests/plugins/test_dailyreport_plugin.py`

- [x] **Step 1：先写失败测试**

创建 `tests/plugins/test_dailyreport_plugin.py`：

```python
from plugins.dailyreport import _format_status


def test_format_status_shows_pending_photo_count():
    text = _format_status({
        "root": "F:\\Project\\Learn&practice\\dailyreport",
        "photo_count": 10,
        "manifest_count": 8,
        "pending_photo_count": 2,
        "pending_photo_files": ["a.jpg", "b.jpg"],
        "device_records_exists": True,
        "photo_manifest_exists": True,
    })

    assert "pending photos: 2" in text
    assert "a.jpg" in text
    assert "b.jpg" in text
```

- [x] **Step 2：运行测试，确认失败原因正确**

运行：

```powershell
python -m pytest tests/plugins/test_dailyreport_plugin.py -v
```

预期：

```text
ModuleNotFoundError: No module named 'plugins.dailyreport'
```

- [x] **Step 3：实现 plugin**

先在 `hermes_cli/config.py` 做最小配置扩展：

- 在 `DEFAULT_CONFIG` 顶层增加 `"workflows": {},`。
- 在 `_TOP_LEVEL_CONFIG_SECTIONS` 增加 `"workflows"`。

说明：

- 不 bump `_config_version`，因为只是新增可深度合并的顶层配置段，不迁移旧结构。
- dailyreport root 必须来自 `config.yaml` 的 `workflows.dailyreport.root`，不能写死在 plugin 里。

创建 `plugins/dailyreport/plugin.yaml`：

```yaml
name: dailyreport
version: 0.1.0
description: "Workflow commands for daily inspection reports."
author: Hermes Agent
kind: standalone
```

创建 `plugins/dailyreport/__init__.py`：

```python
from __future__ import annotations

from pathlib import Path

from agent.workflows.dailyreport import DailyreportWorkflowConfig, collect_status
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

    if subcommand in {"photos", "text", "today"}:
        return f"dailyreport {subcommand} dry-run is not implemented in Phase 1 Task 4"

    return "Usage: /dailyreport status | photos | text | today"


def register(ctx) -> None:
    ctx.register_command(
        "dailyreport",
        _handle_dailyreport,
        description="Run dailyreport workflow commands.",
        args_hint="[status|photos|text|today]",
    )
```

- [x] **Step 4：运行测试，确认通过**

运行：

```powershell
python -m pytest tests/plugins/test_dailyreport_plugin.py -v
```

预期：

```text
1 passed
```

- [x] **Checkpoint 4：暂停确认**

向用户汇报：

```text
Checkpoint 4 完成：
- /dailyreport plugin helper 可格式化状态
- 下一步才接 photos/text/today dry-run
```

等待用户确认后再进入 Task 5。

## Task 5：实现 Photos / Text / Today 的 Dry-run 报告

**目的：** 让 Hermes 能判断“如果现在运行，会跑哪些子流程”，但不做真实写入。

**文件：**

- 修改：`agent/workflows/dailyreport.py`
- 修改：`plugins/dailyreport/__init__.py`
- 修改测试：`tests/agent/workflows/test_dailyreport.py`
- 修改测试：`tests/plugins/test_dailyreport_plugin.py`

- [x] **Step 1：先补失败测试**

追加到 `tests/agent/workflows/test_dailyreport.py`：

```python
from agent.workflows.dailyreport import dry_run_text, dry_run_today


def test_dry_run_today_reports_only_pending_photos(tmp_path):
    root = tmp_path / "dailyreport"
    photo = root / "photo"
    photo.mkdir(parents=True)
    (root / "runs").mkdir()
    (photo / "new.jpg").write_bytes(b"\xff\xd8\xff")
    write_csv(root / "processed_photo_manifest.csv", [
        '"照片文件名","处理状态","设备记录时间","照片角色","铭牌照片文件名"',
    ])
    write_csv(root / "processed_text_manifest.csv", [
        '"来源文件","文本哈希","处理状态"',
    ])
    write_csv(root / "device_daily_records.csv", [
        "设备巡检登记表",
        '"序号","记录时间","地点","设备名称","设备型号","设备编号","设备生产日期","铭牌照片文件名"',
    ])

    report = dry_run_today(DailyreportWorkflowConfig(root=root))

    assert report["photo"]["would_run"] is True
    assert report["photo"]["pending_count"] == 1
    assert report["text"]["would_run"] is False


def test_dry_run_text_ignores_processed_text_by_hash(tmp_path):
    root = tmp_path / "dailyreport"
    inbox = root / "inbox" / "weixin"
    inbox.mkdir(parents=True)
    (root / "runs").mkdir()
    processed = inbox / "processed.txt"
    pending_dir = inbox / "2026-06-07"
    pending_dir.mkdir()
    pending = pending_dir / "pending.txt"
    processed.write_text("已处理文字", encoding="utf-8")
    pending.write_text("新文字", encoding="utf-8")

    import hashlib

    processed_hash = hashlib.sha256("已处理文字".encode("utf-8")).hexdigest()
    write_csv(root / "processed_text_manifest.csv", [
        '"来源文件","文本哈希","处理状态"',
        f'"processed.txt","{processed_hash}","已处理"',
    ])
    write_csv(root / "processed_photo_manifest.csv", [
        '"照片文件名","处理状态","设备记录时间","照片角色","铭牌照片文件名"',
    ])
    write_csv(root / "device_daily_records.csv", [
        "设备巡检登记表",
        '"序号","记录时间","地点","设备名称","设备型号","设备编号","设备生产日期","铭牌照片文件名"',
    ])

    report = dry_run_text(DailyreportWorkflowConfig(root=root))

    assert report["would_run"] is True
    assert report["pending_count"] == 1
    assert report["pending_files"] == ["2026-06-07/pending.txt"]
```

追加到 `tests/plugins/test_dailyreport_plugin.py`：

```python
from plugins.dailyreport import _format_dry_run


def test_format_dry_run_shows_child_workflows():
    text = _format_dry_run({
        "photo": {"would_run": True, "pending_count": 1},
        "text": {"would_run": False, "pending_count": 0},
    })

    assert "photo-record: would run" in text
    assert "text-log: nothing pending" in text
```

- [x] **Step 2：运行测试，确认失败原因正确**

运行：

```powershell
python -m pytest tests/agent/workflows/test_dailyreport.py tests/plugins/test_dailyreport_plugin.py -v
```

预期：

```text
ImportError: cannot import name 'dry_run_text'
```

- [x] **Step 3：实现 dry-run helper**

追加到 `agent/workflows/dailyreport.py`：

```python
def dry_run_photos(config: DailyreportWorkflowConfig) -> dict[str, object]:
    status = collect_status(config)
    pending_count = int(status["pending_photo_count"])
    return {
        "workflow_id": "dailyreport.photo-record",
        "would_run": pending_count > 0,
        "pending_count": pending_count,
        "pending_files": status["pending_photo_files"],
    }


def _read_processed_text_hashes(path: Path) -> set[str]:
    if not path.exists():
        return set()
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        return {
            row.get("文本哈希", "").strip()
            for row in reader
            if row.get("文本哈希", "").strip()
        }


def _text_hash(path: Path) -> str:
    import hashlib

    return hashlib.sha256(path.read_bytes()).hexdigest()


def dry_run_text(config: DailyreportWorkflowConfig) -> dict[str, object]:
    root = Path(config.root)
    inbox_text_dir = root / "inbox" / "weixin"
    processed_hashes = _read_processed_text_hashes(root / config.text_manifest_csv)
    pending_files: list[str] = []
    if inbox_text_dir.exists():
        for path in sorted(inbox_text_dir.rglob("*.txt")):
            if path.is_file() and _text_hash(path) not in processed_hashes:
                pending_files.append(path.relative_to(inbox_text_dir).as_posix())
    return {
        "workflow_id": "dailyreport.text-log",
        "would_run": len(pending_files) > 0,
        "pending_count": len(pending_files),
        "pending_files": pending_files,
    }


def dry_run_today(config: DailyreportWorkflowConfig) -> dict[str, object]:
    return {
        "photo": dry_run_photos(config),
        "text": dry_run_text(config),
    }
```

更新 `plugins/dailyreport/__init__.py` 的 import：

```python
from agent.workflows.dailyreport import (
    DailyreportWorkflowConfig,
    collect_status,
    dry_run_photos,
    dry_run_text,
    dry_run_today,
)
```

新增 `_format_dry_run`：

```python
def _format_dry_run(report: dict[str, object]) -> str:
    lines = ["dailyreport dry-run"]
    for label, workflow_name in (("photo", "photo-record"), ("text", "text-log")):
        item = report.get(label) or {}
        if item.get("would_run"):
            lines.append(f"{workflow_name}: would run ({item.get('pending_count')} pending)")
        else:
            lines.append(f"{workflow_name}: nothing pending")
    return "\n".join(lines)
```

用下面的完整函数替换 `_handle_dailyreport`，不要只追加分支片段：

```python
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
```

- [x] **Step 4：运行测试，确认通过**

运行：

```powershell
python -m pytest tests/agent/workflows/test_dailyreport.py tests/plugins/test_dailyreport_plugin.py -v
```

预期：

```text
5 passed
```

- [x] **Checkpoint 5：暂停确认**

向用户汇报：

```text
Checkpoint 5 完成：
- photos/text/today dry-run 已能区分两个独立子流程
- 仍然没有真实写飞书
- 仍然没有写真实 dailyreport CSV
```

等待用户确认后再进入 Task 6。

## Task 6：真实 Dailyreport 目录只读冒烟测试

**目的：** 在真实 `F:\Project\Learn&practice\dailyreport` 上只读验证状态检测准确性。

**文件：**

- 不改代码。

- [x] **Step 1：运行所有 Phase 1 目标测试**

运行：

```powershell
python -m pytest tests/agent/workflows tests/plugins/test_dailyreport_plugin.py -v
```

预期：

```text
全部通过
```

- [x] **Step 2：验证 plugin discovery**

因为 `dailyreport` 是 `standalone` 插件，先显式启用插件，再验证命令发现。运行：

```powershell
hermes plugins enable dailyreport
```

该命令在 `hermes_cli/main.py` 的 `plugins enable` 子命令和 `hermes_cli/plugins_cmd.py::cmd_enable()` 中实现。若执行环境的 `hermes` 入口异常，fallback 是手工编辑 `config.yaml`：

```yaml
plugins:
  enabled:
    - dailyreport
```

然后运行：

```powershell
python -c "from hermes_cli.plugins import discover_plugins, get_plugin_commands; discover_plugins(force=True); print('dailyreport' in get_plugin_commands())"
```

预期：

```text
True
```

- [x] **Step 3：写入 dailyreport root 配置**

这一步只写 Hermes 的 `config.yaml`，不改 dailyreport 工作区数据。运行：

```powershell
hermes config set workflows.dailyreport.root "F:\Project\Learn&practice\dailyreport"
```

该命令在 `hermes_cli/config.py::set_config_value()` 中支持 dotted key。若执行环境的 `hermes` 入口异常，fallback 是手工编辑 `config.yaml`：

```yaml
workflows:
  dailyreport:
    root: F:\Project\Learn&practice\dailyreport
```

然后验证配置能被读取：

```powershell
python -c "from plugins.dailyreport import _load_dailyreport_config; cfg=_load_dailyreport_config(); print(cfg.root if cfg else None)"
```

预期：

```text
F:\Project\Learn&practice\dailyreport
```

- [x] **Step 4：只读真实 dailyreport root**

运行：

```powershell
python -c "from pathlib import Path; from agent.workflows.dailyreport import DailyreportWorkflowConfig, collect_status; print(collect_status(DailyreportWorkflowConfig(root=Path(r'F:\Project\Learn&practice\dailyreport'))))"
```

预期：

```text
能输出 photo_count、manifest_count、pending_photo_count
```

这一步只读真实文件，不写入。

- [x] **Step 5：验证 `/dailyreport status` handler 输出**

运行：

```powershell
python -c "from plugins.dailyreport import _handle_dailyreport; print(_handle_dailyreport('status'))"
```

预期：

```text
输出 dailyreport status、root、photos、manifest、pending photos
```

- [x] **Checkpoint 6：暂停确认**

向用户汇报：

```text
Checkpoint 6 完成：
- Phase 1 测试全部通过
- /dailyreport plugin 可被发现
- 真实 dailyreport root 只读状态正常
- pending 数量请你确认是否符合预期
```

等待用户确认后，Phase 1 才算完成。

## Phase 1 完成标准

Phase 1 必须同时满足：

- `python -m pytest tests/agent/workflows tests/plugins/test_dailyreport_plugin.py -v` 通过。
- Plugin discovery 能看到 `/dailyreport`。
- 真实 dailyreport root 可只读状态检测。
- 用户确认状态数量符合预期。

## Phase 2 进入条件

Phase 1 完成后，才能单独写 Phase 2 计划。

Phase 2 计划必须覆盖：

- Lark adapter 抽象。
- 图片表格流程真实执行。
- 文字文档流程真实执行。
- 远端成功、本地失败的 resume。
- 重复创建和重复追加的测试。

Phase 2 不从本计划直接开始执行。
