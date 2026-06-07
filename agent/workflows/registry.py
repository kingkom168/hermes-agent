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
