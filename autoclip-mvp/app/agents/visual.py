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
                except Exception as exc:
                    cover_job["error"] = str(exc)
            cover_jobs.append(cover_job)

        output_path = project_dir / "visuals" / "cover_jobs.json"
        output_path.write_text(json.dumps(cover_jobs, ensure_ascii=False, indent=2), encoding="utf-8")
        context.store.register_artifact(project_id, "cover_jobs", str(output_path))
        return {"cover_jobs": len(cover_jobs), "output_path": str(output_path)}
