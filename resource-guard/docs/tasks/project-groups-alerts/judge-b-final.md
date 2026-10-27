# Final independent risk review B

Verdict: APPROVED for the reviewed source risk gate before local app replacement. No concrete source blocker was found in this review. This verdict does not authorize a push, deployment, workload termination, or replacement without the user authorization held by the coordinator.

## Evidence and scope

Read the final specification, including the bounded-worker corrections and the 120-second previous-origin amendment; backend, Docker and native reports; independent evaluation and its corrected suppression probes; live-collection.json and bookkeeping.json. Inspected the relevant current origin worker, grouping, preference validation/persistence, alert suppression, HTTP handlers and the complete Docker module. Compared new process-signaling lines against the baseline mirror. This review did not rerun suites. The coordinator reports 78 passing Python tests and 31 passing Swift tests; those counts remain the coordinator's validation evidence.

## Risk findings

The new origin path uses one asynchronous worker and bounded incremental subprocess output, targeted PID/start revalidation, a bounded ancestor walk and regular/nonblocking metadata reads. Snapshot origin collection does not wait for that worker. Cached origins require the same current PID/start. Parent ownership traversal detects cycles, stops at the nearest recognized session, and does not inherit across independent recognized roots. Previous origin evidence retains its original timestamp and pending-refresh limitation and expires after 120 seconds. A completed failed refresh replaces success with unknown. The single-worker rule prevents accumulation when filesystem I/O stalls.

Project grouping deduplicates original PID/start records and sums measured own CPU rather than tree totals. Missing and mixed intervals remain explicit. RSS is labeled as summed resident sets with shared-page caveats. Virtualization remains shared, and container statistics are held in their own accounting domain.

Both new preference routes authenticate before parsing request bodies and retain the 4096-byte limit. Threshold validation rejects booleans, nonfinite numbers, unknown fields and unsupported versions. Preference reads are bounded and regular-file-only. Writes are serialized, use owner-only exclusive temporary files and atomic replacement, and publish no separate in-memory preference state before success. The independent evaluator exercised concurrent real persistence and corrected cross-episode snooze and Docker expiry behavior.

Docker collection pins a validated local Unix endpoint, sanitizes Docker connection overrides, requests only the permitted inspect fields, bounds IDs/output/deadlines, and refreshes only when called. Commands are read-only. No new automatic user-workload signal, cleanup policy, Docker mutation or daemon launch was found. Terminate/kill additions apply only to the collectors' own timed-out or overflowing subprocesses. Existing selected-process action validation remains on the existing action route.

The CPU endpoint remains independent of the snapshot cache lock and origin/Docker worker waits. Native CPU requests use their own route; observation headers are limited to state requests. Live evidence records approximately 1,233–1,237 processes, 306–314 known origins after asynchronous warmup, ready Docker inventory, and CPU response p95 of 0.222 ms. The first loading snapshot is correctly incomplete rather than fabricated attribution. The fixed grouping fixture reports p95 4.934 ms for 1,200 records with disjoint membership and the expected own-CPU total.

## Limits retained for delivery

The bookkeeping fixture measures build_projects only, not every selection/alert bookkeeping stage. Hidden inventory evidence explicitly relies on unchanged policy and native visibility tests rather than independent request-count instrumentation. These are measurement-scope limits, not demonstrated source failures; do not describe either as a broader measured performance result. Native rendered behavior and final bundle/source identity remain coordinator-owned gates. Initial failed measurement evidence should remain preserved.

JUDGE_B_DONE: APPROVED for the scoped source risk gate. No source edits were made.
