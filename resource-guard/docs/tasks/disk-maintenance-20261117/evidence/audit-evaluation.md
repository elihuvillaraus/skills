# Evaluación independiente de US001

**EVALUATOR_REJECTED · P0**. Dos casos del contrato fallaron con archivos temporales propios y sin ejecutar `launchctl` real.

## Fallos reproducidos

1. **El XML corrupto interrumpe la auditoría.** Un hijo Python propio emitió `b'<plist version="1.0"><dict><key>Running</key><date>bad</date></dict></plist>'` por stdout. Se ejecutó `audit.main(['auditar', '--json'], state)`, pasando el comando del hijo a `backup_sample`. `plistlib` lanzó `AttributeError: 'NoneType' object has no attribute 'groupdict'`. La excepción escapó de `backup_sample` y de la CLI. El historial no se creó. El sensor debe devolver `status=unknown`, `reason=invalid_plist` y permitir que continúe la auditoría. Incorporar este caso a las pruebas de XML corrupto.
2. **El instalador puede entregar a `bootstrap` un plist con otra etiqueta.** Llamar `install_job` con un destino dentro de un directorio temporal privado y un `launchctl` simulado. Hacer que `print` indique ausente. Durante `enable`, mover sobre el destino un plist temporal de modo `0600` cuyo `Label` sea `independent.fixture.unrelated`. En `bootstrap`, leer el plist desde el argumento de ruta. La simulación leyó `independent.fixture.unrelated` y el instalador reportó éxito. `install_job` verifica antes de `enable` y entrega una ruta absoluta que puede designar otro archivo. El flujo debe vincular la llamada de `bootstrap` con el plist verificado y rechazar la sustitución.

## Comprobaciones ejecutadas

- Pasaron 28 pruebas en 0.462 s con `nice -n 15`, `python3 -B` y límite externo de 60 s. Selección desde `scripts/`: `test_resource_disk_audit`, `test_recursos.IdentityReadTests`, `test_resource_capacity.CapacityTests` y `test_resource_capacity.CLIAndQueueTests.test_capacity_cli_does_not_take_snapshot_or_inventory`.
- Una copia aislada cambió `CRITICAL_PERCENT` de 90 a 91. La prueba `AuditTests.test_bytes_distinguish_apfs_free_and_available_and_exact_thresholds` falló con `'warning' != 'critical'` al llegar al 90 % exacto. El original permaneció intacto.
- Las pruebas confirmaron la fórmula de ocupación y los umbrales, las métricas separadas de Docker.raw, el rechazo de enlaces y tipos irregulares, el booleano del XML capturado, el límite de salida y la terminación de hijos propios. El historial persistió en el directorio de la prueba con modos `0700` y `0600`, conservó las fechas de la última lectura válida y se limitó a 120 muestras. El segundo proceso devolvió 75 bajo bloqueo y los casos de estado inválido y error de `fsync` produjeron error. La instrumentación confirmó la salida periódica silenciosa y la ausencia de comandos ajenos a los sensores. La publicación exclusiva preservó un plist que ganó la carrera y reutilizó el idéntico.
- Alcance verificado mediante CLI, archivos temporales y simulaciones. La suite completa, el servicio residente y la instalación real quedan fuera de esta evaluación.
