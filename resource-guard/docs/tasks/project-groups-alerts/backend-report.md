# Backend implementation report

## Scope and contract

The backend implements the additive project/origin records, visible-observation alert evaluation, authenticated preference and acknowledgment routes, and integration with the independently implemented read-only Docker inventory. Existing queue operations, process actions, and the independent CPU route remain intact. No application installation, production deployment, session closure, Docker mutation, commit, or push was performed.

Assumptions are the ratified PRD decisions and authoritative specification gate corrections. Project membership uses canonical checkout/worktree paths or exact nonrepository directories. CPU totals sum measured own records once, exclude fallback and stale or excessive-duration intervals, and disclose mixed windows and summed-RSS limitations. Virtualization host processes have an explicit shared boundary. A nearest agent ancestor supplies ownership only when a process has no known own origin; independent nested agent roots do not inherit their enclosing session's folder.

Migrations: none. Feature flags: none. Assumed decisions: none.

## Origin and responsiveness implementation

A single origin worker performs one bounded lsof batch, then revalidates PID/start identities in one targeted ps batch before resolving folders. lsof exit status 1 is accepted as partial output because an inaccessible or disappearing member can coexist with valid member records; every returned path still requires identity revalidation. NUL-delimited paths with control characters are rejected. Snapshot reads only copy cache entries or return explicit unknown reasons, and snapshot enrichment never invokes the old synchronous per-PID cwd fallback. Direct CLI enrichment retains its existing behavior.

The worker caches successful and negative results for 60 seconds and prunes entries outside the bounded current selection. Shared-directory resolution is memoized within the worker. Filesystem metadata is opened nonblocking, checked as regular using fstat, and bounded to 8 KiB. Directory walks, probes, selection, and scheduling are bounded. A stalled filesystem call cannot be forcibly interrupted; no replacement origin worker starts while that worker remains alive, and state/CPU callers do not join it.

The external-command runner drains stdout and stderr incrementally, enforces byte limits and deadlines, and terminates/reaps only its own child on failure. It never publishes raw subprocess error output to the UI.

## Alert and persistence implementation

Observation epochs are validated UUIDs. Epoch changes, missing epochs, clock discontinuities, stale intervals, missing samples, overlaps, and sleep-sized intervals reset low-CPU continuity. The first interval after an epoch change is discarded. Repeated cached intervals are not credited twice. Low CPU is described as own CPU; busy or unmeasured descendants prevent a possible-forgotten conclusion, as does an active managed test. Generic eligible workloads and recognized sessions can produce review hints.

Acknowledgment applies only to its matching episode. Active snoozes suppress the alert ID across epoch/episode changes. After expiration, a process interval or Docker inventory must provide evidence newer than the expiration before the review card returns. Docker stopped-container, quiet-running-container, and dangling-image cards remain separate, cautious review evidence with container-domain accounting. They participate in the same acknowledgment/snooze mechanism.

Preference reads reject nonregular files, excessive size, malformed schemas, unknown fields, booleans as numeric thresholds, and nonfinite values. Concurrent settings and acknowledgment operations share one serialized read-modify-write lock. Atomic owner-only temporary files replace the persisted file only after validation. Failed replacement leaves the old valid file intact. Corrupt files return defaults and a recoverable warning. Existing authentication is checked before request-body parsing for both new POST routes.

## Validation evidence

The initial focused regression run preceded implementation and failed all five tests because the specified origin/project/alert/preference functions did not yet exist. After implementation, those five tests passed. Adversarial additions now cover canonical symlinks and same-basename worktrees, own-total deduplication and null/mixed windows, FIFO/oversized metadata and ancestor limits, negative caching, PID reuse after lsof, nested agents, shared virtualization, a stalled singleton worker, output overflow and child reaping, interval discontinuities, busy descendants, concurrent settings/ack writes with actual JSON readback, failed atomic replacement, Docker review acknowledgment, and snooze behavior across epochs and Docker expiry.

The focused suite passes 18 tests. An earlier complete Python discovery passed 70 tests in 19.474 seconds before the final regressions were added. The final complete discovery passed 77 tests in 20.798 seconds using `python3 -B -m unittest discover -s scripts -p 'test*.py' -v`; its complete log is `/tmp/project-backend-tests-final.log`. The suite uses isolated temporary state and only fixture-owned subprocesses; it does not close user workloads.

A direct current-source live origin check resolved the Python fixture's own folder and successfully completed a real 181-identity batch in approximately 0.68 seconds, with 181 known cached results and no error reasons. This is external-worker wall time, not bookkeeping time. Independent fixed-fixture p95 timings, simultaneous CPU responsiveness, native build, and UI validation belong to the coordinator/evaluator evidence and are not claimed by this report.

## Remaining gate boundary

The implementation is ready for independent evaluation, not a claim of visual approval or release readiness. The coordinator must use the final source for native build, live end-to-end verification, and independent performance evidence. Any observed regression remains a gate failure until corrected and rerun.

## Native E2E follow-up: project continuity during origin refresh

The native E2E test found a real transient selection defect: every 60 seconds, expired origins became unknown for a snapshot while the asynchronous refresh ran, temporarily shrinking the project list. The narrowly amended specification now allows previous successful origin evidence for the same PID/start up to age 120 seconds. The response preserves the original timestamp, explicitly says `Carpeta anterior; actualización pendiente`, and exposes the same caveat in project limitations. Successful refresh replaces the folder; a completed failure becomes unknown, and reused identities never inherit old evidence.

The new focused regression failed before this correction (`unknown` instead of `known` at age 61 seconds) and then passed. It covers retained evidence and its project limitation, unchanged original timestamp/cache record, replacement with a new folder, failure becoming unknown, reused PID rejection, and expiration beyond 120 seconds. The focused project suite now passes 19 tests; the prior 77-test full-suite result predates this narrow correction. The coordinator requested focused validation rather than repeating the full suite. The backend source hash changed and requires a new engine launch/bundle before final E2E evidence.
