"""Verify an already-built DEBUG bundle against its own isolated engine."""
import argparse
import json
import os
from pathlib import Path
import plistlib
import signal
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request

parser = argparse.ArgumentParser()
parser.add_argument("--app", required=True, type=Path)
parser.add_argument("--output", required=True, type=Path)
args = parser.parse_args()
app, output = args.app.resolve(), args.output.resolve()
output.mkdir(parents=True, exist_ok=True)
state = Path(tempfile.mkdtemp(prefix="recursos-monitor-review-"))
env = {**os.environ, "RESOURCE_GUARD_STATE": str(state), "PYTHONDONTWRITEBYTECODE": "1"}
scripts = app / "Contents/Resources/engine/scripts"
for name in ("resource_capacity.py", "resource_worktrees.py"):
    assert (scripts / name).is_file(), name
subprocess.run(["codesign", "--verify", "--deep", "--strict", str(app)], check=True, timeout=15)
engine_log = (state / "engine.txt").open("w")
engine = subprocess.Popen(["nice", "-n", "10", sys.executable, "-B", str(scripts / "recursos.py"), "panel", "--port", "0"],
                          env=env, stdout=engine_log, stderr=subprocess.STDOUT, start_new_session=True)
review = None
try:
    deadline = time.monotonic() + 12
    while not (state / "panel.json").exists():
        if engine.poll() is not None or time.monotonic() >= deadline:
            raise RuntimeError("Isolated packaged engine did not publish metadata")
        time.sleep(.1)
    panel = json.loads((state / "panel.json").read_text())
    parts = urllib.parse.urlsplit(panel["url"])
    def snapshot():
        req = urllib.request.Request(f"http://127.0.0.1:{parts.port}/api/state", headers={"X-Recursos-Token": parts.fragment})
        with urllib.request.urlopen(req, timeout=22) as response:
            return json.load(response)
    snapshot()
    time.sleep(8.2)
    current = snapshot()
    assert current.get("capacity", {}).get("version") == 1
    info = plistlib.loads((app / "Contents/Info.plist").read_bytes())
    (output / "engine.json").write_text(json.dumps({"pid": engine.pid, "start": panel["start"], "state_directory": str(state),
        "version": info["CFBundleShortVersionString"], "build": info["CFBundleVersion"], "capacity": current["capacity"],
        "per_core_measurement": current["system"].get("per_core_measurement"), "process_count": len(current["processes"])}, indent=2))
    print("Authenticated packaged engine: capacity.version=1", flush=True)
    for label, extra in (("regular", []), ("compact", ["--capture-compact"])):
        destination = output / label
        destination.mkdir(exist_ok=True)
        with (state / (label + ".txt")).open("w") as log:
            review = subprocess.Popen(["nice", "-n", "10", str(app / "Contents/MacOS/RecursosReview"), "--panel-info", str(state / "panel.json"),
                "--capture-directory", str(destination), "--capture-ui-review", "--capture-sections", "overview,hardware", "--capture-live", *extra],
                env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
            assert review.wait(timeout=55) == 0
        assert len(list(destination.glob("*.png"))) == 4
        print(label + ": four native captures", flush=True)
    subprocess.run(["codesign", "--verify", "--deep", "--strict", str(app)], check=True, timeout=15)
finally:
    for process in (review, engine):
        if process is not None and process.poll() is None:
            os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=3)
    engine_log.close()
    print("Owned review processes stopped", flush=True)
