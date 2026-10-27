# Implementation specification

## Additive snapshot contract

Preserve existing `/api/state`, `/api/cpu`, `/api/detail` and action behavior. Extend state with `projects`, `alerts`, `alert_settings`, `docker` and `origin_coverage`. All new Swift fields are optional/defaulted so old snapshots remain decodable. Existing CPU and per-core measurements remain untouched.

Use these JSON records (timestamps are epoch seconds; durations are seconds; CPU percentages are own host-process percentages where 100 is one core):

```text
ProcessIdentity = {pid: int, start: string}
OriginEvidence = {status: "known"|"unknown"|"shared", cwd: string|null,
 canonical_path: string|null, project_id: string, display_name: string,
 source: "cwd:lsof"|"ancestor-session"|"docker-compose-label"|"none",
 observed_at: number|null, reason: string|null}
Project = {id: string, name: string, canonical_path: string|null,
 repository_path: string|null, identities: [ProcessIdentity], session_identities: [ProcessIdentity],
 providers: [string], own_cpu: number|null, core_equivalents: number|null,
 rss_bytes: int, measured_count: int, process_count: int,
 interval_start: number|null, interval_end: number|null,
 intervals_equal: bool, limitations: [string]}
Alert = {id: string, episode: string, kind: "age"|"low_cpu"|"possible_forgotten"|"docker_review",
 subject_id: string, title: string, evidence: [string], measured_at: number,
 observed_seconds: number, coverage: "continuous"|"partial"|"age_only",
 confidence: "observed"|"possible", review_action: "process_detail"|"docker_detail",
 identity: ProcessIdentity|null, snoozed_until: number|null, acknowledged: bool}
AlertSettings = {version: 1, age_seconds: number, low_cpu_percent: number,
 low_cpu_seconds: number, max_gap_seconds: number, enabled: bool}
DockerInventory = {status: "loading"|"ready"|"unavailable"|"timeout"|"stale"|"unsupported_context",
 measured_at: number|null, context: string|null, containers: [Container],
 images: [ImageFinding], truncated: bool, reason: string|null}
```

Each generic `ProcessRecord` and detailed record gains `origin: OriginEvidence?`. Project titles show the path; provider/executable is secondary. Unknown records say `Origen desconocido` and a reason, including permission/timeout, not collected due to budget, disappeared identity, or no reliable folder. Shared records say `Compartido` and explain the boundary. Retain the current short `project` only for compatibility.

## Backend functions and ownership

```python
def collect_origins(rows: list[dict], now: float) -> tuple[dict[tuple[int,str],dict], dict]: ...
def project_identity(cwd: str) -> dict: ...
def build_projects(rows: list[dict], agents: list[dict], origins: dict) -> list[dict]: ...
def evaluate_alerts(rows: list[dict], projects: list[dict], settings: dict, now: float, monotonic_now: float) -> list[dict]: ...
def load_alert_preferences() -> dict: ...
def save_alert_preferences(value: dict) -> None: ...
def docker_inventory_cached(now: float) -> dict: ...
```

These are local functions in the existing backend, not a new framework. Pass explicit times into pure aggregation/evaluation so fixtures are deterministic. State mutation uses the existing lock/write conventions and one lock for alert/Docker mutable state.

### Origin collection and grouping

Deduplicate current PID/start rows before collection. One lsof cwd batch has a hard three-second timeout, positive/negative 60-second cache and at most 256 identities: 64 highest-own-CPU eligible user workloads, 64 recognized agent/session roots and 128 associated descendants, filling in that priority order. Ties sort by PID. Existing roots beyond the bound remain visible with `not_collected_budget`. A cache hit is not a current identity check: compare start before applying it. Never call `cwd_for` per missing generic row.

Canonicalize existing absolute cwd with realpath. Walk upward to the nearest `.git` directory or `.git` file; that directory identifies the checkout/worktree. A worktree `.git` file may yield common-repository metadata by reading local gitdir/commondir with bounded file reads, but never merges worktrees. For non-repository cwd, use its exact canonical directory. Never use basename, process name, SaaS/Sites heuristic, arbitrary parent folder, command arguments or Compose project name as identity. IDs are `path:` plus canonical path, or reserved `unknown`/`shared` buckets.

Prefer a process's own known cwd. Without it, a current uniquely identified nearest recognized agent ancestor may supply ownership with source `ancestor-session`; detect cycles and independent nested roots. Explicit conflicting/multiple evidence remains shared/unknown with explanation. Workloads without reliable evidence stay unknown. Do not assign host virtualization processes from Compose/container labels.

Build totals exclusively from each original live own PID/start record once. Never sum tree_cpu or duplicate records across projects. Missing measured CPU remains null when none are measured; partial sums disclose measured_count and excluded identities. Sum measured own CPU even when intervals differ only with `intervals_equal=false` and a visible mixed-window limitation; do not assert exact host reconciliation. cores = own_cpu / 100. RSS is the sum of resident sets and may double count shared pages. Individual tree details remain available but are not additive project totals.

### Alerts and continuous observation

Observation mode is explicitly `Mientras Recursos está visible`. Do not add background per-session collection or notifications that imply hidden coverage. Fresh visible snapshots drive alerts. An eligible low-CPU interval has measured own CPU, stable PID/start, positive interval length, no overlapping prior interval and interval endpoints no older than max_gap_seconds. Defaults: age 86400, low CPU <1%, low duration 900, max gap 24. Sleep/wake, restart, paused/hidden inventory, missing identity, nonmeasured sample, backward clock or a gap reset continuity. A single interval longer than max_gap is rejected rather than credited. Persistent preferences never restore a low-CPU run.

Maintain a contiguous below-threshold run by identity from valid interval duration, not wall-clock process age. Age alert uses process start/age alone and says `Sesión antigua`; low-CPU alert says `CPU baja observada durante …`. Possible forgotten requires both age and low-CPU predicates and no active managed test. Its confidence is possible and its evidence explicitly states that low CPU does not prove abandonment. Deduplicate simultaneous age/low-CPU hints under the stronger review card while retaining all facts in evidence. Ports and PPID1 may be shown as context, never as proof. Quiet databases and waiting sessions are legitimate review outcomes.

Alert ID binds kind and subject PID/start (or Docker context/container ID), and episode binds the continuous predicate run. Acknowledgment suppresses that episode until it ends; snooze suppresses until expiry and then requires fresh qualifying evidence. Do not persist unrelated command lines.

### Persistence and endpoints

Store `STATE/alert-preferences.json` with version 1, validated settings and suppression records. Use owner-only permissions and atomic temporary-file replacement. Preserve the last valid preferences on write failure; return an error. Unknown versions/corrupt reads use explicit defaults and report a recoverable warning. Prune suppression entries after subject exit/expiry, retaining only bounded recent acknowledgments (maximum 512).

Add authenticated `POST /api/alerts/preferences`, payload `{settings: AlertSettings}`, and `POST /api/alerts/ack`, payload `{id, episode, mode:"acknowledge"|"snooze", seconds?:3600|86400}`. Reject unknown IDs/episodes, nonfinite numbers, unknown fields, invalid version and invalid thresholds (age 60–31536000; CPU 0–100; duration 15–604800; gap 1–300). Use existing 4096-byte request limit. Respond 200 with persisted state; 400 on validation; 500 on write error. Existing Host/Origin/token checks apply. No new `/api/action` destructive kind is introduced.

### Docker bounded cache

Use one background worker and a 60-second cache; reading the cache never blocks snapshot or `/api/cpu`. Discover CLI without launching Desktop. Check the configured context; only an available local endpoint is supported initially, with explicit unsupported remote context. Run only read-only CLI commands with argv arrays, timeout three seconds per command and total ten seconds per refresh. Bound IDs at 64 and output at 1 MiB; report truncation. Use `docker ps -a --format` for IDs and filtered inspect JSON fields (ID, name, state, created/started/finished timestamps, only Compose ownership labels), never full raw inspect or environment variables. Structured labels preserve commas. Stats use `--no-stream` only for bounded running IDs; absent stats are null. Dangling-image inventory is read-only and bounded separately at 64 results. No daemon launch, Desktop open, prune, stop, rm, restart or mutation command exists.

Container record includes context, ID, name, state, timestamps, Compose working_dir/config_files/project/service, evidence source, CPU/memory stat values and their measurement domain. A known existing absolute Compose workdir can link to a project as container evidence; absent/stale paths stay explicitly unverified. Container CPU/memory never contribute to host Project CPU/RSS or host VM totals. Stopped age, quiet running status and dangling image each have separate review findings; none says safe to delete. On failure retain last successful data with stale timestamp and error reason.

## Native behavior

Add Projects and Alerts sidebar sections without removing existing ones. Project selection reveals full canonical path, providers, own totals/coverage and member rows; selecting a member reuses the existing identity-checked process inspector. Process lists and selected details show origin ahead of generic executable labels. Alerts select the evidence inspector, with acknowledgment/snooze and native settings form. Every state supports loading, empty, unavailable, stale and truncated feedback. Use semantic SwiftUI colors and system controls; verify Dark, contrast, keyboard selection and minimum window size. The HTML is a review reference only.

## Test matrix and completion contract

Backend fixtures must cover same basename/different paths; symlink identity; `.git` worktree file; nonrepo directory; unreadable/disappearing cwd; bounded batch and negative cache; nested independent agents; child with different known cwd; duplicate PID and reused PID/start; shared/unknown; null and mixed CPU intervals; RSS caveat; generic process and selected-detail origin. Assertions prove disjoint identity membership and measured own totals.

Fake-clock alert tests cover threshold boundaries, age without CPU, legitimate listener/PPID1, active test, overlapping interval, missing sample, hidden interval, pause, sleep-sized interval, monitor restart, backward clock, snooze expiry, episode acknowledgment and changed start identity. A real temp-state integration test writes settings/snooze, restarts backend state and reads persisted JSON; failed replace retains old file.

Docker tests inject a command runner: CLI absent, daemon unavailable, remote context, timeout, oversized/truncated inventory, commas in Compose labels, stale successful cache, no duplicate worker, and independent CPU response. Assert exact read-only argv and that no environment/full inspect data leaks. Container-domain stats cannot alter host totals.

Run Python suite and Swift build/tests. Independent native tester records screenshots for Projects, drilldown, unknown generic origin, Alerts, settings persistence, Docker unavailable and Dark, including minimum size and keyboard flow. Benchmark records actual timing distributions and hidden-window inventory count. SPEC_DONE means contracts/documents exist; it does not assert implementation, UI approval, tests, performance or release readiness.

## Shared concrete transport keys

`Container = {id:string, name:string, state:string, created_at:string|null, started_at:string|null, finished_at:string|null, compose_project:string|null, compose_service:string|null, compose_working_dir:string|null, compose_config_files:string|null, project_id:string|null, ownership_status:"known"|"unverified"|"unknown", source:"docker-inspect-compose-labels", cpu_percent:number|null, memory_bytes:int|null, stats_measured_at:number|null, accounting_domain:"container"}`. Raw Docker timestamp strings are retained; parsed ages must tolerate invalid timestamps. Compose config files remain the original string, not a comma-split array.

`ImageFinding = {id:string, created_at:string|null, size_bytes:int|null, kind:"dangling_image", reason:string}`. `origin_coverage = {eligible_count:int, queried_count:int, cached_count:int, known_count:int, unknown_count:int, truncated:bool, measured_at:number, max_identities:256}`.

Both preference POST endpoints return `{settings:AlertSettings, suppressions:[{id:string, episode:string, mode:"acknowledge"|"snooze", until:number|null}], warning:string|null}`. Default settings use `max_gap_seconds:24` to tolerate the existing visible refresh cadence while still resetting discontinuities.

Native store keeps `selectedProjectID`, `selectedAlertID` and `selectedMemberIdentity` separately from the existing section row selection. Switching project clears member selection; selecting a member requests `/api/detail?pid=…&start=…`; a late reply is ignored when selection generation differs. Alert subject navigation selects the corresponding section/member without manufacturing a new process identity.

## Gate corrections: bounded origin worker, observation epoch and Docker pinning

These constraints supersede any synchronous path-enrichment implication above. Origin collection and filesystem identity resolution run in one asynchronous worker; snapshots only copy cached results or return explicit `pending`/unknown evidence. Never hold shared-state locks during lsof, subprocess reads, realpath or filesystem I/O. Only one origin worker may exist; if filesystem I/O stalls, publish unknown after the deadline and do not launch a replacement until that worker exits. Per refresh, allow at most 256 identities, 64 ancestor hops per directory, 256 filesystem metadata probes and an aggregate three-second scheduling budget. Checks occur between operations; an uninterruptible filesystem call is not claimed to be forcibly cancellable. This is why snapshot/CPU reads must never wait for the worker.

Metadata reads use O_NONBLOCK, verify fstat is a regular file before reading, and cap each .git/gitdir/commondir read at 8 KiB. Reject FIFO/device/socket metadata, excessive indirection and malformed paths; never execute git configuration or hooks. Cache success and failure for 60 seconds, prune exited identities, retain at most 256 live origin entries and 512 total cache/history entries under PID churn. A missing/stalled origin explicitly describes incomplete evidence. Compose config_files are display-only evidence and never instructions to open files.

After lsof completes, revalidate every returned PID/start in one targeted ps batch against the original identities before publishing cwd. A reused or exited PID is rejected. Cached evidence also requires the current identity match. Treat malformed/control-character lsof paths as unknown rather than attributing a split path to another PID. Render names/paths as text; Finder reveal uses a native file URL, without shell interpolation.

Native sends `X-Recursos-Observation: <UUID>` on visible, unpaused `/api/state` requests. It replaces the UUID on visibility loss, pause, wake and observation restart, and starts a new UUID when visible observation resumes. Server stores one active observation epoch and resets all contiguous low-CPU runs whenever the epoch changes; requests without an epoch never accrue observed low CPU. The first interval after an epoch reset is discarded, including a cached state interval, so no sample spanning a hidden/paused boundary is credited even if shorter than max_gap_seconds. Repeated cached snapshots never count twice. Keep the existing five-second state cache and independent CPU endpoint; observation processing outside that cache considers only a genuinely new measured interval wholly after the epoch baseline. Monotonic interval durations govern continuity; wall-clock discontinuity resets it. UUID input is syntax validated and bounded to 36 characters. This protocol provides observation continuity, not authorization.

Resolve the effective Docker endpoint with explicit Docker environment precedence before any workload collection: consider DOCKER_CONTEXT, DOCKER_HOST and the selected default context, then inspect only the necessary endpoint metadata. Reject anything except an absolute local `unix:///…` socket endpoint. Resolve once per refresh and pin every subsequent Docker command with explicit `--host <validated-endpoint>`; pass a sanitized environment removing DOCKER_HOST, DOCKER_CONTEXT, DOCKER_TLS_VERIFY, DOCKER_CERT_PATH and other DOCKER_* connection overrides. Do not include endpoint credentials in diagnostics. Context changes during a refresh cannot change the pinned endpoint. Do not launch a daemon or Desktop.

Use a dedicated bounded subprocess runner for origin and Docker external calls. Read stdout incrementally, stop at the 1 MiB cap, and terminate then reap only the worker's own child on overflow or deadline. Bound stderr similarly (64 KiB) and never expose raw potentially sensitive output in UI. Each Docker command receives min(three seconds, remaining refresh deadline), with a single ten-second monotonic refresh deadline. No capture-then-truncate implementation satisfies this contract. No lock is held while waiting. Docker refresh is snapshot-triggered only: one in-flight worker, no hidden polling or worker self-rescheduling.

Preference reads are bounded to 128 KiB and accept only regular files. Reject booleans in numeric settings, NaN/infinity, unknown keys and malformed suppression records. Serialize concurrent preference/ack writes; use owner-only regular temporary files and publish new in-memory state only after atomic replacement succeeds. Authentication occurs before request-body parsing or state mutation.

Additional required regressions: local context plus remote DOCKER_HOST/DOCKER_CONTEXT override; context changes between inventory and stats with unchanged pinned --host; sanitized subprocess environment; FIFO .git; >8 KiB metadata; >64 ancestors; stalled realpath with responsive state/CPU and no replacement-worker growth; PID exit/reuse during lsof; newline/control-character paths; stdout overflow while streaming; elapsed total deadline and own-child reaping; bounded cache under churn; no hidden self-rescheduling; fresh CPU responses during simultaneous Docker and origin timeouts. Fake-clock epoch tests must hide/pause and reopen within max_gap, prove the first crossing interval is rejected, and prove repeated cached state is not credited. Real temporary-state tests must exercise concurrent settings/ack writes, failed replacement, malformed records and restart readback. Independent performance evidence must separate pure bookkeeping from external/filesystem wait time.

## E2E correction: retain bounded previous folder evidence during refresh

The native E2E test observed that expiration of the 60-second origin cache temporarily removed known projects and broke selection while the existing asynchronous worker refreshed them. Preserve the most recent successful origin for the same current PID/start while revalidation is pending, up to an absolute evidence age of 120 seconds. This is bounded previous evidence, not an extension of the 60-second fresh-cache TTL: keep the original `observed_at`, set `reason` to `Carpeta anterior; actualización pendiente`, and add that same explanation to the affected project's `limitations`. Inherited ancestor evidence must retain this explanation as well. No new transport state is required.

A successful refresh replaces the previous folder, including a changed cwd. A completed failed refresh publishes explicit unknown evidence and does not continue displaying an older success. Evidence older than 120 seconds becomes unknown while an unfinished worker remains the sole worker. A reused PID with a different start never receives the previous identity's origin. Snapshot requests still perform no origin filesystem reads and never wait for refresh. Cache selection bounds and the no-replacement-worker rule are unchanged.
