# Recovery · Traspaso de integridad del diario programado

## Estado congelado

La revisión independiente rechazó AC3 de R3. Se conservan el código, las 223 pruebas dirigidas del autor y las 41 pruebas del evaluador. Estas últimas incluyen APFS, pérdida de 202 en `planned` y `purge_intent`, rechazo de las omisiones individuales observadas en R2 y la consulta y cancelación manuales durante el fsync de aceptación. La regresión global y un paquete apto para relevo siguen pendientes. [Evidencia R3 y código de reproducción](evidence/cleanup-backend-evaluation-r3.md)

- `resource_storage.py` · `4137b35f5ea700083a40939836a737cc1c38bc18fdf3d0341229a4221e81453b`
- `resource_cleanup_policy.py` · `18a71e511b246b04e5228c5e301a2408156369af5e3f980e46638ad609b831d7`
- `test_cleanup_backend.py` · `7cbfdc401367ae4d56e353eb1ff55704104bf081c3d52c156d90ab98070d14ef`
- `test_resource_storage_http.py` · `9d4c693790e23b0d7a8b6b916dba1520b688383be6c8702f82353c61569ad397`

## Invariantes pendientes

- **Un efecto incierto debe seguir incierto tras reiniciar.** La prueba concreta inicia un `unlink` real en un árbol propio, captura el `purge_intent` durable y cambia solo el checkpoint a `failed`. El resultado público de ambos checkpoints coincide cuando la razón es nula. Recovery cargó la copia, respondió `failed / none` para el plan anterior y permitió otra purga. Vincular el checkpoint a una representación durable con integridad comprobada y exigir que una negativa probada corresponda a una transición válida del escritor.
- **La identidad de una operación programada debe sobrevivir a una lectura incompleta.** Quitar simultáneamente `_maintenance` y `plan_id` convierte el mismo registro real en un aparente registro manual. Persisten otras diferencias con el escritor manual. Recovery respondió 404 para el plan y permitió otra purga. Los clientes pueden mantener un intento pendiente ante el 404, pero esa defensa no sustituye el bloqueo del servidor ante el diario ambiguo.
- **La operación manual conserva consulta y cancelación con el bloqueo original.** La versión anterior a P1 pasó la prueba concurrente en 0.017 s. R2 falló con 3.009 s. R3 pasó en 0.018 s. Mantener también la consulta programada por plan bajo el bloqueo de aceptación y dependiente del resultado durable. [Prueba de concurrencia](../../../scripts/test_resource_recovery_review.py#L87)

## Enfoque para la siguiente iteración

Evaluar un formato de diario v2 con un digest canónico del payload completo, verificado antes de interpretar marcadores, checkpoints o resultados. Usar el mismo fsync, replace y reserva existentes. Mantener lectura explícita de v1 manual fuera de la variante programada. P1 todavía no se instaló, por lo que los expedientes programados v1 de desarrollo quedan en fixtures y paquetes diagnósticos. En la primera escritura que proceda, persistir el formato nuevo sin truncar registros existentes. La validación semántica de rutas, IDs y estados conserva valor junto al digest. Esta propuesta detecta corrupción accidental y no pretende autenticar un expediente firmado por un adversario que controla el uid.

Criterios de la siguiente evaluación:

1. Ejecutar ambas reproducciones R3 y las dos omisiones R2 sobre registros reales producidos por el escritor. El reinicio debe preservar los bytes dañados, señalar diario corrupto, devolver diagnóstico para el plan y rechazar todo efecto posterior.
2. Probar un v1 manual real creado desde la fuente anterior a P1, incluyendo consulta, cancelación y reinicio. Leerlo intacto y verificar la escritura posterior con el contrato nuevo mediante un fixture.
3. Probar aceptación y corte real del 202 con `planned` y `purge_intent`, `purge_done` durable antes del terminal, rechazo probado antes del efecto, cancelación, resultado parcial y fallos de fsync/ENOSPC. Reiniciar sin otro POST y verificar la coincidencia del plan, la operación y el estado. Mantener R2/R3 APFS y el control de mutación de las guardas.
4. Solo ante dictamen independiente favorable, correr una vez la regresión completa con `TMPDIR` físico (`/private/var/…`), `PYTHONDONTWRITEBYTECODE=1`, Python `-B`, `nice -n 15`, E/S normal y timeout global de 300 s. Preparar una copia firmada en un destino nuevo y verificar el listener y el flujo real de CLI/FIFO en un proyecto Git propio.

## Operación

El paquete `build/Recursos.app` contiene R2 y queda como artefacto diagnóstico. Sus firmas, hashes, listener v1 y contraste con el motor 0.8 ya se probaron. El fixture de integración puede probar la pérdida del 202 antes de enviar cabeceras, por el listener del siguiente paquete y su CLI real. Preparado en `/private/tmp/recursos-p1-qa.JgU4GDHv/verify_fifo.py` en esta máquina. La prueba usa estado aislado, un directorio propio bajo Home y proveedores inyectados de capacidad, respaldo y actividad. [Integración y recibo](evidence/p1-integration-verification.md)

La auditoría P0 está activa. Recursos instalado permanece en 0.8.0 (10). La instalación de P1, la aprobación de una purga real y la decisión sobre Full Disk Access siguen a cargo del agente principal y del dueño.
