from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def load_env_file(env_path: Path) -> None:
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ[key] = value


@dataclass(slots=True)
class Settings:
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    base_dir: Path = Path(__file__).resolve().parents[1]
    data_dir: Path = Path("data")
    temp_dir: Path = Path("tmp")
    ffmpeg_bin: str = "ffmpeg"
    ffprobe_bin: str = "ffprobe"
    transcribe_mode: str = "mock"
    transcribe_model: str = "large-v3"
    comfyui_base_url: str = "http://127.0.0.1:8188"
    comfyui_workflow: str = "cover_basic.template.json"
    llm_base_url: str = "https://api.openai.com/v1"
    llm_api_key: str = ""
    llm_model: str = "gpt-4.1-mini"
    default_clip_count: int = 3
    default_clip_seconds: int = 60
    burn_subtitles: bool = False
    comfyui_poll_seconds: int = 20
    comfyui_poll_attempts: int = 6

    @classmethod
    def from_env(cls) -> "Settings":
        base_dir = Path(__file__).resolve().parents[1]
        load_env_file(base_dir / ".env")
        data_dir = Path(os.getenv("APP_DATA_DIR", base_dir / "data"))
        temp_dir = Path(os.getenv("APP_TEMP_DIR", base_dir / "tmp"))
        return cls(
            app_host=os.getenv("APP_HOST", "0.0.0.0"),
            app_port=int(os.getenv("APP_PORT", "8000")),
            base_dir=base_dir,
            data_dir=data_dir,
            temp_dir=temp_dir,
            ffmpeg_bin=os.getenv("APP_FFMPEG_BIN", "ffmpeg"),
            ffprobe_bin=os.getenv("APP_FFPROBE_BIN", "ffprobe"),
            transcribe_mode=os.getenv("APP_TRANSCRIBE_MODE", "mock"),
            transcribe_model=os.getenv("APP_TRANSCRIBE_MODEL", "large-v3"),
            comfyui_base_url=os.getenv("APP_COMFYUI_BASE_URL", "http://127.0.0.1:8188"),
            comfyui_workflow=os.getenv("APP_COMFYUI_WORKFLOW", "cover_basic.template.json"),
            llm_base_url=os.getenv("APP_LLM_BASE_URL", "https://api.openai.com/v1"),
            llm_api_key=os.getenv("APP_LLM_API_KEY", ""),
            llm_model=os.getenv("APP_LLM_MODEL", "gpt-4.1-mini"),
            default_clip_count=int(os.getenv("APP_DEFAULT_CLIP_COUNT", "3")),
            default_clip_seconds=int(os.getenv("APP_DEFAULT_CLIP_SECONDS", "60")),
            burn_subtitles=os.getenv("APP_BURN_SUBTITLES", "false").lower() in {"1", "true", "yes", "on"},
            comfyui_poll_seconds=int(os.getenv("APP_COMFYUI_POLL_SECONDS", "20")),
            comfyui_poll_attempts=int(os.getenv("APP_COMFYUI_POLL_ATTEMPTS", "6")),
        )

    @property
    def projects_dir(self) -> Path:
        return self.data_dir / "projects"

    @property
    def tasks_dir(self) -> Path:
        return self.data_dir / "tasks"

    @property
    def comfyui_workflow_path(self) -> Path:
        return self.base_dir / "app" / "workflows" / "comfyui" / self.comfyui_workflow

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        self.projects_dir.mkdir(parents=True, exist_ok=True)
        self.tasks_dir.mkdir(parents=True, exist_ok=True)
