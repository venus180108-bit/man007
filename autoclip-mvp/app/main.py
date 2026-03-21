from __future__ import annotations

import json
import shutil
from pathlib import Path
from uuid import uuid4

from fastapi import BackgroundTasks, FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from .config import Settings
from .orchestrator import PipelineOrchestrator
from .schemas import DashboardProjectItem, DashboardSummaryResponse, DashboardTaskItem, HealthResponse, ProjectCreate, ProjectRecord, RunRequest, TaskRecord
from .services.comfyui_service import ComfyUIService
from .services.ffmpeg_service import FFmpegService
from .services.llm_service import LLMService
from .services.transcript_service import TranscriptService
from .storage import JsonStore

settings = Settings.from_env()
settings.ensure_dirs()
store = JsonStore(settings.projects_dir, settings.tasks_dir)
services = {
    "ffmpeg": FFmpegService(settings.ffmpeg_bin, settings.ffprobe_bin),
    "transcript": TranscriptService(settings.transcribe_mode, settings.transcribe_model),
    "llm": LLMService(settings.llm_base_url, settings.llm_api_key, settings.llm_model),
    "comfyui": ComfyUIService(settings.comfyui_base_url, settings.comfyui_workflow_path),
}
orchestrator = PipelineOrchestrator(settings, store, services)

app = FastAPI(title="AutoClip MVP", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _safe_read_json(path: Path) -> dict | list | None:
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _build_dashboard_project_item(project: ProjectRecord, tasks: list[TaskRecord] | None = None) -> DashboardProjectItem:
    project_dir = store.project_dir(project.id)
    report_data = _safe_read_json(project_dir / "reports" / "project_summary.json") or {}
    cover_jobs = _safe_read_json(project_dir / "visuals" / "cover_jobs.json") or []

    clip_count = int(report_data.get("clips_planned") or project.step_results.get("planner", {}).get("clip_count") or 0)
    exported_clips = int(
        report_data.get("clips_exported")
        or project.step_results.get("export", {}).get("exported_clips")
        or project.step_results.get("editor", {}).get("clips_created")
        or 0
    )
    qc_data = project.step_results.get("qc", {})
    qc_total = int(report_data.get("qc_total") or len(qc_data.get("clips", [])) or 0)
    qc_passed = int(report_data.get("qc_passed") or sum(1 for item in qc_data.get("clips", []) if not item.get("issues")))
    covers_generated = int(
        report_data.get("covers_generated")
        or sum(1 for item in cover_jobs if item.get("local_cover_path"))
        or 0
    )
    last_error = None
    related_tasks = tasks if tasks is not None else store.list_tasks()
    if project.status == "failed":
        for task in related_tasks:
            if task.project_id == project.id and task.logs:
                last_error = task.logs[-1]
                break

    publish_dir = report_data.get("publish_dir")
    if not publish_dir:
        candidate = project_dir / "publish"
        if candidate.exists():
            publish_dir = str(candidate)

    return DashboardProjectItem(
        id=project.id,
        title=project.title,
        status=project.status,
        created_at=project.created_at,
        updated_at=project.updated_at,
        source_video_path=project.source_video_path,
        target_platforms=project.target_platforms,
        clip_count=clip_count,
        exported_clips=exported_clips,
        covers_generated=covers_generated,
        qc_passed=qc_passed,
        qc_total=qc_total,
        publish_dir=publish_dir,
        last_error=last_error,
    )


def _build_dashboard_task_item(task: TaskRecord) -> DashboardTaskItem:
    return DashboardTaskItem(
        id=task.id,
        project_id=task.project_id,
        status=task.status,
        current_step=task.current_step,
        updated_at=task.updated_at,
        created_at=task.created_at,
        log_count=len(task.logs),
        last_log=task.logs[-1] if task.logs else None,
    )


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(ok=True, llm_configured=services["llm"].available, comfyui_configured=services["comfyui"].configured)


@app.get("/api/dashboard/summary", response_model=DashboardSummaryResponse)
def dashboard_summary(limit: int = Query(default=10, ge=1, le=100)) -> DashboardSummaryResponse:
    projects = store.list_projects()
    tasks = store.list_tasks()
    all_project_items = [_build_dashboard_project_item(project, tasks) for project in projects]
    project_items = all_project_items[:limit]
    task_items = [_build_dashboard_task_item(task) for task in tasks[:limit]]

    status_counts = {"draft": 0, "running": 0, "completed": 0, "failed": 0}
    total_clips_planned = 0
    total_clips_exported = 0
    total_covers_generated = 0

    for item in all_project_items:
        status_counts[item.status] = status_counts.get(item.status, 0) + 1
        total_clips_planned += item.clip_count
        total_clips_exported += item.exported_clips
        total_covers_generated += item.covers_generated

    return DashboardSummaryResponse(
        llm_configured=services["llm"].available,
        comfyui_configured=services["comfyui"].configured,
        total_projects=len(projects),
        total_tasks=len(tasks),
        status_counts=status_counts,
        total_clips_planned=total_clips_planned,
        total_clips_exported=total_clips_exported,
        total_covers_generated=total_covers_generated,
        recent_projects=project_items,
        recent_tasks=task_items,
    )


@app.get("/api/dashboard/projects", response_model=list[DashboardProjectItem])
def dashboard_projects(limit: int = Query(default=20, ge=1, le=200)) -> list[DashboardProjectItem]:
    tasks = store.list_tasks()
    return [_build_dashboard_project_item(project, tasks) for project in store.list_projects()[:limit]]


@app.get("/api/dashboard/tasks", response_model=list[DashboardTaskItem])
def dashboard_tasks(limit: int = Query(default=20, ge=1, le=200)) -> list[DashboardTaskItem]:
    return [_build_dashboard_task_item(task) for task in store.list_tasks()[:limit]]


@app.get("/api/projects", response_model=list[ProjectRecord])
def list_projects() -> list[ProjectRecord]:
    return store.list_projects()


@app.get("/api/projects/{project_id}", response_model=ProjectRecord)
def get_project(project_id: str) -> ProjectRecord:
    try:
        return store.get_project(project_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Project not found") from exc


@app.post("/api/projects", response_model=ProjectRecord)
def create_project(payload: ProjectCreate) -> ProjectRecord:
    source_path = Path(payload.source_video_path)
    if not source_path.exists():
        raise HTTPException(status_code=400, detail=f"Source video not found: {source_path}")
    return store.create_project(payload)


@app.post("/api/projects/upload", response_model=ProjectRecord)
def upload_project(
    title: str = Form(...),
    clip_style: str = Form("talking-head"),
    target_platforms: str = Form("douyin,xiaohongshu,wechat_video"),
    notes: str | None = Form(None),
    video: UploadFile = File(...),
) -> ProjectRecord:
    temp_dir = settings.temp_dir / "uploads"
    temp_dir.mkdir(parents=True, exist_ok=True)
    original_name = Path(video.filename or "upload.bin")
    safe_name = f"{uuid4().hex}{original_name.suffix or '.bin'}"
    temp_video = temp_dir / safe_name
    with temp_video.open("wb") as buffer:
        shutil.copyfileobj(video.file, buffer)

    payload = ProjectCreate(
        title=title,
        source_video_path=str(temp_video),
        clip_style=clip_style,
        target_platforms=[item.strip() for item in target_platforms.split(",") if item.strip()],
        notes=notes,
    )
    return store.create_project(payload)


@app.post("/api/projects/{project_id}/run", response_model=TaskRecord)
def run_project(project_id: str, request: RunRequest, background_tasks: BackgroundTasks) -> TaskRecord:
    try:
        project = store.get_project(project_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Project not found") from exc

    if project.status == "running":
        raise HTTPException(status_code=409, detail="Project is already running")

    task = store.create_task(project_id)
    background_tasks.add_task(orchestrator.run_task, task.id, project_id, request.model_dump())
    return task


@app.get("/api/tasks/{task_id}", response_model=TaskRecord)
def get_task(task_id: str) -> TaskRecord:
    try:
        return store.get_task(task_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Task not found") from exc
