# Judge B: risk and hidden assumptions

Verdict: REJECTED pending the four corrections below. Observation and native review implementation can proceed only where it does not enable the affected mutations. No real deletion is authorized by this review.

Reviewed in full: PRD.md, spec.md, layout.txt, review.html and research.md in this directory. This review addresses filesystem loss, activity evidence and mutation recovery. It does not request visual redesign or additional product scope.

## B1 — CRITICAL: Git status and non-force removal can both miss modified tracked files

The worktree contract relies on `git status --porcelain=v1 -z --untracked-files=all --ignored` and a final non-force `git worktree remove`. Those two commands do not independently establish that tracked content is unchanged. The index can mark a tracked file assume-unchanged or skip-worktree; status then hides edits, and worktree removal can discard them.

A real disposable Git repository reproduced the loss during this review. After committing tracked.txt, creating a linked worktree, running `git update-index --assume-unchanged tracked.txt`, and replacing its content with unique text, the exact specified status command returned an empty string. `git worktree remove -- <linked-path>` returned success, and the worktree containing the unique text no longer existed. The fixture was isolated under a temporary directory and touched no user repository.

Required minimal correction: reject worktrees with assume-unchanged, skip-worktree or sparse-checkout state unless a separately specified read-only content verification proves every tracked file unchanged without trusting those index flags or cached stat information. The shortest safe implementation is to reject those states. Do not clear flags or modify the index to perform validation. Add real Git fixtures for both flags, and assert that the unique file survives each refused operation. Also reject truncated, failed or ambiguous flag inspection.

## B2 — CRITICAL: pathname checks do not implement the promised symlink and ancestor-race protection

The scan contract says “Use lstat, never follow symlinks,” while the Trash bridge contract says to revalidate parent chains immediately before calling a pathname-based Foundation API. Neither establishes how an opened directory or the native Trash target remains bound to the checked identity. A directory can become a symlink between lstat and scandir. An ancestor or selected basename can be replaced after the final check but before Foundation resolves the URL. The former can read outside the declared scope; the latter can move an unapproved target. The requested race fixtures would have no specified mechanism that makes them pass.

Required minimal correction: specify descriptor-relative opening and traversal, O_NOFOLLOW and identity/device checks for scans as well as purge, with a verified root and ancestor chain. For the native Trash boundary, require a proven identity-bound mechanism supported by the native API, or leave that action disabled when the identity cannot be bound. A second pathname lstat alone is not such a mechanism. The feasibility proof must inject replacement after the last Python validation and before the native operation resolves its target, and verify that no replacement target or outside-root data is read or moved. State the remaining concurrent-writer limitation consistently across all operations rather than only worktree removal.

## B3 — CRITICAL: the activity provider has no testable completeness contract

The injected `process_provider: Callable[[], dict]` and a process/start digest do not define which processes are enumerated, how an enumeration failure differs from an empty result, how PID reuse is detected, or how a cwd lookup is tied to the same process instance. “Potentially relevant user process” is undefined. A provider based on a filtered resource list, a failed cwd collector or stale PID-to-cwd association could report no activity and permit deletion of an active worktree or generated directory.

Required minimal correction: define a typed activity snapshot containing enumeration status and time, the exact process scope, PID plus start identity, cwd evidence and per-process failure/exited status. An empty snapshot is complete only after successful enumeration. Bind cwd to a stable process identity by checking the identity around collection. Failed enumeration, unresolved potentially relevant processes, truncated output, timeout or identity mismatch must block mutation. Collect fresh evidence immediately before each target, including a fresh enumeration so a process launched after plan creation is not silently omitted. Add tests for whole-collector failure, unknown cwd, PID reuse and a newly launched relevant process. Explain that a complete snapshot is not a promise to prevent a process from starting after the last check.

## B4 — CRITICAL: reserving a journal file does not define a recoverable mutation protocol

The persistence section requires a small reserved journal before moving an object, but does not define durable intent, mutation-start state, completion, crash reconciliation or a safe unknown outcome. Foundation returns the actual Trash destination only after the move. A helper crash, lost response, ENOSPC while writing the final receipt or a cross-volume partial copy can therefore leave a moved or partially moved object with no usable exact receipt. Purge also deletes entries incrementally, but its required durable audit checkpoints are unspecified. Finally, a consumed execute nonce has no specified way to recover the operation handle after an HTTP response is lost.

Required minimal correction: specify one bounded durable operation state machine. Persist and flush the exact immutable selection and operation ID before any mutation, and commit each target outcome, including partial and unknown outcomes. Scope reserved storage and write failure handling to Trash, purge and worktree removal. Define how an in-flight operation is reconciled after restart without guessing a Trash basename or authorizing any uncertain item for purge. On cross-volume errors or partial copies, preserve both observed paths and errors; never assume same inode or roll back by deleting an unverified copy. An unresolved outcome must remain visible and disabled for further mutation. Map a consumed plan to its existing operation so a retry or read-only lookup recovers the handle without repeating the mutation. Test crash/error injection immediately before and after each external effect, cross-device behavior, final receipt-write failure and a lost execute response.

## Non-findings

The artifacts correctly separate Trash movement from capacity recovery, require exact receipt-bound irreversible purge, prohibit main-repository deletion and Git prune, reject detached and unbacked worktrees, keep Docker read-only, and avoid heavy work in the eight-second inventory loop. The APFS estimate and shared-volume caveats are explicit. The review HTML clearly labels incident figures as a design reference and does not authorize live targets. These protections do not resolve the four concrete gaps above.

JUDGE_B_DONE

## Narrow recheck of the authoritative amendments

Rechecked the current PRD and complete authoritative B1–B4 amendments, including the compiled Foundation helper correction. No implementation was reviewed or claimed validated.

B1 is resolved at specification level: hidden-index and sparse states are explicitly rejected without index mutation, with real Git preservation fixtures required. B2 is resolved at specification level: descriptor traversal, identity-verified private escrow, no-copy destination verification, and replacement-race fixtures are explicit. The compiled helper replaces the experimentally failed JXA bridge; Trash remains disabled until actual fixture proof passes. B4 is resolved at specification level: durable per-target intent, unknown outcomes, restart reconciliation and stable operation lookup for retries are explicit. Chrome signing clones remain correctly inspect-only, scoped to the current user, with no temporary-directory sweep authorization.

B3 closes the original safety ambiguity, but introduces one deterministic collection issue that must be corrected before the completeness gate can work. The specified first and second external ps commands enumerate themselves. They have different transient PID/start identities, so comparing every current-UID process literally makes membership change on every pass. Retrying another supposedly stable pass does not remove this observer effect. A read-only local check confirmed that each successful ps invocation includes its own distinct PID in its output.

Required minimal correction: use in-process process enumeration, or explicitly normalize only the exact PID/start identities of collector-owned ps/lsof children whose lifecycle is known and whose inherited cwd is verified outside the selected target/protected. Record this collector evidence; never exclude a process by executable name or broaden the exception to arbitrary user processes. Compare the remaining complete enumerated identity sets and keep all existing failure, unknown-cwd, PID-reuse and newly launched external-process refusal rules. Add one test proving successful collection can reach complete while its own collector children come and go, plus one proving that an independently launched process is still detected.

Recheck verdict: APPROVED WITH THIS REQUIRED B3 CORRECTION. B1, B2 and B4 need no further design change for this gate. This is specification approval only; helper feasibility, filesystem/Git fixtures and implementation evaluation remain mandatory, and no real cleanup is approved.

JUDGE_B_DONE

## Final narrow gate: activity normalization and simulator-log extension

Verdict: APPROVED at specification level for these amendments. No blocking safety defect remains from this narrow review.

The B3 observer correction now permits normalization only for a collector-owned child with a verified exact PID/start identity, parent relationship and protected inherited cwd, with lifecycle evidence retained. It does not exempt executable names, PID reuse or external ps/lsof processes. Unverified short-lived children make the snapshot incomplete. The required successful-completeness and external-process refusal tests address the previously identified observer effect without weakening ordinary process coverage.

The new regular-file visibility does not grant deletion capability. The generated-file exception is restricted to direct regular files in the resolved, descriptor-verified current user's DARWIN_USER_TEMP_DIR with the complete basename pattern device-simulator[0-9]+\.log. The fresh exact-file lsof check distinguishes a documented diagnostic-free no-match result from failure or unknown evidence; open handles block recovery. UID, link count, inode/device, byte and mtime/ctime checks bind the approved file, with changed evidence invalidating approval. The existing descriptor staging, complete process evidence, native helper feasibility, durable intent, receipt and separate purge confirmation rules continue to apply. These constraints address the safety of this narrow classification; ordinary files and Chrome signing clones remain inspect-only.

This approval authorizes implementation against the reviewed contract, not enabling mutation before its real fixtures and evaluation pass, and not cleanup of any actual path. The simulator log and five .next targets each still require their pending exact-target approval. No implementation or native-helper test was performed as part of this recheck.

JUDGE_B_DONE

## Narrow review: permanent generated targets at their original locations

Verdict: APPROVED WITH ONE REQUIRED CORRECTION before enabling purge_generated.

The fourth operation is a distinct server-issued capability and closed enum, with irreversible effect review, strict operation-specific boolean acknowledgment, immutable selection/nonce, fresh evidence and an explicit prohibition on automatic fallback from Trash. The recorded approval is limited to the six exact selections and does not waive implementation gates. Original-root descriptor traversal, durable per-root intent, stable replay mapping and partial/unknown restart handling preserve the previously reviewed safety model. TCC denial does not grant permission to weaken Trash receipt verification or broaden access. Child symlinks are unlinked as entries without following targets; selected-root symlinks remain refused. These aspects need no additional change for this gate.

Required correction: explicitly refuse the entire generated target when descriptor-bound preflight finds any descendant .git entry, whether a directory, regular file or symlink. Do not follow the marker. The outer-checkout git ls-files guard does not protect an independent untracked repository nested inside an ignored .next directory: the outer index can correctly report zero matching tracked paths while the nested repository contains unique committed or untracked source. The earlier general protected-name sentence is insufficiently explicit about blocking the enclosing generated target. Require this preflight at planning and immediately before permanent mutation, fail closed on incomplete inspection, and apply the same guard to generated Trash classification. Add a real disposable nested-repository preservation fixture and .git file/symlink marker cases; prove the entire target remains unchanged on refusal.

This correction does not add scope or a new operation. Once written, the narrow design gate can pass; evaluator/guardian and real destructive fixtures still precede actual execution. No real cleanup was performed by this review.

JUDGE_B_DONE

## Direct-origin clarification recheck

Verdict: APPROVED at specification level. The required correction is present: both trash_generated and purge_generated block the entire generated target for any descendant .git entry, including directory, regular file and symlink forms, without following links. Planning and fresh execution validation both apply the guard. The real ignored-outer-directory/nested-repository fixture must preserve committed and untracked data, refs and metadata, with file/symlink variants. This resolves the sole required correction from the preceding review.

The identity clarification correctly keeps purge_receipts bound to receipt inventory IDs and purge_generated bound to scan-issued generated object IDs, with no caller path. No remaining design blocker is identified in this narrow addendum. Implementation tests, evaluator/guardian gates and the retained exact-path approval evidence still govern real execution; this review performed no cleanup and did not validate implementation.

JUDGE_B_DONE
