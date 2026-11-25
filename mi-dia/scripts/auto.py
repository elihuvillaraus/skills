#!/usr/bin/env python3
"""«Mi día» automático (LaunchAgent 7:30). SOLO LECTURA: reunir.py + prioridad.py + `claude -p` sin herramientas.

  python3 auto.py [--force] [--no-notificar]

Garantías mecánicas (no dependen de que el modelo obedezca):
  - `claude` corre con `--tools ""`, sin MCP (`--strict-mcp-config`), sin settings/hooks y sin skills: no puede crear
    borradores de correo ni escribir nada. El único archivo que se escribe es ~/Documents/mi-dia/AAAA-MM-DD.md (0600).
  - Un candado y una marca por día evitan dos corridas el mismo día (`--force` o MI_DIA_FORCE=1 las salta).
  - Tiempo duro de 570 s para todo el proceso. Si falla el modelo, queda el plan determinista con el motivo.
Variables: MI_DIA_MODELO (def. haiku), MI_DIA_CLAUDE (binario), MI_DIA_SALIDA (carpeta), MI_DIA_ESTADO (carpeta de estado), MI_DIA_REUNIR (solo pruebas).
"""
import fcntl, json, os, signal, subprocess, sys, tempfile
from datetime import datetime

AQUI = os.path.dirname(os.path.abspath(__file__))
HOME = os.path.expanduser("~")
ESTADO = os.environ.get("MI_DIA_ESTADO", f"{HOME}/Library/Application Support/mi-dia")
SALIDA = os.environ.get("MI_DIA_SALIDA", f"{HOME}/Documents/mi-dia")
CLAUDE = os.environ.get("MI_DIA_CLAUDE", f"{HOME}/.local/bin/claude")
REUNIR = os.environ.get("MI_DIA_REUNIR", f"{AQUI}/reunir.py")  # solo las pruebas lo cambian
MODELO = os.environ.get("MI_DIA_MODELO", "haiku")
LOG = f"{HOME}/Library/Logs/mi-dia.log"
PATH = f"{HOME}/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
HARD = 570  # s; el tope pedido es ~10 min

# Argumentos que garantizan solo lectura. test_auto.py los comprueba.
CLAUDE_ARGS = ["-p", "--tools", "", "--strict-mcp-config", "--setting-sources", "", "--disable-slash-commands",
               "--no-session-persistence", "--model", MODELO]


def log(msg):
    print(f"{datetime.now().isoformat(timespec='seconds')} mi-dia-auto: {msg}", flush=True)


def sh(cmd, timeout, stdin=None, env=None, cwd=None):
    """Corre y mata el grupo de procesos al vencer. Devuelve (código, stdout, stderr)."""
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE if stdin is not None else subprocess.DEVNULL,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env, cwd=cwd,
                         start_new_session=True)
    try:
        out, err = p.communicate(stdin, timeout=timeout)
        return p.returncode, out, err
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        p.communicate()
        return None, "", f"tiempo agotado ({timeout} s)"


def notificar(texto):
    t = texto.replace("\\", "\\\\").replace('"', "'")
    try:
        r = subprocess.run(["osascript", "-e", f'display notification "{t}" with title "Mi día"'],
                           capture_output=True, text=True, timeout=15)
        log("notificación enviada" if r.returncode == 0 else f"notificación falló: {r.stderr.strip()[-150:]}")
    except subprocess.TimeoutExpired:
        log("notificación sin respuesta (15 s)")


def destino_seguro(hoy):
    """~/Documents/mi-dia/<hoy>.md, salvo que ya exista uno que no escribió esta rutina (el plan manual del dueño):
    entonces <hoy>-auto.md. Así nunca se pisa el plan manual, y macOS (que pide permiso de Documentos para
    reemplazar archivos de otro proceso, bloqueando sin ventana) no puede colgar la corrida."""
    propios = f"{ESTADO}/propios"
    mios = open(propios).read().split("\n") if os.path.exists(propios) else []
    d = f"{SALIDA}/{hoy}.md"
    return d if (not os.path.exists(d) or d in mios) else f"{SALIDA}/{hoy}-auto.md"


def registrar_propio(d):
    with open(f"{ESTADO}/propios", "a") as f:
        f.write(d + "\n")


def escribir(path, texto):
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".mi-dia-")
    with os.fdopen(fd, "w") as f:
        f.write(texto)
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)


def determinista(hoy, plan, agenda, motivo):
    L = [f"# Mi día — {hoy}", "", f"_Resumen del correo no disponible: {motivo}. Solo el plan de tiempo._", "",
         "## Bloques de hoy"]
    for b in plan.get("bloques", []):
        L.append(f"- {b['inicio']}–{b['fin']} {b.get('titulo', b['id'])} ({b.get('cuadrante', '')})")
    if plan.get("sin_hueco"):
        L.append(f"- Sin hueco hoy: {', '.join(str(x.get('titulo', x) if isinstance(x, dict) else x) for x in plan['sin_hueco'])}")
    if agenda.get("aviso"):
        L += ["", f"Calendario ({agenda.get('fuente')}): {agenda['aviso']}"]
    return "\n".join(L) + "\n"


def main():
    force = "--force" in sys.argv or os.environ.get("MI_DIA_FORCE") == "1"
    notif = "--no-notificar" not in sys.argv
    signal.signal(signal.SIGALRM, lambda *_: (log(f"tiempo duro de {HARD} s: abortado"), os._exit(124)))
    signal.alarm(HARD)
    hoy = datetime.now().strftime("%Y-%m-%d")
    os.makedirs(ESTADO, mode=0o700, exist_ok=True)
    lock = open(f"{ESTADO}/lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        log("otra corrida en curso: salgo")
        return 0
    marca = f"{ESTADO}/hecho-{hoy}"
    if os.path.exists(marca) and not force:
        log(f"ya corrió hoy ({hoy}): salgo")
        return 0

    env = {"HOME": HOME, "PATH": PATH, "USER": os.environ.get("USER", ""), "LANG": "es_MX.UTF-8", "MI_DIA_AUTO": "1"}
    run = tempfile.mkdtemp(prefix="mi-dia-", dir=ESTADO)
    os.chmod(run, 0o700)
    datos, plan_f = f"{run}/reunir.json", f"{run}/plan.json"
    destino = destino_seguro(hoy)
    try:
        log("reuniendo datos (solo lectura)")
        c, _, e = sh([sys.executable, REUNIR, "--out", datos], 200, env=env)
        if c != 0:
            raise RuntimeError(f"reunir.py falló: {e.strip()[-300:]}")
        c, out, e = sh([sys.executable, f"{AQUI}/prioridad.py", datos], 40, env=env)
        if c != 0:
            raise RuntimeError(f"prioridad.py falló: {e.strip()[-300:]}")
        plan = json.loads(out)
        reunido = json.load(open(datos))
        agenda = reunido.get("agenda", {})
        log(f"calendario: {agenda.get('fuente')} {agenda.get('aviso') or ''}".strip())

        prompt = (open(f"{AQUI}/auto-prompt.md").read() + f"\nFecha: {hoy}\n\n<datos>\n<plan>\n"
                  + json.dumps(plan, ensure_ascii=False) + "\n</plan>\n<reunido>\n"
                  + json.dumps(reunido, ensure_ascii=False) + "\n</reunido>\n</datos>\n")
        log(f"resumiendo con claude ({MODELO}, sin herramientas)")
        os.makedirs(f"{ESTADO}/cwd", mode=0o700, exist_ok=True)
        c, md, e = sh([CLAUDE, *CLAUDE_ARGS], 330, stdin=prompt, env=env, cwd=f"{ESTADO}/cwd")
        md = md.strip()
        if md.startswith("```"):
            md = md.strip("`").removeprefix("markdown").strip()
        if c != 0 or not md.startswith("#"):
            motivo = f"claude {('falló: ' + e.strip()[-200:]) if c != 0 else 'no devolvió un plan'}"
            log(motivo)
            escribir(destino, determinista(hoy, plan, agenda, motivo))
            registrar_propio(destino)
            if notif:
                notificar(f"Plan sin resumen del correo: {destino}")
            return 1
        escribir(destino, md + "\n")
        registrar_propio(destino)
        escribir(marca, datetime.now().isoformat() + "\n")
        log(f"listo: {destino}")
        if notif:
            notificar(f"Tu plan de hoy está en {destino}")
        return 0
    except Exception as ex:  # noqa: BLE001
        log(f"error: {ex}")
        if notif:
            notificar(f"Falló: {str(ex)[:120]}. Log: ~/Library/Logs/mi-dia.log")
        return 1
    finally:
        for f in os.listdir(run):
            os.remove(f"{run}/{f}")
        os.rmdir(run)


if __name__ == "__main__":
    sys.exit(main())
