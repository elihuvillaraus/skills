# Reevaluación independiente de US001, segunda iteración

**EVALUATOR_REJECTED · P0 US001 R2**. Las dos correcciones de la primera evaluación pasan. La nueva gestión del directorio temporal puede borrar un archivo ajeno al detectar que el directorio fue sustituido.

## Fallo reproducido

1. Crear el plist canónico y el área temporal dentro de un directorio de prueba. Simular `launchctl print` con código `1`.
2. En el callback de `enable`, mover el directorio temporal recién creado a otra ubicación. Crear un directorio distinto con modo `0700` en su ruta anterior y escribir `unrelated-fixture.txt` con el contenido `keep unrelated fixture`. Devolver `0`.
3. Verificar que `install_job` lanza `OSError: El directorio temporal del plist cambió durante la instalación.`. Las únicas llamadas simuladas son `print` y `enable`.
4. Al retornar, el plist canónico y el temporal movido conservan los bytes esperados. El directorio de reemplazo y su archivo ajeno desaparecieron.

La comprobación detecta el cambio de identidad, pero la salida de `TemporaryDirectory` limpia recursivamente por la ruta original. En el caso reproducido esa ruta designa el reemplazo. El criterio de preservar archivos ajenos requiere que se retire únicamente el temporal propio y que se conserve el reemplazo. Una prueba de regresión debe verificar tanto la ausencia de `bootstrap` como la supervivencia del archivo ajeno.

## Comprobaciones que pasaron

- Pasaron 30 pruebas en 0.643 s con `nice -n 15`, `python3 -B` y un límite de 60 s. Selección desde `scripts/`: `test_resource_disk_audit`, `test_recursos.IdentityReadTests`, `test_resource_capacity.CapacityTests` y `test_resource_capacity.CLIAndQueueTests.test_capacity_cli_does_not_take_snapshot_or_inventory`.
- Un hijo Python emitió el XML con `<date>bad</date>`. `auditar --json` terminó con código `0`, registró `unknown` con `invalid_plist` y conservó la última lectura válida completa en `audit.json`. El XML capturado de Time Machine pasó por otro hijo propio y produjo `active`.
- Al sustituir durante `enable` el plist canónico por otro de distinta etiqueta, el instalador conservó el reemplazo y omitió `bootstrap`. También rechazó la sustitución del directorio padre cuando el nuevo plist tenía bytes idénticos. En una prueba separada, una sustitución en el momento de `bootstrap` dejó el reemplazo intacto y entregó al simulador los bytes auditados desde el directorio `0700` y archivo `0600` temporales.
- Una copia aislada sustituyó `except AttributeError` por `except ZeroDivisionError`. La prueba del XML malformado falló con `AttributeError: 'NoneType' object has no attribute 'groupdict'`. El proceso verificó que importaba la copia y que el original siguió byte por byte intacto.

Las pruebas usaron archivos temporales propios e invocaciones simuladas de `launchctl`. La instalación y la persistencia de un servicio real quedan fuera del alcance de esta evaluación.
