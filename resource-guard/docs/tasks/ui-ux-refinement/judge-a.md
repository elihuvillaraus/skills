# Independent design and safety gate A

Verdict: JUICIO_APROBADO.

## Scope reviewed

Reviewed PRD.md, spec.md, brief.md, layout.txt, review.html, docker-research.md, and the current Projects, Docker, alerts, main inspector routing, process actions, and native menu source. This is approval of the implementation contract, not verification of an implementation or a successful live Docker mutation.

No blocking correctness or completeness finding remains. The contract covers the user's confirmed project layout changes and both container controls and project retirement while preserving volumes. The project comparison table, adaptive member region, exact-path access, contextual inspectors, measurement domains, unknown values, light/dark support, and minimum-width verification address the supplied structural diagnosis. Existing native sections, process protections, alert preferences and suppression actions, evidence, and disk-recovery behavior are explicitly retained.

## Safety findings

The proposed Docker boundary is concrete and appropriately limited. It requires authenticated strict routes, server-discovered local endpoint and daemon binding, complete fresh membership, full immutable container IDs, reviewed network identities, and revalidation before every mutation. Project retirement cannot execute arbitrary Compose configuration, widen its reviewed targets, force removal, or remove volumes, images, or build cache. Ambiguous, external, or shared networks remain, with that limitation stated before confirmation and in results. This is accurately described as bounded retirement rather than universal equivalence to raw Compose down.

The durable accepted-plan mapping and per-step intent/outcome journal, failure-before-effect rule, duplicate execute handling, reload without mutation replay, timeout-as-unknown semantics, and partial per-ID outcomes address interrupted operations. The visible grace policy and writable-layer/anonymous-volume warnings make the confirmed effects reviewable. Activity findings require real bounded continuous observations, valid I/O evidence, resets after coverage gaps or identity changes, and an explicit application-usefulness limitation; they never authorize or preselect actions.

## Implementation notes

The formal spec includes `start`, while the earlier research examples omit it and their step-action example omits `start`. Implement the formal spec's four operations consistently in backend and native decoding; update those research examples during reconciliation. This does not change scope or require a new design decision.

The formal spec permits an initially empty step list while research describes enumerated reviewed steps. An empty initial list is acceptable only because operation, exact targets, effect, retained resources, and warnings already specify the complete review. Runtime steps must still be durable and tied to those reviewed effects; an empty plan list must not permit an unreviewed action.

## Required proof after implementation

Run the specified parser, domain, persistence reload/replay, timeout, membership-change, exact-ID, and native state/decoding checks. Confirm visual behavior at default and minimum width in both system appearances, including long paths, no selection, failed detail requests, partial measurements, and in-flight operation navigation. Any live mutation claim requires the disposable labeled fixture specified by the contract; existing user workloads remain excluded from QA.

JUDGE_A_DONE
