---
name: estudio-pantallas
description: Construye en cualquier proyecto un estudio de pantallas de una sola página para revisar las pantallas de una app por flujo (carriles con flechas, teléfono grande o ventana de escritorio, ASCII, por qué existe, enlaces, componentes del kit, preguntas como pines numerados, comentarios con Aprobar / Pedir cambios guardados en comments.json, vistas Flujos / Producto / Componentes / Cobertura / Comentarios, mapa de producto por nivel (MVP / V1 / Ideal) con el estado de cada pantalla en la app, compartible por túnel de Cloudflare). Úsalo cuando pidan "estudio de pantallas", "panel de revisión de pantallas", "screen studio", "review all screens by flow", "como el de Baby Cocoon", "como el de FitIQ", "mapa de pantallas por flujo", "Figma en el repo", "estudio de pantallas en escritorio" o invoquen /estudio-pantallas.
---

# Estudio de pantallas

Motor genérico y sin build (HTML + JS clásico + CSS, servidor con bun). Se instala con un script, se configura en `studio.config.js` y se llena con archivos `screens/<flujo>.js`. Funciona con un kit de UI del proyecto o, sin kit, con un phone kit mínimo incluido.

## Pasos

1. **Entender el proyecto.** Localiza dónde viven los mocks, el kit de UI (si hay), las historias/PRD y el servidor del proyecto. Pregunta solo lo que no se pueda deducir: marca, idiomas de pantalla, carpeta destino.
2. **Crear el estudio** (no sobrescribe uno existente sin `--force`):
   ```sh
   bun ~/.agents/skills/estudio-pantallas/scripts/new-studio.ts <carpeta>/studio --brand "Nombre" \
       [--langs es,en] [--port 4377] [--accent "#D4FF3D"] [--device phone|desktop] \
       [--kit-global KIT --kit-dir ../kit --kit-files kit.css,sf-symbols.js,kit.js]
   ```
   Sin `--kit-dir` instala `phone-kit.css/js` (clases `.m-*`, `PK.nav/cell/tabbar/icon`). Con kit, el orden de `--kit-files` es el de los `<script>`; la carpeta del kit debe ser hermana del estudio.
3. **Configurar** `studio.config.js` (marca, logo, idiomas, apariencias, acento, `device`, `kit.global`, `kit.components`). Con kit propio, escribe el adaptador `kit.components` (ver `references/screen-contract.md`, sección "Adaptador del kit") para activar la vista Componentes y el rastreo de uso.
4. **Inventariar y portar** las pantallas existentes antes de diseñar nada; escribe historias y flujos en `flows.js` y una pantalla por `S.add` en `screens/<flujo>.js`. Contrato: `references/screen-contract.md`; ejemplo comentado: `screens/_ejemplo.js`. Con muchos flujos, un sub-agente por flujo en paralelo (detalles en `references/workflow.md`).
5. **Mapa de producto** (cada estudio responde: cuál es el flujo mínimo para producción, qué pantallas hacen falta y cuáles ya existen en la app). Declara grupos y niveles en `flows.js` (`S.group`, `tier` en `S.flow`) y el estado real de cada pantalla en `app` (`state`, `route`, `capture`), comprobado con una captura de la app. Procedimiento en `references/workflow.md`, sección 9.
6. **Registrar los scripts**: `bun ~/.agents/skills/estudio-pantallas/scripts/new-studio.ts --sync <carpeta>/studio`.
7. **Abrir**: `bun <carpeta>/studio/serve.ts` (imprime URL local y de red; `PORT=` cambia el puerto).
8. **Comprobar** (puerta de calidad):
   ```sh
   python3 ~/.agents/skills/estudio-pantallas/scripts/check-studio.py http://localhost:4377/studio/ --out <capturas> [--write]
   ```
   Cero errores de consola/peticiones, todas las vistas (Producto incluida, con sus filtros de nivel y las capturas de la app), cada pantalla y componente abiertos, pines dibujados, sin scroll horizontal en 390 px. Mira también las capturas.
   Si se abrirá como página de Ghostex, además (código 0 obligatorio; trabaja sobre una copia):
   ```sh
   python3 ~/.agents/skills/estudio-pantallas/scripts/test-guardado-ghostex.py --studio <carpeta>/studio
   ```
9. **Página de Ghostex** (si la persona lo revisa en Ghostex): `python3 <carpeta>/studio/bundle.py` y después `ghostex show <carpeta>/studio/estudio-autocontenido.html`. **`bundle.py` antes de cada `ghostex show`, siempre** (`references/workflow.md`, sección 7).
10. **Compartir** subiéndolo al Estudio de PDG (https://pdg.marketinc.agency/studio) con `pdg-studio push`; el túnel de Cloudflare queda solo como respaldo local. Nunca como Artifact de claude.ai (`references/workflow.md`, sección 7).
11. **Atender comentarios** (en Ghostex, corre antes `bundle.py` para traer los borradores a `comments.json`): verificar cada cambio en el html antes de marcarlo `revisar` (sección 8).

## Teléfono o escritorio

`device` en `studio.config.js` (o `--device` al crear): `'phone'` (por defecto, marco de 393 × 852) o `'desktop'` (ventana de navegador de `desktopWidth` × `desktopHeight`, 1440 × 900 por defecto; 1920 si las capturas son de 1920). Elige escritorio cuando la app se usa sobre todo en computadora (paneles, back-office, analítica). En escritorio la barra del navegador muestra `s.url` o `s.route`, las miniaturas miden 360 px, el cajón da el ancho a la pantalla (información a la derecha) y una pantalla que ya es la captura no la repite en «En la app». Capturas: a `desktopWidth` con `device_scale_factor` 1 (ver `references/workflow.md`, sección 9).

## Reglas que no se saltan

- Orden de trabajo: **ASCII -> HTML -> código**. Solo una pantalla **aprobada** pasa a código, y antes se leen sus comentarios en `comments.json`.
- Las preguntas abiertas van como **pines numerados** (`pins: [{n, sel, title, text}]`) sobre la pantalla, nunca como lista en el chat.
- Al portar un mock existente, paridad visual con el original: mismo DOM y estilos calculados, cero errores en cada idioma x apariencia, pines que resuelven.
- `html` de pantalla es función `({l, theme}) => string` cuando hay idiomas; lee idioma y datos dentro, nunca al cargar.
- Sin emoji en la interfaz; iconos del kit o SVG en línea. Sin nombres de proveedores en textos visibles.
- Sub-agentes por flujo: cada uno edita solo su `screens/<flujo>.js` y su línea `steps`; nadie toca `studio.*` ni git salvo el documentador.
- Nunca publiques el estudio como Artifact de claude.ai.
- **Nunca decir «Guardado» sin confirmar que quedó en disco.** Un aviso de guardado sale solo tras comprobarlo (respuesta del servidor, o el borrador de Ghostex releído); si no se pudo, aviso rojo fijo, nunca un toast optimista. Si tocas el guardado en `studio.js`, `scripts/test-guardado-ghostex.py` debe seguir en verde. El 15-nov-2026 se perdió 1 h de retro: Ghostex bloquea `localStorage` y el estudio decía «Guardado» igual.
- **`bundle.py` antes de cada `ghostex show`.** Cada publicación es una página con borrador vacío; `bundle.py` junta los borradores de las anteriores en `comments.json` y los embebe.
- Todo pill, chip y segmento lleva ícono; `.m-btn` nunca se encoge (`flex:none`); contenido largo hace scroll con botones fijos abajo.
- Toda pantalla aprobada abre una tarea en el backlog con `mcp__backlog__backlog` y no se cierra hasta capturarla en la app y poner `app.state = 'en-app'`. Una aprobada que no está en la app sale con el aviso "Aprobada · falta en la app" en el cajón, en Producto y en Cobertura.
- El mapa de producto: cada pantalla con `tier` y `app.state` comprobado con captura real (nunca de memoria ni por leer el código); los niveles son una propuesta que decide la persona, y nada sale del alcance por estar en V1 o Ideal.
- Aprobar una pantalla resuelve sus comentarios abiertos; los comentarios se muestran en orden cronológico.

## Qué trae

- `assets/engine/`: `studio.js`, `studio.css`, `serve.ts` (comentarios con fusión por id y escritura atómica, escucha en 0.0.0.0), `bundle.py` (un solo HTML para Ghostex, con los comentarios de páginas anteriores), `phone-kit.css/js`, y plantillas (`index.html`, `studio.config.js`, `flows.js`, `screens/_ejemplo.js`, `README.md` del proyecto).
- `scripts/new-studio.ts` (crear / `--sync`), `scripts/check-studio.py` (verificación con playwright) y `scripts/test-guardado-ghostex.py` (comentar en una página de Ghostex simulada con su CSP y runtime reales: sobrevive a recargar y republicar, y nunca dice «Guardado» sin disco).
- `references/screen-contract.md`: contrato de `S.add` / `S.flow` / `S.story` / `S.group` (incluye `tier` y `app`), estados, esquema de comentarios, adaptador del kit.
- `references/workflow.md`: puesta en marcha, inventario y port, paridad, paralelismo, comprobación, compartir en PDG (o por túnel) y atención de comentarios.
