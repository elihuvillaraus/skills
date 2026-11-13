"""Inventario y cierre seguro de worktrees de git. Solo biblioteca estándar.

Clases:
  huerfano  registro sin carpeta; `podar` lo quita (git worktree prune, solo metadatos).
  cerrable  su HEAD ya está en una rama remota o en la principal (ancestro o todos los commits aplicados),
            sin cambios rastreados ni archivos sin seguimiento, y ningún proceso lo usa.
  activo    algún proceso tiene su cwd dentro, o hubo commit/cambio en los últimos 7 días.
  revisar   todo lo demás: trabajo sin mergear o cambios sin commit. Nunca se cierra solo.
"""
import contextlib
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

GENERATED = {"node_modules", ".next", ".turbo", "dist", "build", ".expo", "coverage", ".cache",
             ".playwright-cli", "playwright-report", "test-results", "__pycache__", ".pytest_cache",
             ".venv", "venv", "target", ".parcel-cache", ".vercel", "out", ".swc", ".impeccable", "ios", "android",
             "Pods", ".gradle", "DerivedData", ".output", "generated", "dev-runtime", "sandbox-cache"}
GENERATED_SUFFIXES = (".tsbuildinfo", ".log", ".pyc", ".egg-info")
GENERATED_FILES = {".DS_Store", "next-env.d.ts", "expo-env.d.ts"}
ACTIVE_DAYS = 7


def generated(rel):
    name = Path(rel).name
    # .next-<alias> (p. ej. .next-walk2): segundo distDir de Next, igual de regenerable que .next.
    return name in GENERATED or name in GENERATED_FILES or name.endswith(GENERATED_SUFFIXES) or name.startswith(".next-")


def roots():
    env = os.environ.get("RECURSOS_WT_ROOTS")
    return [Path(p).expanduser() for p in env.split(":")] if env else [Path.home() / "Docs/SaaS"]


def git(path, *args, timeout=20):
    r = subprocess.run(["git", "-C", str(path), *args], capture_output=True, text=True, timeout=timeout)
    return r.stdout if r.returncode == 0 else None


def repos(selected=None):
    if selected:
        top = git(selected, "rev-parse", "--path-format=absolute", "--git-common-dir")
        return [Path(top.strip()).parent] if top else []
    found = []
    for root in roots():
        for child in sorted(root.iterdir()) if root.is_dir() else []:
            if (child / ".git").is_dir():
                found.append(child)
    return found


def process_cwds():
    out = subprocess.run(["lsof", "-a", "-d", "cwd", "-Fn"], capture_output=True, text=True).stdout
    return {line[1:] for line in out.splitlines() if line.startswith("n/")}


def main_ref(repo):
    ref = git(repo, "symbolic-ref", "-q", "--short", "refs/remotes/origin/HEAD")
    if ref:
        return ref.strip()
    for name in ("origin/main", "origin/master", "main", "master"):
        if git(repo, "rev-parse", "-q", "--verify", name + "^{commit}"):
            return name
    return None


def backed_up(path):
    """HEAD alcanzable desde alguna rama remota (p. ej. origin/feat/v1): cerrar no pierde commits."""
    out = git(path, "for-each-ref", "--contains", "HEAD", "--count=1", "--format=%(refname:short)", "refs/remotes")
    return (out or "").strip() or None


def merged(path, ref):
    if not ref:
        return False
    if subprocess.run(["git", "-C", str(path), "merge-base", "--is-ancestor", "HEAD", ref], stderr=subprocess.DEVNULL).returncode == 0:
        return True
    cherry = git(path, "cherry", ref, "HEAD")  # detecta squash/rebase: '-' = ya aplicado
    return cherry is not None and cherry.strip() != "" and all(l.startswith("-") for l in cherry.splitlines())


def inspect(repo, cwds, now=None, only=None):
    now = now or time.time()
    ref = main_ref(repo)
    out = git(repo, "worktree", "list", "--porcelain") or ""
    rows = []
    for i, block in enumerate(out.strip().split("\n\n")):
        rec = dict((l.split(" ", 1) + [""])[:2] for l in block.splitlines())
        path = rec.get("worktree")
        if i == 0 or not path or (only and path != only):
            continue  # el checkout principal nunca es candidato
        row = {"repo": repo.name, "path": path, "branch": rec.get("branch", "(detached)").replace("refs/heads/", ""),
               "locked": "locked" in rec}
        if not os.path.isdir(path):
            row.update(clase="huerfano", motivo="la carpeta ya no existe")
            rows.append(row)
            continue
        status = git(path, "status", "--porcelain") or ""
        tracked = [l for l in status.splitlines() if not l.startswith("??")]
        untracked = [l for l in status.splitlines() if l.startswith("??")]
        ts = int((git(path, "log", "-1", "--format=%ct") or "0").strip() or 0)
        # Actividad = último commit o última edición de un archivo con cambios. No la fecha de la carpeta raíz:
        # borrar node_modules (aligerar) la actualiza y haría parecer activo un worktree abandonado.
        changed = [os.path.join(path, l[3:].split(" -> ")[-1].strip('"')) for l in status.splitlines()]
        mtime = max([ts] + [int(os.stat(f).st_mtime) for f in changed if os.path.exists(f)])
        age = int((now - mtime) // 86400)
        in_use = any(c == path or c.startswith(path + "/") for c in cwds)
        remote = backed_up(path)
        is_merged = bool(remote) or (row["branch"] != "(detached)" and merged(path, ref))
        row.update(dias=age, cambios=len(tracked), sin_seguimiento=len(untracked), mergeado=is_merged, en_uso=in_use)
        if in_use:
            row.update(clase="activo", motivo="un proceso lo tiene abierto")
        elif is_merged and not tracked and not untracked and not row["locked"]:
            row.update(clase="cerrable", motivo=f"{'en ' + remote if remote else 'mergeado en ' + str(ref)} y limpio")
        elif age <= ACTIVE_DAYS:
            row.update(clase="activo", motivo=f"actividad hace {age} días")
        else:
            why = []
            if not is_merged:
                why.append("commits sin mergear")
            if tracked or untracked:
                why.append(f"{len(tracked)} cambios y {len(untracked)} archivos sin commit")
            row.update(clase="revisar", motivo=", ".join(why) or "bloqueado")
        rows.append(row)
    return rows


def inventory(selected=None):
    cwds = process_cwds()
    return [row for repo in repos(selected) for row in inspect(repo, cwds)]


def close(path):
    """Cierra un worktree solo si sigue siendo `cerrable` al momento de cerrarlo."""
    path = str(Path(path).expanduser().resolve())
    common = git(path, "rev-parse", "--path-format=absolute", "--git-common-dir")
    if not common:
        raise ValueError(f"{path} no es un worktree de git.")
    repo = Path(common.strip()).parent
    row = next(iter(inspect(repo, process_cwds(), only=path)), None)
    if not row:
        raise ValueError(f"{path} no es un worktree enlazado de {repo.name} (el checkout principal no se cierra).")
    if row["clase"] != "cerrable":
        raise ValueError(f"No se cierra {path}: {row['clase']} — {row['motivo']}.")
    ignored = git(path, "status", "--porcelain", "--ignored", "--untracked-files=normal") or ""
    extra = [l[3:].rstrip("/") for l in ignored.splitlines() if l.startswith("!!") and not generated(l[3:].rstrip("/"))]
    if extra:
        raise ValueError(f"No se cierra {path}: archivos ignorados que no son generados ({', '.join(extra[:5])}). "
                         "Revisar (p. ej. .env) y moverlos o borrarlos a mano.")
    # git borra los generados ignorados (node_modules, .next…) junto con la carpeta: eso libera el disco.
    r = subprocess.run(["git", "-C", str(repo), "worktree", "remove", path], capture_output=True, text=True)
    if r.returncode != 0:
        raise ValueError(r.stderr.strip())
    return f"Cerrado {path} (rama {row['branch']} conservada)."


# Regenerables: dependencias, cachés de build y proyectos nativos de Expo CNG (prebuild los recrea).
LIGHTEN = {"node_modules", ".next", ".turbo", "build", ".expo", "Pods", ".gradle", "ios", "android", "DerivedData"}


def _du_kb(path):
    out = subprocess.run(["du", "-sk", path], capture_output=True, text=True).stdout.split()
    return int(out[0]) if out else 0


def lighten_targets(path):
    """Carpetas regenerables (LIGHTEN) hasta 3 niveles, solo si git las ignora y no rastrea nada dentro."""
    found = []
    base = Path(path)
    for dirpath, dirnames, _ in os.walk(base):
        depth = len(Path(dirpath).relative_to(base).parts)
        hits = [d for d in dirnames if d in LIGHTEN]
        for d in hits:
            full = os.path.join(dirpath, d)
            ignored = subprocess.run(["git", "-C", path, "check-ignore", "-q", full]).returncode == 0
            if ignored and not (git(path, "ls-files", "--", full) or "").strip():  # nada rastreado dentro
                found.append(full)
        dirnames[:] = [d for d in dirnames if d not in LIGHTEN and d != ".git"] if depth < 3 else []
    return found


def lighten(path, dry_run=False, row=None):
    """Borra las carpetas LIGHTEN ignoradas de un worktree `cerrable` o `revisar`.
    No toca código, commits ni cambios; `pnpm install` lo regenera. Nunca sobre `activo`."""
    path = str(Path(path).expanduser().resolve())
    common = git(path, "rev-parse", "--path-format=absolute", "--git-common-dir")
    if not common:
        raise ValueError(f"{path} no es un worktree de git.")
    repo = Path(common.strip()).parent
    row = next(iter(inspect(repo, process_cwds(), only=path)), None)
    if not row:
        raise ValueError(f"{path} no es un worktree enlazado de {repo.name}.")
    if row["clase"] not in ("cerrable", "revisar"):
        raise ValueError(f"No se aligera {path}: {row['clase']} — {row['motivo']}.")
    targets = lighten_targets(path)
    kb = sum(_du_kb(t) for t in targets)
    if not dry_run:
        for t in targets:
            os.unlink(t) if os.path.islink(t) else shutil.rmtree(t)  # node_modules enlazado: quitar el enlace
    verb = "Liberaría" if dry_run else "Liberados"
    return kb, f"{verb} {kb / 1048576:.2f} GB en {path} ({len(targets)} carpetas)."


def prune(selected=None):
    done = []
    for repo in repos(selected):
        if any(r["clase"] == "huerfano" for r in inspect(repo, set())):
            subprocess.run(["git", "-C", str(repo), "worktree", "prune"], check=True)
            done.append(repo.name)
    return done


def report(rows, verbose=False):
    order = ["cerrable", "huerfano", "revisar", "activo"]
    counts = {k: sum(r["clase"] == k for r in rows) for k in order}
    lines = [f"{len(rows)} worktrees: " + ", ".join(f"{counts[k]} {k}" for k in order)]
    for k in order[:3] if not verbose else order:
        for r in (x for x in rows if x["clase"] == k):
            lines.append(f"  {k:9} {r['repo']:14} {r['branch'][:40]:40} {r['motivo']}  {r['path']}")
    return "\n".join(lines)


# --- Archivar: cerrar sin perder nada -----------------------------------------------------------------------
# «revisar» no puede ser un estado terminal: nadie decide y el disco se llena. Archivar guarda TODO lo que no
# es regenerable y después quita la carpeta:
#   commits      -> la rama se conserva; además refs/archivo/<fecha>/<slug> apunta a una instantánea
#   cambios y archivos sin commit (no generados) -> commit instantánea con padre HEAD, en esa ref
#   ignorados no generados (.env, src/generated…) -> copia en ARCHIVE/<repo>/<ref-slug>/ignorados
# Solo se pierde lo regenerable (node_modules, build, .next…, ver GENERATED). `restaurar` lo devuelve.
ARCHIVE = Path(os.environ.get("RECURSOS_ARCHIVO") or Path.home() / "Library/Application Support/resource-guard/archivo")
MAX_FILE_MB = 50          # un archivo sin commit más grande no entra a git: el worktree se queda y se reporta
MAX_IGNORED_MB = 500      # ignorados no generados a copiar


def _gen_path(rel):
    return any(generated(p) for p in rel.rstrip("/").split("/"))


def _z(path, *args):
    return [x for x in (git(path, *args, timeout=300) or "").split("\0") if x]


def _plan(path):
    """Qué entra a la instantánea, qué se copia y qué se descarta por regenerable."""
    keep, dropped, big = [], [], []
    for entry in _z(path, "ls-files", "--others", "--exclude-standard", "--directory", "-z"):
        if _gen_path(entry):
            dropped.append(entry)
            continue
        files = _z(path, "ls-files", "--others", "--exclude-standard", "-z", "--", entry) if entry.endswith("/") else [entry]
        for f in files:
            if _gen_path(f):
                continue
            full = os.path.join(path, f)
            if os.path.islink(full) or not os.path.isfile(full):
                keep.append(f)
            elif os.path.getsize(full) > MAX_FILE_MB * 1048576:
                big.append(f)
            else:
                keep.append(f)
    # Archivos en el índice real pero no en HEAD (git add, add -N, renombres): ni `ls-files --others` ni `add -u`
    # sobre un índice leído de HEAD los ven. El 12-nov-2026 así se perdió la edición de un archivo renombrado.
    in_head = set(_z(path, "ls-tree", "-r", "-z", "--name-only", "HEAD"))
    for f in _z(path, "ls-files", "-z"):
        full = os.path.join(path, f)
        if f in in_head or f in keep or not os.path.lexists(full):
            continue
        if os.path.isfile(full) and not os.path.islink(full) and os.path.getsize(full) > MAX_FILE_MB * 1048576:
            big.append(f)
        else:
            keep.append(f)
    ignored = []
    for line in (git(path, "status", "--porcelain", "--ignored", "--untracked-files=normal") or "").splitlines():
        if line.startswith("!!") and not _gen_path(line[3:].strip('"')):
            ignored.append(line[3:].strip('"').rstrip("/"))
    ign_kb = sum(_du_kb(os.path.join(path, i)) for i in ignored)
    return keep, dropped, big, ignored, ign_kb


def archive(path, dry_run=False):
    path = str(Path(path).expanduser().resolve())
    common = git(path, "rev-parse", "--path-format=absolute", "--git-common-dir")
    if not common:
        raise ValueError(f"{path} no es un worktree de git.")
    repo = Path(common.strip()).parent
    row = next(iter(inspect(repo, process_cwds(), only=path)), None)
    if not row:
        raise ValueError(f"{path} no es un worktree enlazado de {repo.name} (el principal no se archiva).")
    if row["clase"] not in ("cerrable", "revisar") or row["locked"]:
        raise ValueError(f"No se archiva {path}: {row['clase']} — {row.get('motivo', 'bloqueado')}.")
    keep, dropped, big, ignored, ign_kb = _plan(path)
    if big:
        raise ValueError(f"No se archiva {path}: archivos sin commit de más de {MAX_FILE_MB} MB ({', '.join(big[:3])}).")
    if ign_kb > MAX_IGNORED_MB * 1024:
        raise ValueError(f"No se archiva {path}: {ign_kb // 1024} MB de ignorados no generados ({', '.join(ignored[:3])}).")
    summary = (f"{row['repo']} {row['branch']}: {row['cambios']} cambios, {len(keep)} archivos nuevos, "
               f"{len(ignored)} ignorados copiados, {len(dropped)} carpetas regenerables descartadas")
    if dry_run:
        return f"Archivaría {path} — {summary}."
    head = (git(path, "rev-parse", "HEAD") or "").strip()
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", Path(path).name).strip("-") or "wt"
    ref = f"refs/archivo/{time.strftime('%Y%m%d')}/{slug}"
    n = 2
    while git(repo, "rev-parse", "-q", "--verify", ref):
        ref = f"refs/archivo/{time.strftime('%Y%m%d')}/{slug}-{n}"
        n += 1
    # Instantánea con un índice temporal: no toca el índice del worktree ni el stash compartido del repo.
    gitdir = (git(path, "rev-parse", "--absolute-git-dir") or "").strip()
    env = dict(os.environ, GIT_INDEX_FILE=os.path.join(gitdir, "archivo.index"))
    run = lambda *a, **k: subprocess.run(["git", "-C", path, *a], env=env, capture_output=True, text=True, check=True, **k)
    try:
        run("read-tree", "HEAD")
        run("add", "-u")  # cambios y borrados de archivos rastreados
        if keep:
            run("add", "-f", "--pathspec-from-file=-", "--pathspec-file-nul", input="\0".join(keep))
        tree = run("write-tree").stdout.strip()
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(env["GIT_INDEX_FILE"])
    commit = subprocess.run(["git", "-C", path, "commit-tree", tree, "-p", head, "-m", f"archivo: {path} ({row['branch']})"],
                            capture_output=True, text=True, check=True).stdout.strip()
    names = set((git(path, "ls-tree", "-r", "-z", "--name-only", commit) or "").split("\0"))
    missing = [f for f in keep if f not in names and not os.path.isdir(os.path.join(path, f))]
    if missing:
        raise ValueError(f"No se archiva {path}: la instantánea no contiene {', '.join(missing[:3])}.")
    subprocess.run(["git", "-C", str(repo), "update-ref", ref, commit], check=True)
    dest = ARCHIVE / row["repo"] / ref.split("refs/archivo/", 1)[1]
    for rel in ignored:
        src, dst = os.path.join(path, rel), dest / "ignorados" / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if os.path.isdir(src) and not os.path.islink(src):
            shutil.copytree(src, dst, symlinks=True, dirs_exist_ok=True)
        else:
            shutil.copy2(src, dst, follow_symlinks=False)
    manifest = {"repo": str(repo), "path": path, "branch": row["branch"], "head": head, "ref": ref, "commit": commit,
                "ignorados": ignored, "descartados": dropped, "fecha": time.strftime("%F %T"), "motivo": row.get("motivo")}
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2))
    with open(ARCHIVE / "indice.jsonl", "a") as fh:
        fh.write(json.dumps(manifest, ensure_ascii=False) + "\n")
    # Último control: si alguien lo abrió mientras tanto, no se quita.
    if any(c == path or c.startswith(path + "/") for c in process_cwds()):
        raise ValueError(f"No se quita {path}: un proceso lo abrió durante el archivado (instantánea guardada en {ref}).")
    # --force es seguro aquí y solo aquí: todo lo no regenerable ya está en la ref y en la copia de ignorados.
    r = subprocess.run(["git", "-C", str(repo), "worktree", "remove", "--force", path], capture_output=True, text=True)
    if r.returncode != 0:
        raise ValueError(f"Instantánea en {ref}, pero no se quitó {path}: {r.stderr.strip()}")
    return f"Archivado {path} -> {ref} — {summary}."


def restore(ref, target=None):
    """Recrea un worktree archivado: rama (o HEAD), cambios sin commit y archivos ignorados copiados."""
    entries = [json.loads(l) for l in open(ARCHIVE / "indice.jsonl")] if (ARCHIVE / "indice.jsonl").exists() else []
    m = next((e for e in reversed(entries) if ref in (e["ref"], e["ref"].split("/")[-1], e["path"])), None)
    if not m:
        raise ValueError(f"No hay archivo para {ref}. Ver {ARCHIVE / 'indice.jsonl'}.")
    target = str(Path(target or m["path"]).expanduser())
    if os.path.exists(target):
        raise ValueError(f"{target} ya existe; indicar otra ruta.")
    repo, branch = m["repo"], m["branch"]
    in_use = branch in (git(repo, "worktree", "list", "--porcelain") or "")
    at_head = branch != "(detached)" and (git(repo, "rev-parse", "-q", "--verify", f"refs/heads/{branch}") or "").strip() == m["head"]
    args = [target, branch] if at_head and not in_use else ["--detach", target, m["head"]]
    subprocess.run(["git", "-C", repo, "worktree", "add", *args], check=True, capture_output=True, text=True)
    subprocess.run(["git", "-C", target, "checkout", m["commit"], "--", "."], check=True, capture_output=True)
    subprocess.run(["git", "-C", target, "reset", "-q"], check=True)  # deja los cambios sin preparar, como estaban
    for f in _z(target, "diff", "-z", "--name-only", "--diff-filter=D", m["head"], m["commit"]):
        with contextlib.suppress(FileNotFoundError):
            os.unlink(os.path.join(target, f))
    src = ARCHIVE / Path(m["repo"]).name / m["ref"].split("refs/archivo/", 1)[1] / "ignorados"
    if src.is_dir():
        shutil.copytree(src, target, symlinks=True, dirs_exist_ok=True)
    return f"Restaurado {m['ref']} en {target} ({'rama ' + branch if '--detach' not in args else 'HEAD ' + m['head'][:9]})."
