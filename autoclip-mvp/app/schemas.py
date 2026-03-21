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
