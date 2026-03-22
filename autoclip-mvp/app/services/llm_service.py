from __future__ import annotations

import json
from textwrap import shorten
from typing import Any

import requests


class LLMService:
    def __init__(self, base_url: str, api_key: str, model: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model

    @property
    def available(self) -> bool:
        return bool(self.api_key)

    def analyze_story(self, transcript_text: str, metadata: dict[str, Any]) -> dict[str, Any]:
        if not self.available:
            return self._fallback_story(transcript_text, metadata)

        prompt = (
            "你是短视频策划 agent。请根据给定转写内容输出 JSON，字段包括: "
            "summary, audience, hooks(数组), themes(数组), cta, risks(数组)。"
            "不要输出 markdown。"
        )
        user_content = {
            "metadata": metadata,
            "transcript": transcript_text[:12000],
        }
        response = self._chat_json(prompt, user_content)
        return response or self._fallback_story(transcript_text, metadata)

    def plan_clips(
        self,
        transcript_segments: list[dict[str, Any]],
        story: dict[str, Any],
        clip_count: int,
        target_seconds: int,
    ) -> dict[str, Any]:
        if not self.available:
            return self._fallback_clip_plan(transcript_segments, story, clip_count, target_seconds)

        prompt = (
            "你是视频剪辑规划 agent。请根据转写分段与内容摘要，输出 JSON，字段: clips。"
            "clips 是数组，每项必须包含 title, summary, score, start, end, hook, platform_notes。"
            f"目标输出 {clip_count} 条，单条时长尽量接近 {target_seconds} 秒。"
        )
        user_content = {
            "story": story,
            "segments": transcript_segments[:200],
        }
        response = self._chat_json(prompt, user_content)
        if response and isinstance(response.get("clips"), list):
            return response
        return self._fallback_clip_plan(transcript_segments, story, clip_count, target_seconds)

    def build_cover_prompt(self, clip: dict[str, Any], project_title: str) -> dict[str, str]:
        if not self.available:
            return {
                "positive_prompt": f"cinematic cover, bold chinese headline style, {project_title}, {clip.get('title', '')}, tech business visual, high contrast",
                "negative_prompt": "blurry, watermark, low quality, extra hands, distorted face, text artifacts",
            }

        prompt = (
            "你是封面设计 agent。请根据短视频主题输出 JSON，字段: positive_prompt, negative_prompt。"
            "要求适合科技商业中文短视频封面。"
        )
        user_content = {"project_title": project_title, "clip": clip}
        response = self._chat_json(prompt, user_content)
        if response and response.get("positive_prompt"):
            return response
        return {
            "positive_prompt": f"cinematic cover, {clip.get('title', '')}, business tech, premium social video thumbnail",
            "negative_prompt": "blurry, watermark, low quality",
        }

    def build_publish_package(
        self,
        project_title: str,
        story: dict[str, Any],
        clips: list[dict[str, Any]],
        target_platforms: list[str],
    ) -> dict[str, Any]:
        if not self.available:
            return self._fallback_publish_package(project_title, story, clips, target_platforms)

        prompt = (
            "你是短视频运营 agent。请根据项目主题和 clip 列表输出 JSON，字段: clips。"
            "每个 clip 需要包含 clip_index, title_options(数组), description, hashtags(数组), cover_text。"
            "不要输出 markdown。"
        )
        user_content = {
            "project_title": project_title,
            "story": story,
            "target_platforms": target_platforms,
            "clips": clips,
        }
        response = self._chat_json(prompt, user_content)
        if response and isinstance(response.get("clips"), list):
            return response
        return self._fallback_publish_package(project_title, story, clips, target_platforms)

    def _normalize_message_content(self, content: Any) -> str | None:
        if isinstance(content, str):
            text = content.strip()
        elif isinstance(content, list):
            parts: list[str] = []
            for item in content:
                if isinstance(item, str):
                    parts.append(item)
                    continue
                if not isinstance(item, dict):
                    continue
                text_value = item.get("text") or item.get("content")
                if isinstance(text_value, str) and text_value.strip():
                    parts.append(text_value.strip())
            text = "\n".join(parts).strip()
        else:
            return None

        if not text:
            return None

        if text.startswith("```"):
            lines = text.splitlines()
            if len(lines) >= 3:
                text = "\n".join(lines[1:-1]).strip()

        return text or None

    def _chat_json(self, system_prompt: str, payload: dict[str, Any]) -> dict[str, Any] | None:
        try:
            response = requests.post(
                f"{self.base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.model,
                    "temperature": 0.3,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
                    ],
                },
                timeout=60,
            )
            response.raise_for_status()
            data = response.json()
            message = data["choices"][0]["message"]
            content = self._normalize_message_content(message.get("content"))
            if not content:
                return None
            return json.loads(content)
        except Exception:
            return None

    def _fallback_story(self, transcript_text: str, metadata: dict[str, Any]) -> dict[str, Any]:
        sample = shorten(transcript_text.replace("\n", " "), width=240, placeholder="...")
        return {
            "summary": sample or "视频内容摘要待云端模型补全。",
            "audience": "适合知识类、口播类、商业类短视频受众。",
            "hooks": [
                "先给结论，再展开过程。",
                "强调一个反常识点。",
                "在前 3 秒提出收益或问题。",
            ],
            "themes": [metadata.get("clip_style", "talking-head"), "automation", "content"],
            "cta": "结尾补一句行动建议或关注理由。",
            "risks": ["当前为本地 fallback，总结质量依赖云端模型会更高。"],
        }

    def _fallback_clip_plan(
        self,
        transcript_segments: list[dict[str, Any]],
        story: dict[str, Any],
        clip_count: int,
        target_seconds: int,
    ) -> dict[str, Any]:
        if not transcript_segments:
            return {"clips": []}

        total_segments = len(transcript_segments)
        clip_count = max(1, min(clip_count, total_segments))
        base_size = total_segments // clip_count
        remainder = total_segments % clip_count

        clips = []
        cursor = 0
        for index in range(clip_count):
            chunk_size = base_size + (1 if index < remainder else 0)
            chunk = transcript_segments[cursor : cursor + chunk_size]
            if not chunk:
                continue
            cursor += chunk_size
            start = chunk[0]["start"]
            end = chunk[-1]["end"]
            text = " ".join(item["text"] for item in chunk).strip()
            clips.append(
                {
                    "title": shorten(text, width=28, placeholder="...") or f"高价值片段 {len(clips) + 1}",
                    "summary": shorten(text, width=120, placeholder="..."),
                    "score": max(70, 90 - len(clips) * 5),
                    "start": start,
                    "end": end,
                    "hook": (story.get("hooks") or ["前 3 秒直接说重点"])[0],
                    "platform_notes": f"适合 9:16 竖屏，建议时长约 {max(1, int(end - start))} 秒，开头加标题字卡。",
                }
            )
        return {"clips": clips}

    def _fallback_publish_package(
        self,
        project_title: str,
        story: dict[str, Any],
        clips: list[dict[str, Any]],
        target_platforms: list[str],
    ) -> dict[str, Any]:
        summary = story.get("summary") or project_title
        package = []
        for index, clip in enumerate(clips, start=1):
            base_title = clip.get("title") or f"片段 {index}"
            package.append(
                {
                    "clip_index": index,
                    "title_options": [
                        base_title,
                        f"{project_title}｜{base_title}",
                        f"{base_title}（第{index}条）",
                    ],
                    "description": f"{summary}\n\n亮点：{clip.get('summary') or base_title}\n行动建议：{story.get('cta') or '关注我，继续看后续内容。'}",
                    "hashtags": ["#自动化", "#AI", "#短视频", *[f"#{item}" for item in target_platforms[:2]]],
                    "cover_text": shorten(base_title, width=18, placeholder="..."),
                }
            )
        return {"clips": package}
