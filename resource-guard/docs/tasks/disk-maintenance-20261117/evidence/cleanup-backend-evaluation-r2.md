# Evaluación independiente de US002 R2

**EVALUATOR_REJECTED · AC3.** AC1 y AC2 pasaron la evaluación dirigida. Un registro programado con marcador privado ausente puede pasar como manual y permitir otra purga, aunque el diario conserve el identificador público del plan pendiente.

## Fallo reproducido en AC3

1. Acepté una operación programada sobre un árbol desechable y persistí el checkpoint real `purge_intent` sin iniciar el trabajador.
2. En el diario del fixture eliminé solo la clave `_maintenance`. El registro conservó `plan_id == _plan`, un identificador público que el escritor solo añade a las operaciones programadas. Moví el árbol del fixture para simular ausencia en la ruta original.
3. El constructor de Recovery cargó el diario con `corrupt=None`. La consulta por `plan_id` devolvió 404. Tras crear otro árbol desechable en esa ruta y darle una propuesta nueva, Recovery autorizó y ejecutó una operación con `complete / applied`. El árbol movido quedó intacto.
4. En un fixture separado eliminé solo `_approval` del registro programado. Recovery también cargó ese diario con `corrupt=None`. Repetir la aceptación con el mismo ID, nonce y confirmación alcanzó `KeyError('_approval')`.

El lector decide el tipo de operación por presencia de `_maintenance` y valida la coherencia de `plan_id` solo dentro de la rama programada. La aceptación duplicada usa el objeto `_approval` sin que la carga garantice que existe. La reparación debe detectar ambos registros incompletos durante la carga y hacer que el diario bloquee las mutaciones. [Carga del diario](../../../../scripts/resource_storage.py#L1247) · [Validación programada](../../../../scripts/resource_storage.py#L1310) · [Aceptación duplicada](../../../../scripts/resource_storage.py#L1568) · [Escritura del registro programado](../../../../scripts/resource_storage.py#L1607)

### Reproducción mínima

Desde `scripts/`, con `PYTHONDONTWRITEBYTECODE=1 nice -n 15 python3 -B`:

```python
import json
import signal
from test_cleanup_backend import CleanupBackendTests, storage

signal.alarm(120)
f = CleanupBackendTests()
f.setUp()
try:
    f.approve()
    service = f.service()
    old = f.plan(service)
    f.pending(old)
    accepted = f.accept(service, old, start=False)
    engine = service._recovery
    operation = engine.operations[accepted["operation_id"]]
    engine._checkpoint(operation, operation["_targets"][0], "purge_intent")
    journal = f.state / "storage/recovery.json"
    data = json.loads(journal.read_text())
    saved = data["operations"][accepted["operation_id"]]
    assert saved["plan_id"] == saved["_plan"]
    del saved["_maintenance"]
    journal.write_text(json.dumps(data))
    f.target.rename(f.home / "old-moved")

    restarted = f.service()
    print("corrupt:", restarted._recovery.corrupt)
    try:
        f.get(restarted, old)
    except storage.StorageError as error:
        print("consulta anterior:", error.status)

    f.target.mkdir()
    (f.target / "new").touch()
    f.approve()
    outcome = f.execute(restarted, f.plan(restarted))
    print(outcome["state"], outcome["effect_status"], f.target.exists())
finally:
    f.doCleanups()
```

Salida observada en R2:

```text
corrupt: None
consulta anterior: 404
complete applied False
```

## Evidencia de AC1 y AC2

- APFS insensible a mayúsculas en macOS 27.0. El hijo renombrado de `.next` a `.NEXT` tras el listado y antes del primer `stat` se rechazó con `invalid_scope`. Repetí el cambio después de abrir el FD y completar el cotejo de identidad. El descriptor reportó `.next` antes de renombrar y `.NEXT` después. Ambos rechazos preservaron el archivo y cerraron el FD, comprobado por `EBADF`. Un fallo inyectado `EOPNOTSUPP` al leer la ruta del FD del hijo dio el mismo rechazo y cierre.
- Tras el primer `unlink` del receptor, renombré `nested` a `NESTED`. La operación dio `partial / unknown`, conservó tres archivos del receptor y omitió `rmdir`. Repetí con un receptor que quedó vacío después del primer efecto y con un traslado a otro padre. Ambos directorios vacíos se conservaron.
- Tras el primer `unlink` en la raíz programada, renombré `projects` a `PROJECTS` por encima del padre del proyecto. Solo ocurrió ese efecto y quedaron cuatro archivos. Renombrar la raíz `target` a `TARGET` dio el mismo resultado con archivos pendientes y preservó la raíz cuando quedó vacía.
- El flujo programado completó en APFS con el ancestro `café` creado en NFC y aprobado en NFD. Un alias de mayúsculas se rechazó. Para el firmlink del fixture, confirmé identidad real entre el árbol bajo `/private` y su vista bajo `/System/Volumes/Data`. Al simular la segunda grafía en la respuesta de `F_GETPATH`, el verificador aceptó el mismo inode y rechazó un inode ajeno y un alias de mayúsculas. Verifiqué por separado ausencia bajo una consulta simulada sensible a mayúsculas con un hermano `.NEXT` intacto.
- Cuatro copias desechables, una mutación por copia, dieron cuatro fallos de aserción. Al quitar el cotejo de grafía tras abrir el hijo faltó `PolicyError`. Al quitar el cotejo del receptor antes de `unlink` ocurrieron cuatro borrados del receptor donde se esperaba uno. Al quitar el cotejo del directorio por eliminar antes de `rmdir`, el vaciado y borrado devolvieron `complete / applied`. Al quitar el cotejo del FD final antes de invocar el mutador, `purge_entry` llegó a invocarse. La mutación aislada de la comprobación de grafía del padre siguió verde en el escenario de ancestro durante la purga porque el cotejo completo del receptor detectó el mismo cambio.

## Evidencia restante de AC3

- 38 pruebas dirigidas sin saltos en Python 3.14.8, 4.839 s. Ejecutadas en prioridad 15, con bytecode deshabilitado y límite de 120 s. [Pruebas del backend](../../../../scripts/test_cleanup_backend.py) · [HTTP real del fixture](../../../../scripts/test_resource_storage_http.py#L270)
- Las dos pruebas HTTP desconectaron el POST sin leer su 202 y arrancaron otro panel de fixture sobre el mismo estado. El competidor simultáneo en otro puerto se retiró antes de crear Recovery. El reinicio en `planned` devolvió el mismo ID en `failed / none`. Con `purge_intent` y el hijo ausente devolvió el mismo ID en `partial / unknown`. Las pruebas confirmaron preservación del fixture y respuestas equivalentes por los dos identificadores. Pasaron también el orden de fsync del padre, fallo de fsync, ENOSPC, límite del diario, JSON ilegible, plan duplicado y negociación mínima con historial grande.
- El SHA-256 coincide con la revisión evaluada en los tres archivos: `18a71e511b246b04e5228c5e301a2408156369af5e3f980e46638ad609b831d7` en `resource_cleanup_policy.py`, `bf43702644d732230bc67a4c967819ac4a3abac4da557ad3a5e04f6c178f3f37` en `resource_storage.py` y `0d9aecccb110fdcf7cd433f2da7976baa915e1959b2ca7e643786fbc6fd07929` en `test_cleanup_backend.py`.

## Recibo

- **Criterios** · AC1 y AC2 pasan la evaluación dirigida. AC3 falla al aceptar un diario ambiguo.
- **Evidencia** · 38 pruebas verdes, cuatro controles de mutación rojos y dos daños semánticos de diario reproducidos con fixtures.
- **Riesgo** · Alto. La ambigüedad puede desaparecer de la consulta por plan y dejar pasar una purga posterior.
- **Vuelta atrás** · Las pruebas y las mutaciones se confinaron a fixtures desechables. La revisión solo añadió esta evidencia al proyecto.
