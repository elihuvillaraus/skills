# Recursos: explain and recover resource use
Rigor Tier: Beta

## Mission
The owner can understand actual CPU capacity, identify which agent or descendant consumes resources, inspect hardware utilization, and select scoped actions to recover resources.

## Design
Retain SwiftUI/AppKit table, sidebar, bounded GeometryReader layout and inspector. Add Agentes beside Claude; all-provider sessions with provider/project/terminal. Add Hardware view for per-core bars and topology, GPU availability and RAM. Add capacity bar and core equivalents in CPU rows/inspector. Add Optimizar toolbar sheet with unchecked candidate actions, effects and explicit selected execution. Details on demand keep overview within existing height.

```text
Recursos | Resumen                  Buscar    [Optimizar] [Actualizar]
Resumen  | CPU equipo / RAM / Swap / Carga
Agentes  | CPU history            [Hardware: 18 núcleos >]
Claude   | Tarea       CPU núcleos    % equipo   RAM    PID
Hardware | Blender       3.84         21.35%    1.3 GB
         | Inspector: CPU propia / hijos / observación / servicios
         | Optimizar: [ ] candidate + measured effect; [Aplicar selección]
```
See review.html for HTML composition. This evolves the installed app, not a separate product.

## Research summary
Existing Python engine serves authenticated local state and scoped actions; native app decodes this state. Process rows use ps smoothed CPU, tree aggregation hides the cause. Use libproc cumulative Mach CPU ticks converted with mach_timebase_info per PID for interval deltas (identity keyed PID/start), Mach per-processor ticks for actual core bars. sysctl exposes topology names/counts; do not map per-core array indices to cluster labels without evidence. GPU capabilities must be discovered and reported honestly; never infer per-process GPU from CPU. Avoid polling privileged tools. Existing queue, browser and simulator controls preserved.

## Stories and ownership
US1 engine: scripts/recursos.py and scripts/test_recursos.py. Normalize and attribute CPU, all agent detection, process detail, safe actions and optimization candidates. US2 native: native/Sources/*.swift and native/Tests/*.swift. Decode additions, hardware view, agents, inspector and optimizer sheet. Parallelizable after shared contract below.

## Assumptions
Only same-user agent trees may receive newly introduced actions. Staleness is evidence for review, never proof of abandonment. No password prompts, purge or disabling macOS services. Read-only process inspection is local. GPU/core-type process attribution can legitimately be unavailable, with specific explanation and no fabricated number. Existing optional JSON fields maintain compatibility; update local engine during installation.

## Acceptance
- 384.3 CPU on 18 cores shows 3.843 equivalents and 21.35% capacity; dynamic denominator.
- Per-core bars reflect tick deltas, not divided aggregate. Cluster names/counts from actual hardware; no guessed mapping.
- Agent adapters identify Claude, Codex, OpenCode, Copilot (including gh copilot) without counting generic gh or nested CLI wrappers twice.
- Selected session exposes own vs descendants CPU/RSS, observation window/method, cumulative CPU time where accessible, child names/identities/ports, evidence-based activity status. Age explicitly means process lifetime. No assertion old=unused.
- Optimization has no selected defaults; targets existing safe actions plus explicit agent/session or specific descendant termination/reduced priority. Revalidate identity, ownership, relationship and protected processes immediately before action. Show individual success/failure and refresh afterwards; no misleading estimated RAM recovered.
- GPU hardware reading or precise unavailable status visible. Per-process GPU and core type attribution limitations visible. RAM occupied/cache caveat, compression/swap retained.
- Tests cover interval baseline, PID reuse, nested agents, unrelated child rejection, stale identity, normalization, selected-action payloads. Native captures include overview, agents/details, hardware, optimizer in real app. Keyboard/search/pause retained.

## Contracts (SPEC_DONE)
Snapshot adds optional agents:[ProcessRecord], optimization:[OptimizationCandidate]. system adds optional per_core:[Double?], core_groups:[CoreGroup {name:String,cores:Int}], gpu:GPUMetric {percent:Double?,status:String}, measurement:String.
ProcessRecord adds provider:String?, own_cpu:Double?, children_cpu:Double?, cpu_seconds:Double?, cpu_method:String?, observed_seconds:Double?, activity:String?, descendants:[ProcessChild]?, ports:[String]?. Existing cpu remains numeric fallback ps reading when baseline unavailable; cpu_method must distinguish. Descendants contain pid,ppid,start,name,cpu,rss_bytes,age,state,command (executable only), cpu_method and optional ports; never arbitrary prompts/env. agent command sanitized. Unknown/null metrics remain unavailable.
GET /api/detail?pid=PID&start=URLENCODED returns enriched current process with detail fields (authentication and input validation preserved); only detected agent roots, or top process for read-only inspection. Cache bounded; on-demand ports via lsof with timeout, no system-wide ports scan every refresh.
POST /api/action extends kind with agent (pid/start) and agent-child (pid/start, owner_pid/owner_start); priority (same identity and owner restriction; os.setpriority to10 only, never escalation). Agent detection and all ownership/ancestry/protected checks repeated server-side. SIGTERM only for new agent actions; report requested, no silent force kill; explicit termination dialog mentions unsaved work. Existing browser/test action behavior preserved. No shell execution.
OptimizationCandidate: id,title,reason,effect,payload dictionary (kind and identity), selected false in UI. Candidates are reviewable browsers, external tests, idle-test simulators and agent sessions with evidence; no action automatically chosen on age. Sheet applies chosen payloads sequentially, shows per-target result (partial failures do not erase successes), then refreshes. No duplicate targets, active Maestro blocks.
No DB, migrations, flags, cloud calls, deploy or GitHub issue involved. Assumed Decisions: none; unavailable telemetry is explicitly reported within requested scope.

## Required review resolutions
- Priority is changed to max(current nice,10), never raised. Test existing nice15/19 unchanged.
- Each process keeps cpu_method. Tree is interval-based only if every included process has the same observation baseline/window; otherwise mark mixed/fallback, expose that caveat. New children lacking baseline do not become measured zero. Disappeared children are no longer attributed; display live-tree scope, not historical task accounting.
- Agent close sends SIGTERM to root only, deliberately does not recursively kill unrelated nested sessions. Child close sends SIGTERM to the selected descendant only. Neither force kills. Effect text names that exact scope. Root shutdown may itself cause application cleanup; report requested, verify on next refresh.
- Protected new targets: PID<=1, current process and its ancestors (app/engine/control chain), terminal/session host shells, independently detected nested agent roots (child actions), macOS services, different UID. Agent-child requires current root PID/start and ancestry; generic descendant action never targets a nested agent root. Same-user agents only. Existing browser/test paths remain separately validated. Tests cover each boundary.
- Detail endpoints are read-only and bounded by process identity; paths/command prompts/env are never exposed. Cache scoped to live identity and observation samples pruned to live PIDs.

## Native validation adapter
Playwright does not operate AppKit windows. Validate native flows through accessibility/actual controls plus ScreenCaptureKit current-process window captures; Playwright remains applicable to the existing complementary web panel. Browser-only mobile/cookie/DB rules do not establish native functionality. No fabricated browser verification of SwiftUI.
