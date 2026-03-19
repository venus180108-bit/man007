# Jarvis Memory Mechanism

## Goal
Build a three-layer memory system for OpenClaw so important context does not disappear between chats.

## Layers

### Layer 1 — Micro-Sync
- Schedule: 09:00 / 12:00 / 15:00 / 18:00 / 21:00 Asia/Shanghai
- Purpose: scan recent active sessions and preserve high-value facts before context compaction drops them.
- Write target: `memory/YYYY-MM-DD.md`
- Write rules:
  - append only
  - capture decisions, preferences, commitments, task-state changes, and durable facts
  - skip chatter, duplicates, and low-value noise

### Layer 2 — Daily Sync
- Schedule: every day 23:00 Asia/Shanghai
- Purpose: review the day and create a concise archival summary.
- Write target: `memory/YYYY-MM-DD.md`
- Write rules:
  - append only
  - summarize, do not dump transcripts
  - merge duplicate items into a cleaner daily summary block

### Layer 3 — Weekly Compound
- Schedule: Sunday 22:00 Asia/Shanghai
- Purpose: review the past 7 days and update `MEMORY.md`.
- Write rules:
  - keep only durable information
  - deduplicate and replace outdated facts
  - preserve user profile, working style, recurring tasks, and stable preferences

## Self-Evolution Loop

### 23:30 — self-monitor
- Produce an operational summary in `memory/ops/YYYY-MM-DD-monitor.md`
- Check recent cron runs and notable failures

### 23:35 — self-healer
- Review failures and write actions/suggestions to `memory/ops/YYYY-MM-DD-healer.md`
- Safe actions only: reduce noise, mark suspicious jobs, suggest remediation
- Do not silently rewrite core config

### 23:40 — self-optimizer
- Write efficiency notes to `memory/ops/YYYY-MM-DD-optimizer.md`
- Focus on token efficiency, scheduling, and duplicate-work reduction

### Sunday 22:30 — self-learner
- Update `self-profile.md` with durable lessons about what scheduling/memory patterns work best

## Shared Memory
- File: `shared-memory.md`
- Use only for cross-agent decisions, instructions, and config changes
- Do not place private user details there unless explicitly intended for sharing

## Version Control
- 23:50 Asia/Shanghai daily
- Commit memory-related changes to git so history is auditable and reversible

## Notes
- Prefer isolated cron jobs for precise scheduling and clean history.
- Use the main session only when a task truly needs ongoing conversation context.
- Gateway must be running for cron jobs to execute.
- Gateway service is not yet installed on this machine, so persistence across reboot depends on the gateway being started again.
