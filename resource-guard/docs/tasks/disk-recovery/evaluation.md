# Independent implementation evaluation

Final recovery verdict: **EVALUATOR_APPROVED**. The initial failures below are retained as historical evidence; their independent resolutions are recorded at the end. Native integration evidence is separate in native-final-check.md.

## Historical initial verdict

US001 observation and US002 native contracts do not yet pass the GA gate. The read-only evaluation found one reproduced accounting defect and three concrete native gaps. Recovery evaluation is pending the US003 completion signal; this document is not approval to enable recovery, install the app, or clean any real target.

The evaluator read PRD.md, spec.md, judge-a.md, judge-b.md, backend-report.md and native-report.md, then inspected the actual observation, HTTP and native sources. Code graph discovery was attempted first against the indexed canonical project; it returned no resource_storage nodes, so source inspection used the documented fallback. Existing full-suite green results were treated as supplied evidence and not rerun wholesale.

## Reproduced blocking defect: overlapping scope accounting

A disposable fixture was created at `/private/var/folders/0l/1z2yxd3j7_jb6rnlh4dx7dw40000gn/T/recursos-evaluator-9c5j0zk9`. It contains one root, a child directory and an 8,192-byte payload. The service was configured with both the parent and child as roots, matching the real overlap between Home and specific development/cache scopes. After one explicit scan, the parent reported 8,192 allocated bytes, while the child reported zero allocated bytes and only 96 apparent bytes. Both reported complete coverage.

The child had previously been measured correctly during parent traversal, but the second root traversal reused the global `ctx["seen"]` hardlink set and overwrote the same child row after excluding its payload. This makes independently displayed directory sizes depend on root order and misrepresents a complete measured scope. Per-target accounting must remain correct, while estimate/selection deduplication is handled separately or duplicate traversal preserves the correct prior result. Evidence was sent to the current resource_storage owner. The fixture is retained; no user path was modified.

## Reproduced blocking defect: native history timestamp parsing

The Python backend emits fractional-second ISO 8601 timestamps through `datetime.isoformat()`. StorageHistory currently uses `ISO8601DateFormatter().date(from:)` with default options. An actual local Foundation check returned `nil` for `2026-10-27T12:34:56.123456Z`. The view consequently drops the normal backend samples instead of plotting their real measurements. The parser needs fractional-second support, with a fallback for valid timestamps without fractions, and a test using an actual backend-format timestamp.

## Native contract gaps established by source inspection

StorageVolumes does not decode the backend `warnings` array and StorageView does not render it. Backend corruption and ENOSPC warnings therefore disappear in the product even though the service correctly reports them. The user must be able to distinguish real persisted history from samples that could not be saved.

The backend creates identity-bound expansion IDs for discovered folders and registered worktrees, but the native root menu lists only `volumes.roots`, which contains configured initial roots. Row controls offer inspection and Finder reveal, with no way to start a selected discovered scope. A partial scan that exhausts its broad-root budget cannot be narrowed through the native UI using those supported expansion IDs. This needs an explicit scope-analysis action using the existing server-issued ID, without accepting a pathname.

Native screenshot, keyboard, light/dark and final bundled-backend verification remain pending. The existing review app contains an older backend bundle and cannot certify current recovery integration.

## Confirmed observation and transport properties

Source inspection confirms that storage authentication runs before storage JSON parsing and dispatch, new HTTP bodies are limited to 4,096 bytes, duplicate JSON keys and query fields are rejected, caller paths are rejected at the dispatch boundary, and plans use closed operation values. The scan worker uses a separate service lock, descriptor-relative traversal with O_NOFOLLOW, explicit mount checks, bounded rows/entries/time and a bounded command-output reader. The constructor and volume sampler do not walk the filesystem. No new storage walk is scheduled by the existing eight-second CPU/inventory refresh.

A targeted existing integration test was independently executed: `python3 -B -m unittest -v test_resource_storage_http.StorageHTTPTests.test_cpu_and_poll_independent_during_blocked_scan`. It passed in 0.190 seconds and confirms a real HTTP CPU request and polling remain responsive while the scan worker is deliberately blocked. The entire already-green suite was not rerun.

Read-only source review confirms registry inventory retains missing/locked/main records and separate unknown Git/activity evidence, large regular files are emitted separately, history uses atomic private persistence with restart breaks, and unsupported recovery stubs stay disabled until the recovery implementation attaches. These are inspected properties, not a substitute for the pending recovery tests or native end-to-end proof.

## Remaining gate

Recheck the reproduced accounting and native defects after fixes. Then evaluate final US003 with real disposable filesystem/Git fixtures, current in-process activity collection, durable intent/outcome and restart/response-loss behavior, fresh selected-log handle evidence, exact native helper binding, receipt-bound purge and cancellation. Verify actual final native screens and bundled service after integration. The five .next directories and simulator log remain independently pending user approval; no real deletion was performed or authorized here.


## Final recovery evaluation pass in progress

The final scope includes the independently reviewed fourth operation, purge_generated, with an exact true boolean acknowledgment and no automatic conversion from native Trash. The root orchestrator reports that the six exact real selections now have explicit user approval; this evaluator has authority only over disposable fixtures and performs no cleanup of those targets.

The overlapping-root defect was independently rechecked after the fix. A new disposable fixture at `/private/var/folders/0l/1z2yxd3j7_jb6rnlh4dx7dw40000gn/T/recursos-eval-overlap-final-41zukrcf` measured the child at 8,192 allocated bytes, exactly matching its real allocation, with complete coverage. That finding is resolved.

The targeted actual HTTP integration `test_resource_storage_http.StorageHTTPTests.test_execute_irreversible_ack_schema_auth_and_original_fixture_removal` passed independently in 0.636 seconds. It exercises the actual authenticated server, strict acknowledgment schema and a disposable original-location generated deletion. Full-suite repetition remains with the orchestrator after source freeze.

### New blocking recovery finding: unapproved changed descendant bytes are deleted

A full-service disposable reproduction at `/private/var/folders/0l/1z2yxd3j7_jb6rnlh4dx7dw40000gn/T/recursos-eval-direct-h6tufhnv` created a valid generated target and unblocked purge_generated plan. The evaluator wrapped `_checkpoint` to call the original durable purge_intent checkpoint first, then replace the content of the existing child `unique` with new unique bytes. The selected root itself was not replaced and its directory entry metadata remained unchanged. Execution deleted the new bytes and returned `complete` with a `succeeded` target.

The approval contains a tree digest, but purge_entry does not compare descendant identities against approved per-entry evidence. It stats each current child and passes that same current identity as the expected value, effectively approving a changed child during deletion. The existing root-replacement fixture does not cover this case. This is addressable before each unlink by binding approved descendant identities or an equivalent mechanism, plus enforcing protected descendant names during the destructive walk. The general unavoidable concurrent-writer limitation does not justify accepting evidence that was never part of the approved tree. The finding and exact fixture were sent to the recovery owner and orchestrator. Recovery remains blocked pending a fix and independent regression proof.

Source review also found that remove_worktree obtains its activity snapshot before a long sequence of bounded Git commands. A fresh activity observation after Git inspection and immediately before removal would satisfy the new-process guard more directly; this timing concern has been sent to the orchestrator for correction or proof.


### Additional failure-open finding: zero-result libproc enumeration

The evaluator exercised the actual LibprocReader.enumerate implementation with a raw libproc shim whose proc_listpids returned zero. activity_snapshot(reader) returned `enumeration: complete`, an empty process list and no reasons. Both sizing and collection currently reject only negative return values. A current-user production enumeration cannot legitimately omit the engine process; zero must be treated as unavailable, not a successful empty activity snapshot. This concrete raw-boundary failure was sent to the owner for a minimal rejection and regression test.

### Independent HTTP persistence and restart proof

The evaluator launched the actual authenticated HTTP server against its isolated fixture, requested volumes and a scan, created a purge_generated plan, executed with explicit true acknowledgment, and polled the real operation to complete. recovery.json existed on disk. A fresh StorageService against that state directory reloaded the operation and replayed the consumed plan with the identical operation ID and succeeded target, without repeating deletion. The original target was absent. This proves the actual HTTP-to-disk-to-new-service replay path for one disposable successful operation; fault/reconciliation cases remain separately evaluated.

The initial native warnings, fractional timestamp parsing and expansion source defects are now visibly corrected in the current source. Final native behavior still requires actual captured UI proof from the orchestrator.


## Independent final blocker recheck — 27 October 2026

Verdict: **EVALUATOR_APPROVED** for the recovery implementation blockers rechecked here. This verdict does not certify the final native interface, the installed application or execution against real user targets; those remain the root orchestrator's responsibility.

The evaluator inspected the final canonical `scripts/resource_storage.py` after reading the recovery report and specification addenda. Graph discovery against the canonical indexed project returned no matching recovery nodes, so the documented direct-source fallback was used. No full suite was repeated and no real user target was moved or deleted.

Four existing, narrowly selected regression tests passed independently in 2.764 seconds: `ReviewRegressionTests.test_changed_child_after_intent_is_preserved`, `test_new_protected_child_during_purge_is_preserved`, `test_raw_zero_process_syscalls_fail_closed`, and `WorktreeActivityReviewTests.test_process_launch_during_git_inspection_blocks_actual_remove`, from `test_resource_recovery_review`. The first writes new bytes into the existing `unique` child only after the original durable `purge_intent` checkpoint succeeds; those bytes remain and the operation does not report complete. The protected-child test inserts a new `.env` at the destructive-walk boundary and proves its bytes remain without success. Both raw libproc zero boundaries are exercised through the actual `LibprocReader`: zero sizing and positive sizing followed by zero collection each produce unavailable enumeration rather than complete empty coverage.

Two additional independent disposable-fixture checks passed. The first changes an already approved child after the final full inspection, immediately as `purge_entry` begins. It returns a partial operation with `Changed approved descendant preserved: unique`, and the new bytes remain intact. This specifically verifies that the per-entry manifest protects the traversal independently of the extra post-intent full-tree check.

The second arms process injection only inside `_remove_worktree`, then introduces a newly relevant cwd while a `merge-base` command in that final Git inspection completes. The fresh activity check refuses removal with `A current-user process has cwd inside the selected target`. No `git worktree remove` command runs; the linked worktree, its committed file, shared refs and shared configuration remain unchanged. This closes the timing concern after the long final Git inspection, rather than relying only on an earlier execution-time activity check.

Source inspection confirms that both permanent modes use the retained approval manifest and revalidate after durable intent, protected descendants are checked during the destructive walk, raw libproc sizing and collection reject values less than or equal to zero, and worktree removal recollects activity immediately before its non-force command. The previously recorded independent authenticated HTTP persistence/restart proof remains applicable and was not duplicated. No unresolved blocker was observed within this narrow recheck scope.
