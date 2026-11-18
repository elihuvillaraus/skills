# Evaluación independiente de US002 R4

**EVALUATOR_APPROVED · AC1, AC2 y AC3.** Recovery bloqueó las cuatro corrupciones observadas en R2 y R3, conservó los bytes del diario y preservó el objetivo de reemplazo. Pasaron los reinicios con pérdida de respuesta y la compatibilidad con diarios manuales del motor 0.8.0.

## Diario programado

Ejecuté cada corrupción en un fixture distinto. El escritor aceptó de forma durable, persistió `running / purge_intent` y efectuó el primer `unlink` real. Interrumpí el trabajador inmediatamente tras ese syscall y confirmé que el archivo ya no existía, que el directorio seguía presente y que el resultado del diario tenía motivo nulo. Cada caso cambió solamente los campos indicados, conservando el digest original.

- R3 · Cambiar `_targets[0].checkpoint` de `purge_intent` a `failed`.
- R3 · Quitar `_maintenance` y `plan_id` simultáneamente.
- R2 · Quitar solo `_maintenance`.
- R2 · Quitar solo `_approval`.

Antes de reiniciar moví el directorio interrumpido, recreé el objetivo con un archivo testigo y emití una aprobación nueva en el fixture. Para los cuatro casos, la consulta por plan devolvió 503, repetir la aceptación devolvió 409 y otro análisis programado devolvió 409. Los tres diagnósticos dieron `invalid_state`. Recovery conservó los bytes exactos y los dos testigos, sin iniciar trabajador. La consulta alternativa por `operation_id` conserva el 404 cuando el diario no admite cargar la operación. [Carga del diario](../../../../scripts/resource_storage.py#L1255) · [Consulta por plan](../../../../scripts/resource_storage.py#L2112)

En una copia temporal quité únicamente la comparación del digest durante la lectura. La prueba de alteración de `volumes_before` falló con `AssertionError: StorageError not raised`. El control confirma que la suma comprobada cubre evidencia pública que no interviene en la validación del checkpoint. [Control de corrupción](../../../../scripts/test_cleanup_backend.py#L839)

## Reinicio y compatibilidad

- Ejecuté 49 pruebas dirigidas en 1.733 s, sin saltos, en Python 3.14.8, con `TMPDIR` físico, prioridad 15, bytecode deshabilitado y límite de 120 s. Incluyeron los cambios de grafía del hijo, del receptor y del ancestro en APFS, la normalización Unicode, los descendientes protegidos, la sustitución del FD final, la revocación y el reloj atrasado. [Pruebas de Almacenamiento](../../../../scripts/test_cleanup_backend.py)
- En dos pruebas del panel real, cerré el cliente sin leer el 202 y reinicié el panel sobre el mismo estado. Otro panel simultáneo en puerto distinto se retiró antes de cargar Recovery. El mismo `operation_id` volvió como `failed / none` en `planned` y como `partial / unknown` en `purge_intent`, con ausencia del hijo en su ruta original. Pasaron también `purge_done` antes del terminal, negativa antes del efecto, cancelación, fsync del padre previo a `purge_done`, fallo de fsync, ENOSPC, límite del diario y detección de planes duplicados. [Corte HTTP](../../../../scripts/test_resource_storage_http.py#L270) · [Checkpoints durables](../../../../scripts/test_cleanup_backend.py#L919)
- Pasaron los dos controles de consulta y cancelación manuales durante la aceptación bloqueada. La aceptación concurrente mantuvo la aserción original de menos de 0.15 s y los dos envíos devolvieron un solo ID. [Concurrencia manual](../../../../scripts/test_resource_recovery_review.py#L35) · [Aceptación concurrente](../../../../scripts/test_resource_recovery_review.py#L87)
- Verifiqué byte a byte que la fuente congelada anterior a P1 coincide con el módulo instalado de Recursos 0.8.0. Ejecuté esa fuente contra el proyecto de prueba para generar un diario v1 con una purga manual completada y otra aceptada en cola. En dos reinicios de R4, la operación completada mantuvo el cuerpo original, la operación en cola mantuvo la consulta y cancelación con el resultado de recuperación previo a la mutación, el diario conservó los bytes y el archivo testigo siguió intacto. La siguiente aceptación escribió v2 con digest verificado y los tres registros manuales. Otro reinicio conservó las respuestas, sin reejecutar operaciones. Pasó también el fixture del autor con recibo de papelera conservado. [Fuente anterior a P1](../baseline/p1/scripts__resource_storage.py.before) · [Prueba con recibo](../../../../scripts/test_cleanup_backend.py#L1018)

SHA-256 verificados.

- `resource_storage.py` · `8d4c34c692bf4c70b4752b3a2252e60ac3a6bae5d37e9bf66eefe32b358549b6`
- `resource_cleanup_policy.py` · `18a71e511b246b04e5228c5e301a2408156369af5e3f980e46638ad609b831d7`
- `test_cleanup_backend.py` · `b174a0d579f574216cd006979ce34809b682033edf67d8257d12fe5157c35281`
- `test_resource_storage_http.py` · `84dc360cc66749affdf91c7cb6c3d383b5ef29518c2b38b2b5cabdad10c064ef`
- Fuente v1 de Recursos 0.8.0 · `4e1a529e3bc6b8f1c261125c5361f88df9c0fa0d5c1c1b1c88c1b1763dafb5f2`

## Recibo

- **Criterios** · AC1, AC2 y AC3 aprobados en la evaluación dirigida del backend.
- **Evidencia** · 49 pruebas verdes, cuatro corrupciones reproducidas tras un `unlink` real, migración v1 a v2 verificada y un control de mutación rojo.
- **Riesgo** · La prueba cubre el backend de fixture. La regresión completa y el listener del paquete nuevo corresponden a integración.
- **Vuelta atrás** · Los efectos y la mutación de control ocurrieron en fixtures temporales. La única escritura en el proyecto de esta revisión fue este informe.
