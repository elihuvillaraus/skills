// Genera composition/index.html a partir de las láminas definidas aquí.
// Se edita ESTE archivo, nunca el HTML generado: los tiempos absolutos (láminas y fragmentos)
// se calculan desde las duraciones para que no se desalineen al mover una lámina.
//
// Lenguaje visual = el home de controlai.pro («Cámara de refracción»): el cristal como única luz,
// tarjetas de vidrio sobre tinta, la puerta con sus cinco filas de color, etiquetas en mono.
import { writeFileSync } from "node:fs";
import { chrome as chromeEsc, html as escHtml, frags as escFrags, css as escCss } from "./scenes.mjs";

const P = {
  1: { nombre: "Empresa", clase: "p1" },
  2: { nombre: "Microsoft", clase: "p2" },
  3: { nombre: "Personal", clase: "p3" },
};
const tracker = (activa) =>
  `<div class="tracker">${[1, 2, 3]
    .map((n) => `<span class="pill ${P[n].clase}${activa === n || activa === "todas" ? " on" : ""}"><b>${n}</b>${P[n].nombre}</span>`)
    .join("")}</div>`;

const chrome = (num, etiqueta, activa) => chromeEsc(num, etiqueta, activa, tracker);

const ic = (d, s = 30) => `<svg class="ic" width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">${d}</svg>`;
const I = {
  ventana: `<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18M8 4v5"/>`,
  doc: `<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h6"/>`,
  chip: `<rect x="5" y="5" width="14" height="14" rx="2"/><rect x="9" y="9" width="6" height="6"/><path d="M9 2v3M15 2v3M9 19v3M15 19v3M2 9h3M2 15h3M19 9h3M19 15h3"/>`,
  candado: `<rect x="4" y="10" width="16" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/>`,
  chat: `<path d="M21 15a2 2 0 0 1-2 2H8l-5 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>`,
  pantalla: `<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/>`,
  bot: `<rect x="4" y="8" width="16" height="12" rx="3"/><path d="M12 8V4M9 13v2M15 13v2"/>`,
  persona: `<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>`,
  ojo: `<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>`,
  invitar: `<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M19 8v6M22 11h-6"/>`,
  escudo: `<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/><path d="M9 12l2 2 4-4"/>`,
  red: `<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18"/>`,
};

const ok = `<span class="s ok">&#10003;</span>`;
const no = `<span class="s no">&#10005;</span>`;
const md = `<span class="s md">&#9680;</span>`;
const chp = (t, tipo) => `<span class="chp ${tipo}">${tipo === "ok" ? "&#10003;" : "&#10005;"} ${t}</span>`;
const meter = (n) => `<span class="meter">${[0, 1, 2].map((k) => `<i${k < n ? ' class="on"' : ""}></i>`).join("")}</span>`;

// ── Láminas ────────────────────────────────────────────────────────────────
// Regla del deck: una idea por lámina, frases cortas. El detalle vive en las notas de quien presenta.
const icoDolar = `<circle cx="12" cy="12" r="9"/><path d="M12 6.5v11M9.2 9.3c0-1.1 1.2-1.8 2.8-1.8s2.8.7 2.8 1.9-1.2 1.6-2.8 1.9-2.8.8-2.8 2 1.2 1.9 2.8 1.9 2.8-.7 2.8-1.8"/>`;
const icoReloj = `<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>`;
const L = [
  {
    id: "portada", dur: 6, etiqueta: "", num: "", path: null, acc: "cob",
    notas: "Déjala puesta mientras la sala se acomoda. No se lee en voz alta: se lee sola.",
    html: () => `
      <div class="fondo f-dormido"></div><div class="vela vela-izq"></div>
      <div class="cerrado">
        <div class="micro" data-anim>¿Y Copilot?</div>
        <h1 class="gigante" data-anim>Tu gente usa IA por <em>tres puertas</em>.</h1>
        <p class="lede" data-anim>Qué cuidamos en cada una. Y qué no.</p>
        <img class="iso" data-anim src="assets/isologo.png" alt="Control AI" style="margin-top: 64px" />
      </div>`,
  },
  {
    id: "hook", dur: 12, etiqueta: "Tres puertas", num: "01", path: "todas", acc: "cob",
    notas: "Sin producto todavía. Que reconozcan a su gente en cada puerta. Promesa: vamos una por una y sin letra chica. Si preguntan qué es «IA en la sombra»: es cuando alguien usa IA por su cuenta, con una cuenta personal, y la empresa no se entera (Shadow AI).",
    frags: [["h1"], ["h2"], ["h3"]],
    html: () => `
      <div class="cuerpo">
        <h1 class="chico" data-anim>Tu gente ya usa IA. Por <em>tres puertas</em>.</h1>
        <div class="arcos">
          <div class="arco p1" id="h1"><div class="luz"></div><div class="n">1</div><div class="t">La de la empresa</div><div class="d">Chat, apps y agentes</div></div>
          <div class="arco p2" id="h2"><div class="luz"></div><div class="n">2</div><div class="t">La de Microsoft</div><div class="d">Copilot en Teams y Office</div></div>
          <div class="arco p3" id="h3"><div class="luz"></div><div class="n">3</div><div class="t">La personal</div><div class="d">Cuentas propias en el navegador</div></div>
        </div>
      </div>`,
  },
  {
    id: "copilot", dur: 12, etiqueta: "Puerta 2 · Microsoft Copilot", num: "02", path: 2, acc: "ice",
    notas: "Empieza dándole la razón a Copilot: no venimos a pelear con Microsoft. Trabaja dentro de los permisos que cada persona ya tiene; usa modelos de OpenAI y de Anthropic (Claude) y el administrador decide quién usa cuál. El precio es de lista, con fecha (29-sep-2026): 30 USD por persona al mes, además de la licencia base de Microsoft 365.",
    frags: [["c1"], ["c2"], ["c3"], ["c4"]],
    html: () => `
      <div class="cuerpo">
        <div class="micro" data-anim>Puerta 2 · Microsoft Copilot</div>
        <h1 class="chico" data-anim>Copilot es bueno en lo suyo.</h1>
        <p class="lede" data-anim>No venimos a quitártelo.</p>
        <div class="grid3">
          <div class="vidrio tar" id="c1"><div class="icono">${ic(I.ventana, 30)}</div><div class="k">Vive donde trabajas</div><div class="v">Teams, Word, Excel y Outlook.</div></div>
          <div class="vidrio tar" id="c2"><div class="icono">${ic(I.doc, 30)}</div><div class="k">Conoce tu trabajo</div><div class="v">Correos, reuniones y archivos.</div></div>
          <div class="vidrio tar" id="c3"><div class="icono">${ic(I.chip, 30)}</div><div class="k">Varios modelos</div><div class="v">De OpenAI y de Anthropic.</div></div>
        </div>
        <div class="recibo" id="c4"><b>30 USD</b><span>por persona al mes · precio de lista de Microsoft, 29-sep-2026</span></div>
      </div>`,
  },
  {
    id: "limite", dur: 14, etiqueta: "El camino que no podemos auditar", num: "03", path: 2, acc: "warn",
    notas: "Aquí se gana la honestidad. Dilo despacio: nadie puede vigilar Copilot desde afuera, ni nosotros ni ninguna otra herramienta. Microsoft mismo pide no interceptar el tráfico de Microsoft 365. Haz la pausa. Si preguntan por qué, abre el detalle.",
    hot: [{ id: "h-porque", label: "¿Por qué no se puede?", target: "porque", region: { x: 6, y: 80, w: 34, h: 10 } }],
    fragT: (t0) => [
      { t: t0 + 0.3, ids: ["l1", "l2"] }, { t: t0 + 0.6, ids: ["l3"] }, { t: t0 + 0.9, ids: ["l4"] },
    ],
    html: () => `
      <div class="fondo f-dormido tenue"></div><div class="vela vela-full"></div>
      <div class="cuerpo">
        <div class="micro" data-anim>El camino que no podemos auditar</div>
        <h1 class="chico" data-anim style="max-width: 1500px">Copilot no se puede vigilar <em>desde afuera</em>.</h1>
        <div class="esq">
          <svg id="l2" class="hilos" viewBox="0 0 1700 360" width="1700" height="360" fill="none">
            <path class="lin" d="M330 180 H610" stroke="#4c5877" stroke-width="3"/>
            <path d="M598 168 L614 180 L598 192" stroke="#4c5877" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>
            <path class="lin-no" d="M1340 180 H1220" stroke="#f5484a" stroke-width="3" stroke-dasharray="10 9"/>
          </svg>
          <div class="nodo" id="l1" style="left:0; top:120px; width:330px"><div class="ni">${ic(I.persona, 30)}</div><div><div class="nt">Tu persona</div><div class="nd">en Teams</div></div></div>
          <div class="sello-ms" id="l3" style="left:610px; top:20px; width:610px; height:320px">
            <div class="etq">${ic(I.candado, 22)} Dentro de Microsoft</div>
            <div class="flujo"><span class="pl">Copilot</span><span class="fl">&#8596;</span><span class="pl">Modelo</span></div>
            <div class="muro"><span>${no}</span></div>
          </div>
          <div class="nodo gate" id="l4" style="left:1340px; top:120px; width:360px"><img class="mk" src="assets/mark.png" alt=""/><div><div class="nt">Control AI</div><div class="nd">no cabe aquí</div></div></div>
        </div>
        <p class="lede" style="max-width: 1100px; margin-top: 8px">Ni nosotros ni ninguna otra herramienta. Así está construido.</p>
      </div>`,
  },
  {
    id: "sinver", dur: 14, etiqueta: "Lo que ese camino no muestra", num: "04", path: 2, acc: "warn",
    notas: "No digas que Copilot es malo: di que ese camino no es nuestro y estas son sus consecuencias. 1) El registro de Microsoft guarda quién, cuándo, en qué app y con qué modelo, pero no el texto. 2) Pagas un asiento fijo; Microsoft no desglosa lo que costó cada uso. 3) Sólo entra quien tiene licencia: el resto busca otra puerta, y ahí empieza la tercera. 4) La actividad se conserva 180 días por defecto; hasta 10 años requiere Audit Premium. Fuente: Microsoft Learn (Purview) y precios de lista, 29-sep-2026.",
    frags: [["v1"], ["v2"], ["v3"], ["v4"]],
    html: () => `
      <div class="cuerpo">
        <div class="micro" data-anim>Características de ese camino</div>
        <h1 class="chico" data-anim>Lo que ese camino <em>no te muestra</em>.</h1>
        <div class="grid4">
          <div class="vidrio cd" id="v1"><div class="icono no">${ic(I.doc, 28)}</div><div class="k">Lo que se escribió</div><div class="v">Guarda quién y cuándo. No el texto.</div></div>
          <div class="vidrio cd" id="v2"><div class="icono no">${ic(icoDolar, 28)}</div><div class="k">Cuánto costó cada uso</div><div class="v">Pagas un asiento fijo, sin desglose.</div></div>
          <div class="vidrio cd" id="v3"><div class="icono no">${ic(I.persona, 28)}</div><div class="k">Quién queda fuera</div><div class="v">Solo quien tiene licencia.</div></div>
          <div class="vidrio cd" id="v4"><div class="icono no">${ic(icoReloj, 28)}</div><div class="k">Cuánto se guarda</div><div class="v">180 días por defecto.</div></div>
        </div>
      </div>`,
  },
  {
    id: "sipodemos", dur: 16, etiqueta: "Puerta 1 · La de la empresa", num: "05", path: 1, acc: "cob",
    notas: "El giro. Aquí sí hay puerta: cada fila de color es una protección. El chat, tus apps y tus agentes pasan por aquí. Identidad: quién pregunta. Datos personales: se tapan antes de salir (RFC → [RFC]). Límite: cada quien el suyo, se detiene antes de pasarse. Costo: cuánto gasta cada persona, área y agente. Evidencia: un registro por solicitud, con enlace propio; si alguien lo altera, se nota. Ejemplo con datos del inquilino ficticio Corporativo Demo.",
    frags: [["g1"], ["g2"]],
    html: () => `
      <div class="fondo f-bandas centro"></div>
      <div class="cuerpo" style="padding-top: 138px">
        <h1 class="chico" data-anim style="margin-top: 0; max-width: 1700px">Por nuestra puerta, <em>todo se ve y se cuida</em>.</h1>
        <div class="gw" id="g1">
          <svg class="hilos" viewBox="0 0 1700 480" width="1700" height="480" fill="none">
            <g stroke="#2a3558" stroke-width="2">
              <path d="M330 90 C 470 90, 470 130, 600 130"/><path d="M330 240 C 470 240, 470 195, 600 195"/><path d="M330 390 C 470 390, 470 260, 600 260"/>
              <path d="M1100 130 C 1240 130, 1240 82, 1370 82"/><path d="M1100 195 C 1240 195, 1240 186, 1370 186"/><path d="M1100 260 C 1240 260, 1240 290, 1370 290"/><path d="M1100 325 C 1240 325, 1240 394, 1370 394"/>
            </g>
            <g class="flujo" stroke="#8fb2ff" stroke-width="2.4" stroke-dasharray="6 26" stroke-linecap="round">
              <path d="M330 90 C 470 90, 470 130, 600 130"/><path d="M330 240 C 470 240, 470 195, 600 195"/><path d="M330 390 C 470 390, 470 260, 600 260"/>
              <path d="M1100 130 C 1240 130, 1240 82, 1370 82"/><path d="M1100 195 C 1240 195, 1240 186, 1370 186"/><path d="M1100 260 C 1240 260, 1240 290, 1370 290"/><path d="M1100 325 C 1240 325, 1240 394, 1370 394"/>
            </g>
          </svg>
          <div class="nodo" style="left:0; top:44px; width:330px"><div class="ni">${ic(I.chat, 28)}</div><div><div class="nt">Tu gente</div><div class="nd">chat</div></div></div>
          <div class="nodo" style="left:0; top:194px; width:330px"><div class="ni">${ic(I.pantalla, 28)}</div><div><div class="nt">Tus apps</div><div class="nd">API</div></div></div>
          <div class="nodo" style="left:0; top:344px; width:330px"><div class="ni">${ic(I.bot, 28)}</div><div><div class="nt">Agentes</div><div class="nd">de cada área</div></div></div>
          <div class="puerta-card" style="left:600px; top:0; width:500px">
            <div class="ph"><img class="mk" src="assets/mark.png" alt=""/><div><div class="nt">Control AI</div><div class="nd">la puerta</div></div></div>
            <div class="fila fi"><span>Identidad</span><b>Jurídico</b></div>
            <div class="fila fp"><span>Datos personales</span><b>RFC → [RFC]</b></div>
            <div class="fila fq"><span>Límite</span><b>400 → 399.94</b></div>
            <div class="fila fc"><span>Costo</span><b>0.062 USD</b></div>
            <div class="fila fe"><span>Evidencia</span><b>#b82d55</b></div>
          </div>
          <div class="nodo sm" style="left:1370px; top:40px; width:330px"><div><div class="nt">OpenAI</div></div></div>
          <div class="nodo sm" style="left:1370px; top:144px; width:330px"><div><div class="nt">Anthropic</div></div></div>
          <div class="nodo sm" style="left:1370px; top:248px; width:330px"><div><div class="nt">Google</div></div></div>
          <div class="nodo sm" style="left:1370px; top:352px; width:330px"><div><div class="nt">AWS · Azure</div></div></div>
        </div>
        <p class="lede" id="g2" style="margin-top: 34px">Se tapan los datos, se mide el costo y queda evidencia.</p>
      </div>`,
  },
  {
    id: "lado", dur: 18, etiqueta: "Lado a lado", num: "06", path: "todas", acc: "cob",
    notas: "Empieza por las dos filas donde gana Copilot. Es a propósito: cuando reconoces lo que no hacemos, lo que sí hacemos se vuelve creíble. Después baja por las filas donde gana Control AI. Costo: Copilot cobra asiento fijo, sin desglose de uso; nosotros mostramos costo por persona, área y agente. Registro: Copilot guarda quién, cuándo, app y modelo, sin el texto; nosotros, uno por solicitud con los datos personales ya tapados.",
    frags: [["t1", "t2"], ["t3"], ["t4", "t5"]],
    html: () => `
      <div class="cuerpo">
        <h1 class="chico" data-anim>Lado a lado.</h1>
        <div class="tabla">
          <div class="th"><span></span><span>Microsoft Copilot</span><span class="cai"><img class="mk" src="assets/mark.png" alt=""/>Control AI</span></div>
          <div class="tr" id="t1"><span class="q">Vive en Word, Excel y Outlook</span><span>${ok} Sí</span><span class="cai">${no} No</span></div>
          <div class="tr" id="t2"><span class="q">Lee tus correos y reuniones</span><span>${ok} Sí</span><span class="cai">${no} No</span></div>
          <div class="tr" id="t3"><span class="q">Se puede vigilar y frenar</span><span>${no} No</span><span class="cai">${ok} Sí</span></div>
          <div class="tr" id="t4"><span class="q">Costo por persona</span><span>${md} Asiento fijo</span><span class="cai">${ok} Sí</span></div>
          <div class="tr" id="t5"><span class="q">Registro de cada solicitud</span><span>${md} Sin el texto</span><span class="cai">${ok} Completo</span></div>
        </div>
      </div>`,
  },
  {
    id: "conviven", dur: 14, etiqueta: "No es uno o el otro", num: "07", path: "todas", acc: "cob",
    notas: "Las etiquetas importan: HOY es lo que existe. EN CONSTRUCCIÓN es lo que estamos armando. Ver Copilot en tu panel: traemos las conversaciones de Copilot con los datos personales ya tapados; es después del hecho, no en tiempo real; sólo para quienes tienen licencia y con el permiso de tu administrador. Asistente en Teams: un «Copilot corporativo» con Control AI detrás; quien lo use no necesita licencia de Copilot. No prometas fechas ni digas que el asistente de Teams ya existe.",
    frags: [["m1"], ["m2", "m3"]],
    html: () => `
      <div class="cuerpo">
        <h1 class="chico" data-anim style="max-width: 1500px">Copilot en su terreno. <em>Control AI en todo lo demás.</em></h1>
        <div class="grid3 alto">
          <div class="vidrio colu hoy" id="m1"><div class="chip chip-ok">HOY</div><div class="t">Todo lo que no es Copilot</div><div class="d">Chat, apps y agentes.</div></div>
          <div class="vidrio colu obra" id="m2"><div class="chip chip-wip">EN CONSTRUCCIÓN</div><div class="t">Ver Copilot en tu panel</div><div class="d">Después del hecho, con permiso de tu administrador.</div></div>
          <div class="vidrio colu obra" id="m3"><div class="chip chip-wip">EN CONSTRUCCIÓN</div><div class="t">Un asistente en Teams</div><div class="d">Sin licencia de Copilot.</div></div>
        </div>
      </div>`,
  },
  {
    id: "sombra", dur: 14, etiqueta: "Puerta 3 · La personal", num: "08", path: 3, acc: "peligro",
    notas: "Cuenta la escena como una historia de la oficina, no como una amenaza. Pasa porque nadie le dio una opción mejor, es más rápido que pedir permiso y no sabe qué riesgo corre. Matiz importante: no decimos que toda IA entrena; decimos que en la cuenta personal (gratis o Plus), por defecto, lo que escribes puede usarse para entrenar el modelo, salvo que la persona lo desactive. Los planes de empresa y la API, por contrato, no.",
    frags: [["s1"], ["s2"]],
    html: () => `
      <div class="cuerpo">
        <div class="micro" data-anim>Puerta 3 · La personal</div>
        <div class="dos-c">
          <div class="izq">
            <h1 data-anim style="font-size: 64px; max-width: 760px; margin-top: 20px">Alguien pegó un contrato en su ChatGPT personal. <em>Nadie se enteró.</em></h1>
            <div class="vs" id="s2">
              <div class="pl-vs malo"><span>Cuenta personal</span><b>puede entrenar el modelo</b></div>
              <div class="pl-vs bueno"><span>Plan de empresa o API</span><b>no entrena</b></div>
            </div>
          </div>
          <div class="der">
            <div class="vivo" id="s1">
              <div class="vh"><span>Corporativo Demo · ejemplo</span><span class="en"><i></i>esta semana</span></div>
              <div class="vr"><b>Jurídico</b><p>«Resume este contrato de arrendamiento»</p><em><i></i>ChatGPT · cuenta personal</em></div>
              <div class="vr"><b>Recursos Humanos</b><p>«Redacta la carta de finiquito de Ana López»</p><em><i></i>Gemini · cuenta personal</em></div>
            </div>
          </div>
        </div>
      </div>`,
  },
  {
    id: "atender", dur: 16, etiqueta: "Cómo se atiende", num: "09", path: 3, acc: "peligro",
    notas: "Tres verbos: ver, ofrecer, cerrar. VER: el inicio de sesión, el proxy y el DNS de tu red ya guardan registros; los subes a Control AI y ves qué áreas usan qué plataforma. No espiamos la red: leemos lo que ya guarda. OFRECER: invitas a esas personas al chat de la empresa en un clic; lo que escriben tiene los datos tapados y no entrena a nadie. Se usa porque es mejor, no porque se ordene. CERRAR: con la alternativa funcionando, TI cierra las cuentas personales con sus propias herramientas de red. Nosotros no bloqueamos. Y se mide: el panel dice cuántos de los invitados ya usan el chat. Si quieren ver cómo luce, abre el detalle.",
    frags: [["a1"], ["a2"], ["a3"], ["a4"]],
    hot: [{ id: "h-panel", label: "¿Cómo se ve en el panel?", target: "panel", region: { x: 6, y: 80, w: 34, h: 10 } }],
    html: () => `
      <div class="cuerpo">
        <h1 class="chico" data-anim>Ver, ofrecer, <em>cerrar</em>.</h1>
        <div class="grid3 pasos">
          <div class="vidrio paso" id="a1"><div class="icono">${ic(I.ojo, 30)}</div><div class="pk">VER</div><div class="pt">Lees los registros de tu red.</div></div>
          <div class="vidrio paso" id="a2"><div class="icono">${ic(I.invitar, 30)}</div><div class="pk">OFRECER</div><div class="pt">Invitas a tu gente al chat de la empresa.</div></div>
          <div class="vidrio paso" id="a3"><div class="icono">${ic(I.escudo, 30)}</div><div class="pk">CERRAR</div><div class="pt">Tu equipo de TI bloquea las cuentas personales.</div></div>
        </div>
        <p class="lede" id="a4" style="margin-top: 36px">Y el panel mide cuántos ya usan el chat.</p>
      </div>`,
  },
  {
    id: "limitesombra", dur: 12, etiqueta: "Lo que no vemos", num: "10", path: 3, acc: "peligro",
    notas: "Segunda dosis de honestidad, y es la que más credibilidad da con TI y Seguridad. Léela completa. Un celular con datos móviles o una laptop fuera de tu red no dejan pistas en tus registros. Si tu red no guarda registros, el panel empieza en cero y ese cero significa «no hay uso» o «todavía no lo vemos»; desde afuera no se distingue. El bloqueo depende de las herramientas de tu equipo de TI: lo nuestro es la alternativa y la medición.",
    frags: [["n1"], ["n2"], ["n3"]],
    html: () => `
      <div class="fondo f-dormido tenue"></div><div class="vela vela-full"></div>
      <div class="cuerpo">
        <div class="micro" data-anim>Sin letra chica</div>
        <h1 class="chico" data-anim>Y lo que <em>no</em> vemos.</h1>
        <div class="grid3 alto">
          <div class="vidrio nv" id="n1"><div class="icono no">${ic(I.red, 30)}</div><div class="k">Lo que sale de tu red</div><div class="v">Un celular con datos móviles no deja pistas.</div></div>
          <div class="vidrio nv" id="n2"><div class="icono no">${ic(I.ojo, 30)}</div><div class="k">Un cero que engaña</div><div class="v">Puede ser «no hay uso» o «aún no lo vemos».</div></div>
          <div class="vidrio nv" id="n3"><div class="icono no">${ic(I.escudo, 30)}</div><div class="k">Ver no es bloquear</div><div class="v">Bloquear le toca a tu equipo de TI.</div></div>
        </div>
      </div>`,
  },
  {
    id: "mapa", dur: 16, etiqueta: "Los tres caminos", num: "11", path: "todas", acc: "cob",
    notas: "La lámina que se queda en la memoria. Puerta 1: lo vemos todo y lo cuidamos (datos tapados, límites y evidencia). Puerta 2: lo vemos después, con permiso, y lo cuida Microsoft; traerlo a tu panel está en construcción. Puerta 3: vemos pistas desde tu red y no lo cuidamos directamente; ofrecemos la alternativa y medimos, y TI bloquea.",
    frags: [["r1"], ["r2"], ["r3"]],
    html: () => `
      <div class="cuerpo">
        <h1 class="chico" data-anim>Los tres caminos, <em>de un vistazo</em>.</h1>
        <div class="mapa">
          <div class="mh"><span></span><span>¿Lo vemos?</span><span>¿Lo cuidamos?</span></div>
          <div class="mr p1" id="r1"><span class="pn">1 · La de la empresa</span><span>${meter(3)}<span class="tx">Todo</span></span><span>${meter(3)}<span class="tx">Sí</span></span></div>
          <div class="mr p2" id="r2"><span class="pn">2 · La de Microsoft</span><span>${meter(1)}<span class="tx">Después del hecho <em class="wip">en construcción</em></span></span><span>${meter(0)}<span class="tx">No, lo cuida Microsoft</span></span></div>
          <div class="mr p3" id="r3"><span class="pn">3 · La personal</span><span>${meter(1)}<span class="tx">Pistas de tu red</span></span><span>${meter(0)}<span class="tx">No directamente</span></span></div>
        </div>
      </div>`,
  },
  {
    id: "cierre", dur: 10, etiqueta: "Control AI", num: "12", path: null, acc: "cob",
    notas: "Cierra con el siguiente paso y calla. No agregues una lámina de preguntas: quédate en esta.",
    html: () => `
      <div class="fondo f-bandas"></div><div class="vela vela-izq"></div>
      <div class="cerrado">
        <img class="iso" data-anim src="assets/isologo.png" alt="Control AI" style="margin-bottom: 36px" />
        <h1 class="gigante" data-anim>Ahora sabes <em>por dónde entra</em>.</h1>
        <p class="lede" data-anim>Media hora: recorremos tus tres puertas y ves la primera en vivo.</p>
      </div>`,
  },
];

const R = [
  {
    id: "porque", dur: 10, etiqueta: "Por qué no se puede", num: "detalle", path: 2, acc: "warn",
    notas: "Sólo si preguntan. No entres en técnica: es una regla de Microsoft y romperla rompe Copilot. Microsoft pide no descifrar ni ponerse en medio del tráfico de Microsoft 365, e inspeccionar esas conexiones puede cortar funciones de Copilot. Lo positivo: existe una vía oficial para consultar las conversaciones después; requiere el permiso de tu administrador y sólo cubre a quienes tienen licencia.",
    frags: [["q1"], ["q2"]],
    html: () => `
      <div class="fondo f-dormido tenue"></div><div class="vela vela-full"></div>
      <div class="cuerpo">
        <h1 class="chico" data-anim style="max-width: 1500px">Microsoft lo pide así. <em>Y romperlo rompe Copilot.</em></h1>
        <div class="grid2" style="margin-top: 48px">
          <div class="vidrio cd" id="q1"><div class="icono no">${ic(I.candado, 28)}</div><div class="k">No se debe intermediar</div><div class="v">Su tráfico no se descifra ni se intercepta.</div></div>
          <div class="vidrio cd" id="q2"><div class="icono">${ic(I.escudo, 28)}</div><div class="k">Sí hay una vía oficial</div><div class="v">Consultar las conversaciones después, con permiso del administrador.</div></div>
        </div>
      </div>`,
  },
  {
    id: "panel", dur: 10, etiqueta: "El panel de IA en la sombra", num: "detalle", path: 3, acc: "peligro",
    notas: "Datos de ejemplo del inquilino Corporativo Demo. «Confianza» dice qué tan segura es la pista, porque cada señal viene de un registro de tu red y no de una adivinanza. El botón de invitar es el paso 2.",
    frags: [["w1"]],
    html: () => `
      <div class="cuerpo">
        <h1 class="chico" data-anim>Así se ve: <em>quién, dónde y qué hacer</em>.</h1>
        <div class="vidrio panel" id="w1" style="margin-top: 44px">
          <div class="pnh"><b>Gobernanza · IA en la sombra</b><span>Corporativo Demo · ejemplo</span></div>
          <div class="pth"><span>Área</span><span>Plataforma</span><span>Eventos</span><span>Confianza</span><span></span></div>
          <div class="ptr"><span>Compras</span><span>ChatGPT, personal</span><span class="mono">142</span><span>Alta</span><span><i class="btn">Invitar al chat</i></span></div>
          <div class="ptr"><span>Comercial</span><span>Gemini, personal</span><span class="mono">87</span><span>Media</span><span><i class="btn">Invitar al chat</i></span></div>
          <div class="ptr"><span>Jurídico</span><span>ChatGPT, personal</span><span class="mono">31</span><span>Alta</span><span><i class="btn">Invitar al chat</i></span></div>
        </div>
      </div>`,
  },
];

// Las escenas ilustradas (escenas.mjs) reemplazan el contenido de las láminas que las tienen.
for (const s of [...L, ...R]) {
  if (escHtml[s.id]) { s.html = escHtml[s.id]; if (escFrags[s.id]) { s.frags = escFrags[s.id]; delete s.fragT; } }
}

// ── Tiempos ────────────────────────────────────────────────────────────────
let cur = 0;
for (const s of L) { s.start = cur; cur += s.dur; }
const TOTAL_MAIN = cur;
for (const s of R) { s.start = cur; cur += s.dur; }
const TOTAL = cur;
const all = [...L, ...R];
for (const s of all) {
  s.fragT = s.fragT
    ? s.fragT(s.start).map((f) => ({ t: +f.t.toFixed(1), ids: f.ids }))
    : (s.frags || []).map((ids, i) => ({ t: +(s.start + 0.3 + i * 0.3).toFixed(1), ids }));
}

const slidesJson = {
  slides: L.map((s) => {
    const o = { sceneId: s.id, notes: s.notas };
    if (s.fragT.length) o.fragments = s.fragT.map((f) => f.t);
    if (s.hot) o.hotspots = s.hot;
    return o;
  }),
  slideSequences: R.map((s) => ({
    id: s.id,
    label: s.etiqueta,
    slides: [{ sceneId: s.id, notes: s.notas, fragments: s.fragT.map((f) => f.t) }],
  })),
};

const css = `
      :root {
        --ink-950: #05070d; --ink-900: #070a12; --ink-850: #0b1024; --ink-800: #0e1428; --ink-750: #121a31; --ink-700: #18213b;
        --line-900: #161d33; --line-800: #212a45;
        --ice: #e8eeff; --fg-strong: #f3f6ff; --fg: #c9d2ea; --fg-muted: #9aa6c4; --fg-subtle: #6f7b99;
        --cobalt-300: #8fb2ff; --cobalt-400: #4c8bff; --cobalt-500: #1a67fe; --cobalt-glow: rgba(26,103,254,0.35);
        --band-cost: #ffa41b; --band-pii: #ff3d7f; --band-quota: #11d0f5; --band-evidence: #8577fc;
        --ok: #2ed39a; --warn: #f6c343; --danger: #f5484a; --danger-soft: #ff8587;
        --font-sans: "Geist", ui-sans-serif, system-ui, sans-serif;
        --font-mono: "Geist Mono", ui-monospace, monospace;
      }
      * { box-sizing: border-box; }
      body { margin: 0; background: var(--ink-950); font-family: var(--font-sans); color: var(--fg); -webkit-font-smoothing: antialiased; }
      .lamina { position: absolute; top: 0; left: 0; width: 1920px; height: 1080px; overflow: hidden; background: var(--ink-950); opacity: 0; visibility: hidden; pointer-events: none; --acc: var(--cobalt-300); }
      .lamina[data-acc="ice"] { --acc: #b9c8f5; }
      .lamina[data-acc="warn"] { --acc: var(--warn); }
      .lamina[data-acc="peligro"] { --acc: var(--danger-soft); }

      /* Fondos: los fotogramas del hero del sitio. El cristal es la única fuente de luz. */
      .fondo { position: absolute; inset: 0; background-repeat: no-repeat; background-size: 1920px 1080px; }
      .fondo.f-dormido { background-image: url("assets/cristal-dormido.webp"); background-position: 430px 0; }
      .fondo.f-bandas { background-image: url("assets/cristal-bandas.webp"); background-position: 470px 0; }
      .fondo.tenue { opacity: 0.2; background-position: 560px 0; }
      .fondo.centro { opacity: 0.22; background-position: 0 0; }
      .vela { position: absolute; inset: 0; }
      .vela-izq { background: linear-gradient(90deg, rgba(5,7,13,0.94) 0%, rgba(5,7,13,0.72) 38%, rgba(5,7,13,0) 68%); }
      .vela-full { background: radial-gradient(1200px 700px at 30% 40%, rgba(5,7,13,0.55), transparent 75%); }
      .cols { position: absolute; inset: 0; pointer-events: none; }
      .cols::before, .cols::after { content: ""; position: absolute; top: 0; bottom: 0; width: 1px; background: linear-gradient(180deg, transparent, rgba(143,178,255,0.14) 20%, rgba(143,178,255,0.14) 80%, transparent); }
      .cols::before { left: 70px; } .cols::after { right: 70px; }

      .cabeza { position: absolute; top: 44px; left: 110px; right: 110px; display: flex; align-items: center; gap: 16px; z-index: 3; }
      .marca { width: 34px; height: 42px; background: url("assets/mark.png") center / contain no-repeat; flex: none; }
      .wm { font-weight: 600; font-size: 26px; letter-spacing: -0.02em; color: var(--fg-strong); }
      .tracker { margin-left: auto; display: flex; gap: 12px; }
      .pill { display: inline-flex; align-items: center; gap: 10px; padding: 9px 18px; border-radius: 999px; border: 1px solid var(--line-800); color: var(--fg-subtle); font-size: 21px; font-weight: 500; }
      .pill b { font-family: var(--font-mono); font-weight: 500; opacity: 0.9; }
      .pill.on { color: var(--fg-strong); }
      .pill.p1.on { border-color: var(--cobalt-400); background: rgba(76,139,255,0.16); box-shadow: 0 0 28px rgba(76,139,255,0.25); }
      .pill.p2.on { border-color: var(--ice); background: rgba(232,238,255,0.10); box-shadow: 0 0 28px rgba(232,238,255,0.12); }
      .pill.p3.on { border-color: var(--danger-soft); background: rgba(245,72,74,0.16); box-shadow: 0 0 28px rgba(245,72,74,0.22); }

      .cuerpo { position: absolute; inset: 0; padding: 160px 110px 110px; display: flex; flex-direction: column; z-index: 2; }
      .cerrado { position: absolute; inset: 0; display: flex; flex-direction: column; justify-content: center; padding: 0 110px; z-index: 2; }
      .pie { position: absolute; left: 110px; right: 110px; bottom: 40px; display: flex; gap: 20px; align-items: baseline; font-family: var(--font-mono); font-size: 20px; color: var(--fg-subtle); border-top: 1px solid var(--line-800); padding-top: 16px; z-index: 3; }
      .pie span:first-child { color: var(--fg-muted); }

      .micro { font-family: var(--font-mono); font-size: 19px; letter-spacing: 0.14em; text-transform: uppercase; color: var(--acc); }
      /* Anchos en px, nunca en ch: un ch se resuelve contra el font-size del propio elemento. */
      h1 { font-weight: 600; font-size: 72px; line-height: 1.02; letter-spacing: -0.04em; margin: 22px 0 0; max-width: 1560px; color: var(--fg-strong); }
      h1.chico { font-size: 60px; letter-spacing: -0.035em; }
      h1.gigante { font-size: 92px; line-height: 1; max-width: 980px; margin-top: 26px; }
      h1 em { font-style: normal; color: var(--acc); }
      .lede { font-size: 30px; line-height: 1.4; margin: 22px 0 0; color: var(--fg-muted); max-width: 1000px; }
      .lede b, .d b, .v b, .cu b { color: var(--fg-strong); font-weight: 600; }
      .mono { font-family: var(--font-mono); }
      .iso { height: 78px; width: auto; align-self: flex-start; }
      .fuente { margin-top: auto; font-family: var(--font-mono); font-size: 19px; color: var(--fg-subtle); }
      .ic { display: block; }

      /* Vidrio: la tarjeta base, igual que las del home. */
      .vidrio { position: relative; border-radius: 18px; border: 1px solid rgba(143,178,255,0.16);
        background: linear-gradient(180deg, rgba(20,29,54,0.78), rgba(11,16,36,0.78));
        box-shadow: inset 0 1px 0 rgba(255,255,255,0.06), 0 40px 90px -40px rgba(0,0,0,0.8); }
      .grid3 { display: grid; grid-template-columns: repeat(3, 1fr); gap: 26px; margin-top: 40px; }
      .grid3.alto { margin-top: 46px; }
      .grid2 { display: grid; grid-template-columns: repeat(2, 1fr); gap: 24px; margin-top: 34px; }
      .grid2.una { grid-template-columns: 1fr; max-width: 1400px; }

      /* Arcos (lámina 01) */
      .arcos { display: grid; grid-template-columns: repeat(3, 1fr); gap: 30px; margin-top: 44px; }
      .arco { position: relative; overflow: hidden; border: 1px solid rgba(143,178,255,0.18); border-radius: 220px 220px 18px 18px; padding: 120px 34px 36px; min-height: 440px;
        background: linear-gradient(180deg, rgba(14,20,40,0.6), rgba(11,16,36,0.9)); box-shadow: inset 0 1px 0 rgba(255,255,255,0.06); }
      .arco .luz { position: absolute; left: 50%; top: -120px; width: 420px; height: 420px; margin-left: -210px; border-radius: 50%; filter: blur(50px); opacity: 0.55; }
      .arco.p1 .luz { background: radial-gradient(closest-side, rgba(76,139,255,0.9), transparent); } .arco.p1 { border-color: rgba(76,139,255,0.5); }
      .arco.p2 .luz { background: radial-gradient(closest-side, rgba(232,238,255,0.7), transparent); } .arco.p2 { border-color: rgba(232,238,255,0.4); }
      .arco.p3 .luz { background: radial-gradient(closest-side, rgba(245,72,74,0.8), transparent); } .arco.p3 { border-color: rgba(245,72,74,0.5); }
      .arco .n { position: absolute; left: 50%; top: 34px; transform: translateX(-50%); font-family: var(--font-mono); font-size: 64px; font-weight: 500; color: var(--fg-strong); }
      .arco .t { position: relative; font-size: 40px; font-weight: 600; color: var(--fg-strong); letter-spacing: -0.03em; text-align: center; }
      .arco .d { position: relative; font-size: 27px; line-height: 1.4; color: var(--fg); margin-top: 14px; text-align: center; }
      .arco .d b { color: var(--fg-strong); }

      /* Tarjetas de contenido */
      .tar { padding: 32px 34px 36px; }
      .icono { width: 64px; height: 64px; border-radius: 14px; display: grid; place-items: center; color: var(--cobalt-300); background: rgba(76,139,255,0.12); border: 1px solid rgba(76,139,255,0.3); }
      .icono.no { color: var(--danger-soft); background: rgba(245,72,74,0.12); border-color: rgba(245,72,74,0.35); }
      .tar .k, .nv .k { font-size: 34px; font-weight: 600; color: var(--fg-strong); letter-spacing: -0.03em; margin-top: 22px; }
      .tar .v, .nv .v { font-size: 28px; line-height: 1.42; color: var(--fg); margin-top: 12px; }
      .nv { padding: 34px 36px 40px; min-height: 380px; }
      .recibo { margin-top: 30px; display: flex; align-items: baseline; gap: 22px; flex-wrap: wrap; font-size: 27px; color: var(--fg); padding: 20px 28px; border: 1px dashed rgba(143,178,255,0.3); border-radius: 12px; align-self: flex-start; }
      .recibo .mono { font-size: 19px; letter-spacing: 0.14em; text-transform: uppercase; color: var(--fg-muted); }
      .recibo b { font-size: 46px; color: var(--fg-strong); letter-spacing: -0.03em; font-family: var(--font-mono); font-weight: 500; }

      /* Esquemas con nodos e hilos (láminas 03 y 05) */
      .esq, .gw { position: relative; margin-top: 38px; }
      .esq { height: 420px; width: 1700px; } .gw { height: 480px; width: 1700px; margin-top: 44px; }
      .hilos { position: absolute; left: 0; top: 0; overflow: visible; }
      .flujo path { animation: fluye 2.4s linear infinite; }
      @keyframes fluye { to { stroke-dashoffset: -64; } }
      .lin-no { animation: fluye-no 1.6s linear infinite; } @keyframes fluye-no { to { stroke-dashoffset: -38; } }
      .nodo { position: absolute; display: flex; align-items: center; gap: 18px; padding: 20px 24px; border-radius: 14px; border: 1px solid rgba(143,178,255,0.16); background: linear-gradient(180deg, rgba(20,29,54,0.85), rgba(11,16,36,0.85)); box-shadow: inset 0 1px 0 rgba(255,255,255,0.05); }
      .nodo .ni { color: var(--fg-muted); flex: none; }
      .nodo .nt { font-size: 30px; font-weight: 600; color: var(--fg-strong); letter-spacing: -0.02em; }
      .nodo .nd { font-family: var(--font-mono); font-size: 19px; color: var(--fg-muted); margin-top: 3px; }
      .nodo.sm { padding: 16px 24px; }
      .nodo.gate { border: 2px dashed var(--danger); background: rgba(245,72,74,0.06); opacity: 0.95; }
      .mk { width: 34px; height: 42px; object-fit: contain; flex: none; }
      .sello-ms { position: absolute; border: 2px solid var(--warn); border-radius: 18px; padding: 28px 34px;
        background: repeating-linear-gradient(135deg, rgba(246,195,67,0.05) 0 14px, rgba(246,195,67,0.0) 14px 28px), rgba(14,20,40,0.85); box-shadow: 0 0 80px -20px rgba(246,195,67,0.35); }
      .sello-ms .etq { display: flex; align-items: center; gap: 10px; font-family: var(--font-mono); font-size: 21px; letter-spacing: 0.12em; text-transform: uppercase; color: var(--warn); }
      .sello-ms .flujo { display: flex; align-items: center; justify-content: center; gap: 22px; margin-top: 40px; }
      .sello-ms .pl { padding: 14px 28px; border-radius: 12px; border: 1px solid rgba(246,195,67,0.5); background: rgba(246,195,67,0.1); font-size: 40px; font-weight: 600; color: var(--fg-strong); letter-spacing: -0.02em; }
      .sello-ms .fl { font-size: 40px; color: var(--warn); }
      .sello-ms .mods { text-align: center; margin-top: 16px; font-family: var(--font-mono); font-size: 20px; color: var(--fg-muted); }
      .sello-ms .nota { margin-top: 34px; font-size: 26px; line-height: 1.4; color: var(--fg); }
      .sello-ms .muro { position: absolute; right: -19px; top: 50%; margin-top: -19px; }
      .sello-ms .muro .s { margin: 0; width: 38px; height: 38px; background: var(--ink-950); font-size: 22px; }

      .puerta-card { position: absolute; border-radius: 18px; padding: 22px 22px 18px; border: 1px solid rgba(76,139,255,0.5);
        background: linear-gradient(180deg, rgba(18,26,54,0.95), rgba(9,13,30,0.95)); box-shadow: 0 0 120px -10px rgba(26,103,254,0.45), inset 0 1px 0 rgba(255,255,255,0.08); }
      .puerta-card .ph { display: flex; align-items: center; gap: 16px; padding: 0 4px 14px; }
      .puerta-card .ph .nt { font-size: 30px; font-weight: 600; color: var(--fg-strong); } .puerta-card .ph .nd { font-family: var(--font-mono); font-size: 18px; color: var(--fg-muted); }
      .fila { display: flex; justify-content: space-between; align-items: center; gap: 14px; height: 56px; padding: 0 20px; margin-top: 8px; border-radius: 10px; border: 1px solid; font-size: 24px; color: var(--fg-strong); }
      .fila b { font-family: var(--font-mono); font-weight: 500; font-size: 21px; }
      .fila.fi { border-color: rgba(76,139,255,0.7); background: rgba(76,139,255,0.10); } .fila.fi b { color: var(--cobalt-300); }
      .fila.fp { border-color: rgba(255,61,127,0.7); background: rgba(255,61,127,0.10); } .fila.fp b { color: var(--band-pii); }
      .fila.fq { border-color: rgba(17,208,245,0.7); background: rgba(17,208,245,0.09); } .fila.fq b { color: var(--band-quota); }
      .fila.fc { border-color: rgba(255,164,27,0.7); background: rgba(255,164,27,0.09); } .fila.fc b { color: var(--band-cost); }
      .fila.fe { border-color: rgba(133,119,252,0.8); background: rgba(133,119,252,0.11); } .fila.fe b { color: #a99fff; }
      .leyenda { display: grid; grid-template-columns: repeat(4, 1fr); gap: 26px; margin-top: 40px; }
      .lg { display: grid; grid-template-columns: 8px 1fr; column-gap: 16px; }
      .lg i { grid-row: 1 / 3; border-radius: 4px; }
      .lg b { font-size: 28px; font-weight: 600; letter-spacing: -0.02em; } .lg span { font-size: 22px; line-height: 1.35; color: var(--fg); margin-top: 4px; }
      .lg.fc i { background: var(--band-cost); } .lg.fc b { color: var(--band-cost); }
      .lg.fp i { background: var(--band-pii); } .lg.fp b { color: var(--band-pii); }
      .lg.fq i { background: var(--band-quota); } .lg.fq b { color: var(--band-quota); }
      .lg.fe i { background: var(--band-evidence); } .lg.fe b { color: #a99fff; }

      /* Cuatro tarjetas de "sin ver" */
      .cd { padding: 26px 32px 28px; }
      .cd .kick { font-family: var(--font-mono); font-size: 19px; letter-spacing: 0.14em; text-transform: uppercase; color: var(--acc); }
      .cd .k { font-size: 36px; font-weight: 600; color: var(--fg-strong); letter-spacing: -0.03em; margin-top: 8px; }
      .cd .v { font-size: 26px; line-height: 1.4; color: var(--fg); margin-top: 10px; }
      .chips { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 18px; }
      .chp { font-family: var(--font-mono); font-size: 20px; padding: 8px 14px; border-radius: 8px; border: 1px solid; }
      .chp.ok { color: var(--ok); border-color: rgba(46,211,154,0.5); background: rgba(46,211,154,0.09); }
      .chp.no { color: var(--danger-soft); border-color: rgba(245,72,74,0.6); background: rgba(245,72,74,0.12); }
      .gente { display: flex; align-items: center; gap: 10px; margin-top: 20px; }
      .gente .g { width: 26px; height: 26px; border-radius: 50%; background: rgba(154,166,196,0.22); border: 1px solid rgba(154,166,196,0.3); }
      .gente .g.on { background: var(--cobalt-400); border-color: var(--cobalt-300); box-shadow: 0 0 14px rgba(76,139,255,0.6); }
      .gente em { font-style: normal; font-family: var(--font-mono); font-size: 17px; color: var(--fg-subtle); margin-left: 8px; }
      .escala { margin-top: 20px; }
      .escala .barra { height: 16px; border-radius: 8px; background: repeating-linear-gradient(90deg, rgba(154,166,196,0.28) 0 6px, transparent 6px 12px); border: 1px solid rgba(154,166,196,0.28); overflow: hidden; }
      .escala .d180 { display: block; height: 100%; width: 4.9%; background: var(--warn); box-shadow: 0 0 14px rgba(246,195,67,0.7); }
      .escala .ejes { display: flex; justify-content: space-between; margin-top: 8px; font-family: var(--font-mono); font-size: 18px; color: var(--fg-muted); }

      /* Tabla lado a lado */
      .tabla { margin-top: 26px; border: 1px solid rgba(143,178,255,0.18); border-radius: 18px; background: linear-gradient(180deg, rgba(20,29,54,0.7), rgba(11,16,36,0.75)); overflow: hidden; box-shadow: 0 40px 90px -40px rgba(0,0,0,0.8); }
      .th, .tr { display: grid; grid-template-columns: 560px 1fr 1fr; align-items: center; gap: 24px; padding: 0 0 0 30px; }
      .th { height: 66px; background: rgba(18,26,49,0.9); font-family: var(--font-mono); font-size: 21px; letter-spacing: 0.1em; text-transform: uppercase; color: var(--fg-muted); }
      .th .cai { display: flex; align-items: center; gap: 12px; color: var(--cobalt-300); padding-right: 30px; }
      .th .cai .mk { width: 24px; height: 30px; }
      .tr { min-height: 82px; border-top: 1px solid var(--line-900); font-size: 26px; line-height: 1.3; color: var(--fg); padding-top: 8px; padding-bottom: 8px; }
      .tr .q { color: var(--fg-strong); font-weight: 600; font-size: 28px; }
      .cai { background: linear-gradient(90deg, rgba(26,103,254,0.16), rgba(26,103,254,0.06)); box-shadow: inset 2px 0 0 rgba(76,139,255,0.55); }
      .tr .cai { margin: -8px 0; padding: 14px 30px 14px 22px; height: calc(100% + 16px); display: flex; align-items: center; }
      .th .cai { margin: 0; height: 100%; padding-left: 22px; }
      .s { display: inline-flex; align-items: center; justify-content: center; width: 34px; height: 34px; border-radius: 50%; margin-right: 12px; font-size: 20px; font-weight: 700; flex: none; }
      .s.ok { background: rgba(46,211,154,0.18); color: var(--ok); border: 2px solid var(--ok); }
      .s.no { background: rgba(245,72,74,0.16); color: var(--danger-soft); border: 2px solid var(--danger); }
      .s.md { background: rgba(246,195,67,0.14); color: var(--warn); border: 2px solid var(--warn); }
      .tr > span:nth-child(2) { display: flex; align-items: center; }

      /* Conviven */
      .colu { padding: 30px 32px 34px; }
      .colu.hoy { border-color: rgba(46,211,154,0.55); background: linear-gradient(180deg, rgba(46,211,154,0.10), rgba(11,16,36,0.85)); box-shadow: 0 0 90px -30px rgba(46,211,154,0.4), inset 0 1px 0 rgba(255,255,255,0.06); }
      .colu.obra { border-style: dashed; border-color: rgba(246,195,67,0.5); }
      .colu .t { font-size: 36px; font-weight: 600; letter-spacing: -0.03em; color: var(--fg-strong); margin-top: 18px; line-height: 1.15; }
      .colu .d { font-size: 26px; line-height: 1.42; color: var(--fg); margin-top: 14px; }
      .chip { display: inline-block; font-family: var(--font-mono); font-size: 20px; letter-spacing: 0.14em; padding: 8px 16px; border-radius: 6px; font-weight: 500; }
      .chip-ok { background: rgba(46,211,154,0.18); color: var(--ok); border: 1px solid var(--ok); }
      .chip-wip { background: rgba(246,195,67,0.12); color: var(--warn); border: 1px solid var(--warn); }
      .mini { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin-top: 22px; }
      .mp { font-family: var(--font-mono); font-size: 19px; padding: 8px 14px; border-radius: 8px; border: 1px solid rgba(143,178,255,0.25); background: rgba(143,178,255,0.06); color: var(--fg); }
      .mp.c { border-color: rgba(76,139,255,0.7); background: rgba(76,139,255,0.15); color: var(--fg-strong); }
      .mp.no { border-color: rgba(245,72,74,0.6); background: rgba(245,72,74,0.1); color: var(--danger-soft); text-decoration: line-through; }
      .mf { color: var(--fg-muted); font-size: 24px; } .mf.disc { color: var(--warn); letter-spacing: -0.1em; }

      /* Sombra */
      .dos-c { display: grid; grid-template-columns: 820px 1fr; gap: 56px; align-items: start; flex: 1; }
      .porque { margin-top: 34px; border-left: 4px solid var(--danger-soft); padding: 4px 0 4px 26px; }
      .porque .k { font-family: var(--font-mono); font-size: 21px; letter-spacing: 0.12em; text-transform: uppercase; color: var(--danger-soft); }
      .porque ul { margin: 10px 0 0; padding: 0; list-style: none; }
      .porque li { font-size: 31px; line-height: 1.3; color: var(--fg-strong); padding: 8px 0; }
      .vivo { border-radius: 18px; border: 1px solid rgba(245,72,74,0.35); background: linear-gradient(180deg, rgba(30,16,30,0.75), rgba(11,16,36,0.85)); overflow: hidden; margin-top: 8px; box-shadow: 0 40px 90px -40px rgba(245,72,74,0.35); }
      .vh { display: flex; justify-content: space-between; align-items: center; padding: 16px 24px; border-bottom: 1px solid var(--line-800); font-size: 21px; color: var(--fg-strong); }
      .vh .en { font-family: var(--font-mono); font-size: 18px; color: var(--fg-muted); display: inline-flex; align-items: center; gap: 8px; }
      .vh .en i { width: 9px; height: 9px; border-radius: 50%; background: var(--ok); box-shadow: 0 0 10px var(--ok); }
      .vr { padding: 16px 24px; border-bottom: 1px solid var(--line-900); }
      .vr b { display: block; font-size: 22px; color: var(--fg-strong); }
      .vr p { margin: 6px 0 8px; font-size: 24px; line-height: 1.35; color: var(--fg); }
      .vr em { font-style: normal; font-family: var(--font-mono); font-size: 18px; color: var(--danger-soft); display: inline-flex; align-items: center; gap: 8px; }
      .vr em i { width: 9px; height: 9px; border-radius: 50%; background: var(--band-pii); }
      .vs { display: grid; grid-template-columns: 1fr 1fr; gap: 18px; margin-top: 22px; }
      .ent { padding: 20px 24px 24px; }
      .ent .cab { display: flex; flex-direction: column; align-items: flex-start; gap: 6px; font-family: var(--font-mono); font-size: 17px; letter-spacing: 0.1em; text-transform: uppercase; color: var(--fg-strong); }
      .ent .cab span { font-size: 16px; color: var(--fg-muted); letter-spacing: 0.04em; text-transform: none; }
      .ent .cu { font-size: 25px; line-height: 1.4; color: var(--fg); margin-top: 10px; }
      .ent.malo { border-color: rgba(245,72,74,0.5); } .ent.bueno { border-color: rgba(46,211,154,0.5); }

      /* Pasos */
      .pasos { position: relative; display: grid; grid-template-columns: repeat(3, 1fr); gap: 26px; margin-top: 40px; }
      .paso { padding: 30px 30px 26px; }
      .paso .pic { color: var(--acc); }
      .paso .pk { font-family: var(--font-mono); font-size: 21px; letter-spacing: 0.16em; color: var(--acc); margin-top: 14px; }
      .paso .pt { font-size: 34px; font-weight: 600; letter-spacing: -0.03em; color: var(--fg-strong); margin-top: 6px; line-height: 1.15; }
      .paso .pd { font-size: 25px; line-height: 1.4; color: var(--fg); margin-top: 12px; }
      .paso .pn { font-size: 22px; line-height: 1.35; color: var(--fg-muted); margin-top: 16px; padding-top: 14px; border-top: 1px solid var(--line-800); }
      .btn { display: inline-block; font-style: normal; font-size: 22px; font-weight: 500; color: #fff; background: var(--cobalt-500); padding: 12px 22px; border-radius: 10px; box-shadow: 0 0 28px var(--cobalt-glow); }

      /* Mapa */
      .mapa { margin-top: 30px; }
      .mh, .mr { display: grid; grid-template-columns: 390px 1fr 1fr 1.1fr; gap: 26px; align-items: center; }
      .mh { padding: 0 32px 14px; font-family: var(--font-mono); font-size: 21px; letter-spacing: 0.1em; text-transform: uppercase; color: var(--fg-muted); }
      .mr { border: 1px solid rgba(143,178,255,0.16); border-left-width: 6px; border-radius: 16px; padding: 30px 32px; margin-bottom: 18px; font-size: 27px; line-height: 1.32; color: var(--fg); background: linear-gradient(180deg, rgba(20,29,54,0.75), rgba(11,16,36,0.78)); box-shadow: inset 0 1px 0 rgba(255,255,255,0.05); }
      .mr.p1 { border-left-color: var(--cobalt-400); box-shadow: 0 0 70px -30px rgba(76,139,255,0.5), inset 0 1px 0 rgba(255,255,255,0.05); }
      .mr.p2 { border-left-color: var(--ice); } .mr.p3 { border-left-color: var(--danger-soft); }
      .mr .pn { font-size: 32px; font-weight: 600; color: var(--fg-strong); letter-spacing: -0.03em; line-height: 1.15; display: block; }
      .mr .pn small { display: block; font-family: var(--font-mono); font-weight: 400; font-size: 19px; letter-spacing: 0.06em; color: var(--fg-muted); margin-top: 6px; }
      .mr > span { display: flex; flex-direction: column; align-items: flex-start; gap: 12px; }
      .mr > .pn { display: block; }
      .tx { display: block; }
      .qh { color: var(--fg-strong); }
      .meter { display: inline-flex; gap: 6px; }
      .meter i { width: 46px; height: 10px; border-radius: 5px; background: rgba(154,166,196,0.2); }
      .meter i.on { background: var(--ok); box-shadow: 0 0 12px rgba(46,211,154,0.6); }
      .mr.p2 .meter i.on, .mr.p3 .meter i.on { background: var(--warn); box-shadow: 0 0 12px rgba(246,195,67,0.55); }
      .wip { font-style: normal; font-family: var(--font-mono); font-size: 16px; letter-spacing: 0.1em; text-transform: uppercase; color: var(--warn); border: 1px solid var(--warn); border-radius: 5px; padding: 3px 8px; display: table; margin: 10px 0 0 0; }

      /* Panel de ejemplo (rama) */
      .panel { padding: 0 0 12px; overflow: hidden; }
      .pnh { display: flex; justify-content: space-between; align-items: center; padding: 18px 28px; background: rgba(18,26,49,0.9); border-bottom: 1px solid var(--line-800); }
      .pnh b { font-family: var(--font-mono); font-size: 21px; letter-spacing: 0.1em; text-transform: uppercase; color: var(--fg-strong); font-weight: 500; }
      .pnh span { font-family: var(--font-mono); font-size: 19px; color: var(--fg-muted); }
      .pth, .ptr { display: grid; grid-template-columns: 240px 1fr 220px 200px 240px; gap: 20px; align-items: center; padding: 0 28px; }
      .pth { padding-top: 16px; padding-bottom: 14px; font-family: var(--font-mono); font-size: 19px; letter-spacing: 0.1em; text-transform: uppercase; color: var(--fg-muted); border-bottom: 1px solid var(--line-800); }
      .ptr { padding-top: 22px; padding-bottom: 22px; border-bottom: 1px solid var(--line-900); font-size: 27px; color: var(--fg); }
      .ptr:last-child { border-bottom: 0; }

      /* ── Versión simplificada: menos texto, más aire, jerarquía clara ── */
      .arcos { margin-top: 60px; gap: 28px; }
      .arco { min-height: 340px; padding: 112px 30px 34px; }
      .arco .n { font-size: 52px; top: 30px; }
      .arco .t { font-size: 34px; }
      .arco .d { font-size: 24px; color: var(--fg-muted); }
      .grid3 { margin-top: 44px; gap: 24px; }
      .grid3.alto { margin-top: 56px; }
      .tar { padding: 28px 30px 32px; }
      .tar .k { font-size: 30px; margin-top: 20px; }
      .tar .v { font-size: 24px; color: var(--fg-muted); margin-top: 8px; }
      .grid4 { display: grid; grid-template-columns: repeat(4, 1fr); gap: 22px; margin-top: 52px; }
      .cd { padding: 26px 28px 32px; }
      .cd .icono { width: 56px; height: 56px; }
      .cd .k { font-size: 28px; margin-top: 22px; line-height: 1.15; }
      .cd .v { font-size: 24px; color: var(--fg-muted); margin-top: 10px; line-height: 1.4; }
      .recibo { margin-top: 36px; padding: 16px 26px; }
      .recibo b { font-size: 38px; }
      .recibo span { font-size: 22px; color: var(--fg-muted); }
      .nv { min-height: 0; padding: 28px 30px 34px; }
      .nv .k { font-size: 30px; margin-top: 20px; }
      .nv .v { font-size: 24px; color: var(--fg-muted); margin-top: 8px; }
      .colu { padding: 28px 30px 34px; }
      .colu .t { font-size: 32px; margin-top: 22px; }
      .colu .d { font-size: 24px; color: var(--fg-muted); margin-top: 10px; }
      .esq { height: 360px; margin-top: 30px; }
      .sello-ms .flujo { margin-top: 44px; }
      .sello-ms .pl { font-size: 36px; }
      .paso { padding: 28px 30px 34px; }
      .paso .pk { font-size: 18px; margin-top: 22px; }
      .paso .pt { font-size: 30px; margin-top: 8px; line-height: 1.2; }
      .vs { display: flex; flex-direction: column; gap: 14px; margin-top: 38px; }
      .pl-vs { display: flex; align-items: baseline; gap: 18px; padding: 16px 22px; border-radius: 12px; border: 1px solid; }
      .pl-vs span { font-family: var(--font-mono); font-size: 17px; letter-spacing: 0.08em; text-transform: uppercase; color: var(--fg-muted); min-width: 230px; }
      .pl-vs b { font-size: 28px; font-weight: 600; }
      .pl-vs.malo { border-color: rgba(245,72,74,0.5); background: rgba(245,72,74,0.08); } .pl-vs.malo b { color: var(--danger-soft); }
      .pl-vs.bueno { border-color: rgba(46,211,154,0.5); background: rgba(46,211,154,0.07); } .pl-vs.bueno b { color: var(--ok); }
      .dos-c { grid-template-columns: 800px 1fr; }
      .vr p { font-size: 26px; }
      .tr { min-height: 92px; font-size: 26px; }
      .mh, .mr { grid-template-columns: 480px 1fr 1fr; }
      .mr { padding: 36px 34px; font-size: 28px; }
      .mr .pn { font-size: 32px; }
      .mr > span { flex-direction: column; gap: 14px; }
      .pth, .ptr { grid-template-columns: 240px 1fr 160px 180px 240px; }

      /* El bloque de contenido se centra en el espacio que deja el título. */
      .cuerpo > h1 + * { margin-top: auto !important; }
      .cuerpo > h1 + .lede { margin-top: 22px !important; }
      .cuerpo > h1 + .lede + * { margin-top: auto !important; }
      .cuerpo::after { content: ""; margin-top: auto; }

      [data-frag] { opacity: 0; }
`;

const laminaHtml = (s) => {
  let body = s.html();
  for (const id of s.fragT.flatMap((f) => f.ids)) {
    body = body.replace(new RegExp(`id="${id}"`), `id="${id}" data-frag`);
  }
  const conCromo = s.num === "" || s.id === "cierre" ? "" : chrome(s.num, s.etiqueta, s.path);
  const esCierre = s.id === "cierre";
  return `
    <div id="slide-${s.id}" data-composition-id="${s.id}" data-start="${s.start}" data-duration="${s.dur}" data-label="${(s.etiqueta || "Portada").replace(/"/g, "&quot;")}"
      data-width="1920" data-height="1080" class="lamina" data-acc="${s.acc}">
      <section id="clip-${s.id}" class="clip" data-start="${s.start}" data-duration="${s.dur}" data-track-index="${all.indexOf(s) + 1}">
        ${conCromo}${body}${esCierre ? `<div class="cabeza" style="z-index:3">${tracker("todas")}</div>` : ""}
      </section>
    </div>`;
};

const html = `<!doctype html>
<html lang="es">
  <head>
    <meta charset="utf-8" />
    <title>Control AI · Tres puertas</title>
    <link rel="preconnect" href="https://fonts.googleapis.com" />
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
    <link href="https://fonts.googleapis.com/css2?family=Geist:wght@400;500;600;700&family=Geist+Mono:wght@400;500&display=swap" rel="stylesheet" />
    <script src="https://cdn.jsdelivr.net/npm/gsap@3/dist/gsap.min.js"></script>
    <style>${css}${escCss}    </style>
  </head>
  <body>
    <script type="application/hyperframes-slideshow+json">
${JSON.stringify(slidesJson, null, 2)}
    </script>

    <div id="slide-root" data-composition-id="root" data-start="0" data-duration="${TOTAL}" data-label="Deck"
      data-width="1920" data-height="1080" style="position: absolute; inset: 0; pointer-events: none">
      <span id="deck-clock" class="clip" data-start="0" data-duration="${TOTAL}" data-track-index="0"
        style="position: absolute; top: 0; left: 0; width: 1px; height: 1px; opacity: 0"></span>
    </div>
${all.map(laminaHtml).join("\n")}

    <script>
      (function () {
        var TOTAL = ${TOTAL}, FPS = 30;
        var LAMINAS = ${JSON.stringify(all.map((s) => ({ id: s.id, el: `slide-${s.id}`, start: s.start, duration: s.dur })))};
        var FRAGMENTOS = ${JSON.stringify(all.flatMap((s) => s.fragT))};

        window.__timelines = window.__timelines || {};
        var raiz = gsap.timeline({ paused: true });
        raiz.to("#deck-clock", { duration: TOTAL, opacity: 0 });
        window.__timelines["root"] = raiz;

        var estado = {}, ultima = null;
        for (var k = 0; k < FRAGMENTOS.length; k++) estado[k] = false;

        function entrada(el) {
          var n = el.querySelectorAll("[data-anim]");
          if (!n.length) return;
          gsap.from(n, { opacity: 0, y: 30, duration: 0.45, stagger: 0.08, ease: "power3.out", overwrite: true });
        }
        function revelar(ids) {
          for (var i = 0; i < ids.length; i++) {
            var el = document.getElementById(ids[i]);
            if (!el) continue;
            gsap.fromTo(el, { opacity: 0, y: 18 },
              { opacity: 1, y: 0, duration: 0.38, ease: "power3.out", overwrite: true, delay: i * 0.06 });
          }
        }
        function reiniciar(lam) {
          for (var k = 0; k < FRAGMENTOS.length; k++) {
            var f = FRAGMENTOS[k];
            if (f.t < lam.start || f.t >= lam.start + lam.duration) continue;
            estado[k] = false;
            for (var i = 0; i < f.ids.length; i++) {
              var el = document.getElementById(f.ids[i]);
              if (el) gsap.set(el, { opacity: 0, clearProps: "transform" });
            }
          }
        }
        function actualizar(t) {
          for (var i = 0; i < LAMINAS.length; i++) {
            var lam = LAMINAS[i], el = document.getElementById(lam.el);
            if (!el) continue;
            var activa = t >= lam.start && t < lam.start + lam.duration;
            el.style.opacity = activa ? "1" : "0";
            el.style.visibility = activa ? "visible" : "hidden";
            el.style.pointerEvents = activa ? "auto" : "none";
            if (activa && ultima !== lam.id) { ultima = lam.id; reiniciar(lam); entrada(el); }
          }
          for (var k = 0; k < FRAGMENTOS.length; k++) {
            if (!estado[k] && t >= FRAGMENTOS[k].t) { estado[k] = true; revelar(FRAGMENTOS[k].ids); }
          }
        }

        window.__hfSetTime = actualizar;
        actualizar(0);
        raiz.eventCallback("onUpdate", function () { actualizar(raiz.time()); });

        function publicar() {
          parent.postMessage(
            { source: "hf-preview", type: "timeline", durationInFrames: TOTAL * FPS,
              scenes: LAMINAS.map(function (l) { return { id: l.id, start: l.start, duration: l.duration }; }) },
            "*"
          );
        }
        if (document.readyState === "complete") setTimeout(publicar, 300);
        else window.addEventListener("load", function () { setTimeout(publicar, 300); });
      })();
    </script>
  </body>
</html>
`;

writeFileSync(new URL("./composition/index.html", import.meta.url), html);
console.log(`ok · ${L.length} láminas + ${R.length} ramas · ${TOTAL}s (principal ${TOTAL_MAIN}s)`);
