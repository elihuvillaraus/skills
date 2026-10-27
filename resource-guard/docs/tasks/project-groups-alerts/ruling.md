# Design and specification ruling

JUICIO_APROBADO: Both independent reviewers approved the final design and specification for implementation. Full reviews and rechecks are in judge-a.md and judge-b.md.

Required corrections are authoritative in the final spec: endpoint pinning across Docker environment/context changes; asynchronous bounded origin work; streaming output/deadline enforcement; identity revalidation; observable continuity epochs; selection-specific evidence and both snooze durations. These criteria were subsequently implemented and reviewed; the scoped final findings are recorded in judge-a-final.md, judge-b-final.md, evaluation.md and verification.md.

The four documented architecture decisions are ratified within the authorized scope. No unresolved assumed decisions, database migrations, feature flags, automatic closure policy or external deployment are introduced.

## Final implementation ruling

EVALUATOR_APPROVED: independent evaluation approved the final implementation scope. Both final judges approved their respective source/visual gates. Automated evidence records 78 passing Python tests and 33 passing Swift tests. Native interaction evidence covers Projects/member inspection, exact PID alert navigation, Docker alert navigation, settings Save/restart readback and pause/resume. The installed local release is 0.5.0, bundle 6; installation.json records source paths and hashes.

Coherent native-verified Light/Dark captures support the final visual approval. The DEBUG-only capture-target correction to omit an unrelated selected process in Docker capture output has been made; root recapture is still pending, so no new capture is certified by this ruling. Production behavior is unchanged by that capture correction.

Approval is limited to the scope documented in verification.md. The hidden HTTP request counter, complete minimum-window visual pass and broader accessibility certification remain unverified. No external release, push or destructive workload action is authorized by this ruling. Final local commit and memory checkpoint remain pending.
