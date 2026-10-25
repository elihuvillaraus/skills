# Backend implementation and verification

## Scope

US1 is implemented in `scripts/recursos.py` and `scripts/test_recursos.py`. No database migrations, feature flags, installed dependencies, privileged helpers, production deployment, or external service changes are involved. The existing cooperative test queue and its browser/test cancellation behavior remain intact.

## Red evidence

Before implementation, six new behavioral tests were executed with `python3 -B -m unittest discover -s scripts -p test_recursos.py -k AttributionTests -v`. The run exited 1: four errors identified missing interval sampling, provider detection, agent actions and priority actions; the mixed-tree assertion failed because the original enrichment incorrectly retained an interval method label. The protected-boundary test already rejected unknown action kinds, so it was subsequently expanded to exercise independently protected targets after agent actions existed.

An evaluator later identified login-shell commands such as `-zsh`. A regression was added and executed before the fix; it exited 1 with `AssertionError: ValueError not raised`. Shell detection now removes the login-shell prefix before comparison. The regression passes.

## Implemented behavior

Process snapshots use cumulative user plus system CPU Mach absolute ticks converted to seconds using `mach_timebase_info` from `proc_pid_rusage`, retaining a baseline keyed by PID and process start identity. First observations and unavailable counters retain the existing ps reading with an explicit fallback method. Each successful interval exposes its duration and cumulative CPU seconds. PID reuse resets the baseline, and absent processes are pruned. CPU normalization uses the actual logical CPU denominator; 384.3 percent on 18 cores yields 3.843 core equivalents and 21.35 percent capacity.

Trees expose own and descendant CPU and RSS separately. A tree is marked interval-based only when every live member has the same baseline window and method; otherwise its method explicitly says mixed/fallback. New children keep their fallback reading, and disappeared children leave the live tree. Activity describes observed CPU, descendant dominance, or lack of sufficient evidence. PPID 1 and process age are explicitly not treated as abandonment. Live identity-scoped history exposes `observed_since` and `last_cpu_activity` epoch timestamps; significant CPU means an interval reading above 0.1 percent, never user interaction. Tree last activity is the maximum of its live members. History is pruned with live identities. The new history test was executed red first (`KeyError: observed_since`) and then passed after implementation.

Claude, Codex, OpenCode and Copilot detection recognizes supported direct executables and package-specific Node/Bun launchers. `gh copilot` is recognized; generic `gh` is excluded. Known same-provider launcher children are collapsed, while independently nested direct agent CLIs remain distinct. Claude and all-agent snapshots share the same records and preserve available resume session IDs. Command output is sanitized to an executable name.

The authenticated `/api/detail?pid=...&start=...` endpoint returns a process record directly, validates live identity and read-only eligibility, omits working-directory paths, and returns sanitized descendant records. Descendants are capped at 128; TCP listener lookup runs only on demand through one bounded `lsof -iTCP -sTCP:LISTEN` invocation for the selected tree. Missing endpoint information is an empty list. Fixed workload labels identify recognized Vitest, development-server, Playwright, Maestro, TypeScript, shell and log-reader signatures without exposing arbitrary arguments. Existing observation samples are reused without advancing the overview baseline.

New agent and descendant close actions send SIGTERM only to the selected PID. Root shutdown targets only the root. Priority uses `max(current_nice, 10)`, preserving nice 15 and 19. Immediately before mutation, the server inventories processes again and checks identity, same UID, current agent detection and descendant relationship. It rejects PID 1, the current control process and its ancestors, login/session shells, terminal hosts, macOS service paths, independent nested agent roots and descendants owned by nested agents. New actions never force-kill. Optimization candidates contain concrete identities and explicit effects, have no selected defaults, and never promise an amount of recovered RAM.

Hardware uses actual Mach per-processor tick deltas. Core-tier names and counts are obtained dynamically from sysctl, without guessing tier membership for numbered CPU bars. Optional GPU utilization is read from the driver's IORegistry dictionary, with a precise unavailable status when absent. Zero is a valid utilization. GPU utilization is global; no per-process, per-GPU-core or process-to-CPU-tier attribution is fabricated. CPU method and metric caveats are exposed in Spanish.

## Green evidence

The final complete command `python3 -B -m unittest discover -s scripts -p test_recursos.py -v` passed all 25 tests in 26.394 seconds. Tests include interval baseline and PID reuse, live sample pruning, normalization, mixed trees, provider detection and launcher deduplication, selected-only SIGTERM, stale identities, unrelated and nested descendants, protected services/shells/UID/control ancestry, nice preservation, detail sanitization and on-demand ports, optimizer payloads, endpoint authentication and origin rejection, and the existing queue lifecycle/cancellation suite. No real user process was terminated by the new tests; mutations are mocked, and existing queue tests operate their own fixtures.

A separate read-only runtime probe sampled 1,432 process records in 0.294 seconds. Of those, 1,171 exposed libproc cumulative counters and yielded interval readings on the second observation. Mach returned 18 usable per-core deltas. The hardware reported 6 Super and 12 Performance cores, and IORegistry returned a valid global GPU reading of zero percent.

## Measurement limits

Process inventories and cumulative reads are sequential rather than an atomic kernel snapshot. All processes share an observation timestamp, so the interval is approximate by the duration of collection (0.294 seconds in the measured inventory). It is live-process accounting, not historical whole-task accounting; exited processes cannot contribute later. Unavailable cumulative counters use explicitly labeled ps fallback values. macOS process start strings are the existing identity contract; no stronger atomic PID-handle guarantee is claimed. IORegistry GPU metric keys are optional driver properties, not a stable cross-device utilization contract. No powers, frequencies, per-process GPU, or per-process core-tier claims are made.

## Delivery

RALPH_READY_FOR_EVAL. Migrations: none. Flags: none. Assumed decisions: none. All required backend checks passed; native interaction and screenshot validation remain with the native/evaluator owners.


## Corrected CPU units after live review

The previous readiness signal and 23-test result did not establish the correctness of raw libproc units and were invalidated when live review compared process totals against ps. The original implementation incorrectly divided Mach absolute ticks by one billion. On this machine, `mach_timebase_info` reports numerator 125 and denominator 3, so that implementation understated cumulative and interval CPU by a factor of approximately 41.6667.

A real controlled busy-child regression was added and run before the fix. The child reported 0.76954 seconds through its own `getrusage`; the engine reported 0.018471566 seconds, and the regression failed. The implementation now applies the runtime Mach timebase ratio before converting nanoseconds to seconds, caching that immutable conversion. The same real fixture passed after the change and additionally compares the result with ps TIME within 0.1 seconds. Live PID 44324 then measured 7225.935578875 seconds against ps 120:25.94, and PID 88732 measured 395.981031208 seconds against ps 6:36.00.

Apple's [XNU `gather_rusage_info`](https://github.com/apple-oss-distributions/xnu/blob/main/bsd/kern/kern_resource.c) calls `fill_task_rusage`, and [XNU `fill_task_rusage`](https://github.com/apple-oss-distributions/xnu/blob/main/osfmk/kern/bsd_kern.c) copies task power-accounting total user/system times directly into the rusage fields. The runtime fixture independently checks conversion against BSD CPU accounting rather than trusting mocked values.

The backend also exposes optional `can_stop` and `action_blocked_reason` fields, computed with the same current-inventory validation used by the server. Protected shells, independent nested agents and control ancestors therefore explain unavailable actions before execution. The capability contract test was executed red first (missing function), then passed.

The final post-correction full Python suite passed all 25 tests in 26.394 seconds, including the real cumulative CPU cross-check and capability reflection. RALPH_READY_FOR_EVAL is renewed for this corrected state.


## Bounded cold-cache lookup

A new behavioral regression first failed because two agent roots performed two independent cwd lookups. The engine now batches cold cwd lookups for agents, browsers and tests into one `lsof` invocation with a three-second timeout, then populates identity-keyed cache entries for both present and missing paths. Missing paths do not trigger a per-root retry. The full suite passed all 26 tests in 28.121 seconds after this change. A read-only cold snapshot returned 34 detected agents, including controlled fixture PID 15225, in 9.105 seconds under the current load. Candidate titles now include provider, project, terminal and exact PID so individual sessions can be distinguished before selecting an action.

## Detail observation history consistency

Live review identified a contradiction when detail sampling measured significant CPU but retained a null last-activity timestamp from the overview baseline. A regression was executed before correction and failed with `AssertionError: None != 101.0`. Detail sampling now updates significant measured rows in the shared identity-scoped activity history under `_process_lock`, preserving the maximum observation timestamp and pruning identities absent from the current live inventory. It does not advance or overwrite CPU interval baselines. The returned record and descendant activity timestamps reflect these new measurements. The regression also asserts that the original CPU baseline remains unchanged.

The affected attribution group passed all 17 tests in 1.173 seconds after this correction. The prior complete 26-test queue/backend run remains the complete-suite evidence; the new detail-history regression was added afterward. No queue behavior changed, and no additional broad queue suite was needed for this localized correction.
