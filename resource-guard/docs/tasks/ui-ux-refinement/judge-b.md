# Independent gate B — native UX and Docker safety

JUICIO_RECHAZADO: the Docker start operation and reviewed step records have conflicting contracts that must be reconciled before the parallel implementation freeze.

Review date: 2026-10-28. This is a pre-implementation document review, not a claim that the native application or Docker mutations have passed testing. I read PRD.md, spec.md, brief.md, layout.txt, review.html and docker-research.md, inspected the three supplied reference PNGs, and compared the incumbent Projects and Docker captures. No application interaction, workload mutation or source edit was performed.

## Required contract corrections

1. **WARNING — start cannot be implemented consistently from the supplied wire contracts.** spec.md:35 permits `operation:"start"`, and the prototype offers “Revisar inicio…”. However, docker-research.md:63–69 declares an exact accepted request list without start, and its exact step action union at line 75 is `stop|restart|remove_container|remove_network`. A backend implementing the specification can return a start plan that a native decoder implementing the research contract rejects; a backend implementing the exact research list rejects the visible action. Define start in both request and step action contracts, its exact eligible states and command, its freshly verified running postcondition, and its timeout/replay tests. This preserves the confirmed feature; it does not request removing the control.

2. **WARNING — the plan response contradicts the reviewed action-order requirement.** spec.md:37 permits an empty initial step list, while docker-research.md:75 says the plan's steps already enumerate the reviewed action order. This lets the backend omit steps that the review sheet or native model expects to present before acceptance, particularly stop followed by removal during project retirement. Require the plan to enumerate the intended ordered steps, with pending outcome and null intent/verification timestamps. Execution can update those same records after durable intent. No new protocol endpoint or abstraction is needed.

The smallest correction is to align these existing paragraphs and add start to the common operation/step enum and validation cases. A second document-only check can clear this gate.

## Areas with no additional blocker

The proposed Projects comparison table, explicit project inspector and adaptive member region address the supplied screenshots' concatenated metadata, unexplained blank space and unrelated process inspector. Selection opens detail without authorizing an action. The PRD explicitly preserves all existing sections and actions, including Claude/other agents, process controls, alert acknowledgment/snooze/preferences and storage recovery. The schematic HTML is not a complete navigation inventory; the implementation acceptance criteria remain authoritative.

The PRD requires default 1,200-point and minimum 980-point native windows; layout.txt requires compact columns and reachable actions at the minimum. review.html uses an overflow wrapper and a narrower inspector below 1,000 pixels. These are sufficient implementation constraints, but they are not measured native layout proof. The required native capture pass must check long project/container names, long paths, no selection, selected project/member/container, unknown metrics, both themes, and the bounded review sheet at both widths. I did not operate the root-owned app or browser to simulate that evidence.

Measurement domains are separated correctly: project CPU counts each measured process identity once; RSS remains shared-page-inclusive; container CPU/RAM are not added to host totals; root filesystem, writable layer, volume/image accounting and host backing allocation remain distinct. Missing, stale, partial and timed-out values retain their meaning. Activity classification requires real continuous evidence and does not imply abandonment or preselect actions. The documented disk query timeout remains a partial state rather than a reason to extend routine polling.

The Docker trust boundary is otherwise concrete: local authenticated routes, strict bounded payloads, server-derived endpoint/daemon/full-ID plans, fresh membership and identity revalidation, explicit ten-second forced-termination disclosure, retained named/anonymous volumes and images, writable-layer loss acknowledgment, conservative network retention, and no Compose configuration execution. Durable plan consumption and per-step journals, duplicate execution replay, unknown timeout outcomes and read-only restart recovery are required. Tests use disposable state and explicitly created fixtures; existing user containers are excluded from mutation verification.

JUDGE_B_DONE

## Document-only recheck

JUICIO_APROBADO

The two recorded blockers are resolved. spec.md now defines the closed step union including start, requires the exact ordered pending steps before confirmation, and prohibits adding unreviewed effects at runtime. It also defines start eligibility for created/exited containers, exact pinned-endpoint argv, a fresh same-identity running postcondition with a valid new StartedAt, and explicit schema, eligibility, argv, native decoding, failed-postcondition and persisted-replay tests. docker-research.md now includes start in its exact request variants and step union, rejects the irreversible acknowledgment field for start/stop/restart, and identifies the reconciled formal specification as authoritative.

This approval clears the pre-implementation document gate. The native layout, full regression suites and disposable-fixture action evidence remain the implementation acceptance checks already required by the PRD; this recheck does not claim they have run.

JUDGE_B_DONE
