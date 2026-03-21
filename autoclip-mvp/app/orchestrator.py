from __future__ import annotations

from typing import Any

from .agents import ClipPlannerAgent, EditorAgent, ExportAgent, IngestAgent, MetadataAgent, QCAgent, ReportAgent, StoryAgent, TranscriptAgent, VisualAgent
from .agents.base import AgentContext
from .config import Settings
from .storage import JsonStore


class PipelineOrchestrator:
    def __init__(self, settings: Settings, store: JsonStore, services: dict[str, Any]) -> None:
        self.settings = settings
        self.store = store
        self.services = services
        self.agents = [
            IngestAgent(),
            TranscriptAgent(),
            StoryAgent(),
            ClipPlannerAgent(),
            EditorAgent(),
            VisualAgent(),
            MetadataAgent(),
            QCAgent(),
            ExportAgent(),
            ReportAgent(),
        ]

    def run_task(self, task_id: str, project_id: str, run_config: dict[str, Any]) -> None:
        task = self.store.get_task(task_id)
        task.status = "running"
        self.store.save_task(task)
        self.store.update_project(project_id, status="running")

        current_agent = "bootstrap"
        try:
            for agent in self.agents:
                current_agent = agent.name
                self.store.touch_task_step(task_id, agent.name, "running")
                self.store.append_task_log(task_id, f"[{agent.name}] started")

                project_record = self.store.get_project(project_id)
                context = AgentContext(
                    project=project_record.model_dump(),
                    task=self.store.get_task(task_id).model_dump(),
                    run_config=run_config,
                    settings=self.settings,
                    store=self.store,
                    services=self.services,
                )
                result = agent.run(context)
                self.store.set_step_result(project_id, agent.name, result)
                self.store.touch_task_step(task_id, agent.name, "completed", {"result": result})
                self.store.append_task_log(task_id, f"[{agent.name}] completed")

            task = self.store.get_task(task_id)
            task.status = "completed"
            task.current_step = "completed"
            self.store.save_task(task)
            self.store.update_project(project_id, status="completed")
        except Exception as exc:
            task = self.store.get_task(task_id)
            task.status = "failed"
            task.current_step = current_agent
            task.logs.append(f"Pipeline failed: {exc}")
            self.store.save_task(task)
            self.store.update_project(project_id, status="failed")
            self.store.touch_task_step(task_id, current_agent, "failed", {"error": str(exc)})
            raise
