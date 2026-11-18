#!/usr/bin/env python3
"""Generate or install only the passive launchd disk audit."""
import argparse
from contextlib import contextmanager
import os
from pathlib import Path
import plistlib
import secrets
import stat
import subprocess
import sys

from resource_disk_audit import audit_directory, create_exclusive, directory, fingerprint, identity, read_private


LABEL = "agency.marketinc.disk-audit"
DEFAULT_STATE = Path.home() / "Library/Application Support/resource-guard"
SCRIPTS = Path(__file__).resolve().parent


def render_plist(state):
    return plistlib.dumps({
        "Label": LABEL,
        "ProgramArguments": [str(Path(sys.executable).absolute()), "-B", str(SCRIPTS / "recursos.py"),
                             "disco", "auditar", "--periodico"],
        "EnvironmentVariables": {
            "PYTHONDONTWRITEBYTECODE": "1",
            "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
            "RESOURCE_GUARD_STATE": str(state.absolute()),
        },
        "StartInterval": 21600,
        "Nice": 15,
        "LowPriorityIO": True,
        "RunAtLoad": True,
    })


def verify_existing(parent, name, data):
    try:
        existing, info = read_private(parent, name, len(data), single_link=False)
    except FileNotFoundError:
        raise
    except OSError as exc:
        raise FileExistsError("El destino existe y no se pudo verificar. Use --output con otra ruta.") from exc
    if existing != data:
        raise FileExistsError("El destino contiene otro plist. Use --output con otra ruta.")
    return info


def write_plist(path, data):
    """Publish a complete private file atomically, or verify the existing bytes."""
    path = path.absolute()
    with directory(path.parent) as parent:
        mode = os.fstat(parent).st_mode
        if mode & 0o022 and not mode & stat.S_ISVTX:
            raise PermissionError("El directorio de destino permite sustituir archivos de otros usuarios.")
        try:
            verify_existing(parent, path.name, data)
        except FileNotFoundError:
            try:
                create_exclusive(parent, path.name, data)
            except FileExistsError:
                verify_existing(parent, path.name, data)
                os.fsync(parent)
                return False
            return True
        return False


def launchctl(*args):
    return subprocess.run(("/bin/launchctl", *args), stdin=subprocess.DEVNULL,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                          timeout=5, check=False).returncode


@contextmanager
def stage_bootstrap_plist(data):
    state = Path(plistlib.loads(data)["EnvironmentVariables"]["RESOURCE_GUARD_STATE"])
    name = "disk-audit-" + secrets.token_hex(12)
    staged = state / "maintenance" / name / f"{LABEL}.plist"
    # Retain the private source for launchd. A reused pathname must never trigger cleanup.
    with audit_directory(state) as parent:
        os.mkdir(name, 0o700, dir_fd=parent)
        staging = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
        try:
            stage_info = os.fstat(staging)
            if stage_info.st_uid != os.getuid() or stat.S_IMODE(stage_info.st_mode) != 0o700:
                raise PermissionError("Directorio de preparación del plist ajeno o con permisos inseguros.")
            fd = os.open(staged.name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                         0o600, dir_fd=staging)
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
                original = os.fstat(handle.fileno())
            os.fsync(staging)
            os.fsync(parent)
            yield staged, stage_info, original
        finally:
            os.close(staging)


def install_job(destination, data):
    destination = destination.absolute()
    write_plist(destination, data)
    domain = f"gui/{os.getuid()}"
    service = f"{domain}/{LABEL}"
    with directory(destination.parent) as parent:
        info = os.fstat(parent)
        original = verify_existing(parent, destination.name, data)
        if launchctl("print", service) == 0:
            return
        if info.st_uid != os.getuid() or info.st_mode & 0o022:
            raise PermissionError("LaunchAgents debe pertenecer al usuario y estar protegido contra escritura ajena.")
        # launchctl opens its argument by path. Give it a separate private copy.
        with stage_bootstrap_plist(data) as (staged, stage_info, staged_original):
            if launchctl("enable", service):
                raise OSError(f"launchctl no pudo habilitar {service}.")
            with directory(destination.parent) as current_parent:
                current = verify_existing(current_parent, destination.name, data)
                if (identity(info) != identity(os.fstat(current_parent))
                        or fingerprint(original, single_link=False) != fingerprint(current, single_link=False)):
                    raise OSError("El destino del plist cambió durante la instalación.")
            with directory(staged.parent) as current_staging:
                current_stage_info = os.fstat(current_staging)
                if (identity(stage_info) != identity(current_stage_info)
                        or stage_info.st_uid != current_stage_info.st_uid
                        or stage_info.st_mode != current_stage_info.st_mode):
                    raise OSError("El directorio de preparación del plist cambió durante la instalación.")
                staged_data, staged_current = read_private(current_staging, staged.name, len(data))
                if staged_data != data or fingerprint(staged_original) != fingerprint(staged_current):
                    raise OSError("El plist preparado cambió durante la instalación.")
            if launchctl("bootstrap", domain, str(staged)):
                raise OSError(f"launchctl no pudo registrar {service}.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output", type=Path, help="Escribir un plist de revisión sin cambiar servicios.")
    mode.add_argument("--install", action="store_true", help=f"Instalar {LABEL} en la sesión gráfica del usuario.")
    args = parser.parse_args(argv)
    state = Path(os.environ.get("RESOURCE_GUARD_STATE", str(DEFAULT_STATE)))
    data = render_plist(state)
    destination = args.output or Path.home() / "Library/LaunchAgents" / f"{LABEL}.plist"
    try:
        if args.install:
            install_job(destination, data)
        else:
            write_plist(destination, data)
    except (OSError, subprocess.SubprocessError) as exc:
        print(f"Plist de auditoría: {exc}", file=sys.stderr)
        return 1
    print(destination.absolute())
    return 0


if __name__ == "__main__":
    sys.exit(main())
