"""Genera estudio-autocontenido.html: el estudio en UN archivo (estilos, scripts e imágenes locales embebidos),
para `ghostex visual check` y para publicarlo como página de Ghostex (`ghostex show`).

CORRE ESTE SCRIPT ANTES DE CADA `ghostex show`. Cada publicación crea una página nueva (id y borrador nuevos, vacío),
y en Ghostex los comentarios viven SOLO en el borrador de la página (CSP sandbox: sin localStorage ni servidor). Antes de
empaquetar, este script recoge en comments.json los comentarios de:
  - comments.json (lo que escribió `bun serve.ts`),
  - comments-recuperados-*.json (rescates a mano: {"comments": [...]}),
  - el borrador de TODA página de Ghostex publicada desde estudio-autocontenido.html (une por id, gana la edición más
    reciente, nunca borra),
y los embebe como window.STUDIO_SEED: la página que se vuelva a publicar arranca con todos.

Uso:  python3 bundle.py        (GHOSTEX_PAGES=<dir> cambia dónde busca los borradores de Ghostex)"""
import base64, glob, json, mimetypes, os, re, sys

AQUI = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(AQUI, 'estudio-autocontenido.html')
COMMENTS = os.path.join(AQUI, 'comments.json')
PAGES = os.environ.get('GHOSTEX_PAGES', os.path.expanduser('~/.local/state/ghostex/gxserver/visual-pages'))
LIMITE = 8 * 1024 * 1024  # tope de una página de Ghostex


def leer(rel):
    return open(os.path.join(AQUI, rel), encoding='utf-8').read()


# Imágenes locales citadas entre comillas ('captures/a.png', "img/b.jpg") -> data URI, en HTML, CSS y JS.
IMG = re.compile(r'''(["'`(])((?:\.{1,2}/)?[\w./-]+\.(?:png|jpe?g|webp|gif|svg))(["'`)])''', re.I)
def embeber(texto):
    def sub(m):
        p = os.path.normpath(os.path.join(AQUI, m.group(2)))
        if not os.path.isfile(p):
            return m.group(0)
        tipo = mimetypes.guess_type(p)[0] or 'application/octet-stream'
        return m.group(1) + f'data:{tipo};base64,' + base64.b64encode(open(p, 'rb').read()).decode() + m.group(3)
    return IMG.sub(sub, texto)


html = leer('index.html')
html = re.sub(r'<link rel="stylesheet" href="([^"]+)">', lambda m: f'<style>\n{leer(m.group(1))}\n</style>', html)
html = re.sub(r'<script src="([^"]+)"></script>', lambda m: '<script>\n' + leer(m.group(1)).replace('</script', '<\\/script') + '\n</script>', html)
html = embeber(html)


# ---------- Comentarios: todas las fuentes -> comments.json (une por id) ----------
def stamp(c):
    return str(c.get('updatedAt') or c.get('at') or '')


def unir(by, lista, origen):
    n = 0
    for c in lista or []:
        if isinstance(c, dict) and c.get('id') and (c['id'] not in by or stamp(c) >= stamp(by[c['id']])):
            n += c['id'] not in by
            by[c['id']] = c
    if n:
        print(f'  +{n} comentarios de {origen}')


by = {}
if os.path.exists(COMMENTS):
    unir(by, json.load(open(COMMENTS, encoding='utf-8')), 'comments.json')
for f in sorted(glob.glob(os.path.join(AQUI, 'comments-recuperados-*.json'))):
    unir(by, json.load(open(f, encoding='utf-8')).get('comments'), os.path.basename(f))
paginas = 0
for f in sorted(glob.glob(os.path.join(PAGES, '*.json'))):
    try:
        d = json.load(open(f, encoding='utf-8'))
    except Exception:
        continue
    if os.path.realpath(d.get('sourcePath') or '') != os.path.realpath(OUT):
        continue
    paginas += 1
    unir(by, ((d.get('draft') or {}).get('page') or {}).get('comments'), 'Ghostex ' + os.path.basename(f)[:-5])
todos = sorted(by.values(), key=lambda c: str(c.get('at', '')))
tmp = COMMENTS + '.tmp'
open(tmp, 'w', encoding='utf-8').write(json.dumps(todos, ensure_ascii=False, indent=2) + '\n')
os.replace(tmp, COMMENTS)

seed = json.dumps(todos, ensure_ascii=False).replace('</', '<\\/')
html = html.replace('<script>\n', f'<script>window.STUDIO_SEED = {seed};</script>\n<script>\n', 1)
open(OUT, 'w', encoding='utf-8').write(html)
tam = os.path.getsize(OUT)
print(OUT, f'{tam / 1e6:.1f} MB', len(todos), 'comentarios', f'({paginas} páginas de Ghostex leídas)')
if tam > LIMITE:
    sys.exit(f'Pasa de 8 MiB: Ghostex no lo publicará. Reduce o comprime las imágenes.')
