# Gestionar Recursos desde un agente

La CLI `recursos` y Recursos.app comparten motor y estado. Instalar los enlaces con `python3 scripts/install.py` si falta el comando. La implementación usa Python estándar y macOS; no requiere un servicio MCP.

## Consultar antes de iniciar trabajo pesado

```sh
recursos capacidad --json
```

La salida incluye `decision`, `can_start`, `reasons`, la política y los valores con sus fechas. Los códigos son 0 (`allow`), 75 (`defer`) y 69 (`unknown`). Un fallo de lectura no significa que haya capacidad. Una consulta favorable es una observación, no reserva CPU o memoria.

La política inicial pospone trabajo con CPU del equipo desde 85%, carga de un minuto desde el número de núcleos lógicos, presión de memoria del kernel alta/crítica o menos del mayor entre 10 GiB y 5% del volumen libre. Los sensores deben ser válidos y actuales. CPU alta indica trabajo, no prueba una avería. La memoria ocupada y el swap no sustituyen la presión del kernel.

Esta consulta es ligera: no recorre proyectos, simuladores, Docker ni todos los procesos. `recursos estado --json` conserva el inventario completo; puede producir una salida muy grande.

## Ejecutar trabajo propio sin solapar la cola

```sh
recursos ejecutar --timeout 900 --espera-max 120 --hilos 2 --cwd /ruta/al/proyecto -- programa argumento
```

El comando comparte la cola FIFO y el turno de `test-safe`. Revisa capacidad al llegar al frente y antes de arrancar. No crea el hijo si falta capacidad comprobada. Una espera agotada devuelve 75. El tiempo de ejecución tiene su propio límite; un timeout devuelve 124. Los demás resultados conservan el código del comando. `--espera-max 0` permite un intento sin reintento, con su medición inicial acotada.

Usar argumentos nativos de paralelismo además de `--hilos`: por ejemplo, `--jobs 2` en Swift o `-j 2` en la herramienta que lo admita. `--hilos` solo establece sugerencias para bibliotecas de cómputo. La prioridad reducida no limita un porcentaje de CPU. Un programa puede ignorar esas sugerencias; los comandos que no pasen por Recursos y las cargas que ya estén corriendo quedan fuera de esta coordinación. Recursos no suspende ni mata trabajo ajeno por saturación.

Para Vitest conservar `test-safe [selección]`; sus argumentos, heap y cola existentes siguen vigentes. No envolver `test-safe` dentro de `recursos ejecutar`, ni anidar ejecutores: esperarían el mismo turno que ya tienen.

## Inspeccionar y gestionar una selección

```sh
recursos inspeccionar PID --start 'inicio exacto del JSON' --json
recursos pruebas --json
recursos cancelar ID
recursos log ID
```

La inspección comprueba PID e inicio, muestra origen y cobertura y no concede autorización de cierre. Cancelar un trabajo corresponde a quien lo lanzó o a una instrucción explícita del dueño sobre ese trabajo. Las acciones nativas conservan su revisión de objetivos y sus protecciones. No cerrar sesiones por edad ni convertir CPU baja en prueba de abandono.

Los trabajos se guardan en el estado privado de Resource Guard. La cancelación y el timeout se limitan al grupo propio del trabajo y dejan un resultado; los hijos que abandonen ese grupo no tienen control garantizado. Un fallo de limpieza o de persistencia debe conservar un resultado de error, nunca una aprobación.

## Panel nativo

Abrir la app instalada con `recursos app`. El nuevo monitor reúne CPU, GPU, RAM/presión, carga, barras por núcleo y procesos. Cada fuente mantiene sus propias fechas, huecos y límites de cobertura. Una lectura pausada, fallida, vencida o sin baseline se conserva como histórica o no disponible.

El código nuevo no actualiza por sí solo una app ya instalada ni un motor que siga vivo de una versión anterior. Las compilaciones de revisión usan un estado y un puerto propios. Consultar [el recibo y estado de instalación](../docs/tasks/agent-control/progress.md) antes de afirmar qué versión está activa.

## Verificación local

```sh
python3 -B -m unittest discover -s scripts -p 'test_*.py'
```

Usar un timeout externo y ejecutar una sola suite a la vez. Las pruebas utilizan estado y procesos propios. Las comprobaciones de admisión, exclusión de turno y cancelación no deben seleccionar cargas reales del usuario. Para Swift, usar un trabajo de compilación reducido y comprobar capacidad antes de empezar.

Al iniciar manualmente el motor dentro de una app firmada, exportar `PYTHONDONTWRITEBYTECODE=1` también para el proceso en segundo plano. `-B` solo en el lanzador no se hereda al daemon. El arranque nativo ya establece esa variable. Comprobar la firma después del arranque con `codesign --verify --deep --strict ~/Applications/Recursos.app`.
