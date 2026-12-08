---
name: resource-guard
description: Diagnosticar CPU, memoria y procesos en macOS; listar sesiones de Claude, Playwright y simuladores; ejecutar Vitest mediante una cola compartida entre agentes y worktrees. Usar antes de lanzar Vitest en esta computadora, al investigar CPU alta, swap, pruebas duplicadas o navegadores de automatización acumulados, y al operar el panel local de recursos.
---

# Resource Guard

Mantener el Mac utilizable mientras trabajan varios agentes. Usar Python 3 y su biblioteca estándar; no instalar un servicio externo ni una dependencia para medir procesos.

## Consultar

Para almacenamiento, `recursos disco estado --json` consulta capacidad y Docker.raw sin recorrer carpetas; `recursos disco auditar --json` conserva historial y consulta Time Machine. La etiqueta `agency.marketinc.disk-audit` registra solo observaciones cada seis horas. No habilita limpieza. Desde el 18-nov-2026, `agency.marketinc.worktrees-mantener` está deshabilitada: su script heredado incluye podas generales de Docker y archivado con `--force`, incompatibles con las protecciones actuales. No ejecutarlo ni reactivarlo como atajo. Ver [la auditoría y decisiones pendientes](docs/tasks/disk-maintenance-20261117/review.html).

La limpieza programada pasó la evaluación independiente y 461 pruebas; la copia 0.9.0 está preparada y firmada, pero todavía no está instalada ni activada. La app instalada sigue en 0.8.0. `recursos disco limpieza estado --json` consulta autorización e intento pendientes. `propuesta --ruta /ruta/absoluta --hora HH:00 --zona America/New_York --json` solo presenta un documento; no otorga consentimiento. No ejecutar `activar --confirmacion <digest>` ni instalar el job sin aprobación explícita del dueño para esa ruta, el borrado permanente y una ventana sin compilaciones u otros escritores. Se permite un único hijo generado exacto por autorización, durante 30 días, en una ventana diaria de una hora y con siete días entre limpiezas resueltas. Un resultado incierto exige recuperar el mismo plan, nunca repetir la purga. Ver [el contrato y sus límites](docs/tasks/disk-maintenance-20261117/P1-cleanup-spec.md).

Antes de iniciar una carga propia pesada, usar `recursos capacidad --json`: 0 permite considerar el arranque, 75 aconseja posponer y 69 indica evidencia insuficiente. Para coordinar la ejecución, usar `recursos ejecutar --timeout 900 --espera-max 120 --hilos 2 --cwd /ruta -- programa argumentos`. Comparte la cola con `test-safe`; nunca anidar ambos comandos. Los argumentos nativos de paralelismo siguen siendo necesarios: los hilos sugeridos y la prioridad no son un tope de CPU/RAM. No controlar cargas ajenas ni prometer que la máquina no pueda saturarse por comandos externos. Motivo: el 17-nov-2026 despertar una sesión coincidió con renders y compilaciones que saturaron el equipo; consultar capacidad antes del arranque evita repetirlo en las tareas coordinadas.

`recursos inspeccionar PID --start 'inicio exacto' --json` expone el inspector protegido sin abrir la app. Ver [operación por agentes](references/agent-control.md) y [estado de entrega e instalación](docs/tasks/agent-control/progress.md). No asumir que una app o servidor de una versión anterior se actualizó al cambiar la CLI.

```bash
recursos estado
recursos sesiones
recursos pruebas
recursos navegadores
recursos simuladores
recursos diagnosticos
recursos app
recursos observar
recursos panel --background --open
recursos panel --stop
```

Agregar `--json` a las consultas para obtener PID, inicio del proceso, proyecto, terminal y consumo. Consultar el panel desde `recursos panel`: la URL incluye su clave local. Si falta el comando, ejecutar `python3 ~/.agents/skills/resource-guard/scripts/recursos.py <comando>`.

Interpretar CPU por proceso como porcentaje de un núcleo y CPU total como porcentaje de toda la máquina. Distinguir memoria residente, memoria comprimida, swap y caché. No afirmar que una sesión está trabajando solo porque su proceso siga abierto. No sumar RSS como si fuera memoria física exclusiva. El motor mide deltas de CPU con libproc y convierte los ticks Mach mediante mach_timebase_info. La primera lectura o un contador inaccesible usan `ps` suavizado, marcado explícitamente. Los árboles mixtos conservan esa advertencia. La vista Agentes incluye Claude, Codex, OpenCode y Copilot reconocidos; `gh` genérico no es una sesión de agente.

La app muestra porcentaje de capacidad total y núcleos equivalentes. Por ejemplo, 384.3% en 18 núcleos equivale a 3.843 núcleos y 21.35% del equipo. Hardware muestra deltas por núcleo, nombres reales de grupos (en este Mac: Super y Performance), GPU global opcional y memoria. No inventar atribución GPU o tipo de núcleo por proceso.

Inspeccionar CPU propia frente a hijos, CPU acumulada, ventana observada, última CPU significativa, servicios y puertos TCP en escucha. La última CPU observada no mide interacción del usuario. Un proceso con PPID 1 no prueba abandono ni permite reconstruir su propietario anterior.

«Optimizar» presenta objetivos y efectos, sin selecciones predeterminadas. Elegir acciones concretas; no ejecutar automáticamente por CPU, edad o memoria. Reducir prioridad conserva nice >=10. Las nuevas acciones de agente envían SIGTERM solo a la raíz o hijo seleccionado, sin SIGKILL automático; los hijos pueden seguir vivos. Verificar el resultado al actualizar. El servidor vuelve a validar identidad, usuario, pertenencia y procesos protegidos, incluidos shells de login y agentes anidados independientes.

## Estados y cobertura de CPU

El inventario de procesos ya no se limita a dieciséis filas: devuelve todos los registros obtenidos, con búsqueda y ordenación nativas. Distinguir cantidad inventariada de cantidad visible tras filtrar. Los registros generales contienen metadatos mínimos; argumentos completos, puertos y enriquecimiento sensible quedan limitados a la inspección seleccionada. El detalle mide la raíz y hasta 128 descendientes; si hay más, los totales de hijos y RAM del árbol son parciales y se identifican como tales.

CPU de usuario (incluye nice), sistema e inactividad procede de un mismo delta del host. La cobertura de procesos suma CPU propia medida con libproc una sola vez por PID y la divide por los núcleos lógicos para expresar capacidad total. Las familias compilador, navegador, agente, virtualización y otros no se solapan. Los valores de respaldo de ps se marcan como estimados y no entran en la suma medida. Host, tabla y detalle tienen ventanas distintas: permisos, procesos breves y contabilidad del kernel impiden atribuir su diferencia a un supuesto proceso faltante. No sumar árboles superpuestos ni presentar una reconciliación exacta.

Clasificar memoria solo con una consulta válida de presión del kernel: 1 normal, 2 advertencia, 4 crítica. Un fallo o valor desconocido queda no disponible, nunca normal ni cero. Separar aplicación, wired, compresión física y caché; usada excluye caché, mientras la antigua ocupada incluida caché conserva su definición y etiqueta. Swap y porcentaje ocupado aportan contexto, no sustituyen presión. CPU/GPU altas indican trabajo; por sí solas no prueban fallo.

La app comparte un modelo semántico entre resumen, tabla, inspector y menú compacto: etiqueta, símbolo, motivo, severidad y frescura. A partir de 24 segundos la observación queda histórica. Pausa, fallo y retención con app/menú inactivos no convierten una presión crítica anterior en una lectura actual ni borran su severidad. Actualizar manualmente durante la pausa no reanuda el sondeo. La CPU global usa `/api/cpu` cada2segundos incluso con la app inactiva; el inventario pesado conserva su sondeo de8segundos solo con ventana o menú visibles (también si otra app tiene el foco; no por una ventana minimizada u ocluida). Son rutas e indicadores de tiempo separados. La primera muestra, los huecos mayores de24segundos y la lectura vencida quedan no disponibles; nunca se promedian horas como consumo actual. Una ventana mínima de1segundo compartida evita que clientes simultáneos se roben la línea base. Hay un único dueño del reloj; cada historial conserva sus observaciones reales y corta por separado ante pausas, fallos o huecos mayores de 24 segundos, sin inventar puntos. El menú muestra datos compactos, pequeños historiales reales y acceso a la ventana principal.

Inspeccionar cualquier PID no autoriza cerrarlo. Las acciones genéricas requieren selección y confirmación del efecto concreto; solo admiten cargas reconocidas del usuario actual y vuelven a verificar PID, inicio, ejecutable y ascendencia. Procesos desconocidos, ajenos, del sistema, infraestructura de sesión/control, motor y ancestros permanecen protegidos. SIGTERM afecta solo al PID seleccionado; bajar prioridad nunca eleva la prioridad existente. Conservar las restricciones independientes de agentes y las selecciones explícitas de Optimizar.

La implementación usa componentes nativos y conceptos estudiados de Stats; no incorpora código fuente ni dependencias de Stats. La dependencia local de Python no cambia. Consultar el [informe de revisión](docs/tasks/semantic-states/delivery.html) y la [procedencia](docs/tasks/semantic-states/source-provenance.md). Las pruebas automatizadas no equivalen a aprobación visual, instalación o entrega final.

## Proyectos, carpetas y alertas (0.5)

Usar Proyectos en la app nativa para revisar el consumo por carpeta y seleccionar un proceso del proyecto. Las filas de procesos muestran su origen debajo del ejecutable; el inspector conserva carpeta original, ruta canónica, fuente y momento de la consulta. La recopilación es asíncrona y acotada: una carpeta desconocida o pendiente no demuestra ausencia de proyecto. La evidencia anterior puede conservarse hasta 120 segundos durante una actualización, siempre con timestamp original y advertencia. No adivinar propiedad a partir del nombre de carpeta, argumentos o nombre del contenedor.

Cada checkout/worktree canónico forma un proyecto distinto. Los totales cuentan CPU propia medida de cada PID/inicio una vez; no sumar árboles ni volver a agregar los hijos de agentes anidados. Las ventanas mezcladas y la cobertura parcial quedan explícitas. RSS es suma de residentes, con posibles páginas compartidas. Los procesos de virtualización permanecen compartidos; las métricas de contenedores tienen otro dominio y no se agregan al host.

Alertas distingue antigüedad, CPU propia baja observada y posibles cargas olvidadas. Un hijo activo o sin medición impide afirmar posible olvido por CPU baja del padre. La observación continua se limita a ventanas visibles y sin pausa; cambios de época, huecos y reinicios reinician esa continuidad. No interpretar baja CPU como falta de interacción ni como autorización para cerrar. Los umbrales son configurables; reconocer suprime el mismo episodio y posponer suprime el aviso durante una o 24 horas, con evidencia fresca después del vencimiento. Las preferencias se guardan localmente con permisos privados.

La vista Docker de0.5 aportó inventario de solo lectura;0.7 añade las acciones revisadas descritas abajo. Las etiquetas Compose y estadísticas siguen sujetas a su cobertura. Distinguir contenedor detenido, CPU baja instantánea e imagen sin etiqueta. Ninguno prueba que sea seguro eliminarlo. Un endpoint remoto no se inspecciona; CLI ausente, timeout, caché anterior y cobertura truncada se muestran explícitamente. No abrir Docker Desktop, ejecutar prune, borrar volúmenes/imágenes o detener contenedores para resolver avisos.

Las nuevas rutas de preferencias y suspensión conservan Host/Origin/token. No introducir políticas automáticas de cierre o cuotas. La CPU ligera conserva su ruta independiente; no agregar inventarios pesados ocultos para aparentar observación continua. La CLI `estado --json` expone proyectos/orígenes y Docker; los avisos continuos se evalúan mediante el protocolo de observación de la app, no mediante una consulta aislada de CLI.

## Worktrees de git (CLI)

`recursos worktrees [--repo <ruta>] [--todos] [--json]` clasifica cada worktree enlazado de los repos bajo `~/Docs/SaaS` (o `RECURSOS_WT_ROOTS`, separados por `:`): `cerrable` (HEAD ya en alguna rama remota, p. ej. `origin/feat/v1`, o en la principal por ancestro o por `git cherry`; sin cambios ni archivos sin seguimiento; sin proceso dentro), `huerfano` (registro sin carpeta), `activo` (proceso dentro o actividad ≤ 7 días) y `revisar` (el resto, lo decide el usuario).

`recursos worktrees cerrar <ruta>…` o `cerrar --repo . --cerrables` revalida al momento y ejecuta `git worktree remove` sin force; se niega si hay ignorados que no son generados (p. ej. `.env*`). Los generados (`node_modules`, `.next`, `dist`…) se borran con la carpeta y liberan disco. La rama se conserva. `recursos worktrees podar` quita solo registros huérfanos. `recursos worktrees aligerar [--repo .] [--simular] [rutas]` borra en worktrees `cerrable`/`revisar` solo carpetas regenerables ignoradas por git y sin archivos rastreados (`node_modules`, `.next`, `.turbo`, `build`, `.expo`, `Pods`, `.gradle`, `ios`/`android` de Expo CNG, `DerivedData`). El mantenimiento heredado `scripts/worktrees-mantener.sh` y su launchd `agency.marketinc.worktrees-mantener` están deshabilitados desde el 18-nov-2026; no ejecutarlos ni reactivarlos. La auditoría pasiva de seis horas no cierra, archiva ni aligera worktrees. El hook `~/.claude/hooks/worktree-guard` niega worktrees nuevos por debajo del disco libre mínimo o por encima de los topes por repo y global de `~/.config/profilaxis/limites.json`. El hook `~/.claude/hooks/worktrees-session-reminder` muestra el conteo del repo al iniciar sesión desde un caché que refresca cada hora en segundo plano.

## Profilaxis (worktrees, instancia local y Docker)

`scripts/resource_profilaxis.py` hace cumplir la sección «Profilaxis de recursos» del AGENTS.md global; topes en `~/.config/profilaxis/limites.json` (valores por omisión en `DEFAULTS`). `recursos profilaxis worktrees [--repo .] [--fetch] [--aplicar]` cierra los `cerrable` cuyo HEAD está integrado en main o en `worktrees.ramas_integracion[<repo>]` (más estricto que `cerrable`: empujado a otra rama no basta); si `cerrar` se niega por ignorados no generados, archiva. `dev-local up|status [--json]|url|down|adoptar` gestiona la única instancia local por proyecto (registro `~/.config/dev-instancias/<proyecto>.json`, lanzador y puerto en `dev_local.proyectos` o en `.dev-local.json` del repo, Quick terminal «<proyecto>-local-real»). `recursos docker estado|podar [--aplicar]|cerrar-tarea <tarea> [--proyecto p]|volumenes [borrar --lista <archivo>]`; `podar` deja antes la lista en `~/.local/state/profilaxis/podar-*.json`, nunca borra volúmenes ni contenedores protegidos ni corriendo. `recursos profilaxis dev-huerfanos [--aplicar]` y `recursos profilaxis mantener [--aplicar]` (lo corre el launchd `agency.marketinc.profilaxis` cada hora). El shim `scripts/docker-shim` (instalado como `~/.local/bin/docker`) y los hooks globales de git `post-checkout`/`post-merge` (`~/.config/git/hooks/_profilaxis`) llaman a este módulo. Vigilante: `recursos profilaxis vigilar [--aplicar]` (launchd `agency.marketinc.profilaxis-dev`, cada minuto) adopta la instancia declarada que ya corre y cierra todo `next dev`/`vite`/`expo start`/… de un proyecto declarado (config, registro o `.dev-local.json`) que no sea su instancia ni cuelgue de ella, desde el script o bucle que lo relanza hacia abajo; nunca jobs de launchd, terminales, zsh ni agentes; proyectos sin declarar solo se informan. `dev-local up` lanza con `ghostex run-in-terminal --project-id <P>` (proyecto de Ghostex del repo principal o `proyecto_ghostex`); `adoptar --terminal <ref>` registra la carpeta servida real (toplevel del cwd del proceso). Turno pesado: `scripts/turno-shim`, instalado como `~/.local/bin/{cargo,xcodebuild,xcrun,emulator,maestro}`, y el shim de docker (builds) llaman a `turno-correr`: plazas `turno.max_simultaneos` (flock en `~/.local/state/profilaxis/turno/plaza-N.lock`) en orden de llegada, solo con carga bajo `turno.carga_max_por_nucleo` × núcleos y sin presión crítica (sin `ps`: loadavg y sysctl), espera hasta `turno.espera_max_s` y sale con 75; anidado (`PROFILAXIS_TURNO_ACTIVO` o dentro de `recursos ejecutar`) corre directo; `cargo` recibe `CARGO_BUILD_JOBS=turno.cargo_jobs` si no lo trae. `recursos profilaxis turno` muestra la cola; `recursos profilaxis simuladores [--aplicar]` apaga los encendidos sin cliente tras `turno.simuladores_inactivos_min` (también en `mantener`). Pruebas: `scripts/test_resource_profilaxis.py`, `~/.claude/hooks/tests/test_profilaxis_guard.py` y `scripts/mutaciones_profilaxis.py`.

## Almacenamiento y recuperación seleccionada (0.6)

Usar Almacenamiento en la app nativa para consultar capacidad, historial real, carpetas, desarrollo, worktrees y Docker. El inventario profundo empieza por una acción explícita, admite cancelación y publica alcance, fecha, progreso y motivos de cobertura parcial. No interpretar una fila ausente en un análisis parcial como ausencia del archivo. Analizar un ámbito descubierto permite acotar la consulta; los identificadores de selección los emite el servidor, nunca el cliente a partir de una ruta libre. El inventario directo acotado del temporal del usuario permite mostrar registros grandes antes de agotar la exploración recursiva, sin convertir el ámbito padre en completo.

Separar bytes aparentes, bloques asignados y capacidad observada del volumen. APFS puede compartir bloques entre clones y snapshots; sumar tamaños de carpetas o copias de Chrome no mide espacio físico exclusivo ni garantiza recuperación. No sumar padre e hijo ni prometer que el tamaño seleccionado será el delta de espacio libre. Mover a la Papelera del mismo volumen no libera capacidad. Docker sigue siendo de solo lectura: no ejecutar prune ni borrar imágenes, contenedores o volúmenes desde esta función.

Hay cuatro acciones distintas, sin selección inicial ni ejecución automática:

- `trash_generated`: mover únicamente generados clasificados y verificados a la Papelera nativa, con destino real y recibo persistido; no promete liberar capacidad.
- `purge_receipts`: eliminar definitivamente solo los elementos exactos vinculados a recibos de Recursos, con su confirmación irreversible independiente. Nunca vaciar la Papelera global.
- `remove_worktree`: retirar un worktree enlazado con `git worktree remove`, sin force, preservando referencias y configuración compartida.
- `purge_generated`: eliminar definitivamente generados elegibles en su ubicación original, sin Papelera ni recibo. Es una alternativa explícita e irreversible, nunca una conversión automática de un fallo de Papelera. Requiere la confirmación exacta del servidor y `irreversible_acknowledged` igual al booleano `true`; ese campo no se admite para otras operaciones.

Revisar rutas exactas, operación, evidencia y efecto antes de aceptar. Los planes vinculan identidad, métricas, evidencia, caducidad y nonce de un solo uso. La aprobación no sustituye las comprobaciones frescas de identidad, contenido, actividad y permisos. Generados con contenido rastreado, Git anidado, credenciales, identidad cambiada o evidencia incompleta quedan bloqueados. La actividad relevante del proyecto también protege su salida generada. El único archivo temporal admitido es el registro de simulador reconocido por el clasificador del servidor, del usuario actual, cerrado y con evidencia completa; no habilitar borrado genérico por nombre o extensión.

En worktrees, bloquear checkout principal, activo, sucio, con archivos ignorados o sin seguimiento, bloqueado, detached, sin respaldo remoto comprobado o con evidencia ambigua. Revalidar registro, HEAD, referencias, configuración y actividad completa antes del comando; no usar prune ni force. Ninguna edad, tamaño o CPU baja concede autorización.

Las operaciones registran intención y resultado duraderos, identidades y capacidad antes/después. Cancelar detiene el siguiente objetivo y no revierte efectos terminados. Tras reinicio no se repiten mutaciones: un resultado parcial o desconocido conserva las ubicaciones exactas de recuperación y requiere nueva inspección. Un error del journal, ENOSPC o evidencia incierta no equivale a éxito. La eliminación usa descriptores y manifiesto de identidades aprobado; no puede congelar escritores externos y debe preservar cambios detectados.

En este Mac, TCC permite el traslado nativo de una fixture pero impide que el servidor ancle `.Trash` para purgarla: `Operation not permitted`. La purga real de esos recibos permanece bloqueada; no conceder permisos ni eludir TCC automáticamente. Las pruebas con fixtures controladas no demuestran purga real de la Papelera del usuario. Consultar el [informe de entrega y sus pendientes](docs/tasks/disk-recovery/delivery.html) antes de afirmar limpieza, instalación o espacio recuperado.

## Interfaz y Docker operativo (0.7)

La app conserva controles SwiftUI/AppKit, claro/oscuro del sistema y todas las funciones previas. Proyectos compara nombre/carpeta, CPU del Mac, RAM residente y procesos; seleccionar una carpeta abre sus miembros y seleccionar un proceso abre su inspector. En ventanas pequeñas, el inspector puede ocultar la barra lateral para conservar columnas; se recupera con el botón nativo de barra lateral. Buscar se aplica a la sección actual. Las casillas de Almacenamiento seleccionan lotes; la selección de fila solo inspecciona.

Docker separa Contenedores, Disco y Revisión de uso. Distinguir edad desde creación, tiempo de ejecución actual, CPU del entorno Docker y RAM;100% de Docker corresponde al tiempo de un CPU lógico y puede superarse. No normalizarlo como porcentaje del Mac. Separar capa de escritura, raíz/imagen compartible, volúmenes y archivo Docker.raw del host; no sumar esos dominios ni prometer capacidad recuperable. Medir disco es explícito y acotado. Un timeout, una métrica no medida o datos redondeados permanecen desconocidos.

Iniciar, detener, reiniciar y retirar un proyecto requieren selección/revisión exacta, contexto/daemon e identidades frescas y su plan de60segundos. Detener/reiniciar puede interrumpir trabajo; Docker permite10segundos antes de una posible terminación forzada. Retirar descarta las capas de escritura de los contenedores revisados: exige reconocimiento irreversible, conserva volúmenes/imágenes/cachés y retiene redes externas, compartidas o no verificables. Los volúmenes anónimos conservados podrían no reconectarse automáticamente en un futuro Compose up. El efecto es una retirada por IDs revisados, no ejecución de archivos Compose arbitrarios ni una equivalencia total con todas las variantes de compose down. No existe prune ni borrado global de volúmenes/imágenes.

La antigüedad o CPU baja instantánea no prueban abandono. La revisión continua requiere al menos120segundos, identidad/época visible estable y contadores válidos; I/O redondeado o ausente no prueba inactividad. La utilidad del servicio y sus solicitudes pueden seguir sin medirse. Ningún hallazgo preselecciona ni ejecuta acciones. Un rechazo probado antes de aceptación permite volver a revisar; un resultado incierto exige recuperar el mismo resultado, sin repetir automáticamente la mutación. Los resultados parciales/desconocidos y las identidades retenidas permanecen explícitos.

Las rutas Docker conservan autenticación local, esquemas estrictos y límites separados: inventario256; objetivos por acción, tamaños y análisis acotados64. No elevar límites desde un cliente ni usar nombres en lugar de IDs. No reutilizar una revisión tras cambiar contexto, ejecución o sesión del servidor. Consultar [la entrega UI/UX](docs/tasks/ui-ux-refinement/delivery.html) y sus pruebas. La interfaz nunca autoriza a un agente a interrumpir cargas ajenas sin una instrucción explícita sobre esos objetivos.

## Ejecutar Vitest

Usar `test-safe` en lugar de ejecuciones directas de Vitest **cuando el proyecto use Vitest**. Mantener el runner propio de proyectos que usen otro framework.

```bash
cd /ruta/al/proyecto/web
test-safe lib/cycle-architect/bodyComposition
test-safe tests/archivo.test.ts -t 'caso específico'
test-safe --timeout 1800 --heap-mb 4096
test-safe --cwd /ruta/a/otro/worktree/web tests/archivo.test.ts
```

Si falta el enlace de instalación, ejecutar `python3 ~/.agents/skills/resource-guard/scripts/install.py`; no sustituir la cola con otra ejecución directa.

- La cola tiene `pruebas.plazas` plazas pesadas para toda la máquina (4 por omisión, máximo 16; `~/.config/profilaxis/limites.json`) y cada suite corre con `--maxWorkers=pruebas.workers_por_plaza` (2 por omisión; con 1 vuelve `--no-file-parallelism`) y prioridad reducida. Una tarea entra solo si está entre las N primeras de la fila FIFO, consigue una plaza libre (`runner.lock` es la plaza 0; luego `runner-1.lock`…) y `capacity_assessment()` permite: con la máquina saturada no entra nadie aunque haya plaza. Las demás esperan; no descartarlas ni devolver éxito sin ejecutarlas. `recursos ejecutar --exclusivo` toma todas las plazas (lo usa la limpieza de disco para no correr junto a pruebas). Motivo: el 8-dic-2026, con una sola plaza en una Mac de 18 núcleos y 48 GB, 7 hilos esperaron entre 20 y 50 min por turno. Candado: `scripts/test_resource_plazas.py`.
- Consultar `recursos pruebas` antes de lanzar otra suite: muestra cada plaza y quién la ocupa. Evitar solicitudes redundantes del mismo agente. No reutilizar resultados de otro commit, worktree o estado de archivos, aunque coincidan los argumentos.
- Esperar a las suites externas ya iniciadas. El script las detecta y no las mata automáticamente. Si una queda atascada, revisar comando, proyecto, antigüedad y log; cancelarla solo dentro de lo autorizado.
- Mantener ejecución finita (`vitest run`). Reservar watch para una sesión de desarrollo explícita del usuario; no usarlo en tareas autónomas ni dejar un watcher detrás.
- Conservar `fileParallelism: false` si ya existe en el proyecto. En Vitest 4 implica un trabajador por ejecución aunque la cola pase `--maxWorkers=2`, y no limita ejecuciones independientes. No cambiar aislamiento, mocks o timeouts de pruebas para ocultar fallos.
- Usar pruebas relacionadas durante el cambio y la suite completa al integrar; no omitir pruebas requeridas ni reducir unilateralmente la validación.
- Conservar el código de salida. Leer el log con `recursos log ID`. Una cancelación, un OOM o un límite de tiempo no es una aprobación.
- Empezar con heap V8 de 4,096 MB **por proceso**, no como límite de RAM total. Si una suite legítima lo supera, localizar archivos costosos con `--logHeapUsage`, revisar limpieza de timers, listeners, mocks y datos, y medir antes de ajustar `--heap-mb`.
- No interpretar `nice` ni los workers por plaza como un tope porcentual de CPU. El proceso puede usar CPU disponible. La cola no impide a otro agente saltársela ejecutando Vitest directamente.

## Recuperar recursos

```bash
recursos cancelar ID
recursos log ID
recursos navegadores --json
recursos cerrar browser PID --start 'valor start exacto del JSON'
recursos cerrar test PID --start 'valor start exacto del JSON'
recursos apagar UDID
```

Seleccionar una tarea concreta; verificar identidad e inicio antes de enviar señales. Dejar la cancelación administrada al wrapper para cerrar sus hijos y liberar el turno. No usar `killall node`, `pkill claude`, cerrar todos los navegadores ni matar servicios de macOS. La edad de un navegador no prueba abandono. El apagado del simulador se bloquea si detecta Maestro activo para ese dispositivo.

Medir antes y después. Si otra sesión vuelve a lanzar trabajo, reportar esa limitación en vez de prometer una reducción permanente. No instalar cierres automáticos de aplicaciones por edad.

## Panel e instalación

Usar `recursos app` para abrir `~/Applications/Recursos.app`. La app usa SwiftUI y AppKit, con tablas, búsqueda, inspector y barra de menús nativos. Compartir el motor y el estado de la cola con la CLI; no incrustar el panel en una WebView ni duplicar lógica de señales o bloqueos.

Compilar localmente con `python3 native/build.py` (Xcode, dos trabajos, prioridad reducida). El bundle incluye el motor, pero depende del Python instalado en este equipo; no describirlo como un ejecutable autónomo o una distribución notarizada. `--output` permite revisar otra compilación sin sobrescribir una app existente. El modo debug incluye captura de sus propias ventanas para revisión; no pedir acceso a otras ventanas ni llevar esa función de revisión al flujo de producto.

Identificar cada `diagnosticd` por su origen en `recursos diagnosticos --json`. Una instancia por simulador y otra de macOS pueden ser normales. Si el usuario autoriza recuperar recursos, apagar el dispositivo concreto cuando Maestro haya terminado, en lugar de matar todos los diagnosticd o desactivar permanentemente servicios de diagnóstico.

Mantener la interfaz web autocontenida en `assets/panel.html`. Servir solo en `127.0.0.1`, con clave local por inicio; el panel web conserva actualización cada8segundos y pausa al ocultarse. La app nativa mantiene CPU ligera en segundo plano y conserva el inventario pesado condicionado a visibilidad. Usar acciones específicas verificadas; no agregar ejecución arbitraria de comandos al servidor.

Ejecutar `python3 scripts/install.py` para crear comandos y enlaces de descubrimiento. Mantener esta carpeta real en `~/.agents/skills/resource-guard`; copiar al espejo git, sin convertir la fuente en un enlace. No modificar proyectos ajenos al instalar.

Consultar [references/vitest.md](references/vitest.md) al ajustar presupuestos o investigar suites costosas. Probar cambios de la cola con `python3 -B -m unittest discover -s scripts -p test_recursos.py -v`; las pruebas usan estado y procesos propios y no cancelan aplicaciones reales.
