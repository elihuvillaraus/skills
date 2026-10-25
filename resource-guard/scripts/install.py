#!/usr/bin/env python3
"""Install local entry points without replacing existing user files."""
from pathlib import Path


def link(path, target):
    if path.is_symlink() and path.resolve() == target.resolve():
        return
    if path.exists() or path.is_symlink():
        raise SystemExit(f"No sobrescribir {path}: ya existe y no apunta a esta skill.")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.symlink_to(target)
    print(f"Instalado {path}")


def main():
    root = Path(__file__).resolve().parent.parent
    script = root / "scripts/recursos.py"
    script.chmod(0o755)
    home = Path.home()
    for name in ("recursos", "test-safe"):
        link(home / ".local/bin" / name, script)
    for provider in (".claude", ".codex"):
        link(home / provider / "skills/resource-guard", root)


if __name__ == "__main__":
    main()
