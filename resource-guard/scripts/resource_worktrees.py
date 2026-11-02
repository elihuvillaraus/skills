"""Inventario y cierre seguro de worktrees de git. Solo biblioteca estándar.

Clases:
  huerfano  registro sin carpeta; `podar` lo quita (git worktree prune, solo metadatos).
  cerrable  su HEAD ya está en una rama remota o en la principal (ancestro o todos los commits aplicados),
            sin cambios rastreados ni archivos sin seguimiento, y ningún proceso lo usa.
  activo    algún proceso tiene su cwd dentro, o hubo commit/cambio en los últimos 7 días.
  revisar   todo lo demás: trabajo sin mergear o cambios sin commit. Nunca se cierra solo.
"""
import os
import shutil
import subprocess
import time
from pathlib import Path

GENERATED = {"node_modules", ".next", ".turbo", "dist", "build", ".expo", "coverage", ".cache",
             ".playwright-cli", "playwright-report", "test-results", "__pycache__", ".pytest_cache",
             ".venv", "venv", "target", ".parcel-cache", ".vercel", "out", ".swc", ".impeccable", "ios", "android",
             "Pods", ".gradle", "DerivedData"}
GENERATED_SUFFIXES = (".tsbuildinfo", ".log", ".pyc", ".egg-info")
GENERATED_FILES = {".DS_Store", "next-env.d.ts", "expo-env.d.ts"}
ACTIVE_DAYS = 7


def generated(rel):
    name = Path(rel).name
    return name in GENERATED or name in GENERATED_FILES or name.endswith(GENERATED_SUFFIXES)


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
