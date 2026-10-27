# Independent correctness review A

Reviewed on 2026-10-26. Scope: the complete PRD, specification and ASCII layout, with canonical backend source and the code graph checked for implementation status.

## Verdict

The attribution, accounting, alert and persistence specification passes this design correctness gate. No concrete blocking contradiction was found in the written contracts. This is approval of the specification only. It is not implementation, native UI, performance or release approval.

The canonical backend does not yet contain `collect_origins`, `build_projects` or `evaluate_alerts`. The graph returns no matching functions, and the source retains the existing short project-name behavior. `review.html` does not exist at review time. Consequently, none of the implementation or visual acceptance criteria can presently be certified. These are explicitly pending work, not newly discovered implementation defects.

## Testable checklist

- Actual folder identity: specified to use an existing canonical absolute cwd and nearest checkout/worktree root; distinct same-basename paths remain distinct, symlinks converge, and non-repository folders retain their exact path. Explicit unknown reasons cover bounded collection omissions and unreliable evidence.
- Ownership and nested agents: specified to prefer each process's own known cwd and otherwise use a uniquely identified nearest recognized ancestor, with cycle and independent-root handling. Membership is keyed by PID/start and disjoint across project/shared/unknown buckets.
- Resource accounting: specified to aggregate each original own process record once, exclude tree totals, disclose null and mixed measurement coverage, label one-core CPU semantics, and disclose summed RSS limitations.
- Alert evidence: specified to require fresh visible observations and valid contiguous sample intervals. Missing samples, identity changes, overlapping intervals, sleep-sized intervals, hidden collection gaps, restart and backward clocks reset continuity. Age alone does not establish inactivity; possible forgotten workload requires both predicates and no active managed test.
- Episode suppression: specified to bind alerts to subject identity and predicate episode, suppress acknowledgments only within that episode, and require fresh qualifying evidence after snooze expiry.
- Durable preferences: specified to validate settings and request fields, authenticate local writes, atomically replace owner-only state, retain the previous valid state after write failure, report corrupt-read recovery, and bound suppression records. Real temporary-state restart and failed-replace tests are explicitly required.
- Docker boundary: specified to collect asynchronously through bounded read-only commands, reject remote contexts, retain stale successful evidence with timestamps, separate stopped/quiet/dangling findings, and keep all container statistics separate from host project and VM statistics.
- Preserved behavior: the design requires additive decoding, existing sections/actions, identity safeguards, Dark appearance, unchanged global CPU collection and no hidden inventory polling. Required tests and performance measurements remain pending.

## Required evidence before completion approval

Run the specified regression matrix against the implementation; inspect persisted state across backend restart; independently exercise native controls and missing/stale states; save the required native screenshots; and record real visible/hidden collection and CPU responsiveness measurements. The HTML review reference is still outstanding. No release conclusion should be inferred from this design verdict.

## Follow-up review of completed design artifacts

Read the current full specification and `review.html` after they became available. The earlier statement that the HTML was outstanding is superseded. The concrete Docker transport records, preference response shape, selection generation protection and 24-second maximum-gap default are internally compatible with the intended design. Specification approval stands.

The HTML clearly exposes canonical paths without truncation, names unknown and shared origin buckets, separates host Docker metrics from container metrics, and provides light/dark treatment. Native semantic colors and native accessibility still require implementation verification; the reference does not establish them.

One concrete design-reference blocker remains: selected evidence is not tied to the selected subject. The `.row` click handler changes only `title` and `path`. Selecting “Origen desconocido” or “Docker VM · compartido” leaves the inspector claiming “Fuente: cwd de lsof”, “3 de 3 procesos medidos”, continuous 15-minute low CPU evidence, and acknowledgment/snooze controls. The reference thereby presents known-origin and alert evidence for a subject explicitly lacking that evidence. This violates the selected-evidence requirement and would mislead a reviewer about the intended state.

The smallest sufficient correction is to render evidence appropriate to the selected row type and hide alert-only evidence/actions when no alert is selected. Unknown selection must show its actual unknown reason; shared Docker selection must retain the separate accounting-domain explanation. This correction does not require real data, durable mock preferences, comparative design superiority or additional screens. After correction, the reference can pass this narrow design gate.

## Final narrow recheck

Re-read the updated HTML and the final specification amendment. The identified selection-evidence blocker is resolved: non-alert selections hide the alert evidence/actions, unknown selection states the collection limit without an inactivity claim, shared Docker selection explains the accounting boundary, and Docker versus process alerts receive different evidence. Both snooze durations are represented.

The final amendment also explicitly addresses post-lsof identity validation, bounded metadata and streaming output, observation epochs across hidden/paused intervals, pinned local Docker endpoints, and serialized durable writes. No additional concrete specification blocker was found in this narrow recheck.

Final verdict: design/specification gate approved, with zero remaining blockers from reviewer A. Implementation, native controls/accessibility, regression results and performance measurements remain separate required gates.
