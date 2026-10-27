# Guardian Angel final implementation review

Final status: **GGA_APPROVED**, including the final bounded scanner and fresh whole-observation retry corrections. The initial rejection and its reproduction below are historical; the independent approved rechecks are preserved at the end. No real cleanup was performed by this review.

## Scope and evidence

The review uses the canonical source at `~/.agents/skills/resource-guard` against the mirror repository baseline `740d1a2`. Sixteen implementation/test files are new or changed; the existing resource-guard skill is unchanged. Reviewed the PRD and complete specification including the fourth-operation and nested-Git addenda, both final design approvals, backend/native/recovery reports, initial evaluator findings, Python storage/recovery/transport implementation, native models/store/views, Foundation helper and build integration. Existing green suite reports are supplied evidence; the parent owns the final full-suite rerun.

## Blocking finding: filesystem persistence holds the snapshot lock

Type: SPEC_DEVIATION. `scripts/resource_storage.py:1044` through the acceptance `_persist(reserve=True)` call at approximately line 1063 holds `StorageService._lock` while creating the 1 MiB reserve, writing the journal, replacing it and fsyncing both files and directories. `spec.md:30` requires short snapshot locks and filesystem I/O outside them. Scan polling, operation polling and cancellation acquire this same lock; CPU routes remain independent, which does not resolve the storage polling requirement.

Reproduced with a disposable `DirectGeneratedPurgeTests` fixture and an injected `_persist` waiting on an event before raising an acceptance failure. A concurrent `service.scan(scan_id)` remained blocked after 300 ms and completed only after the persistence event was released. The source remained present; no mutation started. This proves an actual lock dependency, without relying on speculation about disk latency.

The receipt-plan branch also invokes `_receipts()` under the same snapshot lock; that function opens and stats recorded filesystem paths. Move those observations outside the snapshot lock.

The smallest correction is a dedicated acceptance serialization lock and a short-lock reservation/busy state, with durability work outside the snapshot lock and final publication/worker start under it. Concurrent scan starts and duplicate execute requests must respect the reservation so this change does not permit two workers or lose consumed-plan idempotency. A blocked-persistence fixture should prove storage poll/cancel responsiveness and concurrent scan/execute exclusion. No generic task framework is needed.

## Confirmed safety boundaries

Source inspection confirms strict authenticated storage schemas, opaque issued IDs, separate permanent-generated operation, true-boolean acknowledgment only for that operation, exact effect review with an unchecked native toggle, and no Trash-to-purge fallback. Fresh checks reject selected-root symlinks, tracked generated data, descendant `.git` markers and credential entries. Internal symlinks are measured without traversal and removed as entries. Owning-project activity checks include the parent project cwd and use kernel vnode aliases/identity. Worktree checks reject hidden index flags, sparse state, dirty/ignored/untracked, main/locked/detached/unbacked states and preserve refs/config. Permanent operations use descriptor-relative traversal and durable per-root intent before effect; retries map to one operation and restart performs no automatic continuation.

The fixed compiled Foundation helper replaces the forbidden failed JXA path. Supplied actual helper roundtrip and actual Trash descriptor-denial evidence support the documented environmental limit. This review requests no permission expansion, broader cleanup or change to the six exact approved paths.

## Independent focused validation

Seven meaningful existing safety fixtures were independently executed and passed in 0.985 seconds. They cover both-operation refusal for tracked/environment/nested-Git/project-activity data, actual original-root permanent deletion preserving an unselected sibling, strict boolean acknowledgment, root replacement after durable intent, cancellation before the next target, restart before/after the exact effect, and the actual narrow simulator-log classifier. All fixtures used disposable roots. The final complete suite was deliberately not repeated here.

## Pending

The owner must correct the snapshot-lock I/O paths and provide focused regression evidence. Recheck this gate after that change. Final full-suite and native integration evidence remain parent/evaluator responsibilities.

GGA_REJECTED: 1 violation

## Final narrow recheck after blocker corrections

Status: GGA_APPROVED. This addendum supersedes the initial rejection above. The snapshot-lock persistence and receipt-observation violations are corrected in the canonical implementation. No real cleanup was performed during this recheck.

Reviewed `scripts/resource_storage.py`, `scripts/test_resource_recovery_review.py`, the final correction section of `recovery-report.md`, and the specification. The reviewed production module SHA-256 is `ca371e24faa42b3d38e467dd7e489f47f1e0e43752df52eb9ffce63d7dc2db24`. Graph discovery was attempted first; the indexed project returned no matching implementation symbols, so the unindexed Python scripts were inspected directly.

Acceptance uses a dedicated serialization mutex. Under the short service snapshot lock it installs the queued handle and sets `_accepting`; reserve creation, journal replacement, file fsync and directory fsync occur after releasing that lock. New scans observe the busy reservation. Concurrent execute retries remain serialized and resolve to the same operation handle. Polling and cancellation use only the short snapshot lock, including cancellation received while acceptance is waiting for persistence. Failed acceptance starts no mutation; uncertain directory flush retains a failed handle and blocks further effects.

Receipt planning validates its inventory ID under the snapshot lock and then invokes `_receipts()` outside it. `_receipts()` copies only bounded receipt/checkpoint metadata under the lock; descriptor opening and stat happen afterward. An additional independent disposable fixture blocked the actual receipt `open_chain` observation, rather than replacing `_receipts()` itself. Scan polling, scan cancellation, operation polling and operation cancellation all completed while that observation remained blocked, in 0.000042 seconds together. The returned receipt was unavailable, and the generated source bytes were unchanged.

The source owner supplied the final focused result for the same production hash: 80 tests passed in 25.139 seconds across review regressions, direct generated deletion, direct purge faults, simulator deletion and controlled receipts; three HTTP tests passed in 0.392 seconds. These include blocked acceptance polling/cancellation, concurrent replay, scan exclusion, receipt responsiveness, changed-child preservation, raw-zero libproc refusal, fresh worktree activity and restart notices. A test-only correction increased the manifest fixture from 4,500 to 5,500 entries so its serialized metadata actually exceeds 1 MiB; it does not change production behavior. These focused suites were not repeated by this reviewer.

The latest safety changes retain per-entry approved identities outside the durable journal, recheck the tree after durable purge intent, preserve changed or newly protected entries during traversal, bound aggregate approval metadata, reject raw zero process enumeration, refresh worktree activity immediately before removal and expose bounded restart recovery notices. No new material blocker was found in this narrow review. The parent retains ownership of the final complete suite, native integration and any separately authorized real-target execution.

GGA_APPROVED: {"files_checked": 2, "violations": 0, "notes": "Original persistence and receipt snapshot-lock blockers are corrected; independent disposable receipt-block evidence and final focused regression evidence pass."}

## Narrow scanner visibility correction recheck

Status: GGA_APPROVED for the scanner-only follow-up. The reviewed `scripts/resource_storage.py` SHA-256 is `54fc7d0a75b9e08d1eecdb429ce2601f93afd3ef9583273ae85a1da6cc8e4c8f`. This supersedes the preceding production hash for this narrowly reviewed change; the earlier recovery-safety conclusions remain applicable.

Reviewed the new direct-file prepass in `_run_scan` and `test_temporary_large_log_visible_before_recursive_object_budget`. Only the catalog source titled `User temporary tools` receives the prepass. It uses the already-opened, identity-verified root descriptor, performs descriptor-relative no-follow stat, checks the same device, and delegates to the existing regular-file/64-MiB classifier. It retains cancellation, time, global-entry and per-root-entry checks and a hard 10,000-direct-entry bound. It records truncation and observation errors explicitly. No arbitrary path input, broader generated classifier, symlink traversal, mutation endpoint or recovery behavior was added.

Publishing direct large files before recursive discovery prevents an earlier large subtree from consuming the object budget before the simulator-log row is emitted. Existing row deduplication reuses that row during later traversal, and the prepass does not add bytes to folder accounting. The regression places the sparse simulator log beyond the 256-entry shallow discovery window and after a subtree that fills the object budget, checks exact measured allocation/apparent bytes and existing narrow capabilities, and still requires partial coverage with the object-limit reason. All fixture content is disposable.

The source owner reported the regression failing before the correction and the focused storage suite passing 10 of 10 afterward. This reviewer independently inspected the source and regression without repeating that suite or the parent-owned complete suite. No material blocker was found. No real cleanup was performed.

GGA_APPROVED: {"files_checked": 2, "violations": 0, "notes": "Bounded direct temporary-file visibility correction preserves descriptor, coverage and recovery boundaries."}

## Final bounded activity-observation retry recheck

Status: GGA_APPROVED for the four-line activity-observation follow-up. The reviewed `scripts/resource_storage.py` SHA-256 is `4e1a529e3bc6b8f1c261125c5361f88df9c0fa0d5c1c1b1c88c1b1763dafb5f2`. This is the current reviewed production hash and supersedes the preceding scanner-only hash.

The change calls the complete activity provider at most three times, stopping at the first observation whose enumeration is marked complete. Every attempt is a new whole-provider call. After that selection, all existing scope, effective UID, reasons, process-list bounds, resolved identity, PID uniqueness, start identity, cwd path/device/inode and relevant-target activity validation remains unchanged. A complete observation with active target activity or invalid coverage fails immediately; the loop cannot search for a more favorable later complete observation. Three incomplete observations fail closed. Provider exceptions still propagate without weakening checks. No PID is discarded, no observations are merged, no stale snapshot is substituted and no mutation is retried by this change.

Reviewed the three added regressions: failed observation followed by a fresh complete observation succeeds after exactly two provider calls; three incomplete observations fail after exactly three calls; a first complete observation with target activity blocks after exactly one call despite an inactive observation being available next. Existing raw-zero process enumeration rejection remains intact. The source owner supplied 180 passing recovery tests for the frozen source. This narrow review did not repeat those suites or the parent-owned final complete suite.

No material blocker was found. The bounded observation retry addresses transient process churn without relaxing the complete fresh-evidence prerequisite. No real cleanup or source edit was performed during this review.

GGA_APPROVED: {"files_checked": 2, "violations": 0, "notes": "At most three whole fresh observations; first complete observation retains all existing fail-closed activity validation."}

## Narrow native inspector accessibility recheck

Status: GGA_APPROVED for the frozen native accessibility correction. The reviewed `native/Sources/StorageViews.swift` SHA-256 is `6113d537148f27d85839ea7a82706ef4345ea2576ae2cce688c50ce924275854`. The native owner confirmed that the complete final change replaces the existing inspector button's `.buttonStyle(.plain)` with `.buttonStyle(.borderless)` and adds `.accessibilityLabel("Inspeccionar \(row.title)")`. No `.accessibilityElement(children: .contain)` modifier remains.

The button action still only assigns `storage.inspectedID = row.id`. The row selection checkbox, invalidation of an existing plan after selection changes, capability-based review guards and irreversible confirmation sheet remain unchanged. The irreversible acknowledgment still starts false on presentation; expired or blocked plans and an unchecked irreversible acknowledgment disable execution. `StorageStore.execute` retains its separate matching-confirmation, expiry, blocked-reason and acknowledgment checks. No cleanup request or selection is triggered by inspector activation.

The native owner supplied 45 passing Swift tests and actual debug CUA evidence: activating “Inspeccionar Docker.raw” opened the inspector with 269.63 GB allocated, 400 GB apparent, the exact backing-file path, complete coverage, the Docker source and inspect-only behavior with cleanup actions disabled. This review inspected the frozen source and unchanged guards without repeating builds or suites. Release build and installation verification remain owned by the parent. No real cleanup was performed.

GGA_APPROVED: {"files_checked": 1, "violations": 0, "notes": "Accessible inspector activation is restored without changing selection, destructive review or execution guards."}
