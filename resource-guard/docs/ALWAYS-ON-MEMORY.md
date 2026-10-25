# Checkpoint — Recursos / semantic states inspired by Stats
Updated: 2026-10-25 19:51 EDT · Status: IN_PROGRESS

## Done this session
- User approved implementing the FULL Stats-inspired plan with orchestrator, explicitly requesting guardado → compact → implementation in that order. No implementation for this wave has started.
- Reviewed Stats v3.0.23 at5cf09a8cb0561ff24c28be4e5374d579d0601818, source and official screenshots. Review/proposal committed locally as95371af; prior native0.3.0 delivery is79d571b. No push.
- Saved draft scope/PRD, dependency groups, ownership, acceptance and pending gates at ~/.agents/skills/resource-guard/docs/tasks/semantic-states/PRD.md; adjacent progress.md tracks the new wave.
- Existing interactive design: docs/tasks/stats-review/review.html; research.json and layout.txt; Engram architecture#629. Safari verified positive/dark/unknown/monochrome controls. Research is complete enough to reuse, not repeat.

## In progress
- What: New semantic-state/UI wave authorized, pre-implementation. Draft PRD is not yet independently approved; no SPEC_DONE or new-wave passing-test claim exists.
- Where: canonical ~/.agents/skills/resource-guard/; mirror ~/Docs/SaaS/skills-repo/resource-guard/; new task docs/tasks/semantic-states/. Installed ~/Applications/Recursos.app remains0.3.0.
- Why paused: User explicitly requested compact before implementation. Save now, wait for compact; after it resume authorized work without another scope approval.

## Next steps (ordered, actionable)
1. Read this checkpoint, docs/tasks/semantic-states/PRD.md, progress.md and docs/tasks/stats-review/research.json. Run `engram context` and `engram search 'Stats' --type architecture --limit 5`. Read resource-guard and orchestrator skills before resuming.
2. Use codebase-memory-mcp first. Existing canonical graph project: Users-elihuvillaraus-.agents-skills-resource-guard (may need refresh after0.3 changes). Stats checkout /tmp/recursos-stats-reference, graph tmp-recursos-stats-reference; if /tmp is gone, clone the pinned source only if required. Do not repeat completed research by default.
3. Validate draft PRD/design with independent orchestrator gates and produce concrete story specs. Resolve scope/state precedence and API contracts, require SPEC_DONE, then TDD implementation. No coding until these pending gates pass.
4. Execute full plan: P1 checked memory pressure + breakdown and common semantic/freshness model; P2 overview hierarchy + consistent table/inspector states; P3 compact menu-bar values/history/popover; P4 native visual/accessibility evidence, independent evaluator and local delivery. Preserve all existing screens/functions/actions/queue. No feature cutting.
5. Run meaningful new and existing tests: `python3 -B -m unittest discover -s scripts -p test_recursos.py -v`; `nice -n 10 xcrun swift test --package-path native --scratch-path "$HOME/Library/Caches/resource-guard/swift-build" --jobs 2`. These are Python/Swift, not Vitest. Actual Vitest uses test-safe, never bypass queue.
6. Build to a NEW path with `python3 native/build.py --debug --output /tmp/Recursos-semantic-review.app`; exercise real native controls and capture own windows using debug `--capture-directory`. Validate light/dark/increased contrast and meaning without color. Browser screenshots cannot prove AppKit. Review/install with recoverable backup, mirror source, repackage skill, save memory and local commit. No push.

## Learnings / gotchas
- Semantics: green confirmed positive/normal; orange attention; red critical/failure; blue information/interaction; gray neutral/unknown/paused. Always symbol+label+reason. Separate severity from freshness; unknown never becomes normal/zero. Paused critical history stays visible as historical, not live. Never label the whole Mac healthy using incomplete metrics.
- High CPU/GPU can be expected work. Do not transplant Stats generic60/80 percent color zones as universal health thresholds. RAM pressure is primary, occupied RAM/cache/swap are context. Stats pressure reader ignores sysctl return: adapt with checked errors and unknown/unrecognized states.
- Prefer existing SwiftUI/Charts. Stats AppKit Charts.swift has1586lines/internal dependencies. Selected MIT code reuse must retain copyright/license/provenance in distribution. UI concepts can be independently implemented without importing all Stats modules.
- Hardware here is6 Super+12Performance. Stats getCPUCores has generation-dependent cluster-type mapping, but local AppleARMPE probe lacked cluster-type on18CPU nodes. Do not claim it solves mapping. GPU/process or process/core-tier attribution remains unavailable unless newly verified.
- Critical existing regression: proc_pid_rusage values are Mach ticks here, conversion mach_timebase_info125/3 prevents41.6667x undercount. Keep real busy-child getrusage/ps TIME check. Batch cwd lsof with timeout and cached misses; no per-agent retry storm.
- Existing native containment uses GeometryReader and flexible Table. Inspector totals and own/child data use one detail record; table/detail have separate exact timestamps. Age/PPID1/low CPU do not prove abandonment. Protected login shells include leading-dash names. New actions are selected-root/child SIGTERM only, priority never escalates; retain identity/user/ancestry/Maestro checks.
- Prior0.3.0 baseline27Python+11Swift passed; independent gates approved, source/package installed. These are historical baseline evidence, not this wave's validation. Previous app backup: ~/Library/Application Support/resource-guard/backups/Recursos-20261025-134231.app.
- Skills canonical real directory ~/.agents/skills/resource-guard; provider dirs are links; git mirror is a COPY. Build cache outside skill. No rm-rf/reset-hard, no user-process mass termination. Models named Claude in skill are unavailable in this runtime; use supported explicit specialist model mapping and record it.

## Blockers
- None to resume AFTER compact. User-requested compact is a sequencing boundary, not missing approval. Technical specs/review gates are pending work, not completed.
- bandeja/backlog tools are not exposed; no updates claimed there. No TaskList IDs in use.

## Key context
- Branch: main · Commit at save start: 95371af (95371af Stats review,79d571b native0.3.0). Current save may be committed separately.
- Related files: canonical docs/tasks/semantic-states/{PRD.md,progress.md}; docs/tasks/stats-review/{review.html,research.json,layout.txt}; scripts/{recursos.py,test_recursos.py}; native/Sources/{Models,Views,AttributionViews,ResourceStore,RecursosApp}.swift; native/Tests/ModelTests.swift.
- Prior memories: #625 native0.3.0 delivery, #629 Stats research. Prior reports/captures: docs/tasks/attribution/ and docs/evidence/. User-provided screenshots private under Library/Application Support/resource-guard/checkpoints, not a reason to collect them again.
- Related tasks: None (TaskList not used). Unrelated untracked estudio-pantallas/, parche-cves-2026-10/ and runtime-patch-audit/ must remain untouched.
