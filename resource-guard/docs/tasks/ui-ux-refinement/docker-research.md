# Docker operational UI: research and proposed contract

Research date: 2026-10-28. This document records read-only observations and a proposed implementation contract. No containers, networks, volumes, images, or application data were changed.

## Existing implementation and verified environment

Graph discovery located `DockerInventory`, `ContainerRecord`, and `DockerView` in `native/Sources/ProjectModels.swift` and `native/Sources/ProjectViews.swift`. Python scripts are inspected directly because they are excluded from graph discovery.

`scripts/resource_docker.py` already supplies an asynchronous, snapshot-triggered inventory, one worker, a 60-second attempt interval, a 10-second overall deadline, a maximum of 3 seconds per command, a maximum of 64 container IDs and 64 dangling image IDs, and bounded output (1 MiB stdout, 64 KiB stderr). It strips `DOCKER_*` variables and pins approved commands to a resolved local UNIX endpoint. It projects selected inspect fields and Compose labels instead of exposing full inspect output or environment values. Failed refreshes retain the earlier timestamp and mark cached data stale.

The installed CLI reports version `29.7.2`. Read-only context discovery found `desktop-linux` and a UNIX endpoint. A filtered `info --format '{{json .ID}}'` returned a daemon identity. A bounded `ps -a --no-trunc` returned 63 container IDs. A selected container's filtered `inspect --type container --size` successfully returned integer `SizeRw` and `SizeRootFs` fields. This verifies the capability on one existing container, not completeness or performance across every container.

Installed `docker system df --help` advertises both `--verbose` and `--format`. Actual `system df -v --format '{{json .}}'` and `system df -v --format json` requests each exceeded a 3-second deadline; a later template request exceeded 8 seconds. No usable disk inventory was obtained. Do not run this expensive command on every snapshot or silently extend the existing inventory budget. A disk timeout must not hide otherwise valid CPU, RAM, state, or identity data.

The [versioned CLI formatter source](https://raw.githubusercontent.com/docker/cli/v29.7.2/cli/command/formatter/disk_usage.go) shows that verbose mode constructs `Images`, `Containers`, `Volumes`, and `BuildCache` groups and executes the requested template over them. Therefore `-v --format '{{json .}}'` has a code-supported JSON shape, but its successful execution on this daemon remains unverified. Treat the literal `--format json` variant as unverified for verbose mode; the template path is explicit in source. Group objects use formatter field names and human-readable size strings, rather than an Engine API raw `UsageData` schema. Existing `resource_storage.py` accepts both string sizes and a possible raw usage shape, but its current tests use fixtures and do not establish real-daemon support.

## Smallest inventory and enrichment design

Keep the existing `snapshot.docker` envelope and light inventory behavior. Add daemon identity and per-section coverage without synchronously adding size queries to every inventory. Retain a maximum of 64 inventory containers and explicitly report truncation. A truncated inventory cannot produce a complete project teardown plan.

Use a selected-detail query for one exact, inventoried, full 64-character container ID. Run filtered `inspect --type container --size --format TEMPLATE ID` with the existing bounded runner. Project only identity, state/start/finish/created timestamps, restart count, Compose project/service/working-directory/config-file labels, `SizeRw`, `SizeRootFs`, selected mount metadata, and selected port bindings. Never return `.Config.Env`, command arguments, arbitrary labels, credentials, full inspect output, or full volume driver options. A failed size query may fall back to the same filtered inspect without `--size`; it must retain explicit `disk_status` and `disk_reason` fields.

Disk fields mean:

- `writable_bytes` is `SizeRw`, the writable layer relative to the image. This is the relevant data-loss warning when removing a container.
- `rootfs_bytes` is `SizeRootFs`, files in the container including its image view. Do not add this across containers or label it exclusive disk consumption.
- Mounted volume bytes are a separate metric and may be unavailable. Ordinary volume inspect does not establish used bytes. Do not traverse a daemon mountpoint on the Mac, launch helper containers, or run `exec du` to fill this gap.
- A separately requested, cached, bounded verbose disk-usage query can enrich volume names and sizes. Deduplicate shared volumes and images; preserve missing, negative, malformed, truncated, and timed-out values as `null`, with a reason. Human-readable rounded formatter sizes are estimates.
- `docker stats` Block I/O is transfer volume, not occupied disk bytes. Docker logical bytes do not establish exclusive host APFS allocation or space guaranteed to be freed.

Calculate running uptime from a valid `StartedAt` and the actual observation wall time only when state is `running`. Invalid/zero/future timestamps produce `null`. Created age and current running uptime must be separate. CPU percent and RAM stay in the container accounting domain and retain their stats timestamps. Do not sum them into host measurements.

## Exact proposed API shapes

All new routes use the existing local Host/Origin/token validation. POST parsing should reuse the strict storage request framing rules: one Content-Length, no transfer encoding, a 4,096-byte limit, duplicate-key rejection, finite JSON numbers, and exact allowed field sets. Reject free paths, endpoint strings, raw Compose arguments, arbitrary flags, and unknown fields. Error text must not expose daemon stderr or sensitive paths.

`GET /api/docker/detail?id=<full-id>` returns:

```json
{
  "status": "ready",
  "measured_at": 0,
  "daemon_id": "server-derived",
  "container": {
    "id": "full-id",
    "created_at": "RFC3339",
    "started_at": "RFC3339",
    "state": "running",
    "uptime_seconds": 0,
    "writable_bytes": null,
    "rootfs_bytes": null,
    "disk_status": "unavailable",
    "disk_reason": "size_timeout",
    "mounts": [{"type": "volume", "name": "name", "destination": "/data", "read_write": true}],
    "networks": [{"id": "full-network-id", "name": "display-only"}]
  },
  "coverage": {"complete": true, "reasons": []}
}
```

The numerical zero values above illustrate types, not fallback values. Unknown timestamps and sizes are null. Existing container record fields may be included unchanged.

`POST /api/docker/plans` accepts exactly one of:

```json
{"operation":"start","container_id":"full-id"}
{"operation":"stop","container_id":"full-id"}
{"operation":"restart","container_id":"full-id"}
{"operation":"project_down","project_name":"known-inventoried-project"}
```

A project name is a lookup key into fresh server-discovered labels, never a CLI argument supplying configuration. Reject ambiguous same-name groups with inconsistent canonical working directories or label evidence. The server selects exact IDs, not user-provided container lists. Planning must fetch a fresh, bounded, complete project membership list, projected identity and mounts for every member, and eligible exact network identities. Fail planning closed if any required enumeration is truncated or unavailable.

The plan response includes `plan_id`, `operation`, `created_at`, `expires_at` (60 seconds after creation), `nonce`, `confirmation`, `effect`, `requires_irreversible_acknowledgement`, `targets`, `retained_volumes`, `retained_images`, `retained_networks`, `coverage`, and `warnings`. Every container target records full ID, display name, created/start identity, current state, Compose project/service, mount summary, and writable-layer loss. Every network target records full ID, creation identity, project labels, and reviewed empty membership. Bind the plan internally to exact local endpoint, daemon ID, target fingerprints, operation, approved signal/timeout policy, and current server session. Do not expose or accept endpoint overrides.

For stable native decoding, use this exact common target record in plan and operation responses: `{"kind":"container|network","id":"full-id","name":"display-name","created_at":"RFC3339-or-null","started_at":"RFC3339-or-null","state":"running-or-null","compose_project":"name-or-null","compose_service":"name-or-null","writable_bytes":null,"mounts":[],"steps":[]}`. A step is `{"action":"start|stop|restart|remove_container|remove_network","intent_at":null,"outcome":"pending","verified_at":null,"error_code":null}`. All fields are present; unavailable values are null, and network-only irrelevant container fields are null/empty. The plan's `steps` already enumerate the reviewed action order. `retained_volumes` contains `{"name":"volume-name","reason":"preserved"}`; `retained_images` contains `{"id":"image-id","reason":"preserved"}`; `retained_networks` contains `{"id":"network-id","name":"display-name","reason":"external_or_unverified|in_use|not_reviewed"}`. `warnings` and `coverage.reasons` are arrays of displayable strings. JSON timestamps on plan, operation, and step records use Unix seconds; Docker identity timestamps retain their exact RFC3339 strings.

`POST /api/docker/execute` accepts exactly `plan_id`, `nonce`, and exact server `confirmation`. For `project_down`, also require the boolean `irreversible_acknowledged: true`; reject that field for start/stop/restart. Return `202` and `operation_id` once durable intent exists. Duplicate requests for the same plan return the same operation and never schedule another mutation. A mismatched nonce/confirmation is rejected; a replay of an already consumed valid token returns its original operation, not a second execution.

`GET /api/docker/operation?id=<operation-id>` returns `operation_id`, `plan_id`, `operation`, `state`, `active`, `started_at`, `finished_at`, `targets`, `warnings`, and `reinspection_required`. States are `queued`, `running`, `completed`, `partial`, `failed`, or `unknown`. Per-target steps include exact ID, action, intent timestamp, outcome (`pending`, `succeeded`, `already_absent`, `already_stopped`, `blocked`, `failed`, `unknown`), verified timestamp, and safe error code. Completion requires fresh postcondition evidence. A timeout or missing subprocess response is never success.

An explicit cancellation route is optional for the initial bounded operation, but if exposed it stops scheduling subsequent steps and cannot promise rollback or cancellation of an already accepted daemon command. UI dismissal does not cancel the server worker.

## Safe project teardown and operation journal

Do not execute raw `docker compose down` from stored working-directory/config-file labels. A file may change, include untrusted configuration, or cause Compose to select containers created after review. Instead implement the reviewed effect as exact-ID stop, non-force container removal, and removal of only reviewed eligible empty project networks. Describe this bounded scope in the confirmation; do not imply perfect equivalence to every Compose version's down behavior. Preserve every named and anonymous volume, image, and build cache. Never pass `--volumes`, `--force`, `--rmi`, `prune`, free paths, or Compose configuration to this implementation.

Removal discards each selected container's writable layer and stops its service. Volume preservation does not preserve writable-layer files. Anonymous volumes are retained, but a future Compose up may not automatically reattach them; preserve their names in the result. Raw Compose down's documentation explicitly distinguishes these cases. This warning is part of the concrete review, not a generic disclaimer.

Network deletion requires an explicit reviewed network ID, unchanged creation/project identity, local non-ingress scope, evidence it belongs to this project, and fresh empty endpoint membership. External or ambiguous networks must remain. Labels are owner-supplied metadata, so a matching project label alone does not prove a network was created by Compose or that it is not external. If external status cannot be established without loading configuration, retain that network and state the limitation. A newly attached endpoint or a Docker `network rm` refusal produces a retained-network result; never disconnect another container or force removal. Newly created project containers are not touched, and their appearance invalidates pre-execution membership review. Changes after mutation begins produce a partial result and require a fresh review rather than broadening the target set.

Before every mutation, verify endpoint/daemon and relevant target identity using fresh filtered queries. For start/stop/restart, require unchanged created and started identity, state, and project affiliation. For project down, capture all preflight identities before the first mutation, then verify again before each next step; the operation's own stop transition changes the expected state/start postcondition and must be accounted for. Reinspect by full ID only. Do not reuse a display name if a container disappears. A paused/restarting/removing/dead state is blocked initially unless separately implemented and reviewed.

Use `docker container stop --timeout 10 ID` and `docker container restart --timeout 10 ID` only if the review explicitly states Docker may send SIGKILL after 10 seconds. The CLI help and official docs confirm this behavior. If a no-forced-kill policy is required, a fixed `--timeout -1` is a distinct design choice: a bounded CLI timeout still leaves an in-flight daemon action, so report unknown and do not auto-retry. Do not silently substitute either policy. Mutation runner budget must exceed the approved daemon grace period (for example, 15 seconds for a 10-second grace), while still bounding every process and total target count. A request timeout cannot be used as a signal that the daemon canceled work.

The operation journal must be durable before issuing a mutation: private directory, exclusive creation, atomic file replacement, file fsync and directory fsync, with an in-process lock serializing plan consumption and mutations. Persist plan consumption and operation ID together before returning success to the execute request. Persist a separate intent for each exact step before invoking Docker, then persist its independently verified result. Journal write failure prevents the next mutation. Maximum plan scope should be explicit (64 containers, 64 networks); process targets sequentially, never launch 64 concurrent CLI calls.

Following a server restart or lost CLI response, never repeat a mutating command automatically. Reload the journal, mark unfinished intents unknown, and perform read-only reconciliation. A stop may be reconciled by the same-ID stopped state; removal by verified absence from the same daemon; restart is not safely repeatable and needs an observed changed start identity plus healthy/running state to establish its postcondition. Concurrent external action may satisfy a postcondition without proving Recursos caused it; preserve that distinction. Replaying execute returns the same reconciled record. A new mutation requires new inspection and a new reviewed plan. Never claim transactional rollback across multiple Docker operations.

## Evidence for review findings

Keep factual findings separate: running uptime, stopped state, measured RAM, writable-layer retention, volumes retained, instantaneous low CPU, and age. None independently proves abandonment. The current `docker_review_alerts` sets stopped findings from age and running findings from one low CPU sample; preserve their existing qualified wording or improve evidence rather than labeling them forgotten.

An optional possible-forgotten finding requires fresh continuous observations keyed by daemon/full container ID/start identity, valid measured CPU below a configured threshold for a stated duration, no observation gaps or paused/hidden coverage, and no independent evidence of active work. Ports or a healthy database can explain an idle service; absence of available network/request data is unknown, not zero activity. Reset continuity after restarts, context changes, stale samples, failed stats, or visibility gaps. Initial UI should say "CPU baja en la muestra" and "Uso no determinado" until that evidence exists. Findings never preselect actions or authorize deletion.

For the requested activity inspector, retain at most 60 real samples per daemon/container/start identity and require at least 120 seconds of continuous valid observation before emitting a possible quiet candidate. Do not manufacture samples to fill that duration. Extend the filtered stats projection with cumulative network/block read and write byte counters, and calculate nonnegative deltas across valid adjacent samples only. Counter resets, sample gaps beyond the configured observation maximum, unknown parsed units, or missing rows reset continuity. A single rounded cumulative reading is not proof of zero I/O. Expose `activity` as `{"classification":"insufficient|active|quiet_candidate|stopped_review","observed_seconds":0,"sample_count":0,"measured_at":null,"coverage":"partial|continuous","reasons":[],"samples":[{"measured_at":0,"cpu_percent":null,"memory_bytes":null,"network_rx_bytes":null,"network_tx_bytes":null,"block_read_bytes":null,"block_write_bytes":null}]}`. A quiet candidate remains possible rather than a claim of abandonment. Do not poll hidden inventory to invent continuity; an explicit selected Docker inspector may own its visible sampling cadence.

## File ownership for implementation

- `scripts/resource_docker.py`: local-context resolution, existing bounded read runner, inventory projection, selected detail, per-metric freshness and coverage. Keep unrelated host and storage scanning unchanged.
- New `scripts/resource_docker_actions.py`: strict dispatch, server-issued plans, exact-ID preflight, durable operation journal, sequential worker, read-only recovery, and idempotent execute protocol. Reuse read helpers instead of creating a shell command interface.
- `scripts/recursos.py`: route new `/api/docker/` requests through existing local authentication and strict framing; invalidate cached inventory after a finished operation. Keep host CPU route independent.
- New `native/Sources/DockerModels.swift`, `DockerStore.swift`, and `DockerViews.swift`: bounded inventory/detail, review and operation states using existing native transport patterns. Move existing Docker declarations/view from `ProjectModels.swift` and `ProjectViews.swift` only as necessary to avoid duplicate types. A store operation survives view selection changes.
- `scripts/test_resource_docker.py`: preserve current cases and add detail timeout, unavailable disk versus zero, invalid timestamps, stats freshness, daemon identity, safe field projection, and expensive disk-query separation.
- New `scripts/test_resource_docker_actions.py`: fake runner/clock/state only, complete plan and journal tests below. Never stop real containers in automated unit tests.

## Required validation

Existing Docker unit tests cover absent CLI, remote override rejection, endpoint pinning, DOCKER environment sanitization, filtered inspect/no environment leakage, single worker, stale cache, context precedence, truncation, total deadlines, output overflow, and process timeouts. They do not currently test Docker mutations or real verbose-df output. The storage Docker test uses synthetic JSON and does not establish compatibility with the installed daemon.

New action tests must prove: no command from an unreviewed selection; stale/expired/partial plans blocked; unchanged daemon and exact target IDs enforced; added project members blocked before mutation; no removal of a changed/new-ID target; exact stop/restart command policy; writable-layer loss acknowledged only for project down; volumes/images/prune/force/config execution impossible; ambiguous networks retained; new network endpoints retained; failed/unknown first step does not incorrectly advance removal; fsync failure blocks mutation; duplicate execute returns one operation; replay after server restart performs only reads; timeout records unknown; partial multi-target result retains every exact ID and volume name. Do not infer successful behavior from fixtures alone. Native decoding and state tests must cover null metrics, operation progress after navigation, duplicate clicks, failed planning, expired confirmation, and unknown/partial outcomes.

## Primary references

- [Docker system df reference](https://docs.docker.com/reference/cli/docker/system/df/): daemon usage and verbose output.
- [Docker CLI 29.7.2 df implementation](https://raw.githubusercontent.com/docker/cli/v29.7.2/cli/command/system/df.go) and [formatter](https://raw.githubusercontent.com/docker/cli/v29.7.2/cli/command/formatter/disk_usage.go): actual verbose template processing and group names.
- [Docker inspect reference](https://docs.docker.com/reference/cli/docker/inspect/): selected format and writable versus root filesystem fields.
- [Docker compose down reference](https://docs.docker.com/reference/cli/docker/compose/down/): container/network removal, retained external resources, and anonymous-volume reattachment limitation.
- [Docker stop reference](https://docs.docker.com/reference/cli/docker/container/stop/) and [restart reference](https://docs.docker.com/reference/cli/docker/container/restart/): signal and forced-kill grace behavior.
- [Docker network rm reference](https://docs.docker.com/reference/cli/docker/network/rm/): attached endpoints prevent removal.

## Formal start/step reconciliation

The formal spec.md is authoritative and now specifies all four operations consistently: start/stop/restart/project_down. Start allows created/exited containers, uses exactly `docker container start FULL_ID`, and requires fresh same immutable identity, running state and a valid new StartedAt after intent. Restart on a stopped container explicitly starts that service. Reviewed step lists are not empty: closed actions are start/stop/restart/remove_container/remove_network with pending outcomes and null intent/verified timestamps. Runtime cannot add effects. The corresponding start schema, argv, state, postcondition, native decoding and durable replay tests are required. All transport fields and timestamps retain the shapes above.
