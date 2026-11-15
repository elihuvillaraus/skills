# Estudio de pantallas de __BRAND__

Todas las pantallas agrupadas por flujo, cómo se conectan, por qué existe cada una y comentarios guardados en el repo.

## Abrirlo

```sh
bun __DIRPATH__serve.ts
# http://localhost:__PORT__/__DIR__/   (también imprime la URL de red para abrirlo en el teléfono)
```

Con el servidor, los comentarios se escriben en `comments.json` (ruta `/api/studio-comments`, mezcla por id). Si abres `index.html` directo, se quedan en el navegador; usa "Exportar comentarios" y guarda el archivo encima de `comments.json`.
Como página de Ghostex: `python3 __DIRPATH__bundle.py` y luego `ghostex show __DIRPATH__estudio-autocontenido.html`. Ghostex sirve la página con CSP `sandbox` (sin `localStorage` ni `/api/studio-comments`): cada comentario se guarda en el borrador de la página y la página lo confirma releyéndolo; si no pudo, muestra un aviso rojo fijo y nunca «Guardado». Cada publicación crea una página con borrador vacío: **corre `bundle.py` antes de cada `ghostex show`**, que junta en `comments.json` los borradores de las páginas anteriores y los embebe.
Parámetros: `?l=es&t=light` (idioma y apariencia de las pantallas) y `#id-de-pantalla` para abrir una pantalla.

## Vistas

- **Flujos:** un carril por recorrido, con flechas que dicen qué se toca para avanzar, conteo de estados por flujo y filtro de estado.
- **Componentes:** el kit del proyecto (solo si `studio.config.js` define `kit.components`). Cada tarjeta se dibuja en vivo; "Se usa en" se calcula envolviendo el global del kit (`kit.global`).
- **Cobertura:** historias con sus pantallas; avisa de pantallas sin flujo, pasos sin pantalla, flujos vacíos y componentes sin uso.
- **Comentarios:** todos, abiertos primero.
- **Cajón (al tocar una pantalla):** teléfono grande (o ventana de navegador con `device: 'desktop'` en `studio.config.js`), ASCII, por qué existe, componentes, a dónde lleva y desde dónde llegas, preguntas abiertas (puntos Q numerados sobre el teléfono), comentarios, "Aprobar" y "Pedir cambios".

Atajos: `Esc` cierra, `←`/`→` anterior/siguiente en el flujo, `/` busca, `Ctrl/Cmd+Enter` envía el comentario. En 390 px: barra de pestañas abajo y hoja a pantalla completa con pestañas.

## Cómo iteramos

Siempre en este orden: **ASCII -> HTML -> código**. Los cambios de estructura se discuten en el ASCII; con el ASCII aprobado se ajusta el HTML; solo una pantalla **aprobada** pasa a código, y antes de implementarla se leen sus comentarios en `comments.json`. Las preguntas abiertas van como pines numerados sobre la pantalla, no en el chat.

## Archivos

- `index.html`: carga el kit (si hay), `studio.config.js`, `studio.js`, `flows.js` y `screens/*.js`.
- `studio.config.js`: marca, idiomas, apariencias, acento, kit.
- `flows.js`: historias (`S.story`) y carriles (`S.flow`) con ids de pantalla en `steps`.
- `screens/*.js`: una pantalla por `S.add({...})`; `screens/_ejemplo.js` trae el contrato comentado.
- `comments.json`: comentarios (`id, screen, author, text, at, resolved, kind?`).
- `bundle.py`: genera `estudio-autocontenido.html` (un solo archivo) para Ghostex y recoge sus comentarios.
- `serve.ts`: servidor local; para compartir, túnel de Cloudflare (`cloudflared tunnel --url http://127.0.0.1:4377`).

## Agregar una pantalla

1. Escríbela en `screens/<flujo>.js` con `S.add` (copia la forma de `_ejemplo.js`).
2. Agrega su id a `steps` del flujo en `flows.js`.
3. Regenera los `<script>` de `index.html` con `bun <skill>/scripts/new-studio.ts --sync .`, o agrégalo a mano entre `screens:start` y `screens:end`.
4. Ábrela en cada idioma y apariencia: sin errores en la consola y cada `pins[].sel` debe encontrar su elemento.
