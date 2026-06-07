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
