#!/usr/bin/env python3
"""Profilaxis de recursos: lo que se prende se apaga, lo que se crea se borra al terminar.

Orden del dueño (5-dic-2026): límite de worktrees y cierre automático al integrarlos; una sola instancia local
de desarrollo por proyecto, compartida por todos los agentes; la misma lógica para imágenes, contenedores,
volúmenes y caché de Docker. Topes y listas en un solo archivo: ~/.config/profilaxis/limites.json.

Puntos de entrada (todos llaman a este módulo):
  dev-local up|status|url|down          (~/.local/bin/dev-local)
  docker …                              (~/.local/bin/docker, shim: etiqueta, topes, nada de producción)
  recursos docker estado|podar|cerrar-tarea|volumenes
  recursos profilaxis mantener [--aplicar]   (launchd agency.marketinc.profilaxis, cada hora)
  git: post-checkout (tope de worktrees) y post-merge (cierra los integrados), vía ~/.config/git/hooks/_profilaxis
Solo biblioteca estándar; compatible con Python 3.9.
"""
import calendar
import fcntl
import fnmatch
import hashlib
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import resource_worktrees as wt  # noqa: E402

DEFAULTS = {
    "worktrees": {"max_global": 50, "max_por_repo": 12, "min_libre_gb": 60, "ramas_integracion": {}},
    "docker": {
        "max_imagenes": 60, "max_contenedores": 40, "max_volumenes": 100, "max_cache_gb": 20,
        "detenidos_horas": 1, "imagenes_horas": 24, "cache_horas": 72, "volumenes_dias": 7,
        # Nunca se podan aunque estén detenidos: tienen su propio ciclo de vida (gate de ATENEA, bases locales).
        "protegidos": ["atenea-clickhouse", "atenea-mlops-*", "*-ci-*", "speechlytics-db*", "buildx_buildkit_*"],
        # Se construyen en Blacksmith, nunca en la Mac.
        "produccion": ["registry.digitalocean.com/*", "*.dkr.ecr.*", "ghcr.io/*",
                       "*/web-node", "*/migrate", "*/ingestion", "*/mcp-ciencia", "*/marca-pc"],
        "negar_amd64": True,
        "sesion_pendientes": None,
    },
    "turno": {
        # Trabajo pesado (cargo build/test, docker build, xcodebuild, maestro): plazas a la vez, y solo arranca
        # con la carga de 1 min por debajo de carga_max_por_nucleo × núcleos y sin presión de memoria crítica.
        "max_simultaneos": 2, "carga_max_por_nucleo": 1.5, "espera_max_s": 3600, "cargo_jobs": 8,
        "simuladores_inactivos_min": 60,
    },
    # Cola de pruebas (test-safe / recursos ejecutar, en recursos.py queue_settings): plazas pesadas a la vez y
    # --maxWorkers de Vitest por plaza. 8-dic-2026: con una sola plaza 7 hilos esperaron 20-50 min.
    "pruebas": {"plazas": 4, "workers_por_plaza": 2},
    "dev_local": {
        "proyectos": {"atenea": {"comando": "deploy/local-real/arrancar.sh", "puerto": 3100}},
        "espera_s": 240, "huerfanos_minutos": 30,
    },
}
LABEL_P, LABEL_T = "profilaxis.proyecto", "profilaxis.tarea"


def home():
    return Path(os.environ.get("HOME", str(Path.home())))


def config_path():
    return Path(os.environ.get("PROFILAXIS_CONFIG") or home() / ".config/profilaxis/limites.json")


def state_dir():
    d = Path(os.environ.get("PROFILAXIS_ESTADO") or home() / ".local/state/profilaxis")
    d.mkdir(parents=True, exist_ok=True)
    return d


def config():
    cfg = json.loads(json.dumps(DEFAULTS))
    try:
        user = json.loads(config_path().read_text())
    except (OSError, ValueError):
        user = {}
    for k, v in user.items():
        if isinstance(v, dict) and isinstance(cfg.get(k), dict):
            cfg[k].update(v)
        else:
            cfg[k] = v
    return cfg


def log(msg):
    with open(state_dir() / "profilaxis.log", "a") as f:
        f.write(time.strftime("%Y-%m-%dT%H:%M:%S ") + msg + "\n")


def git(path, *args, timeout=20):
    r = subprocess.run(["git", "-C", str(path), *args], capture_output=True, text=True, timeout=timeout)
    return r.stdout.strip() if r.returncode == 0 else None


def repo_of(path):
    common = git(path, "rev-parse", "--path-format=absolute", "--git-common-dir")
    return Path(common).parent if common else None


def project_name(path):
    repo = repo_of(path)
    return (repo or Path(path).resolve()).name.lower()


def branch_of(path):
    b = git(path, "rev-parse", "--abbrev-ref", "HEAD")
    return None if b in (None, "HEAD", "main", "master") else b


# ---------------------------------------------------------------- worktrees ----------------------------------

def wt_count(repo):
    out = git(repo, "worktree", "list", "--porcelain") or ""
    return max(0, sum(1 for l in out.splitlines() if l.startswith("worktree ")) - 1)


def wt_caps(path):
    """(en_repo, global, max_repo, max_global). Global: repos de RECURSOS_WT_ROOTS (~/Docs/SaaS).
    global es None si el repo está fuera de esas raíces (repos temporales de pruebas): ahí solo rige el tope por repo."""
    c = config()["worktrees"]
    repo = repo_of(path)
    known = wt.repos()
    here = wt_count(repo) if repo else 0
    inside = bool(repo) and str(repo.resolve()) in {str(r.resolve()) for r in known}
    total = sum(wt_count(r) for r in known) if inside else None
    return here, total, int(c["max_por_repo"]), int(c["max_global"])


def wt_over(path, creating):
    """Motivos por los que no cabe un worktree. creating=True: antes de crearlo (pre); False: ya existe (post)."""
    here, total, max_repo, max_global = wt_caps(path)
    extra = 1 if creating else 0
    why = []
    free = shutil.disk_usage("/System/Volumes/Data" if os.path.isdir("/System/Volumes/Data") else "/").free / 1e9
    if free < float(config()["worktrees"]["min_libre_gb"]):
        why.append(f"quedan {free:.0f} GB libres (mínimo {config()['worktrees']['min_libre_gb']})")
    if here + extra > max_repo:
        why.append(f"el repo tendría {here + extra} worktrees (tope {max_repo})")
    if total is not None and total + extra > max_global:
        why.append(f"habría {total + extra} worktrees en total (tope {max_global})")
    return why


def wt_fresh(path):
    """post-checkout de `git worktree add`: si el nuevo pasa los topes, se quita (está recién creado y limpio)."""
    path = str(Path(path).resolve())
    if git(path, "rev-parse", "--git-dir") == git(path, "rev-parse", "--git-common-dir"):
        return 0  # checkout principal o clon: no es un worktree enlazado
    why = wt_over(path, creating=False)
    if not why:
        return 0
    repo = repo_of(path)
    r = subprocess.run(["git", "-C", str(repo), "worktree", "remove", path], capture_output=True, text=True)
    removed = "quitado" if r.returncode == 0 else f"no se pudo quitar ({r.stderr.strip()})"
    sys.stderr.write(f"profilaxis: worktree {path} {removed}: " + "; ".join(why) + ". Cierra los integrados "
                     "(`recursos profilaxis worktrees --aplicar`), archiva los viejos (`recursos worktrees archivar <ruta>`) "
                     f"o reutiliza el de la tarea. Topes en {config_path()}.\n")
    log(f"worktree negado {path}: {'; '.join(why)}; {removed}")
    return 1


def integration_refs(repo):
    cfg = config()["worktrees"]["ramas_integracion"]
    refs = [wt.main_ref(repo)] + list(cfg.get(repo.name, []))
    return [r for r in refs if r]


FRESH_H = 24
WORK = ("commit", "merge", "rebase", "cherry-pick", "pull", "revert")


def had_own_work(path, branch):
    """¿Se hizo trabajo en esta rama? Lo dice su reflog: commit, merge, rebase… (no solo «branch: Created»)."""
    out = git(path, "reflog", "show", "--format=%gs", f"refs/heads/{branch}") or ""
    return any(l.split(":", 1)[0].split(" ")[0] in WORK for l in out.splitlines())


def wt_age_h(path):
    gitdir = git(path, "rev-parse", "--absolute-git-dir")
    try:
        st = os.stat(gitdir)
        born = getattr(st, "st_birthtime", st.st_ctime)
    except (OSError, TypeError):
        return 0
    return (time.time() - born) / 3600


def wt_close_integrated(selected=None, apply=False, fetch=False):
    """Cierra los worktrees `cerrable` cuyo HEAD está integrado en main o en la rama de integración del repo.
    Más estricto que `cerrable` (que acepta HEAD empujado a cualquier rama remota). Nunca --force."""
    out = []
    cwds = wt.process_cwds()
    for repo in wt.repos(selected):
        if fetch and wt_count(repo):
            subprocess.run(["git", "-C", str(repo), "fetch", "--quiet", "--prune", "origin"],
                           capture_output=True, timeout=60)
        refs = integration_refs(repo)
        for row in wt.inspect(repo, cwds):
            if row["clase"] == "huerfano":
                if apply:
                    subprocess.run(["git", "-C", str(repo), "worktree", "prune"], capture_output=True)
                out.append(f"podado registro huérfano {row['path']}")
                continue
            if row["clase"] != "cerrable" or row["branch"] == "(detached)":
                continue
            if not any(wt.merged(row["path"], ref) for ref in refs):
                continue
            if not had_own_work(row["path"], row["branch"]) and wt_age_h(row["path"]) < FRESH_H:
                continue  # recién creado y sin commits propios: su HEAD está en main, pero la tarea apenas empieza
            if not apply:
                out.append(f"cerraría {row['path']} ({row['branch']} integrado)")
                continue
            try:
                try:
                    out.append(wt.close(row["path"]))
                except ValueError:
                    # Ignorados no generados (.env.local…): se archivan como hace `recursos worktrees archivar`
                    # (ref refs/archivo/… y copia de ignorados; `recursos worktrees restaurar` lo devuelve).
                    out.append(wt.archive(row["path"]))
                log(f"worktree cerrado {row['path']} ({row['branch']}): {out[-1]}")
                out.extend(docker_close_task(repo.name.lower(), row["branch"], apply=True))
            except (ValueError, subprocess.CalledProcessError) as e:
                out.append(f"sin cerrar {row['path']}: {e}")
    return out


# ---------------------------------------------------------------- docker -------------------------------------

DOCKER_CANDIDATES = ["/usr/local/bin/docker", "/opt/homebrew/bin/docker", str(home() / ".docker/bin/docker"),
                     "/Applications/Docker.app/Contents/Resources/bin/docker"]
GLOBAL_OPTS_VALUE = {"--config", "-c", "--context", "-H", "--host", "-l", "--log-level",
                     "--tlscacert", "--tlscert", "--tlskey"}


def real_docker():
    env = os.environ.get("PROFILAXIS_DOCKER_REAL")
    if env:
        return env
    for c in DOCKER_CANDIDATES:
        if os.access(c, os.X_OK):
            return c
    return "docker"


def dk(*args, timeout=60):
    r = subprocess.run([real_docker(), *args], capture_output=True, text=True, timeout=timeout)
    return r.stdout if r.returncode == 0 else None


def split_global(argv):
    """['--context','x','build','.'] -> (['--context','x'], ['build','.'])."""
    i = 0
    while i < len(argv) and argv[i].startswith("-"):
        a = argv[i]
        i += 2 if a in GLOBAL_OPTS_VALUE else 1
    return argv[:i], argv[i:]


def opt_values(args, *names):
    vals = []
    for i, a in enumerate(args):
        for n in names:
            if a == n and i + 1 < len(args):
                vals.append(args[i + 1])
            elif a.startswith(n + "=") and n.startswith("--"):
                vals.append(a.split("=", 1)[1])
            elif n.startswith("-") and not n.startswith("--") and a.startswith(n) and len(a) > len(n):
                vals.append(a[len(n):])  # -tfoo
    return vals


def is_production_ref(ref, patterns):
    ref = ref.strip().lower()
    name = ref.rsplit("@", 1)[0]
    if re.search(r":[^/]+$", name):
        name = name.rsplit(":", 1)[0]
    return any(fnmatch.fnmatch(name, p) or fnmatch.fnmatch(ref, p) for p in patterns)


def build_kind(rest):
    """Índice donde terminan las palabras del subcomando de build, o None si no es un build."""
    if not rest:
        return None
    if rest[0] == "build":
        return 1
    if rest[0] in ("buildx", "image", "builder") and len(rest) > 1 and rest[1] in ("build", "b"):
        return 2
    return None


def production_violation(argv, cfg=None):
    """Motivo si este `docker …` construye, etiqueta o sube una imagen de producción; si no, None."""
    d = (cfg or config())["docker"]
    _, rest = split_global(argv)
    if not rest:
        return None
    pats = [p.lower() for p in d["produccion"]]
    k = build_kind(rest)
    if k is not None:
        args = rest[k:]
        tags = opt_values(args, "-t", "--tag")
        bad = [t for t in tags if is_production_ref(t, pats)]
        if bad:
            return f"construye la imagen de producción {bad[0]}"
        plats = ",".join(opt_values(args, "--platform"))
        if d.get("negar_amd64") and "linux/amd64" in plats:
            return "construye para linux/amd64 (destino de producción)"
        if "--push" in args or any("type=registry" in o for o in opt_values(args, "--output", "-o")):
            return "sube la imagen a un registro"
        return None
    if (rest[:2] == ["buildx", "bake"] or rest[0] == "compose") and "--push" in rest:
        return "sube imágenes a un registro (bake/compose --push)"
    if rest[0] == "push" or (rest[0] == "image" and rest[1:2] == ["push"]):
        refs = [a for a in rest[1 if rest[0] == "push" else 2:] if not a.startswith("-")]
        if any(is_production_ref(r, pats) for r in refs):
            return f"sube {refs[0]} a un registro de producción"
    if rest[0] == "tag" or (rest[0] == "image" and rest[1:2] == ["tag"]):
        refs = [a for a in rest[1 if rest[0] == "tag" else 2:] if not a.startswith("-")]
        if len(refs) >= 2 and is_production_ref(refs[1], pats):
            return f"etiqueta como imagen de producción {refs[1]}"
    return None


def volume_delete_violation(argv):
    """Los volúmenes pueden tener datos: solo se borran desde la lista que decide el dueño."""
    _, rest = split_global(argv)
    if rest[:2] in (["volume", "rm"], ["volume", "remove"], ["volume", "prune"]) or \
            (rest[:2] == ["system", "prune"] and "--volumes" in rest):
        return ("borra volúmenes, que pueden tener datos. Nunca sin listarlos: `recursos docker volumenes` los lista y el "
                "dueño decide en un solo pendiente; se borran con `recursos docker volumenes borrar --lista <archivo>`")
    return None


def task_labels(cwd):
    """Etiquetas de proyecto y tarea para lo que nace aquí. Tarea: PROFILAXIS_TAREA o la rama (salvo main)."""
    if not repo_of(cwd):
        return {}
    labels = {LABEL_P: project_name(cwd)}
    tarea = os.environ.get("PROFILAXIS_TAREA") or branch_of(cwd)
    if tarea:
        labels[LABEL_T] = tarea
    return labels


def inject_labels(argv, labels):
    """Inserta --label tras el subcomando (build, run, create, volume create…) si aún no van."""
    glob, rest = split_global(argv)
    if not labels or not rest:
        return argv
    k = build_kind(rest)
    if k is None:
        if rest[0] in ("run", "create"):
            k = 1
        elif rest[0] == "container" and rest[1:2] in (["run"], ["create"]):
            k = 2
        elif rest[0] == "volume" and rest[1:2] == ["create"]:
            k = 2
        else:
            return argv
    have = " ".join(rest)
    extra = []
    for key, val in labels.items():
        if key + "=" not in have:
            extra += ["--label", f"{key}={val}"]
    return glob + rest[:k] + extra + rest[k:]


def creation_kind(rest):
    if build_kind(rest) is not None:
        return "build"
    if rest[:1] in (["run"], ["create"]) or (rest[:1] == ["container"] and rest[1:2] in (["run"], ["create"])):
        return "contenedor"
    if rest[:2] == ["volume", "create"]:
        return "volumen"
    return None


def protected(name, cfg):
    return any(fnmatch.fnmatch(name, p) for p in cfg["docker"]["protegidos"])


def cached_state():
    try:
        return json.loads((state_dir() / "docker-estado.json").read_text())
    except (OSError, ValueError):
        return {}


def cap_violation(argv, cfg=None):
    """Motivo si crear esto rebasa un tope de Docker. Cuenta en vivo (rápido); la caché, del último `estado`."""
    cfg = cfg or config()
    d = cfg["docker"]
    glob, rest = split_global(argv)
    kind = creation_kind(rest)
    if not kind or "--help" in rest or "-h" in rest[:3]:
        return None
    dk_ = lambda *a, **k: dk(*glob, *a, **k)  # mismo --context/-H que el comando
    if kind == "build":
        n = len(set((dk_("images", "-q", timeout=10) or "").split()))
        if n >= d["max_imagenes"]:
            return f"hay {n} imágenes (tope {d['max_imagenes']})"
        gb = (cached_state().get("cache_gb") or 0)
        if gb > d["max_cache_gb"]:
            return f"la caché de build ocupa {gb:.1f} GB (tope {d['max_cache_gb']})"
    if kind == "contenedor":
        args = rest[1:]
        names = opt_values(args, "--name")
        if "--rm" in args or (names and protected(names[0], cfg)):
            return None
        rows = [l.split("\t") for l in (dk_("ps", "-a", "--format", "{{.Names}}", timeout=10) or "").splitlines()]
        n = sum(1 for r in rows if r and r[0] and not protected(r[0], cfg))
        if n >= d["max_contenedores"]:
            return f"hay {n} contenedores no protegidos (tope {d['max_contenedores']})"
    if kind == "volumen":
        existing = set((dk_("volume", "ls", "-q", timeout=10) or "").split())
        named = [a for a in rest[2:] if not a.startswith("-") and "=" not in a]
        if named and named[-1] in existing:
            return None  # ya existe: no crece
        n = len(existing)
        if n >= d["max_volumenes"]:
            return f"hay {n} volúmenes (tope {d['max_volumenes']})"
    return None


def docker_shim(argv):
    """~/.local/bin/docker: niega producción y topes, etiqueta lo creado y ejecuta el docker real."""
    real = real_docker()
    try:
        cfg = config()
        bad = production_violation(argv, cfg)
        if bad:
            sys.stderr.write(f"profilaxis: docker negado: {bad}. Las imágenes de producción se construyen y suben "
                             "en Blacksmith (workflow del repo), nunca en la Mac. Lista en "
                             f"{config_path()} (docker.produccion).\n")
            log(f"docker negado ({bad}): {' '.join(argv)[:300]}")
            return 1
        vol = volume_delete_violation(argv)
        if vol:
            sys.stderr.write(f"profilaxis: docker negado: {vol}.\n")
            log(f"docker volúmenes negado: {' '.join(argv)[:300]}")
            return 1
        over = cap_violation(argv, cfg)
        if over:
            sys.stderr.write(f"profilaxis: docker negado: {over}. Libera primero: `recursos docker podar --aplicar` "
                             "(contenedores detenidos, imágenes sin uso, caché vieja; nunca volúmenes ni protegidos). "
                             f"Topes en {config_path()}.\n")
            log(f"docker tope ({over}): {' '.join(argv)[:300]}")
            return 1
        argv = inject_labels(argv, task_labels(os.getcwd()))
        queued = creation_kind(split_global(argv)[1]) == "build" and "--help" not in argv
    except Exception as e:  # el shim nunca rompe docker por un error propio
        log(f"shim error {e!r}")
        queued = False
    if queued:
        return turno([real] + argv)  # docker build/buildx: espera capacidad y plaza del turno pesado
    os.execv(real, [real] + argv)


def labels_of(raw):
    if isinstance(raw, dict):
        return raw
    out = {}
    for part in (raw or "").split(","):
        if "=" in part:
            k, v = part.split("=", 1)
            out[k] = v
    return out


def parse_docker_time(s):
    """'2026-12-04 10:11:12 -0600 CST' o '2026-11-20T19:45:12Z' -> epoch. Sin zona: hora local."""
    m = re.match(r"(\d{4}-\d\d-\d\d)[ T](\d\d:\d\d:\d\d)(?:\.\d+)?\s*(Z|[+-]\d\d:?\d\d)?", (s or "").strip())
    if not m:
        return None
    st = time.strptime(m.group(1) + " " + m.group(2), "%Y-%m-%d %H:%M:%S")
    off = m.group(3)
    if not off:
        return time.mktime(st)
    t = calendar.timegm(st)
    if off != "Z":
        sign = 1 if off[0] == "+" else -1
        t -= sign * (int(off[1:3]) * 3600 + int(off[-2:]) * 60)
    return t


def jlines(text):
    return [json.loads(l) for l in (text or "").splitlines() if l.strip()]


def docker_inventory():
    cont = jlines(dk("ps", "-a", "--no-trunc", "--format", "{{json .}}"))
    stopped = [c["ID"] for c in cont if c.get("State") not in ("running", "paused", "restarting")]
    finished = {}
    for i in range(0, len(stopped), 50):
        for line in (dk("inspect", "--format", "{{.Id}} {{.State.FinishedAt}}", *stopped[i:i + 50]) or "").splitlines():
            cid, _, fin = line.partition(" ")
            finished[cid] = fin
    for c in cont:
        c["FinishedAt"] = finished.get(c["ID"])
    df = json.loads(dk("system", "df", "-v", "--format", "json", timeout=120) or "{}")
    vols = {v["Name"]: v for v in df.get("Volumes") or []}
    names = list(vols)
    created = {}
    for i in range(0, len(names), 50):
        for v in json.loads(dk("volume", "inspect", *names[i:i + 50]) or "[]"):
            created[v["Name"]] = v.get("CreatedAt")
    for n, v in vols.items():
        v["CreatedAt"] = created.get(n)
    return {"contenedores": cont, "volumenes": list(vols.values()), "imagenes": df.get("Images") or []}


def size_bytes(s):
    m = re.match(r"([\d.]+)\s*([kKMGT]?B)", str(s or ""))
    if not m:
        return 0
    mult = {"B": 1, "kB": 1e3, "KB": 1e3, "MB": 1e6, "GB": 1e9, "TB": 1e12}[m.group(2)]
    return int(float(m.group(1)) * mult)


def plan_prune(inv, cfg, now=None):
    """Plan puro: contenedores detenidos (no protegidos, con N horas) y volúmenes sin contenedor de N días."""
    now = now or time.time()
    d = cfg["docker"]
    rm, keep = [], []
    for c in inv["contenedores"]:
        name = c.get("Names", "")
        if c.get("State") in ("running", "paused", "restarting"):
            continue
        if protected(name, cfg):
            keep.append(name)
            continue
        fin = c.get("FinishedAt") or ""
        ts = parse_docker_time(fin) if fin and not fin.startswith("0001") else parse_docker_time(c.get("CreatedAt"))
        if ts and now - ts < d["detenidos_horas"] * 3600:
            keep.append(name)
            continue
        rm.append({"id": c.get("ID"), "nombre": name, "imagen": c.get("Image"), "estado": c.get("Status")})
    pend = []
    for v in inv["volumenes"]:
        if str(v.get("Links")) not in ("0", "N/A", ""):
            continue
        ts = parse_docker_time(v.get("CreatedAt"))
        if ts and now - ts < d["volumenes_dias"] * 86400:
            continue
        pend.append({"nombre": v["Name"], "tamano": v.get("Size"), "creado": v.get("CreatedAt"),
                     "proyecto": labels_of(v.get("Labels")).get("com.docker.compose.project")
                     or labels_of(v.get("Labels")).get(LABEL_P)})
    return {"contenedores": rm, "protegidos_detenidos": keep, "volumenes_pendientes": pend}


def df_summary():
    return (dk("system", "df", timeout=120) or "").strip()


def docker_prune(apply=False):
    cfg = config()
    d = cfg["docker"]
    inv = docker_inventory()
    plan = plan_prune(inv, cfg)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    lista = state_dir() / f"podar-{stamp}.json"
    images_before = [{"repo": i.get("Repository"), "tag": i.get("Tag"), "id": i.get("ID"), "tamano": i.get("Size"),
                      "contenedores": i.get("Containers")} for i in inv["imagenes"]]
    report = {"plan": plan, "imagenes_antes": images_before, "df_antes": df_summary()}
    lista.write_text(json.dumps(report, indent=1, ensure_ascii=False))
    out = [f"Lista previa: {lista}",
           f"Contenedores detenidos a borrar: {len(plan['contenedores'])} (protegidos detenidos: {len(plan['protegidos_detenidos'])})"]
    if apply:
        ids = [c["id"] for c in plan["contenedores"]]
        for i in range(0, len(ids), 50):
            subprocess.run([real_docker(), "rm", *ids[i:i + 50]], capture_output=True)  # sin -f ni -v
        r = subprocess.run([real_docker(), "image", "prune", "-a", "-f", "--filter", f"until={d['imagenes_horas']}h"],
                           capture_output=True, text=True)
        out.append("Imágenes sin uso: " + (r.stdout.strip().splitlines() or ["?"])[-1])
        r = subprocess.run([real_docker(), "builder", "prune", "-f", "--filter", f"until={d['cache_horas']}h"],
                           capture_output=True, text=True)
        out.append("Caché vieja: " + (r.stdout.strip().splitlines() or ["?"])[-1])
        r = subprocess.run([real_docker(), "builder", "prune", "-f", "--max-used-space", f"{d['max_cache_gb']}gb"],
                           capture_output=True, text=True)
        out.append("Caché al tope: " + (r.stdout.strip().splitlines() or ["?"])[-1])
        log("docker podar: " + "; ".join(out[1:]))
    out.extend(volumes_pending(plan["volumenes_pendientes"], notify=apply))
    docker_status(write=True)
    return out


def docker_status(write=False):
    df = json.loads("[" + ",".join((dk("system", "df", "--format", "{{json .}}", timeout=120) or "").splitlines()) + "]")
    rows = {r.get("Type"): r for r in df}
    st = {"medido": time.strftime("%Y-%m-%dT%H:%M:%S"),
          "imagenes": int((rows.get("Images") or {}).get("TotalCount") or 0),
          "contenedores": int((rows.get("Containers") or {}).get("TotalCount") or 0),
          "volumenes": int((rows.get("Local Volumes") or {}).get("TotalCount") or 0),
          "cache_gb": size_bytes((rows.get("Build Cache") or {}).get("Size")) / 1e9}
    if write:
        (state_dir() / "docker-estado.json").write_text(json.dumps(st))
    return st


def volumes_pending(pend, notify=False):
    """Lista de volúmenes sin contenedor para el dueño; un solo aviso por conjunto nuevo (nunca uno por uno)."""
    f = state_dir() / "volumenes-pendientes.json"
    try:
        prev = json.loads(f.read_text())
    except (OSError, ValueError):
        prev = {}
    names = sorted(v["nombre"] for v in pend)
    notified = set(prev.get("avisados") or [])
    data = {"generado": time.strftime("%Y-%m-%dT%H:%M:%S"), "volumenes": pend, "avisados": sorted(notified),
            "aviso": prev.get("aviso")}
    out = [f"Volúmenes sin contenedor con {config()['docker']['volumenes_dias']}+ días: {len(names)} (lista: {f})"]
    new = [n for n in names if n not in notified]
    if notify and new:
        # Dentro de una sesión de Ghostex el aviso va a su lista (o a la de su coordinador); fuera (launchd), a la
        # sesión configurada. Ghostex niega --session desde otra sesión.
        sess = None if os.environ.get("GHOSTEX_SESSION_ID") else config()["docker"].get("sesion_pendientes")
        snap = state_dir() / f"volumenes-aviso-{time.strftime('%Y%m%d-%H%M%S')}.json"
        snap.write_text(json.dumps({"volumenes": pend}, indent=1, ensure_ascii=False))  # lo aprobado no cambia después
        total = sum(size_bytes(v.get("tamano")) for v in pend) / 1e9
        top = sorted(pend, key=lambda v: -size_bytes(v.get("tamano")))[:15]
        detail = (f"Docker tiene {len(names)} volúmenes sin ningún contenedor ({total:.1f} GB). Pueden tener datos; "
                  "nada se borra sin tu respuesta. «Borrar» los quita todos (se verifica uno por uno que sigan sin uso); "
                  "«Conservar» no toca nada y no vuelve a preguntar por estos.\n\nLos más grandes:\n" +
                  "\n".join(f"- {v['nombre'][:40]} · {v.get('tamano')} · {v.get('proyecto') or 'sin proyecto'}" for v in top) +
                  f"\n\nLista completa (fija para este aviso): {snap}")
        cmd = ["ghostex", "needs-you", "add", f"Decide qué hacer con {len(names)} volúmenes de Docker sin contenedor",
               "--detail", detail, "--answer", f"Borrar los {len(names)}", "--answer", "Conservar",
               "--command", f"recursos docker volumenes borrar --lista {snap}"]
        if sess:
            cmd += ["--session", sess]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode == 0:
            if prev.get("aviso"):  # el aviso nuevo (con la lista completa) sustituye al anterior: uno solo vivo
                drop = ["ghostex", "needs-you", "drop", prev["aviso"]] + (["--session", sess] if sess else [])
                subprocess.run(drop, capture_output=True, text=True)
            m = re.search(r"\bQ\d+\b", r.stdout)
            data["aviso"] = m.group(0) if m else None
            data["avisados"] = sorted(notified | set(names))
            out.append("Aviso enviado al dueño: " + r.stdout.strip()[:120])
        else:
            out.append("Aviso no enviado (" + (r.stderr.strip() or r.stdout.strip())[:160] + "); la lista queda en el archivo.")
    f.write_text(json.dumps(data, indent=1, ensure_ascii=False))
    return out


def volumes_delete(lista):
    data = json.loads(Path(lista).read_text())
    dangling = set((dk("volume", "ls", "-q", "--filter", "dangling=true") or "").split())
    out = []
    for v in data.get("volumenes") or []:
        n = v["nombre"]
        if n not in dangling:
            out.append(f"se conserva {n}: ya no está sin uso o no existe")
            continue
        r = subprocess.run([real_docker(), "volume", "rm", n], capture_output=True, text=True)
        out.append(f"borrado {n}" if r.returncode == 0 else f"no se borró {n}: {r.stderr.strip()}")
    log("volumenes borrar: " + "; ".join(out)[:500])
    return out


def docker_close_task(proyecto, tarea, apply=False):
    """Al cerrar una tarea: borra sus contenedores detenidos e imágenes; sus volúmenes van a la lista del dueño."""
    f = ["--filter", f"label={LABEL_P}={proyecto}", "--filter", f"label={LABEL_T}={tarea}"]
    out = []
    try:
        conts = jlines(dk("ps", "-a", *f, "--format", "{{json .}}", timeout=20))
    except Exception:
        return []
    cfg = config()
    for c in conts:
        if protected(c.get("Names", ""), cfg):
            out.append(f"docker: {c['Names']} es protegido; no se toca")
        elif c.get("State") == "running":
            out.append(f"docker: {c['Names']} sigue corriendo (tarea {tarea}); no se toca")
        elif apply:
            subprocess.run([real_docker(), "rm", c["ID"]], capture_output=True)
            out.append(f"docker: contenedor {c['Names']} borrado")
    for img in (dk("images", "-q", *f, timeout=20) or "").split():
        if apply and subprocess.run([real_docker(), "rmi", img], capture_output=True).returncode == 0:
            out.append(f"docker: imagen {img} borrada")
    vols = (dk("volume", "ls", "-q", *f, timeout=20) or "").split()
    if vols:
        out.append(f"docker: volúmenes de la tarea {tarea} a la lista del dueño: {', '.join(vols)}")
        log(f"tarea {proyecto}/{tarea} cerrada; volúmenes pendientes: {vols}")
    return out


# ---------------------------------------------------------------- dev-local ----------------------------------

def registry_dir():
    d = Path(os.environ.get("DEV_INSTANCIAS_DIR") or home() / ".config/dev-instancias")
    d.mkdir(parents=True, exist_ok=True)
    return d


def listening_pids(port):
    out = subprocess.run(["lsof", "-nP", f"-iTCP:{port}", "-sTCP:LISTEN", "-t"], capture_output=True, text=True).stdout
    return [int(p) for p in out.split()]


def proc_start(pid):
    """Hora de inicio del proceso (ps lstart): junto al PID lo identifica; evita actuar sobre un PID reutilizado."""
    if not pid:
        return None
    out = subprocess.run(["ps", "-o", "lstart=", "-p", str(int(pid))], capture_output=True, text=True).stdout.strip()
    return out or None


def same_proc(pid, start):
    return bool(pid) and alive(pid) and (start is None or proc_start(pid) == start)


def alive(pid):
    try:
        os.kill(int(pid), 0)
        return True
    except (OSError, TypeError, ValueError):
        return False


def launch_spec(top, proyecto):
    spec = dict(config()["dev_local"]["proyectos"].get(proyecto) or {})
    f = Path(top) / ".dev-local.json"
    if f.exists():
        spec.update(json.loads(f.read_text()))
    return spec if spec.get("comando") and spec.get("puerto") else None


def reg_load(proyecto):
    try:
        return json.loads((registry_dir() / f"{proyecto}.json").read_text())
    except (OSError, ValueError):
        return None


def reg_alive(reg):
    if not reg or not reg.get("pid") or not same_proc(reg["pid"], reg.get("inicio_pid")):
        return False
    pids = listening_pids(reg["puerto"])
    return reg["pid"] in pids or bool(pids and descends(pids, reg.get("pid_terminal") or reg["pid"]))


def descends(pids, ancestor):
    table = ps_table()
    parent = {p["pid"]: p["ppid"] for p in table}
    for p in pids:
        seen = 0
        while p and seen < 50:
            if p == ancestor:
                return True
            p, seen = parent.get(p), seen + 1
    return False


def owner():
    for k in ("GHOSTEX_SESSION_ID", "CODEX_THREAD_ID", "CLAUDE_SESSION_ID"):
        if os.environ.get(k):
            return f"{k}={os.environ[k]}"
    return os.environ.get("USER", "?")


def dev_up(cwd):
    top = git(cwd, "rev-parse", "--show-toplevel") or str(Path(cwd).resolve())
    proyecto = project_name(cwd)
    with open(registry_dir() / f"{proyecto}.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)  # dos agentes a la vez: el segundo espera y reutiliza la del primero
        return _dev_up(top, proyecto)


def _dev_up(top, proyecto):
    dev_autoadopt()
    reg = reg_load(proyecto)
    if reg_alive(reg):
        print(f"Reutilizando la instancia de {proyecto}: {describe(reg)}.")
        return 0
    if reg and reg.get("estado") == "arrancando" and time.time() - reg.get("iniciado_ts", 0) < 600 \
            and same_proc(reg.get("pid_terminal"), reg.get("inicio_terminal")):
        print(f"La instancia de {proyecto} está arrancando en la terminal «{reg['terminal']}» "
              f"(desde {reg['cwd']}). Espera y vuelve a correr `dev-local up`.")
        return 3
    spec = launch_spec(top, proyecto)
    if not spec:
        print(f"{proyecto} no declara su entorno local. Agrega {top}/.dev-local.json con "
              '{"comando": "<lanzador>", "puerto": <n>} o una entrada en ' + f"{config_path()} (dev_local.proyectos).",
              file=sys.stderr)
        return 2
    port = int(spec["puerto"])
    busy = listening_pids(port)
    if busy:
        info = {p["pid"]: p for p in ps_table()}
        desc = ", ".join(f"PID {p} ({(info.get(p) or {}).get('command', '?')[:60]})" for p in busy)
        print(f"El puerto {port} ya lo usa {desc}, que no es la instancia registrada de {proyecto}. Una sola instancia: "
              "si es un huérfano, `recursos profilaxis dev-huerfanos --aplicar`; si es de otra sesión, pídele que la "
              "cierre o adóptala con `dev-local adoptar`.", file=sys.stderr)
        return 1
    cmd, why = resolve_launcher(spec, top)
    if not cmd:
        print(why, file=sys.stderr)
        return 2
    title = f"{proyecto}-local-real"
    reg = {"proyecto": proyecto, "puerto": port, "cwd": top, "comando": cmd, "terminal": title, "dueno": owner(),
           "iniciado": time.strftime("%Y-%m-%dT%H:%M:%S"), "iniciado_ts": time.time(), "estado": "arrancando",
           "pid": None, "pid_terminal": None}
    if os.environ.get("DEV_LOCAL_SIN_TERMINAL") == "1":  # pruebas y servidores sin Ghostex
        with open(state_dir() / f"dev-{proyecto}.log", "a") as logf:
            p = subprocess.Popen(["/bin/sh", "-c", cmd], cwd=top, stdout=logf, stderr=logf, start_new_session=True)
        reg.update(terminal=None, pid_terminal=p.pid, inicio_terminal=proc_start(p.pid))
    elif terminal := spec.get("terminal_ghostex"):
        # Una terminal existente y ociosa admite entrada normal; no requiere un plan de arranque.
        r = subprocess.run(["ghostex", "read-text", terminal, "--lines", "5"], capture_output=True,
                           text=True, timeout=15)
        if r.returncode or not r.stdout.rstrip().endswith(("➜", "✗", "$", "%")):
            print(f"La terminal de {proyecto} no está en un prompt libre: {terminal}.", file=sys.stderr)
            return 1
        r = subprocess.run(["ghostex", "send-text", terminal, cmd + "\r"], capture_output=True,
                           text=True, timeout=15)
        if r.returncode:
            print(f"Ghostex no pudo escribir en {terminal}: {r.stderr.strip() or r.stdout.strip()}", file=sys.stderr)
            return 1
        # La terminal es del dueño: `down` nunca la cierra, solo detiene el servidor con Ctrl-C (orden del dueño, 7-dic-2026).
        reg.update(terminal=terminal, pid_terminal=None, terminal_dueno=True)
    else:
        # En el panel de comandos del proyecto en Ghostex, para que el dueño siempre la vea (orden del 5-dic-2026).
        pid_gx = spec.get("proyecto_ghostex") or ghostex_project(top)
        if not pid_gx:
            print(f"No encuentro el proyecto de Ghostex de {top} (`ghostex projects`); decláralo como "
                  "dev_local.proyectos.<p>.proyecto_ghostex.", file=sys.stderr)
            reg_path = registry_dir() / f"{proyecto}.json"
            reg_path.unlink(missing_ok=True)
            return 2
        try:
            r = subprocess.run(["ghostex", "run-in-terminal", "--project-id", pid_gx, "--cwd", top, "--json",
                                "--command", cmd], capture_output=True, text=True, timeout=60)
        except subprocess.TimeoutExpired:
            print("Ghostex no confirmó el arranque en 60 s. Comprueba su panel de comandos.", file=sys.stderr)
            return 1
        try:
            reply = json.loads(r.stdout)
        except ValueError:
            reply = {}
        error = reply.get("error") if isinstance(reply, dict) else None
        if r.returncode or error or (isinstance(reply, dict) and reply.get("ok") is False):
            print(f"Ghostex no arrancó {proyecto}: {error or r.stderr.strip() or 'sin detalle'}", file=sys.stderr)
            return 1
        m = re.search(r"S\w+:P\w+:G\w+", r.stdout)
        reg.update(terminal=m.group(0) if m else f"panel de comandos de {pid_gx}", pid_terminal=None)
    reg_write(reg)
    deadline = time.time() + float(config()["dev_local"]["espera_s"])
    while time.time() < deadline:
        pids = listening_pids(port)
        if pids:
            reg.update(pid=pids[0], estado="viva", inicio_pid=proc_start(pids[0]), cwd=served_folder(pids[0], top))
            reg_write(reg)
            where = f"terminal «{title}»" if reg.get("terminal") else f"registro {state_dir()}/dev-{proyecto}.log"
            print(f"Instancia de {proyecto} arriba: {url_of(reg)} (PID {pids[0]}, {where}).")
            return 0
        time.sleep(1)
    print(f"La instancia de {proyecto} no abrió el puerto {port} en {config()['dev_local']['espera_s']} s. "
          f"Mira la terminal «{title}»; `dev-local down` la limpia.", file=sys.stderr)
    return 1


def resolve_launcher(spec, top):
    """(comando listo, motivo). El lanzador relativo se busca en el checkout actual y luego en el repo principal;
    si no está en ninguno (la rama que lo trae aún no se integra), se usa `respaldo` (ruta absoluta)."""
    words = shlex.split(spec["comando"])
    i = next((k for k, w in enumerate(words) if not re.match(r"^\w+=", w)), None)
    if i is None:
        return None, "comando vacío"
    env, prog, args = words[:i], words[i], words[i + 1:]
    if prog.startswith("/"):
        found = prog if Path(prog).exists() else None
    else:
        bases = [Path(top)] + ([repo_of(top)] if repo_of(top) else [])
        found = next((str(b / prog) for b in bases if (b / prog).exists()), None)
        if not found and "/" not in prog and not prog.endswith(".sh"):
            found = prog  # un ejecutable del PATH (pnpm, npx…)
    if not found and spec.get("respaldo") and Path(spec["respaldo"]).exists():
        found = spec["respaldo"]
    if not found:
        return None, (f"El lanzador {prog} no existe en {top} ni en el repo principal, y no hay respaldo. "
                      "¿La rama que lo trae ya está integrada?")
    return shlex.join(env + [found] + args), None


def ghostex_project(top):
    """Id del proyecto de Ghostex cuyo folder es el repo principal de `top` (los worktrees comparten proyecto)."""
    repo = str(repo_of(top) or top)
    out = subprocess.run(["ghostex", "projects"], capture_output=True, text=True, timeout=30).stdout
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) >= 3 and parts[2].rstrip("/") == repo.rstrip("/"):
            return parts[1]
    return None


def reg_write(reg):
    f = registry_dir() / f"{reg['proyecto']}.json"
    f.with_suffix(".tmp").write_text(json.dumps(reg, indent=1, ensure_ascii=False))
    os.replace(f.with_suffix(".tmp"), f)


def describe(reg):
    return (f"{url_of(reg)} · puerto {reg.get('puerto')} · terminal {reg.get('terminal') or 'ninguna'} · "
            f"carpeta {reg.get('cwd')} · PID {reg.get('pid')} · dueño {reg.get('dueno')}")


def url_of(reg):
    return f"http://localhost:{reg['puerto']}"


def dev_status(cwd, as_json=False):
    dev_autoadopt()
    proyecto = project_name(cwd)
    reg = reg_load(proyecto)
    ok = reg_alive(reg)
    if as_json:
        print(json.dumps({"proyecto": proyecto, "viva": ok, "registro": reg}, ensure_ascii=False))
    elif reg:
        print(f"{proyecto}: {'viva' if ok else 'caída'} · {describe(reg)} · desde {reg.get('iniciado')}")
    else:
        print(f"{proyecto}: sin instancia registrada. `dev-local up` la arranca.")
    return 0 if ok else 1


def dev_url(cwd):
    reg = reg_load(project_name(cwd))
    if not reg_alive(reg):
        print("Sin instancia viva. `dev-local up`.", file=sys.stderr)
        return 1
    print(url_of(reg))
    return 0


def dev_down(cwd):
    proyecto = project_name(cwd)
    reg = reg_load(proyecto)
    if not reg:
        print(f"{proyecto}: sin instancia registrada.")
        return 0
    if reg.get("terminal_dueno"):
        # Terminal declarada por el dueño (terminal_ghostex): se detiene el servidor, la pestaña se queda abierta.
        subprocess.run(["ghostex", "send-text", reg["terminal"], "\x03"], capture_output=True, text=True, timeout=30)
    elif reg.get("terminal"):
        subprocess.run(["ghostex", "kill", reg["terminal"]], capture_output=True, text=True, timeout=30)
    # Solo los PID registrados y solo si siguen siendo el mismo proceso (PID + hora de inicio), nunca por patrón.
    for pid, start in ((reg.get("pid_terminal"), reg.get("inicio_terminal")), (reg.get("pid"), reg.get("inicio_pid"))):
        if pid and start and same_proc(pid, start):
            try:
                # killpg solo si el grupo es el que creó dev-local (líder = pid_terminal); nunca el de la terminal.
                if pid == reg.get("pid_terminal") and os.getpgid(pid) == pid:
                    os.killpg(pid, signal.SIGTERM)
                else:
                    os.kill(pid, signal.SIGTERM)
            except OSError:
                pass
    for _ in range(15):
        if not listening_pids(reg["puerto"]):
            break
        time.sleep(1)
    (registry_dir() / f"{proyecto}.json").unlink(missing_ok=True)
    left = listening_pids(reg["puerto"])
    print(f"{proyecto}: instancia cerrada." + (f" Ojo: el puerto {reg['puerto']} sigue ocupado por {left}." if left else ""))
    return 0 if not left else 1


def proc_cwds(pids):
    """{pid: cwd} con un solo lsof."""
    if not pids:
        return {}
    out = subprocess.run(["lsof", "-a", "-d", "cwd", "-p", ",".join(str(p) for p in pids), "-Fpn"],
                         capture_output=True, text=True).stdout
    res, cur = {}, None
    for line in out.splitlines():
        if line.startswith("p"):
            cur = int(line[1:])
        elif line.startswith("n") and cur:
            res[cur] = line[1:]
    return res


def served_folder(pid, fallback=None):
    """Checkout que sirve el proceso: el toplevel de git de su cwd (p. ej. atenea-wt/kit-aprobado)."""
    cwd = proc_cwds([pid]).get(pid)
    return (git(cwd, "rev-parse", "--show-toplevel") or cwd) if cwd else fallback


def _adopt(proyecto, spec, cwd, terminal, dueno):
    pids = listening_pids(spec["puerto"])
    if not pids:
        return None
    cwd = served_folder(pids[0], cwd)
    reg = {"proyecto": proyecto, "puerto": int(spec["puerto"]), "cwd": cwd, "comando": spec["comando"],
           "terminal": terminal or f"{proyecto}-local-real", "dueno": dueno,
           "iniciado": time.strftime("%Y-%m-%dT%H:%M:%S"), "iniciado_ts": time.time(), "estado": "viva",
           "pid": pids[0], "inicio_pid": proc_start(pids[0]),
           # Adoptada: no se adivina su lanzador; `down` solo termina el proceso que escucha y cierra su terminal.
           "pid_terminal": None, "inicio_terminal": None}
    reg_write(reg)
    return reg


def dev_adopt(cwd, terminal=None):
    """Registra como instancia la que ya escucha en el puerto declarado (arrancada fuera de dev-local), sin tocarla.
    --terminal <ref>: la Quick terminal de Ghostex donde corre (p. ej. S8g:P380k:G06py), para `down`."""
    top = git(cwd, "rev-parse", "--show-toplevel") or str(Path(cwd).resolve())
    proyecto = project_name(cwd)
    spec = launch_spec(top, proyecto)
    if not spec:
        print(f"{proyecto} no declara puerto.", file=sys.stderr)
        return 2
    prev = reg_load(proyecto) or {}
    reg = _adopt(proyecto, spec, top, terminal or prev.get("terminal"), f"adoptada por {owner()}")
    if not reg:
        print(f"Nada escucha en {spec['puerto']}: no hay instancia que adoptar. Arráncala con `dev-local up`.",
              file=sys.stderr)
        return 1
    print(f"Adoptada: {url_of(reg)} (PID {reg['pid']}, terminal {reg['terminal']}).")
    return 0


def dev_autoadopt():
    """Proyectos declarados cuyo puerto escucha un proceso con padre vivo y sin registro vivo: se registran solos
    (la instancia se arrancó a mano en su terminal). Un huérfano (padre launchd) nunca se adopta."""
    out = []
    parent = {p["pid"]: p["ppid"] for p in ps_table()}
    for proyecto, spec in (config()["dev_local"].get("proyectos") or {}).items():
        reg = reg_load(proyecto)
        if reg_alive(reg) or not spec.get("puerto"):
            continue
        pids = listening_pids(spec["puerto"])
        if not pids or parent.get(pids[0]) in (None, 0, 1):
            continue
        new = _adopt(proyecto, spec, (reg or {}).get("cwd"), (reg or {}).get("terminal"), "adoptada automáticamente")
        if new:
            out.append(f"{proyecto}: registrada la instancia que ya corría en {url_of(new)} (PID {new['pid']})")
            log(out[-1])
    return out


DEV_RX = re.compile(r"(\bnext(-server)?\b.*\b(dev|start)\b|next-server|\bvite\b(?!.*\bbuild\b)|\bexpo\b.*\bstart\b|"
                    r"\b(nuxt|astro|remix)\b.*\bdev\b|webpack(-dev-server|.*\bserve\b))")


# Fugas conocidas que no son servidores: la telemetría de Next (detached-flush) queda colgada horas tras un build o dev.
LEAK_RX = re.compile(r"next/dist/telemetry/detached-flush\.js")


def ps_table():
    out = subprocess.run(["ps", "-axo", "pid=,ppid=,etime=,tty=,command="], capture_output=True, text=True).stdout
    rows = []
    for line in out.splitlines():
        parts = line.split(None, 4)
        if len(parts) == 5 and parts[0].isdigit():
            rows.append({"pid": int(parts[0]), "ppid": int(parts[1]), "etime": parts[2], "tty": parts[3],
                         "command": parts[4]})
    return rows


def etime_s(s):
    days = 0
    if "-" in s:
        d, s = s.split("-", 1)
        days = int(d)
    nums = [int(x) for x in s.split(":")]
    while len(nums) < 3:
        nums.insert(0, 0)
    return days * 86400 + nums[0] * 3600 + nums[1] * 60 + nums[2]


def launchd_pids():
    out = subprocess.run(["launchctl", "list"], capture_output=True, text=True).stdout
    return {int(l.split()[0]) for l in out.splitlines()[1:] if l.split() and l.split()[0].isdigit()}


def find_orphans(table, registered, managed, listening, min_minutes):
    """Puro. Huérfano: padre launchd (ppid 1), sin terminal, no es un job de launchd ni está registrado en
    dev-instancias, lleva min_minutes vivo y es un servidor de desarrollo que escucha un puerto o una fuga conocida."""
    return [p for p in table
            if p["ppid"] == 1 and p["tty"] in ("??", "?") and p["pid"] not in managed and p["pid"] not in registered
            and etime_s(p["etime"]) >= min_minutes * 60
            and (LEAK_RX.search(p["command"]) or (p["pid"] in listening and DEV_RX.search(p["command"])))]


def dev_orphans(apply=False):
    registered = set()
    for f in registry_dir().glob("*.json"):
        try:
            r = json.loads(f.read_text())
            registered |= {r.get("pid"), r.get("pid_terminal")}
        except ValueError:
            pass
    out = subprocess.run(["lsof", "-nP", "-iTCP", "-sTCP:LISTEN", "-Fp"], capture_output=True, text=True).stdout
    listening = {int(l[1:]) for l in out.splitlines() if l.startswith("p")}
    orphans = find_orphans(ps_table(), registered, launchd_pids(), listening,
                           config()["dev_local"]["huerfanos_minutos"])
    res = []
    for p in orphans:
        if apply:
            now = next((r for r in ps_table() if r["pid"] == p["pid"]), None)
            if not now or now["ppid"] != 1 or now["command"] != p["command"]:
                res.append(f"PID {p['pid']} cambió antes de cerrarlo; no se toca")
                continue
            try:
                os.kill(p["pid"], signal.SIGTERM)
                res.append(f"cerrado huérfano PID {p['pid']} ({p['etime']}): {p['command'][:90]}")
                log(res[-1])
            except OSError as e:
                res.append(f"no se cerró PID {p['pid']}: {e}")
        else:
            res.append(f"huérfano PID {p['pid']} ({p['etime']}): {p['command'][:90]}")
    return res


# ---------------------------------------------------------------- turno pesado -------------------------------
# Orden del dueño (5-dic-2026): la Mac llegó a carga 357/18 con cargo, simuladores, emulador y buildx a la vez.
# `recursos ejecutar` tiene una sola plaza (la de las pruebas) y su `ps` es lento con la máquina saturada; este
# turno es aparte, con N plazas (flock) en orden de llegada y una lectura de capacidad sin `ps` (loadavg + sysctl).

def turno_dir():
    d = state_dir() / "turno"
    (d / "cola").mkdir(parents=True, exist_ok=True)
    (d / "activos").mkdir(parents=True, exist_ok=True)
    return d


def capacity_now(cfg=None):
    """(ok, motivo). Barata: os.getloadavg y kern.memorystatus_vm_pressure_level (4 = crítica)."""
    t = (cfg or config())["turno"]
    load = os.getloadavg()[0]
    cores = os.cpu_count() or 1
    limit = float(t["carga_max_por_nucleo"]) * cores
    try:
        pressure = int(subprocess.run(["sysctl", "-n", "kern.memorystatus_vm_pressure_level"], capture_output=True,
                                      text=True, timeout=3).stdout.strip() or 1)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        pressure = 1
    if pressure >= 4:
        return False, "presión de memoria crítica"
    if load >= limit:
        return False, f"carga {load:.0f} ≥ {limit:.0f} ({t['carga_max_por_nucleo']} × {cores} núcleos)"
    return True, f"carga {load:.0f} < {limit:.0f}"


def _tickets(d):
    out = []
    for f in sorted((d / "cola").glob("*.json")):
        try:
            t = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        if same_proc(t.get("pid"), t.get("inicio")):
            out.append(f)
        else:
            f.unlink(missing_ok=True)  # su dueño murió esperando
    return out


def turno(argv, slot=True, env_extra=None):
    """Corre argv cuando hay capacidad y, si slot, una de las plazas, en orden de llegada. Devuelve su código.
    Anidado (ya dentro de un turno o de `recursos ejecutar`) corre directo. 75 si venció espera_max_s."""
    env = dict(os.environ, **(env_extra or {}))
    if os.environ.get("PROFILAXIS_TURNO_ACTIVO") or os.environ.get("RESOURCE_GUARD_ACTIVE_JOB_STATE"):
        return subprocess.call(argv, env=env)
    cfg = config()
    t = cfg["turno"]
    d = turno_dir()
    me = d / "cola" / f"{time.time_ns()}-{os.getpid()}.json"
    me.write_text(json.dumps({"pid": os.getpid(), "inicio": proc_start(os.getpid()), "comando": argv[:6],
                              "cwd": os.getcwd(), "plaza": slot}))
    lock, said, deadline = None, None, time.time() + float(t["espera_max_s"])
    try:
        while True:
            queue = _tickets(d)
            ahead = [q for q in queue if q.name < me.name]
            if not ahead or not slot:
                ok, why = capacity_now(cfg)
                if ok and slot:
                    for i in range(int(t["max_simultaneos"])):
                        f = open(d / f"plaza-{i}.lock", "a")
                        try:
                            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                            lock = f
                            break
                        except BlockingIOError:
                            f.close()
                    if not lock:
                        why = f"las {t['max_simultaneos']} plazas están ocupadas"
                if ok and (lock or not slot):
                    break
            else:
                why = f"{len(ahead)} delante en la cola"
            if time.time() > deadline:
                sys.stderr.write(f"profilaxis: turno pesado vencido tras {t['espera_max_s']} s ({why}); no se corrió.\n")
                return 75
            if why != said:
                sys.stderr.write(f"profilaxis: esperando turno pesado para `{' '.join(argv[:3])}`: {why}. "
                                 "(`recursos profilaxis turno` muestra la cola)\n")
                said = why
            time.sleep(0.3)
        me.unlink(missing_ok=True)
        active = d / "activos" / f"{os.getpid()}.json"
        active.write_text(json.dumps({"pid": os.getpid(), "comando": argv[:6], "cwd": os.getcwd(),
                                      "desde": time.strftime("%Y-%m-%dT%H:%M:%S")}))
        env["PROFILAXIS_TURNO_ACTIVO"] = "1"
        child = subprocess.Popen(argv, env=env)
        for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            signal.signal(sig, lambda n, f: child.send_signal(n))
        return child.wait()
    finally:
        me.unlink(missing_ok=True)
        (d / "activos" / f"{os.getpid()}.json").unlink(missing_ok=True)
        if lock:
            lock.close()


def turno_status():
    d = turno_dir()
    rows = [f"Capacidad: {capacity_now()[1]}"]
    for f in sorted((d / "activos").glob("*.json")):
        a = json.loads(f.read_text())
        if alive(a["pid"]):
            rows.append(f"  corriendo PID {a['pid']} desde {a['desde']}: {' '.join(a['comando'])}  ({a['cwd']})")
    for i, f in enumerate(_tickets(d)):
        q = json.loads(f.read_text())
        rows.append(f"  en cola #{i + 1} PID {q['pid']}: {' '.join(q['comando'])}  ({q['cwd']})")
    return rows


# ---------------------------------------------------------------- simuladores y emuladores -------------------

SIM_IN_USE_RX = re.compile(r"\b(maestro|detox|xcodebuild|xctest|XCTRunner|simctl\s+(spawn|launch|io|install)|appium|"
                           r"connectedAndroidTest|instrument\b|flutter\s+(run|test|drive)|expo\s+run|react-native\s+run)",
                           re.I)
ADB = str(home() / "Library/Android/sdk/platform-tools/adb")


def plan_sims(booted, in_use, state, now, idle_min):
    """Puro. booted: ids encendidos; in_use: hay un cliente (maestro, detox, xcodebuild…). El reloj empieza al
    verlo encendido por primera vez. Devuelve (a_apagar, estado_nuevo)."""
    new = {i: (now if in_use or i not in state else state[i]) for i in booted}
    return [i for i in booted if now - new[i] >= idle_min * 60], new


def booted_devices():
    out = {}
    try:
        data = json.loads(subprocess.run(["/usr/bin/xcrun", "simctl", "list", "devices", "booted", "-j"],
                                         capture_output=True, text=True, timeout=30).stdout or "{}")
        for devs in (data.get("devices") or {}).values():
            for dv in devs:
                if dv.get("state") == "Booted":
                    out["ios:" + dv["udid"]] = dv.get("name")
    except (OSError, ValueError, subprocess.TimeoutExpired):
        pass
    if os.access(ADB, os.X_OK):
        r = subprocess.run([ADB, "devices"], capture_output=True, text=True, timeout=30).stdout
        for line in r.splitlines()[1:]:
            serial = line.split("\t")[0]
            if serial.startswith("emulator-"):
                out["android:" + serial] = serial
    return out


def sims_idle(apply=False):
    cfg = config()["turno"]
    f = state_dir() / "simuladores.json"
    try:
        state = json.loads(f.read_text())
    except (OSError, ValueError):
        state = {}
    booted = booted_devices()
    in_use = any(SIM_IN_USE_RX.search(p["command"]) for p in ps_table() if p["pid"] != os.getpid())
    off, new = plan_sims(list(booted), in_use, state, time.time(), cfg["simuladores_inactivos_min"])
    res = [f"{len(booted)} simuladores/emuladores encendidos; cliente activo: {'sí' if in_use else 'no'}"]
    for dev in off:
        kind, ident = dev.split(":", 1)
        if apply:
            cmd = ["/usr/bin/xcrun", "simctl", "shutdown", ident] if kind == "ios" else [ADB, "-s", ident, "emu", "kill"]
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            res.append(f"apagado {booted[dev]} ({dev}) tras {cfg['simuladores_inactivos_min']} min sin uso"
                       if r.returncode == 0 else f"no se apagó {dev}: {r.stderr.strip()[:120]}")
            log(res[-1])
            new.pop(dev, None)
        else:
            res.append(f"apagaría {booted[dev]} ({dev}): sin uso desde hace {cfg['simuladores_inactivos_min']}+ min")
    f.write_text(json.dumps(new))
    return res


# ---------------------------------------------------------------- vigilante de servidores --------------------
# Orden del dueño (5-dic-2026): «otro agente levantó un server. ESTO NO DEBE PASAR». Un next dev en :3241 con un
# script que lo relanzaba cada 5 s (web-3241.sh). El hook no ve lo que corre dentro de un script ni a otros agentes;
# este vigilante (launchd cada minuto) cierra todo servidor de desarrollo de un proyecto declarado que no sea su
# instancia registrada, empezando por el script o bucle que lo relanza.

WATCH_RX = re.compile(r"(/next/dist/bin/next|\bnext)\s+dev\b|\bvite\b(?!.*\b(build|preview|optimize)\b)|"
                      r"\bexpo\b.*\bstart\b|\b(nuxt|nuxi|astro|remix|react-router)\b.*\bdev\b|"
                      r"webpack(-dev-server|.*\bserve\b)")
# Eslabones que relanzan: scripts .sh de bash/sh, `sh -c` con bucle o servidor, y los ejecutores de paquetes.
LAUNCHER_RX = re.compile(r"^(\S*/)?(ba)?sh\s+(-\w+\s+)*\S+\.sh\b|^(\S*/)?(ba)?sh\s+-\w*c\s+.*\b(while|until|for|"
                         r"next|vite|expo|pnpm|npm|yarn|bun)\b|^(\S*/)?(pnpm|npm|yarn|bun|turbo|npx)\s|"
                         r"^node\s+\S*/(pnpm|npm|yarn|turbo)\S*\s")


def plan_watch(table, cwd_project, declared, instances, managed, now=None):
    """Puro. table: ps; cwd_project: {pid: proyecto}; declared: proyectos con instancia declarada;
    instances: {proyecto: registro}; managed: PIDs de jobs de launchd. Devuelve (cerrar, informar):
    cerrar = [(proyecto, [pids de arriba abajo])], informar = [(proyecto|None, pid, comando)]."""
    now = now or time.time()
    by = {p["pid"]: p for p in table}
    kids = {}
    for p in table:
        kids.setdefault(p["ppid"], []).append(p["pid"])

    def ancestors(pid):
        out, cur = [], by.get(pid, {}).get("ppid")
        while cur and cur in by and len(out) < 40:
            out.append(cur)
            cur = by[cur]["ppid"]
        return out

    def subtree(pid):
        out, stack = [], [pid]
        while stack:
            cur = stack.pop()
            out.append(cur)
            stack.extend(kids.get(cur, []))
        return out

    allowed, close, report, seen = set(), [], [], set()
    for proj, reg in instances.items():
        if reg.get("pid") in by and same_proc_row(by[reg["pid"]], reg):
            allowed.update(subtree(reg["pid"]))
            for a in ancestors(reg["pid"]):  # su next dev, sus scripts lanzadores y lo que cuelga de ellos
                if WATCH_RX.search(by[a]["command"]) or LAUNCHER_RX.search(by[a]["command"]):
                    allowed.update(subtree(a))
                else:
                    break
    for p in table:
        if p["pid"] in seen or p["pid"] in allowed or not WATCH_RX.search(p["command"]) or LEAK_RX.search(p["command"]):
            continue
        anc = ancestors(p["pid"])
        if p["pid"] in managed or any(a in managed for a in anc):
            continue  # servicio de launchd, no un servidor de desarrollo suelto
        if any(WATCH_RX.search(by[a]["command"]) for a in anc if a in by):
            continue  # hijo de otro servidor: se trata con su padre
        proj = cwd_project.get(p["pid"])
        reg = instances.get(proj) or {}
        if proj in declared and not (reg.get("estado") == "arrancando" and now - reg.get("iniciado_ts", 0) < 600):
            top = []
            for a in anc:  # sube por el script o bucle que lo relanza; nunca por terminales, agentes ni zsh
                if a in by and LAUNCHER_RX.search(by[a]["command"]) and a not in allowed:
                    top.append(a)
                else:
                    break
            group = list(reversed(top)) + subtree(p["pid"])
            seen.update(group)
            close.append((proj, group))
        else:
            report.append((proj, p["pid"], p["command"][:100]))
    return close, report


def same_proc_row(row, reg):
    return True if not reg.get("inicio_pid") else proc_start(row["pid"]) == reg.get("inicio_pid")


def declared_projects():
    names = set((config()["dev_local"].get("proyectos") or {}).keys())
    names |= {f.stem for f in registry_dir().glob("*.json")}
    return names


def watch(apply=False):
    dev_autoadopt()
    agents = launchd_dev_agents(apply=apply)
    table = ps_table()
    cands = [p["pid"] for p in table if WATCH_RX.search(p["command"]) and not LEAK_RX.search(p["command"])]
    cwds = proc_cwds(cands)
    cache, cwd_project, declared = {}, {}, declared_projects()
    for pid, cwd in cwds.items():
        if cwd not in cache:
            top = git(cwd, "rev-parse", "--show-toplevel")
            cache[cwd] = project_name(cwd) if top else None
            if top and (Path(top) / ".dev-local.json").exists():
                declared.add(cache[cwd])  # el repo declara su instancia
        cwd_project[pid] = cache[cwd]
    instances = {f.stem: json.loads(f.read_text()) for f in registry_dir().glob("*.json")}
    close, report = plan_watch(table, cwd_project, declared, instances, launchd_pids())
    by = {p["pid"]: p for p in table}
    out = []
    for proj, group in close:
        desc = "; ".join(f"{pid} {by[pid]['command'][:70]}" for pid in group if pid in by)
        if apply:
            for pid in group:  # primero el que relanza, después el servidor y sus hijos
                if pid in by and same_command(pid, by[pid]["command"]):
                    try:
                        os.kill(pid, signal.SIGTERM)
                    except OSError:
                        pass
            out.append(f"cerrado servidor de {proj} que no es su instancia registrada: {desc}")
            log(out[-1])
        else:
            out.append(f"cerraría servidor de {proj} que no es su instancia registrada: {desc}")
    for proj, pid, cmd in ([] if apply else report):  # en launchd, solo lo que cierra
        out.append(f"servidor sin instancia declarada ({proj or 'sin repo'}), no se toca: PID {pid} {cmd}")
    return [l for l in agents if not (apply and "ya está descargado" in l)] + out


# ---------------------------------------------------------------- LaunchAgents ------------------------------
# 5-dic-2026: agency.marketinc.atenea-web-3217 (KeepAlive) relanzaba en 20 s un segundo next dev de ATENEA en :3217;
# horus-runner y horus-skills-sync fallaban cada 30 s y cada 10 min. Un servicio de launchd que levanta un servidor
# de desarrollo se descarga y deshabilita (el plist queda); los que fallan en bucle llegan al dueño en un aviso.

AGENTS_DIR = home() / "Library/LaunchAgents"
DEV_TEXT_RX = re.compile(WATCH_RX.pattern + r"|\b(pnpm|npm|yarn|bun)\s+(run\s+)?dev\b|\bturbo\s+(run\s+)?dev\b")


def agent_launches_server(plist, scripts, running):
    """Puro. plist: dict; scripts: textos de los .sh/.zsh que ejecuta; running: comandos de su árbol vivo."""
    args = " ".join(plist.get("ProgramArguments") or [plist.get("Program") or ""])
    body = "\n".join(l for t in scripts for l in t.splitlines() if not l.lstrip().startswith("#"))
    return bool(DEV_TEXT_RX.search(args) or DEV_TEXT_RX.search(body)
                or any(WATCH_RX.search(c) and not LEAK_RX.search(c) for c in running))


def agent_failing(printed, min_runs=3):
    """Puro. Salida de `launchctl print`: falla en bucle si ya corrió min_runs veces y su última salida no fue 0."""
    runs = re.search(r"\bruns = (\d+)", printed)
    last = re.search(r"last exit code = (-?\d+)", printed)
    return bool(runs and last and int(runs.group(1)) >= min_runs and int(last.group(1)) != 0)


def _agents():
    import plistlib
    uid = os.getuid()
    for f in sorted(AGENTS_DIR.glob("*.plist")):
        try:
            with open(f, "rb") as fh:
                d = plistlib.load(fh)
        except Exception:
            continue
        label = d.get("Label") or f.stem
        printed = subprocess.run(["launchctl", "print", f"gui/{uid}/{label}"], capture_output=True, text=True).stdout
        yield f, label, d, printed


def launchd_dev_agents(apply=False):
    uid = os.getuid()
    out, table = [], None
    for f, label, d, printed in _agents():
        args = d.get("ProgramArguments") or [d.get("Program") or ""]
        scripts = []
        for a in args:
            for path in re.findall(r"(/[^\s;'\"]+\.(?:sh|zsh|bash))", a):
                try:
                    if os.path.getsize(path) < 512_000:
                        scripts.append(Path(path).read_text(errors="replace"))
                except OSError:
                    pass
        running = []
        m = re.search(r"\bpid = (\d+)", printed)
        if m:
            table = table or ps_table()
            kids, stack = {}, [int(m.group(1))]
            for r in table:
                kids.setdefault(r["ppid"], []).append(r)
            by = {r["pid"]: r for r in table}
            while stack:
                cur = stack.pop()
                if cur in by:
                    running.append(by[cur]["command"])
                stack.extend(r["pid"] for r in kids.get(cur, []))
        if not agent_launches_server(d, scripts, running):
            continue
        if not printed:
            out.append(f"launchd: {label} levanta un servidor de desarrollo; ya está descargado (plist en {f})")
            continue
        if apply:
            subprocess.run(["launchctl", "bootout", f"gui/{uid}/{label}"], capture_output=True)
            subprocess.run(["launchctl", "disable", f"gui/{uid}/{label}"], capture_output=True)
            out.append(f"launchd: {label} levantaba un servidor de desarrollo fuera de dev-local: descargado y "
                       f"deshabilitado (plist intacto en {f}; `launchctl enable gui/{uid}/{label}` lo devuelve)")
            log(out[-1])
        else:
            out.append(f"launchd: {label} levanta un servidor de desarrollo fuera de dev-local; se descargaría")
    return out


def launchd_failing(notify=False):
    bad = [(label, re.search(r"last exit code = (-?\d+)", p).group(1), re.search(r"\bruns = (\d+)", p).group(1))
           for _, label, _, p in _agents() if agent_failing(p)]
    out = [f"launchd: {l} falla en bucle (última salida {c}, {r} corridas)" for l, c, r in bad]
    if notify and bad:
        f = state_dir() / "launchd-fallando.json"
        try:
            prev = json.loads(f.read_text())
        except (OSError, ValueError):
            prev = {}
        labels = sorted(l for l, _, _ in bad)
        if not set(labels) <= set(prev.get("avisados") or []):
            detail = ("Estos servicios de launchd fallan una y otra vez y gastan CPU sin hacer nada útil. «Desactivar» "
                      "los descarga y deshabilita (el plist queda y `launchctl enable` los devuelve); «Conservar» no toca "
                      "nada y no vuelve a preguntar por estos.\n\n" +
                      "\n".join(f"- {l}: última salida {c}, {r} corridas" for l, c, r in bad))
            cmd = ["ghostex", "needs-you", "add", f"Decide si desactivar {len(labels)} servicios de launchd que fallan en bucle",
                   "--detail", detail, "--answer", f"Desactivar los {len(labels)}", "--answer", "Conservar",
                   "--command", "recursos profilaxis launchd desactivar " + " ".join(labels)]
            sess = None if os.environ.get("GHOSTEX_SESSION_ID") else config()["docker"].get("sesion_pendientes")
            if sess:
                cmd += ["--session", sess]
            r = subprocess.run(cmd, capture_output=True, text=True)
            if r.returncode == 0:
                f.write_text(json.dumps({"avisados": sorted(set(labels) | set(prev.get("avisados") or []))}))
                out.append("Aviso enviado al dueño: " + r.stdout.strip()[:120])
    return out


def launchd_disable(labels):
    uid, out = os.getuid(), []
    for label in labels:
        subprocess.run(["launchctl", "bootout", f"gui/{uid}/{label}"], capture_output=True)
        r = subprocess.run(["launchctl", "disable", f"gui/{uid}/{label}"], capture_output=True, text=True)
        out.append(f"{label}: descargado y deshabilitado" if r.returncode == 0 else f"{label}: {r.stderr.strip()}")
        log(out[-1])
    return out


def same_command(pid, command):
    row = next((r for r in ps_table() if r["pid"] == pid), None)
    return bool(row) and row["command"] == command


# ---------------------------------------------------------------- CLI ----------------------------------------

def maintain(apply=False):
    out = ["== worktrees integrados =="] + wt_close_integrated(apply=apply, fetch=apply)
    out += ["== docker =="] + docker_prune(apply=apply)
    out += ["== dev huérfanos =="] + dev_orphans(apply=apply)
    if apply:
        out += dev_autoadopt()
    out += ["== simuladores y emuladores =="] + sims_idle(apply=apply)
    out += ["== launchd =="] + launchd_dev_agents(apply=apply) + launchd_failing(notify=apply)
    return out


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    prog = Path(sys.argv[0]).name
    if prog == "dev-local":
        argv = ["dev"] + argv
    if not argv:
        print(__doc__)
        return 2
    group, rest = argv[0], argv[1:]
    cwd = os.getcwd()
    if group == "docker-shim":
        return docker_shim(rest)
    if group == "dev":
        act = rest[0] if rest else "status"
        fn = {"up": dev_up, "url": dev_url, "down": dev_down}.get(act)
        if act == "adoptar":
            return dev_adopt(cwd, rest[rest.index("--terminal") + 1] if "--terminal" in rest else None)
        if act == "status":
            return dev_status(cwd, "--json" in rest)
        if not fn:
            print("Uso: dev-local up|status [--json]|url|down|adoptar [--terminal <ref>]", file=sys.stderr)
            return 2
        return fn(cwd)
    if group == "turno-correr":  # lo llama scripts/turno-shim: turno-correr [--sin-plaza] -- <real> <args…>
        slot = "--sin-plaza" not in rest[:2]
        argv = rest[rest.index("--") + 1:]
        extra = {}
        if Path(argv[0]).name == "cargo" and not os.environ.get("CARGO_BUILD_JOBS"):
            extra["CARGO_BUILD_JOBS"] = str(config()["turno"]["cargo_jobs"])
        return turno(argv, slot=slot, env_extra=extra)
    if group == "worktree-recien-creado":
        return wt_fresh(rest[0] if rest else cwd)
    apply = "--aplicar" in rest
    repo = rest[rest.index("--repo") + 1] if "--repo" in rest else None
    if group == "worktrees":
        lines = wt_close_integrated(repo, apply=apply, fetch="--fetch" in rest)
    elif group == "docker":
        act = rest[0] if rest else "estado"
        if act == "estado":
            lines = [json.dumps(docker_status(write=True), ensure_ascii=False), df_summary()]
        elif act == "podar":
            lines = docker_prune(apply=apply)
        elif act == "cerrar-tarea" and len(rest) > 1:
            proj = rest[rest.index("--proyecto") + 1] if "--proyecto" in rest else project_name(cwd)
            lines = docker_close_task(proj, rest[1], apply=True)
        elif act == "volumenes" and "borrar" in rest and "--lista" in rest:
            lines = volumes_delete(rest[rest.index("--lista") + 1])
        elif act == "volumenes":
            plan = plan_prune(docker_inventory(), config())
            lines = volumes_pending(plan["volumenes_pendientes"], notify=False) + \
                [f"  {v['nombre'][:64]:64} {v.get('tamano') or '?':>9} {v.get('creado') or ''}  {v.get('proyecto') or ''}"
                 for v in plan["volumenes_pendientes"]]
        else:
            print("Uso: recursos docker estado|podar [--aplicar]|cerrar-tarea <tarea> [--proyecto p]|"
                  "volumenes [borrar --lista <archivo>]", file=sys.stderr)
            return 2
    elif group == "launchd":
        lines = (launchd_disable(rest[1:]) if rest[:1] == ["desactivar"] else
                 launchd_dev_agents(apply=apply) + launchd_failing(notify=False))
    elif group == "vigilar":
        lines = watch(apply=apply)
    elif group == "turno":
        lines = turno_status()
    elif group == "simuladores":
        lines = sims_idle(apply=apply)
    elif group == "dev-huerfanos":
        lines = dev_orphans(apply=apply)
    elif group == "mantener":
        lines = maintain(apply=apply)
    elif group == "limites":
        lines = [json.dumps(config(), indent=1, ensure_ascii=False), f"Archivo: {config_path()}"]
    else:
        print(__doc__, file=sys.stderr)
        return 2
    print("\n".join(lines) if lines else "Nada que hacer.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
