# Almacenamiento: analysis and selected recovery

Rigor Tier: GA
Status: Design/specification ready after Judge B narrow recheck and its required B3 observer correction. No deletion authorized.
Canonical project: `~/.agents/skills/resource-guard`.

## Mission

Explain where local disk capacity is consumed and recover capacity only through user-selected, freshly verified operations. The incident has reached about 2.2 GiB available; the product must remain responsive and must not start expensive builds or scans merely by opening Recursos. The external pass criterion is repeatable filesystem/Git tests, native evidence, evaluator, guardian-angel and dual independent design/spec judges. Use the existing capable model for synthesis; implement with the project role assignment rather than an unreviewed model substitution.

## User experience

Add Almacenamiento to the existing native sidebar. Preserve sidebar, sortable/searchable table and inspector. Present capacity and a real sampled history, then tabs for Carpetas, Desarrollo, Worktrees and Docker. Display scope, timestamps, progress and partial coverage. Users start or cancel bounded analysis, inspect full paths, select supported targets, review exact effects and confirm an operation. No items are preselected. No age or size heuristic grants permission. Unsupported or protected rows stay visible with a concrete reason.

The review sheet lists every exact path/ID and the action-specific effect. Moving generated directories to Trash says explicitly that same-volume capacity is not freed. Permanent deletion of selected Recursos Trash receipts uses a different irreversible confirmation. Worktree removal has its own irreversible confirmation and never uses force. Docker stays read-only unless exact selected-ID cleanup is proven supported. No global Trash emptying, Git pruning, Docker pruning or volume deletion is offered.

Design artifacts: `layout.txt` then `review.html`. The HTML is a standalone review artifact, not an embedded product interface or live measurement. Product uses SwiftUI/AppKit. The existing `native/DESIGN.md` remains the visual authority.

## Priority 1: observation service (US001)

Own `scripts/resource_storage.py`, `scripts/test_resource_storage.py`, HTTP integration in `scripts/recursos.py`, and `scripts/test_resource_storage_http.py`. Build the independent scan engine, bounded persistence, typed results, filesystem accounting, volume history, generated-artifact classification, full bounded Git registry inventory and Docker usage reader. Standard library only; shell-free bounded argument vectors. No filesystem mutation in this story.

Acceptance:

- [x] Starting a scan returns a handle immediately; poll and cancel never wait for traversal, Git or Docker.
- [x] One worker, bounded memory/time/output, partial results and exact coverage reasons. No scans in snapshot or CPU locks; no recurring deep scans.
- [x] Show allocated and apparent sizes separately, handle hardlinks/sparse files, do not follow symlinks/cross mounts, and exclude ancestor/child double counting from any selection estimate.
- [x] All registered worktrees under discovered common directories are represented, including locked/missing/prunable/main entries; registration counts differ from existing-directory counts.
- [x] Root discovery includes configured development roots, discovered registered paths outside roots, temporary worktrees, user caches, tool caches and Docker backing storage within permissions. Unknown/inaccessible sources are reported.
- [x] Disk samples persist atomically/private with bounded retention and real timestamps; a gap produces a chart break. No invented historical measurements.
- [x] Real filesystem tests cover hardlinks, sparse files, permission failure where feasible, cancellation, symlinks, nested artifacts, overflow, restart and corruption.

## Priority 2: transport and native review (US002)

Depends on the fixed JSON contract, not completion of US001. May run in parallel with US001 after its interface handoff. Own `native/Sources/StorageModels.swift`, `StorageStore.swift`, `StorageViews.swift`, integration edits to `Models.swift`, `Views.swift`, `ResourceStore.swift`, `native/Tests/StorageTests.swift` and the compiled helper/build integration described below. Coordinate shared module APIs; do not duplicate scanning or auth.

Acceptance:

- [x] All new endpoints require existing Host/Origin/token protection and strict bounded schemas. No caller-supplied path or command endpoints.
- [x] Native UI starts/cancels analysis, searches/sorts every tab, reveals exact paths, shows stale/partial/error/loading states and continues existing CPU updates.
- [x] A visible Storage section samples only lightweight volume data; deep scans require explicit action. Hiding cancels polling, not an already explicitly requested scan; show its state on return.
- [x] Review sheets list exact selected scope, evidence and effects. Unsupported operations are disabled with reasons; no preselection or destructive action through a generic optimize button.
- [ ] Extended native state and keyboard certification: decode/store tests pass and actual light/dark captures plus major native flows are recorded; exhaustive manual coverage of every state/theme combination remains unverified. This is a validation limitation, not a removed screen or capability.

## Priority 3: selected recovery (US003)

Depends on US001 backend handoff and the reviewed recovery/helper contract. Own recovery portion of `resource_storage.py`, associated filesystem/Git tests and recovery HTTP handlers in recursos.py after US001 handoff. US002 native implementation may continue in parallel. Execute backend ownership sequentially to avoid file conflicts. No new arbitrary-path deletion API.

Acceptance:

- [x] Plans bind random single-use nonce, exact server-issued object IDs, operation, identity, metrics, evidence and expiry. Execution revalidates immediately; changed or incomplete evidence invalidates approval.
- [x] Generated-directory Trash uses native macOS trash semantics, keeps exact receipts and reports no immediate same-volume release. A permanent purge can select only receipt-bound exact Trash items and requires a second irreversible confirmation.
- [x] Linked worktrees use `git worktree remove` without force only after fresh tracked/untracked/ignored, HEAD/upstream, locks, registration and complete process-cwd ancestry checks. Main/current/active/unknown/dirty/ignored/detached or unbacked worktrees are protected. Branch refs, shared repo and config remain unchanged. Never use prune as directory cleanup.
- [x] Cancellation stops before the next target; completed mutations remain reported. Each result records failure/success and before/after volume observation; no false all-or-nothing claim.
- [x] Real temporary Git repositories prove dirty/ignored/untracked/locked/current/active/detached/unpushed rejection and clean non-force removal preserving branch refs and parent config.
- [x] Tests prove replay/expiry/forged ID/path replacement/symlink race/changed metrics refusal and actual Trash receipt persistence across restart, without touching user data.

## Gates and release

Run dual independent judges before implementation. Write tests before each implementation. Run Python unittest suites, native Swift tests and evaluator with actual persistent receipts/history reloaded, then guardian-angel. Native screenshots must cover the major flows; web screenshots do not prove native functionality. Run real destructive fixtures only under disposable isolated test roots. With disk critically low, defer native builds until measured capacity permits; record that as an unresolved validation blocker, not a passing result. Review changes locally; no push, install-overwrite or production deploy without explicit approval.

## Assumptions and decisions

The existing local engine and Python installation remain the deployment model. No new dependency is justified. The simplest alternative is a read-only report; it does not fulfill the requested selected recovery, so the implementation adds only three explicit operations: generated-directory Trash, receipt-bound permanent purge, and protected linked-worktree removal. Docker exact-ID deletion is capability-gated and optional per target; its inventory is required. All visibility sources remain in scope even when cleanup is unsupported.

No real target is approved by this PRD. The load-bearing approval is the user's review of exact measured paths and irreversible effects at execution time. Missing Full Disk Access or incomplete process cwd evidence becomes explicit partial coverage and blocks unsafe operations; do not infer permission or inactivity.

## Required Judge B corrections

The following are acceptance requirements, not optional hardening. The detailed operational contracts in spec.md govern implementation.

- [x] Scans open roots/ancestors and descend using held directory descriptors, O_NOFOLLOW and identity/device checks; a symlink substitution cannot cause outside-root reads.
- [x] Generated-target Trash first moves the exact target via descriptor-relative rename into same-volume private 0700 escrow, immediately verifies its approved identity and only then invokes the native API on escrow. Replacement mismatches stop without deletion. Native fixtures must prove the bridge, the replacement-race boundary and no cross-volume copy before enabling it.
- [x] Complete activity evidence covers all current-UID processes, records PID/UID/start/cwd and per-process status, and compares full enumerations before/after collection. Unknown cwd, PID reuse, membership changes, failure or truncation blocks mutation. A fresh complete snapshot is required before every target.
- [x] Worktree checks reject assume-unchanged, skip-worktree, sparse checkout/index and failed/ambiguous flag inspection without changing the index. Real Git fixtures prove hidden unique content survives refused removal, even where ordinary status appears clean.
- [x] Every effect has durable per-target intent and outcome checkpoints, including per-root purge intent. Restart reconciles exact recorded identities; partial/unknown outcomes never resume automatically or authorize purge. Consumed plan retries return the same operation ID, including after response loss/restart.

The user's five exact `.next` paths remain pending review and approval. Nothing in this document, the judges' reviews or a successful fixture grants blanket deletion authorization. A complete activity observation cannot freeze concurrent writers; the product must explain this limit consistently and refuse uncertain evidence.

## Measured feasibility correction

The native Trash test in `trash-feasibility.md/json` failed: JXA crashed (-11) after moving its disposable 45-byte fixture and before returning its URL. JXA is forbidden for implementation. US002 additionally owns a minimal compiled Foundation executable at `native/FileHelper/main.swift`, its separate executable target, fixed bundled-helper build integration and a real disposable roundtrip test. The server only invokes the fixed verified bundled/local product; clients cannot choose a helper path. Missing or unproved helper disables Trash. Build only after measured safe disk headroom. The durable unknown-outcome protocol remains mandatory even with the compiled helper.

Read-only source coverage includes the observed 219 Chrome signing clones under the current user's `/var/folders/.../X/com.google.Chrome.code_sign_clone` (about 305 GiB summed allocation, APFS sharing caveat). These remain inspect-only until source cleanup semantics are reviewed. Do not broaden this into a temporary-directory sweep or cleanup authorization.

### Activity observer correction

US001 normalizes only verified exact PID/start identities of its own Popen ps/lsof children, recording their lifecycle and inherited protected cwd outside targets. It never excludes processes by executable name. Tests must prove own-child churn can still produce complete coverage while independently launched processes, including external ps/lsof, remain detected and block changed snapshots. This incorporates Judge B's final required correction; implementation and native-helper proof gates remain unchanged.

## Large files and identified simulator-log recovery

US001 emits bounded regular-file rows at least 64 MiB inside verified roots; US002 displays these alongside directories in Carpetas, with type, source, full path and separate allocated/apparent sizes. Ancestor/child totals are not summed. The measured current-user device-simulator log in simulator-log.json accounts for about 18.0 GiB allocation and must remain visible individually.

The existing trash_generated action additionally supports only direct current-user DARWIN_USER_TEMP_DIR regular files with the exact basename pattern `device-simulator[0-9]+\.log`, fresh exact-file closed-handle evidence, UID ownership, nlink 1, stable identity/size/mtime/ctime and all existing approval/escrow/helper protections. Other regular files stay inspect-only. Tests prove open files, changed identities, nonmatching logs and wrong roots are protected. The exact log approval and the five `.next` approvals are independently pending; no real deletion is authorized.

## Verified native activity primitive

The production activity collector uses in-process libproc via ctypes, proven on this Mac to resolve all 749 current-user processes without changes in about five milliseconds (libproc-activity-feasibility.json). This supersedes external ps/lsof enumeration and needs no collector-child exclusion. It retains two full PID/start identity snapshots, per-PID identity checks around cwd, exact SDK structure/return-size validation and every incomplete-evidence refusal. Tests cover short reads, ABI mismatch, PID reuse, unknown cwd and newly launched processes. Exact-file lsof checks for simulator-log handles remain separate. All real cleanup approvals are still pending.

## Approved selection and narrow fourth operation

The user's subsequent explicit messages approve irreversible cleanup of exactly the five previously presented `.next` directories and the exact simulator log. Earlier pending statements are superseded only for those six exact paths; approval is neither a blanket generated-data deletion policy nor a waiver of safety checks. Execution must retain the exact selection and approval evidence.

Native Trash succeeds, but verified Python Trash access is blocked by TCC. Add explicit `purge_generated` as a separate fourth operation, permanently deleting only supported server-issued generated targets from their original verified location with the existing descriptor traversal and durable per-root purge journal. Default Trash remains. No automatic fallback, FDA change, arbitrary-path operation or new cleanup category is allowed. The native action `Eliminar generados definitivamente…` requires exact path/effect review, an initially unchecked irreversible acknowledgment, operation-specific nonce and fresh revalidation.

Generated-directory cleanup additionally blocks active owning projects (including cwd at the parent apps/web) and any tracked Git content found through fresh bounded read-only ls-files. Root symlinks remain blocked; child symlinks can be unlinked as entries without following or touching their targets. Add real filesystem/Git/activity fixtures for all three cases. Judge B must narrowly approve this addendum before implementation enables the new operation; evaluator and guardian remain mandatory before real execution.

The direct-origin extension also rejects any descendant `.git` entry of any type before either generated operation. Real nested-repository preservation tests are required; an empty outer repository ls-files is insufficient. Receipt IDs belong only to purge_receipts, while purge_generated retains scan-issued generated IDs.

## Final operational evidence — 2026-10-27

The user explicitly authorized the exact six original paths in cleanup-authorization.json. All six completed through the reviewed engine and their absence was checked. See cleanup-execution-1793134740563516000.json for actual before/after observations and per-target results. Recursos0.6.0/build7 is installed with a0.5 backup; installation.json records signature and source comparisons. Final tests:271 Python and45 Swift. Initial pending-approval statements above are historical and superseded by this recorded authorization and execution; they never authorize additional targets. Extended manual native accessibility/theme-state certification remains a disclosed validation limitation.
