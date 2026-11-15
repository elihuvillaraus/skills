// Escenas ilustradas del deck. Cada lámina cuenta su idea con un dibujo propio, no con tarjetas.
// Patrones tomados de master-slides (hub y radios, radar, pipeline con chispas, rack con LEDs,
// terminal, figuras en pixel art) y del motion-showreel (marco HUD, regla de progreso por capítulos).
// Todo se dibuja con HTML/CSS/SVG; los colores salen de los tokens de la marca Refracción.

const ic = (d, s = 30) => `<svg class="ic" width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">${d}</svg>`;
export const G = {
  candado: `<rect x="4" y="10" width="16" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/>`,
  chat: `<path d="M21 15a2 2 0 0 1-2 2H8l-5 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>`,
  doc: `<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h6"/>`,
  tabla: `<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18M3 15h18M9 3v18M15 3v18"/>`,
  correo: `<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/>`,
  calendario: `<rect x="3" y="4" width="18" height="17" rx="2"/><path d="M3 10h18M8 2v4M16 2v4"/>`,
  carpeta: `<path d="M3 6a2 2 0 0 1 2-2h4l2 3h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>`,
  nube: `<path d="M7 18a5 5 0 1 1 1-9.9A6 6 0 0 1 20 10a4 4 0 0 1-1 8z"/>`,
  celular: `<rect x="7" y="2" width="10" height="20" rx="2"/><path d="M11 18h2"/>`,
  laptop: `<rect x="4" y="5" width="16" height="11" rx="1"/><path d="M2 20h20"/>`,
  pantalla: `<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/>`,
  bot: `<rect x="4" y="8" width="16" height="12" rx="3"/><path d="M12 8V4M9 13v2M15 13v2"/>`,
  persona: `<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>`,
  reloj: `<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>`,
  puente: `<path d="M3 17h18M5 17V9M19 17V9M5 9c3 4 11 4 14 0"/>`,
};
const I = (k, s) => ic(G[k], s);

// Figura en pixel art (8×12). `c` es el color de la ropa; la piel y las piernas son fijas.
const FIG = ["..hhhh..", "..hhhh..", "...hh...", ".bbbbbb.", "bbbbbbbb", "b.bbbb.b", "..bbbb..", "..bbbb..", "..l..l..", "..l..l..", "..l..l..", ".ll..ll."];
const fig = (c, s = 5, cls = "") =>
  `<svg class="fig ${cls}" width="${8 * s}" height="${12 * s}" viewBox="0 0 8 12" shape-rendering="crispEdges">${FIG.map((r, y) =>
    [...r].map((ch, x) => (ch === "." ? "" : `<rect x="${x}" y="${y}" width="1" height="1" fill="${ch === "h" ? "#e8eeff" : ch === "b" ? c : "#2a3558"}"/>`)).join("")).join("")}</svg>`;
const doc = (c = "#e8eeff", s = 4) => `<svg class="pdoc" width="${6 * s}" height="${8 * s}" viewBox="0 0 6 8" shape-rendering="crispEdges"><rect width="6" height="8" fill="${c}"/><rect x="1" y="2" width="4" height="1" fill="#0b1024"/><rect x="1" y="4" width="4" height="1" fill="#0b1024"/><rect x="1" y="6" width="3" height="1" fill="#0b1024"/></svg>`;

const ok = `<span class="s ok">&#10003;</span>`;
const no = `<span class="s no">&#10005;</span>`;
const md = `<span class="s md">&#9680;</span>`;
const meter = (n, cls = "") => `<span class="meter ${cls}">${[0, 1, 2].map((k) => `<i${k < n ? ' class="on"' : ""}></i>`).join("")}</span>`;

// ── Marco HUD (motion-showreel): marcas de esquina, regla de progreso por capítulos ──
const CAPS = [[1], [2, 3, 4], [5, 6, 7], [8, 9, 10], [11, 12]];
const regla = (n) =>
  `<div class="regla">${CAPS.map((g) => `<span class="gr">${g.map((k) => `<i class="${k === n ? "on" : k < n ? "pas" : ""}"></i>`).join("")}</span>`).join("")}</div>`;
export const chrome = (num, etiqueta, activa, tracker) => {
  const n = parseInt(num, 10);
  return `
  <div class="hud"><i class="cm tl"></i><i class="cm tr"></i><i class="cm bl"></i><i class="cm br"></i></div>
  <div class="cabeza"><span class="marca"></span><span class="wm">Control AI</span>${activa ? tracker(activa) : ""}</div>
  <div class="pie"><span class="pn1">${Number.isNaN(n) ? "detalle" : String(n).padStart(2, "0") + " / 12"}</span>${Number.isNaN(n) ? "" : regla(n)}<span class="pe">${etiqueta}</span></div>`;
};

// ── Puerta (motivo del deck): el cristal reducido a un marco de luz ──
const puerta = (n, { peq = false, gente = true } = {}) => {
  const P = {
    1: { c: "var(--cobalt-400)", rot: "-72deg", nom: "La de la empresa", d: "Chat, apps y agentes", tag: "1 · Empresa" },
    2: { c: "#c9d6fb", rot: "0deg", nom: "La de Microsoft", d: "Copilot en Teams y Office", tag: "2 · Microsoft" },
    3: { c: "var(--danger-soft)", rot: "-58deg", nom: "La personal", d: "Cuentas propias en el navegador", tag: "3 · Personal" },
  }[n];
  const personas = {
    1: `<div class="fila-g f1">${fig("#4c8bff")}${fig("#8fb2ff")}</div>`,
    2: `<div class="fila-g f2">${fig("#c9d6fb")}${fig("#9aa6c4")}<span class="lic">${I("candado", 18)}</span></div>`,
    3: `<div class="fila-g f3">${fig("#ff8587")}${doc("#ff8587")}</div>`,
  }[n];
  const hoja = {
    1: `<div class="hoja h1o"></div><div class="sensor"><i style="background:#ffa41b"></i><i style="background:#ff3d7f"></i><i style="background:#11d0f5"></i><i style="background:#8577fc"></i></div>`,
    2: `<div class="hoja h2c"><div class="placa">MICROSOFT 365</div><div class="cand">${I("candado", 46)}</div><div class="rieles"></div></div>`,
    3: `<div class="hoja h3a"></div>`,
  }[n];
  return `<div class="dr d${n}${peq ? " peq" : ""}" style="--c:${P.c}">
    <div class="dr-tag">${P.tag}</div>
    <div class="dr-marco"><div class="dr-luz"></div>${hoja}</div>
    <div class="dr-suelo"></div>
    ${gente && !peq ? personas : ""}
    ${peq ? "" : `<div class="dr-nom"><b>${P.nom}</b><span>${P.d}</span></div>`}
  </div>`;
};

// ── Radar (láminas 4 y 11) ──
const radar = ({ centro, etq, puntos = "", cls = "" }) => `
  <div class="radar ${cls}">
    <div class="rg r1"></div><div class="rg r2"></div><div class="rg r3"></div>
    <div class="cruz-h"></div><div class="cruz-v"></div>
    <div class="barrido"></div>
    ${puntos}
    <div class="rc">${centro}</div>
    <div class="retq">${etq}</div>
  </div>`;
const cubo = `<svg class="cubo" width="150" height="150" viewBox="0 0 150 150" fill="none">
  <polygon points="75,14 132,46 75,78 18,46" fill="#141b30" stroke="#f6c343" stroke-width="2.4"/>
  <polygon points="18,46 75,78 75,138 18,106" fill="#0b1024" stroke="#f6c343" stroke-width="2.4"/>
  <polygon points="132,46 75,78 75,138 132,106" fill="#0e1428" stroke="#f6c343" stroke-width="2.4"/>
  <g transform="translate(60 84)" stroke="#f6c343" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><rect x="0" y="12" width="30" height="22" rx="3" fill="#0b1024"/><path d="M6 12V8a9 9 0 0 1 18 0v4"/></g>
</svg>`;

// ══════════════════════════════════════════════════════════════════════════
export const html = {
  hook: () => `
    <div class="cuerpo">
      <h1 class="chico" data-anim>Tu gente ya usa IA. Por <em>tres puertas</em>.</h1>
      <div class="puertas">
        <div id="h1">${puerta(1)}</div><div id="h2">${puerta(2)}</div><div id="h3">${puerta(3)}</div>
      </div>
    </div>`,

  copilot: () => `
    <div class="cuerpo">
      <div class="micro" data-anim>Puerta 2 · Microsoft Copilot</div>
      <h1 class="chico" data-anim>Copilot es bueno en lo suyo. <em>No venimos a quitártelo.</em></h1>
      <div class="hub" id="c1">
        <svg class="hilos" viewBox="0 0 1700 480" width="1700" height="480" fill="none">
          <g stroke="#2a3558" stroke-width="2">
            <path d="M320 90 C 520 90, 600 220, 750 235"/><path d="M320 240 H 750"/><path d="M320 390 C 520 390, 600 260, 750 245"/>
            <path d="M950 235 C 1100 220, 1180 70, 1380 62"/><path d="M950 238 C 1120 230, 1200 175, 1380 172"/><path d="M950 242 C 1120 250, 1200 300, 1380 292"/><path d="M950 245 C 1100 260, 1180 400, 1380 402"/>
            <path d="M850 150 V 70"/>
          </g>
          <g class="flujo" stroke="#c9d6fb" stroke-width="2.4" stroke-dasharray="6 26" stroke-linecap="round">
            <path d="M320 90 C 520 90, 600 220, 750 235"/><path d="M320 240 H 750"/><path d="M320 390 C 520 390, 600 260, 750 245"/>
            <path d="M950 235 C 1100 220, 1180 70, 1380 62"/><path d="M950 238 C 1120 230, 1200 175, 1380 172"/><path d="M950 242 C 1120 250, 1200 300, 1380 292"/><path d="M950 245 C 1100 260, 1180 400, 1380 402"/>
          </g>
        </svg>
        <div class="nodo" style="left:0; top:48px; width:320px"><div class="ni">${I("correo", 28)}</div><div><div class="nt">Correos</div></div></div>
        <div class="nodo" style="left:0; top:198px; width:320px"><div class="ni">${I("calendario", 28)}</div><div><div class="nt">Reuniones</div></div></div>
        <div class="nodo" style="left:0; top:348px; width:320px"><div class="ni">${I("carpeta", 28)}</div><div><div class="nt">Archivos</div></div></div>
        <div class="hub-c"><div class="anillo"></div><div class="anillo a2"></div><b>Copilot</b><span>Microsoft</span></div>
        <div class="modelos"><span>OpenAI</span><i></i><span>Anthropic</span></div>
        <div class="nodo" style="left:1380px; top:20px; width:320px"><div class="ni">${I("chat", 28)}</div><div><div class="nt">Teams</div></div></div>
        <div class="nodo" style="left:1380px; top:130px; width:320px"><div class="ni">${I("doc", 28)}</div><div><div class="nt">Word</div></div></div>
        <div class="nodo" style="left:1380px; top:250px; width:320px"><div class="ni">${I("tabla", 28)}</div><div><div class="nt">Excel</div></div></div>
        <div class="nodo" style="left:1380px; top:360px; width:320px"><div class="ni">${I("correo", 28)}</div><div><div class="nt">Outlook</div></div></div>
      </div>
      <div class="ticket" id="c2"><b>30 USD</b><span>por persona al mes<br/>precio de lista, 29-sep-2026</span></div>
    </div>`,

  limite: () => `
    <div class="fondo f-dormido tenue"></div><div class="vela vela-full"></div>
    <div class="cuerpo">
      <div class="micro" data-anim>El camino que no podemos auditar</div>
      <h1 class="chico" data-anim style="max-width: 1500px">Copilot no se puede vigilar <em>desde afuera</em>.</h1>
      <div class="dos-r">
        <div id="l1">${radar({
          centro: cubo,
          etq: "Control AI · vigilando",
          cls: "ms",
          puntos: `<span class="alto-ms">${I("candado", 20)} Dentro de Microsoft</span><span class="sinsenal">sin señal</span>`,
        })}</div>
        <div class="lectura" id="l2">
          <div class="lec"><span>solicitudes que vemos</span><i></i><b class="rojo">0</b></div>
          <div class="lec"><span>texto de las conversaciones</span><i></i><b class="rojo">no llega</b></div>
          <div class="lec"><span>puerta de Control AI</span><i></i><b class="ambar">no cabe</b></div>
          <p class="gran">Ni nosotros ni ninguna otra herramienta.</p>
          <p class="peq">Microsoft pide no intermediar el tráfico de Microsoft 365. Así está construido.</p>
        </div>
      </div>
    </div>`,

  sinver: () => `
    <div class="cuerpo">
      <div class="micro" data-anim>Características de ese camino</div>
      <h1 class="chico" data-anim>Lo que ese camino <em>no te muestra</em>.</h1>
      <div class="bento">
        <div class="bx b-log" id="v1"><div class="kk">Texto</div>
          <div class="term">
            <div class="tl1"><em>$</em> registro de Copilot · usuario 4471</div>
            <div class="tl2"><span>usuario</span><b class="v">✓ Compras</b></div>
            <div class="tl3"><span>fecha</span><b class="v">✓ 29-sep 09:13</b></div>
            <div class="tl4"><span>app</span><b class="v">✓ Teams</b></div>
            <div class="tl5"><span>texto</span><b class="tx"><u></u>no incluido</b></div>
          </div></div>
        <div class="bx b-costo" id="v2"><div class="kk">Costo</div>
          <div class="barras">${[62, 30, 88, 12, 74, 45, 20, 95].map((h) => `<i style="height:${h}%"></i>`).join("")}<u class="plano"><em>30 USD fijos</em></u><s>¿cuánto usó cada quien?</s></div></div>
        <div class="bx b-cob" id="v3"><div class="kk">Cobertura</div>
          <div class="gente10">${[1, 1, 1, 1, 0, 0, 0, 0, 0, 0].map((l) => fig(l ? "#c9d6fb" : "#3a4566", 4, l ? "lit" : "dim")).join("")}</div>
          <div class="cob-t"><span class="l">con licencia</span><span class="d">sin licencia → buscan otra puerta</span></div></div>
        <div class="bx b-mem" id="v4"><div class="kk">Memoria</div>
          <div class="escala2"><div class="carril"><i class="d180"></i><em>180 días por defecto</em></div><div class="ejes"><span>hoy</span><span>10 años, sólo con licencia adicional</span></div></div></div>
      </div>
    </div>`,

  lado: () => `
    <div class="cuerpo">
      <h1 class="chico" data-anim>Lado a lado.</h1>
      <div class="racks">
        <div class="rack izq">
          <div class="rk-cab"><b>Microsoft Copilot</b><span>por su cuenta</span></div>
          <div class="unit u1" id="t1"><span class="led verde"></span><b>Sí</b></div>
          <div class="unit u2" id="t2"><span class="led verde"></span><b>Sí</b></div>
          <div class="unit u3" id="t3"><span class="led rojo"></span><b>No</b></div>
          <div class="unit u4" id="t4"><span class="led ambar"></span><b>Asiento fijo</b></div>
          <div class="unit u5" id="t5"><span class="led ambar"></span><b>Sin el texto</b></div>
        </div>
        <div class="etiquetas">
          <div class="rk-cab vacia"></div>
          <div class="et" data-t="t1">Vive en Word, Excel y Outlook</div>
          <div class="et" data-t="t2">Lee tus correos y reuniones</div>
          <div class="et" data-t="t3">Se puede vigilar y frenar</div>
          <div class="et" data-t="t4">Costo por persona</div>
          <div class="et" data-t="t5">Registro de cada solicitud</div>
        </div>
        <div class="rack der">
          <div class="rk-cab"><b>Control AI</b><span>la puerta</span></div>
          <div class="unit u1" id="t1b"><span class="led rojo"></span><b>No</b></div>
          <div class="unit u2" id="t2b"><span class="led rojo"></span><b>No</b></div>
          <div class="unit u3" id="t3b"><span class="led verde"></span><b>Sí</b></div>
          <div class="unit u4" id="t4b"><span class="led verde"></span><b>Por persona, área y agente</b></div>
          <div class="unit u5" id="t5b"><span class="led verde"></span><b>Completo, datos tapados</b></div>
        </div>
      </div>
    </div>`,

  conviven: () => `
    <div class="cuerpo">
      <h1 class="chico" data-anim style="max-width: 1500px">Copilot en su terreno. <em>Control AI en todo lo demás.</em></h1>
      <div class="mapa-t">
        <div class="terr t-ms" id="m1">
          <div class="tt">Territorio de Copilot</div>
          <div class="ico4"><span>${I("chat", 26)}Teams</span><span>${I("doc", 26)}Word</span><span>${I("tabla", 26)}Excel</span><span>${I("correo", 26)}Outlook</span></div>
          <div class="regla-ms"><span>Aquí manda Microsoft</span><span>Sus reglas, en su panel</span></div>
        </div>
        <div class="frontera"></div>
        <div class="terr t-cai" id="m2">
          <span class="chip chip-ok">HOY</span>
          <div class="tt">Territorio de Control AI</div>
          <div class="ico4"><span>${I("chat", 26)}Chat</span><span>${I("pantalla", 26)}Apps</span><span>${I("bot", 26)}Agentes</span></div>
          <div class="mini-p"><i style="--k:#4c8bff">Identidad</i><i style="--k:#ff3d7f">Datos personales</i><i style="--k:#11d0f5">Límite</i><i style="--k:#ffa41b">Costo</i><i style="--k:#8577fc">Evidencia</i></div>
        </div>
        <div class="puente p-a" id="m3"><span class="chip chip-wip">EN CONSTRUCCIÓN</span>
          <b>Ver Copilot en tu panel</b><em>después del hecho, con permiso del administrador</em><div class="pl"><i></i></div></div>
        <div class="puente p-b" id="m4"><span class="chip chip-wip">EN CONSTRUCCIÓN</span>
          <b>Un asistente en Teams</b><em>con Control AI detrás, sin licencia de Copilot</em><div class="pl inv"><i></i></div></div>
      </div>
    </div>`,

  sombra: () => `
    <div class="cuerpo">
      <div class="micro" data-anim>Puerta 3 · La personal</div>
      <h1 class="chico" data-anim style="max-width: 1560px">Alguien pegó un contrato en su ChatGPT personal.<br /><em>Nadie se enteró.</em></h1>
      <div class="fuga" id="s1">
        <div class="nd-p">${fig("#ff8587", 6, "bob")}<b>Jurídico</b></div>
        <div class="via"><i class="pkt">${doc("#e8eeff", 5)}</i><span class="camino"></span></div>
        <div class="muro-e"><span>límite de la empresa</span><div class="ojo-no">${I("persona", 22)} sin registro</div></div>
        <div class="via v2"><span class="camino"></span></div>
        <div class="nube-p"><div class="nn">${I("nube", 40)}</div><b>ChatGPT</b><em>cuenta personal</em></div>
      </div>
      <div class="vs2" id="s2">
        <div class="pl-vs malo"><span>Cuenta personal</span><b>lo que escribes puede entrenar el modelo</b></div>
        <div class="pl-vs bueno"><span>Plan de empresa o API</span><b>por defecto, no entrena</b></div>
      </div>
    </div>`,

  atender: () => `
    <div class="cuerpo">
      <h1 class="chico" data-anim>Ver, ofrecer, <em>cerrar</em>.</h1>
      <div class="pipe">
        <svg class="rail" viewBox="0 0 1700 120" width="1700" height="120" fill="none">
          <path id="riel" d="M283 60 H1417" stroke="#2a3558" stroke-width="3"/>
          <path d="M283 60 H1417" stroke="#ff8587" stroke-width="3" stroke-dasharray="4 18" opacity=".7"/>
          <circle r="7" fill="#ff8587"><animateMotion dur="4.5s" repeatCount="indefinite"><mpath href="#riel"/></animateMotion></circle>
          <circle r="7" fill="#ff8587" opacity=".6"><animateMotion dur="4.5s" begin="-1.5s" repeatCount="indefinite"><mpath href="#riel"/></animateMotion></circle>
          <circle r="7" fill="#ff8587" opacity=".4"><animateMotion dur="4.5s" begin="-3s" repeatCount="indefinite"><mpath href="#riel"/></animateMotion></circle>
        </svg>
        <div class="est e1" id="a1"><div class="dot">${I("pantalla", 34)}</div><div class="pk">VER</div><div class="pt">Lees los registros de tu red</div>
          <div class="mk1"><div class="fuentes"><span>SSO</span><span>Proxy</span><span>DNS</span></div><i class="fl">&rarr;</i>
            <div class="mini-t"><div><b>Compras</b><em>ChatGPT</em><u>142</u></div><div><b>Comercial</b><em>Gemini</em><u>87</u></div><div><b>Jurídico</b><em>ChatGPT</em><u>31</u></div></div></div></div>
        <div class="est e2" id="a2"><div class="dot">${I("chat", 34)}</div><div class="pk">OFRECER</div><div class="pt">Invitas a tu gente al chat de la empresa</div>
          <div class="mk2"><div class="fp"><b>Compras</b><span class="inv1">Invitar al chat</span><span class="okk">✓ invitada</span></div>
            <div class="fp"><b>Comercial</b><span class="inv1 b">Invitar al chat</span><span class="okk b">✓ invitada</span></div><i class="cursor"></i></div></div>
        <div class="est e3" id="a3"><div class="dot">${I("candado", 34)}</div><div class="pk">CERRAR</div><div class="pt">Tu equipo de TI bloquea las cuentas personales</div>
          <div class="mk3"><div class="muro-l"><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i></div><span class="sellar">BLOQUEADO</span><em>cuentas personales</em></div></div>
      </div>
      <div class="mide" id="a4"><span class="mono">Y se mide</span><div class="barra-m"><i></i></div><b>3 de 5 invitadas ya usan el chat</b><em>ejemplo</em></div>
    </div>`,

  limitesombra: () => `
    <div class="fondo f-dormido tenue"></div><div class="vela vela-full"></div>
    <div class="cuerpo">
      <div class="micro" data-anim>Sin letra chica</div>
      <h1 class="chico" data-anim>Y lo que <em>no</em> vemos.</h1>
      <div class="dos-r">
        <div id="n1">${radar({
          centro: `<span class="rmk">${I("red", 34)}</span>`,
          etq: "Tu red",
          cls: "red",
          puntos: `<span class="bl b1" title="SSO"><em>SSO</em></span><span class="bl b2"><em>Proxy</em></span><span class="bl b3"><em>DNS</em></span>
            <span class="fuera f1">${I("celular", 26)}<em>datos móviles</em></span><span class="fuera f2">${I("laptop", 26)}<em>fuera de la red</em></span>`,
        })}</div>
        <div class="lectura" id="n2">
          <div class="cero"><b>0</b><span class="alt"><em class="a1">no hay uso</em><em class="a2">todavía no lo vemos</em></span></div>
          <p class="peq">Desde afuera un cero no distingue las dos cosas.</p>
          <div class="lec"><span>lo que sale de tu red</span><i></i><b class="rojo">sin pista</b></div>
          <div class="lec"><span>bloquear</span><i></i><b class="ambar">le toca a TI</b></div>
        </div>
      </div>
    </div>`,

  mapa: () => `
    <div class="cuerpo">
      <h1 class="chico" data-anim>Los tres caminos, <em>de un vistazo</em>.</h1>
      <div class="puertas peq3">
        <div class="col-m" id="r1">${puerta(1, { peq: true })}
          <div class="med"><span>¿Lo vemos?</span>${meter(3, "ver")}<em>Todo, en el momento</em></div>
          <div class="med"><span>¿Lo cuidamos?</span>${meter(3, "ver")}<em>Sí</em></div></div>
        <div class="col-m" id="r2">${puerta(2, { peq: true })}
          <div class="med"><span>¿Lo vemos?</span>${meter(1, "amb")}<em>Después del hecho <u>en construcción</u></em></div>
          <div class="med"><span>¿Lo cuidamos?</span>${meter(0, "amb")}<em>No, lo cuida Microsoft</em></div></div>
        <div class="col-m" id="r3">${puerta(3, { peq: true })}
          <div class="med"><span>¿Lo vemos?</span>${meter(1, "amb")}<em>Pistas de tu red</em></div>
          <div class="med"><span>¿Lo cuidamos?</span>${meter(0, "amb")}<em>No directamente</em></div></div>
      </div>
    </div>`,

  porque: () => `
    <div class="fondo f-dormido tenue"></div><div class="vela vela-full"></div>
    <div class="cuerpo">
      <h1 class="chico" data-anim style="max-width: 1500px">Microsoft lo pide así. <em>Y romperlo rompe Copilot.</em></h1>
      <div class="dos-r inv-r">
        <div class="lectura" id="q1">
          <div class="lec"><span>descifrar su tráfico</span><i></i><b class="rojo">no se debe</b></div>
          <div class="lec"><span>ponerse en medio</span><i></i><b class="rojo">rompe funciones</b></div>
          <div class="lec"><span>consultar después</span><i></i><b class="verde">vía oficial</b></div>
        </div>
        <p class="gran" id="q2" style="max-width: 700px">Se puede leer lo que pasó. No se puede frenar mientras pasa.</p>
      </div>
    </div>`,
};

export const frags = {
  hook: [["h1"], ["h2"], ["h3"]],
  copilot: [["c1"], ["c2"]],
  limite: [["l1"], ["l2"]],
  sinver: [["v1"], ["v2"], ["v3"], ["v4"]],
  lado: [["t1", "t2", "t1b", "t2b"], ["t3", "t3b"], ["t4", "t5", "t4b", "t5b"]],
  conviven: [["m1", "m2"], ["m3"], ["m4"]],
  sombra: [["s1"], ["s2"]],
  atender: [["a1"], ["a2"], ["a3"], ["a4"]],
  limitesombra: [["n1"], ["n2"]],
  mapa: [["r1"], ["r2"], ["r3"]],
  porque: [["q1"], ["q2"]],
};

// ══════════════════════════════════════════════════════════════════════════
export const css = `
      /* ── HUD (motion-showreel) ── */
      .hud { position: absolute; inset: 0; pointer-events: none; z-index: 3; }
      .cm { position: absolute; width: 26px; height: 26px; border: 0 solid rgba(143,178,255,0.35); }
      .cm.tl { left: 44px; top: 44px; border-left-width: 2px; border-top-width: 2px; } .cm.tr { right: 44px; top: 44px; border-right-width: 2px; border-top-width: 2px; }
      .cm.bl { left: 44px; bottom: 44px; border-left-width: 2px; border-bottom-width: 2px; } .cm.br { right: 44px; bottom: 44px; border-right-width: 2px; border-bottom-width: 2px; }
      .cols { display: none; }
      .pie { justify-content: space-between; align-items: center; border-top: 0; padding-top: 0; left: 110px; right: 110px; bottom: 58px; }
      .pie .pn1, .pie .pe { font-family: var(--font-mono); font-size: 18px; color: var(--fg-muted); min-width: 260px; }
      .pie .pe { text-align: right; color: var(--fg-subtle); }
      .regla { display: flex; gap: 22px; }
      .regla .gr { display: flex; gap: 4px; }
      .regla i { width: 22px; height: 4px; border-radius: 2px; background: rgba(143,178,255,0.18); }
      .regla i.pas { background: rgba(143,178,255,0.5); } .regla i.on { background: var(--cobalt-400); box-shadow: 0 0 12px var(--cobalt-400); }

      /* ── Puertas (láminas 2 y 12): el cristal reducido a un marco de luz ── */
      .puertas { display: grid; grid-template-columns: repeat(3, 1fr); margin-top: 24px; height: 640px; }
      .dr { position: relative; display: flex; flex-direction: column; align-items: center; --dw: 250px; --dh: 400px; }
      .dr-tag { font-family: var(--font-mono); font-size: 18px; letter-spacing: 0.12em; text-transform: uppercase; color: var(--c); border: 1px solid var(--c); border-radius: 999px; padding: 6px 16px; margin-bottom: 18px; }
      .dr-marco { position: relative; width: var(--dw); height: var(--dh); border: 4px solid var(--c); border-bottom: 0; border-radius: 8px 8px 0 0; background: #04060c; perspective: 900px; box-shadow: 0 0 90px -24px var(--c); }
      .dr-luz { position: absolute; inset: 0; opacity: 0; }
      .hoja { position: absolute; left: 0; top: 0; bottom: 0; width: 100%; }
      .d1 .dr-luz { opacity: 1; background: radial-gradient(ellipse at 50% 60%, rgba(232,238,255,0.95), rgba(76,139,255,0.7) 45%, rgba(26,103,254,0.25) 80%); }
      .hoja.h1o { width: 30%; background: linear-gradient(90deg, #0b1024, #141d3a); border: 2px solid rgba(76,139,255,0.8); clip-path: polygon(0 0, 100% 5%, 100% 95%, 0 100%); }
      .sensor { position: absolute; left: 34%; right: 8%; top: 16px; display: flex; gap: 6px; }
      .sensor i { flex: 1; height: 5px; border-radius: 3px; }
      .d2 .dr-luz { opacity: 1; background: linear-gradient(180deg, #0a0f20, #05070d); }
      .hoja.h2c { background: repeating-linear-gradient(90deg, #121a31 0 34px, #0e1428 34px 36px); border: 2px solid rgba(201,214,251,0.55); }
      .placa { position: absolute; left: 50%; top: 22px; transform: translateX(-50%); font-family: var(--font-mono); font-size: 14px; letter-spacing: 0.12em; color: #c9d6fb; border: 1px solid rgba(201,214,251,0.5); padding: 4px 10px; white-space: nowrap; }
      .cand { position: absolute; left: 50%; top: 50%; transform: translate(-50%, -50%); color: #c9d6fb; }
      .rieles { position: absolute; inset: 0; box-shadow: inset 0 0 0 10px rgba(5,7,13,0.55); }
      .d3 .dr-luz { opacity: 1; background: radial-gradient(ellipse at 20% 60%, rgba(255,133,135,0.9), rgba(245,72,74,0.55) 40%, rgba(120,20,30,0.2) 80%); }
      .hoja.h3a { width: 20%; background: linear-gradient(90deg, #0b1024, #1a1330); border: 2px solid rgba(245,72,74,0.7); clip-path: polygon(0 0, 100% 4%, 100% 96%, 0 100%); }
      .dr-suelo { width: 100%; height: 2px; background: linear-gradient(90deg, transparent, rgba(143,178,255,0.4), transparent); }
      .dr-nom { text-align: center; margin-top: 22px; } .dr-nom b { display: block; font-size: 34px; font-weight: 600; letter-spacing: -0.03em; color: var(--fg-strong); }
      .dr-nom span { display: block; font-size: 24px; color: var(--fg-muted); margin-top: 6px; }
      .fila-g { position: absolute; bottom: 132px; display: flex; align-items: flex-end; gap: 10px; }
      .fila-g.f1 { left: 10%; } .fila-g.f2 { left: 6%; } .fila-g.f3 { right: 8%; }
      .fig { display: block; animation: bob 1.4s steps(2) infinite; } .fig:nth-child(2) { animation-delay: .35s; }
      @keyframes bob { 50% { transform: translateY(-4px); } }
      .lic { color: #c9d6fb; align-self: center; margin-left: -4px; }
      .pdoc { display: block; animation: sale 3s ease-in-out infinite; }
      @keyframes sale { 0%,100% { transform: translate(0,0) rotate(-6deg); } 50% { transform: translate(-26px,-12px) rotate(4deg); } }
      .dr.peq { --dw: 150px; --dh: 250px; }
      .dr.peq .dr-tag { font-size: 15px; padding: 4px 12px; margin-bottom: 12px; }
      .dr.peq .sensor i { height: 4px; } .dr.peq .placa { font-size: 10px; top: 12px; padding: 2px 6px; } .dr.peq .cand svg { width: 30px; height: 30px; }
      .peq3 { height: auto; margin-top: 26px; align-items: start; }
      .col-m { display: flex; flex-direction: column; align-items: center; gap: 0; }
      .col-m .dr { margin-bottom: 20px; }
      .med { width: 76%; display: grid; grid-template-columns: 1fr auto; column-gap: 14px; align-items: center; padding: 10px 0; border-top: 1px solid var(--line-800); }
      .med span { font-family: var(--font-mono); font-size: 16px; letter-spacing: 0.1em; text-transform: uppercase; color: var(--fg-muted); }
      .med em { grid-column: 1 / 3; font-style: normal; font-size: 24px; color: var(--fg-strong); margin-top: 4px; }
      .med em u { text-decoration: none; font-family: var(--font-mono); font-size: 14px; color: var(--warn); border: 1px solid var(--warn); border-radius: 4px; padding: 2px 6px; margin-left: 6px; letter-spacing: .08em; text-transform: uppercase; }
      .meter.ver i.on { background: var(--ok); } .meter.amb i.on { background: var(--warn); }

      /* ── Hub de Copilot (lámina 3) ── */
      .hub { position: relative; width: 1700px; height: 480px; margin-top: 8px; }
      .hub-c { position: absolute; left: 750px; top: 150px; width: 200px; height: 200px; border-radius: 50%; display: flex; flex-direction: column; align-items: center; justify-content: center; background: radial-gradient(circle, #1a2444, #0b1024); border: 2px solid #c9d6fb; box-shadow: 0 0 80px -10px rgba(201,214,251,0.5); }
      .hub-c b { font-size: 34px; font-weight: 600; color: var(--fg-strong); } .hub-c span { font-family: var(--font-mono); font-size: 16px; color: var(--fg-muted); }
      .anillo { position: absolute; inset: -18px; border-radius: 50%; border: 1px solid rgba(201,214,251,0.5); animation: onda 3s ease-out infinite; }
      .anillo.a2 { animation-delay: 1.5s; }
      @keyframes onda { from { transform: scale(0.9); opacity: 0.9; } to { transform: scale(1.5); opacity: 0; } }
      .modelos { position: absolute; left: 700px; top: 20px; width: 300px; display: flex; align-items: center; justify-content: center; gap: 14px; font-family: var(--font-mono); font-size: 20px; color: var(--fg-strong); border: 1px solid rgba(201,214,251,0.4); border-radius: 999px; padding: 10px 0; background: rgba(14,20,40,0.85); }
      .modelos i { width: 6px; height: 6px; border-radius: 50%; background: #c9d6fb; }
      .ticket { position: relative; align-self: flex-start; display: flex; align-items: center; gap: 22px; margin-top: 10px; padding: 14px 30px 14px 26px; background: linear-gradient(90deg, rgba(232,238,255,0.10), rgba(232,238,255,0.04)); border: 1px dashed rgba(201,214,251,0.45); border-radius: 10px; }
      .ticket::before, .ticket::after { content: ""; position: absolute; top: 50%; width: 18px; height: 18px; margin-top: -9px; border-radius: 50%; background: var(--ink-950); border: 1px dashed rgba(201,214,251,0.45); }
      .ticket::before { left: -10px; } .ticket::after { right: -10px; }
      .ticket b { font-family: var(--font-mono); font-size: 40px; font-weight: 500; color: var(--fg-strong); }
      .ticket span { font-size: 21px; line-height: 1.35; color: var(--fg-muted); }

      /* ── Radar (láminas 4 y 11) ── */
      .dos-r { display: grid; grid-template-columns: 600px 1fr; gap: 90px; align-items: center; flex: 1; }
      .inv-r { grid-template-columns: 1fr 1fr; }
      .radar { position: relative; width: 560px; height: 560px; border-radius: 50%; border: 1px solid rgba(143,178,255,0.35); background: radial-gradient(circle, rgba(76,139,255,0.10), rgba(5,7,13,0) 68%); }
      .rg { position: absolute; border-radius: 50%; border: 1px solid rgba(143,178,255,0.18); } .rg.r1 { inset: 70px; } .rg.r2 { inset: 140px; } .rg.r3 { inset: 210px; }
      .cruz-h, .cruz-v { position: absolute; background: rgba(143,178,255,0.14); } .cruz-h { left: 0; right: 0; top: 50%; height: 1px; } .cruz-v { top: 0; bottom: 0; left: 50%; width: 1px; }
      .barrido { position: absolute; inset: 0; border-radius: 50%; background: conic-gradient(from 0deg, rgba(76,139,255,0) 0 280deg, rgba(76,139,255,0.5) 359deg, rgba(143,178,255,0.9) 360deg); animation: gira 4.2s linear infinite; }
      @keyframes gira { to { transform: rotate(360deg); } }
      .rc { position: absolute; left: 50%; top: 50%; transform: translate(-50%, -50%); }
      .retq { position: absolute; left: 50%; bottom: -46px; transform: translateX(-50%); font-family: var(--font-mono); font-size: 19px; letter-spacing: 0.1em; text-transform: uppercase; color: var(--cobalt-300); white-space: nowrap; }
      .radar.ms .rc { animation: latido 2.4s ease-in-out infinite; } @keyframes latido { 50% { transform: translate(-50%, -50%) scale(1.04); } }
      .alto-ms { position: absolute; left: 50%; top: 92px; transform: translateX(-50%); display: flex; gap: 8px; align-items: center; font-family: var(--font-mono); font-size: 17px; letter-spacing: 0.08em; text-transform: uppercase; color: var(--warn); white-space: nowrap; }
      .sinsenal { position: absolute; left: 50%; bottom: 92px; transform: translateX(-50%); font-family: var(--font-mono); font-size: 18px; color: var(--danger-soft); border: 1px solid var(--danger); padding: 4px 12px; border-radius: 4px; animation: parpadeo 1.6s steps(2) infinite; }
      @keyframes parpadeo { 50% { opacity: 0.25; } }
      .rmk { color: var(--cobalt-300); display: block; }
      .bl { position: absolute; width: 16px; height: 16px; border-radius: 50%; background: var(--cobalt-400); box-shadow: 0 0 18px var(--cobalt-400); animation: ping 4.2s linear infinite; }
      .bl em { position: absolute; left: 22px; top: -4px; font-style: normal; font-family: var(--font-mono); font-size: 16px; color: var(--fg-strong); }
      .bl.b1 { left: 350px; top: 150px; } .bl.b2 { left: 170px; top: 330px; animation-delay: 1.2s; } .bl.b3 { left: 390px; top: 370px; animation-delay: 2.4s; }
      @keyframes ping { 0%,55% { opacity: 1; } 100% { opacity: 0.35; } }
      .fuera { position: absolute; display: flex; flex-direction: column; align-items: center; gap: 4px; color: var(--fg-subtle); }
      .fuera em { font-style: normal; font-family: var(--font-mono); font-size: 15px; letter-spacing: 0.06em; white-space: nowrap; }
      .fuera.f1 { right: -96px; top: 70px; } .fuera.f2 { left: -8px; bottom: 34px; }
      .fuera::after { content: "?"; position: absolute; top: -12px; right: -6px; font-family: var(--font-mono); font-size: 20px; color: var(--danger-soft); }
      .lectura { display: flex; flex-direction: column; gap: 0; max-width: 820px; }
      .lec { display: flex; align-items: baseline; gap: 14px; padding: 16px 0; border-bottom: 1px solid var(--line-800); font-family: var(--font-mono); font-size: 22px; color: var(--fg-muted); }
      .lec i { flex: 1; border-bottom: 1px dotted rgba(143,178,255,0.3); transform: translateY(-5px); }
      .lec b { font-weight: 500; font-size: 28px; } .rojo { color: var(--danger-soft); } .ambar { color: var(--warn); } .verde { color: var(--ok); }
      .gran { font-size: 44px; line-height: 1.12; font-weight: 600; letter-spacing: -0.03em; color: var(--fg-strong); margin: 40px 0 0; max-width: 780px; }
      .lectura .peq { font-size: 24px; line-height: 1.4; color: var(--fg-muted); margin: 14px 0 0; }
      .cero { display: flex; align-items: center; gap: 30px; padding-bottom: 8px; }
      .cero b { font-family: var(--font-mono); font-weight: 500; font-size: 150px; line-height: 1; color: var(--danger-soft); text-shadow: 0 0 60px rgba(245,72,74,0.4); }
      .cero .alt { position: relative; height: 60px; width: 420px; } .cero em { position: absolute; left: 0; top: 0; font-style: normal; font-size: 34px; font-weight: 600; color: var(--fg-strong); animation: alterna 5s infinite; }
      .cero em.a2 { animation-delay: -2.5s; color: var(--warn); } @keyframes alterna { 0%,45% { opacity: 1; transform: none; } 50%,95% { opacity: 0; transform: translateY(10px); } 100% { opacity: 1; } }

      /* ── Bento de "lo que no muestra" (lámina 5) ── */
      .bento { display: grid; grid-template-columns: 1.15fr 0.85fr 1fr; grid-template-rows: 270px 230px; gap: 22px; margin-top: 30px; }
      .bx { position: relative; border-radius: 16px; border: 1px solid rgba(143,178,255,0.16); background: linear-gradient(180deg, rgba(20,29,54,0.75), rgba(11,16,36,0.8)); padding: 22px 26px; overflow: hidden; }
      .b-log { grid-column: 1 / 3; } .b-cob { grid-column: 1 / 2; } .b-mem { grid-column: 2 / 4; grid-row: 2; } .b-costo { grid-column: 3; grid-row: 1; }
      .kk { font-family: var(--font-mono); font-size: 17px; letter-spacing: 0.14em; text-transform: uppercase; color: var(--warn); }
      .term { margin-top: 14px; font-family: var(--font-mono); font-size: 24px; line-height: 1.6; color: var(--fg); }
      .term > div { display: flex; gap: 20px; opacity: 0; animation: tipea 8s infinite; }
      .term .tl1 { animation-delay: 0s; color: var(--fg-muted); } .term .tl1 em { font-style: normal; color: var(--cobalt-300); margin-right: 10px; }
      .term .tl2 { animation-delay: .5s; } .term .tl3 { animation-delay: 1s; } .term .tl4 { animation-delay: 1.5s; } .term .tl5 { animation-delay: 2s; }
      @keyframes tipea { 0% { opacity: 0; transform: translateX(-8px); } 6%,92% { opacity: 1; transform: none; } 100% { opacity: 0; } }
      .term span { width: 130px; color: var(--fg-subtle); } .term b { font-weight: 400; } .term b.v { color: var(--ok); }
      .term b.tx { position: relative; color: var(--danger-soft); display: flex; align-items: center; gap: 14px; }
      .term b.tx u { display: block; width: 230px; height: 26px; background: repeating-linear-gradient(90deg, #1b2440 0 8px, #0e1428 8px 12px); border: 1px solid rgba(245,72,74,0.6); }
      .barras { position: absolute; left: 26px; right: 26px; top: 60px; bottom: 36px; display: flex; align-items: flex-end; gap: 10px; }
      .barras i { flex: 1; background: repeating-linear-gradient(135deg, rgba(154,166,196,0.28) 0 5px, transparent 5px 10px); border: 1px dashed rgba(154,166,196,0.4); border-bottom: 0; }
      .barras .plano { position: absolute; left: -8px; right: -8px; bottom: 60%; height: 3px; background: var(--warn); box-shadow: 0 0 14px rgba(246,195,67,0.7); }
      .barras .plano em { position: absolute; right: 0; top: -30px; font-style: normal; font-family: var(--font-mono); font-size: 20px; color: var(--warn); }
      .barras s { position: absolute; left: 0; top: -6px; text-decoration: none; font-size: 19px; color: var(--fg-subtle); }
      .gente10 { display: flex; gap: 12px; margin-top: 26px; align-items: flex-end; } .fig.dim { opacity: 0.45; animation: none; } .fig.lit { animation-duration: 2s; }
      .cob-t { display: flex; justify-content: space-between; gap: 14px; margin-top: 16px; font-size: 19px; color: var(--fg-muted); } .cob-t .l { color: #c9d6fb; }
      .escala2 { margin-top: 44px; } .carril { position: relative; height: 26px; border-radius: 13px; background: repeating-linear-gradient(90deg, rgba(154,166,196,0.22) 0 6px, transparent 6px 12px); border: 1px solid rgba(154,166,196,0.3); }
      .carril .d180 { position: absolute; left: 0; top: 0; bottom: 0; width: 4.9%; background: var(--warn); border-radius: 13px 0 0 13px; box-shadow: 0 0 18px rgba(246,195,67,0.8); }
      .carril em { position: absolute; left: calc(4.9% + 14px); top: -34px; font-style: normal; font-family: var(--font-mono); font-size: 20px; color: var(--warn); white-space: nowrap; }
      .escala2 .ejes { display: flex; justify-content: space-between; margin-top: 14px; font-family: var(--font-mono); font-size: 19px; color: var(--fg-muted); }

      /* ── Racks (lámina 7) ── */
      .racks { display: grid; grid-template-columns: 1fr 620px 1fr; gap: 0; margin-top: 34px; align-items: start; }
      .rack { border: 3px solid #26304f; border-radius: 12px; background: linear-gradient(180deg, #0e1428, #090d1c); padding: 0 0 10px; position: relative; box-shadow: inset 0 0 0 1px rgba(255,255,255,0.03), 0 40px 80px -40px rgba(0,0,0,0.9); }
      .rack.der { border-color: rgba(76,139,255,0.7); box-shadow: 0 0 90px -30px rgba(76,139,255,0.55), inset 0 0 0 1px rgba(255,255,255,0.03); }
      .rk-cab { height: 62px; display: flex; align-items: center; justify-content: space-between; padding: 0 22px; background: #121a31; border-bottom: 3px solid #26304f; border-radius: 8px 8px 0 0; }
      .rack.der .rk-cab { border-bottom-color: rgba(76,139,255,0.7); background: #12204a; }
      .rk-cab b { font-size: 24px; font-weight: 600; color: var(--fg-strong); } .rk-cab span { font-family: var(--font-mono); font-size: 16px; color: var(--fg-muted); }
      .rk-cab.vacia { background: none; border: 0; }
      .unit { height: 88px; margin: 10px 12px 0; display: flex; align-items: center; gap: 20px; padding: 0 22px; border-radius: 6px; background: repeating-linear-gradient(180deg, #0b1124 0 3px, #0d1428 3px 6px); border: 1px solid #1c2645; font-size: 26px; color: var(--fg-strong); position: relative; }
      .unit::before, .unit::after { content: ""; position: absolute; top: 8px; width: 7px; height: 7px; border-radius: 50%; background: #26304f; } .unit::before { left: 6px; } .unit::after { right: 6px; }
      .unit b { font-weight: 500; }
      .led { width: 22px; height: 22px; border-radius: 50%; flex: none; }
      .led.verde { background: var(--ok); box-shadow: 0 0 16px var(--ok); animation: parp 2.4s ease-in-out infinite; } .led.rojo { background: var(--danger); box-shadow: 0 0 14px var(--danger); } .led.ambar { background: var(--warn); box-shadow: 0 0 14px var(--warn); }
      @keyframes parp { 50% { opacity: 0.55; } }
      .etiquetas { padding: 0 10px; } .et { height: 88px; margin-top: 10px; display: flex; align-items: center; justify-content: center; text-align: center; font-size: 26px; font-weight: 600; color: var(--fg-strong); letter-spacing: -0.02em; position: relative; }
      .et::before, .et::after { content: ""; position: absolute; top: 50%; height: 1px; width: 22px; background: rgba(143,178,255,0.3); } .et::before { left: -6px; } .et::after { right: -6px; }

      /* ── Territorios (lámina 8) ── */
      .mapa-t { position: relative; height: 560px; margin-top: 40px; width: 1700px; }
      .terr { position: absolute; top: 0; width: 640px; height: 560px; border-radius: 22px; padding: 30px 34px; }
      .t-ms { left: 0; border: 2px solid rgba(201,214,251,0.5); background: repeating-linear-gradient(135deg, rgba(201,214,251,0.06) 0 12px, rgba(201,214,251,0) 12px 24px); }
      .t-cai { right: 0; border: 2px solid rgba(76,139,255,0.8); background: radial-gradient(ellipse at 70% 30%, rgba(76,139,255,0.22), rgba(11,16,36,0.6) 70%); box-shadow: 0 0 100px -30px rgba(76,139,255,0.55); }
      .terr .tt { font-family: var(--font-mono); font-size: 20px; letter-spacing: 0.12em; text-transform: uppercase; color: var(--fg-muted); }
      .t-cai .tt { color: var(--cobalt-300); margin-top: 16px; }
      .t-cai .chip { position: absolute; right: 30px; top: 26px; }
      .regla-ms { position: absolute; left: 34px; right: 34px; bottom: 30px; display: flex; justify-content: space-between; font-family: var(--font-mono); font-size: 17px; letter-spacing: 0.08em; text-transform: uppercase; color: var(--fg-subtle); border-top: 1px dashed rgba(201,214,251,0.25); padding-top: 14px; }
      .mini-p { position: absolute; left: 34px; right: 34px; top: 200px; display: flex; flex-wrap: wrap; gap: 8px; }
      .mini-p i { font-style: normal; font-size: 19px; color: var(--fg-strong); padding: 8px 14px; border-radius: 8px; border: 1px solid var(--k); background: rgba(11,16,36,0.7); }
      .ico4 { display: flex; flex-wrap: wrap; gap: 16px; margin-top: 40px; }
      .ico4 span { display: flex; align-items: center; gap: 12px; padding: 14px 20px; border-radius: 12px; border: 1px solid rgba(143,178,255,0.22); background: rgba(11,16,36,0.75); font-size: 26px; font-weight: 600; color: var(--fg-strong); }
      .ico4 svg { color: var(--fg-muted); } .t-cai .ico4 svg { color: var(--cobalt-300); }
      .frontera { position: absolute; left: 850px; top: -20px; bottom: -20px; border-left: 2px dashed rgba(143,178,255,0.35); }
      .puente { position: absolute; left: 560px; width: 580px; display: flex; flex-direction: column; align-items: center; text-align: center; z-index: 2; }
      .puente .chip { font-size: 15px; padding: 4px 10px; background: #1b1808; }
      .p-a { top: 200px; } .p-b { top: 380px; }
      .puente b { font-size: 25px; font-weight: 600; color: var(--fg-strong); margin-top: 10px; }
      .puente em { font-style: normal; font-size: 19px; color: var(--fg-muted); margin-top: 4px; max-width: 420px; line-height: 1.3; }
      .pl { position: relative; width: 100%; height: 3px; margin-top: 16px; background: repeating-linear-gradient(90deg, var(--warn) 0 12px, transparent 12px 22px); animation: marcha 1s linear infinite; }
      .pl i { position: absolute; right: -4px; top: -9px; border-left: 18px solid var(--warn); border-top: 10px solid transparent; border-bottom: 10px solid transparent; }
      .pl.inv { animation-direction: reverse; } .pl.inv i { right: auto; left: -4px; border-left: 0; border-right: 18px solid var(--warn); }
      @keyframes marcha { to { background-position: 22px 0; } }

      /* ── Fuga de la sombra (lámina 9) ── */
      .fuga { position: relative; display: grid; grid-template-columns: 220px 1fr 210px 1fr 300px; align-items: center; height: 300px; margin-top: 28px; padding: 0 20px; border-radius: 18px; border: 1px solid rgba(245,72,74,0.28); background: linear-gradient(90deg, rgba(76,139,255,0.06) 0 50%, rgba(245,72,74,0.09) 50%); }
      .nd-p { display: flex; flex-direction: column; align-items: center; gap: 14px; } .nd-p b { font-size: 26px; color: var(--fg-strong); }
      .via { position: relative; height: 60px; } .via .camino { position: absolute; left: 0; right: 0; top: 30px; border-top: 3px dashed rgba(255,133,135,0.55); }
      .pkt { position: absolute; left: 0; top: 4px; animation: viaja 3.2s ease-in-out infinite; } .pkt .pdoc { animation: none; }
      @keyframes viaja { 0% { left: 4%; opacity: 0; } 12% { opacity: 1; } 80% { left: 92%; opacity: 1; } 100% { left: 100%; opacity: 0; } }
      .muro-e { position: relative; height: 240px; display: flex; flex-direction: column; align-items: center; justify-content: space-between; padding: 6px 0; border-left: 4px solid var(--fg-subtle); border-right: 4px solid var(--fg-subtle); background: repeating-linear-gradient(180deg, transparent 0 22px, rgba(143,178,255,0.10) 22px 24px); }
      .muro-e span { font-family: var(--font-mono); font-size: 16px; letter-spacing: 0.1em; text-transform: uppercase; color: var(--fg-muted); text-align: center; margin-top: 10px; background: #070a12; padding: 2px 8px; }
      .ojo-no { display: flex; align-items: center; gap: 8px; font-family: var(--font-mono); font-size: 16px; color: var(--danger-soft); background: #070a12; padding: 6px 10px; border: 1px solid var(--danger); border-radius: 4px; margin-bottom: 14px; }
      .nube-p { display: flex; flex-direction: column; align-items: center; gap: 4px; padding: 20px 10px; border-radius: 16px; border: 1px solid rgba(245,72,74,0.6); background: rgba(245,72,74,0.1); box-shadow: 0 0 60px -20px rgba(245,72,74,0.6); }
      .nube-p .nn { color: var(--danger-soft); } .nube-p b { font-size: 30px; color: var(--fg-strong); } .nube-p em { font-style: normal; font-family: var(--font-mono); font-size: 17px; color: var(--danger-soft); }
      .vs2 { display: flex; gap: 22px; margin-top: 26px; } .vs2 .pl-vs { flex: 1; flex-direction: column; gap: 6px; }
      .vs2 .pl-vs b { font-size: 26px; }

      /* ── Pipeline de la atención (lámina 10) ── */
      .pipe { position: relative; height: 520px; margin-top: 12px; width: 1700px; }
      .rail { position: absolute; left: 0; top: 0; }
      .est { position: absolute; top: 0; width: 520px; }
      .est.e1 { left: 23px; } .est.e2 { left: 590px; } .est.e3 { left: 1157px; }
      .est .dot { width: 92px; height: 92px; border-radius: 50%; margin: 14px auto 0; display: grid; place-items: center; color: var(--danger-soft); background: radial-gradient(circle, #2a1620, #0b1024); border: 2px solid var(--danger-soft); box-shadow: 0 0 40px -6px rgba(245,72,74,0.6); position: relative; z-index: 2; }
      .est .pk { text-align: center; margin-top: 18px; font-family: var(--font-mono); font-size: 18px; letter-spacing: 0.18em; color: var(--danger-soft); }
      .est .pt { text-align: center; font-size: 28px; font-weight: 600; letter-spacing: -0.02em; color: var(--fg-strong); margin: 6px auto 0; max-width: 440px; line-height: 1.2; min-height: 68px; }
      .mk1, .mk2, .mk3 { margin: 18px auto 0; height: 230px; border-radius: 14px; border: 1px solid rgba(143,178,255,0.18); background: rgba(11,16,36,0.75); position: relative; overflow: hidden; }
      .mk1 { display: flex; align-items: center; gap: 12px; padding: 0 18px; }
      .fuentes { display: flex; flex-direction: column; gap: 10px; } .fuentes span { font-family: var(--font-mono); font-size: 17px; padding: 6px 12px; border: 1px solid rgba(143,178,255,0.3); border-radius: 6px; color: var(--fg); }
      .mk1 .fl { color: var(--cobalt-300); font-style: normal; font-size: 26px; }
      .mini-t { flex: 1; display: flex; flex-direction: column; gap: 8px; } .mini-t div { display: grid; grid-template-columns: 1.2fr 1fr auto; gap: 8px; padding: 10px 12px; border-radius: 8px; background: #0e1428; border: 1px solid #1c2645; font-size: 17px; }
      .mini-t b { font-weight: 600; color: var(--fg-strong); } .mini-t em { font-style: normal; color: var(--danger-soft); font-family: var(--font-mono); } .mini-t u { text-decoration: none; font-family: var(--font-mono); color: var(--fg-muted); }
      .mk2 { padding: 26px 22px; display: flex; flex-direction: column; gap: 14px; }
      .fp { display: flex; align-items: center; justify-content: space-between; padding: 12px 16px; border-radius: 10px; background: #0e1428; border: 1px solid #1c2645; position: relative; height: 62px; }
      .fp b { font-size: 22px; color: var(--fg-strong); font-weight: 600; }
      .inv1 { font-size: 18px; font-weight: 500; color: #fff; background: var(--cobalt-500); padding: 8px 14px; border-radius: 8px; box-shadow: 0 0 20px var(--cobalt-glow); animation: pulsa 5s infinite; }
      .okk { position: absolute; right: 16px; font-size: 18px; color: var(--ok); font-family: var(--font-mono); opacity: 0; animation: aparece 5s infinite; }
      .inv1.b { animation-delay: 1.4s; } .okk.b { animation-delay: 1.4s; }
      @keyframes pulsa { 0%,30% { opacity: 1; } 34%,90% { opacity: 0; } 100% { opacity: 1; } } @keyframes aparece { 0%,32% { opacity: 0; } 38%,88% { opacity: 1; } 100% { opacity: 0; } }
      .cursor { position: absolute; left: 260px; top: 80px; width: 0; height: 0; border-left: 14px solid #fff; border-top: 9px solid transparent; border-bottom: 9px solid transparent; transform: rotate(-30deg); filter: drop-shadow(0 0 6px rgba(255,255,255,0.6)); animation: mueve 5s infinite; }
      @keyframes mueve { 0% { transform: translate(60px, 60px) rotate(-30deg); opacity: 0; } 12% { opacity: 1; } 28% { transform: translate(0, 0) rotate(-30deg); } 60% { transform: translate(0, 0) rotate(-30deg); } 72% { transform: translate(0, 70px) rotate(-30deg); } 100% { transform: translate(60px, 80px) rotate(-30deg); opacity: 0; } }
      .mk3 { display: flex; align-items: center; justify-content: center; }
      .muro-l { position: absolute; inset: 0; display: grid; grid-template-columns: repeat(5, 1fr); grid-auto-rows: 1fr; gap: 3px; padding: 6px; opacity: 0.55; }
      .muro-l i { background: linear-gradient(180deg, #1b2440, #121a31); border-radius: 2px; }
      .sellar { position: relative; z-index: 2; font-family: var(--font-mono); font-size: 34px; letter-spacing: 0.14em; color: var(--danger-soft); border: 4px solid var(--danger); padding: 8px 20px; transform: rotate(-6deg); background: rgba(5,7,13,0.85); animation: sello 5s infinite; }
      @keyframes sello { 0%,20% { transform: rotate(-6deg) scale(1.6); opacity: 0; } 30%,90% { transform: rotate(-6deg) scale(1); opacity: 1; } 100% { opacity: 0; } }
      .mk3 em { position: absolute; left: 0; right: 0; bottom: 12px; text-align: center; z-index: 2; font-style: normal; font-family: var(--font-mono); font-size: 16px; color: var(--fg-muted); }
      .mide { display: flex; align-items: center; gap: 22px; margin-top: 8px; font-size: 24px; color: var(--fg-strong); }
      .mide .mono { font-size: 17px; letter-spacing: 0.14em; text-transform: uppercase; color: var(--fg-muted); }
      .barra-m { width: 300px; height: 12px; border-radius: 6px; background: rgba(154,166,196,0.2); } .barra-m i { display: block; width: 60%; height: 100%; border-radius: 6px; background: var(--ok); box-shadow: 0 0 14px rgba(46,211,154,0.6); }
      .mide em { font-style: normal; font-family: var(--font-mono); font-size: 16px; color: var(--fg-subtle); }
`;
