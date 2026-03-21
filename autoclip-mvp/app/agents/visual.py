from __future__ import annotations

import json
from pathlib import Path

from .base import AgentContext, BaseAgent


class VisualAgent(BaseAgent):
    name = "visual"

    def run(self, context: AgentContext) -> dict:
        project_id = context.project["id"]
        project_dir = context.store.project_dir(project_id)
        plan = json.loads((project_dir / "artifacts" / "clip_plan.json").read_text(encoding="utf-8"))

        cover_jobs = []
        visuals_dir = project_dir / "visuals"
        for index, clip in enumerate(plan.get("clips", []), start=1):
            prompts = context.services["llm"].build_cover_prompt(clip, context.project["title"])
            cover_job = {
                "clip_index": index,
                "title": clip.get("title"),
                "positive_prompt": prompts["positive_prompt"],
                "negative_prompt": prompts["negative_prompt"],
            }
            if context.services["comfyui"].configured:
                try:
                    result = context.services["comfyui"].submit_cover_job(
                        positive_prompt=prompts["positive_prompt"],
                        negative_prompt=prompts["negative_prompt"],
                    )
                    cover_job["comfyui"] = result
                    prompt_id = result.get("prompt_id")
                    if prompt_id:
                        cover_job["history_hint"] = f"GET /history/{prompt_id} on ComfyUI"
                        outputs = context.services["comfyui"].wait_for_outputs(
                            prompt_id,
                            attempts=context.settings.comfyui_poll_attempts,
                            delay_seconds=context.settings.comfyui_poll_seconds,
                        )
                        cover_job["outputs"] = outputs
                        if outputs:
                            first_image = outputs[0]
                            image_bytes = context.services["comfyui"].download_image(first_image)
                            suffix = Path(first_image.get("filename", "cover.png")).suffix or ".png"
                            local_cover_path = visuals_dir / f"cover_{index:02d}{suffix}"
                            local_cover_path.write_bytes(image_bytes)
                            cover_job["local_cover_path"] = str(local_cover_path)
                except Exception as exc:
                    cover_job["error"] = str(exc)
            cover_jobs.append(cover_job)

        output_path = project_dir / "visuals" / "cover_jobs.json"
        output_path.write_text(json.dumps(cover_jobs, ensure_ascii=False, indent=2), encoding="utf-8")
        context.store.register_artifact(project_id, "cover_jobs", str(output_path))
        return {"cover_jobs": len(cover_jobs), "output_path": str(output_path)}
