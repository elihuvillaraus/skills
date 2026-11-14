/* Pantalla de ejemplo: el contrato completo con comentarios. Copia este archivo a screens/<flujo>.js y reemplaza.

   Un archivo de pantallas es un script clásico (sin módulos) que corre S.add({...}) una vez por pantalla.
   Se carga en index.html DESPUÉS de studio.js y flows.js (con `bun new-studio.ts --sync .` se regeneran los <script>).

   S.add({
     id:      'kebab-unico',           // lo referencian flows.js (steps) y links[].to
     title:   'Texto o { es, en }',
     story:   'H1',                    // ids de S.story() separados por espacios; la vista Cobertura cruza esto
     why:     'Por qué existe.',       // string o { es, en }
     states:  ['otro estado y dónde se ve'],   // opcional
     links:   [{ to: 'otro-id', label: 'Toca X' }],  // a dónde lleva; la etiqueta sale en la flecha del carril
     ascii:   `...`,                   // boceto de texto: se discute la estructura aquí primero
     html:    ({ l, theme }) => '...', // string o función. l = idioma de pantalla, theme = id de apariencia.
                                       // Se llama en cada render: lee idioma y datos DENTRO, nunca al cargar.
     pins:    [{ n: 1, sel: '.css', title: 'Pregunta', text: 'Texto con <b>HTML</b>' }],  // opcional, puntos Q numerados
     status:  'propuesta',             // propuesta | cambios | aprobada | implementada (los comentarios lo sobrescriben)
     // opcionales: route, url (barra del navegador en modo escritorio; sin url se usa route), mirrors, caption (lista de qué dibuja), group (etiqueta en el carril), notes
     tier:    'mvp',                   // opcional: 'mvp' | 'v1' | 'ideal'; por defecto el del flujo y luego 'mvp' (vista Producto)
     app:     { state: 'en-app',       // 'en-app' | 'cambios' | 'mock' | 'falta'; sin app = "sin revisar"
                route: 'app/lista.tsx', // archivo o ruta en el código
                capture: 'captures/lista.png', // captura real de la app (junto al teléfono del mock); la ruta es relativa al estudio
                note: 'Qué falta o qué cambió' },
     // Sin html y con ascii (estado 'falta'): el teléfono muestra el ASCII en lugar de un teléfono vacío.
   });
   Dentro del teléfono, data-go="id-de-pantalla" navega a esa pantalla al tocarlo en el cajón. */
(function () {
const TXT = {
  es: { hoy: 'Hoy', lista: 'Elementos', uno: 'Primer elemento', dos: 'Segundo elemento', sub: 'Toca para ver el detalle', det: 'Detalle', guardar: 'Guardar', ajustes: 'Ajustes', notif: 'Notificaciones', priv: 'Privacidad', privt: 'Quién ve tus datos' },
  en: { hoy: 'Today', lista: 'Items', uno: 'First item', dos: 'Second item', sub: 'Tap to see the detail', det: 'Detail', guardar: 'Save', ajustes: 'Settings', notif: 'Notifications', priv: 'Privacy', privt: 'Who sees your data' },
};
const tr = (l) => TXT[l] || TXT.es;

// <PK>  (ayudantes de phone-kit.js; con un kit propio reemplaza este bloque por llamadas a tu kit)
const lista = (l) => `<div class="m-scroll">
  <h1 class="m-lt">${tr(l).lista}</h1>
  <div class="m-grp">${PK.cell('star', tr(l).uno, tr(l).sub, 'ejemplo-detalle')}${PK.cell('calendar', tr(l).dos, tr(l).sub, 'ejemplo-detalle')}</div>
</div>${PK.tabbar([[tr(l).hoy, 'star'], [tr(l).ajustes, 'gear', 'ejemplo-ajustes']], 0)}`;
const detalle = (l) => `${PK.nav(tr(l).det, { back: tr(l).lista })}<div class="m-scroll">
  <div class="m-card"><p class="m-cap">${tr(l).uno}</p><p class="m-stat">128</p></div>
  <button class="m-btn" type="button">${tr(l).guardar}</button>
</div>`;
const ajustes = (l) => `<div class="m-scroll">
  <h1 class="m-lt">${tr(l).ajustes}</h1>
  <div class="m-grp" id="grupo-notif">${PK.cell('bell', tr(l).notif)}${PK.cell('lock', tr(l).priv)}</div>
</div>${PK.tabbar([[tr(l).hoy, 'star', 'ejemplo-lista'], [tr(l).ajustes, 'gear']], 1)}`;
const privacidad = (l) => `${PK.nav(tr(l).priv, { back: tr(l).ajustes })}<div class="m-scroll">
  <div class="m-card"><p class="m-cap">${tr(l).privt}</p><div class="m-row" style="margin-top:8px"><span class="m-toggle on"></span><span>${tr(l).notif}</span></div></div>
</div>`;
// </PK>

S.add({
  id: 'ejemplo-lista',
  title: { es: 'Lista', en: 'List' },
  story: 'H1',
  why: 'Primera pantalla de ejemplo: lo que se ve al abrir.',
  links: [{ to: 'ejemplo-detalle', label: { es: 'Toca un elemento', en: 'Tap an item' } }],
  app: { state: 'en-app', route: 'app/lista.tsx' }, // añade capture: 'captures/lista.png' cuando exista el archivo
  ascii: `┌──────────────────────┐
│ Elementos            │
│ ┌──────────────────┐ │
│ │ Primer elemento ›│ │
│ │ Segundo elemento›│ │
│ └──────────────────┘ │
│  [Hoy]    [Ajustes]  │
└──────────────────────┘`,
  html: ({ l }) => lista(l),
});

S.add({
  id: 'ejemplo-detalle',
  title: { es: 'Detalle', en: 'Detail' },
  story: 'H1 H2',
  why: 'Segunda pantalla de ejemplo, alcanzable desde la lista.',
  app: { state: 'cambios', route: 'app/detalle.tsx', note: 'El mock aprobado cambia el botón Guardar; falta en el código.' },
  links: [],
  ascii: `┌──────────────────────┐
│ < Elementos  Detalle │
│ ┌──────────────────┐ │
│ │ Primer elemento  │ │
│ │ 128              │ │
│ └──────────────────┘ │
│  [      Guardar    ] │
└──────────────────────┘`,
  html: ({ l }) => detalle(l),
});

S.add({
  id: 'ejemplo-ajustes',
  title: { es: 'Ajustes', en: 'Settings' },
  story: 'H2',
  tier: 'v1',
  app: { state: 'mock' },
  why: 'Pantalla con un pin: cada pregunta abierta se numera sobre el teléfono, nunca va en una lista de chat.',
  links: [{ to: 'ejemplo-privacidad', label: { es: 'Toca Privacidad', en: 'Tap Privacy' } }, { to: 'ejemplo-lista', label: { es: 'Pestaña Hoy', en: 'Today tab' } }],
  ascii: `┌──────────────────────┐
│ Ajustes              │
│ ┌──────────────────┐ │
│ │ Notificaciones  ›│ │
│ │ Privacidad      ›│ │
│ └──────────────────┘ │
└──────────────────────┘`,
  pins: [{ n: 1, sel: '#grupo-notif', title: { es: '¿Agrupar o separar?', en: 'Group or split?' }, text: { es: '¿Notificaciones y privacidad van juntas en un grupo? Responde con un comentario.', en: 'Do notifications and privacy share one group? Answer with a comment.' } }],
  html: ({ l }) => ajustes(l),
});
S.add({
  id: 'ejemplo-privacidad',
  title: { es: 'Privacidad', en: 'Privacy' },
  story: 'H2',
  why: 'Cuarta pantalla de ejemplo: el flujo Ajustes ya tiene dos.',
  app: { state: 'falta', note: 'No existe en la app; con estado falta puedes omitir html y dejar solo ascii.' },
  links: [],
  ascii: `┌──────────────────────┐
│ < Ajustes Privacidad │
│ ┌──────────────────┐ │
│ │ (o) Notificaciones│ │
│ └──────────────────┘ │
└──────────────────────┘`,
  html: ({ l }) => privacidad(l),
});
})();
