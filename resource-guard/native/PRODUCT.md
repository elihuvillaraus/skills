# Recursos
<!-- impeccable:product-schema 1 -->

## Platform
macOS. Aplicación SwiftUI con controles nativos; panel web complementario.

## Stack
SwiftUI y AppKit, elegidos explícitamente por el usuario. Reutilizar el motor Python existente y la cola de pruebas compartida. No añadir Rust o Go solo como capa adicional. No usar Electron ni una WebView como interfaz de la app nativa.

## Users and Purpose
El dueño de este Mac trabaja con varias sesiones de agentes y proyectos. Necesita entender qué origina la carga, identificar sesiones y tareas, y recuperar recursos sin cerrar trabajo ajeno indiscriminadamente.

## Capabilities and Constraints
Conservar CPU, memoria, swap, procesos, sesiones de Claude, cola de Vitest, Playwright y simuladores. Mostrar diagnósticos agrupados por dispositivo: varias instancias de diagnosticd pueden ser legítimas. Cancelar tareas concretas con verificación de identidad; bloquear el apagado de simuladores con Maestro activo. Compartir el estado y los límites con test-safe. Mantener búsqueda, ordenación y acciones nativas accesibles por teclado. Detener el sondeo visual cuando la app no está activa; no prometer un límite porcentual de CPU.

## Evidence
Motor existente en ../scripts/recursos.py, pruebas en ../scripts/test_recursos.py y capturas reales de Monitor de Actividad aportadas por el usuario. El usuario confirmó SwiftUI frente a Tauri y solicitó una mejora importante de diseño. El diagnóstico local vinculó el diagnosticd costoso al iPhone 18 Pro Max y comprobó que desapareció al apagar ese dispositivo.

## Operating Context
Uso local en un Mac Apple Silicon con Xcode y Python instalados. La primera distribución es una app local para este usuario; firma para terceros y notarización siguen sin decidir. No atribuir portabilidad autónoma a un bundle que todavía depende de Python en el equipo.

## Brand Commitments
Nombre Recursos y lenguaje visual de macOS, según las preferencias globales del usuario. Mantener todas las funciones existentes.

## Resource attribution0.3
CPU is presented as total machine capacity plus core equivalents, with real per-core activity and detected hardware tier names. The Agentes view detects Claude, Codex, OpenCode and Copilot runtime processes. Inspection separates own and descendant CPU/RSS and shows observation method/window, cumulative CPU, last significant observed CPU, listening TCP ports and sanitized workload labels. These observations do not infer abandonment. Optimizar requires explicit selections, describes exact targets/effects and reports each result. No selections default on. New termination targets only the selected root or child with SIGTERM; lower priority never raises an existing nice value. GPU and CPU-tier process attribution are unavailable and visibly identified as such.
