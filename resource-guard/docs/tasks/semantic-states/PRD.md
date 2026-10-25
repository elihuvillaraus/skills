# Recursos: semantic states and Stats-inspired UI

Rigor Tier: Beta
Status: DRAFT — scope authorized; implementation starts after the user-requested compact. This contract and detailed specs still require orchestrator review gates.

## Mission
Make the resource state understandable at a glance, explain why a reading deserves attention, and preserve precise actions and all existing Recursos capabilities. Implement the full plan approved after the Stats review, without turning high utilization into an unsupported failure claim.

## Accepted direction and evidence
- Native SwiftUI/AppKit/Charts remains the chosen stack. The local Python engine and cooperative test queue remain shared. Do not replace them with a fork of Stats or a WebView.
- Review composition: ../stats-review/review.html; ASCII: ../stats-review/layout.txt; pinned research: ../stats-review/research.json; Engram architecture#629.
- Stats v3.0.23 at5cf09a8cb0561ff24c28be4e5374d579d0601818 was reviewed, not installed. Its MIT license permits selected reuse with copyright/license retained. Adapt small logic and telemetry concepts; do not import the entire1586-line AppKit Charts.swift.
- Existing release0.3.0 is installed and verified. Baseline tests27Python+11Swift are historical, not approval of this new wave.

## Ambition gate
Goal beyond the UI: the owner identifies what requires attention and its evidence before opening every process. Depth: base state on valid kernel readings, separate observation quality from severity, and use dynamic system colors consistently. No additional product scope.
External judge: failing-then-passing classification/reader tests, independent evaluator, real native interaction and screenshots in light/dark/increased contrast, plus verification without color. Pass only when unknown never becomes normal/zero, retained readings never masquerade as live, and state meaning is consistent across surfaces.
Model/effort: use supported runtime models explicitly for specialist agents; requested Claude role names are unavailable here, so record the mapping instead of pretending to launch them. Keep effort proportional. No paid service or privileged helper is authorized by this plan.

## Assumptions
- A utilization percentage alone does not establish a healthy or failing Mac, an abandoned agent or a safe shutdown target.
- Memory pressure is primary for memory condition; occupied RAM/cache/swap are distinct context. A failed pressure query remains unavailable, not normal.
- Unknown, paused and stale observation quality is distinct from the last observed pressure state. A critical prior reading remains visible as historical during pause, without claiming that it is current. No single green overall status may imply unmeasured resources are healthy.
- Validate capabilities at runtime. GPU/core-tier process attribution stays explicitly unavailable unless a separately verified path provides it. The Stats cluster-type lookup lacked that property on all18CPU entries in the recorded local probe.

## Priority1 — Measurement and common semantics
US1: Extend the existing engine snapshot with optional valid memory-pressure data, measurement timestamp/source and explicit unknown/error handling. Read kernel pressure with checked return/status and distinguish unsupported/unreadable from normal. Add or validate app/wired/compressed/cache breakdown so cache is not treated as a memory emergency; preserve compatibility and clearly distinguish any old occupied-including-cache metric.
US2: Add one reusable native state model/presentation mapping, consumed by metrics, tables, inspector and menu bar. Map positive/confirmed success to systemGreen, attention to systemOrange, critical/failure to systemRed, information/interaction to accent/systemBlue and neutral/unknown/pause to secondaryLabel. Each carries a label, symbol and reason. Keep severity and freshness separately representable. Do not duplicate classifications in individual views.
Acceptance: unknown values have no fabricated numeric0; kernel pressure2/4 map only after successful lookup; unknown new values are not silently normal; cached/paused observations carry age/timestamp; high CPU/GPU alone remains workload information. Do not copy Stats generic60/80 percent thresholds as universal health policy. Any sustained-load policy must have a stated window/reason and tests before use.
Ownership: US1 scripts/recursos.py + scripts/test_recursos.py. US2 native/Sources/Models.swift or one focused shared native state file + native/Tests. US2 schema follows US1; avoid concurrent edits to shared contracts.

## Priority2 — Main window hierarchy
US3: Apply the accepted visual hierarchy to overview: a concise state indicator with reason/freshness, principal resource figures, short history, useful breakdown, then consuming processes. Preserve core-equivalent explanations and dynamic total-capacity denominator. Link summary to hardware and selected process attribution.
US4: Apply identical semantic meaning to table and inspector states. Keep categorical series colors distinct from severity: do not paint System or Compressed red merely because those are categories. Reserve attention colors for actual evidence and destructive action roles for concrete user-selected effects. Keep complete projects, terminal/PID, own/child attribution, timings, listeners, actions and all prior sections accessible.
Acceptance: the top reason and its supporting measurement can be identified without opening each row; history is real and time-consistent; timestamps distinguish table/detail; charts retain stable series identity instead of recoloring the whole past when the latest state changes. Keyboard/search/sorting/pause/inspector and GeometryReader containment remain functional.
Ownership: native/Sources/Views.swift and AttributionViews.swift after the shared state contract. All current screens remain; no unilateral feature removal.

## Priority3 — Menu bar and compact graphs
US5: Implement compact menu-bar indicators using the same state model, recognizable labels/symbols and concise values. Offer a useful focused popover/detail path with small real-history charts and direct opening of the main window. Preserve current app actions and menu behavior. Update visual content only when relevant/visible and avoid continuous decorative animation. No additional polling storm or per-process external-command loop.
Acceptance: critical/attention/neutral states mean the same as the main window; unknown and paused remain readable; no invented history; inactive-window/menu visibility policy remains respected. Small bars/gauges may use existing SwiftUI/Charts; selected Stats logic may be extracted only with provenance/license and measured benefit.
Ownership: native/Sources/RecursosApp.swift, ResourceStore.swift and focused reusable views after US2/US3 contracts.

## Priority4 — Validation, provenance and delivery
US6: Test semantic classifications, checked pressure-query failures/unrecognized values, optional-schema compatibility, freshness/paused-history distinctions and shared presentation. Maintain all required existing backend/native tests and real busy-child Mach accounting regression. Validate actual native flows in light, dark, increased contrast and without relying on color; text and symbols must carry essential meaning. Respect reduced motion/transparency using native platform controls. Capture screenshots and have an independent evaluator verify them.
If copying Stats code, retain its notice and MIT license in a suitable ThirdPartyNotices artifact and distribution, pin original source/commit and list adapted files. Reimplementing a visual pattern in native components should be documented accurately, not labeled copied code.
Build a new review app path, verify actual behavior/signature, then update local installation with a recoverable old-app backup. Copy canonical sources to the mirror and repackage resource-guard.skill. Save Engram and current checkpoint, commit locally. No push or external release is authorized.
Native adapter: Playwright cannot operate AppKit; native gates require actual accessibility/control interaction and own-window ScreenCaptureKit evidence. If the complementary web panel is changed, validate that panel through its browser workflow separately. Do not use web screenshots as proof of SwiftUI.

## Dependency graph
P1 schema/state → P2 overview/table/inspector → P3 menu/popover → P4 final native E2E, install and package. Tests/specs accompany each story; independent review gates precede implementation. Research already completed should be reused.

## Gates before implementation
- [ ] Resume after compact and restore checkpoint/Engram.
- [ ] Refresh graph only as needed; inspect current code/contracts.
- [ ] Validate this PRD and accepted design through independent judges; resolve concrete findings.
- [ ] Write story specs with API/types, state precedence, ownership and concrete test cases; obtain SPEC_DONE.
- [ ] Launch implementation with TDD and contracts containing Assumptions; evaluator required at Beta.
- [ ] Verify actual native flows/screenshots, document and locally deliver.

## Migrations, flags and external actions
No database migrations, cloud calls, feature flags, paid services or remote deployment are currently needed. If implementation discovers a load-bearing missing decision, record it in Assumed Decisions and ratify instead of silently changing scope.

## Assumed Decisions
None. Scope and native direction authorized by the user; detailed technical contracts and gates remain pending after compact.
