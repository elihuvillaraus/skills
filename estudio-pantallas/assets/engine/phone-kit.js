// Ayudantes mínimos para escribir html de pantallas sin kit propio (usa las clases .m-* de phone-kit.css).
// Se carga después de studio.js. Con un kit del proyecto no hace falta.
(function () {
  const ICONS = {
    chev: '<path d="M2 2l6 6.5L2 15" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>',
    back: '<path d="M15 4l-8 8 8 8" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>',
    close: '<path d="M6 6l12 12M18 6L6 18" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/>',
    plus: '<path d="M12 5v14M5 12h14" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"/>',
    check: '<path d="M5 12.5l4.5 4.5L19 7.5" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>',
    bell: '<path d="M6 16V11a6 6 0 0 1 12 0v5l1.5 2h-15zM10 20.5a2 2 0 0 0 4 0" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/>',
    gear: '<circle cx="12" cy="12" r="3" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3M5.3 5.3l2.1 2.1M16.6 16.6l2.1 2.1M5.3 18.7l2.1-2.1M16.6 7.4l2.1-2.1" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>',
    search: '<circle cx="10.5" cy="10.5" r="6" fill="none" stroke="currentColor" stroke-width="2"/><path d="M15 15l5 5" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>',
    more: '<circle cx="5.5" cy="12" r="1.8" fill="currentColor"/><circle cx="12" cy="12" r="1.8" fill="currentColor"/><circle cx="18.5" cy="12" r="1.8" fill="currentColor"/>',
    clock: '<circle cx="12" cy="12" r="8.5" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M12 7.5V12l3 2" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>',
    star: '<path d="M12 3.5l2.6 5.5 6 .7-4.4 4.1 1.2 6-5.4-3-5.4 3 1.2-6L3.4 9.7l6-.7z" fill="currentColor"/>',
    info: '<circle cx="12" cy="12" r="8.5" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M12 11v5.5M12 7.8v.2" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>',
    alert: '<path d="M12 3.5l9.5 16.5h-19z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/><path d="M12 10v4.5M12 17.2v.3" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>',
    chart: '<path d="M4 20V4M4 20h16" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/><path d="M7 16c3-1 5-4 7-7s3-3.5 5-4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>',
    calendar: '<rect x="3.5" y="5" width="17" height="15.5" rx="2.5" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M3.5 10h17M8 3v4M16 3v4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>',
    doc: '<path d="M6.5 3h7.5l4.5 4.5v12a1.5 1.5 0 0 1-1.5 1.5h-10.5a1.5 1.5 0 0 1-1.5-1.5v-15a1.5 1.5 0 0 1 1.5-1.5z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/><path d="M13.5 3v5h5M8.5 13h7M8.5 16.5h5" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>',
    person: '<circle cx="12" cy="8" r="3.8" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M4.5 20.5c.7-4 3.6-6.3 7.5-6.3s6.8 2.3 7.5 6.3" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>',
    heartline: '<path d="M12 20s-7.5-4.8-7.5-10.2A4.3 4.3 0 0 1 12 7.2a4.3 4.3 0 0 1 7.5 2.6C19.5 15.2 12 20 12 20z" fill="none" stroke="currentColor" stroke-width="1.8"/>',
    comment: '<path d="M4 5h16v11H9l-5 4z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/>',
    lock: '<rect x="5" y="10.5" width="14" height="10" rx="2.5" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M8 10.5V8a4 4 0 0 1 8 0v2.5" fill="none" stroke="currentColor" stroke-width="1.8"/>',
    share: '<path d="M12 3v12M7.5 7.5L12 3l4.5 4.5M5 12v7.5h14V12" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>',
    camera: '<path d="M4 8h3l1.5-2.5h7L17 8h3v11H4z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/><circle cx="12" cy="13" r="3.5" fill="none" stroke="currentColor" stroke-width="1.8"/>',
  };
  const PK = (window.PK = {});
  PK.icon = (name, cls) => `<svg ${cls ? `class="${cls}" ` : ''}viewBox="0 0 24 24" aria-hidden="true">${ICONS[name] || ''}</svg>`;
  PK.chev = () => `<svg class="chev" viewBox="0 0 10 17" aria-hidden="true">${ICONS.chev}</svg>`;
  PK.names = Object.keys(ICONS);
  // Barra de navegación superior: PK.nav('Título', { back: 'Atrás', right: 'Listo' })
  PK.nav = (title, o = {}) => `<div class="m-nav"><span>${o.back ? `<span class="m-navbtn">${PK.icon('back')}${o.back}</span>` : ''}</span><b>${title}</b><span class="r">${o.right ? `<span class="m-navbtn">${o.right}</span>` : ''}</span></div>`;
  // Barra de pestañas: PK.tabbar([['Hoy','star'],['Ajustes','gear']], 0)
  PK.tabbar = (tabs, active) => `<nav class="m-tabbar" style="grid-template-columns:repeat(${tabs.length},minmax(0,1fr))">${tabs.map(([label, ic, go], i) => `<span class="${i === active ? 'on' : ''}"${go ? ` data-go="${go}"` : ''}>${PK.icon(ic)}${label}</span>`).join('')}</nav>`;
  // Fila de lista: PK.cell('person', 'Título', 'Subtítulo', 'id-pantalla-destino')
  PK.cell = (ic, title, sub, go) => `<div class="m-cell"${go ? ` data-go="${go}"` : ''}><span class="m-sym soft">${PK.icon(ic)}</span><div class="t"><b>${title}</b>${sub ? `<span>${sub}</span>` : ''}</div>${PK.chev()}</div>`;
})();
