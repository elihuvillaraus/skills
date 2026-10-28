# US003 backend implementation report

RALPH_READY_FOR_EVAL

Base repository HEAD: `e8e9a97d75cec81d663601ade5ed5448eaa530ce`. The resource-guard files are ignored by the enclosing skills repository; this report identifies the baseline rather than claiming a new commit. No commit, installation, image pull, or Docker workload mutation was performed.

## Implemented contract

`resource_docker_actions.DockerService(state_dir)` exposes `dispatch(method, path, query='', body=None) -> (status, JSON object)`. The existing authenticated localhost HTTP handler routes `/api/docker/` through the same strict framing and duplicate-key parser used by storage. Authentication precedes payload parsing. All Transfer-Encoding headers are rejected, including an empty header. Unknown and duplicate query keys and unknown action fields are rejected.

The service provides selected detail, explicit asynchronous disk jobs, reviewed start/stop/restart/project retirement plans, durable execute acceptance, and operation lookup. Execute returns the complete public operation envelope, including `operation_id`, to match the native store. Replaying a consumed valid confirmation returns the current record for that same operation; it never repeats a mutation. Wrong confirmation tokens, expired unconsumed plans, unsupported states, changed daemon identities, and changed project membership fail closed.

The local endpoint is discovered server-side, restricted to a UNIX socket, pinned on every command, and rechecked with the daemon identity before mutation. Docker environment variables are removed from the child environment. Inspection uses a selected field template; no environment variables, commands, raw labels, configuration files, or Compose configuration are executed or returned wholesale.

Plan targets contain the complete ordered pending step lists. Mutations use exact reviewed IDs and the fixed start, stop, restart, and non-force container removal commands. Stop and restart use a 10-second Docker grace period and a bounded 15-second command budget. Review warnings disclose interruption and possible SIGKILL. Retirement retains every volume, image, build cache, and network. Network ownership cannot be established independently of arbitrary Compose configuration in this implementation, so networks are conservatively listed as retained with an explicit reason. No network deletion effect is proposed.

The journal uses a private directory and exclusively created private temporary files, atomic replacement, file fsync, and parent directory fsync. Acceptance and each exact step intent are durable before Docker receives a mutation. Outcomes require independent fresh inspection. Timeouts become unknown, later destructive steps stop, and reload never reissues an action. Reloaded unresolved operations retain their exact identities and explain that external activity prevents causal attribution.

Selected detail preserves identity and state when size enrichment fails. Ordinary inventory adds daemon identity, validated running uptime, and nullable network/block counters without issuing expensive disk commands. Explicit disk measurement has its own bounded worker and a maximum 30-second shared deadline. Verbose formatter failure produces partial coverage; it does not replace valid CPU, RAM, or inventory observations. Missing size values remain null. Backing file sizes are observations of the existing trusted Docker Desktop file, not reclaimable-space claims.

Activity consumes existing visible `/api/state` observation epochs. It does not introduce a background collector. Histories are limited to 60 samples per identity and 64 identities. Epoch changes, daemon/context changes, visibility gaps, stale or missing measurements, absent rows, unavailable counters, and counter resets reset continuity. Quiet candidates require at least 120 seconds of complete observed evidence. Activity never authorizes an action. At integration's explicit request, activity `coverage` uses `{complete, reasons}` like the other new envelopes, superseding the research document's older string example.

## Validation

TDD began with the new action suite failing because the implementation module did not exist. Docker tests then verified exact start and stop argv, pending reviewed steps, start eligibility and postconditions, timeout unknown, no replay effects, actual temporary journal reload, fsync failure blocking mutation, plan expiry and strict schema, changed daemon and added project member rejection, project acknowledgement, retained volume names, selected detail size fallback, and activity continuity/reset behavior.

The complete Python suite passed: 294 tests in 54.304 seconds. Subsequently added safety cases and the final integration amendments passed the targeted Docker suite: 35 tests. The existing storage HTTP suite also passed all three tests after the shared framing change. HTTP tests exercise real temporary server processes and verify authentication, origin rejection, duplicate and invalid payload rejection, explicit disk behavior, and CPU responsiveness during disk work.

These are fixture and HTTP transport results. They do not establish live daemon mutation outcomes or successful verbose disk measurement on this user's daemon. Root owns the separately authorized disposable-container live proof and final integrated suite/build.

## Files changed

- `scripts/resource_docker.py`: daemon identity, nullable I/O stats, validated uptime, and invalidation helper.
- `scripts/resource_docker_actions.py`: selected detail, explicit disk worker, visible activity evidence, reviewed exact-ID plans, durable journal, and sequential action worker.
- `scripts/recursos.py`: Docker service construction and authenticated route integration; existing visible epoch forwarding.
- `scripts/test_resource_docker_actions.py`: action, persistence, identity, state, and activity tests.
- `scripts/test_resource_docker_http.py`: isolated HTTP authorization, parser, and responsiveness tests.

Graph discovery found the native Docker models/views in the canonical indexed project. Python scripts are not indexed and were inspected directly, consistent with the research document.

## Root audit corrections

Focused regression tests first reproduced the audit findings: polling waited on acceptance fsync, identity and project membership changes introduced during intent persistence still reached Docker, rounded I/O counters produced a quiet candidate, snapshot activity was absent, retained network identities were absent from result warnings, and the journal writer had no matching size limit.

Durability now has a dedicated serialization lock. The short state lock protects in-memory updates and snapshot copies; journal encoding, writes, replacement, and fsync execute outside the polling lock. Concurrent duplicate acceptance requests serialize and return the same operation, while operation and disk GETs remain responsive during blocked journal I/O. Each durable step intent is followed by another fresh endpoint, daemon, immutable identity, and complete membership check immediately before the mutating command.

Inventory explicitly marks whether both network and block counters came from exact integer byte values. Rounded formatter units remain approximate observations and cannot establish a quiet candidate. Visible state requests now return an enriched copy of the bounded Docker rows with activity attached, without modifying the cached inventory or adding collection. The journal is encoded before writing and rejected if its UTF-8 payload exceeds the same 4 MiB limit used by recovery. Operation warnings enumerate retained volume names, image IDs, and network names and IDs with reasons.

The focused correction run passes 42 Docker tests and all three existing storage HTTP tests. The complete Python suite was not repeated during this correction batch; root owns the final stable integration run.

## Independent review correction and backend freeze

The independent evaluator reproduced a context alias change reaching the mutation runner despite an unchanged endpoint and daemon. Session identity now also binds the context selection mode, selected/current context name, and canonical Docker configuration directory. Both pre-effect validation and postcondition validation compare this identity. Tests cover alias changes, switching from the current context to an explicit context or DOCKER_HOST override, Docker configuration directory changes, and a context change after an effect preventing a success claim.

Each plan also binds a random server-instance identity. Recovery can return an existing consumed operation, but cannot newly accept an unconsumed plan issued by an earlier server instance. Journal loading validates plan/operation cross-references before treating the journal as trustworthy.

Execute refusals can include the optional structured field `accepted: false`. It is emitted only when a valid journal and a known unconsumed plan establish that this plan has no accepted operation. This covers known expired/server-session-invalid plans and initial durable-acceptance write failures before worker launch. Consumed-token mismatches, unknown plan IDs, corrupt journals, generic exceptions, and transport/decode uncertainty do not receive that assertion. Native integration was notified of this distinction.

The updated focused Docker suite passes 47 tests. The independent evaluator suite passes seven tests, including its original context alias reproduction and actual HTTP framing checks. No full Python suite was repeated in this correction batch. Backend files are frozen for root's independent reevaluation and final integration run; no real Docker effects were performed.

## Live read-only template correction

Root's live CLI check exposed a functional gap not represented by the initial fixtures: Docker's filtered Go template failed on a bind mount with `map has no entry for key "Name"`. A regression first reproduced selected detail returning HTTP 503 for this missing optional mount field. The selected projection now uses `index` lookups for mount fields and the optional network ID; an absent bind-mount name is represented as null. Full inspect output and environment/command fields remain excluded.

After the correction, the focused Docker suite passes 48 tests. An explicitly authorized read-only run against the actual local Docker CLI enumerated and successfully projected all 64 containers present at measurement time, including 14 containers with bind mounts. The requested `atenea-mlops-sidecar` matched once; selected detail returned HTTP 200, status `ready`, disk status `ready`, and a null name for its bind mount. Its exact ID at measurement was `4ec2f546482c3d73bed4ee444e2ca8f3cc2b21c7bf10359e90fbdeb8b8fc02a2`.

This proof issued context discovery, daemon identification, container enumeration, filtered inspection, and selected size inspection only. It performed no Docker mutation, image pull, fixture creation, or full-suite rerun. Root coordinates the narrow independent review and the live application process reload.

## Trusted observation/action bound split

Root observed normal local inventory increasing from 63 to 64 containers during review. The former global 64-container enumeration limit would therefore block an unrelated exact selected detail query as soon as a 65th container appeared. The trusted server constants now separate `MAX_INVENTORY = 256` from `MAX_ACTION_TARGETS = 64`. No public request can raise either bound, and the existing command deadlines and 1 MiB output limit remain unchanged.

Snapshot inventory projects at most 256 containers and retains its explicit truncation flag above that boundary. Dangling image enumeration remains limited to 64. Selected detail and fresh context enumeration can operate within the 256-container observation bound. A project plan with more than 64 matching members is explicitly rejected before acceptance or effects. Explicit disk work measures only the first 64 container IDs and returns partial coverage with the measured/total limitation; subsequent disk failures do not erase that truncation reason. Activity is attached to every bounded inventory row while history storage remains capped at 64 identities.

The regression batch first reproduced five failures at the former limit. After the change, all 52 focused Docker tests pass, including selected detail in a 65-container context, rejection of 65 project action targets, 64-only disk size work with partial coverage, and honest 256-container truncation. The independent evaluator suite also passes its current nine tests. No actual Docker commands, effects, or full-suite rerun were performed for this bound correction; root coordinates narrow approval before further live proof.
