"""Escribe qa/RESUMEN-QA.md con lo que midieron qa-anim.py y qa.py; sale con 1 si algo falló."""
import json, os
from comun import deck
d, src, QA = deck()
a = json.load(open(os.path.join(QA, "anim", "resultado.json"))); z = json.load(open(os.path.join(QA, "diseno.json")))
l = [f"# QA · {os.path.basename(src)}", "", "Archivo local (file://, sin servidor). Generado por `motor/qa-todo.sh`.", "",
     "| Combinación | Pasos | Animación: fallas | Errores | Externas | Desbordes / recortes / tapados | Contador y respaldo |", "| --- | --- | --- | --- | --- | --- | --- |"]
mal = False
for k in a:
    r, s = a[k], z.get(k, {})
    f = [len(r["fallas"]), len(r["errores"]) + len(s.get("errores", [])), len(s.get("externas", [])), len(s.get("hallazgos", {})), len(s.get("navegacion", []))]
    mal |= any(f) or k not in z
    l.append(f"| {k} | {len(r['pasos'])} | {f[0]} | {f[1]} | {f[2]} | {f[3]} | {f[4]} |")
l += ["", "Veredicto: **" + ("FALLA" if mal else "PASA") + "**", "", "Capturas: `qa/anim/<nav>-<WxH>/<id>-p<k>-{mitad,final}.png`, `qa/<nav>-<WxH>/<id>-p<k>.png`; hojas de contacto `qa/hoja-*.png`."]
open(os.path.join(QA, "RESUMEN-QA.md"), "w").write("\n".join(l) + "\n"); print("\n".join(l)); raise SystemExit(1 if mal else 0)
