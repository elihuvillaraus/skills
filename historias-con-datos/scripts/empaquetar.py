#!/usr/bin/env python3
"""Incrusta los <script src="..."> locales de una historia en un solo HTML que funciona sin red.

Uso: python3 -I empaquetar.py <entrada.html> [salida.html]
Salida por defecto: <carpeta>/dist/<nombre>.html. Falla si queda alguna referencia http(s).
"""
import pathlib
import re
import sys


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    src = pathlib.Path(sys.argv[1]).resolve()
    out = pathlib.Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else src.parent / "dist" / src.name
    html = src.read_text(encoding="utf-8")

    def inline(m: re.Match) -> str:
        ruta = m.group(1)
        if re.match(r"^(https?:)?//", ruta):
            return m.group(0)
        js = (src.parent / ruta).read_text(encoding="utf-8")
        # Un "</script" literal dentro del JS cerraría la etiqueta antes de tiempo.
        js = js.replace("</script", "<\\/script")
        return f"<script>/* {ruta} */\n{js}\n</script>"

    html = re.sub(r'<script\s+src="([^"]+)"\s*>\s*</script>', inline, html)
    externos = re.findall(r'(?:src|href)="(https?:[^"]+)"|@import\s+url\(\s*["\']?(https?:[^)"\']+)', html)
    if externos:
        print("Quedan referencias externas:", externos, file=sys.stderr)
        return 1
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    print(f"{out}  ({out.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
