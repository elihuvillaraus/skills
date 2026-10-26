# Recursos: semantic states and Stats-inspired UI

Rigor Tier: Beta
Status: IMPLEMENTED / VALIDATION INCOMPLETE — independent code review approved,44Python+20Swift passed. Beta completion awaits unlocked native control/accessibility evidence. Default installed app not replaced.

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

## Current saturation incident (2026-10-26)
The owner reports 99% total CPU while the visible processes seem small and sessions closed. Read-only measurements confirmed approximately 99.7% total (56.46% user, 43.21% system), warning memory pressure (kernel value 2), 20.2 GiB swap, and over 1,500 processes. The current snapshot truncates the process list at 16. Many concurrent compiler/browser processes are individually small. The top command also observed kernel_task at 200.7% of a core, WindowServer, virtualization, UnrealEditor and Android emulator. These are observations at separate times, not an additive reconstruction of the screenshot. No user sessions have been stopped by this run. The inspected Jetsam report names postersyncd as killed, not Claude; session-end cancellation alone is not an established cause.

US0 — Explain the missing CPU, not only color the existing list. Expose CPU user/system/idle breakdown from the same host tick delta. Show process inventory count, visible count, sum of measured process CPU normalized by core count, and explicitly identify differing intervals, permission gaps, short-lived work and kernel accounting instead of claiming an exact residual is another process. Group concurrent processes into nonoverlapping workload families (e.g. compiler, browser, agent, virtualization, other) without double-counting parent/child trees. Return all individual process records with minimal safe metadata; UI search/sort must reach beyond the current 16. No shell command or port lookup per process. Keep actionable targets validated server-side for arbitrary selected nonprotected live PID/start rather than restricting to former top16. Unknown/foreign/kernel processes remain protected and explain why. Do not label every high-CPU row an error or promise automatic safe closure.
Acceptance: deterministic fixtures with >16 processes show the combined load and all searchable rows; grouped own CPU sums exactly once per PID; user/system/idle percentages sum near100 for a valid shared delta; unreadable baselines are explicit; no invented reconciliation of unmatched measurement windows. All operations retain PID/start/user/ancestry guards. Snapshot timing/source information must make mismatch understandable. Show the total memory condition and remediation choices before a low-looking single-process list. State clearly which effects need an explicit selection, and provide a direct path to the existing optimization sheet.
Ownership: scripts/recursos.py and scripts/test_recursos.py; shared schema in Models.swift; overview/table presentation in Views.swift. Fold into the P1/P2 contracts, not a separate release or deferral.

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
- [x] Resume after compact and restore checkpoint/Engram.
- [x] Refresh graph only as needed; inspect current code/contracts.
- [x] Validate this PRD and accepted design through independent judges; resolve concrete findings.
- [x] Write story specs with API/types, state precedence, ownership and concrete test cases; obtain SPEC_DONE.
- [x] Launch implementation with TDD and contracts containing Assumptions; evaluator required at Beta.
- [ ] Verify actual native flows/screenshots, document and locally deliver.

## Migrations, flags and external actions
No database migrations, cloud calls, feature flags, paid services or remote deployment are currently needed. If implementation discovers a load-bearing missing decision, record it in Assumed Decisions and ratify instead of silently changing scope.

## Assumed Decisions
None. Scope and native direction authorized by the user; detailed technical contracts and gates remain pending after compact.

## Review resolutions (2026-10-26)
- Coverage sums only own CPU from valid libproc intervals, once per PID; ps fallback is separately counted and never presented as an interval sum. Per-process scan start/end and observation windows are reported. No exact host residual is attributed.
- Generic selected targets use a distinct process action kind, never loosen existing agent/child ownership checks. Allow only recognized current-user workloads; deny unknown executable identities, system/control hosts, login shells, engine/ancestors and ownership ambiguities. Any generic priority action uses its own explicit kind and never raises priority. Every mutation obtains fresh PID/start/UID/ancestry.
- Freshness threshold24seconds (three8second refresh periods). Paused, connection error and stale each retain known prior severity with historical label/time. Manual update during pause may obtain a new retained reading but never resumes automatic polling. Age is clamped nonnegative for clock shifts; connection failure remains explicit. Unknown pressure keeps its own failed measurement time and never refreshes an old valid pressure reading. Histories break across pause/failure or gaps over24seconds.
- Native refresh has one owner in ResourceStore, available while main window or menu visible. Collapsed inactive menu indicators show retained/historical observation, not live status. No second poller.
- CPU display groups user+nice, system, idle from one checked host delta, including32bit counter wrap; absent or zero delta remains unavailable.
- Memory formula uses page-sized active+inactive+speculative+wired+physical-compressed-purgeable-external for used excluding cache; cache=purgeable+external; app=used-wired-compressed. Missing requisite categories produce nil, never fake zero. Occupied-including-cache remains separately labeled. Values are contextual approximations, not exclusive RSS sums.
- All-process response contains scalar allowlisted fields and executable basename only; cwd/ports/full command remain selected or pre-existing bounded candidate enrichment. Details collect libproc counters only for selected root and bounded descendants; no full-inventory counter scan per detail. Capabilities are computed selected-only, not O(N²) per inventory.
- ASCII/HTML proposal now includes CPU user/system/idle, family coverage, full searchable inventory and paused historical critical state.
- Verify monitor overhead using bounded elapsed/CPU measurement; do not add heavy polling or repeated per-process external commands.
