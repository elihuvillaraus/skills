# Recursos
<!-- impeccable:product-schema 1 -->

## Platform
macOS. Aplicación SwiftUI con controles nativos; panel web complementario.

## Stack
SwiftUI y AppKit, elegidos explícitamente por el usuario. Reutilizar el motor Python existente y la cola de pruebas compartida. No añadir Rust o Go solo como capa adicional. No usar Electron ni una WebView como interfaz de la app nativa.

## Users and Purpose
El dueño de este Mac trabaja con varias sesiones de agentes y proyectos. Necesita entender qué origina la carga, identificar sesiones y tareas, y recuperar recursos sin cerrar trabajo ajeno indiscriminadamente.

## Capabilities and Constraints
Conservar CPU, memoria, swap, procesos, sesiones de Claude, cola de Vitest, Playwright y simuladores. Mostrar diagnósticos agrupados por dispositivo: varias instancias de diagnosticd pueden ser legítimas. Cancelar tareas concretas con verificación de identidad; bloquear el apagado de simuladores con Maestro activo. Compartir el estado y los límites con test-safe. Mantener búsqueda, ordenación y acciones nativas accesibles por teclado. Un único propietario sondea CPU ligera cada 2 segundos, también en segundo plano, y el inventario pesado cada 8 segundos solo con ventana o menú visibles; identificar las lecturas retenidas como históricas cuando ambos están inactivos; no prometer un límite porcentual de CPU.

## Evidence
Motor existente en ../scripts/recursos.py, pruebas en ../scripts/test_recursos.py y capturas reales de Monitor de Actividad aportadas por el usuario. El usuario confirmó SwiftUI frente a Tauri y solicitó una mejora importante de diseño. El diagnóstico local vinculó el diagnosticd costoso al iPhone 18 Pro Max y comprobó que desapareció al apagar ese dispositivo.

## Operating Context
Uso local en un Mac Apple Silicon con Xcode y Python instalados. La primera distribución es una app local para este usuario; firma para terceros y notarización siguen sin decidir. No atribuir portabilidad autónoma a un bundle que todavía depende de Python en el equipo.

## Brand Commitments
Nombre Recursos y lenguaje visual de macOS, según las preferencias globales del usuario. Mantener todas las funciones existentes.

## Resource attribution0.3
CPU is presented as total machine capacity plus core equivalents, with real per-core activity and detected hardware tier names. The Agentes view detects Claude, Codex, OpenCode and Copilot runtime processes. Inspection separates own and descendant CPU/RSS and shows observation method/window, cumulative CPU, last significant observed CPU, listening TCP ports and sanitized workload labels. These observations do not infer abandonment. Optimizar requires explicit selections, describes exact targets/effects and reports each result. No selections default on. New termination targets only the selected root or child with SIGTERM; lower priority never raises an existing nice value. GPU and CPU-tier process attribution are unavailable and visibly identified as such.

## Semantic states and CPU coverage 0.4

The review implementation returns the full obtained process inventory instead of sixteen rows. Search and sorting reach the entire inventory; visible and inventory counts have different meanings. Host user (including nice), system and idle CPU use one checked tick delta. Process coverage includes only valid own-process libproc intervals, once per PID, normalized by logical core count and partitioned into nonoverlapping workload families. Smoothed ps fallback remains visibly approximate and is excluded from measured coverage. Host and process observation windows differ; permission gaps, process churn and kernel accounting prevent an exact residual attribution. Table and selected-detail timestamps remain distinct. Detail is bounded to the selected root and up to 128 descendants, with partial totals identified when truncated.

Memory condition uses only checked kernel pressure values 1, 2 and 4. Unknown or failed observations remain unavailable. App, wired, physical compressed memory, cache, swap and legacy occupied-including-cache are contextual measurements with explicit validity. High CPU or GPU alone remains informational. A shared semantic presentation carries label, symbol, reason, severity and freshness across overview, table, inspector and compact menu. Observations become stale at 24 seconds; pause and hidden retention preserve historical severity without claiming a live reading. Independent metric histories contain actual samples and break across missing observations, pause and long gaps. One store owns polling, including the menu.

Generic process inspection does not grant action authority. Explicit selected effects require a recognized current-user workload and fresh server-side identity, executable and ancestry checks. Unknown, foreign, system and session/control infrastructure targets remain protected. Stop sends SIGTERM to the selected PID only; lowering priority never raises existing priority. Existing agent restrictions and unchecked optimization choices remain in force.

Stats informed the review of telemetry and compact presentation concepts. The implementation is independent native code; no Stats source snippets, license artifact or runtime dependency was imported. Python remains a local runtime requirement. The semantic wave has 44 passing Python tests and 20 passing Swift tests in recorded final logs. Final corrected contrast builds, native interaction evidence, independent approval and local delivery remain separate gates; see the review report for their current status.

## 0.4.1: current CPU and native appearance
Installed locally after focused review. CPU streams independently of heavy snapshots, rejects long/stale windows, and uses a CPU menubar symbol instead of memory's normal-state check. Graphs use a real120-second window and fixed0–100percent axes; GPU/table timestamps remain separate. Native system Dark is preserved. Debug capture restores its window appearance and uses the actual screen scale. No automatic process limit or closure policy was enabled. Broader prior Beta accessibility/menu control certification remains distinct from this verified fix.

## Projects and evidence review (0.5.0)

Projects groups host process identities by the canonical folder evidence supplied by the engine. The native project list shows normalized equipment CPU and equivalent cores, measured coverage, and summed resident memory. Resident sets can include shared pages. Mixed measurement windows and incomplete origins remain explicit. Selecting a project exposes its member table; selecting a member reuses the existing identity-checked process inspector and action protections. Unknown and shared ownership remain visible.

Alerts are review hints observed while Recursos is visible. Age and observed low CPU remain distinct evidence; neither proves abandonment. The evidence inspector supports episode acknowledgment and one-hour or twenty-four-hour snooze. Native preferences are sent through the authenticated local API and the following snapshot supplies the displayed settings. The 0.5 Docker inventory was read-only; 0.7 adds the reviewed operations described below. Its container CPU and memory domain never contributes to host project totals.

Visible, unpaused inventory requests carry a stable observation UUID. Pause, visibility loss and wake break that observation epoch, including short interruptions. The independent lightweight CPU route retains its existing behavior. Debug capture targets include Projects, Alerts and Docker; capture restores the original window appearance. Builds for review do not install or replace the user's application.


## Native operating interface (0.7)

This is an extension of the existing macOS identity. Projects compares folders, equipment CPU, RSS and process counts in separate sortable columns, with a resizable member table and selection-driven project or process inspector. Full paths remain available through selectable detail, copy and Finder actions. Shared and unknown ownership, partial coverage and mixed observation windows remain explicit. Shared path/date/duration helpers supply local dates without concealing exact identity. The sidebar groups Este Mac, Trabajo and Revisión and collapses below 1,100 points when an inspector needs the comparison space. Hardware suppresses an irrelevant process inspector. Overview, hardware, agents, alerts, storage, tests, browsers, simulators, diagnostics, process inspection, optimization, menu and their existing actions remain available.

RAM in use excludes reusable cache. The occupied-including-cache measurement remains separately labeled in detail; legacy data without the new categories remain labeled occupied. CPU Mac is equipment capacity with core equivalents; Docker CPU and RAM remain independent container measurements. Existing pressure validity, historical freshness, real histories and protected process actions remain unchanged.

Docker has Containers, Disk and Usage Review surfaces, searchable/sortable comparison, state filters and a dedicated inspector. Detail includes identity, state, lifetime/current uptime, Compose evidence, CPU/RAM, writable/root filesystem sizes, mounts, networks and independent measurement times. Explicit disk measurement reports container layers, volumes, shared/unique image values and Docker Desktop backing-file observations when available. Missing or partial measurements remain unavailable or partial, never zero or guaranteed recoverable capacity. Inventory/context metadata are bounded to 256 records; project action membership and explicit size measurement remain bounded to 64 targets.

Start, stop and restart act only on the exact reviewed container identity. Restart can start a stopped service and says so before acceptance. Stop/restart interrupt service, allow ten seconds of grace and may then send SIGKILL. Project retirement stops/removes only reviewed container IDs, losing their writable layers even when size is unknown. It preserves volumes, images and build cache; retained anonymous volumes may need manual reattachment. External, shared or unverified networks are retained. Only a reviewed, empty, verifiably project-owned network with unchanged identity may be removed. There is no arbitrary Compose configuration execution, prune, force removal or volume deletion.

Each action requires an identity-bound, expiring review with exact targets, ordered effects and confirmation; project retirement additionally requires an initially unchecked irreversible acknowledgment. Durable operation and per-step results survive navigation and engine restart without automatically replaying mutations. Partial, failed or unknown outcomes require review and new inspection; no rollback or application-health guarantee is claimed. Disk and mutation workers remain bounded and separate from host polling.

Usage review records real visible-session samples and distinguishes insufficient evidence, activity, quiet candidates and stopped resources. Quiet classification needs at least 120 seconds of complete continuous CPU/I/O evidence. Gaps, identity changes and unavailable statistics reset continuity. Network request counts and application usefulness can remain unknown; low CPU and age do not prove abandonment and never select an action.

## 0.7 evidence and delivery boundary

The independent finish review in `../docs/tasks/ui-ux-refinement/finish-review.md` has disposition `ship` for all 28 named native confirmation captures across seven sections, two sizes and Light/Dark. It does not certify uncaptured tabs/sheets or full manual interaction. Recorded integration evidence reports 322 Python tests and 70 Swift tests passing, plus five real authenticated HTTP operations on an owned disposable fixture (start, stop, start, restart, project retirement), with its volume marker retained. These are distinct automated, backend and visual gates. Native keyboard automation returned `cgWindowNotFound`; full keyboard/manual interaction is not verified. This document does not assert that 0.7 is installed. Installation and user delivery are separate owner-controlled steps.
