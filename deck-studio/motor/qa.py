"""QA de diseño: cada lámina y cada paso, como archivo local (file://), en Chrome y WebKit a 1920×1080, 1440×900, 1536×864 y 1280×720.
   Mide errores de consola, peticiones externas, desbordes del lienzo, recortes, texto tapado (en reposo), contador y respaldo (tecla B).
   python3 motor/qa.py [ids]     QA_SIZES=… QA_BROWSERS=… para acotar · DECK_DIR=<carpeta> para otro deck
   Capturas: qa/<navegador>-<ancho>x<alto>/<id>-p<k>.png · resultado: qa/diseno.json · sale con 1 si algo falla."""
import sys, asyncio, json, os
from playwright.async_api import async_playwright
from comun import deck, SIZES, BROWSERS, abre
_, SRC, QA = deck()
ONLY = sys.argv[1:]
REVISA = """(id)=>{const v=document.getElementById(id), vb=v.getBoundingClientRect(), out=[];
 const anima=e=>{for(let x=e;x&&x!==v;x=x.parentElement){if(x.getAnimations&&x.getAnimations().some(a=>a.playState==='running'&&a.effect&&a.effect.getTiming().iterations!==Infinity))return true}return false};
 const vivo=e=>{for(let x=e;x&&x!==v;x=x.parentElement){const s=getComputedStyle(x);if(s.visibility==='hidden'||+s.opacity<0.05||s.display==='none')return false}return true};
 v.querySelectorAll('*').forEach(e=>{const r=e.getBoundingClientRect();if(!r.width||!r.height||!vivo(e))return;
  if(r.bottom>vb.bottom+1||r.right>vb.right+1||r.left<vb.left-1||r.top<vb.top-1)out.push('FUERA '+(e.id||e.getAttribute('class')||e.tagName)+' b'+Math.round(r.bottom-vb.bottom)+' r'+Math.round(r.right-vb.right));
  const s=getComputedStyle(e);if((s.overflow==='hidden'||s.overflowY==='hidden')&&e.scrollHeight>e.clientHeight+2&&e.clientHeight>20&&e.children.length&&!e.closest('svg'))out.push('RECORTE '+(e.id||e.getAttribute('class')||e.tagName)+' '+e.scrollHeight+'>'+e.clientHeight)});
 v.querySelectorAll('h1,h2,h3,h4,h5,p,li,b,span,td,th,dt,dd').forEach(e=>{if(!vivo(e)||!e.textContent.trim()||e.children.length>2||e.closest('svg'))return;const r=e.getBoundingClientRect();if(!r.width)return;
  const x=r.left+r.width/2,y=r.top+r.height/2,t=document.elementFromPoint(x,y);if(t&&t!==e&&!e.contains(t)&&!t.contains(e)&&!t.closest('#pie')&&vivo(t)&&getComputedStyle(t).pointerEvents!=='none'&&!anima(e)&&!anima(t))out.push('TAPADO '+e.textContent.trim().slice(0,40)+' ← '+(t.id||t.getAttribute('class')||t.tagName))});
 return [...new Set(out)].slice(0,14)}"""
ESPERA = int(os.environ.get("QA_ESPERA", "2600"))
async def corre(p, nav, w, h):
    b, pg = await abre(p, nav, w, h)
    errs, ext, cont = [], [], []
    pg.on("console", lambda m: errs.append(m.type + ": " + m.text) if m.type in ("error", "warning") else None)
    pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    pg.on("request", lambda r: ext.append(r.url[:120]) if not r.url.startswith(("file:", "data:", "blob:", "about:")) else None)
    out = f"{QA}/{nav}-{w}x{h}/"; os.makedirs(out, exist_ok=True)
    await pg.goto(SRC); await pg.wait_for_timeout(1200)
    orden = await pg.evaluate("window.__deck.orden"); rep = {}
    for i, id in enumerate(orden):
        if ONLY and id not in ONLY: continue
        await pg.evaluate(f"window.__deck.ir({i},0)"); await pg.wait_for_timeout(ESPERA)
        n = await pg.evaluate(f"window.__deck.pasos('{id}')")
        for k in range(n + 1):
            if k: await pg.keyboard.press("ArrowRight"); await pg.wait_for_timeout(ESPERA)
            nom = f"{id}-p{k}"
            await pg.screenshot(path=out + nom + ".png")
            r = await pg.evaluate(REVISA, id)
            if r: rep[nom] = r
            c = await pg.evaluate("document.getElementById('cnt').textContent")
            if c != f"{i + 1} / {len(orden)}": cont.append(f"{nom}: contador «{c}», esperado «{i + 1} / {len(orden)}»")
    # respaldo: B lo abre desde la lámina 2 paso 1 (o lo que exista), sus pasos corren, B regresa al mismo lugar
    resp = await pg.evaluate("window.__deck.respaldo")
    if resp and not ONLY:
        i0 = min(1, len(orden) - 1); p0 = min(1, await pg.evaluate(f"window.__deck.pasos(window.__deck.orden[{i0}])"))
        await pg.evaluate(f"window.__deck.ir({i0},{p0})"); await pg.wait_for_timeout(800)
        await pg.keyboard.press("b"); await pg.wait_for_timeout(ESPERA)
        e = await pg.evaluate("window.__deck.estado()")
        if not (e["respaldo"] and e["id"] == resp): cont.append(f"respaldo: B no abrió {resp} ({e})")
        n = await pg.evaluate(f"window.__deck.pasos('{resp}')")
        for k in range(n + 1):
            if k: await pg.keyboard.press("ArrowRight"); await pg.wait_for_timeout(ESPERA)
            await pg.screenshot(path=f"{out}{resp}-p{k}.png"); r = await pg.evaluate(REVISA, resp)
            if r: rep[f"{resp}-p{k}"] = r
        await pg.keyboard.press("b"); await pg.wait_for_timeout(900)
        e = await pg.evaluate("window.__deck.estado()")
        if e["respaldo"] or e["id"] != orden[i0] or e["paso"] != p0: cont.append(f"respaldo: B no regresó a {orden[i0]} paso {p0} ({e})")
    await b.close()
    return {"errores": errs, "externas": ext, "hallazgos": rep, "navegacion": cont}
async def main():
    todo = {}
    async with async_playwright() as p:
        for nav in BROWSERS:
            for w, h in SIZES:
                todo[f"{nav}-{w}x{h}"] = r = await corre(p, nav, w, h)
                print(f"diseño {nav}-{w}x{h}", "errores", len(r["errores"]), "externas", len(r["externas"]), "hallazgos", len(r["hallazgos"]), "navegación", len(r["navegacion"]), flush=True)
                for k, v in list(r["hallazgos"].items())[:6]: print("  ", k, v)
                for x in (r["errores"] + r["externas"] + r["navegacion"])[:6]: print("  ", x)
    os.makedirs(QA, exist_ok=True); json.dump(todo, open(os.path.join(QA, os.environ.get("QA_TAG", "diseno") + ".json"), "w"), ensure_ascii=False, indent=1)
    sys.exit(1 if any(r["errores"] or r["externas"] or r["hallazgos"] or r["navegacion"] for r in todo.values()) else 0)
asyncio.run(main())
