"""Hoja de contacto de un conjunto de capturas: python3 motor/hoja.py <carpeta> <patrón> <salida.png> [ancho=480] [columnas=4]"""
import sys, glob, os
from PIL import Image, ImageDraw
d, pat, out = sys.argv[1:4]; W = int(sys.argv[4]) if len(sys.argv) > 4 else 480; C = int(sys.argv[5]) if len(sys.argv) > 5 else 4
fs = sorted(glob.glob(os.path.join(d, pat)))
if not fs: sys.exit("sin capturas")
im0 = Image.open(fs[0]); H = round(W * im0.height / im0.width) + 18
R = (len(fs) + C - 1) // C; hoja = Image.new("RGB", (C * W, R * H), "white"); dr = ImageDraw.Draw(hoja)
for i, f in enumerate(fs):
    x, y = (i % C) * W, (i // C) * H
    hoja.paste(Image.open(f).convert("RGB").resize((W, H - 18)), (x, y + 18)); dr.text((x + 4, y + 3), os.path.basename(f), fill="black")
hoja.save(out); print(out, len(fs))
