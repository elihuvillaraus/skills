"""Prueba de que cada animación corre: por paso mide la opacidad de lo que entra a los 120 ms y al final, y captura a mitad (350 ms)
   y al final (2.6 s). Archivo local (file://, sin servidor), Chrome y WebKit (motor de Safari), cuatro tamaños.
   python3 motor/qa-anim.py [ids]     QA_SIZES=1920x1080 QA_BROWSERS=chrome para acotar · DECK_DIR=<carpeta> para otro deck
   Capturas: qa/anim/<navegador>-<ancho>x<alto>/<id>-p<k>-{mitad,final}.png · resultado: qa/anim/resultado.json · sale con 1 si algo falla.
   Una animación que no arranca se ARREGLA (el motor fuerza el reflujo antes de encender lo que entra); nunca se quita."""
import asyncio, json, os, hashlib, sys
from playwright.async_api import async_playwright
from comun import deck, SIZES, BROWSERS, abre
_, SRC, QA = deck(); OUT = os.path.join(QA, "anim") + "/"
ONLY = sys.argv[1:]
# opacidad mínima de lo que entra en el paso k (data-p==k o data-solo==k) y de todo lo que debe verse (data-p<=k)
MIDE = """([id,k])=>{const v=document.getElementById(id);const op=e=>+getComputedStyle(e).opacity;
 const entra=[...v.querySelectorAll('[data-p="'+k+'"],[data-solo="'+k+'"]')];const debe=[...v.querySelectorAll('[data-p]')].filter(e=>+e.dataset.p<=k).concat([...v.querySelectorAll('[data-solo="'+k+'"]')]);
 return {entra:entra.length, entraMin:entra.length?Math.min(...entra.map(op)):1, debeMin:debe.length?Math.min(...debe.map(op)):1, lam:op(v)}}"""
async def corre(p, nav, w, h):
    b, pg = await abre(p, nav, w, h)
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    out = f"{OUT}{nav}-{w}x{h}/"; os.makedirs(out, exist_ok=True)
    await pg.goto(SRC); await pg.wait_for_timeout(1500)
    orden = await pg.evaluate("window.__deck.orden"); fallas, filas = [], []
    for i, id in enumerate(orden):
        if ONLY and id not in ONLY: continue
        n = await pg.evaluate(f"window.__deck.pasos('{id}')")
        for k in range(n + 1):
            if k == 0:  # se entra a la lámina desde el último paso de la anterior con →, como en vivo
                if i == 0: await pg.evaluate("window.__deck.ir(0,0)")
                else: await pg.evaluate(f"window.__deck.ir({i - 1}, window.__deck.pasos(window.__deck.orden[{i - 1}]))"); await pg.wait_for_timeout(300); await pg.keyboard.press("ArrowRight")
            else: await pg.keyboard.press("ArrowRight")
            await pg.wait_for_timeout(120); m0 = await pg.evaluate(MIDE, [id, k])
            await pg.wait_for_timeout(230); a = await pg.screenshot(path=f"{out}{id}-p{k}-mitad.png")
            await pg.wait_for_timeout(2300); z = await pg.screenshot(path=f"{out}{id}-p{k}-final.png"); m1 = await pg.evaluate(MIDE, [id, k])
            # la portada (primera lámina, paso 0) no tiene transición de entrada medible: su prueba es que se mueva (mitad ≠ final)
            corrio = None if (i == 0 and k == 0) else (m0["entraMin"] < 0.95 or (k == 0 and m0["lam"] < 0.95)) if (m0["entra"] or k == 0) else None
            mueve = hashlib.md5(a).hexdigest() != hashlib.md5(z).hexdigest()
            fila = f"{id}-p{k} entra={m0['entra']} op120={m0['entraMin']:.2f} opFinal={m1['entraMin']:.2f} visibleFinal={m1['debeMin']:.2f} corrio={corrio} mitad≠final={mueve}"
            filas.append(fila)
            if m1["debeMin"] < 0.99 or m1["lam"] < 0.99 or corrio is False or not mueve: fallas.append(fila)
    await b.close()
    return {"errores": errs, "fallas": fallas, "pasos": filas}
async def main():
    todo = {}
    async with async_playwright() as p:
        for nav in BROWSERS:
            for w, h in SIZES:
                todo[f"{nav}-{w}x{h}"] = r = await corre(p, nav, w, h)
                print(f"anim {nav}-{w}x{h}", "pasos", len(r["pasos"]), "errores", len(r["errores"]), "fallas", len(r["fallas"]), flush=True)
                for f in r["fallas"][:6]: print("  FALLA", f)
    os.makedirs(OUT, exist_ok=True); json.dump(todo, open(OUT + os.environ.get("QA_TAG", "resultado") + ".json", "w"), ensure_ascii=False, indent=1)
    sys.exit(1 if any(r["errores"] or r["fallas"] for r in todo.values()) else 0)
asyncio.run(main())
