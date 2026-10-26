---
name: resource-guard
description: Diagnosticar CPU, memoria y procesos en macOS; listar sesiones de Claude, Playwright y simuladores; ejecutar Vitest mediante una cola compartida entre agentes y worktrees. Usar antes de lanzar Vitest en esta computadora, al investigar CPU alta, swap, pruebas duplicadas o navegadores de automatización acumulados, y al operar el panel local de recursos.
---

# Resource Guard

Mantener el Mac utilizable mientras trabajan varios agentes. Usar Python 3 y su biblioteca estándar; no instalar un servicio externo ni una dependencia para medir procesos.

## Consultar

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

## Estados y cobertura de CPU (0.4.1 instalada)

El inventario de procesos ya no se limita a dieciséis filas: devuelve todos los registros obtenidos, con búsqueda y ordenación nativas. Distinguir cantidad inventariada de cantidad visible tras filtrar. Los registros generales contienen metadatos mínimos; argumentos completos, puertos y enriquecimiento sensible quedan limitados a la inspección seleccionada. El detalle mide la raíz y hasta 128 descendientes; si hay más, los totales de hijos y RAM del árbol son parciales y se identifican como tales.

CPU de usuario (incluye nice), sistema e inactividad procede de un mismo delta del host. La cobertura de procesos suma CPU propia medida con libproc una sola vez por PID y la divide por los núcleos lógicos para expresar capacidad total. Las familias compilador, navegador, agente, virtualización y otros no se solapan. Los valores de respaldo de ps se marcan como estimados y no entran en la suma medida. Host, tabla y detalle tienen ventanas distintas: permisos, procesos breves y contabilidad del kernel impiden atribuir su diferencia a un supuesto proceso faltante. No sumar árboles superpuestos ni presentar una reconciliación exacta.

Clasificar memoria solo con una consulta válida de presión del kernel: 1 normal, 2 advertencia, 4 crítica. Un fallo o valor desconocido queda no disponible, nunca normal ni cero. Separar aplicación, wired, compresión física y caché; usada excluye caché, mientras la antigua ocupada incluida caché conserva su definición y etiqueta. Swap y porcentaje ocupado aportan contexto, no sustituyen presión. CPU/GPU altas indican trabajo; por sí solas no prueban fallo.

La app comparte un modelo semántico entre resumen, tabla, inspector y menú compacto: etiqueta, símbolo, motivo, severidad y frescura. A partir de 24 segundos la observación queda histórica. Pausa, fallo y retención con app/menú inactivos no convierten una presión crítica anterior en una lectura actual ni borran su severidad. Actualizar manualmente durante la pausa no reanuda el sondeo. La CPU global usa `/api/cpu` cada2segundos incluso con la app inactiva; el inventario pesado conserva su sondeo de8segundos solo con ventana o menú visibles (también si otra app tiene el foco; no por una ventana minimizada u ocluida). Son rutas e indicadores de tiempo separados. La primera muestra, los huecos mayores de24segundos y la lectura vencida quedan no disponibles; nunca se promedian horas como consumo actual. Una ventana mínima de1segundo compartida evita que clientes simultáneos se roben la línea base. Hay un único dueño del reloj; cada historial conserva sus observaciones reales y corta por separado ante pausas, fallos o huecos mayores de 24 segundos, sin inventar puntos. El menú muestra datos compactos, pequeños historiales reales y acceso a la ventana principal.

Inspeccionar cualquier PID no autoriza cerrarlo. Las acciones genéricas requieren selección y confirmación del efecto concreto; solo admiten cargas reconocidas del usuario actual y vuelven a verificar PID, inicio, ejecutable y ascendencia. Procesos desconocidos, ajenos, del sistema, infraestructura de sesión/control, motor y ancestros permanecen protegidos. SIGTERM afecta solo al PID seleccionado; bajar prioridad nunca eleva la prioridad existente. Conservar las restricciones independientes de agentes y las selecciones explícitas de Optimizar.

La implementación usa componentes nativos y conceptos estudiados de Stats; no incorpora código fuente ni dependencias de Stats. La dependencia local de Python no cambia. Consultar el [informe de revisión](docs/tasks/semantic-states/delivery.html) y la [procedencia](docs/tasks/semantic-states/source-provenance.md). Las pruebas automatizadas no equivalen a aprobación visual, instalación o entrega final.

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

- Ejecutar una sola suite administrada a la vez en toda la máquina, con un trabajador y prioridad reducida. Dejar las demás en la cola FIFO; no descartarlas ni devolver éxito sin ejecutarlas.
- Consultar `recursos pruebas` antes de lanzar otra suite. Evitar solicitudes redundantes del mismo agente. No reutilizar resultados de otro commit, worktree o estado de archivos, aunque coincidan los argumentos.
- Esperar a las suites externas ya iniciadas. El script las detecta y no las mata automáticamente. Si una queda atascada, revisar comando, proyecto, antigüedad y log; cancelarla solo dentro de lo autorizado.
- Mantener ejecución finita (`vitest run`). Reservar watch para una sesión de desarrollo explícita del usuario; no usarlo en tareas autónomas ni dejar un watcher detrás.
- Conservar `fileParallelism: false` si ya existe. En Vitest 4 implica un trabajador por ejecución, pero no limita ejecuciones independientes. No cambiar aislamiento, mocks o timeouts de pruebas para ocultar fallos.
- Usar pruebas relacionadas durante el cambio y la suite completa al integrar; no omitir pruebas requeridas ni reducir unilateralmente la validación.
- Conservar el código de salida. Leer el log con `recursos log ID`. Una cancelación, un OOM o un límite de tiempo no es una aprobación.
- Empezar con heap V8 de 4,096 MB **por proceso**, no como límite de RAM total. Si una suite legítima lo supera, localizar archivos costosos con `--logHeapUsage`, revisar limpieza de timers, listeners, mocks y datos, y medir antes de ajustar `--heap-mb`.
- No interpretar `nice` ni un trabajador como un tope porcentual de CPU. El proceso puede usar CPU disponible. La cola no impide a otro agente saltársela ejecutando Vitest directamente.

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
