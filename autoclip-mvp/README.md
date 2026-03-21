# AutoClip MVP

一个面向 **多智能体协作自动剪辑** 的 MVP 工程骨架，技术栈按你的要求落成：

- **FastAPI**：API 与任务入口
- **ComfyUI**：本地视觉生成/封面/B-roll 增强
- **云 API**：内容理解、金句提取、标题与封面提示词生成
- **FFmpeg**：转码、裁切、导出
- **faster-whisper**：本地转写（也支持 mock）

> 这是第一版可扩展骨架，目标是：先跑通“上传/登记视频 → 转写 → 选片段 → 粗剪 → 生成封面任务 → 质检”的闭环。

---

## 1. 当前已实现能力

### API
- `GET /health`
- `GET /health`
- `GET /api/dashboard/summary`
- `GET /api/dashboard/projects`
- `GET /api/dashboard/tasks`
- `GET /api/projects`
- `GET /api/projects/{project_id}`
- `POST /api/projects`：用本地视频路径创建项目
- `POST /api/projects/upload`：上传视频创建项目
- `POST /api/projects/{project_id}/run`：启动自动剪辑任务
- `GET /api/tasks/{task_id}`：查看任务状态

### 多 Agent 流程
- `IngestAgent`：探测视频元数据
- `TranscriptAgent`：本地/Mock 转写，产出 transcript.json + subtitles.srt
- `StoryAgent`：调用云 API 做内容理解（无 key 时自动 fallback）
- `ClipPlannerAgent`：生成 clip plan
- `EditorAgent`：调用 FFmpeg 裁切短视频片段 + 对应字幕
- `VisualAgent`：给 ComfyUI 提交封面任务、轮询结果并回收封面图片
- `MetadataAgent`：自动生成标题候选、描述、hashtags、封面文案
- `QCAgent`：检查视频与字幕产物是否完整
- `ExportAgent`：自动整理发布目录，按 clip 和平台打包成片、字幕、标题、描述和封面
- `ReportAgent`：自动生成项目总览报告，汇总 clip、封面、QC、发布目录

---

## 2. 推荐目录结构

项目运行后会在 `data/projects/<project_id>/` 下生成：

- `artifacts/source_metadata.json`
- `transcripts/transcript.json`
- `transcripts/subtitles.srt`
- `artifacts/story.json`
- `artifacts/clip_plan.json`
- `clips/clip_01.mp4`
- `clips/clip_01.srt`
- `clips/clips_manifest.json`
- `visuals/cover_jobs.json`
- `visuals/cover_01.png`
- `artifacts/publish_package.json`
- `publish/clip_01/*`
- `publish/<platform>/clip_01/*`
- `reports/qc_report.json`
- `reports/project_summary.json`
- `reports/project_summary.md`
- `data/watcher-state.json`
- `data/video-index.json`
- `D:\视频\processed\*`（watcher 自动归档）

---

## 3. 快速开始

### 3.1 一键初始化（Windows PowerShell）

```powershell
.\bootstrap.ps1
```

它会自动：
- 检查 / 安装 Python 3.11
- 检查 / 安装 FFmpeg
- 创建 `.venv`
- 安装 `requirements.txt`
- 生成 `.env`

### 3.2 手动安装依赖

```bash
pip install -r requirements.txt
```

### 3.3 配置环境变量

复制 `.env.example` 后按需设置：

- `APP_LLM_API_KEY`：云端模型 API key
- `APP_LLM_BASE_URL`：OpenAI 兼容接口地址
- `APP_LLM_MODEL`：使用的模型名
- `APP_COMFYUI_BASE_URL`：ComfyUI API 地址
- `APP_TRANSCRIBE_MODE`：`mock` 或 `local`

如果先想把系统跑起来，建议第一步用：

```env
APP_TRANSCRIBE_MODE=mock
```

如果本机已装好 whisper 环境，则切到：

```env
APP_TRANSCRIBE_MODE=local
```

### 3.4 启动服务

```bash
uvicorn app.main:app --reload --app-dir .
```

Windows PowerShell 推荐：

```powershell
.\start.ps1
```

---

## 4. 使用示例

### 4.1 用本地路径创建项目

```bash
curl -X POST http://127.0.0.1:8000/api/projects \
  -H "Content-Type: application/json" \
  -d '{
    "title": "AI口播切条测试",
    "source_video_path": "D:/videos/demo.mp4",
    "clip_style": "talking-head",
    "target_platforms": ["douyin", "xiaohongshu"]
  }'
```

### 4.2 启动任务

```bash
curl -X POST http://127.0.0.1:8000/api/projects/<project_id>/run \
  -H "Content-Type: application/json" \
  -d '{
    "clip_count": 3,
    "target_clip_seconds": 60,
    "vertical": true
  }'
```

### 4.3 查看任务状态

```bash
curl http://127.0.0.1:8000/api/tasks/<task_id>
```

### 4.4 查看总看板汇总

```bash
curl http://127.0.0.1:8000/api/dashboard/summary
```

### 4.5 查看最近项目列表

```bash
curl http://127.0.0.1:8000/api/dashboard/projects?limit=20
```

---

## 5. ComfyUI 接入说明

当前工程里已经带了一个工作流模板：

- `app/workflows/comfyui/cover_basic.template.json`

你需要把里面的：

- `put-your-checkpoint-here.safetensors`

替换成你本机 ComfyUI 可用的 checkpoint 名称。

当前 VisualAgent 的策略是：
- 先让云端模型给出封面 `positive_prompt` / `negative_prompt`
- 再把 prompt 填充进 ComfyUI workflow
- 调用 `/prompt` 提交任务
- 用 `/history/{prompt_id}` 轮询结果
- 再通过 `/view` 把图片回收到本项目的 `visuals/cover_01.png`
- 最终随发布目录一起导出

---

## 6. 云 API 设计

当前按 **OpenAI 兼容接口** 实现，主要用在三件事：

1. `analyze_story()`：内容理解
2. `plan_clips()`：切片规划
3. `build_cover_prompt()`：封面提示词生成

如果没配 key：
- 系统会自动 fallback 到本地启发式规则
- 仍然能跑完整条流水线
- 只是内容理解和切片质量会弱很多

---

## 7. 适合下一步继续加的能力

### 很适合马上加
- 人脸跟踪/主体自动裁切
- B-roll 生成与插入
- Web 前端管理台
- ComfyUI 成品封面回收
- 真正的平台发布接口接入

### 再下一步
- Redis / Celery 真异步队列
- PostgreSQL 持久化任务
- 任务重试 / 幂等控制
- 审核流
- 自动发布

---

## 8. 我建议的开发顺序

1. 先用 mock 模式跑通全链路
2. 切到本地 faster-whisper
3. 接通真实云 API
4. 调通 ComfyUI 封面生成
5. 再加 B-roll 与字幕烧录
6. 最后做运营后台与发布系统

---

## 9. 当前 MVP 的定位

这不是最终生产系统，而是一个 **可以继续往上长** 的最小可行底座。

它已经解决了这些关键问题：
- 多 Agent 分工结构定下来了
- 本地/云混合路由有了
- ComfyUI 已接入到流水线里
- 项目、任务、产物都有持久化
- 后面可以直接加前端和任务队列
