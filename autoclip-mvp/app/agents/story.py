from __future__ import annotations

import json
from pathlib import Path

from .base import AgentContext, BaseAgent


class StoryAgent(BaseAgent):
    name = "story"

    def run(self, context: AgentContext) -> dict:
        project_id = context.project["id"]
        project_dir = context.store.project_dir(project_id)
        transcript_path = project_dir / "transcripts" / "transcript.json"
        transcript = json.loads(transcript_path.read_text(encoding="utf-8"))
        metadata = {
            "title": context.project["title"],
            "clip_style": context.project["clip_style"],
            "target_platforms": context.project["target_platforms"],
        }
        story = context.services["llm"].analyze_story(transcript.get("text", ""), metadata)
        story_path = project_dir / "artifacts" / "story.json"
        story_path.write_text(json.dumps(story, ensure_ascii=False, indent=2), encoding="utf-8")
        context.store.register_artifact(project_id, "story_json", str(story_path))
        return story
