from __future__ import annotations

import json
from pathlib import Path

from .base import AgentContext, BaseAgent


class MetadataAgent(BaseAgent):
    name = "metadata"

    def run(self, context: AgentContext) -> dict:
        project_id = context.project["id"]
        project_dir = context.store.project_dir(project_id)
        story = json.loads((project_dir / "artifacts" / "story.json").read_text(encoding="utf-8"))
        clip_manifest = json.loads((project_dir / "clips" / "clips_manifest.json").read_text(encoding="utf-8"))
        package = context.services["llm"].build_publish_package(
            project_title=context.project["title"],
            story=story,
            clips=clip_manifest,
            target_platforms=context.project.get("target_platforms", []),
        )
        output_path = project_dir / "artifacts" / "publish_package.json"
        output_path.write_text(json.dumps(package, ensure_ascii=False, indent=2), encoding="utf-8")
        context.store.register_artifact(project_id, "publish_package", str(output_path))
        return {"clips": len(package.get("clips", [])), "output_path": str(output_path)}
