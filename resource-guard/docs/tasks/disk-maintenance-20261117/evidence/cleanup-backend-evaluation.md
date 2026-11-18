# Evaluación independiente de US002

**EVALUATOR_REJECTED** · AC1 y AC2. Se observaron tres fallos de grafía literal en el volumen temporal de macOS. AC3 pasó las pruebas seleccionadas de HTTP, persistencia y fallos de escritura.

- `resource_storage.py` · `1b48b8b87bcecb7dae4ddc8b869f97b1d6322cfbb13b8549313030129dfe6632`
- `resource_cleanup_policy.py` · `2b1872021edb41ce9ecbf2719c535420af205958748bf68c42d0200389c6045f`
- `recursos.py` · `5f4f9f242437fdb0eea73f836b73d3e25b14a6099bcb7cd07a14592251cb98c1`

## Fallos reproducidos

1. **La apertura devuelve un alias de mayúsculas tras una carrera.** Después de que `scandir` encontró `.next`, renombré el directorio a `.NEXT` justo antes del primer `stat` por nombre. Las llamadas reales al sistema resolvieron la grafía anterior. `open_child` devolvió el FD con `.NEXT` como única entrada. Debe volver a verificar el nombre literal de la entrada que corresponde al FD abierto con un coste acotado. [Apertura del hijo](../../../../scripts/resource_cleanup_policy.py#L188)
2. **La purga sigue dentro de un receptor renombrado.** Tras el primer `unlink` bajo `target/nested`, renombré `nested` a `NESTED`. La ruta anterior seguía resolviendo en el volumen insensible a mayúsculas. El trabajador borró los cuatro archivos y devolvió `complete / applied`. La reapertura comprueba inode y demás campos estables. En este volumen esos campos coinciden al resolver el alias, aunque cambie la grafía del directorio real. Debe detener el siguiente efecto y preservar los tres archivos restantes. [Guarda del receptor](../../../../scripts/resource_storage.py#L1684)
3. **La purga sigue tras un cambio de grafía por encima del proyecto.** Tras el primer `unlink` bajo `home/projects/project/target`, renombré `projects` a `PROJECTS`. Se borraron los cinco archivos y el estado volvió a ser `complete / applied`. Los timestamps del padre directo del objetivo no detectan el cambio de un ancestro. La comprobación de grafía debe abarcar la cadena hasta el receptor. [Reapertura de ancestros](../../../../scripts/resource_storage.py#L1692)

En el mismo fixture, `F_GETPATH` devolvió el basename real `NESTED` tanto para el FD sostenido desde antes del cambio como para el abierto por el alias. Una verificación por FD puede apoyarse en esto y conservar compatibilidad con los firmlinks de APFS.

## Reproducción

Ejecutar desde `scripts/` con `nice -n 15 python3 -B`. Los cambios se limitan a directorios temporales creados por el fixture.

```python
from test_cleanup_backend import CleanupBackendTests, policy, storage, os, time, mock

c = CleanupBackendTests()
c.setUp()
try:
    literal = c.target.rename(c.parent / ".next")
    upper = literal.with_name(".NEXT")
    directory = os.open(c.parent, storage.FLAGS)
    c.addCleanup(os.close, directory)
    real_stat = os.stat
    renamed_once = False

    def change_before_stat(name, *args, **kwargs):
        global renamed_once
        if name == ".next" and kwargs.get("dir_fd") == directory and not renamed_once:
            renamed_once = True
            literal.rename(upper)
        return real_stat(name, *args, **kwargs)

    with mock.patch.object(policy.os, "stat", side_effect=change_before_stat):
        descriptor = policy.open_child(directory, ".next", uid=os.geteuid(),
                                       generated=storage.GENERATED, deadline=time.monotonic() + 2)
    print("returned fd", descriptor is not None, sorted(p.name for p in c.parent.iterdir()))
    if descriptor is not None:
        os.close(descriptor)
finally:
    c.doCleanups()

for branch in ("receiver", "ancestor"):
    c = CleanupBackendTests()
    c.setUp()
    try:
        if branch == "receiver":
            source = receiver = c.target / "nested"
            receiver.mkdir()
        else:
            source = c.home / "projects"
            source.mkdir()
            c.parent = c.parent.rename(source / "project")
            c.target = receiver = c.parent / "target"
        for n in range(4):
            (receiver / str(n)).touch()
        c.approve()
        service = c.service()
        plan = c.plan(service)
        renamed = source.with_name(source.name.upper())
        effects, watcher = c.after_first_unlink(receiver, lambda: source.rename(renamed))
        with watcher:
            result = c.execute(service, plan)
        print(branch, result["state"], result["effect_status"], len(effects))
    finally:
        c.doCleanups()
```

Resultado observado en la versión evaluada:

```text
returned fd True ['.NEXT', 'Cargo.toml']
receiver complete applied 4
ancestor complete applied 5
```

## Evidencia adicional

- **25 pruebas seleccionadas** en Python 3.14.8 con `nice -n 15` y tope total de 120 s. Pasaron en 2.724 s. Incluyeron selección de `target` y `.next`, ausencia, sustitución de hijo, aprobación leída por el mismo FD, guarda del receptor final, renombrado fuera del árbol, revocación, retroceso de reloj, fsync del padre, fallo de reconciliación, ENOSPC, diario corrupto/lleno/duplicado, clase HTTP de mantenimiento y clase de purga manual directa.
- **HTTP y persistencia.** Dos paneles por estado en puertos distintos conservaron un solo escritor. La prueba desconectó el POST antes de consumir la respuesta y reinició el panel del fixture. Consulta por el mismo `plan_id` reveló el mismo `operation_id`: `planned` se resolvió en `failed / none` y `purge_intent` en `partial / unknown` incluso sin el hijo en su ruta original. El panel anterior sin lock bloqueó el arranque previo a Recovery. La negociación de capacidad devolvió solo el contrato v1. La negativa por backup activo retiró el plan y el intento repetido devolvió 404 sin afirmación de aceptación.
- **Mutación de control.** En una copia temporal eliminé solo la verificación final del FD receptor antes de `purge_entry`. La prueba dirigida falló con `Expected 'purge_entry' to not have been called. Called 1 times.`. La misma prueba pasó en el código canónico.
- Bundle, listener del bundle y relevo de producción quedan a cargo de la verificación de integración.

## Recibo

- **Criterios** · AC3 pasa en fixture. AC1 y AC2 requieren corregir la grafía literal y repetir los tres casos.
- **Evidencia** · 25 pruebas verdes, una mutación roja y tres reproducciones con llamadas reales al sistema durante el fixture.
- **Riesgo** · Alto. La versión evaluada puede borrar un árbol tras un cambio de grafía de su ruta aprobada.
- **Vuelta atrás** · La evaluación se ejecutó en fixtures y en una copia temporal. El código y el servicio instalado no se modificaron.
