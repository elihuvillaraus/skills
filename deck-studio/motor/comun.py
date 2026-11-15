"""Piezas comunes del QA: carpeta del deck, archivo construido, tamaños y navegadores."""
import json, os, sys
MOTOR = os.path.dirname(os.path.abspath(__file__))
def deck():
    d = os.path.abspath(os.environ.get("DECK_DIR") or os.path.join(MOTOR, ".."))
    cfg = json.load(open(os.path.join(d, "deck.json")))
    html = os.path.join(d, os.environ.get("DECK") or cfg.get("salida", "deck.html"))
    if not os.path.exists(html): sys.exit(f"no existe {html}: corre antes node motor/build.mjs")
    return d, "file://" + html, os.path.join(d, "qa")
SIZES = [tuple(map(int, x.split("x"))) for x in os.environ.get("QA_SIZES", "1920x1080,1440x900,1536x864,1280x720").split(",")]
BROWSERS = os.environ.get("QA_BROWSERS", "chrome,webkit").split(",")
async def abre(p, nav, w, h):
    b = await (p.chromium.launch(channel="chrome") if nav == "chrome" else p.webkit.launch())
    return b, await (await b.new_context(viewport={"width": w, "height": h})).new_page()
