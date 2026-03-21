from __future__ import annotations

import json
from pathlib import Path

from .base import AgentContext, BaseAgent


class EditorAgent(BaseAgent):
    name = "editor"

    def run(self, context: AgentContext) -> dict:
        project_id = context.project["id"]
        project_dir = context.store.project_dir(project_id)
        source_path = context.project["source_video_path"]
        plan = json.loads((project_dir / "artifacts" / "clip_plan.json").read_text(encoding="utf-8"))
        transcript = json.loads((project_dir / "transcripts" / "transcript.json").read_text(encoding="utf-8"))

        outputs = []
        vertical = bool(context.run_config.get("vertical", True))
        for index, clip in enumerate(plan.get("clips", []), start=1):
            clip_name = f"clip_{index:02d}"
            video_path = project_dir / "clips" / f"{clip_name}.mp4"
            subtitle_path = project_dir / "clips" / f"{clip_name}.srt"
            context.services["ffmpeg"].cut_clip(
                source_path,
                video_path,
                float(clip["start"]),
                float(clip["end"]),
                vertical=vertical,
            )
            subtitle_content = context.services["transcript"].rebase_srt(
                transcript.get("segments", []),
                float(clip["start"]),
                float(clip["end"]),
            )
            subtitle_path.write_text(subtitle_content, encoding="utf-8")
            meta = {"title": clip.get("title"), "start": clip.get("start"), "end": clip.get("end")}
            final_video_path = video_path
            if context.settings.burn_subtitles:
                burned_path = project_dir / "clips" / f"{clip_name}.burned.mp4"
                final_video_path = Path(
                    context.services["ffmpeg"].burn_subtitles(video_path, subtitle_path, burned_path)
                )
                context.store.register_artifact(project_id, "clip_burned_video", str(final_video_path), meta)
            context.store.register_artifact(project_id, "clip_video", str(video_path), meta)
            context.store.register_artifact(project_id, "clip_subtitle", str(subtitle_path), meta)
            outputs.append(
                {
                    "video_path": str(video_path),
                    "final_video_path": str(final_video_path),
                    "subtitle_path": str(subtitle_path),
                    **meta,
                }
            )

        manifest_path = project_dir / "clips" / "clips_manifest.json"
        manifest_path.write_text(json.dumps(outputs, ensure_ascii=False, indent=2), encoding="utf-8")
        context.store.register_artifact(project_id, "clips_manifest", str(manifest_path))
        return {"clips_created": len(outputs), "manifest_path": str(manifest_path)}
