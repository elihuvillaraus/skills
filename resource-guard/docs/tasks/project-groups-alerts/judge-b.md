# Independent risk and assumptions gate B

Verdict: APPROVED for implementation after the narrow recheck of the authoritative Gate corrections section and updated review.html. All three original blocking contracts are now addressed. This is a design review, not implementation or release certification.

## Reviewed evidence

Read the full PRD.md, spec.md and layout.txt, then reread the revised spec.md (24-second gap and concrete transport keys) and the complete review.html when it became available. Consulted the indexed project graph first; it did not expose the backend functions needed for this review, so inspected the existing cwd collection and HTTP authorization/request handling in scripts/recursos.py. No implementation files were changed and no runtime test was executed.

## Blocking contract corrections

1. **Validate and pin the effective Docker endpoint, not only the configured context.** The shared command helper inherits os.environ. A local configured context does not by itself establish which endpoint later commands will contact when Docker environment overrides are present. Require endpoint resolution with explicit treatment of DOCKER_HOST, DOCKER_CONTEXT and related overrides, reject unsupported endpoints before workload collection, then pin every command in that refresh to the validated endpoint/context. A context change during a refresh must not produce mixed ownership or stats. Add tests for local context plus remote override and context switching between commands. Never expose connection credentials in diagnostic reasons.

2. **Make path enrichment bounded independently of lsof.** The three-second lsof timeout does not bound realpath, ancestor filesystem probes, or opening a malicious .git/gitdir/commondir path. An apparent metadata file may be a FIFO or point to slow/unavailable mounted storage. Specify maximum metadata bytes/hops, regular-file checks, no execution of repository configuration/hooks, and a finite worker budget that cannot block /api/cpu or hold shared state locks. Cache failure/timeout as unknown with evidence. Avoid starting replacement workers repeatedly while an old filesystem operation remains stuck. Test FIFO metadata, excessive indirection and stalled path resolution; do not claim the bookkeeping budget covers blocking filesystem I/O.

3. **Bound subprocess output while reading, not after capture.** A 1 MiB result limit applied after check_output/communicate is not a memory bound. Require a streaming or equivalent bounded runner that stops reading and terminates/reaps its own command on timeout or output overflow. Apply the remaining total refresh deadline to every command, not a fresh three-second timeout that can exceed ten seconds cumulatively. Test oversized stdout and timeout cleanup. The existing generic command helper does not enforce this output bound.

## Required implementation checks

- Revalidate PID/start after lsof completes before committing its PID-keyed result, as well as before using a cached origin. Test process exit/reuse during collection and newline/control characters in path output. Render untrusted names and paths as text; a reveal action must pass a file URL through the native API without shell interpolation. Compose config_files are evidence strings, not instructions to read arbitrary files.
- Reject booleans where numeric thresholds are expected, NaN/infinity, unknown settings keys and malformed suppression records. Preserve the existing Host/Origin/token checks before reading or mutating preferences. Report write errors as 500 without publishing the failed state. Use owner-only regular temporary files and atomic replacement; bound preference-file reads and suppression retention.
- Exercise concurrent preference writes/acknowledgments and backend restart using a real temporary state directory. Verify the last valid on-disk state survives failed replacement and in-memory publication follows successful persistence.
- Prove that hidden or paused periods reset continuity, and that reopening does not credit an interval spanning the hidden period even when its duration remains below max_gap_seconds. Use monotonic durations and detect wall-clock discontinuity. Age remains only age; ports, PPID1 and quiet services never establish abandonment.
- Check Docker findings omit environment variables, unrelated labels and raw inspect responses. A local Unix socket endpoint may still represent a VM; container-domain CPU/RSS must stay separate from host-domain totals.
- Record bounded origin cache/history cardinality under PID churn. Snapshot-triggered Docker refreshes must have no independent hidden polling loop; a worker already in flight may finish, but must not reschedule itself.
- Demonstrate fresh /api/cpu responses while attribution and Docker workers time out, with locks held only for copying/publishing state. Record visible and hidden inventory counts and actual p95 timings before release.

## Accepted design decisions

Canonical checkout identity, disjoint own-process aggregation, explicit mixed coverage and summed-RSS caveats address the main attribution errors. The alert wording correctly distinguishes age from observed low CPU and possible forgotten work. Local authenticated atomic preferences, bounded acknowledgment retention, explicit remote-context rejection, read-only Docker inventory and no automatic cleanup are appropriate. The existing authorization helper already checks the expected local Host, optional matching Origin and constant-time token equality; reuse it.

Approval requires the three blocking contract corrections in spec.md and corresponding regression checks in the implementation gate. The HTML uses textContent for selected untrusted labels, which is appropriate. Its inspector keeps static project coverage and alert evidence when selecting unknown or Docker rows; this can misrepresent the selected subject. Before treating the mockup as an approved behavior reference, scope or hide inspector sections by selected record type and include the specified 24-hour snooze option. This source review does not constitute a rendered visual/native UI approval. No installation, deployment, push or release approval is implied.

## Narrow recheck of gate corrections

The authoritative Gate corrections section resolves the original three blockers: it resolves Docker environment precedence, pins the validated local Unix socket endpoint and sanitizes connection overrides; isolates filesystem enrichment in a single non-replacing worker with bounded metadata reads, regular-file checks and explicit stalled-worker behavior; and requires incremental output limits, child cleanup and one remaining refresh deadline. It also adds the requested regressions, PID revalidation, cache bounds, observation epochs and serialized atomic preferences. These are sufficient design contracts; their actual behavior remains subject to implementation tests and measured performance.

The updated HTML hides generic static evidence for unknown/shared selections, supplies selection-specific Docker alert facts, and includes the 24-hour snooze action. This clears the specific mockup findings from this review. No rendered visual or native approval is claimed.

The original findings above are retained as review history and implementation checklists, not outstanding design blockers. JUDGE_B_DONE: APPROVED for implementation.
