#!/usr/bin/env python3
"""Control de calidad de un deck ensamblado (viewer.html de assemble.mjs).

    python3 deck_qa.py path/to/viewer.html [--out qa] [--max-words 90] [--min-font 15]

Por cada lámina: la renderiza a 1920x1136, y revisa
  ERRORES (el deck no se entrega):  errores de consola, falta <meta charset>, texto cortado o fuera del lienzo,
                                    textos que se encienden unos sobre otros, fragmentos declarados que no existen.
  AVISOS  (arreglar salvo razón):   demasiadas palabras, titular largo, tipografía menor al mínimo, contenido pegado
                                    arriba con el fondo vacío, clases usadas en el HTML que ningún CSS define.
Escribe qa/report.md y hojas de contacto qa/contact-N.png (6 láminas por hoja) para LEER con la vista.
Sale con código 1 si hay errores.
"""
import argparse, json, re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

JS = r"""
() => {
  const slide = document.querySelector('.lamina.act');
  const canvas = document.getElementById('escena').getBoundingClientRect();
  const k = canvas.width / 1920;                       // escala del visor
  const skip = el => el.closest('.hud,.cabeza,.pie,.fondo,.vela,.brillo,.puntos,.cols,svg');
  const vis = el => { const s = getComputedStyle(el); return s.visibility !== 'hidden' && s.display !== 'none' && parseFloat(s.opacity) > 0.05; };
  const R = el => { const r = el.getBoundingClientRect(); return { x: (r.left - canvas.left) / k, y: (r.top - canvas.top) / k, w: r.width / k, h: r.height / k }; };
  const out = { words: 0, h1Words: 0, small: [], clipped: [], outside: [], overlaps: [], bottom: 0, top: 9999, classes: [], fonts: [] };
  const text = slide.innerText || '';
  out.words = text.split(/\s+/).filter(Boolean).length;
  const h1 = slide.querySelector('h1'); if (h1) out.h1Words = h1.innerText.split(/\s+/).filter(Boolean).length;
  // hojas de texto: elementos con texto propio
  const leaves = [];
  slide.querySelectorAll('*').forEach(el => {
    if (skip(el) || !vis(el)) return;
    const own = [...el.childNodes].filter(n => n.nodeType === 3 && n.textContent.trim()).length;
    if (!own) return;
    // caja real del texto (no la del contenedor, que suele ser más ancha que las letras)
    const rng = document.createRange(); let u = null;
    [...el.childNodes].filter(n => n.nodeType === 3 && n.textContent.trim()).forEach(n => {
      rng.selectNodeContents(n); const q = rng.getBoundingClientRect(); if (!q.width) return;
      u = u ? { l: Math.min(u.l, q.left), t: Math.min(u.t, q.top), r: Math.max(u.r, q.right), b: Math.max(u.b, q.bottom) } : { l: q.left, t: q.top, r: q.right, b: q.bottom };
    });
    if (!u) return;
    const r = { x: (u.l - canvas.left) / k, y: (u.t - canvas.top) / k, w: (u.r - u.l) / k, h: (u.b - u.t) / k };
    if (r.w < 2 || r.h < 2) return;
    const fs = parseFloat(getComputedStyle(el).fontSize);
    leaves.push({ el, r, fs, t: el.textContent.trim().slice(0, 40) });
  });
  leaves.forEach(l => {
    if (l.fs < %MINFONT%) out.small.push(`${l.t} (${l.fs}px)`);
    if (l.r.x < 30 || l.r.y < 20 || l.r.x + l.r.w > 1900 || l.r.y + l.r.h > 1070) out.outside.push(`${l.t} @${Math.round(l.r.x)},${Math.round(l.r.y)} ${Math.round(l.r.w)}x${Math.round(l.r.h)}`);
    const s = getComputedStyle(l.el);
    if ((l.el.scrollWidth > l.el.clientWidth + 2 || l.el.scrollHeight > l.el.clientHeight + 2) && s.overflow !== 'visible' && l.el.clientWidth > 0) out.clipped.push(l.t);
  });
  for (let a = 0; a < leaves.length; a++) for (let b = a + 1; b < leaves.length; b++) {
    const A = leaves[a], B = leaves[b];
    if (A.el.contains(B.el) || B.el.contains(A.el)) continue;
    const x = Math.max(0, Math.min(A.r.x + A.r.w, B.r.x + B.r.w) - Math.max(A.r.x, B.r.x));
    const y = Math.max(0, Math.min(A.r.y + A.r.h, B.r.y + B.r.h) - Math.max(A.r.y, B.r.y));
    const inter = x * y, small = Math.min(A.r.w * A.r.h, B.r.w * B.r.h);
    if (small > 0 && inter / small > 0.12) out.overlaps.push(`«${A.t}» sobre «${B.t}»`);
  }
  // extensión del contenido (sin marco ni fondos)
  slide.querySelectorAll('*').forEach(el => {
    if (skip(el) || !vis(el)) return;
    const r = R(el); if (r.w < 4 || r.h < 4 || r.w > 1800 && r.h > 900) return;
    out.bottom = Math.max(out.bottom, r.y + r.h); out.top = Math.min(out.top, r.y);
  });
  // clases usadas vs definidas
  const defined = new Set();
  const walk = rules => { for (const r of rules) { if (r.selectorText) (r.selectorText.match(/\.[A-Za-z_][\w-]*/g) || []).forEach(c => defined.add(c.slice(1))); if (r.cssRules) walk(r.cssRules); } };
  for (const ss of document.styleSheets) { try { walk(ss.cssRules); } catch (e) {} }
  const used = new Set(); slide.querySelectorAll('[class]').forEach(el => el.classList.forEach(c => used.add(c)));
  out.classes = [...used].filter(c => !defined.has(c) && !['lamina', 'act', 'on'].includes(c));
  return out;
}
"""

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("viewer"); ap.add_argument("--out", default="qa")
    ap.add_argument("--max-words", type=int, default=90); ap.add_argument("--min-font", type=int, default=15)
    ap.add_argument("--max-h1", type=int, default=12)
    a = ap.parse_args()
    viewer = Path(a.viewer).resolve(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    html = viewer.read_text(encoding="utf8")
    story = viewer.with_name("story.json")
    story = json.loads(story.read_text(encoding="utf8")) if story.exists() else None
    ids = re.findall(r'<div id="slide-([\w-]+)" class="lamina"', html)
    errors, warns, rows, shots = [], [], [], []
    if not re.search(r'<meta charset', html[:600], re.I): errors.append("falta <meta charset=\"utf-8\"> al inicio (saldrán mojibake: Â¿, Ã¡)")
    js = JS.replace("%MINFONT%", str(a.min_font))
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1920, "height": 1136}); console = []
        pg.on("console", lambda m: console.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: console.append(str(e)))
        for sid in ids:
            pg.goto(f"file://{viewer}#{sid}"); pg.reload(); pg.wait_for_timeout(1700)
            r = pg.evaluate(js)
            png = out / f"{sid}.png"; pg.locator("#vista").screenshot(path=str(png)); shots.append((sid, png))
            e, w = [], []
            if r["clipped"]: e.append("texto cortado: " + "; ".join(r["clipped"][:4]))
            if r["outside"]: e.append("fuera del lienzo/márgenes: " + "; ".join(r["outside"][:4]))
            if r["overlaps"]: e.append("textos encimados: " + "; ".join(r["overlaps"][:4]))
            if r["words"] > a.max_words: w.append(f"{r['words']} palabras (tope {a.max_words})")
            if r["h1Words"] > a.max_h1: w.append(f"titular de {r['h1Words']} palabras (tope {a.max_h1})")
            if r["small"]: w.append(f"{len(r['small'])} textos bajo {a.min_font}px: " + "; ".join(r["small"][:3]))
            mid = (r["top"] + r["bottom"]) / 2 if r["bottom"] > 0 else 540
            if mid < 400: w.append(f"el contenido ocupa y={int(r['top'])}–{int(r['bottom'])} de 1080: pegado arriba, fondo vacío (centra el bloque)")
            if r["classes"]: w.append("clases sin CSS: " + ", ".join(r["classes"][:8]))
            if story:
                s = next((x for x in story if x["id"] == sid), None)
                if s and not s["notes"].strip() and not s["branchOf"]: w.append("sin notas de quien presenta")
            errors += [f"[{sid}] {x}" for x in e]; warns += [f"[{sid}] {x}" for x in w]
            rows.append((sid, r["words"], "❌" if e else ("⚠️" if w else "✅")))
        if console: errors.append("errores de consola: " + "; ".join(sorted(set(console))[:4]))
        b.close()
    # hojas de contacto: 6 láminas por hoja (2 columnas x 3)
    try:
        from PIL import Image
        for n in range(0, len(shots), 6):
            grp = shots[n:n + 6]; W, H = 960, 568
            sheet = Image.new("RGB", (W * 2, H * 3), (0, 0, 0))
            for k, (_, png) in enumerate(grp):
                sheet.paste(Image.open(png).convert("RGB").resize((W, H)), ((k % 2) * W, (k // 2) * H))
            sheet.save(out / f"contact-{n // 6 + 1}.png")
    except ImportError:
        warns.append("Pillow no instalado: sin hojas de contacto (pip install pillow)")
    rep = ["# QA del deck", "", "| lámina | palabras | estado |", "|---|---|---|"] + [f"| {i} | {w} | {s} |" for i, w, s in rows]
    rep += ["", f"## Errores ({len(errors)})"] + [f"- {x}" for x in errors] + ["", f"## Avisos ({len(warns)})"] + [f"- {x}" for x in warns]
    (out / "report.md").write_text("\n".join(rep), encoding="utf8")
    print("\n".join(rep)); print(f"\nhojas de contacto y capturas en {out}/  (LÉELAS con la vista antes de entregar)")
    sys.exit(1 if errors else 0)

if __name__ == "__main__":
    main()
