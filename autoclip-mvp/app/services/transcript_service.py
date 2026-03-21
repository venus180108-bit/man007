from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Any


class TranscriptService:
    def __init__(self, mode: str = "mock", model_name: str = "large-v3") -> None:
        self.mode = mode
        self.model_name = model_name

    def transcribe(self, video_path: str | Path, duration_seconds: float, output_dir: str | Path) -> dict[str, Any]:
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        sidecar = Path(video_path).with_suffix(".srt")
        if sidecar.exists():
            segments = self._parse_srt(sidecar.read_text(encoding="utf-8", errors="ignore"))
        elif self.mode == "local":
            segments = self._transcribe_with_faster_whisper(str(video_path))
        else:
            segments = self._mock_segments(duration_seconds)

        transcript = {"segments": segments, "text": "\n".join(segment["text"] for segment in segments)}
        (output_path / "transcript.json").write_text(self._to_json(transcript), encoding="utf-8")
        (output_path / "subtitles.srt").write_text(self._segments_to_srt(segments), encoding="utf-8")
        return transcript

    def _transcribe_with_faster_whisper(self, video_path: str) -> list[dict[str, Any]]:
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:  # pragma: no cover - optional dependency at runtime
            raise RuntimeError("faster-whisper is not installed. Switch APP_TRANSCRIBE_MODE=mock or install requirements.") from exc

        model = WhisperModel(self.model_name, device="auto", compute_type="int8")
        segments, _info = model.transcribe(video_path, vad_filter=True)
        return [
            {"start": round(segment.start, 2), "end": round(segment.end, 2), "text": segment.text.strip()}
            for segment in segments
            if segment.text.strip()
        ]

    def _mock_segments(self, duration_seconds: float) -> list[dict[str, Any]]:
        total = max(int(math.ceil(duration_seconds)) or 60, 60)
        step = 15
        segments: list[dict[str, Any]] = []
        examples = [
            "开场介绍主题与核心观点。",
            "补充背景信息与上下文。",
            "提出关键冲突点或反常识结论。",
            "展开案例、方法或操作步骤。",
            "总结并给出行动建议。",
        ]
        for index, start in enumerate(range(0, total, step), start=1):
            end = min(start + step, total)
            segments.append({"start": float(start), "end": float(end), "text": examples[(index - 1) % len(examples)]})
        return segments

    def _parse_srt(self, raw: str) -> list[dict[str, Any]]:
        blocks = re.split(r"\n\s*\n", raw.strip())
        segments: list[dict[str, Any]] = []
        for block in blocks:
            lines = [line.strip('\ufeff') for line in block.splitlines() if line.strip()]
            if len(lines) < 2:
                continue
            timecode = lines[1] if "-->" in lines[1] else lines[0]
            text_lines = lines[2:] if "-->" in lines[1] else lines[1:]
            if "-->" not in timecode:
                continue
            start_raw, end_raw = [item.strip() for item in timecode.split("-->")]
            segments.append(
                {
                    "start": self._parse_timestamp(start_raw),
                    "end": self._parse_timestamp(end_raw),
                    "text": " ".join(text_lines).strip(),
                }
            )
        return segments

    def _segments_to_srt(self, segments: list[dict[str, Any]]) -> str:
        rows = []
        for index, segment in enumerate(segments, start=1):
            rows.append(str(index))
            rows.append(f"{self._format_timestamp(segment['start'])} --> {self._format_timestamp(segment['end'])}")
            rows.append(segment["text"])
            rows.append("")
        return "\n".join(rows)

    def rebase_srt(self, segments: list[dict[str, Any]], clip_start: float, clip_end: float) -> str:
        selected = []
        for segment in segments:
            if segment["end"] <= clip_start or segment["start"] >= clip_end:
                continue
            selected.append(
                {
                    "start": max(segment["start"] - clip_start, 0.0),
                    "end": min(segment["end"], clip_end) - clip_start,
                    "text": segment["text"],
                }
            )
        return self._segments_to_srt(selected)

    def _parse_timestamp(self, value: str) -> float:
        hh, mm, rest = value.replace(",", ".").split(":")
        ss, ms = rest.split(".")
        return int(hh) * 3600 + int(mm) * 60 + int(ss) + int(ms.ljust(3, "0")[:3]) / 1000.0

    def _format_timestamp(self, seconds: float) -> str:
        millis = int(round(seconds * 1000))
        hours = millis // 3600000
        millis %= 3600000
        minutes = millis // 60000
        millis %= 60000
        secs = millis // 1000
        millis %= 1000
        return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"

    def _to_json(self, payload: dict[str, Any]) -> str:
        import json

        return json.dumps(payload, ensure_ascii=False, indent=2)
