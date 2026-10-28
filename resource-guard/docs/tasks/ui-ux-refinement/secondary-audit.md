# Secondary UI audit: Projects, Alerts, Hardware, Menu and inspectors

This read-only review uses the committed baseline 0.6 screenshots in `docs/tasks/disk-recovery/evidence/screenshots` and the current native SwiftUI source. It does not certify current live behavior, keyboard interaction, contrast ratios, or a new build. The graph was queried first; the project graph returned no matching Swift view symbols, so source discovery fell back to file search. Product constraints and the Impeccable Operate/craft-floor and Apple Design guidance were read. Native controls, system Dark, metrics, actions and safety protections remain requirements.

## Priority 1: Make the inspector describe the same metric domain as the table

**Visual evidence:** In `agents-dark.png`, the selected Codex row shows 0.94% equipment CPU, while the inspector starts with “CPU 66.3%”; the explanation later clarifies equipment capacity and the separate detail section shows 3.3% own CPU plus 63.1% children. `projects-dark.png` similarly shows 1.74% in the table and 33.4% in the inspector. These can be valid different measurement windows and domains, but the first inspector label does not say which one it presents.

**Source evidence:** `InspectorView.displayedCPU` prefers `tree_cpu` from separately measured detail; `displayedMemory` also prefers tree RSS, yet its visible label remains “RAM residente”. The table is normalized equipment CPU from the inventory. The timestamps explaining the difference appear below the initial metrics.

**Smallest correction:** Change these presentation labels to name own versus tree scope explicitly and place the detail timestamp/domain immediately with the metric group. Retain the existing CPU explanation, own/child breakdown, independent refresh and partial-descendant warnings. This is a clarity fix, not a request to change calculations or polling.

## Priority 1: Give empty lists and search misses an explicit state

**Visual evidence:** `storage-dark.png` contains a large empty black list area; its right inspector is a short top-aligned sentence, whereas Hardware uses the centered system-style “Selecciona una tarea” empty state. The user must infer whether the storage list is loading, unanalysed, or empty.

**Source inference:** `ProjectsView` checks `projects.isEmpty` before applying its search filter. A nonempty inventory with no matching project therefore produces an empty list without a “Sin coincidencias” explanation. Alerts and Projects use plain inline sentences for unavailable/empty states rather than the existing `EmptySectionView` pattern.

**Smallest correction:** Reuse one native empty-state component with caller-provided symbol, title and explanation. Distinguish unavailable data, no inventory, no search matches and selection needed. Preserve the list, all selections, scan controls and actions. Empty-state placement should fill the list/inspector region rather than change the surrounding controls.

## Priority 2: Apply one list container and metadata hierarchy

**Visual evidence:** Projects and Alerts use square, dark list wells; the process table in Projects and Agents has a rounded native inset container. Project metadata between the upper list and member table has no clear section separation. The selected project path and resident-memory caveat repeat information already visible above. Alerts repeats “Mientras Recursos está visible” in the subtitle and the immediate list header, while each row spends multiple lines repeating the same caution.

**Source evidence:** `ProjectsView` and `AlertsView` use bare `List`, unlike the styled `ResourceTable`. `ProjectsView` stacks `OriginView`, provider text, CPU/RSS text and limitations without named groups. Its list height is constrained to 110–190 points independently of member count.

**Smallest correction:** Reuse the established native inset list treatment and a shared section-heading/secondary-text convention, with the same radius/separator vocabulary already used by the table. Group selected project identity, coverage and limitations as one compact summary before the member table. Remove exact duplicate presentation text only; retain RSS caveats, mixed windows, attribution limitations and alert evidence in a findable place. Keep the project chooser independently scrollable and preserve space for the member table.

## Priority 2: Match inspector spacing and action hierarchy

**Visual evidence:** The generic inspector has a large symbol/title, separated metrics and native control background. The Alert inspector starts immediately with plain text, uses no matching section structure, and distributes four separate buttons down the panel. Storage has another empty-state alignment. This reads as separate products rather than different evidence types.

**Source evidence:** `InspectorView` uses 22-point inset and 19-point stack spacing; `AlertInspectorView` uses 20 and 14, a different title style and no equivalent background. `OriginView` is already reusable. The generic inspector can render a second Project/Finder block after the origin block, further extending a long inspector.

**Smallest correction:** Share inspector padding, title/section styling and empty-state treatment. Keep native scrolling. Group alert review navigation separately from episode acknowledgment and snoozes; a native menu for the two snooze choices can reduce repeated button weight while keeping both durations immediately discoverable. Avoid deleting the origin evidence, dates, coverage, confidence, process review, Docker review or any acknowledgment/snooze action. Reuse the existing origin component for repeated identical path presentation where safe.

## Priority 2: Avoid an irrelevant inspector on Hardware

**Visual evidence:** `hardware-light.png` allocates a full empty right column saying “Selecciona una tarea”, although the Hardware screen offers per-core readings rather than selectable tasks. The CPU, memory, core grid and GPU are well organized, but the unused column makes the measurement area unnecessarily narrow.

**Source inference:** `MainView` routes all sections except Storage and Alerts through the same selected-process inspector fallback. Hardware has no dedicated inspector content. The same toolbar task search remains visible there.

**Smallest correction:** Make the empty inspector explain Hardware-specific scope, or hide it on entry to this nonselectable surface while preserving the user's ability to reopen the inspector. Do not invent selectable cores or process-to-core attribution. Keep all memory categories, GPU availability, measurement methods and attribution limitations.

## Priority 3: Tighten Hardware repetition without changing data

**Visual evidence:** Hardware repeats compressed memory and swap in the upper metrics and lower GPU row. The top strip, memory-use breakdown and per-core grid otherwise follow the existing native visual vocabulary. The screenshot is Light only; it does not establish a Hardware Dark defect.

**Smallest correction:** Use the existing shared metric component and section spacing consistently. Give GPU and measurement limitations their own small section. Consolidate repeated compressed/swap presentation only if every metric and definition remains findable. Keep the warning that core indices do not identify groups; do not visually split the core grid into Super/Performance without evidence.

## Menu: source-only review; no screenshot supplied

`MenuView` already uses shared `StateLabel`, `DetailLine` and `MiniHistoryView`, semantic window background and native buttons. It retains CPU and pressure history, swap, tests, agent count, freshness, refresh, optimization, main-window access and exit.

Potential issues are source inferences, not observed defects: the 290-point fixed width with 20-point padding leaves 250 points for several status lines; the generic `DetailLine` HStack has no explicit multiline alignment; several freshness/memory statements use different 11/12-point styles within a 16-point-spaced vertical stack. A long error or historic-state reason can increase menu height. “Presión 1 / 2 / 3” needs its existing semantic mapping checked against the underlying 1/2/4 kernel pressure values before any wording change.

Smallest correction: share compact labeled-row and secondary-text styles, allow reasons/errors to wrap naturally, and verify one real Dark menu capture before calling this a defect. Keep separate CPU and inventory timestamps and histories. No new charts or menu capabilities are needed.

## Verification boundary

Use one batched native inspection covering Projects with selection/search/no matches, Alerts with selection and preferences, Hardware, generic process inspector and menu. Check the minimum supported window as well as the normal size, system Dark and keyboard selection. No destructive operation is necessary for this visual review. Confirm that status freshness, own/tree/host CPU labels, partial coverage and disabled safety actions remain intelligible. Do not infer contrast failures from these screenshots without measured native colors, and do not interpret inactive-window dimming as the application's intentional text contrast.
