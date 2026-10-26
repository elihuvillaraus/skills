# Live CPU and graph repair
Rigor Tier: Beta

## Objective and evidence
The user compared our retained99.7% menubar value with Stats22–26%. A direct two-second host reading measured21.13%; the first API observation averaged32767seconds after inactivity. Both tools intend total-machine CPU0–100%; this is a freshness defect, not a per-core normalization explanation. macOS is Dark, but old capture build PID83280 remained running with forced Aqua. It was closed through its native Quit action, verified gone, and the release review opened in actual dark appearance. No agent/session was closed.

## Contract
Backend debug fix adds authenticated /api/cpu with independent baseline and lock; first/invalid/gap>24sec readings are unavailable, not a long average. Existing heavy system_metrics also rejects gaps. New endpoint does no process inventory or external commands. Native uses one two-second clock to request lightweight CPU even when main/menu inactive; heavy snapshots remain gated by foreground/menu visibility and8seconds. CPU and snapshot requests do not block each other. Paused mode makes automatic requests stop; manual update may explicitly sample. A stale or unavailable bar never displays an old number as current; first sample reads measuring/no data. CPU glyph represents CPU; memory pressure is independently labeled in popover. No checkbox from normal memory beside CPU.

Charts use real samples in a fixed recent window (initially2minutes), fixed0–100% axes for CPU/GPU, gap segmentation, visible units and time labels. GlobalCPU uses live endpoint, snapshot/table own windows remain identified. Memorypressure uses textual levels not implied equal performance percentages. Main composition keeps current graph visible ahead of less frequently needed breakdown; preserve every existing section/action/attribution. Category colors stay stable and distinct from semantic warning. Native system theme must remain default; no global theme preference mutation. Capture debug theme changes must be restored/terminated and cannot leave an unlabeled production-looking capture build.

## Acceptance and verification
- Regression tests first for readerlonggap/failure/wrap/firstsample, native staleindicator/paused/unknown and historywindow handling.
- Compare new API with independent host two-second samples on comparable intervals; report differences and timing, no fabricated exact simultaneous match.
- Menubar continues fresh while app inactive; long inactivewake yields no nine-hour average. Heavy inventory is not polled in background.
- Native dark appearance verified; chart window does not include samples ninehoursold. Menubar opensactualpopoverandmainwindow; pause/resume tested with real controls.
- No auto-optimization or arbitrary per-agent cap is activated. Explain restart monitor vs actual workload controls. Automatic budget policies need explicit configuration/selection; highCPU/age alone never authorizes termination.
- No source push. Existing fullBeta remaining native accessibility gates persist separately; do not misrepresent their status.

## Assumptions
The continuous lightweight counter is needed for a visible menubar monitor, while process/GPU/memory collection remains visibility gated.24sec is an availability cutoff, not a health threshold.2seconds is a target cadence; missed deadlines are visible. RealCPU can fluctuate between sequential readings. No new privileged helper/dependency or hardCPU quota is introduced.

## Independent review resolutions
- One2s scheduler launches independent guarded CPU and heavy snapshot tasks; CPU never awaits heavy snapshot/detail/engine startup. UI request timeout4s.
- Reader min1s observation; subsecond concurrent calls reuse still-valid cached timestamp without advancing baseline, or remain warming. Native validates actual1–24s duration, not an invented2s window.
- Pause generation drops pre-pause in-flight responses. Resume/wake clears local live value, breaks history and requires interval_start at/after resume/wake before claiming current. Backend independently resets gaps>24s. Manual Update may request CPU duringpause but indicator remainspaused.
- Native rejects negative/nonfinite/future/age>=24s values, marksunavailable, and charts real recentwindow with stale gaps.
- Family breakdown/process sections/action remain accessible. GPU has fixed0–100scale and explicit recenttime labels. HeavyGPU/RAMhistories gaps remain meaningfulwhenbackgroundsamplingoff.
- Priority changes are scheduling preferences, never a quota. No automatedworkloadchangesenabled. NativeOSappearance remainsdefault; capturerestores windowappearance on every target even ifitcannotexit.

Gate: both independent reviewers approved the direction with these required fixes. Apply and verify them; this is not a final code/E2E approval.
