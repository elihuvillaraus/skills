#!/usr/bin/env python3
"""Prueba del modo automático (MI_DIA_AUTO=1): solo lectura, un candado por día, tiempo duro. Salida 0 = OK.

Usa un `claude` falso (registra argumentos, entorno y prompt) y un reunir.py falso (evals/caso-bloques.json):
no toca PDG, el calendario ni el modelo real.
"""
import ast, json, os, re, stat, subprocess, sys, tempfile
aqui = os.path.dirname(os.path.abspath(__file__))
sc = os.path.join(aqui, "../scripts")
SOLO_LECTURA = {"hoy_resumen", "tareas_listar", "correo_listar", "correo_leer_hilo", "bandeja_listar",
                "minutas_listar", "minuta_leer", "buscar", "leer_registro", "correo_buzones", "tarea_comentarios", "mi_dia_leer"}

# 1. Los argumentos de claude quitan toda herramienta, MCP, settings y skills.
src = open(f"{sc}/auto.py").read()
args = ast.literal_eval(re.search(r"CLAUDE_ARGS = (\[.*?\])\n", src, re.S).group(1).replace("MODELO", "'m'"))
for a, b in [("--tools", ""), ("--setting-sources", "")]:
    assert args[args.index(a) + 1] == b, (a, args)
assert "--strict-mcp-config" in args and "--disable-slash-commands" in args, args
assert not {"--allowedTools", "--allowed-tools", "--dangerously-skip-permissions"} & set(args), args

# 2. Lo que reunir.py/auto.py llaman en PDG es solo lectura; nunca borrador ni envío.
for f in ("reunir.py", "auto.py"):
    t = open(f"{sc}/{f}").read()
    nombres = set(re.findall(r'(?:pdg\.)?call\(\s*"([a-z_]+)"', t)) | set(re.findall(r'\bq\(\s*"([a-z_]+)"', t))
    assert not nombres - SOLO_LECTURA, (f, nombres - SOLO_LECTURA)
    assert not re.search(r"correo_(borrador|enviar|etiquetar)|trabajo_aprobar|pendiente_", t), f

# 3. Corrida completa con falsos.
tmp = tempfile.mkdtemp(prefix="mi-dia-test-")
fake = f"{tmp}/claude"
open(fake, "w").write(f"""#!/usr/bin/env python3
import json, os, sys
open("{tmp}/llamada.json", "a").write(json.dumps({{"args": sys.argv[1:], "auto": os.environ.get("MI_DIA_AUTO"),
  "cfg": os.environ.get("CLAUDE_CONFIG_DIR"), "prompt": sys.stdin.read()}}) + "\\n")
if os.path.exists("{tmp}/falla"): sys.exit(3)
print("# Mi día — prueba\\n\\nplan falso")
""")
reun = f"{tmp}/reunir.py"
open(reun, "w").write(f"""import sys, shutil
shutil.copy("{aqui}/caso-bloques.json", sys.argv[sys.argv.index("--out") + 1])
""")
os.chmod(fake, 0o755)
env = {**os.environ, "MI_DIA_CLAUDE": fake, "MI_DIA_REUNIR": reun, "MI_DIA_ESTADO": f"{tmp}/estado",
       "MI_DIA_SALIDA": f"{tmp}/salida", "CLAUDE_CONFIG_DIR": "/no/debe/pasar"}
env.pop("MI_DIA_FORCE", None)

def corre(*extra, **e):
    return subprocess.run([sys.executable, f"{sc}/auto.py", "--no-notificar", *extra], env={**env, **e},
                          capture_output=True, text=True, timeout=120)

def llamadas():
    p = f"{tmp}/llamada.json"
    return [json.loads(l) for l in open(p)] if os.path.exists(p) else []

r = corre()
assert r.returncode == 0, r.stdout + r.stderr
(out,) = [f for f in os.listdir(f"{tmp}/salida")]
assert stat.S_IMODE(os.stat(f"{tmp}/salida/{out}").st_mode) == 0o600, "salida debe ser 0600"
assert open(f"{tmp}/salida/{out}").read().startswith("# Mi día")
(ll,) = llamadas()
assert ll["args"][ll["args"].index("--tools") + 1] == "" and ll["auto"] == "1", ll["args"]
assert ll["cfg"] is None, "no se hereda CLAUDE_CONFIG_DIR"
assert "NUNCA redactes" in ll["prompt"] and "<datos>" in ll["prompt"]

r = corre()                                   # mismo día: no repite
assert r.returncode == 0 and "ya corrió hoy" in r.stdout and len(llamadas()) == 1, r.stdout
r = corre("--force")                          # --force sí
assert r.returncode == 0 and len(llamadas()) == 2

for m in os.listdir(f"{tmp}/estado"):         # sin restos del JSON de trabajo
    assert not m.startswith("mi-dia-"), m

# 3b. Un plan manual ya existente (no escrito por la rutina) no se pisa: sale <fecha>-auto.md.
hoyf = out[:-3]
os.rename(f"{tmp}/salida/{out}", f"{tmp}/salida/manual.md"); os.rename(f"{tmp}/salida/manual.md", f"{tmp}/salida/{out}")
open(f"{tmp}/estado/propios", "w").close()   # ya no es «propio»: lo escribió otro
os.remove(next(os.path.join(f"{tmp}/estado", m) for m in os.listdir(f"{tmp}/estado") if m.startswith("hecho-")))
antes = open(f"{tmp}/salida/{out}").read()
r = corre()
assert r.returncode == 0 and os.path.exists(f"{tmp}/salida/{hoyf}-auto.md"), r.stdout
assert open(f"{tmp}/salida/{out}").read() == antes, "no debe pisar el plan manual"
os.remove(f"{tmp}/salida/{hoyf}-auto.md"); os.remove(f"{tmp}/estado/propios")
r = corre("--force")                           # sin propios, el destino ya existe y no es suyo: sigue sin pisarlo
assert os.path.exists(f"{tmp}/salida/{hoyf}-auto.md")
os.remove(f"{tmp}/salida/{hoyf}-auto.md"); os.remove(f"{tmp}/estado/propios")
os.remove(f"{tmp}/salida/{out}")
r = corre("--force")
assert os.path.exists(f"{tmp}/salida/{out}") and not os.path.exists(f"{tmp}/salida/{hoyf}-auto.md")
r = corre("--force")                           # y lo suyo sí lo reemplaza
assert not os.path.exists(f"{tmp}/salida/{hoyf}-auto.md")

# 4. Si el modelo falla queda el plan determinista, exit 1 y sin marca (se puede reintentar).
os.remove(next(os.path.join(f"{tmp}/estado", m) for m in os.listdir(f"{tmp}/estado") if m.startswith("hecho-")))
open(f"{tmp}/falla", "w").close()
r = corre()
txt = open(f"{tmp}/salida/{out}").read()
assert r.returncode == 1 and "Resumen del correo no disponible" in txt and "## Bloques de hoy" in txt, (r.stdout, txt)
assert not any(m.startswith("hecho-") for m in os.listdir(f"{tmp}/estado"))
print("OK modo automático: solo lectura, un día una vez, fallback")
