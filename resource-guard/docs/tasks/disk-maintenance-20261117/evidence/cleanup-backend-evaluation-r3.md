# Evaluación independiente de US002 R3

**EVALUATOR_REJECTED · AC3.** Los dos daños originales de R2 ya bloquean los efectos. Un cambio aislado del checkpoint todavía permite publicar `failed / none` después de un borrado. Si se pierden los dos marcadores de modo, el diario aún admite como manual un registro con evidencia exclusiva del modo programado. Ambos casos permitieron una purga posterior en un fixture.

## Fallos reproducidos

Interrumpí el trabajador real justo después del primer `unlink` de un archivo desechable. El directorio seguía presente y el archivo ya no existía. Leí de disco el registro `running / purge_intent` con `results[0].status == "failed"` y `results[0].reason == null`. Probé cada daño en un fixture independiente.

- **Un solo campo.** Cambié `_targets[0].checkpoint` de `purge_intent` a `failed`. Recovery cargó con `corrupt=None` y publicó el mismo plan como `failed / none`, con motivo nulo. Tras recrear el directorio con otro archivo desechable y emitir una nueva autorización, ejecutó otra purga con `complete / applied`. La validación regenera el mismo resultado público para los dos checkpoints. En el flujo real, el escritor siempre pasa un motivo de tipo texto al persistir `failed`. El resultado público por sí solo pierde esa distinción. [Validación de checkpoints](../../../../scripts/resource_storage.py#L1377) · [Derivación de resultados](../../../../scripts/resource_storage.py#L1722) · [Escritura de negativa](../../../../scripts/resource_storage.py#L1861)
- **Pérdida de marcadores.** Eliminé las claves `_maintenance` y `plan_id`. La cadena conservó `permissions` en cada ancestro, un campo que solo guarda el plan programado. La fila también conservó su selección exclusiva `["purge_generated"]`. Recovery cargó con `corrupt=None`, devolvió 404 para el antiguo `plan_id` y ejecutó otra purga con `complete / applied`. La detección de modo no contrasta la forma de la evidencia del plan. [Detección de modo](../../../../scripts/resource_storage.py#L1266) · [Escritura de la evidencia](../../../../scripts/resource_storage.py#L1470)

### Reproducción

Ejecutar desde `scripts/` con `TMPDIR` físico bajo `/private/var`, `PYTHONDONTWRITEBYTECODE=1` y `nice -n 15 python3 -B`. El fixture crea y retira su propio árbol temporal.

```python
import json
import os
import signal
import time
from unittest import mock
from test_cleanup_backend import CleanupBackendTests, storage

signal.alarm(120)
for case in ("checkpoint", "mode"):
    fixture = CleanupBackendTests()
    fixture.setUp()
    try:
        fixture.approve()
        service = fixture.service()
        plan = fixture.plan(service)
        fixture.pending(plan)
        accepted = fixture.accept(service, plan, start=False)
        ident = accepted["operation_id"]
        unlink = os.unlink

        def interrupt_after_unlink(name, *args, **kwargs):
            unlink(name, *args, **kwargs)
            if name == "fixture":
                raise SystemExit

        with mock.patch.object(storage.os, "unlink", side_effect=interrupt_after_unlink):
            try:
                service._recovery._run(ident, time.monotonic() + 60)
            except SystemExit:
                pass

        assert fixture.target.is_dir() and not (fixture.target / "fixture").exists()
        journal = fixture.state / "storage/recovery.json"
        document = json.loads(journal.read_text())
        record = document["operations"][ident]
        target = record["_targets"][0]
        assert (record["state"], target["checkpoint"]) == ("running", "purge_intent")
        assert record["results"][0]["reason"] is None
        if case == "checkpoint":
            target["checkpoint"] = "failed"
        else:
            del record["_maintenance"]
            del record["plan_id"]
            assert "permissions" in target["evidence"]["chain"][-1]
            assert target["row"]["supported_operations"] == ["purge_generated"]
        journal.write_text(json.dumps(document))
        fixture.target.rename(fixture.home / "moved-after-effect")

        restarted = fixture.service()
        print(case, "corrupt:", restarted._recovery.corrupt)
        try:
            old = fixture.get(restarted, plan)
        except storage.StorageError as error:
            print("old:", error.status)
        else:
            print("old:", old["state"], old["effect_status"], old["results"][0]["reason"])
        fixture.target.mkdir()
        (fixture.target / "new").touch()
        fixture.approve()
        new = fixture.execute(restarted, fixture.plan(restarted))
        print("new:", new["state"], new["effect_status"], fixture.target.exists())
    finally:
        fixture.doCleanups()
```

```text
checkpoint corrupt: None
old: failed none None
new: complete applied False
mode corrupt: None
old: 404
new: complete applied False
```

## Comprobaciones aprobadas

- Ejecuté 41 pruebas dirigidas sin saltos en macOS 27.0 sobre APFS insensible a mayúsculas y Python 3.14.8. Duraron 1.760 s. Incluyeron los cambios de grafía del hijo después del listado, del receptor durante la purga, del directorio vacío antes de `rmdir` y del ancestro, además de firmlinks, normalización Unicode y fallo al consultar la ruta de un descriptor. Repetí el control del FD final en una copia temporal quitando solo su llamada de validación. La prueba falló con `Expected 'purge_entry' to not have been called. Called 1 times.` [Pruebas del backend](../../../../scripts/test_cleanup_backend.py) · [Control del FD final](../../../../scripts/test_cleanup_backend.py#L370)
- Reproduje ambos casos de R2 en otro proceso de evaluación. Quitar solo `_maintenance` o solo `_approval` dio `invalid_state` con 503 en la consulta, 409 en la reaceptación y 409 al iniciar otro análisis. El diario retuvo los mismos bytes, no arrancó un trabajador y ambos archivos testigo se conservaron. Pasaron las pruebas HTTP con dos puertos y pérdida del 202. `planned` recuperó el mismo ID en `failed / none`; `purge_intent` con hijo ausente recuperó ese ID en `partial / unknown`. Pasaron también el orden de fsync del padre, el fallo de fsync, ENOSPC, el diario lleno, los planes duplicados y la negociación con historial superior a 1 MiB. [Pruebas HTTP de mantenimiento](../../../../scripts/test_resource_storage_http.py#L270)
- Reinicié con registros reales en cinco estados adicionales. `complete / purge_done` y `running / purge_done` devolvieron `complete / applied`. `failed / failed` y `running / failed` devolvieron `failed / none` con el motivo escrito por el trabajador. `cancelled / planned` devolvió `cancelled / none`. En todos los casos se conservó el ID, un segundo reinicio devolvió el mismo cuerpo y ningún reinicio arrancó un trabajador.
- Los dos controles manuales de respuesta y cancelación mientras la aceptación espera I/O pasaron juntos en 0.040 s. La prueba de aceptación concurrente exige que la consulta y cancelación demoren menos de 0.15 s y que ambos envíos recuperen un solo ID. [Regresiones manuales](../../../../scripts/test_resource_recovery_review.py#L35) · [Aceptación concurrente](../../../../scripts/test_resource_recovery_review.py#L87)

SHA-256 verificados para la revisión congelada.

- `resource_cleanup_policy.py` · `18a71e511b246b04e5228c5e301a2408156369af5e3f980e46638ad609b831d7`
- `resource_storage.py` · `4137b35f5ea700083a40939836a737cc1c38bc18fdf3d0341229a4221e81453b`
- `test_cleanup_backend.py` · `7cbfdc401367ae4d56e353eb1ff55704104bf081c3d52c156d90ab98070d14ef`
- `test_resource_storage_http.py` · `9d4c693790e23b0d7a8b6b916dba1520b688383be6c8702f82353c61569ad397`

## Recibo

- **Criterios** · AC1 y AC2 pasan. AC3 falla en la validación de modo y en la prueba de ausencia de efecto tras leer un diario inconsistente.
- **Evidencia** · 41 pruebas dirigidas verdes, dos controles manuales verdes en una ejecución dedicada, un control de mutación rojo y dos fallos de diario observados con el escritor y los archivos reales del fixture.
- **Riesgo** · Alto. El motor puede descartar una operación incierta y habilitar otra purga.
- **Vuelta atrás** · La revisión agregó este informe. Los efectos se limitaron a fixtures desechables y el código canónico quedó intacto.
