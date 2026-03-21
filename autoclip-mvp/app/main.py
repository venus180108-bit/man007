from __future__ import annotations

import shutil
from pathlib import Path
from uuid import uuid4

from fastapi import BackgroundTasks, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from .config import Settings
from .orchestrator import PipelineOrchestrator
from .schemas import HealthResponse, ProjectCreate, ProjectRecord, RunRequest, TaskRecord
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


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(ok=True, llm_configured=services["llm"].available, comfyui_configured=services["comfyui"].configured)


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
