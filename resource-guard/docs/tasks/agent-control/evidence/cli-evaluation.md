# Evaluación independiente — US001

**EVALUATOR_REJECTED**

## Criterios

- CLI de capacidad, lectura solo con identidad exacta, admisión sin hijo bajo defer/unknown, cola compartida, plazos y cleanup seguro: **no aprobado**. La suite completa deja 4 fallos en 356 pruebas.
- Freshness y política de capacidad: el informe del autor indica 14 pruebas objetivo aprobadas; no ejecuté la suite completa ni repetí mediciones en la máquina.
- Sensibilidad de la guarda: comprobada en copia aislada. Al cambiar la condición de defer/unknown por `if False`, `test_defer_or_unknown_never_spawns_and_persists_exit_75` falla dos veces con `AssertionError: child spawned`.
- Empaquetado: `native/build.py` copia tanto `resource_capacity.py` como el módulo ya importado `resource_worktrees.py`; la lista coincide con las dependencias Python observadas.

## Fallos importantes

1. **Se puede señalizar una identidad reciclada.** En `scripts/recursos.py:1131–1138`, una identidad inicial distinta solo se rechaza si `child.poll() is None`. Si el hijo original ya terminó, el flujo sigue a `observe()`, que acepta procesos por PGID/SID y añade la fila actual a `owned` (`1101–1119`). La escalación luego señaliza esa identidad (`1163–1169`). Un proceso que reutiliza PID y crea sesión propia puede coincidir en PGID/SID aunque su `start` no coincida con el lanzamiento esperado.

   **Reproducción aislada, señales interceptadas:** `ExitedChild.poll()` devolvió `0`; `expected.start` fue `original-start`; `process_row()`/`process_rows()` devolvieron `replacement-start`, `pgid=54321`; `getsid()` devolvió `54321`; `same_process()` se simuló como válido y `os.kill()` solo registró llamadas. Resultado: `signals_to_recycled_identity=[(54321, SIGKILL)]`. No se envió ninguna señal real.

2. **Un comando corto puede quedar como cleanup_failed aunque ya haya terminado.** `run_job` solo crea `launch_identity` si `process_row` devuelve la fila del hijo (`1304–1315`). Si `ps` ya no devuelve esa identidad, `finally` llama a `stop_group(child, expected=None)` (`1345–1350`). `stop_group` devuelve error incondicional cuando falta `expected`, aun si `child.poll()` confirma que el hijo ya salió y no hay grupo que limpiar (`1122–1127`). Esto convierte el código de salida original en `1`.

   La suite observó cuatro regresiones de esta clase: `QueueTests.test_fifo_non_overlap_and_failure_exit_code`, `test_timeout_kills_descendants_and_releases_slot`, `test_cancel_running_and_waiting_jobs` y `test_stale_owner_does_not_block_next_job` fallaron porque los comandos `pass` posteriores devolvieron `1` en lugar de `0` (`scripts/test_recursos.py:126`, `141`, `155`, `161`). La suite completa terminó `FAILED (failures=4)`, 356 pruebas en 106.426 s; registro en `evidence/python-tests.txt`.

## Evidencia ejecutada

- Copia aislada con mutación del gate: `test_defer_or_unknown_never_spawns_and_persists_exit_75` → falla con `AssertionError: child spawned` para defer y unknown.
- Copia aislada con metadatos de proceso y `os.kill` simulados → registró SIGKILL al PID con `start` reciclado distinto del esperado.
- Suite Python completa ejecutada por el agente coordinador → 356 pruebas, 4 fallos en los comandos `pass` posteriores.
- No inicié procesos de producto, no señalicé procesos reales, no compilé, no instalé y no modifiqué la fuente canónica. Solo añadí este informe solicitado.

## Corrección necesaria

- Rechazar la identidad inicial cambiada sin depender de que `child.poll()` siga vivo. Nunca adoptar como propios miembros actuales de PGID/SID si no se pudo validar la identidad de lanzamiento esperada.
- Tratar como cleanup exitoso el caso sin identidad esperada cuando el hijo ya terminó y no quedan descendientes propios verificables; mantener error si un hijo vivo no se puede validar o limpiar.
- Añadir regresiones deterministas para ambos casos, y repetir la suite completa antes de reevaluar US001.
