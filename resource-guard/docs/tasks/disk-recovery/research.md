# Disk analysis and selected recovery: research

The objective is to explain the collapse in available disk capacity and enable recovery from explicitly selected, verified targets without risking source work. The incident report moved from roughly 1 TB free through 180 GB and 20 GB; the parent session observed only 2.2 GiB free with about 1.7 TiB used. These are observations at different moments, not a measured history or proof of a particular cause. Avoid builds and broad scans while capacity is critically low.

## Repository evidence

The canonical project is `~/.agents/skills/resource-guard`, a real directory. The graph project is `Users-elihuvillaraus-.agents-skills-resource-guard`; graph search located Section and ResourceStore, but did not expose Python handlers. Direct source inspection was therefore necessary. `scripts/recursos.py:1457` owns a localhost ThreadingHTTPServer. Its Handler enforces Host, Origin and X-Recursos-Token; JSON POST bodies are bounded to 4,096 bytes. `/api/state` holds cache_lock while snapshot executes, and CPU uses a separate CPUReader. Storage must never run under that cache lock or join snapshot. ResourceStore.request and checkedData already implement authenticated native transport; expose internal wrappers rather than duplicating connection/token discovery. Section is in Models.swift; MainView content and inspector routing are in Views.swift. Native Package.swift automatically includes Sources and Tests. `resource_docker.py` already has a bounded subprocess reader and read-only inventory; keep its existing behavior.

The source skill requires standard-library Python, native SwiftUI/AppKit components, visibility-aware heavy work, no global process cleanup, and local review before installation. Apple design and native/DESIGN.md favor system typography, sidebar/table/inspector, semantic color, and explicit irreversible confirmation. The ASCII layout was written before the standalone review HTML.

## Observed Git scope

`worktree-inventory.json`, timestamp 2026-10-27T15:08:11.893211, inventories roots Docs/SaaS and Docs/Sites: 60 unique common Git directories, 376 registrations and 374 existing paths reported by the scout, including 153 under `.claude/worktrees` and 14 under temporary paths. Existing, registered, prunable and safe-to-remove are separate properties. Some entries have stale/prunable metadata despite existing paths. The scout explicitly did not inspect dirty status, ignored data, upstream safety or descendant process activity. None is an approved deletion candidate. Full inventory must retain every registered record, including missing/unknown paths; pagination cannot silently omit them.

## Measurement decisions

Use statvfs for available/capacity per mount and bounded `diskutil ... -plist` for APFS/container identity where available. Volumes can share APFS capacity, so display container identifiers and do not aggregate free space. Walk only explicit server-owned root IDs, never follow symlinks, never cross devices automatically, deduplicate hardlinks by (device,inode), and distinguish apparent st_size from allocated st_blocks*512. Allocation is an estimate of filesystem-accounted blocks, not guaranteed reclaimable bytes: APFS clones, snapshots and shared extents cannot be reconciled from stat. A sparse Docker disk can appear very large logically while consuming fewer blocks. Docker engine accounting and its backing disk are separate overlapping views.

Directory traversal has no known denominator; show processed entries, current root and elapsed time rather than fabricated percentage. Record skipped paths, unreadable directories, bounded truncation, pending roots and cancellation. Largest-folder and development rows are views of the same canonical objects; never add them twice or sum ancestor and child rows. Show observed volume capacity before/after an operation, not a promise that selected allocation will be freed.

## Minimum implementation

One new Python module, `resource_storage.py`, owns an on-demand single worker, scan state, capped disk history and recovery plans. Reuse HTTP server/auth and native transport; no daemon, dependency, filesystem watcher or scan on the eight-second state poll. New Storage Swift models/store/view isolate feature logic. Inventory folders, development artifacts, all discovered worktrees and Docker disk usage. Only positively classified generated directories and safe linked worktrees get supported recovery actions; arbitrary folders remain visible and inspectable. Native Trash is the default for generated directories and does not immediately free same-volume space. A separate permanent action may purge only exact receipt-bound items sent to Trash by Recursos. Git remove is separate, non-force, irreversible, and preserves branch refs/common repository/config. Docker cleanup is disabled unless a particular installed API supports exact selected IDs; read-only Docker visibility is mandatory and complete within declared bounds. No volume deletion or global prune.

## External judgment and limitations

Rigor is GA because the feature can destroy data. Before implementation, two independent judges must validate PRD/spec/design. Before delivery, require evaluator persistence checks, guardian-angel, Python tests using real temporary files/Git repos, native tests, and actual native screenshots. Native Trash bridge feasibility must be proven on disposable files before enabling recovery. Any unproved bridge, activity coverage, path identity or upstream check disables the affected action. No current permission authorizes deleting real user paths. Implementation and read-only analysis are independent of that approval.

## Subsequent measured evidence

The JXA Foundation test failed with exit -11 after moving its own 45-byte fixture; no resulting URL was returned. See trash-feasibility.md/json. It disproves the proposed scripting bridge's feasibility on this machine. The revised contract uses a tiny compiled Foundation helper at a fixed bundled path and requires an actual disposable roundtrip before enabling Trash. The failure validates the need for durable unknown-outcome recovery.

The incident scout also measured 219 current-user Chrome signing clones at roughly 305 GiB summed allocated accounting under `/var/folders/.../X/com.google.Chrome.code_sign_clone`. Shared APFS blocks may make that different from exclusive/reclaimable storage. Include these paths in visibility only; cleanup semantics are unreviewed and no broad temporary sweep is allowed.

## Large regular-file finding

simulator-log.json records a direct current-user temporary `device-simulator5558622061216318514.log` with 19,359,199,232 allocated bytes, nlink 1 and no handles in that observation. A folder-only inventory would conceal this contributor. The revised contract emits bounded regular files at least 64 MiB, labels source/type and keeps ordinary files inspect-only. A narrow simulator-log classifier may use the same selected Trash flow only with fresh closed-file checks and exact approval, currently pending.
