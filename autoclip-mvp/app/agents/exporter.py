from __future__ import annotations

import json
import shutil
from pathlib import Path

from .base import AgentContext, BaseAgent


class ExportAgent(BaseAgent):
    name = "export"

    def _platform_variant(self, platform: str, metadata: dict) -> dict:
        titles = metadata.get("title_options", []) or [metadata.get("title", "")]
        description = metadata.get("description", "")
        hashtags = metadata.get("hashtags", [])
        cover_text = metadata.get("cover_text", "")

        if platform == "douyin":
            title = titles[0]
            desc = f"{description}\n\n{' '.join(hashtags[:5])}".strip()
        elif platform == "xiaohongshu":
            title = titles[min(1, len(titles) - 1)]
            desc = f"{title}\n\n{description}\n\n{' '.join(hashtags[:8])}".strip()
        elif platform == "wechat_video":
            title = titles[0]
            desc = description
        else:
            title = titles[0]
            desc = description

        return {
            "platform": platform,
            "title": title,
            "description": desc,
            "hashtags": hashtags,
            "cover_text": cover_text,
        }

    def _resolve_project_path(self, project_dir: Path, raw_path: str | None) -> Path | None:
        if not raw_path:
            return None
        candidate = Path(raw_path)
        if candidate.is_absolute():
            return candidate
        if candidate.exists():
            return candidate
        project_name = project_dir.name
        parts = candidate.parts
        if project_name in parts:
            index = parts.index(project_name)
            trimmed = Path(*parts[index + 1 :])
            nested_candidate = project_dir / trimmed
            if nested_candidate.exists():
                return nested_candidate
        nested_candidate = project_dir / candidate
        return nested_candidate

    def run(self, context: AgentContext) -> dict:
        project_id = context.project["id"]
        project_dir = context.store.project_dir(project_id)
        clip_manifest = json.loads((project_dir / "clips" / "clips_manifest.json").read_text(encoding="utf-8"))
        publish_package = json.loads((project_dir / "artifacts" / "publish_package.json").read_text(encoding="utf-8"))
        qc_report = json.loads((project_dir / "reports" / "qc_report.json").read_text(encoding="utf-8"))
        cover_jobs_path = project_dir / "visuals" / "cover_jobs.json"
        cover_jobs = json.loads(cover_jobs_path.read_text(encoding="utf-8")) if cover_jobs_path.exists() else []

        publish_dir = project_dir / "publish"
        publish_dir.mkdir(parents=True, exist_ok=True)

        exported = []
        clip_meta_by_index = {item.get("clip_index"): item for item in publish_package.get("clips", [])}
        cover_by_index = {item.get("clip_index"): item for item in cover_jobs}

        summary_lines = [f"# {context.project['title']}", "", "## Exported assets", ""]

        for index, clip in enumerate(clip_manifest, start=1):
            clip_publish = clip_meta_by_index.get(index, {})
            clip_dir = publish_dir / f"clip_{index:02d}"
            clip_dir.mkdir(parents=True, exist_ok=True)

            source_video = self._resolve_project_path(project_dir, clip.get("final_video_path") or clip.get("video_path"))
            source_subtitle = self._resolve_project_path(project_dir, clip.get("subtitle_path"))
            if source_video is None or not source_video.exists():
                raise FileNotFoundError(f"Clip video not found for export: {clip.get('final_video_path') or clip.get('video_path')}")
            if source_subtitle is None or not source_subtitle.exists():
                raise FileNotFoundError(f"Clip subtitle not found for export: {clip.get('subtitle_path')}")

            dest_video = clip_dir / source_video.name
            dest_subtitle = clip_dir / source_subtitle.name
            shutil.copy2(source_video, dest_video)
            shutil.copy2(source_subtitle, dest_subtitle)

            cover_job = cover_by_index.get(index, {})
            local_cover_path = self._resolve_project_path(project_dir, cover_job.get("local_cover_path"))
            cover_filename = None
            if local_cover_path and local_cover_path.exists():
                cover_filename = local_cover_path.name
                shutil.copy2(local_cover_path, clip_dir / cover_filename)

            metadata = {
                "clip_index": index,
                "title": clip.get("title"),
                "start": clip.get("start"),
                "end": clip.get("end"),
                "duration_seconds": round(float(clip.get("end", 0)) - float(clip.get("start", 0)), 2),
                "title_options": clip_publish.get("title_options", []),
                "description": clip_publish.get("description", ""),
                "hashtags": clip_publish.get("hashtags", []),
                "cover_text": clip_publish.get("cover_text", ""),
                "cover_image": cover_filename,
            }
            (clip_dir / "metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
            (clip_dir / "description.txt").write_text(metadata["description"], encoding="utf-8")
            (clip_dir / "hashtags.txt").write_text(" ".join(metadata["hashtags"]), encoding="utf-8")
            (clip_dir / "title_options.txt").write_text("\n".join(metadata["title_options"]), encoding="utf-8")
            (clip_dir / "cover_text.txt").write_text(metadata["cover_text"], encoding="utf-8")

            exported.append({
                "clip_index": index,
                "dir": str(clip_dir),
                "video": str(dest_video),
                "subtitle": str(dest_subtitle),
            })
            summary_lines.append(f"- clip_{index:02d}: {dest_video.name}")

        (publish_dir / "README.md").write_text("\n".join(summary_lines) + "\n", encoding="utf-8")
        (publish_dir / "qc_report.json").write_text(json.dumps(qc_report, ensure_ascii=False, indent=2), encoding="utf-8")

        for platform in context.project.get("target_platforms", []):
            platform_dir = publish_dir / platform
            platform_dir.mkdir(parents=True, exist_ok=True)
            for item in exported:
                platform_clip_dir = platform_dir / Path(item["dir"]).name
                if platform_clip_dir.exists():
                    shutil.rmtree(platform_clip_dir)
                shutil.copytree(item["dir"], platform_clip_dir)

                base_meta = json.loads((platform_clip_dir / "metadata.json").read_text(encoding="utf-8"))
                variant = self._platform_variant(platform, base_meta)
                (platform_clip_dir / "platform_variant.json").write_text(json.dumps(variant, ensure_ascii=False, indent=2), encoding="utf-8")
                (platform_clip_dir / "platform_title.txt").write_text(variant["title"], encoding="utf-8")
                (platform_clip_dir / "platform_description.txt").write_text(variant["description"], encoding="utf-8")
                (platform_clip_dir / "platform_hashtags.txt").write_text(" ".join(variant["hashtags"]), encoding="utf-8")

        manifest_path = publish_dir / "export_manifest.json"
        manifest_path.write_text(json.dumps({"clips": exported}, ensure_ascii=False, indent=2), encoding="utf-8")
        context.store.register_artifact(project_id, "publish_export", str(publish_dir))
        context.store.register_artifact(project_id, "export_manifest", str(manifest_path))
        return {"exported_clips": len(exported), "publish_dir": str(publish_dir), "manifest_path": str(manifest_path)}
