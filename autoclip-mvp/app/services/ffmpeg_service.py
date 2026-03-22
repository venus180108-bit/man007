from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any


class FFmpegService:
    def __init__(self, ffmpeg_bin: str = "ffmpeg", ffprobe_bin: str = "ffprobe") -> None:
        self.ffmpeg_bin = ffmpeg_bin
        self.ffprobe_bin = ffprobe_bin

    def _run(self, args: list[str]) -> subprocess.CompletedProcess[str]:
        return subprocess.run(args, check=True, capture_output=True, text=True)

    def probe(self, media_path: str | Path) -> dict[str, Any]:
        result = self._run(
            [
                self.ffprobe_bin,
                "-v",
                "quiet",
                "-print_format",
                "json",
                "-show_streams",
                "-show_format",
                str(media_path),
            ]
        )
        payload = result.stdout or ""
        if not payload.strip():
            stderr = (result.stderr or "").strip()
            raise RuntimeError(f"ffprobe returned empty output for {media_path}. {stderr}".strip())
        try:
            return json.loads(payload)
        except json.JSONDecodeError as exc:
            preview = payload[:500]
            raise RuntimeError(f"ffprobe returned invalid JSON for {media_path}: {preview}") from exc

    def extract_audio(self, video_path: str | Path, output_audio_path: str | Path) -> str:
        output_path = Path(output_audio_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        self._run(
            [
                self.ffmpeg_bin,
                "-y",
                "-i",
                str(video_path),
                "-vn",
                "-acodec",
                "pcm_s16le",
                "-ar",
                "16000",
                "-ac",
                "1",
                str(output_path),
            ]
        )
        return str(output_path)

    def cut_clip(
        self,
        video_path: str | Path,
        output_path: str | Path,
        start_seconds: float,
        end_seconds: float,
        vertical: bool = True,
    ) -> str:
        output = Path(output_path)
        output.parent.mkdir(parents=True, exist_ok=True)
        duration = max(end_seconds - start_seconds, 1.0)
        cmd = [
            self.ffmpeg_bin,
            "-y",
            "-ss",
            f"{start_seconds:.2f}",
            "-i",
            str(video_path),
            "-t",
            f"{duration:.2f}",
        ]
        if vertical:
            cmd += ["-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920"]
        cmd += ["-c:v", "libx264", "-preset", "veryfast", "-c:a", "aac", str(output)]
        self._run(cmd)
        return str(output)

    def burn_subtitles(self, video_path: str | Path, subtitle_path: str | Path, output_path: str | Path) -> str:
        output = Path(output_path)
        output.parent.mkdir(parents=True, exist_ok=True)
        subtitle_filter_path = str(Path(subtitle_path).resolve()).replace('\\', '/').replace(':', '\\:')
        self._run(
            [
                self.ffmpeg_bin,
                "-y",
                "-i",
                str(video_path),
                "-vf",
                f"subtitles='{subtitle_filter_path}'",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-c:a",
                "copy",
                str(output),
            ]
        )
        return str(output)

    def duration_seconds(self, media_path: str | Path) -> float:
        metadata = self.probe(media_path)
        fmt = metadata.get("format", {})
        return float(fmt.get("duration", 0.0) or 0.0)
