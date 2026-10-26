# Checkpoint — Recursos / project grouping and resource alerts
Updated: 2026-10-26 12:50 EDT · Status: IN_PROGRESS

## Done this session
- Saved the user's next authorized scope before compact: group sessions and resource usage by project; alert about old/inactive sessions, possibly forgotten processes and potentially unused Docker workloads. The concrete brief is `docs/tasks/project-groups-alerts/brief.md`. This wave has not been implemented.
- Recursos 0.4.1 remains installed at `~/Applications/Recursos.app`. Its focused CPU, Dark and graph fixes were committed locally as `30dad37`; no push. It passed 49 backend tests and 26 native tests, independent delta review, actual Dark verification and actual menu-to-main interaction.
- The stale 99.7% bug and nine-hour averaging are fixed: authenticated `/api/cpu` provides independent lightweight observations, with a one-second minimum shared-client cache and two-second native polling. A comparable direct/API reading differed by only 0.004 percentage points. Heavy inventory remains on an eight-second visibility policy.
- Native graphs use a real 120-second window, fixed 0–100% axes, gaps and explicit CPU versus GPU/table timestamps. Dark follows macOS. Capture builds restore appearance and use the actual screen scale. The old forced-light capture process was closed and verified gone.
- Only the monitor was restarted. No user agent, shell, browser, VM or simulator was stopped. No automatic budgets, hard CPU caps, session closures or Docker cleanup have been enabled. Backups are recorded in `docs/tasks/live-cpu/installation.json`.

## In progress
- What: New project-grouping and evidence-based alert wave is requested and saved, awaiting the user-requested compact before implementation. Broader prior Beta Increase Contrast/accessibility certification also remains unverified; the focused installed fix is approved.
- Where: Canonical `~/.agents/skills/resource-guard/`; copy in `~/Docs/SaaS/skills-repo/resource-guard/`; new scope under `docs/tasks/project-groups-alerts/`.
- Why paused: The user explicitly requested guardado, then compact, then implementation. This is a sequencing boundary, not missing scope approval.

## Next steps (ordered, actionable)
1. After compact, read this checkpoint, `docs/tasks/project-groups-alerts/brief.md` and `docs/tasks/live-cpu/verification.md`. Load Engram context for resource-guard. Resume the requested work without asking again whether to implement it.
2. Run orchestrator. Prefer codebase-memory discovery; canonical graph project is `Users-elihuvillaraus-.agents-skills-resource-guard` and may need a scoped refresh. Inspect session project/cwd identity, child ownership, coverage and selected-action contracts. Avoid broad home-directory scans.
3. Specify canonical project/worktree identity and disjoint resource aggregation. Keep unknown/shared ownership explicit. Each PID/start contributes own measured CPU once; do not add overlapping agent trees or treat summed RSS as exclusive RAM.
4. Specify alerts using age, observed activity, sample coverage, confidence and configurable thresholds. Decide bounded fresh background session observations with an overhead budget. Do not infer inactivity from old snapshots or observation gaps. Inventory Docker capabilities read-only and distinguish host VM accounting from container accounting.
5. Apply apple-design: ASCII layout, then self-contained HTML in the repo, before native UI code. Produce a reviewed PRD/spec, tests for ownership/coverage and alert false positives, then implementation and native verification. Preserve installed live CPU, Dark and all existing sections/actions.
6. Copy canonical changes into the git mirror, package without caches, save memory and commit locally after appropriate gates. No push or external release. Do not repeat already-green suites without changed code or a new concern.

## Learnings / gotchas
- Session age, PPID 1, a listening port and low CPU do not prove abandonment. A waiting terminal or quiet database may be intentional. Alerts need evidence, time/window and a review path, not automatic closure.
- Existing background sampling measures global CPU only. Session inventory is visibility gated; per-project or inactivity alerts cannot act on stale hidden-window data. Sleep/restart gaps do not establish hours of inactivity.
- Canonical paths, repositories and worktrees need deliberate grouping. Matching folder names are insufficient. Nested independent agents and shared services must not be double-counted.
- Docker stopped/idle/dangling findings are separate. Do not run prune, delete volumes/images, stop containers or assign all Docker VM cost to one project without explicit evidence and authorization. Container metrics must not be added to their host VM as disjoint host usage.
- CPU process 100% is one core; total-machine 100% is all 18 logical cores here (six Super, twelve Performance; 48 GB RAM). Per-process GPU/core-tier attribution remains unavailable. Preserve Mach timebase 125/3 and the real busy-child regression.
- Refresh and historical presentation share actual window visibility, minimization and occlusion checks; `NSApp.isActive` alone is insufficient. A shared CPU reader must preserve cached timestamps and prevent subsecond clients stealing its baseline.
- Keep system Dark. Never leave an ordinary-looking capture app open; resolve `/tmp` versus `/private/tmp` aliases and verify termination. Use the installed canonical app, not obsolete temporary or 0.4.0 review builds.
- Actions retain fresh PID/start/UID/executable/ancestry checks and protected system/shell/control targets. Lowering priority affects the selected PID, not existing children, and is not a CPU quota. Selected detail is bounded to 128 descendants and must label partial totals.
- App still depends on local Python, not a standalone/notarized distribution. Use the external Swift cache and two jobs; exclude `.build`, bytecode and caches from the skill archive. Vitest always uses test-safe; none was launched in the last wave.

## Blockers
- None after compact. New grouping/alerts need design and technical decisions, which are authorized work, not a reason to ask for the same scope again. Automatic cleanup or quotas were not authorized by this alert request.
- Broader prior Beta accessibility certification is pending and must not be claimed complete. Bandeja/backlog tools are not exposed; no updates were claimed there. No TaskList is in use.

## Key context
- Branch: main · Commit at save start: 30dad37. This checkpoint may be committed separately; use `git log -1` for its hash. No push.
- Related files: `docs/tasks/project-groups-alerts/brief.md`; `docs/tasks/live-cpu/` contains current reports, policy proposal, comparison and installation records; `docs/tasks/semantic-states/` retains the broader prior plan. Evidence is under `docs/evidence/live-cpu/`.
- Memory: Engram #634 records the installed 0.4.1 fix. Older #632/fe70b50 notes about a locked desktop and default 0.3 are superseded. Stats research is #629; precompact semantic plan is #630.
- Related tasks: None. Unrelated untracked `estudio-pantallas/`, `logo-design/`, `parche-cves-2026-10/` and `runtime-patch-audit/` remain untouched.
