# Flujo de trabajo del estudio de pantallas

## Contenido
1. Crear el estudio
2. Inventario y port de pantallas existentes
3. Paridad visual (criterio de "hecho")
4. Trabajo en paralelo por flujo
5. Iterar: ASCII -> HTML -> código
6. Comprobar
7. Compartir con otras personas (PDG, página de Ghostex o túnel)
8. Atender comentarios sin perder ninguno
9. Mapa de producto: niveles y estado en la app

## 1. Crear el estudio

```sh
bun <skill>/scripts/new-studio.ts <proyecto>/docs/design/studio --brand "Nombre" [--langs es,en] [--port 4377] \
    [--kit-global KIT --kit-dir ../kit [--kit-files kit.css,sf-symbols.js,sample-data.js,kit.js]]
bun <proyecto>/docs/design/studio/serve.ts     # imprime URL local y de red
```
- Sin `--kit-dir` se instala `phone-kit.*` (clases `.m-*`, helpers `PK.nav/cell/tabbar/icon`) y el estudio funciona de inmediato con `screens/_ejemplo.js`.
- Con kit: el orden de `--kit-files` es el de los `<script>` (estilos, símbolos, datos de ejemplo, kit, galería). Luego escribe `kit.components` en `studio.config.js` (ver screen-contract.md). El kit debe estar en una carpeta hermana del estudio: `serve.ts` sirve la carpeta padre.
- Un estudio existente no se pisa sin `--force` (con `--force` se reemplaza el motor; config, flows, README y screens se respetan).
- Si el proyecto ya tiene servidor, basta replicar su ruta `/api/studio-comments` (GET devuelve el arreglo; POST fusiona por id) y escribir de forma atómica.

## 2. Inventario y port de pantallas existentes

Antes de dibujar nada, inventaría lo que ya existe (mocks HTML sueltos, ASCII, análisis, pantallas del código): una fila por pantalla con id propuesto, historia, flujo, fuente y estado. Si un mock ya existe, se porta a `S.add` conservando su HTML; no se rediseña en el port. Las historias y los flujos salen de los documentos del proyecto (PRD, análisis), no se inventan. Los textos de las historias de `flows.js` son los del proyecto.

## 3. Paridad visual

Un port está hecho cuando, contra el original:
- el DOM y los estilos calculados coinciden (comparar `outerHTML` normalizado y `getComputedStyle` de nodos clave en cada idioma x apariencia);
- hay cero errores de consola en cada combinación idioma x apariencia;
- cada `pins[].sel` resuelve (un pin que no se dibuja imprime `console.error`);
- la captura lado a lado no muestra diferencias.
No uses miniaturas ni tiras de fotogramas para juzgar animaciones o video: el timing no se ve en estáticos.

## 4. Trabajo en paralelo por flujo

Un sub-agente por archivo de flujo, en grupos de 4 como máximo. Cada uno edita SOLO su `screens/<flujo>.js` y SOLO su línea `steps` en `flows.js`; no toca `studio.*`, `index.html` ni git. El orquestador corre `new-studio.ts --sync` una vez al final para los `<script>`, y un único agente documentador hace los commits. En el brief: ruta del contrato (`references/screen-contract.md`), fuente de cada pantalla, idiomas, y el criterio de paridad del punto 3. Modelo: pasa `model` explícito (Sonnet para portar; Haiku solo para tareas mecánicas como inventarios).

## 5. Iterar: ASCII -> HTML -> código

1. La estructura se discute en el campo `ascii`.
2. Con el ASCII aprobado se ajusta el `html` (kit del proyecto, sin estilos en línea sobre piezas del kit).
3. Solo una pantalla **aprobada** pasa a código; antes se leen sus comentarios en `comments.json`. Marca `status: 'implementada'` al terminar.
Las preguntas abiertas van como pines numerados sobre la pantalla (`pins`), nunca como listas en el chat. Lo que requiera una decisión de la persona se pide por la vía de pendientes del proyecto.

## 6. Comprobar

```sh
python3 <skill>/scripts/check-studio.py http://localhost:4377/studio/ --out <carpeta-capturas> --write
```
Recorre 1440x900 y 390x844, cada idioma x apariencia, todas las vistas, abre cada pantalla y componente, y exige: cero `console.error`/errores de página/peticiones fallidas, pines dibujados, sin scroll horizontal; con `--write` comenta y aprueba y verifica que el servidor guardó. Revisa también las capturas a ojo (franja inferior del móvil incluida). `--write` deja comentarios de prueba en `comments.json`: bórralos o usa un estudio de pruebas.

Si el estudio se va a abrir como página de Ghostex, además (no toca el `comments.json` del estudio: trabaja sobre una copia):
```sh
python3 <skill>/scripts/test-guardado-ghostex.py --studio <estudio>
```
Sirve el `estudio-autocontenido.html` con la misma cabecera CSP `sandbox` que gxserver y su runtime de páginas real, comenta, recarga, corre `bundle.py`, vuelve a publicar con borrador vacío y exige que el comentario siga; y con el borrador roto o sin runtime exige que ningún aviso diga «Guardado» y que salga el aviso rojo fijo. Sin `--studio` prueba la plantilla. Debe salir con código 0.

## 7. Compartir con otras personas (PDG)

El estudio vive en el Estudio de PDG (PRD-55): proyectos, revisores externos invitados por correo, comentarios con elementos señalados e imágenes de referencia.

1. La persona crea el proyecto en https://pdg.marketinc.agency/studio y un token `pdgs_…` (pídelo por la bandeja; nunca en el chat). Guárdalo en `~/.config/pdg-studio/<proyecto>.token`.
2. Prueba sin red: `bun ~/Docs/SaaS/pdg/packages/studio-cli/src/cli.ts push <estudio> --dry-run --out <dir>` (cuenta pantallas y recursos).
3. Sube: `PDG_STUDIO_TOKEN=$(cat ~/.config/pdg-studio/<proyecto>.token) bun …/cli.ts push <estudio>`. Una vez por proyecto, `import-comments <estudio>/comments.json`.
4. Lee y responde comentarios desde ahí: `cli.ts comments [--all] [--json]`, `cli.ts reply <screenId> <texto> [--revisar|--implementada] [--resolves ids]` (`--download-images` baja las imágenes de referencia).
5. Tras cada cambio de pantallas, vuelve a correr `push`; PDG guarda versiones.

### Como página de Ghostex (`ghostex show`)

Ghostex sirve la página con `Content-Security-Policy: sandbox allow-scripts allow-forms allow-popups`: origen opaco, así que `localStorage` lanza `SecurityError`, `/api/studio-comments` no existe (solo lo da `serve.ts`) y las descargas están bloqueadas. Lo único que persiste en disco es el borrador de la página (`ghostex.saveDraft` / `ghostex.draft`), y cada `ghostex show` crea una página con **id y borrador nuevos, vacíos**. El motor ya lo maneja: guarda cada comentario en el borrador, lo relee de `<página>/draft` para confirmar, muestra un aviso rojo fijo si no quedó, y «Exportar comentarios» abre el JSON para copiar. Lo que te toca a ti:

1. **Siempre `python3 <estudio>/bundle.py` antes de cada `ghostex show`.** Recoge en `comments.json` los borradores de todas las páginas publicadas desde `estudio-autocontenido.html` (y `comments-recuperados-*.json`) y los embebe como semilla; sin eso, la página nueva arranca vacía y lo comentado en la anterior queda varado en su borrador.
2. Publica `estudio-autocontenido.html` (no `index.html`): `ghostex show <estudio>/estudio-autocontenido.html --title "…"`. Tope: 8 MiB con imágenes (`bundle.py` avisa).
3. Antes de publicar, `scripts/test-guardado-ghostex.py --studio <estudio>` en verde.
4. Antes de leer comentarios para trabajar, corre `bundle.py` y lee `comments.json`: los de Ghostex no están ahí hasta entonces.

Un comentario perdido no se nota: una página que dice «Guardado» sin haber guardado se ve igual que una que sí. Por eso la regla dura del motor es nunca decir «Guardado» sin confirmarlo contra lo que quedó en disco.

### Respaldo local (túnel)

Nunca como Artifact de claude.ai: su base rechazó escrituras del propio dueño (`invalid_argument`) y quien no tenía sesión veía otro estudio. Se perdieron comentarios.

1. `bun <estudio>/serve.ts` (puerto 4377 por defecto).
2. `cloudflared tunnel --no-autoupdate --url http://127.0.0.1:4377` y comparte `<url>/studio/`. Todos ven y escriben el mismo `comments.json`; cada cliente sondea cada 5 s y envía solo los comentarios que cambió, y el servidor fusiona por `id`.
3. El túnel rápido cambia de URL al reiniciarse. Para una fija, la persona corre `cloudflared tunnel login` (pídelo por la bandeja) y creas un túnel con nombre.
4. Sin contraseña: cualquiera con el enlace comenta. Dilo al compartir.

## 8. Atender comentarios sin perder ninguno

- Antes de responder "Cambiado", verifica en el html (mídelo con un barrido headless: botones a su altura, pills con ícono, sin recortes). Una respuesta que no se ve en la pantalla es peor que no responder.
- Cada pantalla corregida recibe un comentario `kind: "revisar"` con el `at` real y una línea de qué cambió.
- Aprobar una pantalla resuelve todos sus comentarios abiertos (lo hace el motor).
- Al empezar una sesión, lista los comentarios del dueño sin respuesta posterior (orden cronológico) y atiende esos primero.

## 9. Mapa de producto: niveles y estado en la app

Capturas en modo escritorio: viewport de `desktopWidth` (1440 o 1920) × alto libre, `device_scale_factor: 1`, JPEG ~q80, y `full_page` o recorte por sección. Una pantalla capturada puede ser su propio html (`<div style="position:relative"><img src="captures/x-1440.jpg" style="width:100%"></div>` con anclas absolutas para los pines en %); `app.capture` con la misma ruta no se duplica en el cajón.

Objetivo: que el estudio conteste tres preguntas. Cuál es el flujo mínimo para llegar a producción, qué pantallas hacen falta y cuáles ya existen en la app. Lo responde la vista Producto.

1. **Inventariar rutas.** Lista cada ruta o pantalla del código (carpetas de rutas, pasos de cuestionarios, hojas y modales) y agrúpalas en las áreas del producto que defina la persona (`S.group`). Marca lo que no es producto (herramientas de desarrollo, rutas de depuración) como "fuera del mapa".
2. **Proponer niveles.** Reparte cada flujo o pantalla en `mvp` (lo mínimo para producción), `v1` (mejora lo que ya existe) e `ideal` (visión completa). Es una propuesta: se la enseñas a la persona en el estudio y ella decide; nada sale del alcance por caer en V1 o Ideal, solo cambia el orden. Guarda la fuente del mapa en un `PRODUCT-MAP.md` junto al estudio.
3. **Capturar la app.** Para cada pantalla existente, una captura real desde el simulador o el dispositivo, guardada en `captures/` dentro del estudio y enlazada en `app.capture`. El estado de cada pantalla se pone solo con la captura delante: nunca por leer el código ni de memoria.
4. **Poner el estado.** `en-app` si la captura coincide con lo aprobado o no hay rediseño pendiente; `cambios` si existe pero hay un mock aprobado o comentarios sin código; `mock` si solo existe en el estudio; `falta` si no existe en ningún lado (va en ASCII).
5. **Ligar con el backlog.** Toda pantalla aprobada abre una tarea (`mcp__backlog__backlog`); no se cierra hasta tener la captura en la app y `app.state = 'en-app'`. Cobertura lista las "Aprobadas que no están en la app" para revisar que ninguna se quede sin tarea.
6. **Comprobar.** `check-studio.py` abre Producto, recorre los filtros de nivel y falla si una captura no carga.
