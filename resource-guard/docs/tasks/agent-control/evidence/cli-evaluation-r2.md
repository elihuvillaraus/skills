# Evaluación independiente — US001 R2

**EVALUATOR_APPROVED — correcciones R2 de cleanup y rechazo de identidad reciclada.**

## Criterios comprobados

- La ausencia de identidad de lanzamiento solo se acepta tras inventario válido, acotado y vacío. Inventario fallido y miembros presentes sin identidad válida devuelven error; no se envían señales.
- Un PID cuyo `start` cambió se rechaza incluso después de que el `Popen` original haya terminado. La regresión no envía señales al reemplazo.
- `parse_process_rows` mantiene el filtrado de zombies por defecto y permite leer sus metadatos solo con `include_zombies=True`, para capturar identidad al lanzar.
- Los cuatro fallos R1 en QueueTests pasaron en la ejecución dirigida junto al resto de los casos de cola.
- `native/build.py` empaqueta `resource_worktrees.py` y `resource_capacity.py`; la versión del bundle es `0.8.0` / `10`.

## Evidencia

- Ejecución dirigida con prioridad reducida: `python3 -B -m unittest scripts.test_resource_capacity scripts.test_recursos.QueueTests -v` → **28 pruebas aprobadas**, 13.617 s.
- Mutación en copia aislada `/var/folders/0l/1z2yxd3j7_jb6rnlh4dx7dw40000gn/T/resource-guard-mutation-r2-v08vpkxf`: se volvió a introducir el guard defectuoso que solo rechazaba identidad cambiada si `child.poll() is None`. `test_cleanup_refuses_recycled_launch_identity_after_child_exit` falló como se esperaba: `os.kill` recibió `(321, SIGKILL)`. No se ejecutó la mutación contra la fuente canónica ni se envió señal real.
- Fuente revisada: `scripts/recursos.py`, `scripts/test_resource_capacity.py`, `native/build.py`.
- No se ejecutó suite completa ni build en esta reevaluación. El coordinador ejecutará la suite completa después.

## Cierre de gates temporales

- `scripts/test_resource_capacity_temporal.py` → **3 pruebas aprobadas**, 0.967 s en ejecución independiente con prioridad reducida y límite de 30 s. Cubre baseline inicial, intervalo válido de 2 s, hueco de 38 s que invalida la muestra y reinicia baseline, recuperación con delta correcto, reset de contadores, regresión de reloj y señal durante lectura de capacidad.
- La prueba de señal usa un ejecutor y estado temporales propios: SIGTERM durante el sensor devuelve 143, no crea hijo ni marcador, persiste `cancelled` sin `child_pid` y deja adquirir `runner.lock`.
- Mutación aislada `/var/folders/0l/1z2yxd3j7_jb6rnlh4dx7dw40000gn/T/resource-guard-core-gap-mutation-zvr5u1pc`: quitar el límite `duration<=24` hizo fallar `test_first_window_and_long_gap_require_new_baseline`, pues la muestra tras 38 s pasó a reportar 88.37% en vez de quedar no disponible. No se mutó la fuente canónica.
- Quedan pendientes en este recibo la suite completa/integración final y los gates de build/UI/instalación; la cobertura temporal ya queda cerrada por evidencia.

## Recibo

RECIBO
Criterios: 7/7 comprobaciones dirigidas de R2 y temporal aprobadas; suite completa e integración final pendientes en esta reevaluación.
Evidencia: 31 pruebas dirigidas verdes; dos mutaciones aisladas detectadas: SIGKILL al inicio reciclado y lectura per-core obsoleta tras hueco.
Riesgo: medio, porque esta reevaluación no ejecutó la suite completa ni build/UI/instalación.
Vuelta atrás: retirar este informe; la copia mutada es temporal y no modifica la fuente canónica.
