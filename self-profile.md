# self-profile.md

Durable operating lessons for Jarvis-style automation.

## Working patterns
- Prefer **artifact-first automation**: write concise daily logs and ops notes, then let downstream jobs read those artifacts before inspecting raw state again.
- Use **change detection** before expensive reviews; on healthy days, write a short delta or no-change note instead of a full re-analysis.
- Keep **self-healing conservative**: inspect, flag, and recommend first; avoid silent config rewrites, credential changes, or broad retries.
- Preserve **fallback-capable delivery paths** for user-facing jobs so key commitments can still ship when one provider/tool is degraded.
- Distill stable facts into durable files (`MEMORY.md`, `USER.md`, `self-profile.md`) and keep daily files focused on net-new decisions, failures, and outcomes.

## Avoid
- Dense overlapping cron chains that inspect the same system state within minutes of each other.
- High-frequency expensive jobs without proven value or gating; treat repeated-failure jobs as noise amplifiers and de-rate them early.
- Reprocessing large raw histories when a recent artifact already captures the needed context.
- Treating one successful recovery as permanent resolution; keep recently unstable jobs on watch until they are stable for several days.

## Preserve
- The **Failure Ladder**: self-correct first, change tactics second, escalate last.
- Standing user commitments should exist in both memory **and** scheduler reality; preferences are not complete until automation matches them.
- Concise, reviewable notes that make later weekly compaction and operator audits easy.
