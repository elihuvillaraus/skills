#!/usr/bin/env python3
"""Prueba de punta a punta: un comentario hecho en el estudio publicado como página de Ghostex sobrevive a recargar y a
volver a publicar, y la página NUNCA dice «Guardado» si el comentario no quedó en disco.

  python3 test-guardado-ghostex.py                 crea un estudio de ejemplo desde la plantilla y lo prueba
  python3 test-guardado-ghostex.py --studio <dir>  prueba un estudio existente (corre su bundle.py; no toca su comments.json)

Simula Ghostex en local, sin `ghostex show`: sirve estudio-autocontenido.html con la MISMA cabecera que gxserver
(`Content-Security-Policy: sandbox allow-scripts allow-forms allow-popups; ...`: origen opaco, localStorage lanza), con el
runtime de páginas real de Ghostex (copiado de una página guardada en ~/.local/state/ghostex/gxserver/visual-pages; si no
hay Ghostex, un sustituto con el mismo contrato: ghostex.saveDraft / ghostex.draft / GET y POST <página>/draft), y guarda
cada borrador en <pages>/<id>.json con la forma de Ghostex, que es lo que lee bundle.py.

Casos (sale con código 1 si alguno falla):
  ok        comentar -> aviso «Guardado en Ghostex» + comentario en el borrador en disco -> recargar: sigue
            -> bundle.py lo copia a comments.json -> publicar de nuevo (id y borrador nuevos): sigue
  roto      el borrador no llega al disco (POST /draft 500)  -> ni un aviso con «Guardado»; aviso rojo fijo
  sin-api   sandbox sin runtime de Ghostex ni servidor (el defecto del 15-nov) -> ni «Guardado»; aviso rojo fijo
"""
import argparse, glob, json, os, shutil, subprocess, sys, tempfile, threading, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from playwright.sync_api import sync_playwright

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GX_PAGES = os.path.expanduser('~/.local/state/ghostex/gxserver/visual-pages')
ap = argparse.ArgumentParser()
ap.add_argument('--studio')
ap.add_argument('--keep', action='store_true', help='no borrar la carpeta temporal (la imprime)')
a = ap.parse_args()

work = tempfile.mkdtemp(prefix='estudio-gx-')
pages = os.path.join(work, 'pages')
os.makedirs(pages)
problems = []
fail = lambda caso, msg: problems.append(f'[{caso}] {msg}')

# ---------- estudio ----------
if a.studio:
    src = os.path.abspath(a.studio)
    studio = os.path.join(work, 'studio')
    shutil.copytree(src, studio, ignore=shutil.ignore_patterns('comments-recuperados-*.json', 'estudio-autocontenido.html', 'captures-*', 'revision'))
    for f in ('comments.json',):
        if os.path.exists(os.path.join(studio, f)):
            os.remove(os.path.join(studio, f))  # se prueba sobre la copia, con comments.json vacío
else:
    studio = os.path.join(work, 'studio')
    subprocess.run(['bun', os.path.join(SKILL, 'scripts', 'new-studio.ts'), studio, '--brand', 'Ejemplo'], check=True, stdout=subprocess.DEVNULL)
OUT = os.path.join(studio, 'estudio-autocontenido.html')
env = dict(os.environ, GHOSTEX_PAGES=pages)
bundle = lambda: subprocess.run([sys.executable, os.path.join(studio, 'bundle.py')], check=True, env=env, capture_output=True, text=True).stdout

# ---------- runtime de Ghostex ----------
BUILTIN, runtime_from = None, 'sustituto'
for f in sorted(glob.glob(os.path.join(GX_PAGES, '*.html')), key=os.path.getmtime, reverse=True):
    s = open(f, encoding='utf-8', errors='replace').read()
    i, j = s.find('<!--gx-builtin-->'), s.find('<!--gx-page-state-->')
    if 0 <= i < j and 'saveDraft:function' in s[i:j]:
        BUILTIN, runtime_from = s[i:j], 'Ghostex real (' + os.path.basename(f) + ')'
        break
if BUILTIN is None:  # mismo contrato que el runtime real, reducido a lo que usa el estudio
    BUILTIN = """<script>(function(){var st=null,draft={},edited=0,base=location.pathname.replace(/\\/+$/,"");
function body(){return JSON.stringify({draft:draft,editedAt:edited});}
function post(){fetch(base+"/draft",{method:"POST",body:body(),keepalive:true}).catch(function(){});}
function save(p,v){if(v==null)delete draft[p];else draft[p]=v;edited=Math.max(Date.now(),edited+1);setTimeout(post,250);}
function flush(){try{var x=new XMLHttpRequest();x.open("POST",base+"/draft",false);x.send(body());return x.status<300;}catch(e){return false;}}
window.ghostex={get exported(){return null;},get draft(){return draft.page===undefined?null:draft.page;},saveDraft:function(v){save("page",v===undefined?null:v);},__saveDraft:save,__flush:flush,
__state:function(s){st=s;draft=s&&s.draft&&typeof s.draft==="object"?s.draft:{};edited=s&&s.draftEditedAt||0;}};})();</script>"""


# ---------- servidor que imita gxserver ----------
class Pagina:
    def __init__(self, modo):
        self.id, self.modo = uuid.uuid4().hex, modo
        self.html = open(OUT, encoding='utf-8').read()  # Ghostex guarda una copia al publicar
        self.json = os.path.join(pages, self.id + '.json')
        self.guardar({'title': 'prueba', 'sourcePath': OUT, 'draft': None, 'draftEditedAt': None})

    def leer(self):
        return json.load(open(self.json, encoding='utf-8'))

    def guardar(self, d):
        json.dump(d, open(self.json, 'w', encoding='utf-8'), ensure_ascii=False)


PAGS = {}


class H(BaseHTTPRequestHandler):
    def log_message(self, *x): pass

    def _send(self, code, body, ctype='application/json', extra=None):
        b = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header('content-type', ctype)
        self.send_header('cache-control', 'no-store')
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.send_header('content-length', str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _page(self):
        parts = self.path.split('?')[0].strip('/').split('/')
        p = PAGS.get(parts[1]) if len(parts) >= 2 and parts[0] == 'visual' else None
        return p, parts[2:] if p else None

    def do_OPTIONS(self):
        self._send(204, '', extra={'access-control-allow-origin': 'null', 'access-control-allow-methods': 'GET, POST, OPTIONS', 'access-control-allow-headers': 'content-type'})

    def do_GET(self):
        p, rest = self._page()
        if not p:
            return self._send(404, '{"error":"not found"}')
        if rest == ['draft']:
            d = p.leer()
            return self._send(200, json.dumps({'ok': True, 'answered': False, 'draft': d['draft'], 'editedAt': d['draftEditedAt']}), extra={'access-control-allow-origin': '*'})
        if rest:
            return self._send(404, '{"error":"not found"}')
        url = f'http://127.0.0.1:{self.server.server_port}/visual/{p.id}/'
        csp = ("sandbox allow-scripts allow-forms allow-popups; default-src 'none'; script-src 'unsafe-inline' 'unsafe-eval' https:; "
               "style-src 'unsafe-inline' https:; img-src data: blob: https:; font-src data: https:; connect-src https: " + url +
               "; media-src data: blob: https:; frame-src 'none'; form-action 'none'; base-uri 'none'")
        html = p.html
        if p.modo != 'sin-api':
            d = p.leer()
            state = json.dumps({'answered': False, 'awaitsSeen': True, 'draft': d['draft'], 'draftEditedAt': d['draftEditedAt']})
            html = html.replace('<head>', '<head>' + BUILTIN + f'<script>ghostex.__state({state});</script>', 1)
        self._send(200, html, 'text/html; charset=utf-8', {'content-security-policy': csp})

    def do_POST(self):
        p, rest = self._page()
        n = int(self.headers.get('content-length') or 0)
        body = self.rfile.read(n)
        if not p or rest != ['draft'] or p.modo == 'sin-api':
            return self._send(404, '{"error":"not found"}', extra={'access-control-allow-origin': 'null'})
        if p.modo == 'roto':
            return self._send(500, '{"error":"disk full"}', extra={'access-control-allow-origin': 'null'})
        j = json.loads(body or b'{}')
        d = p.leer()
        d['draft'], d['draftEditedAt'] = j.get('draft'), j.get('editedAt')
        p.guardar(d)
        self._send(200, '{"ok":true}', extra={'access-control-allow-origin': 'null'})


srv = ThreadingHTTPServer(('127.0.0.1', 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()


def publicar(modo):
    p = Pagina(modo)
    PAGS[p.id] = p
    return p, f'http://127.0.0.1:{srv.server_port}/visual/{p.id}'


# Junta todos los textos del toast (dura 2,4 s) y del aviso fijo.
SPY = """addEventListener('DOMContentLoaded', () => { window.__toasts = [];
  const t = document.getElementById('st-toast'); if (t) new MutationObserver(() => t.textContent && __toasts.push(t.textContent)).observe(t, {childList: true, characterData: true, subtree: true}); });"""


def abrir(page, url, sid):
    page.goto(f'{url}#{sid}')
    page.wait_for_function("window.S && document.querySelector('#st-main').children.length")
    page.wait_for_selector('.st-drawer.open .st-sheet', timeout=6000)


def comentar(page, texto):
    page.evaluate("v => { const i = document.querySelector('#st-cform [name=author]'); if (i) { i.value = v; i.dispatchEvent(new Event('input', {bubbles: true})); } }", 'Verificador')
    page.fill('#st-ctext', texto)
    page.click('#st-cform button[type=submit]')
    page.wait_for_timeout(1500)
    return page.evaluate("({toasts: window.__toasts || [], warn: (document.getElementById('st-warnbar') || {}).textContent || null, ls: (() => { try { localStorage.getItem('x'); return 'ok'; } catch (e) { return e.name; } })()})")


def visible(page, texto):
    return page.evaluate('t => document.body.innerText.includes(t)', texto)


print('runtime:', runtime_from)
print(bundle().strip())
with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={'width': 1440, 'height': 900})
    ctx.add_init_script(SPY)
    page = ctx.new_page()
    errores = []
    page.on('pageerror', lambda e: errores.append(str(e)))
    sid = None

    # --- ok ---
    p, url = publicar('ok')
    page.goto(url)
    page.wait_for_function("window.S && Object.keys(S.screens).length")
    sid = page.evaluate('Object.keys(S.screens)[0]')
    abrir(page, url, sid)
    marca = 'prueba-gx-' + uuid.uuid4().hex[:8]
    r = comentar(page, marca)
    if r['ls'] != 'SecurityError':
        fail('ok', f'la página no corre en sandbox: localStorage dio {r["ls"]} (se esperaba SecurityError)')
    if not any(t.startswith('Guardado en Ghostex') or t.startswith('Saved in Ghostex') for t in r['toasts']):
        fail('ok', f'no confirmó el guardado en Ghostex; avisos: {r["toasts"]}')
    if r['warn']:
        fail('ok', f'aviso rojo con el guardado bien: {r["warn"]}')
    d = (p.leer().get('draft') or {}).get('page') or {}
    if not any(c.get('text') == marca for c in d.get('comments') or []):
        fail('ok', 'el comentario no está en el borrador en disco')
    page.goto('about:blank')  # recargar de verdad (cambiar solo el hash no recarga)
    abrir(page, url, sid)
    page.wait_for_timeout(900)
    if not visible(page, marca):
        fail('ok', 'tras recargar, el comentario no aparece')
    salida = bundle()  # regenerar
    if not any(c.get('text') == marca for c in json.load(open(os.path.join(studio, 'comments.json'), encoding='utf-8'))):
        fail('ok', f'bundle.py no copió el borrador a comments.json: {salida.strip()}')
    p2, url2 = publicar('ok')  # volver a publicar: id y borrador nuevos
    abrir(page, url2, sid)
    if not visible(page, marca):
        fail('ok', 'tras regenerar y publicar de nuevo, el comentario no aparece')

    # --- roto y sin-api: jamás «Guardado» ---
    for modo in ('roto', 'sin-api'):
        p, url = publicar(modo)
        abrir(page, url, sid)
        r = comentar(page, f'prueba-{modo}')
        falsos = [t for t in r['toasts'] if t.lower().startswith(('guardado', 'saved', 'comentario guardado', 'comment saved'))]
        if falsos:
            fail(modo, f'dijo guardado sin estar en disco: {falsos}')
        if not r['warn']:
            fail(modo, f'sin aviso rojo fijo; avisos: {r["toasts"]}')
        print(f'{modo}: avisos={r["toasts"]} aviso_fijo={r["warn"]!r}')
    if errores:
        fail('página', f'errores de JS: {errores[:3]}')
    br.close()
srv.shutdown()

print(json.dumps({'estudio': studio, 'problems': problems}, indent=2, ensure_ascii=False))
if a.keep or problems:
    print('carpeta de la prueba:', work)
else:
    shutil.rmtree(work, ignore_errors=True)
sys.exit(1 if problems else 0)
