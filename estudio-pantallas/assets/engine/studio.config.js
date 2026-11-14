// Configuración del estudio. Se carga ANTES de studio.js. Todo es opcional salvo lo que quieras cambiar.
window.STUDIO_CONFIG = {
  brand: '__BRAND__',               // nombre en la barra superior
  logo: null,                       // URL de imagen o string <svg>…</svg>; null = cuadrito de acento
  title: null,                      // <title>; null = "<brand> · Estudio de pantallas"
  intro: null,                      // { title, text } de la vista Flujos (string o {es,en}); null = texto por defecto
  uiLang: 'es',                     // idioma de la interfaz del estudio: 'es' | 'en'
  ui: {},                           // sobrescribe textos: { clave: 'texto' } (claves en el objeto DICT de studio.js)
  screenLangs: __LANGS__,           // idiomas en que se dibujan las pantallas; el primero es el inicial
  locales: { es: 'es-MX', en: 'en-US' },
  themes: ['dark', 'light'],        // ids; el marco recibe la clase theme-<id>. Etiquetas: ['dark','light'] ya traen es/en
  defaultTheme: 'dark',
  storagePrefix: '__PREFIX__',      // prefijo de localStorage (evita choques entre estudios en el mismo origen)
  accent: '#D4FF3D',                // acento del chrome; onAccent = color del texto sobre el acento
  onAccent: '#111111',
  device: 'phone',                  // 'phone' = marco de teléfono · 'desktop' = ventana de navegador (apps de escritorio)
  phoneWidth: 393,                  // ancho de diseño del teléfono; phoneHeight = alto mínimo de la miniatura
  phoneHeight: 852,
  desktopWidth: 1440,               // ancho de diseño en escritorio (1440 o 1920, el de las capturas); desktopHeight = alto de la miniatura
  desktopHeight: 900,
  thumbWidth: null,                 // ancho de la miniatura en los carriles; null = 214 (teléfono) o 360 (escritorio)
  commentsApi: '/api/studio-comments',
  commentsFile: 'comments.json',    // solo para los mensajes de la interfaz
  kit: {
    global: __KIT_GLOBAL__,         // nombre del global del kit (p. ej. 'KIT') para rastrear qué componentes usa cada pantalla; null = sin rastreo
    // Vista Componentes: devuelve [{ id, title, group, description, render: ({ l, theme }) => html, fns?, track? }] o deja null para ocultarla.
    components: null,
    groups: null,                   // orden de los grupos; null = orden de aparición
    scaffold: [],                   // funciones del kit que solo envuelven demos (no cuentan como "uso")
  },
};
