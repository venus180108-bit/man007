from __future__ import annotations

import json
from pathlib import Path

from .base import AgentContext, BaseAgent


class QCAgent(BaseAgent):
    name = "qc"

    def run(self, context: AgentContext) -> dict:
        project_id = context.project["id"]
        project_dir = context.store.project_dir(project_id)
        manifest_path = project_dir / "clips" / "clips_manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else []
        report = {"ok": True, "issues": [], "clips": []}

        for item in manifest:
            clip_path = Path(item.get("final_video_path") or item["video_path"])
            subtitle_path = Path(item["subtitle_path"])
            issues = []
            if not clip_path.exists():
                issues.append("missing_clip")
            if not subtitle_path.exists():
                issues.append("missing_subtitle")
            duration = 0.0
            if clip_path.exists():
                duration = context.services["ffmpeg"].duration_seconds(clip_path)
                if duration < 10:
                    issues.append("clip_too_short")
            report["clips"].append({"path": str(clip_path), "duration": duration, "issues": issues})
            if issues:
                report["ok"] = False
                report["issues"].append({"path": str(clip_path), "issues": issues})

        report_path = project_dir / "reports" / "qc_report.json"
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        context.store.register_artifact(project_id, "qc_report", str(report_path))
        return report
