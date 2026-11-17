# Recursos: ejecución cooperativa y monitor

Rigor Tier: Beta. Estado: especificado, instalado y verificado en ejecución. 2026-11-17.

## Intento
El dueño quiere que un agente gestione Recursos.app mediante CLI o MCP y paneles tipo btop, manteniendo utilizable este Mac mientras otros agentes trabajan. Se amplía la CLI instalada y el resumen SwiftUI existente. No hace falta un servicio MCP adicional para este resultado.

## Ambición y supuestos
Objetivo: impedir que las tareas que pasan por Recursos arranquen encima de una máquina saturada; observar el consumo sin crear otro inventario pesado. Material: contadores Mach, presión del kernel, carga del host, capacidad del volumen y cola existentes. Juez: regresiones deterministas, ejecución real con fixture propia, exclusión mutua real, build y capturas de la app, evaluación independiente. Coordinación Sol; implementación/evaluación Luna; juicios Sol. No se promete impedir que comandos externos saturen el equipo, ni un límite duro de CPU/RAM. El usuario autoriza desarrollar y probar localmente; no autoriza interrumpir cargas ajenas, reemplazar su app ni publicar cambios.

Herramientas bandeja/backlog no expuestas en esta sesión: progreso y pendientes quedan aquí y en progress.md. Fuente canónica: ~/.agents/skills/resource-guard; espejo git: ~/Docs/SaaS/skills-repo/resource-guard. No worktree: no hay otra sesión identificada trabajando en estos archivos. No tocar cambios ajenos del espejo.

## US001 — CLI de capacidad, inspección y ejecución
Ownership: scripts/resource_capacity.py (nuevo), scripts/test_resource_capacity.py (nuevo), scripts/recursos.py, native/build.py (solo empaquetado del módulo nuevo y versión cuando corresponda).

### Contrato / SPEC_DONE
- `resource_capacity.assess(system: dict, disk: dict, now: float) -> dict`: función pura; devuelve `version=1`, `measured_at`, `decision` (allow/defer/unknown), `can_start`, `reasons` (lista de strings), `policy`, `metrics`. `can_start` solo true en allow. Denegación probada domina desconocido; nunca convertir valores ausentes/NaN/inf/bool en cero. Cada métrica tiene evidencia fresca (edad 0..24s), CPU `status=ok`, intervalo 1..24s y porcentaje 0..100. Presión solo valores del kernel 1/2/4 y nivel compatible. Disco status, total y libre válidos; CPU/carga/núcleos validables; ausencia de cualquier requisito produce unknown, salvo un defer probado.
- Política inicial explícita, conservadora: CPU >=85%, carga 1min >=núcleos, presión warning/critical, libre <max(10GiB,5% del volumen) => defer. No inferir fallo del Mac de CPU alta. Valores justo en límites probados. `allow` aconseja arrancar, no reserva capacidad.
- `resource_capacity.disk_metrics(path: str = '/') -> dict`: shutil.disk_usage con timestamp, status y bytes; fallo conserva unknown. Sin escaneo recursivo.
- `recursos capacidad [--json]`: dos lecturas Mach separadas por ~1s, presión, carga/núcleos y disco. NO snapshot(), simctl, Docker, lsof, proyectos ni procesos. JSON compacto/estable; salida 0=allow,75=defer,69=unknown; errores de uso 2. Texto explica motivos y alcance cooperativo. Una consulta toma un periodo corto y acotado, nunca watch.
- `recursos inspeccionar PID --start VALOR [--json]`: reusa process_detail; cualquier PID válido es inspeccionable sin otorgar permisos de cierre. No añadir nuevos mecanismos de señales.
- `recursos ejecutar --timeout SEG --espera-max SEG --hilos N --cwd RUTA -- comando argumentos...`: mismos trabajos persistidos/FIFO y MISMO runner.lock que test-safe. Defaults timeout900s,espera120s,hilos2 (rango1..núcleos). Espera máxima 0 admite intento inmediato, no infinito. timeout positivo <=7200; espera 0..3600; valores no finitos rechazados antes de escribir estado. Comando no vacío, cwd directorio; subprocess sin shell. `--hilos` solo fija sugerencias de bibliotecas (OMP/OPENBLAS/MKL/VECLIB/NUMEXPR), no reescribe argumentos ni promete tope de CPU. Env NODE_OPTIONS de test-safe se conserva; el ejecutor general no inyecta heap de Node. Prioridad nunca se eleva respecto a la heredada.
- Extender `run_job` con parámetros opcionales para admisión y espera acotada, conservando semántica/defaults de test-safe y API previa. El ejecutor general comparte la cola; no crear un segundo scheduler. Medir capacidad solo cuando el trabajo llegue al frente, tomar lock, revalidar antes de Popen, liberar en todos los caminos. Sondeo de capacidad >=3s mientras espera; no inventariar continuamente toda la máquina a frecuencia nueva. No bloquear la guarda de metadatos durante medición. No crear hijo antes de admisión. timeout/espera/cancelación dejan estado y salida correctos. Expirar espera => status `deferred`, salida75 sin hijo; señales y errores => conservar códigos no cero. Mantener cancel_job y reap_jobs compatibles. `run_job` ya limpia el grupo propio: nunca tocar grupos de otras sesiones.
- `snapshot()` añade `capacity` con assess usando su system ya medido y consulta de disco barata. No nuevo polling: CPU ligera sigue2s, inventario8s visible. App y CLI comparten política Python. native/build.py incluye resource_capacity.py y resource_worktrees.py, ambos importados por el motor.

### Criterios verificables
1. allow/defer/unknown, frescura, límites, presión inválida y fallos de sensores mediante tests.
2. CLI capacidad no invoca snapshot/inventarios. inspeccionar exige identidad exacta.
3. Bajo defer/unknown no se crea hijo; espera expira; bloqueo compartido impide solape; señales y timeout liberan turno; comandos/errores conservan salida. Verificación con hijos diminutos propios, sin renders.
4. test-safe y suite Python previa siguen pasando.
5. Empaquetado contiene el módulo nuevo; ningún proceso ajeno recibe señales.

## US002 — Paneles nativos en Resumen
Ownership: native/Sources/MonitorViews.swift (nuevo), native/Sources/Views.swift, native/Sources/Models.swift, native/Sources/AttributionViews.swift, native/Tests/MonitorTests.swift (nuevo). No editar ResourceStore salvo que sea estrictamente necesario, coordinar antes.

### Contrato / SPEC_DONE
Diseño previo: design.html y el ASCII del chat. SwiftUI/AppKit semántico, apariencia del sistema, sin WebView ni dependencias. Reutilizar UsageHistoryChart, CPUSplitView, ResourceTable, MemoryBreakdownView, ResourcePresentation y store.history/gpuHistory/memoryHistory; no reloj/historial/motor adicional.

`CapacityRecord: Decodable` coincide con assess: version, measured_at, decision, can_start, reasons, policy/metrics solo si necesarias. Snapshot.capacity opcional con default nil para compatibilidad con motores previos. `CapacityPresentation` traduce la decisión y evita allow actual ante pausa/error/edad>=24s/fecha futura/versión desconocida/contradicción can_start. El texto dice «Capacidad para otra tarea», «Posponer trabajo pesado» o «Capacidad sin lectura»; aclaración asesoría sin reserva, fecha de observación y motivos seleccionables; no crear controles de ejecución automática.

`MonitorDashboardView(snapshot: Snapshot)` dentro del Resumen reúne capacidad, CPU con gráfico real, GPU global con gráfico real, RAM/presión/swap y carga1/5/15. Extraer `CoreActivityView(system:)` reutilizable del HardwareView para mostrar barras por núcleo con su timestamp y límite de frescura; lectura desconocida/pausada/histórica jamás se dibuja como0%actual. No atribuir núcleos a procesos ni grupos a índices.

Conservar la tabla ordenable/seleccionable y su inspector abajo. Conservar acceso a memoria detallada/cobertura/sesiones mediante DisclosureGroup y todas las secciones/acciones anteriores. Diseño compacto a980x640 y1200x800; las regiones pueden desplazarse, la tabla y pie siguen accesibles y no se expulsan fuera del frame. Color no es la única señal. No inventar E/S de disco o red ni valores de ejemplo en producto.

### Criterios verificables
1. Swift tests de decoder compatible, traducción/frescura/pausa/error/contradicción y barras desconocidas.
2. Build local --jobs1 o2, nice>=10, capturas reales de Resumen/Hardware claro y oscuro, ambos tamaños. Probar solo después de comprobar capacidad; no atribuir captura al HTML.
3. Todas las secciones existentes conservadas; sin nuevo sondeo ni efectos sobre procesos.

## Integración y entrega
Evaluador independiente revisa ambas historias, ejecuta pruebas y demuestra al menos una mutación que enrojece una prueba en copia aislada. Pruebas Python completas y Swift con ejecución limitada. Documentar CLI para agentes en references/agent-control.md y SKILL.md; entrada AGENTS relativa en espejo solo de esta carpeta. Actualizar README de supervisor/notes con consulta de capacidad antes de despertar cargas, conservando reglas previas. Preparar build separado; reemplazo instalado solo con alcance/backup y autorización explícita. Sin push no aprobado. Si UI no puede probarse, nombrar el gate pendiente; nunca llamarlo verificado.

## Assumed Decisions
- CLI elegida conforme a «CLI o MCP»; MCP no necesario. No cambia el alcance funcional.
- Umbrales iniciales indicados son política cooperativa y quedan visibles; no garantías de estabilidad.

## Backlog
- [x] US001
- [x] US002
- [x] Evaluación, integración, instrucciones y entrega verificadas.


## Resolución de juicio previo (obligatoria)
- `stop_group` debe tener plazo finito incluso cuando ps falla o devuelve vacío. Recolectar/verificar miembros actuales antes de escalación, incluyendo hijos creados durante SIGTERM, sin enviar señales a identidades recicladas ni grupos ajenos. Falla de limpieza no puede evitar persistencia final y liberación/cierre ordenados: registrar `cleanup_failed`/resultado desconocido y devolver error, nunca éxito. No prometer controlar hijos que abandonen la sesión/grupo. Cubrir sensores/inventario fallidos y creación tardía de descendientes con fixtures propias. No introducir esperas sin timeout.
- Espera máxima se mide con monotonic desde el inicio de `run_job`, incluye FIFO, lock y mediciones. Un valor cero permite exactamente un intento inicial, con una única lectura de capacidad acotada; nunca duerme para reintentar. Para positivos, si el plazo vence durante una medición no se inicia el hijo. Sondeo de capacidad al frente cada>=3s; medición nunca bajo queue_guard. El plazo de un sensor ya iniciado conserva su timeout interno documentado (se puede exceder espera por ese máximo acotado).
- Entradas de assess: system trae `measured_at` para carga/núcleos; cpu_breakdown y memory_pressure traen sus propios measured_at. disk trae status/measured_at/total_bytes/free_bytes. No cambiar timestamp de lecturas al serializar. Agregar system.measured_at (opcional en Swift) sin romper consumidores anteriores.
- Per-core: añadir `per_core_measurement` con status/measured_at/interval_start/interval_end/duration_seconds/reason. El baseline contiene timestamp además de ticks; rechazar intervalos fuera de1..24s, regresiones/reset y primer dato sin baseline. No reutilizar promedios de pausas largas. `CoreMeasurement` opcional se decodifica en Swift y la vista es no actual al pausar, fallar o vencer; ausencia en motor antiguo queda sin lectura, nunca0. El intervalo real puede incluir una pausa corta, se explicita su ventana. US001 tiene ownership del sensor; US002 de decoder/vista/tests Swift.
- Empaquetado incluye también resource_worktrees.py: canonical recursos.py lo importa hoy. No copiar solamente el módulo nuevo y dejar el bundle roto.
- Para capturas y QA lanzar motor nuevo con RESOURCE_GUARD_STATE temporal propio, puerto libre, --panel-info del estado aislado. Nunca reutilizar/reiniciar automáticamente el motor antiguo compartido ni matar la app instalada. Si solo hay motor anterior, `capacity=nil` se muestra sin lectura. Build/protocolo validado en aislamiento no acredita actualización instalada.

- La guarda de metadatos también tiene que admitir adquisición acotada/interrumpible para el ejecutor nuevo; `queue_guard(timeout=None)` conserva bloqueo legado por defecto. Prueba de lock retenido y señal durante admisión. No sostener la guarda de metadatos durante la limpieza. Ante imposibilidad de persistir el resultado, salida no cero y diagnóstico explícito; jamás afirmar éxito. Inicialización/validación y captura de identidad también cuentan para espera positiva. Finalización puede consumir su plazo de limpieza separado, siempre acotado.

- [x] Reemplazada la app 0.7.1 por 0.8.0 con aprobación explícita, respaldo y verificación del motor en ejecución.

Ratificación: CLI satisface el «CLI o MCP» autorizado. Umbrales son política inicial explícita y cooperativa, sin cierre automático ni modificación de cargas ajenas. Sin decisiones técnicas pendientes sobre el artefacto preparado.
