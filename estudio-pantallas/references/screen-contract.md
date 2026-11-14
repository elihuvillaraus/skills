# Contrato de pantallas, flujos e historias

Ejemplo vivo y comentado: `assets/engine/screens/_ejemplo.js` (en el estudio generado: `screens/_ejemplo.js`).

## Contenido
- S.add (pantalla)
- S.flow (flujo), S.story (historia) y S.group (grupo)
- Producto: tier y app
- Pines de preguntas
- Estados y comentarios (esquema de comments.json)
- Adaptador del kit (kit.components)
- Reglas

## S.add (pantalla)

Un archivo de pantallas es un script clásico (sin módulos) que corre `S.add({...})`. Se carga en `index.html` después de `studio.js` y `flows.js` (`bun scripts/new-studio.ts --sync <estudio>` regenera los `<script>`).

| Campo | Tipo | Nota |
|---|---|---|
| `id` | string kebab, único | lo usan `flows.js` (`steps`) y `links[].to`; un id repetido da `console.warn` |
| `title` | string o `{es,en}` | |
| `story` | string | ids de `S.story` separados por espacio; la vista Cobertura los cruza |
| `why` | string o `{es,en}` | por qué existe |
| `states` | string[] | otros estados y dónde se ven (opcional) |
| `links` | `[{to, label}]` | qué lleva a qué; la etiqueta sale en la flecha del carril si `to` es el siguiente paso |
| `ascii` | string | boceto de texto; pestaña ASCII |
| `html` | string o `({l, theme}) => string` | opcional si hay `ascii` (el teléfono muestra el ASCII); se llama en cada render: leer idioma y datos DENTRO, nunca al cargar |
| `pins` | `[{n, sel, title, text}]` | ver abajo |
| `status` | `propuesta` `cambios` `aprobada` `implementada` | los comentarios con `kind` lo sobrescriben (el más nuevo gana); `implementada` no se sobrescribe |
| `tier` | `mvp` `v1` `ideal` | opcional; por defecto el del flujo y luego `mvp` |
| `app` | `{state, route, capture, note}` | opcional; ver "Producto: tier y app" |
| opcionales | `route`, `mirrors`, `caption` (lista), `group` (etiqueta en el carril), `notes` | texto o `{es,en}` |

`l` es uno de `STUDIO_CONFIG.screenLangs`; `theme` es uno de `themes` (el teléfono recibe la clase `theme-<id>`). Cada campo de texto puede ser string o `{es, en}`; si falta el idioma se usa el primero configurado.
Dentro del teléfono, `data-go="id"` en cualquier elemento navega a esa pantalla al tocarlo en el cajón.

## S.flow y S.story

```js
S.story('H1', 'Texto de la historia');            // en flows.js
S.flow({ id, name, who, why, steps: ['id-pantalla', ...] });   // name/who/why: string o {es,en}
```
`steps` van en el orden en que alguien las recorre; un id sin pantalla aparece en Cobertura como "paso sin pantalla". Una pantalla fuera de todo flujo aparece como huérfana.

## Teléfono o escritorio (STUDIO_CONFIG.device)

- `device: 'phone'` (por defecto): el html se dibuja a `phoneWidth` (393) y la miniatura muestra las primeras `phoneHeight` (852) unidades.
- `device: 'desktop'`: el html se dibuja a `desktopWidth` (1440) dentro de una ventana de navegador; la miniatura muestra las primeras `desktopHeight` (900) unidades. `thumbWidth` (null = 214 / 360) cambia el ancho de la miniatura.
- Campo opcional de pantalla `url`: texto de la barra del navegador en escritorio; sin `url` se usa `route`.
- Si el html de la pantalla ya contiene `<img src="<app.capture>">` (la pantalla ES la captura real), el cajón no repite la captura en «En la app»; el estado y la ruta siguen en la caja «En la app».
- La barra del navegador va fuera del contenido escalado: los selectores de pines y `data-go` no cambian entre modos.

## Producto: tier y app

```js
S.group('g1', 'Onboarding y paywall', 1);           // id, nombre (string o {es,en}), orden; en flows.js
S.flow({ id, name, steps: [...], group: 'g1', tier: 'mvp' });   // group: fila de la vista Producto; tier: columna
S.add({ id, ..., tier: 'v1',                         // opcional: pisa el tier del flujo
        app: { state: 'cambios', route: 'mobile/app/x.tsx', capture: 'captures/x.png', note: 'Qué falta' } });
```
- `tier`: `mvp` (lo mínimo para producción), `v1` (mejora lo que ya existe), `ideal` (visión completa). Un valor desconocido cuenta como `mvp`.
- `app.state`: `en-app` (existe y coincide con lo aprobado, o no tiene rediseño pendiente), `cambios` (existe, pero hay un mock aprobado o comentarios que no llegaron al código), `mock` (solo existe en el estudio), `falta` (no existe en la app ni como mock; va en `ascii`). Sin `app` la pantalla es "sin revisar".
- `app.capture`: ruta relativa al estudio (p. ej. `captures/x.png`) de una captura real de la app; el cajón la muestra junto al teléfono del mock (en móvil y en modo escritorio, debajo). Un archivo que no existe da un 404 y el chequeo falla.
- Una pantalla `aprobada` cuyo `app.state` no es `en-app` muestra "Aprobada · falta en la app" (cajón, Producto) y aparece en Cobertura en "Aprobadas que no están en la app". Cierra el aviso al capturarla y poner `en-app`.
- Con `falta` y sin `html`, basta `ascii`: el teléfono muestra el bloque de texto.
- La vista Producto: filas = grupos (`S.group`; los flujos sin grupo caen en "Sin grupo"), columnas = MVP / V1 / Ideal, contadores por nivel y filtro de nivel; cada fila de pantalla abre el cajón.

## Pines de preguntas

`pins: [{ n: 1, sel: '#grupo-notif', title: 'Pregunta corta', text: 'Detalle con <b>HTML</b>' }]`
`sel` es un selector CSS dentro del teléfono. Se dibuja un punto `Q1` numerado sobre el teléfono grande y la pregunta sale en "Preguntas abiertas". Si el selector no encuentra nada: `console.error("[studio] pin Qn on screen ...")` (error de autoría; los chequeos exigen cero). Usa ids/clases estables en el html. Las preguntas viven en pines, nunca en listas del chat.

## Estados y comentarios

`comments.json` es un arreglo de:
```json
{ "id": "uuid", "screen": "id-pantalla | kit:<slug>", "author": "Nombre", "text": "…", "at": "ISO-8601", "resolved": false, "kind": "aprobada | cambios" }
```
- `kind` solo lo llevan los comentarios que cambian el estado (botones Aprobar / Pedir cambios).
- Los comentarios de componentes usan `screen: "kit:<slug del título>"`.
- El servidor (`serve.ts`) fusiona por `id` y los clientes envían solo lo que cambiaron: nunca se pierden comentarios de otra pestaña o persona.
- Un agente puede añadir respuestas escribiendo comentarios con `id` nuevo (p. ej. `<id>-r1`) y `author: "Claude"`.

## Adaptador del kit (kit.components)

Sin kit, omite esto. Con kit, `studio.config.js` define:
```js
kit: {
  global: 'KIT',                       // global cuyas funciones se envuelven para saber qué usa cada pantalla (null = sin rastreo)
  components: () => [{ id, title, group, description, render: ({ l, theme }) => html, fns?, track? }],
  groups: ['Base', ...],               // orden de grupos (opcional)
  scaffold: ['screen', 'card'],        // funciones que solo envuelven demos
}
```
- Sin `components` (o lista vacía) la vista Componentes y su pestaña se ocultan; sin `global` se oculta el rastreo ("Se usa en", "Componentes en esta pantalla", componentes sin uso).
- Uso: el motor corre `render` de cada componente y `html` de cada pantalla (idiomas x apariencias) con las funciones del global envueltas. `fns` explícito reemplaza el cálculo; `track: false` marca tarjetas que solo muestran tokens o datos.
- Cada tarjeta se dibuja en `.st-kp.theme-<id>`: define `--bg` y `--ink` en tu kit o se usan los del chrome.
- Si tu kit trae una galería (lista de `{título, descripción, h()}`), el adaptador es un `.map` sobre ella (ver el de FitIQ: `SECTIONS(COPY[l])` con la variable global de idioma `L` asignada dentro de `render`).
- Si tu kit usa clases globales de pantalla completa (p. ej. `.screen` con altura fija), añade un CSS extra tras `studio.css` para que dentro de `.st-ph` crezcan con el contenido (`height:auto; min-height:852px`).

## Reglas

- Cada pantalla debe verse bien en todos los idiomas de `screenLangs` y las dos apariencias: números, unidades, primer día de la semana y separadores salen de tablas por idioma, no de literales.
- Sin emoji ni glifos de texto como icono: iconos del kit o SVG en línea. Sin nombres de proveedores en el texto de la UI.
- Nada de reestilizar piezas del kit con estilos en línea: si falta una variante, es una petición al kit.
