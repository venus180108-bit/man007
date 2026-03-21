from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .schemas import Artifact, ProjectCreate, ProjectRecord, TaskRecord


class JsonStore:
    def __init__(self, base_projects_dir: Path, base_tasks_dir: Path) -> None:
        self.base_projects_dir = base_projects_dir
        self.base_tasks_dir = base_tasks_dir
        self.lock = threading.Lock()
        self.base_projects_dir.mkdir(parents=True, exist_ok=True)
        self.base_tasks_dir.mkdir(parents=True, exist_ok=True)

    def _write_json(self, path: Path, data: dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    def _read_json(self, path: Path) -> dict[str, Any]:
        return json.loads(path.read_text(encoding="utf-8"))

    def _now(self) -> str:
        return datetime.now(timezone.utc).isoformat()

    def project_dir(self, project_id: str) -> Path:
        return self.base_projects_dir / project_id

    def project_file(self, project_id: str) -> Path:
        return self.project_dir(project_id) / "project.json"

    def task_file(self, task_id: str) -> Path:
        return self.base_tasks_dir / f"{task_id}.json"

    def create_project(self, payload: ProjectCreate) -> ProjectRecord:
        record = ProjectRecord(**payload.model_dump())
        with self.lock:
            project_dir = self.project_dir(record.id)
            for folder in ["input", "artifacts", "transcripts", "clips", "visuals", "publish", "reports"]:
                (project_dir / folder).mkdir(parents=True, exist_ok=True)
            self._write_json(self.project_file(record.id), record.model_dump())
        return record

    def get_project(self, project_id: str) -> ProjectRecord:
        return ProjectRecord(**self._read_json(self.project_file(project_id)))

    def list_projects(self) -> list[ProjectRecord]:
        records: list[ProjectRecord] = []
        for project_file in self.base_projects_dir.glob("*/project.json"):
            records.append(ProjectRecord(**self._read_json(project_file)))
        records.sort(key=lambda item: item.updated_at, reverse=True)
        return records

    def save_project(self, record: ProjectRecord) -> ProjectRecord:
        record.updated_at = self._now()
        with self.lock:
            self._write_json(self.project_file(record.id), record.model_dump())
        return record

    def update_project(self, project_id: str, **updates: Any) -> ProjectRecord:
        record = self.get_project(project_id)
        for key, value in updates.items():
            setattr(record, key, value)
        record.updated_at = self._now()
        return self.save_project(record)

    def register_artifact(self, project_id: str, kind: str, path: str, meta: dict[str, Any] | None = None) -> ProjectRecord:
        record = self.get_project(project_id)
        record.artifacts.append(Artifact(kind=kind, path=path, meta=meta or {}))
        return self.save_project(record)

    def set_step_result(self, project_id: str, step: str, result: dict[str, Any]) -> ProjectRecord:
        record = self.get_project(project_id)
        record.step_results[step] = result
        return self.save_project(record)

    def create_task(self, project_id: str) -> TaskRecord:
        task = TaskRecord(project_id=project_id)
        with self.lock:
            self._write_json(self.task_file(task.id), task.model_dump())
        return task

    def get_task(self, task_id: str) -> TaskRecord:
        return TaskRecord(**self._read_json(self.task_file(task_id)))

    def list_tasks(self) -> list[TaskRecord]:
        records: list[TaskRecord] = []
        for task_file in self.base_tasks_dir.glob("*.json"):
            records.append(TaskRecord(**self._read_json(task_file)))
        records.sort(key=lambda item: item.updated_at, reverse=True)
        return records

    def save_task(self, task: TaskRecord) -> TaskRecord:
        task.updated_at = self._now()
        with self.lock:
            self._write_json(self.task_file(task.id), task.model_dump())
        return task

    def touch_task_step(self, task_id: str, step: str, status: str, details: dict[str, Any] | None = None) -> TaskRecord:
        task = self.get_task(task_id)
        task.current_step = step
        task.steps[step] = {"status": status, **(details or {})}
        if status == "running":
            task.status = "running"
        elif status == "failed":
            task.status = "failed"
        self.save_task(task)
        return task

    def append_task_log(self, task_id: str, message: str) -> TaskRecord:
        task = self.get_task(task_id)
        task.logs.append(message)
        return self.save_task(task)
