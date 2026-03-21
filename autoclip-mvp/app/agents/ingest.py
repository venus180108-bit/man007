from __future__ import annotations

from pathlib import Path

from .base import AgentContext, BaseAgent


class IngestAgent(BaseAgent):
    name = "ingest"

    def run(self, context: AgentContext) -> dict:
        project_id = context.project["id"]
        source_path = Path(context.project["source_video_path"])
        if not source_path.exists():
            raise FileNotFoundError(f"Source video not found: {source_path}")

        project_dir = context.store.project_dir(project_id)
        probe = context.services["ffmpeg"].probe(source_path)
        video_stream = next((item for item in probe.get("streams", []) if item.get("codec_type") == "video"), {})
        metadata = {
            "source_path": str(source_path),
            "duration_seconds": float(probe.get("format", {}).get("duration", 0.0) or 0.0),
            "width": int(video_stream.get("width", 0) or 0),
            "height": int(video_stream.get("height", 0) or 0),
            "clip_style": context.project.get("clip_style"),
        }
        meta_path = project_dir / "artifacts" / "source_metadata.json"
        meta_path.write_text(__import__("json").dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
        context.store.register_artifact(project_id, "source_metadata", str(meta_path), metadata)
        return metadata
