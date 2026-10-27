# Project grouping and evidence-based resource alerts

Rigor Tier: Beta
Status: Implemented and independently approved within the verification scope; installed locally as 0.5.0, bundle 6. Final local commit and memory checkpoint are pending.

## Mission

Help the owner recognize which actual folder and project account for resource use, then review old or possibly forgotten workloads using observable evidence. Generic executable names alone do not satisfy this mission.

## Scope and preserved behavior

Add project summaries, trustworthy origin labels on generic process rows, evidence alerts, durable acknowledgment/settings, and read-only Docker inventory. Preserve every existing section/action, Dark appearance, the installed 0.4.1 live CPU path, visible-window inventory gating and identity-checked action safeguards. No automatic termination, cleanup, quota, deployment or push is authorized.

## Ratified Implementation Decisions

1. Each canonical worktree/check-out path is a distinct project. Shared repository metadata may relate worktrees without merging them. This avoids hiding simultaneous work in different checkouts.
2. Alerts are evaluated only from fresh inventory observations; hidden periods do not accrue inactivity. Background global CPU remains unchanged. This avoids a new continuous all-process collector.
3. Default thresholds are review hints: age 24 hours; continuous observed low CPU below 1% for 15 minutes; possible forgotten workload requires both plus no currently running managed test. Settings remain user configurable. Quiet servers remain review candidates, never certified abandoned.
4. Initial generic origin collection is bounded to the 64 highest-own-CPU eligible user workloads plus up to 64 recognized session roots and 128 agent-associated descendants per snapshot, deduplicated before one lsof batch. Cache lifetime is 60 seconds. Unqueried rows explicitly say origin was not collected.

## Stories and priority groups

### P1 — Attribution foundation

- [x] US1: As an owner, I can see the canonical folder of each eligible high-use process or its explicit unknown reason. Acceptance: same-basename directories remain distinct; symlinks resolve to one canonical directory; unreadable cwd and quota omissions display separate reasons; evidence includes source and timestamp. Process rows continue showing executable/provider as secondary context.

- [x] US2: As an owner, I can expand a project into its sessions and associated processes. Acceptance: all returned process identities belong to exactly one project/shared/unknown bucket; nested agents do not inflate CPU or RSS; own CPU only is summed; missing and mixed interval coverage are visible; 100% means one core; memory is labeled summed RSS, not exclusive physical RAM. Shared Docker host VM remains separate.

### P2 — Review evidence

- [x] US3: As an owner, I can review age, observed low CPU, and possible forgotten workload alerts. Acceptance: each alert shows evidence, timestamps/window, contiguous coverage, confidence and review action. A sleep, restart, stale snapshot, missing identity or gap resets the low-CPU run. Age alone never says inactive or abandoned. Listening-port/PPID1 facts never establish abandonment.

- [x] US4: As an owner, I can acknowledge or snooze an alert and change thresholds durably. Acceptance: reload and backend restart preserve settings and active snoozes; malformed files recover to explicit defaults without losing valid existing state during a failed write; acknowledgment suppresses only the same evidence episode; expiry re-evaluates fresh evidence; writes remain local authenticated operations.

- [x] US5: As an owner, I can inspect Docker workloads with their Compose ownership evidence. Acceptance: absent CLI, unavailable daemon, timeout, remote context and stale cache are explicit; inventory is bounded, cached, asynchronous and read-only; stopped containers, running quiet services and dangling images are separate review findings. VM host totals are never added to container-domain stats. No Docker app/daemon launch, prune, stop, restart or deletion occurs.

## Dependencies and ownership

P1 precedes P2 alert derivation; Docker collection can proceed alongside P1 after contracts are fixed. Backend owns `scripts/recursos.py` and `scripts/test_recursos.py`; native owns `native/Sources/Models.swift`, existing attribution/views/store files and relevant Swift tests. Documentation owns only this task directory. Reuse existing components and add no dependencies.

## Sprint Contract

Sprint assumptions are the four decisions above, ratified by the coordinator as bounded authorized implementation choices. Inputs are process own measurements and current PID/start identities, never previously summed trees. Outputs are additive JSON fields with tolerant native decoding. Rollback is the local source change; old readers ignore additive JSON. No migration or feature-flag chain is required. Build and tests must establish compatibility before installation is considered separately.

## Required independent gates

Write attribution/alert regression tests before implementation. Evaluator verifies all acceptance criteria and reads actual persisted JSON after backend restart. Native tester exercises project selection, drill-down, unknown origin, alert evidence, snooze/settings reload, missing Docker and Dark with saved screenshots. Independent judges review PRD/design before implementation and the completed wave before release. Global CPU freshness and hidden-window behavior are explicit regression checks.

## Performance acceptance

Use a fixed fixture and a real Mac comparison with identical visible/hidden workload before and after. No new hidden inventory polling. One bounded cwd batch per cache miss and one Docker worker at a time; CPU requests must not wait for either. Added attribution bookkeeping excluding the bounded external calls must have p95 under 50 ms on the recorded machine; Docker timeout must not delay snapshot or CPU response. Record process count, timings and timeout cases; budgets are targets pending measurement, not claimed results.

## Completion evidence and remaining verification limits

The implemented stories passed the final 78-test Python and 33-test Swift suites. The independent evaluator returned EVALUATOR_APPROVED, and both final judges approved their scoped gates. Actual native controls verified project/member inspection, exact PID alert navigation, Docker alert navigation, settings Save and restart/readback, and pause/resume. Installation source paths and engine hashes are recorded in installation.json. The local installation is 0.5.0, bundle 6.

Coherent Light/Dark captures under the source evidence directory native-verified support the final visual gate. A later one-line DEBUG-only capture-target correction prevents an unrelated selected process from being presented with Docker capture output; its recapture remains pending with the root agent. This correction does not change production behavior, and no replacement capture is claimed here.

verification.md records the material limits: no independently instrumented hidden HTTP request counter, no complete minimum-window manual pass, and no broad accessibility certification. These limits do not represent missing feature stories, and must not be reported as verified. Final local commit and persistent-memory checkpoint remain pending. No open assumed decisions, migrations or feature flags remain.
