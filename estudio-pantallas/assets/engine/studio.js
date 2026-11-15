// Estudio de pantallas: registro, render y comentarios. Sin build; funciona en file:// y con serve.ts.
// Todo lo propio del proyecto vive en window.STUDIO_CONFIG (studio.config.js, se carga ANTES que este archivo).
// Contrato de pantallas: references/screen-contract.md del skill (S.add / S.flow / S.story).
(function () {
  const DEF = {
    brand: 'Estudio', logo: null, title: null, intro: null,
    uiLang: 'es', screenLangs: ['es'], locales: { es: 'es-MX', en: 'en-US' },
    themes: ['dark', 'light'], defaultTheme: 'dark',
    storagePrefix: 'studio', accent: '#D4FF3D', onAccent: '#111111',
    device: 'phone',                       // 'phone' | 'desktop' (marco de navegador)
    phoneWidth: 393, phoneHeight: 852,
    desktopWidth: 1440, desktopHeight: 900,
    thumbWidth: null,                      // null = 214 en teléfono, 360 en escritorio
    commentsApi: '/api/studio-comments', commentsFile: 'comments.json',
    ui: {}, kit: {},
  };
  const CFG = Object.assign({}, DEF, window.STUDIO_CONFIG || {});
  CFG.kit = Object.assign({ global: null, components: null, groups: null, scaffold: [] }, CFG.kit || {});
  const THEME_LABELS = { dark: { es: 'Oscuro', en: 'Dark' }, light: { es: 'Claro', en: 'Light' } };
  const THEMES = CFG.themes.map((t) => (typeof t === 'string' ? { id: t, label: THEME_LABELS[t] || { es: t, en: t } } : t));
  const LANGS = CFG.screenLangs.length ? CFG.screenLangs : ['es'];
  // Tamaño de diseño de la pantalla: teléfono o escritorio (CFG.device). Todo lo demás lee PW / PH / TW.
  const DESK = CFG.device === 'desktop';
  const PW = DESK ? CFG.desktopWidth : CFG.phoneWidth;
  const PH = DESK ? CFG.desktopHeight : CFG.phoneHeight;
  const TW = CFG.thumbWidth || (DESK ? 360 : 214);

  const S = (window.S = { config: CFG, screens: {}, flows: [], stories: {}, kit: {}, kitOrder: [], uses: {}, lang: LANGS[0], theme: THEMES.some((t) => t.id === CFG.defaultTheme) ? CFG.defaultTheme : THEMES[0].id });

  // ---------- textos de la interfaz (es por defecto; CFG.ui los sobrescribe) ----------
  // "a|b" = singular|plural según {n}.
  const DICT = {
    es: {
      title: 'Estudio de pantallas', search: 'Buscar pantalla, historia o componente', settings: 'Ajustes del estudio', showIn: 'Ver pantallas en',
      langAria: 'Idioma de las pantallas', themeAria: 'Apariencia de las pantallas', export: 'Exportar comentarios', viewAria: 'Vista',
      'v.mapa': 'Flujos', 'v.producto': 'Producto', 'v.componentes': 'Componentes', 'v.cobertura': 'Cobertura', 'v.comentarios': 'Comentarios',
      'map.title': 'Pantallas de {brand}, por flujo',
      'map.text': 'Cada carril es un recorrido real de una persona. Toca una pantalla para ver el HTML grande, su ASCII, su razón de ser y comentar. Las flechas dicen qué se toca para avanzar.',
      'flow.statAria': 'Estado de las pantallas de este flujo', 'flow.empty': 'Este flujo todavía no tiene pantallas.', nomatch: 'Nada coincide con ese estado o búsqueda.',
      filterAria: 'Filtrar por estado', all: 'Todas',
      'st.propuesta': 'propuesta', 'st.cambios': 'con cambios', 'st.aprobada': 'aprobada', 'st.implementada': 'implementada',
      'pl.propuesta': 'Propuestas', 'pl.cambios': 'Con cambios', 'pl.aprobada': 'Aprobadas', 'pl.implementada': 'Implementadas',
      'n.aprobada': '{n} aprobada|{n} aprobadas', 'n.propuesta': '{n} propuesta|{n} propuestas', 'n.cambios': '{n} con cambios', 'n.implementada': '{n} implementada|{n} implementadas',
      'n.comment': '{n} comentario|{n} comentarios', open: 'Abrir {x}',
      'kit.title': 'Componentes del kit',
      'kit.text': 'Cada tarjeta se ve en el idioma y la apariencia que elegiste arriba. Toca una para ver dónde se usa, comentar y aprobarla.',
      'kit.unusedN': '{n} sin ninguna pantalla.', 'kit.base': 'Base', 'kit.count': '{n} componentes', 'kit.usedIn': 'Se usa en {n} pantalla|Se usa en {n} pantallas', 'kit.noscreen': 'Sin pantalla', 'kit.tokens': 'Tokens o datos del kit',
      'cov.title': 'Cobertura',
      'cov.text': 'Cada pantalla existe por una historia. Si una historia no tiene pantallas, falta algo; si una pantalla no tiene historia ni flujo, sobra.{kit}',
      'cov.kit': ' Cada componente del kit debería estar en al menos una pantalla.', 'cov.screens': 'Pantallas', 'cov.comps': 'Componentes', 'cov.stories': 'Historias', 'cov.nostory': 'Sin pantallas', 'cov.review': 'Revisar',
      'cov.orphans': 'Pantallas fuera de todo flujo: ', 'cov.missing': 'Pasos sin pantalla: ', 'cov.emptyFlows': 'Flujos sin pantallas: ', 'cov.unknown': 'Historias de pantallas que no están en flows.js: ', 'cov.unused': 'Componentes sin ninguna pantalla ({n}): ',
      'com.title': 'Comentarios', 'com.none': 'Todavía no hay comentarios.', 'com.shared': 'Se guardan para todos los que abren este estudio; Claude los copia al repo.',
      'com.server': 'Se guardan en {file}.', 'com.local': 'Modo sin servidor: se guardan en este navegador. Corre bun serve.ts para escribirlos en el repo, o exporta.',
      anon: 'Anónimo', reopen: 'Reabrir', resolve: 'Resolver',
      why: 'Por qué existe', storyFlow: 'Historia y flujo', nostory: 'Sin historia', compsHere: 'Componentes en esta pantalla', noneKit: 'Ninguno del kit.', draws: 'Qué dibuja', exists: 'Existe: ',
      questions: 'Preguntas abiertas', goes: 'Lleva a', missingLink: '{x} (falta)', endFlow: 'Fin del recorrido.', from: 'Llegas desde', entry: 'Punto de entrada.',
      what: 'Qué es', nodesc: 'Sin descripción.', group: 'Grupo: ', fns: 'Funciones del kit', notFns: 'Esta tarjeta muestra tokens o datos, no funciones del kit.', usedInH: 'Se usa en', cantCompute: 'No se puede calcular: la tarjeta no llama funciones del kit.', noUse: 'Ninguna pantalla usa este componente. Está en el kit pero no se ha dibujado en ningún mock.',
      'tab.screen': 'Pantalla', 'tab.comp': 'Componente', 'tab.ascii': 'ASCII', 'tab.info': 'Info', 'tab.comments': 'Comentarios', sections: 'Secciones',
      noAscii: 'Sin ASCII todavía.', screenN: 'pantalla', compN: 'componente', langOf: 'Idioma de la {x}', themeOf: 'Apariencia de la {x}', closeKey: 'Cerrar (Esc)', prev: 'Anterior (←)', next: 'Siguiente (→)',
      yourName: 'Tu nombre', commentThis: 'Comentar {x}', commentOn: 'Comentario sobre {x}', thisScreen: 'esta pantalla', thisComp: 'este componente', comment: 'Comentar', changes: 'Pedir cambios', approve: 'Aprobar {x}',
      approvedS: 'Pantalla aprobada.', approvedC: 'Componente aprobado.', asks: 'Pide cambios: ', seeComments: 'ver comentarios', commentsH: 'Comentarios',
      noComments: 'Sin comentarios.',
      saved: 'Guardado en {file}', savedLocalPush: 'Guardado en este navegador; se subirá al recargar', serverDown: 'Servidor apagado: guardado en este navegador; se subirá al recargar',
      savedLocal: 'Guardado en este navegador. Usa "Exportar comentarios" o abre el estudio desde serve.ts', savedAll: 'Comentario guardado para todos', saveFail: 'No se pudo guardar el comentario: ',
      syncLost: 'Los comentarios dejaron de sincronizarse; recarga la página', errIn: 'Error en {x}: {m}',
      'com.gx': 'Se guardan en el borrador de esta página de Ghostex, en disco: sobreviven a cerrar la ventana y a reiniciar Ghostex. Al volver a generar el estudio (bundle.py) se copian a comments.json.',
      savedGx: 'Guardado en Ghostex (borrador de la página)', gxFail: 'NO se guardó en Ghostex. Copia tus comentarios con «Exportar comentarios» antes de cerrar.',
      noStore: 'Los comentarios de esta vista NO se están guardando (el navegador bloquea el almacenamiento). Usa «Exportar comentarios» antes de cerrar.',
      exportH: 'Comentarios ({n})', exportP: 'Copia este texto y guárdalo como comments.json.', copy: 'Copiar', copied: 'Copiado', close: 'Cerrar',
      'prod.title': 'Producto: lo mínimo para producción', 'prod.text': 'Filas: grupos de pantallas. Columnas: MVP (lo mínimo para producción), V1 (mejora lo que ya existe) e Ideal (la visión completa). Cada pantalla dice si ya está en la app, comprobado con una captura real.',
      tierAria: 'Filtrar por nivel', 'prod.n': '{n} pantalla|{n} pantallas', 'prod.nApp': '{n} en la app', 'prod.nCambios': '{n} con cambios aprobados sin código', 'prod.nMock': '{n} solo mock', 'prod.nFalta': '{n} falta|{n} faltan', 'prod.nNone': '{n} sin revisar', 'prod.nMiss': '{n} aprobada sin estar en la app|{n} aprobadas sin estar en la app',
      'prod.none': 'Sin pantallas en este nivel.', 'prod.nogroup': 'Sin grupo', 'tier.mvp': 'MVP', 'tier.v1': 'V1', 'tier.ideal': 'Ideal',
      'app.en-app': 'en la app', 'app.cambios': 'cambios sin código', 'app.mock': 'solo mock', 'app.falta': 'falta', 'app.none': 'sin revisar',
      'app.h': 'En la app', 'app.tier': 'Nivel', 'app.alt': 'Captura de {x} en la app', 'app.nocap': 'Sin captura todavía.', 'warn.approvedMissing': 'Aprobada · falta en la app', 'cov.approvedMissing': 'Aprobadas que no están en la app',
    },
    en: {
      title: 'Screen studio', search: 'Search screen, story or component', settings: 'Studio settings', showIn: 'Show screens in',
      langAria: 'Screen language', themeAria: 'Screen appearance', export: 'Export comments', viewAria: 'View',
      'v.mapa': 'Flows', 'v.producto': 'Product', 'v.componentes': 'Components', 'v.cobertura': 'Coverage', 'v.comentarios': 'Comments',
      'map.title': '{brand} screens, by flow',
      'map.text': 'Each lane is a real journey of one person. Tap a screen to see the large HTML, its ASCII, why it exists, and to comment. Arrows say what is tapped to move on.',
      'flow.statAria': 'Status of this flow screens', 'flow.empty': 'This flow has no screens yet.', nomatch: 'Nothing matches that status or search.',
      filterAria: 'Filter by status', all: 'All',
      'st.propuesta': 'proposed', 'st.cambios': 'changes asked', 'st.aprobada': 'approved', 'st.implementada': 'implemented',
      'pl.propuesta': 'Proposed', 'pl.cambios': 'Changes asked', 'pl.aprobada': 'Approved', 'pl.implementada': 'Implemented',
      'n.aprobada': '{n} approved', 'n.propuesta': '{n} proposed', 'n.cambios': '{n} changes asked', 'n.implementada': '{n} implemented',
      'n.comment': '{n} comment|{n} comments', open: 'Open {x}',
      'kit.title': 'Kit components',
      'kit.text': 'Each card is drawn in the language and appearance chosen above. Tap one to see where it is used, comment and approve it.',
      'kit.unusedN': '{n} used by no screen.', 'kit.base': 'Base', 'kit.count': '{n} components', 'kit.usedIn': 'Used in {n} screen|Used in {n} screens', 'kit.noscreen': 'No screen', 'kit.tokens': 'Kit tokens or data',
      'cov.title': 'Coverage',
      'cov.text': 'Every screen exists for a story. A story with no screens means something is missing; a screen with no story or flow is surplus.{kit}',
      'cov.kit': ' Every kit component should appear in at least one screen.', 'cov.screens': 'Screens', 'cov.comps': 'Components', 'cov.stories': 'Stories', 'cov.nostory': 'No screens', 'cov.review': 'Review',
      'cov.orphans': 'Screens outside every flow: ', 'cov.missing': 'Steps without a screen: ', 'cov.emptyFlows': 'Flows without screens: ', 'cov.unknown': 'Screen stories not declared in flows.js: ', 'cov.unused': 'Components used by no screen ({n}): ',
      'com.title': 'Comments', 'com.none': 'No comments yet.', 'com.shared': 'They are saved for everyone who opens this studio; Claude copies them into the repo.',
      'com.server': 'They are saved to {file}.', 'com.local': 'No server: they are saved in this browser. Run bun serve.ts to write them into the repo, or export.',
      anon: 'Anonymous', reopen: 'Reopen', resolve: 'Resolve',
      why: 'Why it exists', storyFlow: 'Story and flow', nostory: 'No story', compsHere: 'Components in this screen', noneKit: 'None from the kit.', draws: 'What it draws', exists: 'Exists: ',
      questions: 'Open questions', goes: 'Leads to', missingLink: '{x} (missing)', endFlow: 'End of the journey.', from: 'You arrive from', entry: 'Entry point.',
      what: 'What it is', nodesc: 'No description.', group: 'Group: ', fns: 'Kit functions', notFns: 'This card shows tokens or data, not kit functions.', usedInH: 'Used in', cantCompute: 'Cannot be computed: the card calls no kit functions.', noUse: 'No screen uses this component. It is in the kit but not drawn in any mock.',
      'tab.screen': 'Screen', 'tab.comp': 'Component', 'tab.ascii': 'ASCII', 'tab.info': 'Info', 'tab.comments': 'Comments', sections: 'Sections',
      noAscii: 'No ASCII yet.', screenN: 'screen', compN: 'component', langOf: 'Language of the {x}', themeOf: 'Appearance of the {x}', closeKey: 'Close (Esc)', prev: 'Previous (←)', next: 'Next (→)',
      yourName: 'Your name', commentThis: 'Comment on this {x}', commentOn: 'Comment on this {x}', thisScreen: 'this screen', thisComp: 'this component', comment: 'Comment', changes: 'Ask for changes', approve: 'Approve {x}',
      approvedS: 'Screen approved.', approvedC: 'Component approved.', asks: 'Asks for changes: ', seeComments: 'see comments', commentsH: 'Comments',
      noComments: 'No comments.',
      saved: 'Saved to {file}', savedLocalPush: 'Saved in this browser; it will upload on reload', serverDown: 'Server is off: saved in this browser; it will upload on reload',
      savedLocal: 'Saved in this browser. Use "Export comments" or open the studio from serve.ts', savedAll: 'Comment saved for everyone', saveFail: 'Could not save the comment: ',
      syncLost: 'Comments stopped syncing; reload the page', errIn: 'Error in {x}: {m}',
      'com.gx': 'They are saved in this Ghostex page\'s draft, on disk: they survive closing the window and restarting Ghostex. Rebuilding the studio (bundle.py) copies them into comments.json.',
      savedGx: 'Saved in Ghostex (page draft)', gxFail: 'NOT saved in Ghostex. Copy your comments with "Export comments" before closing.',
      noStore: 'Comments in this view are NOT being saved (the browser blocks storage). Use "Export comments" before closing.',
      exportH: 'Comments ({n})', exportP: 'Copy this text and save it as comments.json.', copy: 'Copy', copied: 'Copied', close: 'Close',
      'prod.title': 'Product: the minimum for production', 'prod.text': 'Rows: screen groups. Columns: MVP (the minimum for production), V1 (improves what already exists) and Ideal (the full vision). Each screen says whether it is already in the app, checked with a real capture.',
      tierAria: 'Filter by tier', 'prod.n': '{n} screen|{n} screens', 'prod.nApp': '{n} in the app', 'prod.nCambios': '{n} with approved changes not in code', 'prod.nMock': '{n} mock only', 'prod.nFalta': '{n} missing', 'prod.nNone': '{n} unchecked', 'prod.nMiss': '{n} approved but not in the app|{n} approved but not in the app',
      'prod.none': 'No screens in this tier.', 'prod.nogroup': 'No group', 'tier.mvp': 'MVP', 'tier.v1': 'V1', 'tier.ideal': 'Ideal',
      'app.en-app': 'in the app', 'app.cambios': 'changes not in code', 'app.mock': 'mock only', 'app.falta': 'missing', 'app.none': 'unchecked',
      'app.h': 'In the app', 'app.tier': 'Tier', 'app.alt': 'Capture of {x} in the app', 'app.nocap': 'No capture yet.', 'warn.approvedMissing': 'Approved · missing in the app', 'cov.approvedMissing': 'Approved but not in the app',
    },
  };
  const uo = CFG.ui || {}; // CFG.ui: { clave: texto } o por idioma { es: {...}, en: {...} }
  const UI = Object.assign({}, DICT.es, DICT[CFG.uiLang] || {}, uo[CFG.uiLang] || (uo.es || uo.en ? {} : uo));
  const T = (k, a) => {
    let v = UI[k] != null ? UI[k] : k;
    if (v.indexOf('|') > -1 && a && a.n != null) { const p = v.split('|'); v = a.n === 1 ? p[0] : p[1]; }
    return a ? v.replace(/\{(\w+)\}/g, (m, n) => (a[n] != null ? a[n] : m)) : v;
  };
  const uiLocale = CFG.locales[CFG.uiLang] || CFG.uiLang;

  // ---------- estilo desde la config ----------
  (function applyCfgStyle() {
    const r = document.documentElement.style;
    r.setProperty('--st-acid', CFG.accent);
    r.setProperty('--st-on-acid', CFG.onAccent);
    r.setProperty('--st-pw', PW + 'px');
    r.setProperty('--st-phh', PH + 'px');
    r.setProperty('--st-k', String(TW / PW));
    r.setProperty('--st-tw', TW + 'px');
    r.setProperty('--st-th', Math.round(PH * TW / PW) + 'px');
    if (DESK) document.documentElement.classList.add('st-desk');
    document.title = CFG.title || `${CFG.brand} · ${T('title')}`;
  })();

  // ---------- grabador de uso del kit ----------
  // Envuelve una vez cada función de window[kit.global] antes de que carguen las pantallas. Mientras REC.cur sea un Set,
  // la llamada más externa de cada expresión anota su nombre. El envoltorio reenvía this/arguments/resultado sin tocarlos.
  const REC = { cur: null, depth: 0 };
  const KG = CFG.kit.global ? window[CFG.kit.global] : null;
  const TRACK = !!KG;
  if (CFG.kit.global && !KG) console.warn(`[studio] kit.global "${CFG.kit.global}" no existe: se desactiva el rastreo de uso`);
  if (KG) Object.keys(KG).forEach((k) => {
    const f = KG[k];
    if (typeof f !== 'function') return;
    const w = function () {
      const top = REC.depth === 0;
      REC.depth++;
      try { if (top && REC.cur) REC.cur.add(k); return f.apply(this, arguments); } finally { REC.depth--; }
    };
    Object.assign(w, f);
    try { KG[k] = w; } catch (e) {}
  });

  // ---------- registro ----------
  S.add = (s) => {
    if (S.screens[s.id]) console.warn('duplicate screen id', s.id);
    S.screens[s.id] = Object.assign({ links: [], status: 'propuesta', states: [], pins: [] }, s);
  };
  S.flow = (f) => S.flows.push(Object.assign({ steps: [] }, f));
  S.groups = {};
  S.group = (id, name, order) => (S.groups[id] = { id, name, order: order != null ? order : Object.keys(S.groups).length + 1 });
  S.story = (id, title) => (S.stories[id] = title);
  // Los campos de texto pueden ser string o { es, en }.
  const tx = (v) => (v && typeof v === 'object' && !Array.isArray(v) ? v[S.lang] ?? v[LANGS[0]] ?? v.es ?? '' : v ?? '');
  S.t = tx;

  const STATUS_KEYS = ['propuesta', 'cambios', 'aprobada', 'implementada'];
  const STATUS = (k) => T('st.' + k);

  // ---------- preferencias de vista ----------
  const P = CFG.storagePrefix;
  const LS = P + '-studio-comments', LS_AUTHOR = P + '-studio-author', LS_LANG = P + '-studio-lang', LS_THEME = P + '-studio-theme', LS_VIEW = P + '-studio-view';
  const lsGet = (k) => { try { return localStorage.getItem(k); } catch (e) { return null; } };
  const lsSet = (k, v) => { try { localStorage.setItem(k, v); return true; } catch (e) { return false; } };
  (function initPrefs() {
    const q = new URLSearchParams(location.search);
    const l = q.get('l') || lsGet(LS_LANG), t = q.get('t') || lsGet(LS_THEME);
    if (LANGS.includes(l)) S.lang = l;
    if (THEMES.some((x) => x.id === t)) S.theme = t;
  })();
  const chromeTheme = () => (S.theme === 'light' ? 'light' : 'dark');
  function applyPrefs() {
    document.documentElement.dataset.theme = chromeTheme();
    document.documentElement.lang = CFG.locales[S.lang] || S.lang;
    document.querySelectorAll('[data-lang]').forEach((b) => b.setAttribute('aria-pressed', b.dataset.lang === S.lang));
    document.querySelectorAll('[data-theme-all]').forEach((b) => b.setAttribute('aria-pressed', b.dataset.themeAll === S.theme));
  }

  // ---------- comentarios ----------
  let comments = [];
  let serverMode = false;
  let cdb = null; // base compartida cuando corre como artifact de claude.ai (capacidad db): un documento por comentario
  const typing = () => document.activeElement && document.activeElement.closest && document.activeElement.closest('#st-cform');
  async function loadComments() {
    if (window.claude && window.claude.use) {
      try { cdb = await window.claude.use('db'); } catch (e) { cdb = null; }
      if (cdb) {
        try {
          const snap = await cdb.collection('comments').get();
          comments = snap.docs.map((d) => Object.assign({}, d.data()));
        } catch (e) { comments = []; }
        cdb.collection('comments').onSnapshot((snap) => {
          comments = snap.docs.map((d) => Object.assign({}, d.data()));
          applyStatuses(); render();
          if (current && !typing()) openItem(current, true);
        }, () => toast(T('syncLost')));
        return;
      }
    }
    let local = [];
    try { local = JSON.parse(lsGet(LS) || '[]'); } catch (e) {}
    // Página de Ghostex: el borrador de la página es lo único que persiste (ver GX arriba).
    if (GX) {
      comments = mergeById(SEED, local, gxDraftComments());
      document.addEventListener('gx-draft', () => {
        comments = mergeById(comments, gxDraftComments());
        applyStatuses(); render();
        if (current && !typing()) openItem(current, true);
      });
      return;
    }
    if (location.protocol.startsWith('http')) {
      try {
        const r = await fetch(CFG.commentsApi);
        if (r.ok) {
          comments = await r.json();
          serverMode = true;
          // Un comentario escrito con el servidor apagado vive solo en este navegador: súbelo.
          const known = new Set(comments.map((c) => c.id));
          const pending = local.filter((c) => !known.has(c.id));
          if (pending.length) { comments = comments.concat(pending); await saveComments(pending); }
          // Todos comparten el mismo archivo vía el servidor: trae lo que escriben los demás cada pocos segundos.
          setInterval(async () => {
            try {
              const r2 = await fetch(CFG.commentsApi);
              if (!r2.ok) return;
              const next = await r2.json();
              if (JSON.stringify(next) === JSON.stringify(comments)) return;
              comments = next; applyStatuses(); render();
              if (current && !typing()) openItem(current, true);
            } catch (e) {}
          }, 5000);
          return;
        }
      } catch (e) {}
    }
    comments = mergeById(SEED, local);
  }
  async function persist(c) {
    c.updatedAt = new Date().toISOString();
    if (!cdb) return saveComments([c]);
    try { await cdb.collection('comments').doc(c.id).set(c); toast(T('savedAll')); }
    catch (e) { toast(T('saveFail') + (e && e.code ? e.code : 'error')); }
  }
  // Con servidor se envían solo los comentarios que cambiaron; el servidor fusiona por id, así una pestaña vieja no deshace lo de otro.
  async function saveComments(changed) {
    const inLs = lsSet(LS, JSON.stringify(comments));
    if (GX) return saveGx(changed || comments);
    if (serverMode) {
      try {
        const r = await fetch(CFG.commentsApi, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(changed || comments) });
        toast(r.ok ? T('saved', { file: CFG.commentsFile }) : inLs ? T('savedLocalPush') : T('noStore'));
        if (!r.ok && !inLs) warnBar(T('noStore'));
      } catch (e) { toast(inLs ? T('serverDown') : T('noStore')); if (!inLs) warnBar(T('noStore')); }
    } else if (inLs) toast(T('savedLocal'));
    else { toast(T('noStore')); warnBar(T('noStore')); }
  }

  // ---------- Ghostex ----------
  // Ghostex sirve la página con CSP `sandbox allow-scripts allow-forms allow-popups`: origen opaco, así que localStorage
  // lanza, /api/studio-comments no existe y las descargas están bloqueadas. Lo que sí persiste en disco (y sobrevive a
  // cerrar la ventana y a reiniciar Ghostex) es el borrador de la página: ghostex.saveDraft() / ghostex.draft.
  // Volver a publicar crea otra página con borrador vacío: bundle.py recoge esos borradores en comments.json y los
  // embebe como window.STUDIO_SEED, así la página nueva arranca con todo. El 15-nov se perdieron así los comentarios.
  const GX = !!(window.ghostex && typeof window.ghostex.saveDraft === 'function');
  const SEED = Array.isArray(window.STUDIO_SEED) ? window.STUDIO_SEED : [];
  const stamp = (c) => String(c.updatedAt || c.at || '');
  // Une listas de comentarios por id; gana la versión editada más tarde. Nunca borra.
  function mergeById(...lists) {
    const by = new Map();
    lists.flat().forEach((c) => { if (c && c.id && (!by.has(c.id) || stamp(c) >= stamp(by.get(c.id)))) by.set(c.id, c); });
    return [...by.values()];
  }
  function gxDraftComments() {
    try { const d = window.ghostex.draft; return d && Array.isArray(d.comments) ? d.comments : []; } catch (e) { return []; }
  }
  async function saveGx(changed) {
    const ids = changed.map((c) => c.id);
    try {
      window.ghostex.saveDraft({ comments });
      if (window.ghostex.__flush) window.ghostex.__flush();
      // Comprobar contra lo que Ghostex devuelve, no suponer: la página avisa si el comentario no llegó al disco.
      const r = await fetch(location.pathname.replace(/\/+$/, '') + '/draft', { cache: 'no-store' });
      const j = r.ok ? await r.json() : null;
      const kept = new Set(((j && j.draft && j.draft.page && j.draft.page.comments) || []).map((c) => c.id));
      if (ids.every((id) => kept.has(id))) { toast(T('savedGx')); warnBar(null); return; }
    } catch (e) {}
    if (window.ghostex.exported) { toast(T('savedGx')); return; } // copia exportada: Ghostex guarda en el navegador
    toast(T('gxFail')); warnBar(T('gxFail'));
  }
  // Aviso fijo cuando lo escrito no está a salvo: un toast de 2 s no basta para eso.
  function warnBar(msg) {
    let b = document.getElementById('st-warnbar');
    if (!msg) { if (b) b.remove(); return; }
    if (!b) {
      b = document.createElement('div'); b.id = 'st-warnbar'; b.setAttribute('role', 'alert');
      b.style.cssText = 'position:fixed;left:16px;right:16px;bottom:16px;z-index:70;padding:10px 14px;border-radius:10px;font-weight:600;background:#b42318;color:#fff;box-shadow:0 6px 24px rgba(0,0,0,.3)';
      document.body.appendChild(b);
    }
    b.textContent = msg;
  }
  // Exportar sin descarga (el sandbox de Ghostex la bloquea): el JSON en un cuadro para copiar.
  function exportDialog() {
    const text = JSON.stringify(comments, null, 2);
    const w = document.createElement('div');
    w.style.cssText = 'position:fixed;inset:0;z-index:80;display:flex;align-items:center;justify-content:center;padding:16px;background:rgba(0,0,0,.45)';
    w.innerHTML = `<div class="st-box" style="width:min(640px,100%);background:var(--st-bg);display:flex;flex-direction:column;gap:10px"><h3>${esc(T('exportH', { n: comments.length }))}</h3><p>${esc(T('exportP'))}</p><textarea readonly data-gx-nodraft style="min-height:240px;width:100%;font:12px/1.5 ui-monospace,Menlo,monospace"></textarea><div style="display:flex;gap:8px;justify-content:flex-end"><button class="st-btn" type="button" data-x>${esc(T('close'))}</button><button class="st-btn pri" type="button" data-c>${esc(T('copy'))}</button></div></div>`;
    const ta = w.querySelector('textarea'); ta.value = text;
    w.addEventListener('click', (e) => {
      if (e.target === w || e.target.closest('[data-x]')) w.remove();
      else if (e.target.closest('[data-c]')) {
        ta.focus(); ta.select();
        const ok = () => { e.target.textContent = T('copied'); };
        try { if (document.execCommand('copy')) return ok(); } catch (err) {}
        if (navigator.clipboard) navigator.clipboard.writeText(text).then(ok, () => {});
      }
    });
    document.body.appendChild(w); ta.select();
  }
  const openFor = (id) => comments.filter((c) => c.screen === id && !c.resolved && !c.kind).length;
  const byTime = (a, b) => String(a.at).localeCompare(String(b.at));

  // ---------- componentes del kit (vista Componentes) ----------
  // CFG.kit.components() => [{ id, title, group, description, render({l,theme}), fns?, track? }]. Id interno: kit:<slug>.
  const slug = (t) => 'kit:' + String(t).toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
  const SCAFFOLD = new Set(CFG.kit.scaffold || []); // envoltorios que arman una demo, no son el sujeto
  let KGROUPS = [];

  function loadKit() {
    if (typeof CFG.kit.components !== 'function') return;
    let list = [];
    try { list = CFG.kit.components() || []; } catch (e) { console.error('[studio] kit.components() falló', e); }
    const byGroup = {};
    list.forEach((e, i) => {
      const id = slug(e.id || e.title);
      let fns = [];
      if (TRACK && e.track !== false) {
        if (Array.isArray(e.fns)) fns = e.fns;
        else {
          const rec = new Set();
          LANGS.forEach((l) => {
            REC.cur = rec;
            try { e.render({ l, theme: S.theme }); } catch (err) { console.error('[studio] componente', e.title, err); }
            REC.cur = null;
          });
          const words = new Set(((e.title + ' ' + (e.description || '')).match(/[A-Za-z_][A-Za-z0-9_]*/g)) || []);
          fns = [...rec].filter((f) => words.has(f));
          if (!fns.length) fns = [...rec].filter((f) => !SCAFFOLD.has(f));
        }
      }
      const group = e.group || T('kit.base');
      S.kit[id] = { id, i, title: e.title || e.id, m: e.description || '', group, fns: new Set(fns), status: 'propuesta', render: e.render };
      (byGroup[group] = byGroup[group] || []).push(id);
    });
    KGROUPS = (CFG.kit.groups || []).filter((g) => byGroup[g]).concat(Object.keys(byGroup).filter((g) => !(CFG.kit.groups || []).includes(g)));
    S.kitOrder = KGROUPS.flatMap((g) => byGroup[g] || []);
  }
  const HAS_KIT = () => S.kitOrder.length > 0;

  // Qué funciones del kit llama cada pantalla (unión de idiomas x apariencias).
  function loadUses() {
    if (!TRACK) return;
    Object.values(S.screens).forEach((s) => {
      const set = new Set();
      REC.cur = set;
      if (typeof s.html === 'function') LANGS.forEach((l) => THEMES.forEach((th) => { try { s.html({ l, theme: th.id }); } catch (e) {} }));
      REC.cur = null;
      S.uses[s.id] = set;
    });
  }
  const usedBy = (c) => (TRACK ? Object.keys(S.uses).filter((sid) => S.screens[sid]).map((sid) => ({ id: sid, via: [...c.fns].filter((f) => S.uses[sid].has(f)) })).filter((x) => x.via.length) : []);
  const compsOf = (sid) => (TRACK ? S.kitOrder.map((id) => S.kit[id]).filter((c) => [...c.fns].some((f) => S.uses[sid] && S.uses[sid].has(f))) : []);
  const isUnused = (c) => TRACK && c.fns.size > 0 && !usedBy(c).length;
  const itemOf = (id) => S.screens[id] || S.kit[id];
  const isKit = (id) => typeof id === 'string' && id.startsWith('kit:');

  // ---------- render ----------
  const $ = (q, el = document) => el.querySelector(q);
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
  const K_THUMB = TW / PW;
  const mobile = () => window.matchMedia('(max-width:820px)').matches;
  const IC = {
    list: '<path d="M9 6h11M9 12h11M9 18h11M4 6h.01M4 12h.01M4 18h.01"/>',
    stack: '<rect x="4" y="4" width="16" height="6" rx="1.5"/><rect x="4" y="14" width="7" height="6" rx="1.5"/><rect x="13" y="14" width="7" height="6" rx="1.5"/>',
    check: '<circle cx="12" cy="12" r="8.5"/><path d="M8.5 12.3l2.5 2.5 4.5-5"/>',
    bubble: '<path d="M4 5h16v11H9l-5 4z"/>',
    more: '<circle cx="5.5" cy="12" r="1.2"/><circle cx="12" cy="12" r="1.2"/><circle cx="18.5" cy="12" r="1.2"/>',
    close: '<path d="M6 6l12 12M18 6L6 18"/>',
    left: '<path d="M15 5l-7 7 7 7"/>',
    right: '<path d="M9 5l7 7-7 7"/>',
    grid: '<rect x="4" y="4" width="7" height="7" rx="1.5"/><rect x="13" y="4" width="7" height="7" rx="1.5"/><rect x="4" y="13" width="7" height="7" rx="1.5"/><rect x="13" y="13" width="7" height="7" rx="1.5"/>',
    edit: '<path d="M4 20l1-4L16 5l3 3L8 19z"/>',
    phone: '<rect x="7" y="3" width="10" height="18" rx="2.5"/><path d="M11 18h2"/>',
    monitor: '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M9 20h6M12 16v4"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    help: '<circle cx="12" cy="12" r="8.5"/><path d="M9.7 9.5a2.4 2.4 0 1 1 3.4 2.2c-.7.4-1.1.9-1.1 1.8M12 17h.01"/>',
    warn: '<path d="M12 4l9 16H3z"/><path d="M12 10v4M12 17h.01"/>',
    flag: '<path d="M6 21V4M6 5h11l-2 4 2 4H6"/>',
    up: '<path d="M12 19V5M6 11l6-6 6 6"/>',
    star: '<path d="M12 4l2.5 5 5.5.8-4 3.9.9 5.5-4.9-2.6-4.9 2.6.9-5.5-4-3.9 5.5-.8z"/>',
  };
  const pic = (n) => ico(n);
  const ico = (n) => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${IC[n] || ''}</svg>`;
  const VIEWS = () => [['mapa', 'list'], ['producto', 'grid'], ['componentes', 'stack'], ['cobertura', 'check'], ['comentarios', 'bubble']].filter((v) => v[0] !== 'componentes' || HAS_KIT());
  let view = 'mapa';
  let filter = 'all';
  let detailTheme = null; // cambio de apariencia solo del cajón
  let tab = 'screen'; // pestaña de la hoja en móvil

  // El teléfono: contenedor .theme-<id> con el html de la pantalla. Se llama en cada render.
  function phone(s, big, theme) {
    let h;
    try { h = typeof s.html === 'function' ? s.html({ l: S.lang, theme }) : s.html; if (s.html == null && s.ascii) h = `<pre class="st-ph-ascii">${esc(tx(s.ascii))}</pre>`; }
    catch (e) { console.error(`[studio] screen "${s.id}" html() threw`, e); h = `<div class="st-err">${esc(T('errIn', { x: s.id, m: e && e.message }))}</div>`; }
    // En escritorio el marco es una ventana de navegador: la barra lleva s.url o, si no hay, s.route.
    const url = DESK ? ` data-url="${esc(tx(s.url || s.route || ''))}"` : '';
    return `<div class="st-scale${big ? ' st-lgph' : ''}"${url}><div class="st-ph theme-${theme}" data-screen="${s.id}">${h || ''}</div></div>`;
  }
  function kitPane(c, theme, big) {
    let h;
    try { h = c.render({ l: S.lang, theme }); }
    catch (e) { console.error(`[studio] kit entry "${c.title}" threw`, e); h = `<div class="st-err">${esc(T('errIn', { x: c.title, m: e && e.message }))}</div>`; }
    return `<div class="st-kp theme-${theme}${big ? ' big' : ''}" data-kit="${c.id}"><div class="st-kp-in">${h || ''}</div></div>`;
  }
  // Las miniaturas muestran como mucho las primeras phoneHeight unidades de una pantalla larga.
  function sizeThumbs() {
    document.querySelectorAll('.st-thumb .st-scale').forEach((el) => {
      const ph = el.firstElementChild;
      el.style.height = Math.min(ph.offsetHeight, PH) * K_THUMB + 'px';
    });
  }

  function arrow(label) {
    return `<div class="st-arrow" aria-hidden="true"><svg viewBox="0 0 46 14"><path d="M1 7h40M35 2l6 5-6 5" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>${label ? esc(tx(label)) : ''}</div>`;
  }
  const pill = (s) => `<span class="st-pill ${s.status}">${esc(STATUS_KEYS.includes(s.status) ? STATUS(s.status) : s.status)}</span>`;
  const titleOf = (id) => (isKit(id) ? (S.kit[id] ? S.kit[id].title : id) : S.screens[id] ? tx(S.screens[id].title) : id);
  const countBy = (list) => { const n = { propuesta: 0, cambios: 0, aprobada: 0, implementada: 0 }; list.forEach((x) => { n[x.status] = (n[x.status] || 0) + 1; }); return n; };
  const statLine = (n) => `<span class="st-sc"><i class="st-sd aprobada"></i>${T('n.aprobada', { n: n.aprobada })}</span><span class="st-sc"><i class="st-sd propuesta"></i>${T('n.propuesta', { n: n.propuesta })}</span><span class="st-sc${n.cambios ? ' warn' : ''}"><i class="st-sd cambios"></i>${T('n.cambios', { n: n.cambios })}</span>${n.implementada ? `<span class="st-sc"><i class="st-sd implementada"></i>${T('n.implementada', { n: n.implementada })}</span>` : ''}`;
  const meter = (n) => { const t = n.propuesta + n.cambios + n.aprobada + n.implementada || 1; return `<span class="st-meter" aria-hidden="true"><i class="ok" style="width:${((n.aprobada + n.implementada) / t) * 100}%"></i><i class="warn" style="width:${(n.cambios / t) * 100}%"></i></span>`; };

  function filterBar(list) {
    const n = countBy(list);
    const chips = [['all', T('all'), list.length]].concat(STATUS_KEYS.filter((k) => k !== 'implementada' || n.implementada).map((k) => [k, T('pl.' + k), n[k]]));
    return `<div class="st-filter" role="group" aria-label="${esc(T('filterAria'))}">${chips.map(([k, label, c]) => `<button class="st-chip" type="button" data-filter="${k}" aria-pressed="${filter === k}">${k !== 'all' ? `<i class="st-sd ${k}"></i>` : ''}${esc(label)}<b>${c}</b></button>`).join('')}</div>`;
  }
  const passes = (s) => filter === 'all' || s.status === filter;

  function renderMap(q) {
    const needle = (q || '').toLowerCase();
    const everything = Object.values(S.screens);
    const intro = CFG.intro || {};
    let html = `<section class="st-intro"><h1>${esc(tx(intro.title) || T('map.title', { brand: CFG.brand }))}</h1><p data-more>${esc(tx(intro.text) || T('map.text'))}</p></section>${filterBar(everything)}`;
    let shown = 0;
    for (const f of S.flows) {
      const all = f.steps.filter((id) => S.screens[id]);
      const steps = all.filter((id) => {
        const s = S.screens[id];
        if (!passes(s)) return false;
        if (!needle) return true;
        return (tx(s.title) + ' ' + tx(s.why) + ' ' + (s.story || '') + ' ' + tx(f.name)).toLowerCase().includes(needle);
      });
      if ((needle || filter !== 'all') && !steps.length) continue;
      shown++;
      const n = countBy(all.map((id) => S.screens[id]));
      html += `<section class="st-flow" id="flow-${f.id}"><div class="st-flow-h"><div class="st-flow-t"><h2>${esc(tx(f.name))}</h2><span class="st-flow-who">${esc(tx(f.who || ''))}</span></div>
        <div class="st-flow-stat" aria-label="${esc(T('flow.statAria'))}">${statLine(n)}${meter(n)}</div></div>
        <p class="st-why" data-more>${esc(tx(f.why || ''))}</p>`;
      if (!steps.length) { html += `<div class="st-empty">${esc(T('flow.empty'))}</div></section>`; continue; }
      html += `<div class="st-lane">`;
      steps.forEach((id, i) => {
        const s = S.screens[id];
        if (i > 0) {
          const prev = S.screens[steps[i - 1]];
          const l = prev.links.find((x) => x.to === id);
          html += arrow(l ? l.label : '');
        }
        const c = openFor(id);
        const extra = s.links.filter((l) => l.to !== steps[i + 1]);
        html += `<div class="st-node"><div class="st-thumb st-open" role="button" tabindex="0" data-open="${id}" data-status="${s.status}" aria-label="${esc(T('open', { x: tx(s.title) }))}">${phone(s, false, S.theme)}</div>
          <div class="st-node-meta"><b>${esc(tx(s.title))}${pill(s)}</b><span>${esc(s.story || '')}${s.group ? ` · <span class="st-pill grp">${esc(tx(s.group))}</span>` : ''}${c ? ` · <span class="st-cbubble">${T('n.comment', { n: c })}</span>` : ''}</span></div>
          ${extra.length ? `<ul class="st-node-links">${extra.map((l) => `<li>${esc(tx(l.label))} -> <a data-open="${l.to}">${esc(titleOf(l.to))}</a></li>`).join('')}</ul>` : ''}
        </div>`;
      });
      html += `</div></section>`;
    }
    if (!shown) html += `<div class="st-empty">${esc(T('nomatch'))}</div>`;
    $('#st-main').innerHTML = html;
    sizeThumbs();
  }

  // ---------- producto: nivel, grupo y estado en la app ----------
  // S.flow({ group, tier }), S.group(id, name, order), S.add({ tier, app: { state, route, capture, note } }). Todo opcional.
  const TIERS = ['mvp', 'v1', 'ideal'];
  const TIER_IC = { mvp: 'flag', v1: 'up', ideal: 'star' };
  const APP_ST = ['en-app', 'cambios', 'mock', 'falta'];
  const APP_IC = { 'en-app': 'check', cambios: 'edit', mock: DESK ? 'monitor' : 'phone', falta: 'plus', none: 'help' };
  let tierFilter = 'all';
  const flowOf = (id) => S.flows.find((f) => f.steps.includes(id));
  const tierOf = (s) => { const t = s.tier || (flowOf(s.id) || {}).tier; return TIERS.includes(t) ? t : 'mvp'; };
  const groupOf = (s) => (flowOf(s.id) || {}).group || '';
  const appSt = (s) => (s.app && APP_ST.includes(s.app.state) ? s.app.state : 'none');
  const missingApp = (s) => s.status === 'aprobada' && appSt(s) !== 'en-app';
  const appChip = (s) => { const k = appSt(s); return `<span class="st-app ${k}">${pic(APP_IC[k])}${esc(T('app.' + k))}</span>`; };
  const warnBadge = (s) => (missingApp(s) ? `<span class="st-app warnb">${pic('warn')}${esc(T('warn.approvedMissing'))}</span>` : '');
  const groupName = (g) => (S.groups[g] ? tx(S.groups[g].name) : g || T('prod.nogroup'));

  function tierSummary(t, list) {
    const n = { 'en-app': 0, cambios: 0, mock: 0, falta: 0, none: 0 };
    list.forEach((s) => { n[appSt(s)]++; });
    const miss = list.filter(missingApp).length;
    const parts = [T('prod.n', { n: list.length }), T('prod.nApp', { n: n['en-app'] }), T('prod.nCambios', { n: n.cambios }), T('prod.nMock', { n: n.mock }), T('prod.nFalta', { n: n.falta })];
    if (n.none) parts.push(T('prod.nNone', { n: n.none }));
    if (miss) parts.push(T('prod.nMiss', { n: miss }));
    return `<div class="st-box"><h3>${pic(TIER_IC[t])}${esc(T('tier.' + t))}</h3><p>${parts.map((x, i) => `<span class="st-pi${i === 4 && n.falta ? ' warn' : ''}">${esc(x)}</span>`).join(' · ')}</p></div>`;
  }

  function renderProduct(q) {
    const needle = (q || '').toLowerCase();
    const all = Object.values(S.screens);
    const tiers = tierFilter === 'all' ? TIERS : [tierFilter];
    const match = (s) => !needle || (tx(s.title) + ' ' + tx(s.why) + ' ' + (s.story || '') + ' ' + tx((flowOf(s.id) || {}).name)).toLowerCase().includes(needle);
    const ids = Object.keys(S.groups).sort((a, b) => S.groups[a].order - S.groups[b].order);
    all.forEach((s) => { const g = groupOf(s); if (!ids.includes(g)) ids.push(g); });
    const chips = [['all', T('all'), all.length, 'list']].concat(TIERS.map((t) => [t, T('tier.' + t), all.filter((s) => tierOf(s) === t).length, TIER_IC[t]]));
    let html = `<section class="st-intro"><h1>${esc(tx((CFG.intro || {}).producto) || T('prod.title'))}</h1><p data-more>${esc(T('prod.text'))}</p></section>
      <div class="st-filter" role="group" aria-label="${esc(T('tierAria'))}">${chips.map(([k, label, c, i]) => `<button class="st-chip" type="button" data-tier="${k}" aria-pressed="${tierFilter === k}">${pic(i)}${esc(label)}<b>${c}</b></button>`).join('')}</div>
      <div class="st-psum" style="--cols:${tiers.length}">${tiers.map((t) => tierSummary(t, all.filter((s) => tierOf(s) === t))).join('')}</div><div class="st-pgrid">`;
    ids.forEach((g) => {
      const gs = all.filter((s) => groupOf(s) === g);
      if (needle && !gs.some(match)) return;
      html += `<section class="st-pgroup" data-group="${esc(g)}"><h2 class="st-pgh">${esc(groupName(g))}<span>${esc(T('prod.n', { n: gs.length }))}</span></h2><div class="st-pcols" style="--cols:${tiers.length}">`;
      tiers.forEach((t) => {
        const cell = gs.filter((s) => tierOf(s) === t && match(s));
        html += `<div class="st-pcell" data-tier-cell="${t}"><h3>${pic(TIER_IC[t])}${esc(T('tier.' + t))}<b>${cell.length}</b></h3>`;
        if (!cell.length) html += `<p class="st-pnone">${esc(T('prod.none'))}</p>`;
        S.flows.concat([undefined]).forEach((f) => {
          const list = f ? f.steps.map((id) => S.screens[id]).filter((s) => s && cell.includes(s)) : cell.filter((s) => !flowOf(s.id));
          if (!list.length) return;
          if (f) html += `<div class="st-pflow">${esc(tx(f.name))}</div>`;
          list.forEach((s) => { html += `<button type="button" class="st-prow st-open" data-open="${s.id}" data-app="${appSt(s)}"><span class="st-prt">${esc(tx(s.title))}</span>${appChip(s)}${warnBadge(s)}</button>`; });
        });
        html += `</div>`;
      });
      html += `</div></section>`;
    });
    $('#st-main').innerHTML = html + `</div>`;
  }

  function renderComps(q) {
    const needle = (q || '').toLowerCase();
    const list = S.kitOrder.map((id) => S.kit[id]);
    const unused = list.filter(isUnused);
    const ki = (CFG.intro && CFG.intro.componentes) || {};
    let html = `<section class="st-intro"><h1>${esc(tx(ki.title) || T('kit.title'))}</h1><p data-more>${esc(tx(ki.text) || T('kit.text'))}${unused.length ? ` <span class="st-warn">${esc(T('kit.unusedN', { n: unused.length }))}</span>` : ''}</p></section>${filterBar(list)}`;
    let shown = 0;
    KGROUPS.forEach((g) => {
      const all = list.filter((c) => c.group === g);
      const cs = all.filter((c) => passes(c) && (!needle || (c.title + ' ' + c.m.replace(/<[^>]+>/g, ' ') + ' ' + [...c.fns].join(' ') + ' ' + g).toLowerCase().includes(needle)));
      if (!cs.length) return;
      shown++;
      const n = countBy(all);
      html += `<section class="st-flow st-group"><div class="st-flow-h"><div class="st-flow-t"><h2>${esc(g)}</h2><span class="st-flow-who">${esc(T('kit.count', { n: all.length }))}</span></div><div class="st-flow-stat">${statLine(n)}${meter(n)}</div></div><div class="st-cards">`;
      cs.forEach((c) => {
        const u = usedBy(c).length, k = openFor(c.id);
        const use = !TRACK ? '' : c.fns.size ? (u ? esc(T('kit.usedIn', { n: u })) : `<span class="st-warn st-flag">${esc(T('kit.noscreen'))}</span>`) : esc(T('kit.tokens'));
        html += `<article class="st-card"><div class="st-kwrap st-open" role="button" tabindex="0" data-open="${c.id}" data-status="${c.status}" aria-label="${esc(T('open', { x: c.title }))}">${kitPane(c, S.theme, false)}</div>
          <div class="st-node-meta"><b>${esc(c.title)}${pill(c)}</b><span>${use}${k ? `${use ? ' · ' : ''}<span class="st-cbubble">${T('n.comment', { n: k })}</span>` : ''}</span></div></article>`;
      });
      html += `</div></section>`;
    });
    if (!shown) html += `<div class="st-empty">${esc(T('nomatch'))}</div>`;
    $('#st-main').innerHTML = html;
  }

  function renderCoverage() {
    const byStory = {};
    Object.values(S.screens).forEach((s) => (s.story || 'sin historia').split(/[ ,]+/).forEach((st) => (byStory[st] = byStory[st] || []).push(s)));
    const used = new Set();
    S.flows.forEach((f) => f.steps.forEach((id) => used.add(id)));
    const orphans = Object.keys(S.screens).filter((id) => !used.has(id));
    const missing = S.flows.flatMap((f) => f.steps.filter((id) => !S.screens[id]).map((id) => `${tx(f.name)}: ${id}`));
    const emptyFlows = S.flows.filter((f) => !f.steps.length).map((f) => tx(f.name));
    const nS = countBy(Object.values(S.screens)), nC = countBy(Object.values(S.kit));
    const unusedC = S.kitOrder.map((id) => S.kit[id]).filter(isUnused);
    const missApp = Object.values(S.screens).filter(missingApp);
    const kitBox = HAS_KIT() ? `<div class="st-box"><h3>${esc(T('cov.comps'))}</h3><div class="st-flow-stat">${statLine(nC)}${meter(nC)}</div></div>` : '';
    let html = `<section class="st-intro"><h1>${esc(T('cov.title'))}</h1><p>${esc(T('cov.text', { kit: TRACK && HAS_KIT() ? T('cov.kit') : '' }))}</p></section>
      <div class="st-cov st-cov-sum"><div class="st-box"><h3>${esc(T('cov.screens'))}</h3><div class="st-flow-stat">${statLine(nS)}${meter(nS)}</div></div>${kitBox}</div>
      ${missApp.length ? `<h2 class="st-h2">${esc(T('cov.approvedMissing'))}</h2><div class="st-box" id="st-cov-miss">${missApp.map((s) => `<p class="st-use"><a data-open="${s.id}">${esc(tx(s.title))}</a><span>${appChip(s)}</span></p>`).join('')}</div>` : ''}
      <h2 class="st-h2">${esc(T('cov.stories'))}</h2><div class="st-cov">`;
    Object.keys(S.stories).sort().forEach((st) => {
      const list = byStory[st] || [];
      html += `<div class="st-box"><b>${esc(st)} · ${esc(S.stories[st])}</b>${list.length ? `<ul>${list.map((s) => `<li><a data-open="${s.id}">${esc(tx(s.title))}</a></li>`).join('')}</ul>` : `<p class="st-warn" style="margin-top:6px">${esc(T('cov.nostory'))}</p>`}</div>`;
    });
    html += `</div>`;
    const unknown = Object.keys(byStory).filter((st) => !S.stories[st]);
    if (orphans.length || missing.length || emptyFlows.length || unknown.length || unusedC.length)
      html += `<div class="st-box" style="margin-top:16px"><h3>${esc(T('cov.review'))}</h3>${orphans.length ? `<p>${esc(T('cov.orphans'))}${orphans.map((id) => `<a data-open="${id}">${esc(id)}</a>`).join(', ')}</p>` : ''}${missing.length ? `<p>${esc(T('cov.missing'))}${missing.map(esc).join(', ')}</p>` : ''}${emptyFlows.length ? `<p>${esc(T('cov.emptyFlows'))}${emptyFlows.map(esc).join(', ')}</p>` : ''}${unknown.length ? `<p>${esc(T('cov.unknown'))}${unknown.map(esc).join(', ')}</p>` : ''}${unusedC.length ? `<p><b class="st-warn">${esc(T('cov.unused', { n: unusedC.length }))}</b>${unusedC.map((c) => `<a data-open="${c.id}">${esc(c.title)}</a>`).join(', ')}</p>` : ''}</div>`;
    $('#st-main').innerHTML = html;
  }

  function renderComments() {
    const list = comments.slice().sort((a, b) => (a.resolved - b.resolved) || byTime(b, a));
    $('#st-main').innerHTML = `<section class="st-intro"><h1>${esc(T('com.title'))}</h1><p>${esc(cdb ? T('com.shared') : GX ? T('com.gx') : serverMode ? T('com.server', { file: CFG.commentsFile }) : T('com.local'))}</p></section>
      <div class="st-box">${list.length ? list.map((c) => commentHtml(c, true)).join('') : `<p>${esc(T('com.none'))}</p>`}</div>`;
  }

  function commentHtml(c, withScreen) {
    return `<div class="st-comment${c.resolved ? ' resolved' : ''}"><header><b>${esc(c.author || T('anon'))}</b><span>${new Date(c.at).toLocaleString(uiLocale)}</span>${withScreen ? `<a data-open="${c.screen}">${esc(titleOf(c.screen))}</a>` : ''}<span class="st-spacer"></span><button class="st-btn sm" data-resolve="${c.id}">${esc(c.resolved ? T('reopen') : T('resolve'))}</button></header><p>${esc(c.text)}</p></div>`;
  }

  // ---------- cajón ----------
  let current = null;
  let detailMode = 'html';

  function orderOf(id) {
    if (isKit(id)) return S.kitOrder;
    const f = S.flows.find((x) => x.steps.includes(id));
    return f ? f.steps.filter((x) => S.screens[x]) : Object.keys(S.screens);
  }

  function openItem(id, keep) {
    const item = itemOf(id);
    if (!item) return;
    const kit = isKit(id);
    const drawer = $('#st-drawer');
    const wasOpen = drawer.classList.contains('open');
    const saved = keep && wasOpen && current === id ? [...drawer.querySelectorAll('.st-pscroll')].map((e) => e.scrollTop) : null;
    const draft = keep && wasOpen && current === id && $('#st-ctext') ? { t: $('#st-ctext').value, a: $('#st-cform [name=author]').value } : null;
    current = id;
    const order = orderOf(id), pos = order.indexOf(id);
    const flow = kit ? null : S.flows.find((f) => f.steps.includes(id));
    const theme = detailTheme || S.theme;
    const cs = comments.filter((c) => c.screen === id).sort(byTime);
    const title = kit ? item.title : tx(item.title);
    if (kit && tab === 'ascii') tab = 'screen';
    let left, info, tabs, cap = false;
    if (!kit) {
      const s = item;
      const inbound = Object.values(S.screens).filter((x) => x.links.some((l) => l.to === id));
      const states = [].concat(tx(s.states) || []);
      const bullets = [].concat(tx(s.caption) || []);
      const comps = compsOf(id);
      const compBox = TRACK && HAS_KIT() ? `<div class="st-box"><h3>${esc(T('compsHere'))}${comps.length ? ` (${comps.length})` : ''}</h3>${comps.length ? `<div class="st-chips">${comps.map((c) => `<a class="st-tag" data-open="${c.id}">${esc(c.title)}</a>`).join('')}</div>` : `<p>${esc(T('noneKit'))}</p>`}${S.uses[id] && S.uses[id].size ? `<p class="st-fns"><code>${[...S.uses[id]].sort().map(esc).join('</code> <code>')}</code></p>` : ''}</div>` : '';
      const ap = s.app || {};
      const screenHtml = phone(s, true, theme);
      // Si la pantalla YA es la captura (mismo src), no se repite al lado.
      const dupCap = !!ap.capture && screenHtml.includes(`src="${esc(ap.capture)}"`);
      const capPane = ap.capture && !dupCap ? `<figure class="st-cap-pane"><figcaption><h3>${esc(T('app.h'))}</h3>${appChip(s)}</figcaption><img src="${esc(ap.capture)}" alt="${esc(T('app.alt', { x: tx(s.title) }))}">${ap.route ? `<p><code>${esc(ap.route)}</code></p>` : ''}</figure>` : '';
      const appBox = `<div class="st-box"><h3>${esc(T('app.h'))}</h3><p>${appChip(s)} ${warnBadge(s)}</p><p style="margin-top:6px;color:var(--st-mute)">${esc(T('app.tier'))}: ${esc(T('tier.' + tierOf(s)))}${groupOf(s) ? ` · ${esc(groupName(groupOf(s)))}` : ''}</p>${ap.route ? `<p style="margin-top:4px"><code>${esc(ap.route)}</code></p>` : ''}${ap.note ? `<p style="margin-top:4px">${esc(tx(ap.note))}</p>` : ''}${s.app && !ap.capture && (appSt(s) === 'en-app' || appSt(s) === 'cambios') ? `<p class="st-warn" style="margin-top:4px">${esc(T('app.nocap'))}</p>` : ''}</div>`;
      cap = !!ap.capture && !dupCap;
      left = `<div class="st-pane" data-pane="screen"><div class="st-big${cap ? ' st-pair' : ''}">${screenHtml}${capPane}</div></div>
        <div class="st-pane" data-pane="ascii"><div class="st-box"><pre class="st-ascii">${esc(tx(s.ascii) || T('noAscii'))}</pre></div></div>`;
      info = `<div class="st-pane" data-pane="info">
        <div class="st-box"><h3>${esc(T('why'))}</h3><p>${esc(tx(s.why) || '')}</p></div>
        ${appBox}
        <div class="st-box"><h3>${esc(T('storyFlow'))}</h3><p>${esc(s.story || T('nostory'))}${flow ? ` · ${esc(tx(flow.name))}` : ''}</p>${states.length ? `<ul>${states.map((x) => `<li>${esc(x)}</li>`).join('')}</ul>` : ''}${s.notes ? `<p style="margin-top:6px">${esc(tx(s.notes))}</p>` : ''}</div>
        ${compBox}
        ${s.route || s.mirrors || bullets.length ? `<div class="st-box"><h3>${esc(T('draws'))}</h3>${s.route ? `<p><code>${esc(tx(s.route))}</code></p>` : ''}${s.mirrors ? `<p style="margin-top:4px;color:var(--st-mute)">${esc(T('exists'))}${esc(tx(s.mirrors))}</p>` : ''}${bullets.length ? `<ul>${bullets.map((x) => `<li>${esc(x)}</li>`).join('')}</ul>` : ''}</div>` : ''}
        ${s.pins.length ? `<div class="st-box"><h3>${esc(T('questions'))}</h3>${s.pins.map((p) => `<div class="st-q"><span class="st-pinn">Q${p.n}</span>${p.title ? `<b>${esc(tx(p.title))}</b>` : ''}<div>${tx(p.text)}</div></div>`).join('')}</div>` : ''}
        <div class="st-box"><h3>${esc(T('goes'))}</h3>${s.links.length ? s.links.map((l) => `<p>${esc(tx(l.label))} -> <a data-open="${l.to}">${S.screens[l.to] ? esc(titleOf(l.to)) : esc(T('missingLink', { x: l.to }))}</a></p>`).join('') : `<p>${esc(T('endFlow'))}</p>`}
          <h3 style="margin-top:10px">${esc(T('from'))}</h3>${inbound.length ? inbound.map((x) => `<p><a data-open="${x.id}">${esc(tx(x.title))}</a></p>`).join('') : `<p>${esc(T('entry'))}</p>`}</div>
      </div>`;
      tabs = [['screen', T('tab.screen')], ['ascii', T('tab.ascii')], ['info', T('tab.info')], ['comments', T('tab.comments')]];
    } else {
      const c = item, uses = usedBy(c);
      left = `<div class="st-pane" data-pane="screen"><div class="st-big">${kitPane(c, theme, true)}</div></div>`;
      const fnsBox = TRACK ? `<div class="st-box"><h3>${esc(T('fns'))}</h3>${c.fns.size ? `<p class="st-fns"><code>${[...c.fns].sort().map(esc).join('</code> <code>')}</code></p>` : `<p>${esc(T('notFns'))}</p>`}</div>
        <div class="st-box"><h3>${esc(T('usedInH'))}${c.fns.size ? ` (${uses.length})` : ''}</h3>${!c.fns.size ? `<p>${esc(T('cantCompute'))}</p>` : uses.length ? uses.map((u) => { const f = S.flows.find((x) => x.steps.includes(u.id)); return `<p class="st-use"><a data-open="${u.id}">${esc(tx(S.screens[u.id].title))}</a><span>${f ? esc(tx(f.name)) + ' · ' : ''}<code>${u.via.map(esc).join('</code> <code>')}</code></span></p>`; }).join('') : `<p class="st-warn"><b>${esc(T('noUse'))}</b></p>`}</div>` : '';
      info = `<div class="st-pane" data-pane="info">
        <div class="st-box"><h3>${esc(T('what'))}</h3><p class="st-kdesc">${c.m || esc(T('nodesc'))}</p><p class="st-fns" style="margin-top:8px">${esc(T('group'))}${esc(c.group)}</p></div>
        ${fnsBox}
      </div>`;
      tabs = [['screen', T('tab.comp')], ['info', T('tab.info')], ['comments', T('tab.comments')]];
    }
    if (!tabs.some((t) => t[0] === tab)) tab = 'screen';
    const noun = T(kit ? 'compN' : 'screenN');
    const commentsPane = `<div class="st-pane" data-pane="comments"><div class="st-box"><h3>${esc(T('commentsH'))}${cs.length ? ` (${cs.length})` : ''}</h3>${cs.length ? cs.map((c) => commentHtml(c)).join('') : `<p>${esc(T('noComments'))}</p>`}</div></div>`;
    const langSeg = LANGS.length > 1 ? `<div class="st-seg" role="group" aria-label="${esc(T('langOf', { x: noun }))}">${LANGS.map((l) => `<button data-lang="${l}" aria-pressed="${S.lang === l}">${l}</button>`).join('')}</div>` : '';
    const themeSeg = THEMES.length > 1 ? `<div class="st-seg" role="group" aria-label="${esc(T('themeOf', { x: noun }))}">${THEMES.map((th) => `<button data-dt="${th.id}" aria-pressed="${theme === th.id}">${esc(tx(th.label))}</button>`).join('')}</div>` : '';
    drawer.innerHTML = `<div class="st-scrim" data-close></div><div class="st-sheet" role="dialog" aria-modal="true" aria-label="${esc(title)}" data-smode="${kit ? 'html' : detailMode}" data-stab="${tab}" data-kind="${kit ? 'kit' : 'screen'}"${cap ? ' data-cap="1"' : ''} tabindex="-1">
      <header class="st-sh">
        <button class="st-ib st-sh-close" data-close aria-label="${esc(T('closeKey'))}" title="${esc(T('closeKey'))}">${ico('close')}</button>
        <div class="st-sh-t"><h2>${esc(title)}</h2>${pill(item)}${kit ? '' : warnBadge(item)}<span class="st-sh-sub">${kit ? esc(item.group) : flow ? esc(tx(flow.name)) : ''}</span></div>
        <div class="st-sh-nav"><button class="st-ib" data-step="-1" aria-label="${esc(T('prev'))}" title="${esc(T('prev'))}"${pos <= 0 ? ' disabled' : ''}>${ico('left')}</button><span class="st-pos">${pos + 1} / ${order.length}</span><button class="st-ib" data-step="1" aria-label="${esc(T('next'))}" title="${esc(T('next'))}"${pos >= order.length - 1 ? ' disabled' : ''}>${ico('right')}</button></div>
      </header>
      <nav class="st-stabs" role="tablist" aria-label="${esc(T('sections'))}">${tabs.map(([k, l]) => `<button role="tab" data-tab="${k}" aria-selected="${tab === k}">${esc(l)}${k === 'comments' && cs.length ? `<b>${cs.length}</b>` : ''}</button>`).join('')}</nav>
      <div class="st-sbody">
        <div class="st-col st-left st-pscroll"><div class="st-tools">${kit ? '' : `<div class="st-seg st-modeseg" role="group" aria-label="${esc(T('viewAria'))}"><button data-mode="html" aria-pressed="${detailMode === 'html'}">HTML</button><button data-mode="ascii" aria-pressed="${detailMode === 'ascii'}">ASCII</button></div>`}${langSeg}${themeSeg}</div>${left}</div>
        <div class="st-col st-right st-pscroll">${info}${commentsPane}</div>
      </div>
      <form class="st-dock" id="st-cform">
        <input class="st-name" name="author" value="${esc(lsGet(LS_AUTHOR) || '')}" autocomplete="name" placeholder="${esc(T('yourName'))}" aria-label="${esc(T('yourName'))}">
        <textarea id="st-ctext" name="text" rows="1" required placeholder="${esc(T('commentThis', { x: noun }))}" aria-label="${esc(T('commentOn', { x: noun }))}"></textarea>
        <div class="st-acts"><button class="st-btn" type="submit">${esc(T('comment'))}</button><button class="st-btn warn" type="button" data-status="cambios" aria-pressed="${item.status === 'cambios'}">${esc(T('changes'))}</button><button class="st-btn pri" type="button" data-status="aprobada" aria-pressed="${item.status === 'aprobada'}">${esc(T('approve', { x: noun }))}</button></div>
      </form></div>`;
    if (draft) { $('#st-ctext').value = draft.t; $('#st-cform [name=author]').value = draft.a || $('#st-cform [name=author]').value; }
    drawer.classList.add('open');
    document.documentElement.classList.add('st-lock');
    if (!wasOpen) { drawer.classList.add('enter'); setTimeout(() => drawer.classList.remove('enter'), 400); $('#st-drawer .st-sheet').focus({ preventScroll: true }); }
    if (saved) drawer.querySelectorAll('.st-pscroll').forEach((e, i) => { e.scrollTop = saved[i] || 0; });
    try { history.replaceState(null, '', location.pathname + location.search + '#' + id); } catch (e) {}
    afterOpen();
  }
  function afterOpen() {
    if (!current) return;
    fitPhone();
    const s = S.screens[current];
    if (s && detailMode === 'html') {
      drawPins(s);
      if (document.fonts && document.fonts.ready) { const id = current; document.fonts.ready.then(() => { if (current === id) { fitPhone(); drawPins(s); } }); }
    }
  }
  function closeItem() {
    $('#st-drawer').classList.remove('open');
    document.documentElement.classList.remove('st-lock');
    current = null;
    try { history.replaceState(null, '', location.pathname + location.search); } catch (e) {}
  }
  const step = (d) => {
    if (!current) return;
    const order = orderOf(current), n = order[order.indexOf(current) + d];
    if (n) openItem(n);
  };

  // En pantallas estrechas el teléfono grande se escala al ancho de la hoja (solo chrome).
  function fitPhone() {
    const w = $('#st-drawer .st-scale.st-lgph');
    if (!w) return;
    const box = w.parentElement, cw = box.clientWidth;
    if (!cw) return;
    const k = Math.min(1, cw / PW);
    if (k < 1) { w.classList.add('fit'); w.style.setProperty('--k', k); w.style.height = w.firstElementChild.offsetHeight * k + 'px'; }
    else { w.classList.remove('fit'); w.style.removeProperty('--k'); w.style.height = ''; }
  }

  // Puntos numerados sobre el teléfono grande. Un selector que no encuentra nada es un error de autoría: console.error.
  function drawPins(s) {
    const wrap = $('#st-drawer .st-scale.st-lgph');
    if (!wrap || !s.pins.length) return;
    wrap.querySelectorAll('.st-pin').forEach((n) => n.remove());
    const ph = wrap.firstElementChild, w0 = wrap.getBoundingClientRect();
    if (!w0.width) return;
    s.pins.forEach((p) => {
      let el = null;
      try { el = ph.querySelector(p.sel); } catch (e) {}
      if (!el) { console.error(`[studio] pin Q${p.n} on screen "${s.id}": selector matches nothing: ${p.sel}`); return; }
      const r = el.getBoundingClientRect();
      const small = r.width < 48 || r.height < 48; // objetivos chicos: el punto va arriba para no taparlos
      const x = small ? r.left + r.width / 2 : r.right - 16, y = small ? r.top - 14 : r.top + 2;
      const d = document.createElement('span');
      d.className = 'st-pin'; d.textContent = 'Q' + p.n; d.style.left = x - w0.left + 'px'; d.style.top = y - w0.top + 'px';
      wrap.appendChild(d);
    });
  }

  function buildChrome() {
    const logo = CFG.logo ? (/^\s*</.test(CFG.logo) ? CFG.logo : `<img src="${esc(CFG.logo)}" alt="">`) : '<i></i>';
    const langSeg = LANGS.length > 1 ? `<div class="st-seg" role="group" aria-label="${esc(T('langAria'))}">${LANGS.map((l) => `<button data-lang="${l}" aria-pressed="${S.lang === l}">${l}</button>`).join('')}</div>` : '';
    const themeSeg = THEMES.length > 1 ? `<div class="st-seg" role="group" aria-label="${esc(T('themeAria'))}">${THEMES.map((th) => `<button data-theme-all="${th.id}" aria-pressed="${S.theme === th.id}">${esc(tx(th.label))}</button>`).join('')}</div>` : '';
    $('#st-top').innerHTML = `<div class="st-brand">${logo}${esc(CFG.brand)}</div>
      <div class="st-tabs" id="st-tabs" role="group" aria-label="${esc(T('viewAria'))}"></div>
      <input class="st-search" id="st-q" type="search" placeholder="${esc(T('search'))}" aria-label="${esc(T('search'))}">
      <span class="st-spacer"></span>
      <button class="st-ib st-menu-btn" id="st-menu" type="button" aria-label="${esc(T('settings'))}" aria-expanded="false" aria-controls="st-set">${ico('more')}</button>
      <div class="st-settings" id="st-set">${langSeg || themeSeg ? `<span class="st-cap">${esc(T('showIn'))}</span>` : ''}${langSeg}${themeSeg}<button class="st-btn st-ghost" id="st-export" type="button">${esc(T('export'))}</button></div>`;
    const vs = VIEWS();
    const lbl = (k) => esc(T('v.' + k));
    const badge = (k) => (k === 'comentarios' ? ' <span class="st-badge st-count" hidden>0</span>' : '');
    $('#st-tabs').innerHTML = vs.map(([k]) => `<button data-view="${k}" aria-pressed="${k === view}">${lbl(k)}${badge(k)}</button>`).join('');
    $('#st-tabbar').setAttribute('aria-label', T('viewAria'));
    $('#st-tabbar').style.setProperty('--n', vs.length);
    $('#st-tabbar').innerHTML = vs.map(([k, i]) => `<button data-view="${k}" aria-pressed="${k === view}"><span class="st-ti">${ico(i)}${k === 'comentarios' ? '<span class="st-badge st-count" hidden>0</span>' : ''}</span>${lbl(k)}</button>`).join('');
  }

  function render() {
    const q = $('#st-q').value;
    document.querySelectorAll('[data-view]').forEach((b) => b.setAttribute('aria-pressed', b.dataset.view === view));
    if (view === 'mapa') renderMap(q);
    else if (view === 'producto') renderProduct(q);
    else if (view === 'componentes') renderComps(q);
    else if (view === 'cobertura') renderCoverage();
    else renderComments();
    const open = comments.filter((c) => !c.resolved).length;
    document.querySelectorAll('.st-count').forEach((b) => { b.textContent = open; b.hidden = !open; });
  }

  let toastT;
  function toast(msg) { const t = $('#st-toast'); t.textContent = msg; t.classList.add('on'); clearTimeout(toastT); toastT = setTimeout(() => t.classList.remove('on'), 2400); }

  function addComment(screen, text, author, extra) {
    const c = Object.assign({ id: (crypto.randomUUID ? crypto.randomUUID() : Math.random().toString(36).slice(2) + Date.now().toString(36)), screen, text, author, at: new Date().toISOString(), resolved: false }, extra || {});
    comments.push(c);
    return persist(c);
  }

  function setPrefs(lang, theme) {
    if (lang) { S.lang = lang; lsSet(LS_LANG, lang); }
    if (theme) { S.theme = theme; detailTheme = null; lsSet(LS_THEME, theme); }
    applyPrefs(); render();
    if (current) openItem(current, true);
  }
  const menu = (open) => { $('#st-top').classList.toggle('menu-open', open); $('#st-menu').setAttribute('aria-expanded', open); };

  document.addEventListener('click', async (e) => {
    if (!e.target.closest('#st-top')) menu(false);
    // Una miniatura es vista previa: tocar dentro abre la pantalla, nunca sigue sus enlaces internos.
    const t = e.target.closest('.st-open') || e.target.closest('[data-open],[data-close],[data-view],[data-mode],[data-dt],[data-resolve],[data-status],[data-go],[data-theme-all],[data-lang],[data-step],[data-tab],[data-filter],[data-tier],[data-more],#st-menu,#st-export');
    if (!t) return;
    if (t.dataset.go && t.closest('.st-sheet')) { e.preventDefault(); if (S.screens[t.dataset.go]) openItem(t.dataset.go); return; }
    if (t.dataset.go) return;
    if (t.dataset.open) { e.preventDefault(); tab = 'screen'; openItem(t.dataset.open); }
    else if ('close' in t.dataset) closeItem();
    else if (t.dataset.view) { view = t.dataset.view; lsSet(LS_VIEW, view); closeItem(); menu(false); render(); window.scrollTo(0, 0); }
    else if (t.dataset.filter) { filter = t.dataset.filter; render(); }
    else if (t.dataset.tier) { tierFilter = t.dataset.tier; render(); }
    else if (t.dataset.step) step(Number(t.dataset.step));
    else if (t.dataset.tab) {
      tab = t.dataset.tab;
      const sh = $('#st-drawer .st-sheet');
      sh.dataset.stab = tab;
      sh.querySelectorAll('.st-stabs [data-tab]').forEach((b) => b.setAttribute('aria-selected', b.dataset.tab === tab));
      sh.querySelectorAll('.st-pscroll').forEach((p) => { p.scrollTop = 0; });
      afterOpen();
    }
    else if (t.dataset.mode) { detailMode = t.dataset.mode; openItem(current, true); }
    else if (t.dataset.dt) { detailTheme = t.dataset.dt; openItem(current, true); }
    else if (t.dataset.lang) setPrefs(t.dataset.lang, null);
    else if (t.dataset.themeAll) setPrefs(null, t.dataset.themeAll);
    else if ('more' in t.dataset) t.classList.toggle('open');
    else if (t.id === 'st-menu') menu(!$('#st-top').classList.contains('menu-open'));
    else if (t.dataset.resolve) { const c = comments.find((x) => x.id === t.dataset.resolve); c.resolved = !c.resolved; await persist(c); render(); if (current) openItem(current, true); }
    else if (t.dataset.status) {
      const author = $('#st-cform [name=author]').value.trim();
      lsSet(LS_AUTHOR, author);
      itemOf(current).status = t.dataset.status;
      // Aprobar cierra los comentarios abiertos de esa pantalla: la pantalla es la respuesta.
      if (t.dataset.status === 'aprobada') for (const c of comments.filter((x) => x.screen === current && !x.resolved)) { c.resolved = true; await persist(c); }
      await addComment(current, t.dataset.status === 'aprobada' ? T(isKit(current) ? 'approvedC' : 'approvedS') : T('asks') + ($('#st-ctext').value.trim() || T('seeComments')), author, { kind: t.dataset.status, resolved: t.dataset.status === 'aprobada' });
      openItem(current, true); render();
    }
    else if (t.id === 'st-export') {
      if (GX || !lsSet(LS + '-probe', '1')) { exportDialog(); return; }
      const a = document.createElement('a');
      a.href = URL.createObjectURL(new Blob([JSON.stringify(comments, null, 2)], { type: 'application/json' }));
      a.download = CFG.commentsFile; a.click();
    }
  });
  document.addEventListener('submit', async (e) => {
    if (e.target.id !== 'st-cform') return;
    e.preventDefault();
    const fd = new FormData(e.target);
    const author = String(fd.get('author') || '').trim();
    lsSet(LS_AUTHOR, author);
    const text = String(fd.get('text') || '').trim();
    if (!text) return;
    await addComment(current, text, author);
    openItem(current, true); render();
    const r = $('#st-drawer .st-right'); if (r && !mobile()) r.scrollTop = r.scrollHeight;
  });
  const inField = (el) => el && el.matches && el.matches('input,textarea,select,[contenteditable]');
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      if ($('#st-top').classList.contains('menu-open')) { menu(false); return; }
      if (current) {
        const a = document.activeElement;
        if (a && a.id === 'st-ctext' && a.value.trim()) { a.blur(); return; } // conserva el borrador; un segundo Esc cierra
        closeItem();
      }
      return;
    }
    if (e.metaKey || e.ctrlKey || e.altKey) {
      if ((e.key === 'Enter') && e.target.id === 'st-ctext') $('#st-cform').requestSubmit();
      return;
    }
    if (current && !inField(e.target) && (e.key === 'ArrowLeft' || e.key === 'ArrowRight')) { e.preventDefault(); step(e.key === 'ArrowRight' ? 1 : -1); return; }
    if (e.key === '/' && !inField(e.target)) { e.preventDefault(); $('#st-q').focus(); return; }
    if ((e.key === 'Enter' || e.key === ' ') && e.target.matches && e.target.matches('.st-open')) { e.preventDefault(); openItem(e.target.dataset.open); }
  });
  window.addEventListener('resize', () => { if (current) afterOpen(); });

  // El estado de un elemento sale del comentario de aprobar/cambios más nuevo.
  function applyStatuses() {
    comments.filter((c) => c.kind).sort(byTime).forEach((c) => { const it = itemOf(c.screen); if (it && it.status !== 'implementada') it.status = c.kind; });
  }

  window.addEventListener('DOMContentLoaded', async () => {
    try { loadUses(); loadKit(); } catch (e) { console.error('[studio] kit scan failed', e); }
    const v = lsGet(LS_VIEW); if (VIEWS().some((x) => x[0] === v)) view = v;
    buildChrome();
    applyPrefs();
    await loadComments();
    if (!cdb && !GX && !serverMode && !lsSet(LS + '-probe', '1')) warnBar(T('noStore'));
    applyStatuses();
    $('#st-q').addEventListener('input', () => { if (view !== 'mapa' && view !== 'producto' && view !== 'componentes') view = 'mapa'; render(); });
    render();
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => view === 'mapa' && sizeThumbs());
    const fromHash = () => { const h = decodeURIComponent(location.hash.slice(1)); if (h && itemOf(h)) openItem(h); };
    fromHash();
    window.addEventListener('hashchange', fromHash);
  });
})();
