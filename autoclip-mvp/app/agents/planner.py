from __future__ import annotations

import json
from typing import Any

from .base import AgentContext, BaseAgent


class ClipPlannerAgent(BaseAgent):
    name = "planner"

    def _sanitize_clips(
        self,
        clips: list[dict[str, Any]],
        duration_limit: float,
        target_seconds: int,
        min_clip_seconds: int,
    ) -> list[dict[str, Any]]:
        sanitized: list[dict[str, Any]] = []
        project_end = duration_limit if duration_limit > 0 else 0.0

        for raw_clip in clips:
            try:
                start = max(0.0, float(raw_clip.get("start", 0.0) or 0.0))
                end = float(raw_clip.get("end", start) or start)
            except (TypeError, ValueError):
                continue

            if project_end:
                if start >= project_end:
                    continue
                end = min(end, project_end)

            if end <= start:
                continue

            clip = {
                **raw_clip,
                "start": round(start, 2),
                "end": round(end, 2),
            }
            clip_duration = end - start

            if clip_duration < min_clip_seconds:
                if sanitized:
                    prev = sanitized[-1]
                    prev_end = float(prev.get("end", prev.get("start", 0.0)) or 0.0)
                    gap = start - prev_end
                    if gap <= 5:
                        prev["end"] = round(max(prev_end, end), 2)
                        if raw_clip.get("summary"):
                            merged_summary = " ".join(
                                part for part in [prev.get("summary", ""), raw_clip.get("summary", "")] if part
                            ).strip()
                            prev["summary"] = merged_summary
                        continue

                remaining = max((project_end or end) - start, 0.0)
                if project_end and remaining >= min_clip_seconds:
                    clip["end"] = round(min(start + max(target_seconds, min_clip_seconds), project_end), 2)
                else:
                    continue

            sanitized.append(clip)

        return sanitized

    def run(self, context: AgentContext) -> dict:
        project_id = context.project["id"]
        project_dir = context.store.project_dir(project_id)
        transcript = json.loads((project_dir / "transcripts" / "transcript.json").read_text(encoding="utf-8"))
        story = json.loads((project_dir / "artifacts" / "story.json").read_text(encoding="utf-8"))

        requested_clip_count = int(context.run_config.get("clip_count", context.settings.default_clip_count))
        requested_target_seconds = int(context.run_config.get("target_clip_seconds", context.settings.default_clip_seconds))
        duration_seconds = float(context.project.get("step_results", {}).get("ingest", {}).get("duration_seconds", 0.0) or 0.0)

        min_clip_seconds = max(20, int(requested_target_seconds * 0.5))
        max_reasonable_count = max(1, int(duration_seconds // min_clip_seconds)) if duration_seconds else requested_clip_count
        effective_clip_count = max(1, min(requested_clip_count, max_reasonable_count))
        if duration_seconds and effective_clip_count > 0:
            effective_target_seconds = max(min_clip_seconds, int(duration_seconds / effective_clip_count))
        else:
            effective_target_seconds = requested_target_seconds

        plan = context.services["llm"].plan_clips(
            transcript_segments=transcript.get("segments", []),
            story=story,
            clip_count=effective_clip_count,
            target_seconds=effective_target_seconds,
        )
        plan["clips"] = self._sanitize_clips(
            plan.get("clips", []),
            duration_limit=duration_seconds,
            target_seconds=effective_target_seconds,
            min_clip_seconds=min_clip_seconds,
        )
        plan["requested_clip_count"] = requested_clip_count
        plan["requested_target_seconds"] = requested_target_seconds
        plan["effective_clip_count"] = effective_clip_count
        plan["effective_target_seconds"] = effective_target_seconds
        plan["duration_seconds"] = duration_seconds
        plan["min_clip_seconds"] = min_clip_seconds

        plan_path = project_dir / "artifacts" / "clip_plan.json"
        plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
        context.store.register_artifact(project_id, "clip_plan", str(plan_path))
        return {
            "clip_count": len(plan.get("clips", [])),
            "plan_path": str(plan_path),
            "effective_clip_count": effective_clip_count,
            "effective_target_seconds": effective_target_seconds,
            "min_clip_seconds": min_clip_seconds,
        }
