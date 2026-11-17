# US001 — traspaso de corrección R2
2026-11-17. Fuente /Users/elihuvillaraus/.agents/skills/resource-guard. Iteración1 Luna implementó scripts/resource_capacity.py, scripts/test_resource_capacity.py, scripts/recursos.py, native/build.py. No reanudar autor antiguo.

Estado:15targeted verdes informados; rootreal capacidad75 y ejecutar75/statusdeferred sinchild_pid. Suite completa Python356tests en106.4s:4fallos en QueueTests(test_cancel_running_and_waiting_jobs, test_fifo_non_overlap_and_failure_exit_code, test_stale_owner_does_not_block_next_job, test_timeout_kills_descendants_and_releases_slot), todoscodigo1vs0. Evidencia evidence/python-tests.txt. Swift77verdes y mutaciónfrescura roja; sourceUI terminada, visualpendiente porload>18.

Evaluador independiente reprodujo2fallos:
1) stop_group expected=None devuelveerrorinclusoconchildreaped/grupovacío; los comandos muy breves no permiten capturar identidad porpsporque filtra zombies. Pierden salida0/7 y se marcan cleanup_failed1. No devolver éxito ante grupo aún presente/no verificable.
2) PGID/SIDreciclados: child.poll devuelve0, expected.start='original-start', process_row retorna mismoPID/PGID/SIDpero start='replacement-start'. Se omite rechazo de identidad cambiada en elif child.poll isNone; observe adopta nueva sesión en owned y termina enviandoSIGKILL. Reproducción solo con mocks no señales reales. Rechazar nuevo inicio incluso cuando childyaexited; no adoptar grupo reutilizado sin ancla de identidad de lanzamiento.

Corregir raízmínima, testsque fallenprimero y pasendespués; no editar test_recursos.pyparaocultarfallos. Nuevos tests en test_resource_capacity.py, con fixturespropias/inventariofallido o vacío/raízrápida/identidadreciclada, sin tocar sesionesreales. Ampliar cobertura per-coretimestamp/gap y señal duranteadmisión si falta del contrato; no alcance nuevo.

Comandos: python3-B-munittest discover-s scripts-p test_*.py con timeout300,nice15(raízcorrerácompleta tras corrección); target scripts.test_resource_capacity y scripts.test_recursos.QueueTests con timeout120, estadohijospropios. Fuente congelada excepto corrector. Baselinesantesdetarea en baseline/. No app instalada ni motor1852 modificados. No build/push/commit. Máquina load21–31/18: no renders ni compilar.
