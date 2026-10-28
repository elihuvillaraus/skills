# Guardian source gate — local 0.7 delivery

GGA_APPROVED: the scoped source gate has no remaining material violations after the rejection/recovery correction.

## Scope and method

Reviewed the canonical source at `/Users/elihuvillaraus/.agents/skills/resource-guard` against mirror baseline `2c67bfb`, the approved PRD, specification and brief, and the backend, Docker-native and Projects handoffs. Reviewed Docker domain/service, HTTP integration, native wire models/store/views, shared presentation/routing, process action presentation, project/alert presentation and storage presentation. Graph discovery was attempted first; the indexed Docker declarations were older than the current source, and Python scripts were not indexed, so direct source reads supplied current evidence.

This gate performed no UI interaction, Docker mutation, installation or source edit. Root owns integrated Swift verification and visual review; the independent evaluator owns backend reproductions. Reported owner test totals are not presented as independently executed by this reviewer.

## Resolved violation

**SPEC_DEVIATION — a definitely rejected initial execute request permanently blocks further native Docker reviews.**

`native/Sources/DockerStore.swift:100` catches every submission error, sets `recoveryPending = true`, and clears `plan`. `review` refuses new work while recovery is pending, and `recoverExecution` only resubmits the same original payload. `native/Sources/ResourceStore.swift:273` converts all non-success HTTP responses into an untyped `EngineError.message`, so the store cannot distinguish an explicit refusal from an ambiguous transport failure.

Concrete trigger: prepare a valid plan, submit near its 60-second expiry, and receive the backend's HTTP 409 `Plan expired`. The backend has not accepted an operation and has performed no effect. The native store nevertheless enters unknown-result recovery; each recovery resends the same expired plan and receives the same rejection. No new plan can be reviewed for the rest of the store lifetime. HTTP 503 `Durable journal unavailable; no action accepted` follows the same path. The independent backend evaluator confirmed these refusals occur before mutation and that the existing expiry and fsync refusal tests pass.

Required correction: retain typed rejection evidence at the transport boundary and distinguish an explicit refusal on the initial submission from transport/decode ambiguity. A definite initial refusal must allow a fresh review. Preserve the exact tokens and recovery guard for genuine ambiguity. A refusal while recovering an earlier ambiguous request must not erase that earlier uncertainty merely because the retry itself was rejected. Add a targeted native regression proving initial refusal permits a new review while timeout recovery still submits the same tokens exactly once per user request.

## Other reviewed guardrails

The new action vocabulary is closed to start, stop, restart and project retirement. Plans expose ordered exact-target steps; commands use fixed argv, full IDs and server-discovered local endpoints. The reviewed service revalidates identities and complete project membership before mutation and again after durable step intent. File and parent fsync precede effects; polling uses short state locks while journal I/O has a separate serialization lock. Duplicate accepted tokens map to the same operation, and restart recovery does not replay mutations. Project retirement conservatively retains all networks, volumes and images, with retained resource identities included in warnings. Stop/restart disclose grace and possible SIGKILL. No arbitrary Compose configuration is executed.

The native types preserve legacy optional inventory fields, decode pending steps and retain nullable measurements. Execution is guarded against duplicate clicks and exact confirmation/acknowledgment drift. Accepted operation state survives navigation through the shared store and global banner. Selected detail and explicit disk workers are separate from ordinary polling; disk GET does not initiate measurement. Activity consumes existing visible observations, retains actual bounded samples, rejects rounded or missing I/O as quiet evidence, and introduces no background collection.

Shared process/project labels distinguish capacity of the equipment, own CPU, children and container-domain statistics. Existing protected process actions and all four storage operations remain present. Process inspection additionally checks selected identity before reusing loaded detail. Alert acknowledgment, preferences and both snooze periods remain accessible. The source preserves system colors, native surfaces and real-history segmentation; this statement does not replace default/minimum-width Light/Dark visual verification.

The independent evaluator's separate backend findings and root's final integrated Python/Swift and native visual results must also pass before delivery. This report does not approve installation or live Docker behavior.


## Correction recheck

Re-read the corrected `EngineError`/`checkedData` transport, `DockerStore.submit`, the three added native regression methods, the backend execute refusal envelope, and the related backend regression cases. The initial rejection finding is resolved in source.

The transport preserves a typed HTTP status, message and optional acceptance marker. The backend emits `accepted: false` only on a controlled execute refusal for a known unconsumed plan while its journal is healthy. Unknown plan mappings, corrupt journals, already consumed mappings and generic failures do not claim no prior acceptance. A durable acceptance failure rolls back its in-memory operation mapping before this explicit refusal; no worker is started.

On the first submission, the native store clears pending tokens and permits a new review only when that explicit false marker is present. It retains the previous operation result. Transport/decode errors and unproven HTTP failures remain ambiguous. Once an earlier request has become ambiguous, a refusal during recovery cannot erase that uncertainty; the exact original tokens remain available for another explicit recovery request. Added native tests cover initial 409/503 refusal, retained prior partial results, timeout followed by refusal, and unproven HTTP failures retaining unknown results. These test bodies were inspected; root owns their integrated execution.

The same narrow recheck read backend context name/configuration/override-mode binding and server-session plan binding. Fresh checks now compare context as well as endpoint and daemon. Consumed plans remain replayable only to the recorded operation; old unconsumed plans cannot begin effects after server restart. No new mutation path or automatic replay was introduced.

This is source-gate approval. Root's final integrated test evidence, the independent backend evaluator's result and the separately owned native visual review remain delivery requirements. This reviewer did not run duplicate suites, operate Docker or install the app.


## Final narrow amendment review

GGA_APPROVED remains the current source-gate verdict after the final amendments.

The selected Docker inspection template now uses Go-template `index` access for optional mount fields, including `Name`, and for network IDs. A bind mount with no volume name remains an explicit nullable name, preserving mount type, destination and access mode. The related fixture regression checks both the template and decoded bind-mount record. This change does not introduce a path, option or command supplied by the client.

Read-only container enumeration and metadata inventory now have a trusted 256-record bound under the existing output and command deadlines, as documented in the specification addendum. Mutation plans independently reject more than 64 selected project targets. Explicit size inspection takes at most 64 container IDs and reports partial coverage for the remainder. Dangling image rows and activity identities remain bounded to 64, and sample history remains bounded to 60 real points per identity. Fresh complete membership checks, exact-ID mutation, journal durability, context/session binding and replay protection remain intact. No action scope was increased with metadata visibility.

The final native source batch shortens the process column to “CPU Mac” while retaining equipment-capacity conversion and own/children explanation. At narrow widths the sidebar collapses while a supported inspector is visible; widening or closing that inspector restores the sidebar when the app performed the collapse. Docker primary activity, error and coverage explanations are Spanish, with original backend evidence retained in disclosures. The confirmation sheet still exposes exact targets, effects, interruption and writable-layer loss, retained resources, expiration, strict confirmation and unchecked irreversible acknowledgment. These are source findings, not a new visual verdict.

Read the saved live proof `live-docker-proof-84d0e0bc66c3.json`: it records start, stop, start, restart and project retirement as completed against the same disposable full container identity, with every reviewed step succeeded, retained-volume marker verification true and fixture container removal true. This is inspection of root's recorded execution evidence, not a claim that this reviewer ran Docker. Root separately reports 65 Swift tests passing after the final batch. No full suite, UI action, Docker command, installation or source edit was performed for this amendment review.


## Final native freshness amendment

GGA_APPROVED remains unchanged after a bounded read-only review of `DockerModels.swift`, `DockerStore.swift`, both `DockerViews.swift` presentation call sites and the five added freshness regression methods.

The shared container merge chooses the newer detail or inventory envelope when state or start identity differs. It does not transplant CPU or memory across those execution boundaries. For the same execution, table and inspector use the same merge, current visible inventory activity replaces retained selected-detail activity, and newer statistics and uptime remain available. Missing values remain nullable.

Selected-detail requests now have a monotonically increasing generation in addition to exact selected-ID checks. Late success, error and loading completion from an older same-ID request cannot replace a newer selection request. Terminal operation handling refreshes the currently selected identity once, or clears selection only when the selected exact container has a verified successful/already-absent remove step. Partial and unknown operation state, warnings and reinspection requirements remain intact. These follow-up requests are read-only detail requests; they do not execute or retry an operation.

The added tests exercise newer stop/restart envelopes without cross-execution statistics, concurrent same-ID request ordering, terminal refresh preserving unknown outcomes, verified removal deselection preserving partial outcomes, and live activity replacing retained detail for the same execution. Root reports the integrated 70-test Swift suite passed after this batch. This reviewer inspected the test bodies and source, without building, rerunning suites, interacting with UI or operating Docker. No wire contract, confirmation guard or backend mutation path changed in this amendment.
