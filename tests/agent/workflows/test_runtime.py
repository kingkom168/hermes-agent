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
