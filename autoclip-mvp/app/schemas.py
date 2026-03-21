from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field


ProjectStatus = Literal["draft", "running", "completed", "failed"]
TaskStatus = Literal["queued", "running", "completed", "failed"]


class ProjectCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    source_video_path: str = Field(..., min_length=1)
    clip_style: str = Field(default="talking-head")
    target_platforms: list[str] = Field(default_factory=lambda: ["douyin", "xiaohongshu", "wechat_video"])
    notes: str | None = None


class RunRequest(BaseModel):
    clip_count: int = Field(default=3, ge=1, le=10)
    target_clip_seconds: int = Field(default=60, ge=15, le=180)
    vertical: bool = True


class Artifact(BaseModel):
    kind: str
    path: str
    meta: dict[str, Any] = Field(default_factory=dict)


class ProjectRecord(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    title: str
    source_video_path: str
    clip_style: str
    target_platforms: list[str]
    notes: str | None = None
    status: ProjectStatus = "draft"
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    artifacts: list[Artifact] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    step_results: dict[str, Any] = Field(default_factory=dict)


class TaskRecord(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    project_id: str
    status: TaskStatus = "queued"
    current_step: str = "queued"
    steps: dict[str, dict[str, Any]] = Field(default_factory=dict)
    logs: list[str] = Field(default_factory=list)
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class HealthResponse(BaseModel):
    ok: bool
    service: str = "autoclip-mvp"
    llm_configured: bool
    comfyui_configured: bool


class DashboardProjectItem(BaseModel):
    id: str
    title: str
    status: ProjectStatus
    created_at: str
    updated_at: str
    source_video_path: str
    target_platforms: list[str]
    clip_count: int = 0
    exported_clips: int = 0
    covers_generated: int = 0
    qc_passed: int = 0
    qc_total: int = 0
    publish_dir: str | None = None
    last_error: str | None = None


class DashboardTaskItem(BaseModel):
    id: str
    project_id: str
    status: TaskStatus
    current_step: str
    updated_at: str
    created_at: str
    log_count: int = 0
    last_log: str | None = None


class DashboardSummaryResponse(BaseModel):
    ok: bool = True
    service: str = "autoclip-mvp"
    llm_configured: bool
    comfyui_configured: bool
    total_projects: int
    total_tasks: int
    status_counts: dict[str, int]
    total_clips_planned: int = 0
    total_clips_exported: int = 0
    total_covers_generated: int = 0
    recent_projects: list[DashboardProjectItem] = Field(default_factory=list)
    recent_tasks: list[DashboardTaskItem] = Field(default_factory=list)
