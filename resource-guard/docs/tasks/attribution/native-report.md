# Native implementation and functional evidence

## Sprint contract
US2 preserves the existing SwiftUI app and adds normalized CPU, hardware, agents, richer inspection and selected optimization. Assumptions: optional telemetry fields remain compatible with older snapshots; root-only SIGTERM and explicit unavailable metrics follow the approved contract. No database migrations, feature flags or unresolved assumed decisions.

## TDD and model checks
The first native normalization/provider tests failed to compile because CPUCapacity, provider fields and the agents section did not exist. They passed after implementation. Eleven native tests now cover dynamic normalization, independent own/child metrics, both process identities in child actions, unavailable GPU versus measured zero, PID reuse selection identity and prior queue/simulator behavior.

## Actual native interaction
Computer Use exercised the actual compiled app through accessibility controls on 2026-10-25. Hardware showed 18 independent bars, 6 Super plus12 Performance and a global GPU reading. Agents showed actual Claude/Codex processes; search by PID12531 selected FitAI and loaded own/child CPU, cumulative CPU, CPU observation window, listeners and descendant identities/workload labels. Keyboard Down selected the table row after focus. Pause retained the visible reading and exposed Reanudar lecturas.

For action verification, a dedicated Python test process was launched through a temporary executable named codex, cwd Recursos-QA-d53p3o_g, PID15225. No production agent or user work was selected. Optimizar initially showed every checkbox unchecked and Apply disabled. Selecting priority and then close for PID15225 cleared priority automatically, retaining exactly one action. Apply opened an unsaved-work confirmation. Confirming produced a per-action SIGTERM result; a direct ps query verified PID15225 no longer existed. The test fixture consumed approximately10% of one core and is fully stopped. No fixture service was left running.

## Review resolutions
Independent native review found and fixed root-only termination wording, PID reuse identity, and precision of384.3%=3.843 core equivalents=21.35% of18 cores. Backend live validation discovered Mach-unit conversion error missed by mocked data; all earlier incorrect telemetry observations were superseded after correction with a real busy-child counter test. The app displays protected-child reasons and disables their stop buttons. Results are kept visible above the candidate list. Candidate names include provider/project/terminal/PID.

## Validation boundary
Playwright cannot operate AppKit. Native validation uses actual accessibility interactions and own-window ScreenCaptureKit evidence. Web-panel smoke verification remains separate. Collection is approximate live-process accounting; low CPU or age does not prove abandonment, and reparented orphan ownership cannot be reconstructed from ancestry alone. GPU/core-tier assignment per process remains explicitly unavailable.
