from __future__ import annotations

import json
from pathlib import Path

from .base import AgentContext, BaseAgent


class ReportAgent(BaseAgent):
    name = "report"

    def run(self, context: AgentContext) -> dict:
        project_id = context.project["id"]
        project_dir = context.store.project_dir(project_id)

        clip_manifest = json.loads((project_dir / "clips" / "clips_manifest.json").read_text(encoding="utf-8"))
        export_manifest = json.loads((project_dir / "publish" / "export_manifest.json").read_text(encoding="utf-8"))
        qc_report = json.loads((project_dir / "reports" / "qc_report.json").read_text(encoding="utf-8"))
        cover_jobs_path = project_dir / "visuals" / "cover_jobs.json"
        cover_jobs = json.loads(cover_jobs_path.read_text(encoding="utf-8")) if cover_jobs_path.exists() else []

        generated_covers = sum(1 for item in cover_jobs if item.get("local_cover_path"))
        failed_covers = sum(1 for item in cover_jobs if item.get("error"))
        passed_qc = sum(1 for item in qc_report.get("clips", []) if not item.get("issues"))

        summary = {
            "project_id": project_id,
            "title": context.project["title"],
            "status": context.project.get("status"),
            "source_video_path": context.project.get("source_video_path"),
            "target_platforms": context.project.get("target_platforms", []),
            "clips_planned": len(clip_manifest),
            "clips_exported": len(export_manifest.get("clips", [])),
            "covers_generated": generated_covers,
            "covers_failed": failed_covers,
            "qc_passed": passed_qc,
            "qc_total": len(qc_report.get("clips", [])),
            "publish_dir": str(project_dir / "publish"),
        }

        lines = [
            f"# {context.project['title']}",
            "",
            "## 项目总览",
            f"- project_id: {project_id}",
            f"- 状态: {context.project.get('status')}",
            f"- 目标平台: {', '.join(context.project.get('target_platforms', [])) or 'N/A'}",
            f"- 计划 clips: {summary['clips_planned']}",
            f"- 导出 clips: {summary['clips_exported']}",
            f"- 生成封面: {generated_covers}",
            f"- 封面失败: {failed_covers}",
            f"- QC 通过: {passed_qc}/{summary['qc_total']}",
            f"- 发布目录: {summary['publish_dir']}",
            "",
            "## 导出清单",
        ]
        for item in export_manifest.get("clips", []):
            clip_dir = item.get("dir", "")
            cover_files = [
                p.name
                for p in Path(clip_dir).glob("cover_*.*")
                if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}
            ]
            lines.append(
                f"- clip_{int(item.get('clip_index', 0)):02d}: video={Path(item.get('video', '')).name}, subtitle={Path(item.get('subtitle', '')).name}, cover={', '.join(cover_files) or 'none'}"
            )

        json_path = project_dir / "reports" / "project_summary.json"
        md_path = project_dir / "reports" / "project_summary.md"
        json_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        context.store.register_artifact(project_id, "project_summary_json", str(json_path))
        context.store.register_artifact(project_id, "project_summary_md", str(md_path))
        return {"summary_path": str(json_path), "report_markdown": str(md_path), "clips_exported": summary["clips_exported"]}
