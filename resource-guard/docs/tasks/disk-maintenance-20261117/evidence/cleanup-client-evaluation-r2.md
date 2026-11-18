# Evaluación de US003, cliente de limpieza, R2

**EVALUATOR_APPROVED** · Las correcciones de AC4 y AC5 resuelven los dos fallos de R1. El alcance es el cliente congelado y sus interfaces de prueba.

## Evidencia

- **28/28 pruebas del cliente, 6,023 s.** Corrí `test_resource_disk_cleanup` con `nice -n 15`, Python sin bytecode y límite externo de 120 s. La integración temporal usó el Storage real, cortó la respuesta 202, consultó la operación por GET y eliminó una vez cada hijo aprobado en generaciones separadas. Pasaron las comprobaciones del plist y del empaquetado con archivos de prueba. [Suite](../../../../scripts/test_resource_disk_cleanup.py).
- **7/7 métodos correctivos, 1,416 s.** El caso ambiguo cubrió siete variantes, incluidos 507, corte de respuesta, 409 sin evidencia, booleano sustituido por entero, fase inválida, plan ajeno y motivo desconocido. La intención persistió y la siguiente ejecución hizo exclusivamente GET. Con un 409 explícito y válido, el rechazo cerró la intención y guardó el aplazamiento sin iniciar el enfriamiento. [Casos HTTP](../../../../scripts/test_resource_disk_cleanup.py#L118).
- **Rechazo independiente con Storage real en estado temporal.** Abrí un listener HTTP de fixture y cambié el respaldo a activo justo al entrar a `/execute`. Storage respondió 409 con `accepted: false`, `phase: "preacceptance"`, `plan_id` coincidente y `reason: "backup_active"`. Observé un solo POST de ejecución, cero GET de conciliación y cero operaciones aceptadas. El archivo de prueba conservó su contenido. Una instancia nueva leyó el recibo `deferred / backup_active`, con pendiente y enfriamiento en `null`. [Guarda del cliente](../../../../scripts/resource_disk_cleanup.py#L787).
- **Activación reintentable después de ENOSPC.** Inyecté interrupciones antes y después de escribir cada uno de `activation.json`, `run.json` y `approval.json`. También hice fallar el `fsync` real del directorio tras los renombres de `run.json` y `approval.json`. En los ocho casos el reintento aceptó el digest exacto. En la matriz de seis posiciones, una instancia nueva rechazó el digest anterior y conservó el último recibo y el enfriamiento. Un marcador de transacción con digest alterado bloqueó el reintento y permitió revocar la aprobación. La suite comprobó además cancelación interrumpida, primera activación cancelada y discrepancia de generación sin prueba de transacción. [Recuperación y revocación](../../../../scripts/resource_disk_cleanup.py#L469).
- **Tres mutaciones detectadas.** En copias aisladas, exigir `accepted: true`, aceptar 507 como rechazo definitivo y volver a bloquear el reintento de una generación parcialmente escrita hicieron fallar sus casos dirigidos. El tercer caso falló en el reintento exacto con `invalid_state`.

## Alcance pendiente

El despacho normal de CLI, la cola real con ese despacho y el listener del bundle requieren la integración de US003. El empaquetado de prueba no verificó firma criptográfica. Esta evaluación usó archivos temporales y listeners locales de fixture. La activación autorizada y la primera limpieza real siguen pendientes.

SHA-256 del cliente `c62be656eccb079968797e79c002192945cd78487d1d4d4ffab6867de7621ec2`. SHA-256 de la suite `3cd18f46df1bb4fef08becb8400d7834b0b109275f1edf0dad5cfa7ab44c4435`.
