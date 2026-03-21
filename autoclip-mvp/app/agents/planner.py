from __future__ import annotations

import json
from pathlib import Path

from .base import AgentContext, BaseAgent


class ClipPlannerAgent(BaseAgent):
    name = "planner"

    def run(self, context: AgentContext) -> dict:
        project_id = context.project["id"]
        project_dir = context.store.project_dir(project_id)
        transcript = json.loads((project_dir / "transcripts" / "transcript.json").read_text(encoding="utf-8"))
        story = json.loads((project_dir / "artifacts" / "story.json").read_text(encoding="utf-8"))
        plan = context.services["llm"].plan_clips(
            transcript_segments=transcript.get("segments", []),
            story=story,
            clip_count=int(context.run_config.get("clip_count", context.settings.default_clip_count)),
            target_seconds=int(context.run_config.get("target_clip_seconds", context.settings.default_clip_seconds)),
        )
        plan_path = project_dir / "artifacts" / "clip_plan.json"
        plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
        context.store.register_artifact(project_id, "clip_plan", str(plan_path))
        return {"clip_count": len(plan.get("clips", [])), "plan_path": str(plan_path)}
