# Integración de limpieza programada

## R2 · Paquete diagnóstico

La evaluación independiente aprobó los criterios de alcance APFS y guardas antes de cada efecto. Pasaron 38 pruebas dirigidas, incluidas las dos ventanas de reinicio tras perder la respuesta 202. Cuatro controles de mutación detectaron la retirada deliberada de guardas. La revisión rechazó AC3. Un diario programado con `plan_id` pero sin `_maintenance` se cargó como manual y permitió aceptar otra purga después del reinicio. La omisión de `_approval` provocó un `KeyError` al repetir la aceptación. La regresión general R2 se interrumpió tras este dictamen. [Reproducción independiente](cleanup-backend-evaluation-r2.md)

El paquete local 0.9.0 (11) de R2 pasó `codesign --verify --strict --all-architectures` antes y después de arrancar y detener su listener de revisión. Se reutilizaron el ejecutable nativo 0.8.0 (10), el helper y el icono firmados. Los bytes del ejecutable fueron idénticos fuera de la región de firma Mach-O. Los 11 archivos de motor y recursos web coincidieron con sus SHA-256 de origen. La prueba fijó `PYTHONDONTWRITEBYTECODE=1` para el hijo del panel y comprobó que el bundle conservó su firma y quedó sin `__pycache__`. Este paquete documenta R2 y queda excluido del relevo. [Manifiesto R2](p1-integration-bundle-manifest.json)

Con estado 0700 propio y puerto efímero, el listener R2 rechazó HTTP sin token con 403 y negoció `{"maintenance_contract":1}` con autenticación y comprobación del PID, inicio y puerto. La prueba repitió la negociación sobre un proceso aislado del motor 0.8.0. El endpoint devolvió 404 y el cliente registró `engine_unavailable`. También se comprobaron los comandos habituales de P0 y P1, el exit 75 de la invocación periódica sin autorización y `plutil -lint` del plist de revisión. El estado y el servicio de producción quedaron fuera de estos ensayos.

## Alcance de integración

La auditoría pasiva P0 sigue instalada. La limpieza programada requiere un candidato que supere la evaluación y la regresión completas. La instalación, la autorización para eliminar un árbol real y la comprobación de la primera ejecución programada siguen pendientes. El consentimiento para Full Disk Access es una decisión independiente y sigue pendiente.

## Entorno de pruebas

La prueba HTTP heredada no llegó a abrir el panel con `TMPDIR` bajo el alias `/var`. Con el mismo test y `TMPDIR` en la ruta física `/private/var` pasó en 0.180 s. El servidor rechazó symlinks reales tanto en la ruta del estado como en `panel.lock` antes de crear Storage o cargar Recovery. Se conserva la apertura sin seguimiento de enlaces y se usa el directorio temporal canónico para la regresión. [Log parcial de R2](p1-python-full-r2.txt)

La prueba manual de consulta y cancelación durante persistencia tardó 3.009 s y falló en R2. El mismo test pasó en 0.017 s contra la fuente anterior a P1. R3 restauró la ruta manual con el bloqueo original y mantiene serializada la consulta de operaciones programadas. El autor verificó 223 pruebas dirigidas en 35.307 s. La evaluación independiente de R3 verifica la fuente congelada.

## Dictamen R3

La evaluación independiente confirmó 41 pruebas dirigidas, las dos recuperaciones tras perder el 202, ambas correcciones R2 y la concurrencia manual. El backend R3 queda rechazado por AC3. Tras un `unlink` de fixture, cambiar únicamente `purge_intent` a `failed` permitió informar `failed / none` y aceptar otra purga. Quitar los dos marcadores del modo programado permitió interpretar el mismo registro como manual, responder 404 y aceptar otra purga. Se conservaron las fuentes congeladas y la evidencia. La regresión completa, el nuevo paquete y la prueba de FIFO del candidato quedan pendientes. [Dictamen y reproducciones](cleanup-backend-evaluation-r3.md) · [Traspaso para corregir los dos invariantes](../handoff-backend-r4.md)

## Recibo

- **Criterios** · El cliente pasó su revisión independiente. El backend pasó AC1 y AC2 en APFS. AC3 sigue abierto por integridad del diario al reiniciar. AC6 tiene evidencia de empaquetado y listener en la revisión diagnóstica. Faltan un candidato aprobado, la regresión completa de ese candidato y la comprobación de la primera corrida real autorizada.
- **Evidencia** · 41 pruebas dirigidas independientes y 223 del autor de R3, dos reproducciones nuevas, un control de mutación y manifiesto firmado de R2.
- **Riesgo** · Alto si se activa una revisión rechazada. Un diario ambiguo puede ocultar un efecto previo y permitir otro borrado.
- **Vuelta atrás** · La revisión operó con procesos y datos de fixture. El sistema instalado sigue en 0.8 y su auditoría P0 sigue activa. Los artefactos R2 de revisión se preservan para diagnóstico.
