#!/usr/bin/env python3
"""Build a local SwiftUI app using Xcode, with no downloaded packages."""
import argparse
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import tempfile


def build(output, debug=False):
    native = Path(__file__).resolve().parent
    skill = native.parent
    cache = Path.home() / "Library/Caches/resource-guard/swift-build"
    configuration = "debug" if debug else "release"
    args = ["xcrun", "swift", "build", "--package-path", str(native), "--scratch-path", str(cache),
            "--configuration", configuration, "--jobs", "2"]
    if shutil.disk_usage(native).free <= 2 * 1024**3:
        raise SystemExit("Espacio insuficiente para compilar: se requieren más de 2 GiB libres.")
    subprocess.run(["nice", "-n", "10", *args], check=True)
    binary_path = subprocess.check_output([*args, "--show-bin-path"], text=True).strip()
    if output.exists():
        raise SystemExit(f"El destino ya existe: {output}. Compilar a otra ruta y revisar antes de reemplazarlo.")
    staging = Path(tempfile.mkdtemp(prefix="recursos-app-")) / "Recursos.app"
    macos = staging / "Contents/MacOS"
    resources = staging / "Contents/Resources"
    executable_name = "RecursosReview" if debug else "Recursos"
    app_name = "Recursos Review" if debug else "Recursos"
    macos.mkdir(parents=True)
    (resources / "engine/scripts").mkdir(parents=True)
    (resources / "engine/assets").mkdir(parents=True)
    shutil.copy2(Path(binary_path) / "Recursos", macos / executable_name)
    helpers = staging / "Contents/Helpers"
    helpers.mkdir()
    shutil.copy2(Path(binary_path) / "RecursosFileHelper", helpers / "RecursosFileHelper")
    shutil.copy2(skill / "scripts/recursos.py", resources / "engine/scripts/recursos.py")
    for module in ("resource_projects.py", "resource_alerts.py", "resource_docker.py", "resource_docker_actions.py", "resource_storage.py", "resource_worktrees.py", "resource_capacity.py"):
        if (skill / "scripts" / module).exists():
            shutil.copy2(skill / "scripts" / module, resources / "engine/scripts" / module)
    shutil.copy2(skill / "assets/panel.html", resources / "engine/assets/panel.html")
    info = {"CFBundleName":app_name, "CFBundleDisplayName":app_name, "CFBundleExecutable":executable_name,
            "CFBundleIdentifier":"mx.marketinc.recursos.review" if debug else "mx.marketinc.recursos", "CFBundlePackageType":"APPL",
            "CFBundleShortVersionString":"0.8.0", "CFBundleVersion":"10", "LSMinimumSystemVersion":"14.0",
            "NSHighResolutionCapable":True, "NSPrincipalClass":"NSApplication",
            "ResourceGuardPython":sys.executable, "CFBundleIconFile":"AppIcon",
            "NSAppTransportSecurity":{"NSAllowsLocalNetworking":True}}
    with (staging / "Contents/Info.plist").open("wb") as stream:
        plistlib.dump(info, stream)
    iconset = staging.parent / "Recursos.iconset"
    subprocess.run(["xcrun", "swift", str(native / "Support/Icon.swift"), str(iconset)], check=True)
    subprocess.run(["iconutil", "-c", "icns", "-o", str(resources / "AppIcon.icns"), str(iconset)], check=True)
    subprocess.run(["codesign", "--force", "--sign", "-", str(staging)], check=True)
    output.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(staging, output)
    print("App creada:", output)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--debug", action="store_true")
    parser.add_argument("--output", type=Path, default=Path.home() / "Applications/Recursos.app")
    args = parser.parse_args()
    build(args.output.expanduser().resolve(), args.debug)
