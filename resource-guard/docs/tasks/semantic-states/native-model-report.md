# US2 native model and semantics report

The native model adds optional memory pressure, memory partition, host CPU breakdown, process coverage and per-process attribution fields. Existing required fields and action payloads are unchanged. Missing telemetry remains nil; unknown status and level strings decode without rejecting the snapshot. Process family identifiers remain strings so future engine families are compatible.

`ResourceSemantics.memory`, `ResourceSemantics.workload` and `ResourceSemantics.job` produce one reusable `ResourcePresentation`. Its severity, freshness, label, symbol, reason and observation timestamp are separate values. The computed color uses dynamic AppKit system colors through SwiftUI. Valid CPU usage remains informational regardless of magnitude. Normal memory pressure is scoped explicitly to memory; missing or failed pressure never becomes success.

Freshness has a 24-second inclusive stale boundary, a one-second future-clock allowance and nonnegative age. Pause precedes refresh failure after a valid observation exists. Critical retained pressure keeps its severity while labels and reasons identify historical data. A missing observation remains unavailable even during pause. The pure mapping does not own retention: ResourceStore retains the last valid pressure and passes refresh failure separately, preserving the old observation timestamp when a new pressure read fails.

`CPUSample.segment` defaults to zero, preserving existing initializers while supporting independently implemented history gap handling.

## Verification

The root baseline was eleven passing Swift tests before this story. The initial targeted test run failed with exit 1 at SemanticTests.swift:6, `cannot find type 'MemoryPressure' in scope`, before any model implementation was written. SemanticTests covers known pressure, unsuccessful and future statuses, unknown levels, paused critical history, failed refresh, the exact freshness boundary, future clock allowance, invalid numeric workload values, recovery, job status meanings and old-schema decoding. Final results are recorded below after execution.

No application fixture was launched and no user process was modified. No Stats source code was copied; the shared semantics are a native implementation of the approved contract.

The targeted command `swift test --package-path .agents/skills/resource-guard/native --filter SemanticTests` completed with exit 0: five tests passed, zero failures. The final combined suite is owned by the root coordinator after its remaining UI edits; no concurrent Swift build remains from US2. The targeted build also compiled the shared native models and current application consumers. Independent evaluation remains required before marking the story complete.

## Scope and contract

Owned changes are native/Sources/Models.swift, native/Sources/SemanticState.swift, native/Tests/SemanticTests.swift and this report. No Views, AttributionViews, ResourceStore or App source was edited by this story. The canonical directory is not a git repository; no mirror working tree was restored or altered and no commit was created.

Assumptions: the engine owns validity checks for measurements, including raw kernel pressure decoding. Native classification requires a successful status and a recognized semantic level. The store owns retaining historical valid pressure and propagating connection failure. This is the minimum additive schema and pure presentation mapping; no extra polling, persistence layer or dependency was introduced.

Acceptance checks: confirmed pressure maps to scoped success/attention/critical; failed or unknown readings are unavailable; CPU magnitude does not establish failure; paused critical remains historical critical; freshness changes exactly at 24 seconds; future-clock skew beyond one second is stale; unknown telemetry statuses and absent optional schema decode without breaking legacy models. Authorization and database mutation test categories do not apply to this pure model story; existing action code was preserved unchanged.
