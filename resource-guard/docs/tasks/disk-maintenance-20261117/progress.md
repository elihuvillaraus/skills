# Checkpoint — Recursos y mantenimiento de disco
Updated: 2026-11-18 03:49 EST · Status: IN_PROGRESS

## Done this session
- P0 está instalado. `agency.marketinc.disk-audit` corre cada seis horas y su primera ejecución registró exit 0. La regresión P0 pasó 386 pruebas. El job de worktrees heredado quedó deshabilitado y sus originales se conservaron. [Evidencia de P0](evidence/audit-service-installation.json)
- P1 pasó la evaluación independiente del backend R4 y del cliente R2. La regresión global pasó 461 pruebas en 63.058 s. La copia firmada 0.9.0 (11) pasó el listener autenticado y la prueba FIFO con un POST, corte del 202, recuperación del mismo plan y recibo durable. [Recibo de integración](evidence/p1-integration-verification-r4.md) · [Paquete](build/Recursos-R4.app)
- Recursos 0.8.0 (10) sigue instalado. El agente principal verificó un respaldo firmado con 12 archivos iguales. El estado de producción carece de aprobación de limpieza y de diario de operaciones de Recovery. Los borrados de QA se limitaron a fixtures. [Estado de producción](evidence/production-state-before-final-review.json) · [Respaldo](evidence/backup-before-upgrade.json)
- El inventario comenzó con 1.42 TB de Datos del sistema, aproximadamente 93% de uso y 141 GB disponibles. Los sondeos terminaron con cobertura parcial en ámbitos protegidos o fuera de plazo. [Informe](review.html)

## In progress
- What: decidir el acceso de lectura y, por separado, instalar 0.9 y autorizar una primera limpieza real. La vigilancia pasiva ya está activa.
- Where: `build/Recursos-R4.app`, `evidence/p1-final-bundle-manifest.json` y `evidence/cargo-cleanup-proposal-draft.json`.
- Why paused: el dueño debe autorizar el relevo y el borrado permanente con su ventana de inactividad. Time Machine devolvió `active` durante QA.

## Next steps (ordered, actionable)
1. Resolver la decisión de Full Disk Access. Si el dueño lo concede, verificar lectura efectiva de MobileSync y Chrome antes de continuar el inventario en esos ámbitos. Conservar el resultado parcial mientras falte acceso.
2. Tras la autorización de instalación, seguir el relevo de [P1](P1-cleanup-spec.md). Verificar que el proceso 0.8 dejó de escribir el estado, arrancar desde 0.9 y comprobar firma, identidad del listener y contrato v1. Conservar P0 y el respaldo de 0.8.
3. Tras la autorización de borrado, volver a proponer la ruta exacta y verificar identidad, digest y ventana. Esperar un turno con Time Machine inactivo, capacidad suficiente y ausencia de escritores. Confirmar la primera ejecución con su recibo durable y las mediciones comparables disponibles.

## Learnings / gotchas
- El primer candidato medido es `/Users/elihuvillaraus/Docs/SaaS/bitpoli/target`, con 10.55 GB asignados. El dry-run de Cargo estimó 10.8 GiB con otro método. El borrado es permanente y la próxima compilación regenera la salida. La propuesta de revisión fija 04:00–05:00 America/New_York, caducidad de 30 días y enfriamiento de siete días. [Propuesta](evidence/cargo-cleanup-proposal-draft.json)
- Docker.raw mostró 258.2 GB asignados. Los clones de Chrome pueden compartir bloques APFS. Los 138.48 GB de Fitai corresponden a una medición histórica anterior al traslado observado de `human-master-v5`. El traslado sigue sin verificación de integridad en esta tarea. Se conservan los temporales de revisión y tres variantes de código. [Retención](artifact-retention-review.md)
- Una escritura de Recovery en 0.9 genera diario v2. 0.8 solo lee v1: restauración directa del bundle solo antes de esa escritura. Con v2, revocar/detener limpieza y conservar 0.9 para recuperar operaciones; no borrar ni traducir estado para bajar versión.
- `TMPDIR` físico y E/S normal reproducen correctamente las guardas y límites de tiempo. Usar `PYTHONDONTWRITEBYTECODE=1` en el entorno heredado del motor empaquetado para preservar la firma.

## Blockers
- Inventario protegido → decisión del dueño sobre Full Disk Access. MobileSync y Chrome devolvieron errno 1.
- Relevo y primera purga → autorización del dueño para 0.9, más consentimiento separado sobre ruta, efecto permanente y ventana. La primera corrida sigue pendiente hasta cumplir los gates y verificar su recibo.

## Key context
- Branch: `main` del espejo local · Commits: `75c25e3` (P0), `0ee41ee` (fuente P1). Sin worktree ni push.
- Related files: `review.html`, `P1-cleanup-spec.md`, `evidence/p1-integration-verification-r4.md`, `evidence/p1-final-bundle-manifest.json`. Fuente canónica en `~/.agents/skills/resource-guard`. Espejo en `~/Docs/SaaS/skills-repo/resource-guard`.
- Related tasks: US001 instalado, US002 verificado, US003 verificado en fixture y pendiente de autorización real.
