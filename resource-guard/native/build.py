#!/usr/bin/env python3
"""Build a local SwiftUI app using Xcode, with no downloaded packages."""
import argparse
import hashlib
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import tempfile


VERSION = "0.9.0"
BUILD = "11"
ENGINE_MODULES = ("resource_projects.py", "resource_alerts.py", "resource_docker.py",
                  "resource_docker_actions.py", "resource_storage.py", "resource_worktrees.py",
                  "resource_capacity.py")
MAINTENANCE_MODULES = ("resource_disk_audit.py", "resource_cleanup_policy.py",
                       "resource_disk_cleanup.py", "install_disk_audit.py")


def verify_signature(app):
    subprocess.run(["codesign", "--verify", "--strict", "--all-architectures", str(app)],
                   check=True, timeout=30)


def verified_repack_files(app, debug):
    verify_signature(app)
    contents = app / "Contents"
    with (contents / "Info.plist").open("rb") as stream:
        info = plistlib.load(stream)
    executable = "RecursosReview" if debug else "Recursos"
    bundle_id = "mx.marketinc.recursos.review" if debug else "mx.marketinc.recursos"
    if (info.get("CFBundleShortVersionString"), info.get("CFBundleVersion"),
            info.get("CFBundleExecutable"), info.get("CFBundleIdentifier")) != (
            "0.8.0", "10", executable, bundle_id):
        raise SystemExit("La copia de origen debe ser un bundle firmado de Recursos 0.8.0 (10).")
    paths = (contents / "MacOS" / executable, contents / "Helpers/RecursosFileHelper",
             contents / "Resources/AppIcon.icns")
    if any(not path.is_file() or path.resolve() != path for path in paths):
        raise SystemExit("El bundle de origen contiene un archivo faltante o enlazado.")
    return {path: file_digest(path) for path in paths}


def file_digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def build(output, debug=False, repack_from=None):
    native = Path(__file__).resolve().parent
    skill = native.parent
    cache = Path.home() / "Library/Caches/resource-guard/swift-build"
    configuration = "debug" if debug else "release"
    args = ["xcrun", "swift", "build", "--package-path", str(native), "--scratch-path", str(cache),
            "--configuration", configuration, "--jobs", "2"]
    if output.exists() or output.is_symlink():
        raise SystemExit(f"El destino ya existe: {output}. Compilar a otra ruta y revisar antes de reemplazarlo.")
    for module in MAINTENANCE_MODULES:
        if not (skill / "scripts" / module).is_file():
            raise SystemExit(f"Falta el módulo de mantenimiento {module}.")
    if repack_from is None:
        if shutil.disk_usage(native).free <= 2 * 1024**3:
            raise SystemExit("Espacio insuficiente para compilar: se requieren más de 2 GiB libres.")
        subprocess.run(["nice", "-n", "10", *args], check=True)
        binary_path = Path(subprocess.check_output([*args, "--show-bin-path"], text=True).strip())
    else:
        repack_from = repack_from.resolve(strict=True)
        reused = verified_repack_files(repack_from, debug)
    staging = Path(tempfile.mkdtemp(prefix="recursos-app-")) / "Recursos.app"
    macos = staging / "Contents/MacOS"
    resources = staging / "Contents/Resources"
    executable_name = "RecursosReview" if debug else "Recursos"
    app_name = "Recursos Review" if debug else "Recursos"
    macos.mkdir(parents=True)
    (resources / "engine/scripts").mkdir(parents=True)
    (resources / "engine/assets").mkdir(parents=True)
    helpers = staging / "Contents/Helpers"
    helpers.mkdir()
    if repack_from is None:
        shutil.copy2(binary_path / "Recursos", macos / executable_name)
        shutil.copy2(binary_path / "RecursosFileHelper", helpers / "RecursosFileHelper")
    else:
        for original, expected in reused.items():
            destination = staging / original.relative_to(repack_from)
            shutil.copy2(original, destination)
            if file_digest(destination) != expected:
                raise SystemExit(f"Cambió {original.name} al preparar la copia.")
        verify_signature(repack_from)
    shutil.copy2(skill / "scripts/recursos.py", resources / "engine/scripts/recursos.py")
    for module in ENGINE_MODULES:
        if (skill / "scripts" / module).exists():
            shutil.copy2(skill / "scripts" / module, resources / "engine/scripts" / module)
    for module in MAINTENANCE_MODULES:
        shutil.copy2(skill / "scripts" / module, resources / "engine/scripts" / module)
    shutil.copy2(skill / "assets/panel.html", resources / "engine/assets/panel.html")
    info = {"CFBundleName":app_name, "CFBundleDisplayName":app_name, "CFBundleExecutable":executable_name,
            "CFBundleIdentifier":"mx.marketinc.recursos.review" if debug else "mx.marketinc.recursos", "CFBundlePackageType":"APPL",
            "CFBundleShortVersionString":VERSION, "CFBundleVersion":BUILD, "LSMinimumSystemVersion":"14.0",
            "NSHighResolutionCapable":True, "NSPrincipalClass":"NSApplication",
            "ResourceGuardPython":sys.executable, "CFBundleIconFile":"AppIcon",
            "NSAppTransportSecurity":{"NSAllowsLocalNetworking":True}}
    with (staging / "Contents/Info.plist").open("wb") as stream:
        plistlib.dump(info, stream)
    if repack_from is None:
        iconset = staging.parent / "Recursos.iconset"
        subprocess.run(["xcrun", "swift", str(native / "Support/Icon.swift"), str(iconset)], check=True)
        subprocess.run(["iconutil", "-c", "icns", "-o", str(resources / "AppIcon.icns"), str(iconset)], check=True)
    subprocess.run(["codesign", "--force", "--sign", "-", str(staging)], check=True, timeout=30)
    verify_signature(staging)
    output.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(staging, output)
    print("App creada:", output)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--debug", action="store_true")
    parser.add_argument("--repack-from", type=Path, help="Reutilizar binarios verificados de un bundle 0.8.0.")
    parser.add_argument("--output", type=Path, default=Path.home() / "Applications/Recursos.app")
    args = parser.parse_args()
    build(args.output.expanduser().absolute(), args.debug, args.repack_from)
