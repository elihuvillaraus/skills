# Evaluación de US003, cliente de limpieza

**EVALUATOR_REJECTED** · AC4 y AC5. Dos fallos reproducidos con estado temporal y sin eliminar datos reales. La evaluación cubrió el cliente congelado y las interfaces compartidas. La integración final de CLI y el listener del bundle siguen pendientes.

## Fallos reproducidos

1. **Un rechazo antes de la aceptación deja un intento bloqueado.** El fixture HTTP devolvió `409 {"reason":"backup_active"}` de `/execute` sin aceptar el plan. El cliente descartó la respuesta en `run()` y el GET devolvió 404. El recibo quedó en `unknown / operation_unknown` con el intento todavía pendiente. La siguiente corrida volvió a consultar por GET y quedó bloqueada. El contrato prevé aplazar ante respaldo activo y distinguir una negativa demostrada de una aceptación incierta. La corrección debe consumir una señal explícita y verificable de rechazo previo a aceptación. El 404 conserva su ambigüedad tras una respuesta perdida. [Cliente, POST y observación](../../../../scripts/resource_disk_cleanup.py#L683).
2. **Un fallo entre las dos escrituras de activación deja el estado sin reintento.** Activé la generación A, propuse B e inyecté ENOSPC antes de reemplazar `approval.json` de B, después de publicar `run.json` de B. Al retirar la inyección, `estado`, reintentar B y activar una propuesta C devolvieron `invalid_state`. La discrepancia bloqueó la mutación, como se espera en un estado inconsistente. La activación requiere recuperación reintentable que preserve revocación, diario y enfriamiento. [Cliente, activación](../../../../scripts/resource_disk_cleanup.py#L408).

## Reproducción

Ejecutar desde la raíz de `resource-guard` con `PYTHONPATH=scripts nice -n 15 python3 -B`. Los dos bloques usan directorios temporales del fixture.

```python
from test_resource_disk_cleanup import CleanupTests, fake_panel
from unittest.mock import patch

c = CleanupTests()
c.setUp()
try:
    c.activate()
    with fake_panel(c, operation_state="missing",
                    at_execute=lambda: (409, {"reason": "backup_active"})) as trace:
        result = c.client.run()
    assert (result["state"], result["reason"]) == ("unknown", "operation_unknown")
    assert c.client.intent()["pending"]["plan_id"] == "plan-one"
    assert sum(route.endswith("/execute") for _, route, _ in trace) == 1
    with fake_panel(c, operation_state="missing") as trace:
        result = c.client.scheduled(queue=lambda *_: c.fail("Unexpected FIFO"))
    assert result["state"] == "unknown"
    assert [verb for verb, _, _ in trace] == ["GET", "GET"]
finally:
    c.doCleanups()

c = CleanupTests()
c.setUp()
try:
    first = c.activate()
    second = c.propose()
    write = c.client.write

    def fail_before_approval(parent, name, value, limit):
        if name == "approval.json":
            raise OSError("injected ENOSPC before approval replacement")
        return write(parent, name, value, limit)

    with patch.object(c.client, "write", side_effect=fail_before_approval):
        with c.assertRaisesRegex(OSError, "ENOSPC"):
            c.client.activate(second["digest"])
    with c.client.approval_context() as context:
        assert context.document["generation"] == first["generation"]
    assert c.client.intent()["generation"] == second["generation"]
    for action in (c.client.status,
                   lambda: c.client.activate(second["digest"]),
                   lambda: c.client.activate(c.propose()["digest"])):
        with c.assertRaisesRegex(c.cleanup.PolicyError, "invalid_state"):
            action()
finally:
    c.doCleanups()
```

## Comprobaciones observadas

- **20/20 pruebas seleccionadas.** Corrí los métodos de `test_resource_disk_cleanup.CleanupTests` excepto el escenario que integra Storage real. Pasaron los dos órdenes de cambio de generación y publicación, revocación, caducidad, ventana, enfriamiento, retroceso de reloj, capacidad, respaldo, compatibilidad, contención, respuestas ambiguas, plazo, diario corrupto y escritura de intento fallida.
- **Cola del sistema con estado temporal.** `run_fifo` invocó el gestor FIFO real con capacidad aislada. El hijo comprobó que el slot seguía bloqueado, el CWD era `/`, el límite era un hilo y el gestor rechazaba anidar. Un segundo intento con el slot retenido devolvió 75. El historial temporal terminó en `passed` y `deferred`. La prueba usó un wrapper para el hijo mientras se integra el despacho normal.
- **Identidad del listener con herramientas del sistema.** Un proceso temporal escuchó en loopback y pasó la verificación real con `ps` y `lsof`. PID, inicio y host no válidos dejaron vacío el registro del listener. Un proxy de entorno deliberadamente inaccesible no interceptó las peticiones. El listener original recibió la cabecera y el destino de su redirección quedó sin petición.
- **Intención tras perder la respuesta.** Para `target` y `.next`, un fixture HTTP verificó el `run.json` publicado y el `fsync` de su directorio antes del POST. Revocó y cortó el 202. Otra instancia leyó el estado persistido y consultó el mismo plan con dos GET, sin pasar por la cola. Solo un resultado exacto cerró el pendiente y quedó guardado como recibo.
- **Tres mutaciones en copias.** Eliminar la escritura durable, eliminar el lock del runner o aceptar `localhost` hizo fallar la prueba dirigida en cada copia.
- **Empaquetado con archivos de prueba.** Se verificaron módulos, metadatos 0.9.0/11, binario y helper preservados, y secuencia de llamados a firma. Firma rechazada y build de origen incorrecto dejaron el destino ausente. Un destino existente conservó su marcador. La firma criptográfica y el listener del bundle requieren la comprobación de integración.
- **Alcance pendiente.** El corte de 202 con Storage real, despacho normal de CLI y v1 en el bundle se reservan para la congelación e integración del motor. La aprobación de datos, Full Disk Access, el relevo y la primera corrida real siguen pendientes. No se arrancó launchd ni se instaló la app.
