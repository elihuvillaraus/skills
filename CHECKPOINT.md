# Checkpoint — Recursos macOS / resource-guard
Updated: 2026-10-25 13:44 · Status: DONE

## Done this session
- Implemented and installed Recursos0.3.0 at ~/Applications/Recursos.app, fully native SwiftUI/AppKit, preserving existing controls and the shared Python engine/Vitest queue.
- CPU rows show dynamic machine-normalized utilization and core equivalents. Hardware shows actual per-core Mach deltas, real topology6 Super+12Performance, optional globalGPU, RAM/compression/swap.
- Agents detect Claude, Codex, OpenCode and Copilot signatures. Inspector exposes own vs children CPU/RSS, accumulated CPU, sampling windows/methods, independent exact reading timestamps, last observed significant CPU, sanitized workload labels, TCP listeners, descendant identities and protected-action reasons.
- Optimizar presents unchecked targets identified by provider/project/terminal/PID. Same-PID actions are mutually exclusive. Existing test/browser/simulator controls remain. New agent actions use root-only or selected-child SIGTERM, checked ownership/identity/ancestry/protection, and priority that never raises an existing nice value.
- Actual native interaction verified navigation, Hardware, PID search/detail, pause, optimizer selection/confirmation/results. Only dedicated temporary fixturePID15225 was stopped; ps confirmed disappearance. No production session was closed. Seven actual own-window captures preserved; independent code/backend/visual reviews approved after concrete fixes.
- Final complete Python suite27 passed in25.566s; Swift11 passed. Local release signature verified. Installed app includes exact current engine; previous app backed up at ~/Library/Application Support/resource-guard/backups/Recursos-20261025-134231.app. App opened and confirmed receiving real data.
- Canonical source ~/.agents/skills/resource-guard; mirror Docs/SaaS/skills-repo/resource-guard. Delivery review HTML docs/tasks/attribution/delivery.html; source contracts/reports and evidence retained. Local skill package ~/Downloads/resource-guard.skill updated. No push/deploy/external publication authorized or performed.

## In progress
- What: None for the requested implementation wave.
- Where: Installed local app and canonical skill; source mirrored to skills-repo.
- Why paused: Not paused; requested wave delivered.

## Next steps (ordered, actionable)
1. Open Recursos or run recursos app. Hardware contains per-core bars/GPU; Agentes and Claude offer selected process inspection; Optimizar requires explicit target selection.
2. For future changes, edit ~/.agents/skills/resource-guard first, validate, then copy to the git mirror. Do not push without explicit approval.

## Learnings / gotchas
- Critical: proc_pid_rusage user/system counters on this Mac are Mach ticks, not nanoseconds. Apply mach_timebase_info (125/3 here) before seconds. The original mock-only delta tests missed a41.6667x undercount; the real busy-child regression now compares getrusage and ps TIME. Never remove this check.
- Per-process readings and tree totals refer to live process inventories with sequential reads, not atomic full-task accounting. Exited children disappear; unreadable/new identities use explicit ps fallback, mixed trees marked. RSS is not exclusive RAM.
- Detail and table are separate timestamped measurements; inspector totals and own/child attribution use one detail record. Significant CPU history records CPU, not user interaction; PID/start keys prune to live identities. Age and PPID1 cannot prove abandonment or reconstruct a previous owner.
- Cold cwd queries must be batched into one bounded lsof call and missing results cached; per-root sequential lsof could exceed the native request timeout. Observed cold snapshot9.105s under heavy load. No root/powermetrics prompt or privileged helper.
- Actual topology is6 Super+12Performance, not assumed Efficiency cores. Mach per-core indices are not mapped to tiers. GlobalGPU IORegistry keys are optional. Per-processGPU, per-GPU-core utilization and process-to-CPU-tier attribution remain explicitly unavailable.
- Protected login shells include -zsh/-bash/-sh. New close actions are SIGTERM only and root-only or selected-child-only; descendants may continue. Existing queue/test/browser behavior remains separate.
- Keep GeometryReader containment and native Table flexible height. Debug own-window captures use ScreenCaptureKit, not screen-global permissions; capture helper dismisses its sheet before exit. A debug NSTableView reentrancy warning was logged; no release crash observed.
- Swift build cache ~/Library/Caches/resource-guard/swift-build. Build uses nice10/two jobs and refuses existing output. Local ad-hoc signing and Python dependency remain; no standalone/notarized distribution claim.

## Blockers
- None for local delivery. GPU/process-tier attribution is unavailable telemetry and visibly reported, not fabricated.
- bandeja/backlog tools were not exposed in this runtime; no updates claimed there.

## Key context
- Canonical: ~/.agents/skills/resource-guard/; mirror: ~/Docs/SaaS/skills-repo/resource-guard/.
- App: ~/Applications/Recursos.app; commands ~/.local/bin/recursos and test-safe.
- Reports: docs/tasks/attribution/{PRD.md,judgment.md,backend-report.md,native-report.md,delivery.html}; evidence docs/evidence/screenshots and {python-tests,swift-tests}.txt.
- User screenshots remain private in ~/Library/Application Support/resource-guard/checkpoints/, separate from package evidence.
- Git source commit is recorded by local delivery; no push. Unrelated untracked skill directories remain untouched.
