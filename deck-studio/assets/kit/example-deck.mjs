// Deck mínimo de ejemplo: copia este archivo, cambia los tokens por los de la marca y las láminas por las tuyas.
// Corre:  node ../../scripts/assemble.mjs example-deck.mjs   y luego   python3 ../../scripts/deck_qa.py viewer.html
export default {
  title: "Ejemplo de deck",
  lang: "es",
  // fonts: "https://fonts.googleapis.com/css2?family=Geist:wght@400;600&family=Geist+Mono&display=swap",
  css: `
    /* 1) Tokens de la MARCA (nunca los del skill). El visor lee --ink-950, --fg-strong, --fg, --fg-muted, --line-800,
          --cobalt-500, --cobalt-300, --font-sans, --font-mono; renómbralos aquí si la marca usa otros nombres. */
    :root { --ink-950:#05070d; --fg-strong:#f3f6ff; --fg:#c9d2ea; --fg-muted:#9aa6c4; --line-800:#212a45;
            --cobalt-500:#1a67fe; --cobalt-300:#8fb2ff; --ok:#2ed39a; --danger:#f5484a; }
    /* 2) Primitivas de lámina: cuerpo con título arriba y contenido centrado en el espacio libre. */
    .cuerpo { position:absolute; inset:0; padding:150px 110px 110px; display:flex; flex-direction:column; }
    .cuerpo > h1 + * { margin-top:auto; } .cuerpo::after { content:""; margin-top:auto; }
    .cuerpo.c { justify-content:center; } .cuerpo.c::after { display:none; }   /* portada y cierre: centrados, sin el resorte */
    h1 { margin:0; font-size:60px; line-height:1.05; letter-spacing:-.035em; font-weight:600; color:var(--fg-strong); max-width:1500px; }
    h1 em { font-style:normal; color:var(--cobalt-300); }
    .lede { font-size:30px; color:var(--fg-muted); margin:22px 0 0; }
    /* 3) Escena: un flujo de dos nodos con un paquete que viaja (un elemento en movimiento por lámina). */
    .flujo { position:relative; display:grid; grid-template-columns:320px 1fr 320px; align-items:center; height:300px; }
    .nodo { padding:26px 30px; border:1px solid var(--line-800); border-radius:14px; background:#0b1024; font-size:30px; font-weight:600; color:var(--fg-strong); }
    .via { position:relative; height:4px; margin:0 20px; border-top:3px dashed rgba(143,178,255,.5); }
    .via i { position:absolute; top:-12px; left:0; width:20px; height:20px; border-radius:50%; background:var(--cobalt-300); animation:viaja 3s ease-in-out infinite; }
    @keyframes viaja { 0% { left:0; opacity:0; } 15% { opacity:1; } 85% { opacity:1; } 100% { left:calc(100% - 20px); opacity:0; } }
  `,
  slides: [
    { id: "portada", label: "Portada", notes: "Déjala puesta mientras la sala se acomoda.",
      html: `<div class="cuerpo c"><h1 data-anim style="font-size:92px">Una idea <em>por lámina</em>.</h1><p class="lede" data-anim>Y el detalle, en las notas.</p></div>` },
    { id: "flujo", label: "Cómo viaja", notes: "Explica el flujo con las manos; en pantalla solo hay dos nodos y un paquete.", frags: [["a"], ["b"]],
      html: `<div class="cuerpo"><h1 data-anim>Tu dato sale <em>por una sola puerta</em>.</h1>
        <div class="flujo"><div class="nodo" id="a">Tu gente</div><div class="via" id="b"><i></i></div><div class="nodo">El modelo</div></div></div>` },
    { id: "cierre", label: "Cierre", notes: "Cierra con el siguiente paso y calla.",
      html: `<div class="cuerpo c"><h1 data-anim style="font-size:92px">Siguiente paso: <em>media hora</em>.</h1></div>` },
  ],
};
