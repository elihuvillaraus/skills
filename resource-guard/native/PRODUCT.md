# Recursos
<!-- impeccable:product-schema 1 -->

## Platform
macOS. Aplicación SwiftUI con controles nativos; panel web complementario.

## Stack
SwiftUI y AppKit, elegidos explícitamente por el usuario. Reutilizar el motor Python existente y la cola de pruebas compartida. No añadir Rust o Go solo como capa adicional. No usar Electron ni una WebView como interfaz de la app nativa.

## Users and Purpose
El dueño de este Mac trabaja con varias sesiones de agentes y proyectos. Necesita entender qué origina la carga, identificar sesiones y tareas, y recuperar recursos sin cerrar trabajo ajeno indiscriminadamente.

## Capabilities and Constraints
Conservar CPU, memoria, swap, procesos, sesiones de Claude, cola de Vitest, Playwright y simuladores. Mostrar diagnósticos agrupados por dispositivo: varias instancias de diagnosticd pueden ser legítimas. Cancelar tareas concretas con verificación de identidad; bloquear el apagado de simuladores con Maestro activo. Compartir el estado y los límites con test-safe. Mantener búsqueda, ordenación y acciones nativas accesibles por teclado. Sondear mediante un único propietario mientras la ventana principal está activa o el menú está visible; identificar las lecturas retenidas como históricas cuando ambos están inactivos; no prometer un límite porcentual de CPU.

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

Alerts are review hints observed while Recursos is visible. Age and observed low CPU remain distinct evidence; neither proves abandonment. The evidence inspector supports episode acknowledgment and one-hour or twenty-four-hour snooze. Native preferences are sent through the authenticated local API and the following snapshot supplies the displayed settings. Docker inventory is read-only and its container CPU and memory domain never contributes to host project totals.

Visible, unpaused inventory requests carry a stable observation UUID. Pause, visibility loss and wake break that observation epoch, including short interruptions. The independent lightweight CPU route retains its existing behavior. Debug capture targets include Projects, Alerts and Docker; capture restores the original window appearance. Builds for review do not install or replace the user's application.
