# Reevaluación independiente de US001, tercera iteración

**EVALUATOR_APPROVED · P0 US001 R3.** La sustitución del directorio de preparación se rechaza, se omite `bootstrap` y se conservan los archivos ajenos y los dos plists propios de la prueba.

## Evidencia

- Pasaron 31 pruebas en 0.821 s con `nice -n 15`, `python3 -B` y un límite de 60 s. Selección desde `scripts/`: `test_resource_disk_audit`, `test_recursos.IdentityReadTests`, `test_resource_capacity.CapacityTests` y `test_resource_capacity.CLIAndQueueTests.test_capacity_cli_does_not_take_snapshot_or_inventory`.
- La prueba del fallo de R2 movió el directorio preparado en el callback simulado de `enable` y puso un archivo centinela en el reemplazo. El instalador rechazó el cambio, realizó solo `print` y `enable`, y conservó el centinela, el plist canónico y el temporal original. Una variante independiente añadió al reemplazo un plist de bytes idénticos y confirmó el mismo resultado y la conservación de ambos directorios.
- Otra prueba independiente reemplazó el plist preparado por un nuevo inodo de bytes idénticos. El instalador notificó `El plist preparado cambió durante la instalación.`, conservó el original movido y omitió `bootstrap`.
- Una mutación aislada quitó la comparación de huellas del plist preparado y mantuvo la validación por bytes. El escenario anterior pasó con la copia original y falló con la mutación al registrar `Unexpected mocked launchctl calls: ['print', 'enable', 'bootstrap']`. El original del repositorio conservó sus bytes.
- En el camino exitoso, `bootstrap` simulado recibió solo el plist de la etiqueta nueva desde un directorio `0700` y archivo `0600`. La fuente persistió en `maintenance` con los bytes verificados y una segunda ejecución con el servicio simulado como activo reusó la instalación sin crear otra fuente. También pasaron las regresiones del XML malformado y la sustitución del plist canónico.

El instalador conserva la fuente privada de cada preparación, incluso tras un intento fallido. Esta aprobación cubre la auditoría pasiva mediante fixtures y comandos simulados. La instalación, el arranque del servicio real y su comportamiento en la siguiente sesión requieren verificación local por separado.
