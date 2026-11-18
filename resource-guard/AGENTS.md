# Recursos

Fuente canónica real: esta carpeta. El espejo git es una copia en `~/Docs/SaaS/skills-repo/resource-guard`; no convertir la fuente en enlace. Preservar cambios ajenos del espejo. Consultar [SKILL.md](SKILL.md) y [la operación por CLI](references/agent-control.md).

- Antes de lanzar builds, renders u otras cargas propias, consultar `recursos capacidad --json`; `defer`/75 y `unknown`/69 no autorizan iniciar trabajo pesado. Para coordinar su arranque, usar `recursos ejecutar --timeout … --espera-max … --hilos … -- comando` y los argumentos de paralelismo del comando. Motivo: varias sesiones pueden saturar el equipo aunque cada una trabaje correctamente por separado.
- Vitest usa `test-safe`; no anidarlo dentro de `recursos ejecutar` porque comparten turno. No crear otro scheduler o estado para saltarse la cola.
- Mediciones ausentes o históricas siguen desconocidas. Conservar timestamps originales y ventanas; no sumar dominios de host y Docker. La consulta de capacidad aconseja, no reserva ni garantiza un límite de CPU/RAM.
- Nunca cancelar trabajo ajeno por CPU, antigüedad o poca actividad. Inspeccionar no autoriza cerrar; las acciones requieren objetivos explícitos e identidad verificada.
- UI SwiftUI/AppKit nativa; reutilizar componentes y el reloj existente. Conservar todas las secciones. Revisar ASCII y HTML antes de cambios de distribución.
- Probar con procesos/estado propios y comandos acotados. No reemplazar la app instalada ni reiniciar su motor para QA. Preparar una compilación de revisión separada y registrar evidencias en `docs/tasks/<tarea>/`.

Tarea vigente: [control por agentes](docs/tasks/agent-control/PRD.md), [progreso y recibo](docs/tasks/agent-control/progress.md).

Almacenamiento: consultar `recursos disco estado --json` y [el mantenimiento de disco](docs/tasks/disk-maintenance-20261117/progress.md). La auditoría periódica es pasiva. No ejecutar el script heredado `worktrees-mantener.sh`: su job quedó deshabilitado por podas genéricas y archivado forzado. Una concesión de acceso de lectura o una lectura crítica de espacio no autoriza eliminar datos; la limpieza conserva su aprobación de rutas y efectos.
