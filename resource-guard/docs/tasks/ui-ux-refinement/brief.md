# Recursos — native operating interface

Mode: Operate. This is a refinement of the existing macOS system identity, not a new visual world. The user confirmed the diagnosis and specifically supplied Projects and Docker screenshots, calling out dead space, unscannable rows, missing icons/colors and no obvious action path. The user explicitly requested both per-container stop/restart and project Compose-down semantics preserving volumes.

## Direction
- A native comparison table is the primary reading surface. Name, exact folder, state, CPU domain, memory and time have stable columns instead of being concatenated in a caption. Icons identify kinds; semantic colors express evidence or state, never decorate every label.
- Selection reveals relevant detail and actions in the inspector. Projects use a usable comparison table plus member table, with a meaningful empty state. Hardware has no unrelated process inspector; Docker gets its own container inspector.
- Source paths remain visible and selectable; raw methods, duplicate warnings and ISO timestamps move to localized evidence/details. Unknown, shared, partial and stale observations remain explicit.
- Overview stays native and measurement-led, with compact metrics, usable charts and more space for tasks. Storage gets a useful initial state, clear scope summary and selection-dependent actions. No new heavyweight background scan.
- Docker becomes an operational workspace: container table, lifetime and current uptime, CPU/RAM, writable layer versus shared root filesystem, volumes and disk coverage. Evidence-based review candidates are distinct from merely old or momentarily quiet containers. Stop/start/restart and exact project-down each require concrete review, fresh identity/context validation and per-target outcomes.

## Constraints
Use existing SwiftUI/AppKit/Charts and Python standard library; no web frontend in the native app. Preserve all current metrics, actions, process protections and real-history semantics. Do not stop real user workloads for QA. No push. Update the local app only after native verification, with backup.

## Evidence
The three supplied screenshots are preserved in reference/. The installed app and source agree on the reported Projects/Docker structure. Existing disk-recovery native captures remain the comparison baseline. No hypothetical process ownership, exclusive RSS or guaranteed disk reclaim is introduced.
