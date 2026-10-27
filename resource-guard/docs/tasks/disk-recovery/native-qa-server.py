#!/usr/bin/env python3
"""Disposable native integration server; never uses the production queue/state."""
import json, os, pathlib, subprocess, sys, tempfile
root = pathlib.Path(__file__).resolve().parents[3]
cache = pathlib.Path.home() / "Library/Caches/resource-guard"
cache.mkdir(parents=True, exist_ok=True)
base = pathlib.Path(tempfile.mkdtemp(prefix="storage-native-qa-", dir=cache))
project = base / "project"
project.mkdir()
(project / "package.json").write_text('{"name":"disposable-storage-qa","private":true}')
(project / ".gitignore").write_text(".next/\n.turbo/\n")
def git(*args):
    subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false", "-c", "commit.gpgsign=false", "-C", str(project), *args], check=True, capture_output=True)
git("init", "-q")
git("add", "package.json", ".gitignore")
git("-c", "user.name=Resource Guard QA", "-c", "user.email=fixture@localhost", "commit", "-qm", "Disposable filesystem integration fixture")
for name in [".next", ".turbo"]:
    target = project / name
    target.mkdir()
    (target / "disposable-build.bin").write_bytes(b"generated fixture\n" * 512)
(project / "unselected-user-source.txt").write_text("This sibling must remain unchanged.\n")
state = base / "state"
os.environ["RESOURCE_GUARD_STATE"] = str(state)
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
sys.path.insert(0, str(root / "scripts"))
import recursos
recursos.resource_storage.default_roots = lambda: {"Development integration fixture": project}
manifest = {"root": str(base), "project": str(project), "state": str(state), "panel_info": str(state / "panel.json"), "server_pid": os.getpid(), "scope": "Only self-created disposable fixtures; no user cleanup targets."}
manifest_path = pathlib.Path(__file__).with_name("native-qa-manifest.json")
manifest_path.write_text(json.dumps(manifest, indent=2))
recursos.serve_panel(0)
