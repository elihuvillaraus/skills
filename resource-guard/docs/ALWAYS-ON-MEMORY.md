# Checkpoint — Recursos 0.4.1 installed / live CPU and Dark
Updated: 2026-10-26 12:31 EDT · Status: IN_PROGRESS

## Done this session
- Installed the focused CPU, theme and graph fix at `~/Applications/Recursos.app`, version 0.4.1. The ad-hoc signature and bundled engine hash match canonical source. Recoverable backups are listed in `docs/tasks/live-cpu/installation.json`.
- Reproduced the user's disagreement: direct two-second CPU was 21.13%, consistent with Stats 22–26%, while our bar retained 99.7%. The first old API response averaged 32,767 seconds, about nine hours. Both displays intend total-machine CPU; this was a freshness bug, not a per-core explanation.
- Added authenticated `/api/cpu` with a separate reader, lock and minimum one-second cached observation. It never scans processes or calls shell commands. First, failed or long-gap observations are unavailable. The native two-second clock independently launches CPU reads and visibility-gated eight-second inventory reads. Pause, resume and wake invalidate old responses and windows.
- Verified a comparable live interval: direct 28.755% versus API 28.759083% over 2.0047 seconds; absolute difference 0.004 percentage points. No fabricated exact agreement with sequential Stats observations is claimed.
- Replaced compressed overnight graph ranges with a real 120-second window, fixed 0–100% axes, actual gaps and distinct GPU/table timestamps. Preserved all sections and actions. A visible, unminimized and unoccluded main window keeps inventory updating even when another app has focus; hidden panels do not trigger heavy inventory from visibility alone.
- Restored Dark. macOS was already Dark; old capture process PID 83280 retained forced Aqua. Its native Quit action was executed and the PID was verified gone. The regular release opened in actual Dark. No global preference was changed. Captures now restore window appearance with `defer` and use `backingScaleFactor` instead of assuming 2x.
- Independent focused design, code and visual reviews approved the delta. The final backend suite passed 49 tests; final native suite passed 26 tests. Regressions cover long gaps, concurrent clients, invalid/future/stale samples, resume, history range and visible background panels. No timeout was increased and no Vitest was launched.
- The user opened the actual status popover. CUA observed CPU 33.1% at 12:18:55 with a 2.1-second window, real compact histories and controls. Clicking `Abrir Recursos` opened `Resumen`. Keyboard pause/resume also passed. No optimization or shutdown action was executed.
- Restarted only the monitor. No Claude, shell, browser, VM or simulator was terminated. No automatic budgets, hard CPU caps or session closures were enabled. `protection-policy.md` explains the separate opt-in proposal and the fact that lowering priority is not a quota and affects only the selected PID.

## In progress
- What: This focused fix is implemented, reviewed and installed. The broader prior Beta certification still lacks genuine system Increase Contrast and remaining accessibility evidence; do not call the entire original PRD certified.
- Where: Canonical `~/.agents/skills/resource-guard/`; git mirror `~/Docs/SaaS/skills-repo/resource-guard/`; current report `docs/tasks/live-cpu/delivery.html` and `verification.md`.
- Why paused: No blocker to using the installed fix. Broader accessibility QA was not performed or inferred from requested NSAppearance names. The user has not configured or enabled an automatic protection policy.

## Next steps (ordered, actionable)
1. Use `recursos app` or `~/Applications/Recursos.app`. Do not reopen old temporary capture builds or the obsolete 0.4.0 review. After compact, restore CUA documentation and bind the canonical app path.
2. If automatic protection is requested, define explicit budget units, sustained duration, recovery, cooldown, allowed targets and response. Review `docs/tasks/live-cpu/protection-policy.md`. Fresh global CPU does not provide fresh per-agent tree measurements; never act on an old hidden-window inventory.
3. Complete the broader prior Beta's genuine Increase Contrast/accessibility checks with appropriate user authorization and restore any temporary preferences. Obtain updated full-Beta evaluation. The old locked-desktop and menu-opening blockers are resolved. Do not repeat green suites without a code change or new failure.
4. Maintain the real canonical skill, copy it to the git mirror, and package `~/Downloads/resource-guard.skill` without caches. Commit locally only; no push or external release.

## Learnings / gotchas
- CPU process 100% means one core; total-machine 100% means all 18 logical cores here. Keep measurement windows explicit. A shared reader must not let concurrent clients shorten or steal its baseline; cached timestamps must remain original.
- A visible main window is not equivalent to `NSApp.isActive`. Refresh and historical presentation now share actual window visibility, minimization and occlusion checks.
- Capture cleanup must restore appearance even if a process cannot exit. `/tmp` and `/private/tmp` aliases defeated an earlier literal cleanup check. Resolve paths and verify the PID is gone; never leave an unlabeled capture app for ordinary use.
- The machine has six Super and twelve Performance cores, 48 GB RAM. Per-process GPU/core-tier attribution remains unavailable. Memory pressure requires a checked exact 1/2/4 reading; cache, compression and swap are separate context. High CPU alone does not prove failure or abandonment.
- Preserve Mach timebase 125/3 conversion and the real busy-child regression. Do not sum overlapping agent trees for coverage. Selected detail is bounded to 128 descendants and labels partial totals. Actions revalidate PID, start, UID, executable and protected ancestry.
- CUA cannot directly click this macOS status item, but it can operate the popover after the user opens it. Actual menu-to-main interaction now passed.
- The app remains dependent on local Python, not standalone or notarized. It is approximately 2.2 MB. Keep generated `native/.build` out of the skill archive; use the external Swift cache and two build jobs.

## Blockers
- None for the focused installed fix. Broader Beta accessibility QA is unverified, and no automatic protection policy is configured.
- Bandeja/backlog tools are not exposed; no updates were claimed there. No TaskList is in use.

## Key context
- Branch: main · Commit at save start: fe70b50; this checkpoint may be committed separately. Use `git log -1` for the resulting hash. No push.
- Related files: `docs/tasks/live-cpu/` contains the brief, layout, HTML proposal/report, backend report, review, comparisons, installation record, native controls and policy proposal. Native additions are `LiveCPU.swift`, `LiveCPUTests.swift` and `InventoryVisibilityTests.swift`; evidence is under `docs/evidence/live-cpu/`.
- Engram #632 and commit fe70b50 describe the superseded locked-desktop/default-0.3 state. Stats research is #629; precompact plan is #630. The original broad plan remains under `docs/tasks/semantic-states/`.
- Related tasks: None. Unrelated untracked `estudio-pantallas/`, `logo-design/`, `parche-cves-2026-10/` and `runtime-patch-audit/` remain untouched.
