# US001 backend implementation report

## Result

The observation service and authenticated HTTP transport are implemented in `scripts/resource_storage.py` and `scripts/recursos.py`. Recovery methods deliberately return protected errors until US003 supplies the reviewed identity, activity, staging and durable-operation implementation. There is no user-path cleanup in US001.

`StorageService` owns a separate lock and one cooperative daemon worker. Starting analysis returns a handle; polling and cancellation only copy bounded snapshots or set an event. Storage work does not run in the CPU reader, snapshot lock, inventory refresh or recurring background loop. Volume requests sample metadata and persist genuine observations without walking a tree. The constructor loads capped history but never starts analysis.

The catalog includes home, SaaS/Sites/Code/Workspaces and conventional Projects/Developer scopes, Codex worktrees, developer and user/tool caches, current-UID Claude temporary worktrees, Docker's backing disk, the verified current user's temporary directory, and the distinct Chrome signing-clone source. Missing scopes remain visible and become unavailable when scanned. Server-issued folder and registered-worktree IDs support explicit subsequent expansion. Discovered identities are bound to expansion IDs; replacement directories are refused.

Directory scanning opens absolute ancestors and descendants through held descriptors with `O_NOFOLLOW`, compares opened identities, skips device boundaries, and never descends symlinks. Shallow discovery exposes sibling projects and aggregate folders before deep artifact accounting. Global time, entry, depth, object and command-output limits apply, with per-root entry shares and explicit pending scopes. Allocated blocks and apparent bytes are distinct; hardlink accounting is deduplicated within the scan and sparse files are tested. Partial totals remain partial and do not promise exclusive APFS recovery. Regular files of at least 64 MiB are visible as `kind: file`; all objects include `entry_type` and `source`. Files stay inspect-only.

Git inventory reads `worktree list --porcelain -z` once per discovered common directory and preserves main, linked, locked, missing and external registrations. External registrations are not automatically traversed. A small Python exec launcher changes cwd to an inherited directory descriptor before launching read-only Git; macOS `/dev/fd/<n>` cannot itself be used as Git's directory. Git commands retain `GIT_OPTIONAL_LOCKS=0`, a five-second maximum and bounded output. Registration completeness is relative to discovered repositories, not all repositories on the machine. Worktree status and activity fields remain unknown until the recovery implementation obtains fresh evidence.

Docker observation requires a local Unix endpoint, never starts Docker Desktop, and requests bounded detailed machine-readable usage. Images, volumes and builder-cache records remain inspect-only. Numeric or recognized unit-formatted logical sizes are reported as apparent bytes; host allocation is unavailable for logical Docker records. Unsupported or failed machine interfaces produce an explicit unavailable record and partial scan. The Docker backing file is separately measured through its verified parent.

History uses atomic descriptor-relative replacement, fsync, mode 0700 for the storage directory, mode 0600 for files, a versioned schema, at most sixteen volumes and 720 samples per volume. Restart, clock reversal and gaps produce history breaks. Corrupt history and persistence failures are visible warnings. Unknown accounting is null rather than zero.

## Verification

Tests were written before implementation. The first observation-suite run failed with `ModuleNotFoundError: No module named 'resource_storage'`; the first HTTP-suite run returned 404 instead of the required authenticated storage response. The later regular-file fixture first failed because no file row existed. These failures preceded the corresponding implementations.

The focused command passed eleven tests:

```
python3 -B -m unittest discover -s .agents/skills/resource-guard/scripts -p 'test_resource_storage*.py' -v
```

Coverage includes actual sparse files and hardlinks, symlink non-traversal, generated directories, explicit expansion, replaced scope refusal, actual Git commits and external/locked/missing registrations, history reload and corruption, private file permissions, ENOSPC reporting, fair partial discovery, deadlines, permission failure, pagination beyond 200 rows, local Docker inventory and remote refusal, HTTP Host/Origin/token protection, duplicate JSON/query rejection, unknown fields and caller paths, request limits, scan busy/cancel, and a real HTTP CPU request while an injected scan worker is blocked. Fixtures use sparse files and small temporary directories, with no large allocation or build.

The complete existing Python suite also passed:

```
python3 -B -m unittest discover -s .agents/skills/resource-guard/scripts -p 'test_*.py'
Ran 89 tests in 17.521s
OK
```

The focused eleven-test suite was rerun successfully after the final observer changes. No Vitest, build, installation, push or commit was performed.

## Sequential recovery handoff

US003 now owns `resource_storage.py`, the recovery test additions and storage HTTP evolution. There are no outstanding edits running in this worker. `StorageError` carries `status` and bounded transport `details`; `dispatch(method, path, query, body)` returns `(status, payload)`. All current mutation stubs are disabled. The HTTP handler authenticates storage routes before dispatch and rejects duplicate JSON keys, transfer encoding, duplicated Content-Length and bodies larger than 4,096 bytes.

The service exposes `_scans`, `_catalog`, `_anchors`, `_process_provider`, `_command_runner`, `_lock`, `state_dir`, and the fixed public methods from the specification. Current scan internals `_created` and `_cancel` are never serialized. Public object snapshots are deep copies. Recovery must preserve the short-lock rule and serialize mutations with the active scan worker. The scan inventory never invokes the process provider and never treats unknown process evidence as inactivity.

The agreed staging basename is `.recursos-escrow-<operation_id>`. US001 does not construct staging directories or invoke a Trash helper. The constructor runner supports `timeout`, `env` and `pass_fds`; `_command` uses a descriptor-bound launcher for Git.

## Assumptions and remaining gates

No migration or feature flag is required. Existing Python and native engine deployment remain unchanged. No real target has been authorized by this implementation.

Activity enumeration, verified collector-child normalization, complete fresh cwd coverage, exact simulator-log closed-file evidence, native Trash helper acceptance, durable recovery intents and receipts, replay protection, worktree-removal eligibility, purge, crash reconciliation and all mutation fixtures belong to US003. These are required release gates, not implemented capabilities of observation. The native integration, independent evaluator, guardian-angel review and final end-to-end release gates remain owned by the orchestrator and native/recovery workers.

No claim of complete disk coverage is made. Permissions, mounted scopes, budgets, inaccessible or missing registrations, absent Docker support and concurrent filesystem changes remain explicit limitations. A successful observation test is not permission to delete user data.
