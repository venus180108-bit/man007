from __future__ import annotations

from pathlib import Path

from .base import AgentContext, BaseAgent


class TranscriptAgent(BaseAgent):
    name = "transcript"

    def run(self, context: AgentContext) -> dict:
        project_id = context.project["id"]
        project_dir = context.store.project_dir(project_id)
        source_path = context.project["source_video_path"]
        duration = context.project.get("step_results", {}).get("ingest", {}).get("duration_seconds", 0.0)
        transcript = context.services["transcript"].transcribe(source_path, duration, project_dir / "transcripts")
        context.store.register_artifact(project_id, "transcript_json", str(project_dir / "transcripts" / "transcript.json"))
        context.store.register_artifact(project_id, "subtitle_srt", str(project_dir / "transcripts" / "subtitles.srt"))
        return {
            "segment_count": len(transcript.get("segments", [])),
            "transcript_path": str(project_dir / "transcripts" / "transcript.json"),
            "subtitle_path": str(project_dir / "transcripts" / "subtitles.srt"),
        }
