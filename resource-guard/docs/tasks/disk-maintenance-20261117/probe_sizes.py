"""Read-only, paced du evidence for this investigation; never removes files."""
import argparse
import datetime
import json
import os
from pathlib import Path
import pty
import resource
import shutil
import signal
import subprocess
import time

parser = argparse.ArgumentParser()
parser.add_argument("--output", type=Path, required=True)
parser.add_argument("--seconds", type=int, default=300)
parser.add_argument("--depth", type=int, default=1)
parser.add_argument("--ignore", action="append", default=[])
parser.add_argument("paths", nargs="+", type=Path)
args = parser.parse_args()
assert 1 <= args.seconds <= 600
assert 0 <= args.depth <= 4
args.output.parent.mkdir(parents=True, exist_ok=True)
master, slave = pty.openpty()
os.set_blocking(master, False)
raw = bytearray()
start = time.monotonic()
usage = resource.getrusage(resource.RUSAGE_CHILDREN)
errors_path = args.output.with_suffix(".errors.txt")
errors = errors_path.open("w")
argv = [shutil.which("taskpolicy"), "-b", shutil.which("nice"), "-n", "19", shutil.which("du"),
        "-x", "-k", "-d", str(args.depth)]
for pattern in args.ignore:
    argv.extend(["-I", pattern])
argv.extend(map(str, args.paths))
assert all(argv)
child = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=slave, stderr=errors, start_new_session=True)
os.close(slave)

def drain():
    while True:
        try:
            chunk = os.read(master, 65536)
        except (BlockingIOError, OSError):
            break
        if not chunk:
            break
        if len(raw) + len(chunk) > 1048576:
            raise RuntimeError("Probe output exceeded its bound")
        raw.extend(chunk)

expired = False
try:
    while child.poll() is None:
        if time.monotonic() - start >= args.seconds:
            expired = True
            break
        try:
            child.send_signal(signal.SIGCONT)
        except ProcessLookupError:
            break
        time.sleep(.1)
        if child.poll() is None:
            try:
                child.send_signal(signal.SIGSTOP)
            except ProcessLookupError:
                break
        drain()
        args.output.with_suffix(".progress.txt").write_bytes(raw)
        time.sleep(.4)
finally:
    if child.poll() is None:
        child.send_signal(signal.SIGCONT)
        child.terminate()
        try:
            child.wait(timeout=3)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait(timeout=2)
    drain()
    os.close(master)
    errors.close()

text = raw.decode(errors="replace").replace("\r\n", "\n")
args.output.with_suffix(".raw.txt").write_text(text)
rows = []
for line in text.splitlines():
    try:
        size, path = line.split("\t", 1)
        rows.append({"path": path, "du_allocated_bytes": int(size.strip()) * 1024})
    except ValueError:
        pass
rows.sort(key=lambda row: row["du_allocated_bytes"], reverse=True)
elapsed = time.monotonic() - start
after = resource.getrusage(resource.RUSAGE_CHILDREN)
cpu = after.ru_utime + after.ru_stime - usage.ru_utime - usage.ru_stime
report = {"at": datetime.datetime.now(datetime.timezone.utc).isoformat(), "argv": argv,
          "on_seconds": .1, "off_seconds": .4, "wall_seconds": elapsed, "child_cpu_seconds": cpu,
          "one_core_average_percent": 100 * cpu / elapsed, "timeout": expired, "exit_code": child.returncode,
          "coverage": "partial" if expired or child.returncode else "complete", "error_log": str(errors_path),
          "rows": rows, "limitation": "du assigned blocks may be shared by APFS; denied/missing scopes unknown; parents and children overlap"}
args.output.write_text(json.dumps(report, indent=2))
print(json.dumps({**report, "rows": rows[:20]}, indent=2))
