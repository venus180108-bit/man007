# 架构说明

## 总体思路

不要做“agent 群聊”，要做 **有状态的流水线**。

```text
API / Scheduler
    ↓
Pipeline Orchestrator
    ↓
[Ingest] -> [Transcript] -> [Story] -> [Planner] -> [Editor] -> [Visual] -> [Metadata] -> [QC] -> [Export] -> [Report]
    ↓
Project Artifacts + Task State
```

## 模块职责

### IngestAgent
- 读取视频路径
- 探测时长、分辨率、源文件信息
- 输出 `source_metadata.json`

### TranscriptAgent
- 本地转写 / sidecar 字幕读取 / mock
- 输出 `transcript.json` 与 `subtitles.srt`

### StoryAgent
- 用云 API 生成内容摘要、主题、hooks、CTA
- 输出 `story.json`

### ClipPlannerAgent
- 决定切哪些片段
- 输出 `clip_plan.json`

### EditorAgent
- 调 FFmpeg 切出 clip
- 生成 clip 对应字幕
- 输出 `clips_manifest.json`

### VisualAgent
- 为每条 clip 生成封面 prompt
- 提交 ComfyUI 工作流
- 输出 `cover_jobs.json`

### MetadataAgent
- 基于 story + clips 生成发布素材包
- 自动输出标题候选、描述、hashtags、封面文案
- 输出 `publish_package.json`

### QCAgent
- 检查片段文件是否存在、是否过短
- 输出 `qc_report.json`

### ExportAgent
- 把成片、字幕、标题、描述、hashtags、封面打包到 `publish/`
- 同时按平台复制一份到 `publish/<platform>/`
- 为每个平台生成 `platform_title.txt` / `platform_description.txt` / `platform_variant.json`
- 输出 `export_manifest.json`

### ReportAgent
- 汇总项目级别的 clips、封面、QC、发布目录信息
- 输出 `project_summary.json` 与 `project_summary.md`

### Dashboard API
- 提供 `/api/dashboard/summary` 汇总全局项目、任务、clip、封面统计
- 提供 `/api/dashboard/projects` 和 `/api/dashboard/tasks` 供前端看板直接读取

## 为什么这样拆

### 1. 可替换
- 转写能从 mock 换成 faster-whisper
- 云 API 能从 OpenAI-compatible 换成 Claude/Gemini 网关
- Visual 可以从封面图扩展到 B-roll 和视频增强

### 2. 可观察
每一步都有独立产物和 step_result，方便定位失败点。

### 3. 可扩展
下一版接入 Redis/Celery/Postgres 时，不需要推翻 Agent 结构。

## 下一版建议

### V2
- Redis + Celery
- PostgreSQL
- `/history` 回收 ComfyUI 结果
- 字幕烧录
- 多平台导出模板

### V3
- 前端审核台
- 多租户项目管理
- 自动发布
- 运营指标面板
