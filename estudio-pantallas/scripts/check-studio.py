#!/usr/bin/env python3
"""Comprueba un estudio de pantallas en un navegador real (playwright, python).

  python3 check-studio.py http://localhost:4377/studio/ --out /ruta/capturas [--write] [--viewports 1440x900,390x844]
  (modo escritorio: revisa también 1920x1080 si las capturas son de 1920)

Por cada viewport y cada combinación idioma x apariencia: abre el estudio, recorre las vistas, abre CADA pantalla y cada
componente del kit (y la vista Producto con sus filtros de nivel y las capturas de la app), y falla si hay console.error, errores de página, peticiones fallidas (>=400 o abortadas) o
scroll horizontal en la página. Con --write además comenta y aprueba una pantalla y comprueba que el servidor
guardó el comentario en /api/studio-comments. Sale con código 1 si algo falla.
"""
import argparse, json, os, sys, urllib.request
from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument("url")
ap.add_argument("--out", required=True)
ap.add_argument("--viewports", default="1440x900,390x844")
ap.add_argument("--write", action="store_true")
ap.add_argument("--tag", default="studio")
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
base = a.url.split("#")[0].split("?")[0]
problems, shots = [], []


def note(vp, where, msg):
    problems.append(f"[{vp}] {where}: {msg}")


with sync_playwright() as p:
    br = p.chromium.launch()
    for vp in a.viewports.split(","):
        w, h = map(int, vp.split("x"))
        ctx = br.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, has_touch=w < 500, is_mobile=w < 500)
        page = ctx.new_page()
        where = {"v": "load"}
        page.on("console", lambda m: m.type == "error" and note(vp, where["v"], "console.error " + m.text))
        page.on("pageerror", lambda e: note(vp, where["v"], "pageerror " + str(e)))
        page.on("requestfailed", lambda r: note(vp, where["v"], f"request failed {r.url}"))
        page.on("response", lambda r: r.status >= 400 and note(vp, where["v"], f"HTTP {r.status} {r.url}"))
        page.goto(base)
        page.wait_for_function("window.S && document.querySelector('#st-main').children.length")
        cfg = page.evaluate("({langs: S.config ? S.config.screenLangs : ['es', 'en'], themes: S.config ? S.config.themes.map(t => typeof t === 'string' ? t : t.id) : ['dark', 'light'], screens: Object.keys(S.screens), kit: S.kitOrder, views: [...document.querySelectorAll('#st-tabs [data-view]')].map(b => b.dataset.view)})")
        first = True
        for lang in cfg["langs"]:
            for theme in cfg["themes"]:
                where["v"] = f"{lang}/{theme}"
                page.goto(f"{base}?l={lang}&t={theme}")
                page.wait_for_function("window.S && document.querySelector('#st-main').children.length")
                page.wait_for_timeout(250)
                # vistas
                for view in cfg["views"]:
                    where["v"] = f"{lang}/{theme} vista {view}"
                    if w >= 821:
                        page.click(f'#st-tabs [data-view="{view}"]')
                    else:
                        page.click(f'#st-tabbar [data-view="{view}"]')
                    page.wait_for_timeout(200)
                    if page.evaluate("document.documentElement.scrollWidth > window.innerWidth + 1"):
                        note(vp, where["v"], "scroll horizontal en la página")
                    if view == "producto":
                        prod = page.evaluate("({grid: !!document.querySelector('.st-pgrid'), groups: document.querySelectorAll('.st-pgroup').length, cells: document.querySelectorAll('.st-pcell').length, sums: document.querySelectorAll('.st-psum .st-box').length, rows: document.querySelectorAll('.st-prow').length, screens: Object.keys(S.screens).length})")
                        if not prod["grid"] or not prod["sums"] or (prod["screens"] and not prod["rows"]):
                            note(vp, where["v"], f"la vista Producto no se pintó {prod}")
                        for t in ("mvp", "v1", "ideal", "all"):
                            page.click(f'[data-tier="{t}"]')
                            page.wait_for_timeout(80)
                            if page.evaluate("document.documentElement.scrollWidth > window.innerWidth + 1"):
                                note(vp, where["v"], f"scroll horizontal con el filtro de nivel {t}")
                        if prod["rows"]:
                            page.click(".st-prow")
                            page.wait_for_selector(".st-drawer.open .st-sheet", timeout=4000)
                            page.keyboard.press("Escape")
                            page.wait_for_timeout(80)
                    if first:
                        f = f"{a.tag}-{w}x{h}-{view}.png"
                        page.screenshot(path=os.path.join(a.out, f)); shots.append(f)
                # cada pantalla y cada componente
                items = cfg["screens"] + cfg["kit"]
                page.click('#st-tabs [data-view="mapa"]' if w >= 821 else '#st-tabbar [data-view="mapa"]')
                for i, sid in enumerate(items):
                    where["v"] = f"{lang}/{theme} abrir {sid}"
                    page.evaluate("id => { location.hash = ''; location.hash = id; }", sid)
                    page.wait_for_selector(".st-drawer.open .st-sheet", timeout=4000)
                    page.wait_for_timeout(150)
                    ok = page.evaluate("id => !!document.querySelector('.st-sheet h2') && document.querySelector('.st-sheet').offsetHeight > 100", sid)
                    if not ok:
                        note(vp, where["v"], "el cajón no se pintó")
                    if page.evaluate("document.documentElement.scrollWidth > window.innerWidth + 1 || document.querySelector('.st-sheet').scrollWidth > document.querySelector('.st-sheet').clientWidth + 1"):
                        note(vp, where["v"], "scroll horizontal con el cajón abierto")
                    if page.evaluate("id => !!(S.screens[id] && S.screens[id].app && S.screens[id].app.capture)", sid):
                        # La captura va en su panel, o es la pantalla misma (modo escritorio: no se repite al lado).
                        q = "(document.querySelector('.st-cap-pane img') || [...document.querySelectorAll('.st-sheet .st-lgph img')].find(i => i.getAttribute('src') === S.screens[location.hash.slice(1)].app.capture))"
                        page.wait_for_function(f"() => {{ const i = {q}; return i && i.complete }}", timeout=8000)
                        if not page.evaluate(f"() => {q}.naturalWidth > 0"):
                            note(vp, where["v"], "la captura de la app no cargó")
                    npins = page.evaluate("id => (S.screens[id] ? S.screens[id].pins.length : 0)", sid)
                    drawn = page.evaluate("document.querySelectorAll('.st-pin').length")
                    if npins and w < 500:
                        page.click('.st-stabs [data-tab="screen"]')
                        page.wait_for_timeout(150)
                        drawn = page.evaluate("document.querySelectorAll('.st-pin').length")
                    if npins and drawn != npins:
                        note(vp, where["v"], f"pines dibujados {drawn} de {npins}")
                    if first and (i < 2 or npins):
                        f = f"{a.tag}-{w}x{h}-drawer-{sid.replace(':', '_')}.png"
                        page.screenshot(path=os.path.join(a.out, f)); shots.append(f)
                    page.keyboard.press("Escape")
                    page.wait_for_timeout(60)
                first = False
        if a.write:
            where["v"] = "comentar/aprobar"
            sid = cfg["screens"][0]
            page.goto(f"{base}#{sid}")
            page.wait_for_selector(".st-drawer.open .st-sheet")
            if w < 500:
                page.click('.st-stabs [data-tab="screen"]')
            marker = f"prueba-{a.tag}-{w}"
            page.fill('#st-cform [name=author]', "Verificador") if page.is_visible('#st-cform [name=author]') else page.evaluate("v => document.querySelector('#st-cform [name=author]').value = v", "Verificador")
            page.fill("#st-ctext", marker)
            page.click('#st-cform button[type=submit]')
            page.wait_for_timeout(500)
            page.click('#st-cform [data-status="aprobada"]')
            page.wait_for_timeout(700)
            api = page.evaluate("() => (S.config || {}).commentsApi || '/api/studio-comments'")
            srv = base.split("/", 3)[0] + "//" + base.split("/", 3)[2] + api
            data = json.load(urllib.request.urlopen(srv))
            mine = [c for c in data if c.get("screen") == sid and (c.get("text") == marker or c.get("kind") == "aprobada")]
            if len(mine) < 2:
                note(vp, "comentar/aprobar", f"el servidor no guardó comentario + aprobación ({len(mine)} de 2)")
            f = f"{a.tag}-{w}x{h}-aprobada.png"
            page.screenshot(path=os.path.join(a.out, f)); shots.append(f)
        ctx.close()
    br.close()

print(json.dumps({"screenshots": [os.path.join(a.out, s) for s in shots], "problems": problems}, indent=2, ensure_ascii=False))
sys.exit(1 if problems else 0)
