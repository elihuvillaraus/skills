# Vitest y presupuesto de recursos

## Límites

- `fileParallelism: false` fuerza un trabajador por ejecución en Vitest 4: https://v4.vitest.dev/config/fileparallelism
- `maxWorkers` regula trabajadores de esa ejecución, no otras instancias: https://v4.vitest.dev/config/maxworkers
- `--max-old-space-size` limita el old space de V8 por proceso. No limita RSS, buffers nativos ni otros procesos: https://nodejs.org/api/cli.html#--max-old-space-sizesize-in-megabytes
- La cola comparte un bloqueo entre agentes y worktrees del mismo usuario. El estado privado queda en `~/Library/Application Support/resource-guard`. `RESOURCE_GUARD_STATE` permite estado separado para probar la herramienta; no usarlo para saltarse la cola del trabajo real.

## Investigar una suite costosa

1. Registrar tiempo, RSS y heap con los mismos archivos y estado del código.
2. Ejecutar la selección con `test-safe --logHeapUsage <selección>`.
3. Reducir a archivos individuales si el crecimiento se concentra en una selección; revisar fixtures enormes, generación de datos en importaciones, caches sin límite, timers y recursos sin cerrar.
4. Comparar antes/después con la misma selección. No desactivar aislamiento para ganar velocidad sin probar independencia de los archivos.
5. Separar la suite completa de la iteración corta mediante selección de archivos, conservando las validaciones exigidas al integrar.

No deduplicar resultados solo por proyecto y argumentos: dos worktrees pueden contener código distinto. Una segunda ejecución explícita puede servir para verificar un fallo intermitente.

## Recuperación

Un wrapper interrumpido normalmente termina su grupo y libera el turno. SIGKILL no permite limpieza: el panel marca la tarea interrumpida y muestra los Vitest supervivientes como externos. Revisarlos y cancelarlos explícitamente si corresponde. El bloqueo no depende de borrar un archivo; no borrar `runner.lock` ni `runner-N.lock` (las plazas de la cola, `pruebas.plazas`), porque crearía plazas fuera de control.

Los jobs conservan argumentos, resultado y log local, sin reutilizar resultados para otros cambios de código. El máximo predeterminado es 30 minutos de ejecución; la espera en cola no cuenta. Cambiarlo con `--timeout` si la duración de la suite lo justifica; no confundirlo con el timeout de cada test.
