#!/usr/bin/env bash
# Puerta completa del deck: build con candado → animación por paso → diseño → hojas de contacto → qa/RESUMEN-QA.md.
#   bash motor/qa-todo.sh        (desde la carpeta del deck)  · sale con 1 si cualquier prueba falla; nada se le enseña a nadie antes de que pase.
set -u
cd "$(dirname "$0")/.."
st=0
node motor/build.mjs || exit 1
python3 motor/qa-anim.py || st=1
python3 motor/qa.py || st=1
for d in qa/anim/chrome-1920x1080 qa/anim/webkit-1280x720; do [ -d "$d" ] && python3 motor/hoja.py "$d" "*-final.png" "qa/hoja-$(basename "$d").png" 480 4 >/dev/null; done
[ -d qa/anim/chrome-1920x1080 ] && python3 motor/hoja.py qa/anim/chrome-1920x1080 "*-mitad.png" qa/hoja-mitad-chrome-1920x1080.png 480 4 >/dev/null
python3 motor/resumen.py || st=1
exit $st
