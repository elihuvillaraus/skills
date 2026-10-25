#!/usr/bin/env python3
"""Local macOS resource monitor and cooperative FIFO test queue. Standard library only."""
import argparse
import concurrent.futures
import contextlib
import ctypes
import fcntl
import functools
import http.server
import json
import os
import plistlib
import urllib.parse
from pathlib import Path
import re
import secrets
import shlex
import shutil
import signal
import subprocess
import sys
import threading
import time
import uuid

ROOT = Path(__file__).resolve().parent.parent
STATE = Path(os.environ.get("RESOURCE_GUARD_STATE", str(Path.home() / "Library/Application Support/resource-guard")))
ACTIVE = {"queued", "running"}
_cwd_cache = {}
_cpu_previous = None
_core_previous = None
_process_previous = {}
_process_history = {}
_process_lock = threading.Lock()


def command(args, timeout=10):
    return subprocess.check_output(args, text=True, stderr=subprocess.DEVNULL, timeout=timeout).strip()


def initialize():
    STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    STATE.chmod(0o700)
    (STATE / "jobs").mkdir(exist_ok=True, mode=0o700)


def write_json(path, value):
    temp = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as stream:
        json.dump(value, stream, ensure_ascii=False)
    os.replace(temp, path)


def read_json(path):
    try:
        return json.loads(path.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def job_path(job_id):
    if not re.fullmatch(r"[0-9a-f]{12}", job_id):
        raise ValueError("ID de tarea inválido.")
    return STATE / "jobs" / (job_id + ".json")


@contextlib.contextmanager
def queue_guard():
    initialize()
    with (STATE / "queue.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def elapsed_seconds(value):
    days, _, clock = value.rpartition("-")
    values = [int(x) for x in clock.split(":")]
    seconds = sum(v * 60**i for i, v in enumerate(reversed(values)))
    return seconds + (int(days) * 86400 if days else 0)


def process_rows():
    rows = []
    output = command(["ps", "-axo", "pid=,ppid=,pgid=,%cpu=,rss=,etime=,lstart=,tty=,stat=,uid=,command="])
    for line in output.splitlines():
        p = line.split(None, 14)
        if len(p) != 15 or p[12].startswith("Z"):
            continue
        rows.append({"pid": int(p[0]), "ppid": int(p[1]), "pgid": int(p[2]),
                     "cpu": float(p[3]), "rss_bytes": int(p[4]) * 1024,
                     "age": p[5], "age_seconds": elapsed_seconds(p[5]),
                     "start": " ".join(p[6:11]), "tty": p[11], "state": p[12], "uid": int(p[13]), "command": p[14]})
    return rows


@functools.cache
def mach_seconds_per_tick():
    lib=ctypes.CDLL('/usr/lib/libSystem.B.dylib')
    timebase=(ctypes.c_uint32 * 2)()
    lib.mach_timebase_info.argtypes=[ctypes.c_void_p]
    lib.mach_timebase_info.restype=ctypes.c_int
    if lib.mach_timebase_info(ctypes.byref(timebase)) or not timebase[1]:
        raise OSError('Mach timebase unavailable')
    return timebase[0]/timebase[1]/1e9


def process_cpu_seconds(pid):
    # rusage_info_v2 starts with UUID, then user/system Mach absolute ticks.
    try:
        lib = ctypes.CDLL('/usr/lib/libproc.dylib')
        lib.proc_pid_rusage.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_void_p]
        buf = ctypes.create_string_buffer(256)
        if lib.proc_pid_rusage(pid, 2, ctypes.byref(buf)) != 0:
            return None
        values = (ctypes.c_uint64 * 2).from_buffer(buf, 16)
        return sum(values) * mach_seconds_per_tick()
    except (OSError, AttributeError):
        return None


def measure_processes(rows, cumulative=None, now=None):
    global _process_previous
    now = time.monotonic() if now is None else now
    with _process_lock:
        previous = _process_previous
        current = {}
        for row in rows:
            seconds = process_cpu_seconds(row['pid']) if cumulative is None else cumulative.get(row['pid'])
            key = (row['pid'], row['start'])
            old = previous.get(key)
            row.update(cpu_seconds=seconds, observed_seconds=None, cpu_method='ps suavizado: sin línea base')
            if seconds is not None:
                current[key] = (now, seconds)
                if old and now > old[0] and seconds >= old[1]:
                    row.update(cpu=100 * (seconds-old[1])/(now-old[0]), observed_seconds=now-old[0], cpu_method='intervalo libproc')
            history=_process_history.setdefault(key,{'observed_since':time.time(),'last_cpu_activity':None})
            if row['cpu_method']=='intervalo libproc' and row['cpu']>.1:
                history['last_cpu_activity']=time.time()
            row.update(history)
            row['activity'] = ('CPU observada' if row['cpu'] > .1 else 'Sin CPU significativa en la observación') if row['cpu_method']=='intervalo libproc' else 'Actividad no determinada: lectura ps suavizada'
        _process_previous = current
        live = {(r['pid'],r['start']) for r in rows}
        for key in list(_process_history):
            if key not in live:
                _process_history.pop(key,None)
        for key in list(_cwd_cache):
            if key not in live:
                _cwd_cache.pop(key,None)
    return rows


def executable(row):
    try:
        return Path(shlex.split(row['command'])[0]).name
    except (ValueError, IndexError):
        return 'Proceso'


def workload_name(row):
    binary=executable(row)
    text=row['command']
    label=None
    if is_test(row):
        label='Vitest'
    elif is_browser(row) or ('playwright' in text and binary in {'node','bun','playwright'}):
        label='Playwright / navegador'
    elif is_maestro_test(row):
        label='Maestro'
    elif binary in {'node','bun','next','vite','tsc'}:
        if re.search(r'(?:/|\s)(?:vite|next)(?:/|\s|$)',text):
            label='Servidor de desarrollo'
        elif re.search(r'(?:/|\s)tsc(?:\s|$)',text):
            label='TypeScript'
    elif binary.lstrip('-') in {'sh','bash','zsh','fish'}:
        label='Shell'
    elif binary in {'tail','less','more','log'}:
        label='Lector de logs'
    return binary + (' · '+label if label else '')


def agent_provider(row):
    try:
        args = shlex.split(row['command'])
    except ValueError:
        return None
    if not args:
        return None
    binary = Path(args[0]).name
    if binary == 'claude' or '/claude/versions/' in args[0]:
        return 'Claude'
    if binary in {'codex','opencode','copilot'}:
        return {'codex':'Codex','opencode':'OpenCode','copilot':'Copilot'}[binary]
    if binary == 'gh' and len(args)>1 and args[1]=='copilot':
        return 'Copilot'
    if binary in {'node','bun'} and len(args)>1:
        script=args[1]
        for marker,provider in [('@openai/codex/','Codex'),('@anthropic-ai/claude-code/','Claude'),('@github/copilot/','Copilot'),('opencode-ai/','OpenCode')]:
            if marker in script and script.endswith(('.js','.mjs','.cjs')):
                return provider
    return None


def agent_roots(rows):
    by_id={r['pid']:r for r in rows}
    result=[]
    for row in rows:
        provider=agent_provider(row)
        if not provider:
            continue
        parent=by_id.get(row['ppid'])
        # Collapse only known runtime launchers, not independent nested agent CLIs.
        if parent and agent_provider(parent)==provider and executable(parent) in {'node','bun','gh'}:
            continue
        result.append(row)
    return result


def cpu_capacity(cpu, cores):
    return {'core_equivalents':cpu/100, 'capacity_percent':cpu/cores if cores else None}


def agent_sessions(rows):
    roots=agent_roots(rows)
    cache_working_directories(roots)
    result=[]
    for row in roots:
        item=enrich(row,rows)
        match=re.search(r'(?:--resume|-r)\s+([0-9a-f-]{36})(?:\s|$)',row['command'])
        item.update(provider=agent_provider(row),name=executable(row),command=executable(row),session_id=match[1] if match else None)
        item.update(action_capability(row,rows))
        result.append(item)
    return sorted(result,key=lambda r:-r['tree_cpu'])


def same_process(pid, start, expected_command=None):
    try:
        p = next((r for r in process_rows() if r["pid"] == pid), None)
        return bool(p and p["start"] == start and
                    (expected_command is None or p["command"] == expected_command))
    except (subprocess.SubprocessError, OSError):
        return False


def children(rows, pid):
    result, pending = [], [pid]
    by_parent = {}
    for r in rows:
        by_parent.setdefault(r["ppid"], []).append(r)
    seen = {pid}
    while pending:
        for row in by_parent.get(pending.pop(), []):
            if row["pid"] not in seen:
                seen.add(row["pid"])
                result.append(row)
                pending.append(row["pid"])
    return result


def is_claude(row):
    try:
        binary = shlex.split(row["command"])[0]
    except (ValueError, IndexError):
        return False
    return Path(binary).name == "claude" or "/claude/versions/" in binary


def is_test(row):
    c = row["command"]
    try:
        binary = Path(shlex.split(c)[0]).name
    except (ValueError, IndexError):
        return False
    return binary in {"node", "bun", "vitest"} and bool(
        re.search(r"(?:/\.bin/vitest|/vitest(?:\.mjs)?)(?:\s|$)", c))


def is_browser(row):
    return ("/Contents/MacOS/Google Chrome --" in row["command"] and
            "--user-data-dir=" in row["command"] and
            "playwright_chromiumdev_profile" in row["command"])


def is_maestro_test(row):
    c = row["command"]
    return "maestro.cli.AppKt" in c and bool(re.search(r"\s+test(?:\s|$)", c)) and "java" in c.split()[0]


def cache_working_directories(rows):
    now=time.monotonic()
    pending=[r for r in rows if now-_cwd_cache.get((r['pid'],r['start']),(float('-inf'),''))[0]>=60]
    if not pending:
        return
    found={}; current=None
    try:
        text=command(['lsof','-a','-p',','.join(str(r['pid']) for r in pending),'-d','cwd','-Fpn'],timeout=3)
        for line in text.splitlines():
            if line.startswith('p') and line[1:].isdigit():
                current=int(line[1:])
            elif line.startswith('n') and current is not None:
                found[current]=line[1:]
    except (OSError,subprocess.SubprocessError):
        pass
    # Cache negative results too; never retry one lsof per missing root.
    for row in pending:
        _cwd_cache[(row['pid'],row['start'])]=(now,found.get(row['pid'],'Desconocido'))


def cwd_for(row):
    key = (row["pid"], row["start"])
    cached = _cwd_cache.get(key)
    if cached and time.monotonic() - cached[0] < 60:
        return cached[1]
    try:
        out = command(["lsof", "-a", "-p", str(row["pid"]), "-d", "cwd", "-Fn"], timeout=3)
        cwd = next((s[1:] for s in out.splitlines() if s.startswith("n")), "Desconocido")
    except (subprocess.SubprocessError, OSError):
        cwd = "Desconocido"
    _cwd_cache[key] = (time.monotonic(), cwd)
    return cwd


def project_name(cwd):
    parts = Path(cwd).parts
    for anchor in ("SaaS", "Sites"):
        if anchor in parts and parts.index(anchor) + 1 < len(parts):
            return parts[parts.index(anchor) + 1]
    return Path(cwd).name


def enrich(row, rows):
    out = dict(row)
    out["cwd"] = cwd_for(row)
    out["project"] = project_name(out["cwd"])
    tree = [row] + children(rows, row["pid"])
    out['last_cpu_activity'] = max((r.get('last_cpu_activity') for r in tree if r.get('last_cpu_activity') is not None),default=None)
    out['own_cpu'] = row['cpu']
    out['children_cpu'] = sum(r['cpu'] for r in tree[1:])
    out['own_rss_bytes'] = row['rss_bytes']
    out['children_rss_bytes'] = sum(r['rss_bytes'] for r in tree[1:])
    windows = {(r.get('cpu_method'),r.get('observed_seconds')) for r in tree}
    out['cpu_method'] = 'intervalo libproc' if len(windows)==1 and row.get('cpu_method')=='intervalo libproc' else 'mixto/respaldo: árbol vivo'
    dominant='CPU de descendientes domina' if out['children_cpu']>out['own_cpu'] else row.get('activity','Actividad no determinada')
    parent='; sin padre de sesión (PPID 1), no prueba abandono' if row['ppid']==1 else ''
    out['activity'] = dominant + '; alcance: árbol vivo; edad es duración del proceso' + parent
    out.update(cpu_capacity(sum(r['cpu'] for r in tree),os.cpu_count()))
    out["tree_cpu"] = round(sum(r["cpu"] for r in tree), 3)
    out["tree_rss_bytes"] = sum(r["rss_bytes"] for r in tree)
    return out


def claude_sessions(rows):
    return [row for row in agent_sessions(rows) if row['provider']=='Claude']


def browser_sessions(rows):
    by_id = {r["pid"]: r for r in rows}
    result = []
    for row in rows:
        if not is_browser(row):
            continue
        parent = by_id.get(row["ppid"], {})
        r = enrich(row, rows)
        m = re.search(r"--daemon-session=(\S+)", parent.get("command", ""))
        r["session"] = Path(m[1]).name if m else "Playwright"
        r["command"] = "Chrome automatizado"
        result.append(r)
    return sorted(result, key=lambda r: -r["age_seconds"])


def simulators(rows):
    try:
        data = json.loads(command(["xcrun", "simctl", "list", "devices", "booted", "--json"], timeout=8))
    except (subprocess.SubprocessError, OSError, json.JSONDecodeError):
        return []
    tests = [r for r in rows if is_maestro_test(r)]
    result = []
    for runtime, devices in data.get("devices", {}).items():
        for d in devices:
            if d.get("state") != "Booted":
                continue
            active = any(d["udid"] in r["command"] or "--device" not in r["command"] for r in tests)
            result.append({"name": d["name"], "udid": d["udid"], "runtime": runtime.rsplit(".", 1)[-1], "active_test": active})
    return result


def diagnostic_services(rows, devices):
    by_id = {r["pid"]: r for r in rows}
    by_device = {d["udid"]: d for d in devices}
    result = []
    for row in rows:
        if not row["command"].endswith("/usr/libexec/diagnosticd"):
            continue
        item = dict(row)
        parent = by_id.get(row["ppid"], {})
        match = re.search(r"/Devices/([A-Fa-f0-9-]{36})/", parent.get("command", ""))
        device = by_device.get(match[1]) if match else None
        item.update(name="diagnosticd", source=device["name"] if device else ("Simulador de iOS" if match else "macOS"),
                    device_udid=match[1] if match else None, active_test=device["active_test"] if device else False)
        result.append(item)
    return sorted(result, key=lambda r: -r["cpu"])


def jobs():
    initialize()
    return sorted((j for path in (STATE / "jobs").glob("*.json") if (j := read_json(path))),
                  key=lambda j: j["created_ns"], reverse=True)


def reap_jobs(rows):
    by_id = {r["pid"]: r for r in rows}
    for job in jobs():
        owner = by_id.get(job["owner_pid"])
        if job["status"] in ACTIVE and (not owner or owner["start"] != job["owner_start"]):
            job.update(status="abandoned", finished=time.time())
            write_json(job_path(job["id"]), job)


def external_tests(rows, all_jobs):
    managed = set()
    for j in all_jobs:
        # Include surviving children of a wrapper that was killed.
        if j["status"] in ACTIVE and j.get("child_pid") and same_row(rows, j["child_pid"], j.get("child_start")):
            managed.add(j["child_pid"])
            managed.update(r["pid"] for r in children(rows, j["child_pid"]))
    return [enrich(r, rows) for r in rows if is_test(r) and r["pid"] not in managed]


def same_row(rows, pid, start):
    return any(r["pid"] == pid and r["start"] == start for r in rows)


def cpu_ticks():
    lib = ctypes.CDLL("/usr/lib/libSystem.B.dylib")
    lib.mach_host_self.restype = ctypes.c_uint
    lib.mach_host_self.argtypes = []
    lib.host_statistics.argtypes = [ctypes.c_uint, ctypes.c_int, ctypes.POINTER(ctypes.c_uint32), ctypes.POINTER(ctypes.c_uint)]
    lib.host_statistics.restype = ctypes.c_int
    ticks, count = (ctypes.c_uint32 * 4)(), ctypes.c_uint(4)
    if lib.host_statistics(lib.mach_host_self(), 3, ticks, ctypes.byref(count)):
        return None
    return tuple(ticks)


def hardware_metrics():
    global _core_previous
    per_core=[]
    try:
        lib=ctypes.CDLL('/usr/lib/libSystem.B.dylib')
        lib.mach_host_self.restype=ctypes.c_uint
        lib.mach_task_self.restype=ctypes.c_uint
        lib.mach_host_self.argtypes=[]
        lib.mach_task_self.argtypes=[]
        lib.host_processor_info.argtypes=[ctypes.c_uint,ctypes.c_int,ctypes.POINTER(ctypes.c_uint),ctypes.POINTER(ctypes.POINTER(ctypes.c_uint32)),ctypes.POINTER(ctypes.c_uint)]
        lib.host_processor_info.restype=ctypes.c_int
        lib.vm_deallocate.argtypes=[ctypes.c_uint,ctypes.c_uint64,ctypes.c_uint64]
        ptr=ctypes.POINTER(ctypes.c_uint32)(); count=ctypes.c_uint(); n=ctypes.c_uint()
        if lib.host_processor_info(lib.mach_host_self(),2,ctypes.byref(n),ctypes.byref(ptr),ctypes.byref(count))==0:
            current=[tuple(ptr[i*4:i*4+4]) for i in range(n.value)]
            lib.vm_deallocate(lib.mach_task_self(),ctypes.cast(ptr,ctypes.c_void_p).value,count.value*4)
            for i,ticks in enumerate(current):
                old=_core_previous[i] if _core_previous and len(_core_previous)==len(current) else None
                delta=[(a-b)%2**32 for a,b in zip(ticks,old)] if old else []
                per_core.append(100*(sum(delta)-delta[2])/sum(delta) if sum(delta) else None)
            _core_previous=current
    except (OSError,AttributeError):
        pass
    groups=[]
    try:
        levels=int(command(['sysctl','-n','hw.nperflevels']))
        for i in range(min(levels,8)):
            name=command(['sysctl','-n',f'hw.perflevel{i}.name'])
            cores=int(command(['sysctl','-n',f'hw.perflevel{i}.logicalcpu']))
            groups.append({'name':name,'cores':cores})
    except (OSError,ValueError,subprocess.SubprocessError):
        pass
    gpu={'percent':None,'status':'No disponible: el controlador no publica utilización GPU; sin atribución por proceso o núcleo'}
    try:
        data=plistlib.loads(subprocess.check_output(['/usr/sbin/ioreg','-a','-r','-c','AGXAccelerator'],timeout=3,stderr=subprocess.DEVNULL))
        for device in data:
            value=device.get('PerformanceStatistics',{}).get('Device Utilization %')
            if isinstance(value,(int,float)) and not isinstance(value,bool) and 0<=value<=100:
                gpu={'percent':value,'status':'GPU global: IORegistry; sin atribución por proceso o núcleo'}
                break
    except (OSError,ValueError,subprocess.SubprocessError,plistlib.InvalidFileException):
        pass
    return dict(per_core=per_core,core_groups=groups,gpu=gpu,measurement='CPU: deltas Mach; GPU: propiedad opcional del controlador. RAM ocupada incluye caché; RSS no es memoria exclusiva. Sin atribución de proceso a tipo de núcleo.')


def system_metrics():
    global _cpu_previous
    current = cpu_ticks()
    percent = None
    if current and _cpu_previous is None:
        _cpu_previous = current
        time.sleep(.2)
        current = cpu_ticks()
    if current and _cpu_previous:
        delta = [(a - b) % 2**32 for a, b in zip(current, _cpu_previous)]
        if sum(delta):
            percent = round(100 * (sum(delta) - delta[2]) / sum(delta), 1)
    _cpu_previous = current
    vm = command(["vm_stat"])
    page_size = int(re.search(r"page size of (\d+)", vm)[1])
    stats = {k: int(v) for k, v in re.findall(r"^([^:\n]+):\s+(\d+)", vm, re.M)}
    total = int(command(["sysctl", "-n", "hw.memsize"]))
    swap = command(["sysctl", "-n", "vm.swapusage"])
    used_swap = re.search(r"used = ([\d.]+)M", swap)
    return {"cpu_percent": percent, "cores": os.cpu_count(), "load": os.getloadavg(),
            "total_bytes": total, "used_bytes": max(0, total - (stats.get("Pages free", 0) + stats.get("Pages speculative", 0)) * page_size),
            "compressed_bytes": stats.get("Pages occupied by compressor", 0) * page_size,
            "swap_bytes": int(float(used_swap[1]) * 1024**2) if used_swap else 0, **hardware_metrics()}


def snapshot():
    rows = measure_processes(process_rows())
    cache_working_directories([r for r in rows if agent_provider(r) or is_browser(r) or is_test(r)])
    with queue_guard():
        reap_jobs(rows)
        all_jobs = jobs()
    top = []
    top_rows = sorted(rows, key=lambda r: -r["cpu"])[:16]
    try:
        names = {int(p[0]): Path(p[1]).name for line in command(["ps", "-p", ",".join(str(r["pid"]) for r in top_rows), "-o", "pid=,comm="]).splitlines() if len(p := line.split(None, 1)) == 2}
    except subprocess.SubprocessError:
        names = {}
    for r in top_rows:
        r = dict(r)
        try:
            c = r["command"]
            r["name"] = (c.split("/Contents/MacOS/", 1)[1].split(" --", 1)[0]
                         if "/Contents/MacOS/" in c else Path(shlex.split(c)[0]).name)
            r["name"] = names.get(r["pid"], r["name"])
        except (ValueError, IndexError):
            r["name"] = "Proceso"
        r.pop("command")
        top.append(r)
    devices = simulators(rows)
    agents = agent_sessions(rows)
    return {"timestamp": time.time(), "system": system_metrics(), "jobs": all_jobs[:100],
            "agents": agents, "optimization": optimization_candidates(rows, agents, devices, all_jobs),
            "claude": [r for r in agents if r["provider"]=="Claude"], "browsers": browser_sessions(rows),
            "tests": external_tests(rows, all_jobs), "simulators": devices, "processes": top,
            "diagnostics": diagnostic_services(rows, devices)}


def vitest_command(cwd, args):
    forbidden = {"--watch", "-w", "--ui", "--api", "--maxWorkers", "--max-workers", "--fileParallelism", "--file-parallelism", "--execArgv"}
    if any(a.split("=", 1)[0] in forbidden for a in args):
        raise ValueError("test-safe usa ejecución finita y un trabajador. Usar test:watch fuera de la cola solo de forma explícita.")
    for base in [cwd, *cwd.parents]:
        entry = base / "node_modules/.bin/vitest"
        if entry.is_file():
            node = shutil.which("node")
            if not node:
                raise ValueError("No se encuentra Node en PATH.")
            return [node, str(entry), "run", *args, "--maxWorkers=1", "--no-file-parallelism"]
    raise ValueError("No se encuentra Vitest instalado en este proyecto. No instalar dependencias automáticamente.")


def stop_group(child, grace=5):
    if child is None:
        return
    members = [r for r in process_rows() if r["pgid"] == child.pid]
    if not members:
        child.wait()
        return
    identities = {(r["pid"], r["start"]) for r in members}
    try:
        os.killpg(child.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    deadline = time.monotonic() + grace
    while time.monotonic() < deadline:
        child.poll()
        # Darwin can return EPERM for signal-0 probes of reaping/orphan groups.
        # Inspect live members instead; zombies consume no execution resources.
        live = [r for r in process_rows() if r["pgid"] == child.pid and (r["pid"], r["start"]) in identities]
        if not live:
            child.wait()
            return
        time.sleep(.1)
    for row in live:
        if same_process(row["pid"], row["start"], row["command"]):
            with contextlib.suppress(ProcessLookupError):
                os.kill(row["pid"], signal.SIGKILL)
    child.wait()


def run_job(argv, cwd, timeout=1800, heap_mb=4096):
    """One machine-wide FIFO slot, released on success, failure, signal or timeout."""
    initialize()
    owner = next(r for r in process_rows() if r["pid"] == os.getpid())
    job_id = uuid.uuid4().hex[:12]
    job = {"id": job_id, "owner_pid": os.getpid(), "owner_start": owner["start"],
           "owner_command": owner["command"], "cwd": str(cwd), "project": project_name(str(cwd)),
           "command": argv, "display_command": shlex.join(argv), "created": time.time(),
           "created_ns": time.time_ns(), "status": "queued", "timeout": timeout, "heap_mb": heap_mb}
    path = job_path(job_id)
    requested = {"signal": None}
    old_handlers = {}
    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        old_handlers[sig] = signal.signal(sig, lambda signum, frame: requested.update(signal=signum))
    child, slot, acquired, code, status = None, None, False, 1, "failed"
    try:
        with queue_guard():
            write_json(path, job)
        print(f"Tarea {job_id}: en cola · {job['project']}", flush=True)
        slot = (STATE / "runner.lock").open("a")
        waiting_message = None
        while not requested["signal"]:
            rows = process_rows()
            with queue_guard():
                reap_jobs(rows)
                pending = sorted((j for j in jobs() if j["status"] in ACTIVE), key=lambda j: j["created_ns"])
                # Cooperate with already-running unwrapped suites; never terminate them automatically.
                outside = [r for r in rows if is_test(r)]
                if pending and pending[0]["id"] == job_id and not outside:
                    try:
                        fcntl.flock(slot, fcntl.LOCK_EX | fcntl.LOCK_NB)
                        acquired = True
                    except BlockingIOError:
                        pass
                if acquired:
                    job.update(status="running", started=time.time())
                    write_json(path, job)
            if acquired:
                break
            message = "Esperando pruebas externas: " + ", ".join(str(r["pid"]) for r in outside) if outside else "Esperando turno en la cola."
            if message != waiting_message:
                print(message, flush=True)
                waiting_message = message
            time.sleep(.5)
        if requested["signal"]:
            code, status = 128 + requested["signal"], "cancelled"
        else:
            env = os.environ.copy()
            env["NODE_OPTIONS"] = (env.get("NODE_OPTIONS", "") + f" --max-old-space-size={heap_mb}").strip()
            log_path = STATE / "jobs" / (job_id + ".log")
            fd = os.open(log_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb") as log:
                child = subprocess.Popen(argv, cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT,
                                         start_new_session=True, pass_fds=(slot.fileno(),))
                # Lower scheduling priority; this is not a CPU percentage cap.
                subprocess.run(["renice", "10", "-p", str(child.pid)], capture_output=True)
                child_row = next((r for r in process_rows() if r["pid"] == child.pid), None)
                job.update(child_pid=child.pid, child_start=child_row["start"] if child_row else None, log=str(log_path))
                write_json(path, job)
                print(f"Tarea {job_id}: ejecutando · PID {child.pid} · log {log_path}", flush=True)
                deadline = time.monotonic() + timeout
                with log_path.open("rb") as reader:
                    while True:
                        chunk = reader.read()
                        if chunk:
                            sys.stdout.write(chunk.decode("utf-8", errors="replace"))
                            sys.stdout.flush()
                        result = child.poll()
                        if requested["signal"]:
                            code, status = 128 + requested["signal"], "cancelled"
                            break
                        if time.monotonic() >= deadline:
                            code, status = 124, "timed_out"
                            break
                        if result is not None:
                            code = result if result >= 0 else 128 - result
                            status = "passed" if code == 0 else "failed"
                            sys.stdout.write(reader.read().decode("utf-8", errors="replace"))
                            break
                        time.sleep(.1)
    finally:
        stop_group(child)
        job.update(status=status, exit_code=code, finished=time.time())
        with queue_guard():
            write_json(path, job)
        if slot:
            if acquired:
                fcntl.flock(slot, fcntl.LOCK_UN)
            slot.close()
        for sig, handler in old_handlers.items():
            signal.signal(sig, handler)
        print(f"\nTarea {job_id}: {status} · salida {code}", flush=True)
    return code


def cancel_job(job_id):
    with queue_guard():
        job = read_json(job_path(job_id))
        if not job or job["status"] not in ACTIVE:
            raise ValueError("La tarea ya no está activa.")
        if not same_process(job["owner_pid"], job["owner_start"], job["owner_command"]):
            raise ValueError("La tarea cambió o su proceso terminó. Actualizar el panel.")
        os.kill(job["owner_pid"], signal.SIGTERM)
    return "Cancelación solicitada para " + job_id


def process_action(kind, pid, start):
    rows = process_rows()
    target = next((r for r in rows if r["pid"] == pid and r["start"] == start), None)
    predicate = {"test": is_test, "browser": is_browser}.get(kind)
    if not target or not predicate or not predicate(target):
        raise ValueError("El proceso cambió o no corresponde a la acción. Actualizar el panel.")
    targets = list(reversed(children(rows, pid))) + [target]
    # PID and creation time are checked again immediately before every signal.
    for row in targets:
        if same_process(row["pid"], row["start"], row["command"]):
            with contextlib.suppress(ProcessLookupError):
                os.kill(row["pid"], signal.SIGTERM)
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        live = process_rows()
        if not any(same_row(live, r["pid"], r["start"]) for r in targets):
            return f"Cerrado PID {pid}."
        time.sleep(.2)
    for row in targets:
        if same_process(row["pid"], row["start"], row["command"]):
            with contextlib.suppress(ProcessLookupError):
                os.kill(row["pid"], signal.SIGKILL)
    return f"Finalizado PID {pid} tras agotar el cierre normal."


def checked_agent_target(data,rows):
    pid=data.get('pid'); start=data.get('start')
    if isinstance(pid,bool) or not isinstance(pid,int) or pid<=1 or not isinstance(start,str) or not start or len(start)>128:
        raise ValueError('Identidad inválida.')
    by_id={r['pid']:r for r in rows}
    target=by_id.get(pid)
    if not target or target['start']!=start or target.get('uid')!=os.getuid():
        raise ValueError('El proceso cambió o pertenece a otro usuario.')
    protected=set(); cursor=os.getpid()
    while cursor and cursor not in protected:
        protected.add(cursor); cursor=by_id.get(cursor,{}).get('ppid',0)
    binary=executable(target)
    if pid in protected or binary.lstrip('-') in {'sh','bash','zsh','fish','login','sshd','Terminal','iTerm2','launchd'} or target['command'].startswith(('/System/','/usr/libexec/','/usr/sbin/')):
        raise ValueError('Proceso protegido.')
    roots={r['pid']:r for r in agent_roots(rows)}
    if data.get('kind')=='agent' or (data.get('kind')=='priority' and data.get('owner_pid') is None):
        if pid not in roots:
            raise ValueError('No es una sesión de agente actual.')
    else:
        owner=roots.get(data.get('owner_pid'))
        if not owner or owner['start']!=data.get('owner_start') or owner.get('uid')!=os.getuid() or pid in roots:
            raise ValueError('Sesión propietaria inválida o agente independiente protegido.')
        descendants={r['pid'] for r in children(rows,owner['pid'])}
        if pid not in descendants:
            raise ValueError('El proceso no es descendiente de la sesión.')
        # A nested agent owns its own subtree independently.
        cursor=target['ppid']; seen=set()
        while cursor!=owner['pid'] and cursor and cursor not in seen:
            if cursor in roots:
                raise ValueError('El proceso pertenece a un agente independiente.')
            seen.add(cursor); cursor=by_id.get(cursor,{}).get('ppid',0)
    return target


def action_capability(row,rows,owner=None):
    payload=dict(kind='agent-child' if owner else 'agent',pid=row['pid'],start=row['start'])
    if owner:
        payload.update(owner_pid=owner['pid'],owner_start=owner['start'])
    try:
        checked_agent_target(payload,rows)
        return dict(can_stop=True,action_blocked_reason=None)
    except ValueError as exc:
        return dict(can_stop=False,action_blocked_reason=str(exc))


def agent_action(data):
    # Repeat all checks using a fresh process inventory immediately before mutation.
    target=checked_agent_target(data,process_rows())
    if data['kind']=='priority':
        nice=os.getpriority(os.PRIO_PROCESS,target['pid'])
        os.setpriority(os.PRIO_PROCESS,target['pid'],max(nice,10))
        return f"Prioridad reducida o conservada para PID {target['pid']}."
    os.kill(target['pid'],signal.SIGTERM)
    return f"SIGTERM solicitado solo para PID {target['pid']}; puede haber trabajo sin guardar. Verificar en la próxima actualización."


def process_ports(pids):
    result={pid:[] for pid in pids}
    try:
        text=command(['lsof','-nP','-a','-p',','.join(map(str,pids)),'-iTCP','-sTCP:LISTEN','-Fpn'],timeout=2)
        current=None
        for line in text.splitlines():
            if line.startswith('p') and line[1:].isdigit():
                current=int(line[1:])
            elif line.startswith('n') and current in result and len(result[current])<32:
                result[current].append(line[1:])
    except (OSError,subprocess.SubprocessError):
        pass
    return result


def process_detail(pid,start):
    if not isinstance(pid,int) or pid<=1 or not isinstance(start,str) or not start or len(start)>128:
        raise ValueError('Identidad inválida.')
    rows=process_rows()
    row=next((r for r in rows if r['pid']==pid and r['start']==start),None)
    allowed={r['pid'] for r in agent_roots(rows)} | {r['pid'] for r in sorted(rows,key=lambda r:-r['cpu'])[:16]}
    if not row or pid not in allowed:
        raise ValueError('El proceso cambió o no está disponible para inspección.')
    # Read-only details reuse the current overview baseline without advancing it.
    with _process_lock:
        baseline=dict(_process_previous)
        history={key:dict(value) for key,value in _process_history.items()}
    now=time.monotonic()
    measured_at=time.time()
    for item in rows:
        seconds=process_cpu_seconds(item['pid']); old=baseline.get((item['pid'],item['start']))
        item.update(history.get((item['pid'],item['start']),{}))
        item.update(cpu_seconds=seconds,cpu_method='ps suavizado: sin línea base',observed_seconds=None,activity='Actividad no determinada: lectura ps suavizada')
        if old and seconds is not None and seconds>=old[1] and now>old[0]:
            item.update(cpu=100*(seconds-old[1])/(now-old[0]),cpu_method='intervalo libproc',observed_seconds=now-old[0])
            item['activity']='CPU observada' if item['cpu']>.1 else 'Sin CPU significativa en la observación'
    observed_at=time.time()
    live={(item['pid'],item['start']) for item in rows}
    with _process_lock:
        for key in list(_process_history):
            if key not in live and _process_history[key]['observed_since']<=observed_at:
                _process_history.pop(key,None)
        for item in rows:
            key=(item['pid'],item['start'])
            if item['cpu_method']=='intervalo libproc' and item['cpu']>.1:
                entry=_process_history.setdefault(key,{'observed_since':observed_at,'last_cpu_activity':None})
                entry['last_cpu_activity']=max(entry.get('last_cpu_activity') or observed_at,observed_at)
            if key in _process_history:
                item.update(_process_history[key])
    descendants=children(rows,pid)[:128]
    ports=process_ports([pid]+[r['pid'] for r in descendants])
    result=enrich(row,rows)
    result.pop('cwd',None)
    result.update(measured_at=measured_at,provider=agent_provider(row),name=executable(row),command=executable(row),ports=ports.get(pid,[]))
    result.update(action_capability(row,rows))
    result['descendants']=[]
    for child in descendants:
        item={k:child.get(k) for k in ['pid','ppid','start','cpu','rss_bytes','age','state','cpu_method','observed_seconds','cpu_seconds','observed_since','last_cpu_activity']}
        item.update(name=workload_name(child),command=executable(child),ports=ports.get(child['pid'],[]))
        item.update(action_capability(child,rows,row))
        result['descendants'].append(item)
    result['activity'] += '; GPU y tipo de núcleo por proceso no disponibles.'
    return result


def optimization_candidates(rows,agents,devices,all_jobs):
    result=[]; seen=set()
    def add(title,reason,effect,payload):
        key=(payload['kind'],payload.get('pid',payload.get('udid')))
        if key not in seen:
            seen.add(key); result.append(dict(id=':'.join(map(str,key)),title=title,reason=reason,effect=effect,payload=payload,selected=False))
    for agent in agents:
        payload=dict(kind='agent',pid=agent['pid'],start=agent['start'])
        try:
            checked_agent_target(payload,rows)
        except ValueError:
            continue
        label=f"{agent['provider']} · {agent.get('project','Desconocido')} · {agent.get('tty','?')} · PID {agent['pid']}"
        if agent.get('own_cpu',0)>.1:
            add(f"Cerrar {label}",f"CPU propia observada {agent['own_cpu']:.1f}% ({agent.get('cpu_method')}); la edad no prueba abandono",'Solicita SIGTERM solo a la raíz; puede perder trabajo sin guardar. No garantiza RAM recuperada.',payload)
            add(f"Reducir prioridad {label}",'Proceso de agente con consumo CPU','Conserva nice actual si es mayor que 10; no termina procesos.',dict(payload,kind='priority'))
    for kind,selected in [('browser',[r for r in rows if is_browser(r)]),('test',external_tests(rows,all_jobs))]:
        for row in selected:
            add(f"Revisar {kind} · {row.get('project') or project_name(cwd_for(row))} · {row.get('tty','?')} · PID {row['pid']}",'Proceso detectado; requiere selección explícita, edad no prueba abandono','Cierra el árbol mediante el control existente; puede terminar trabajo sin guardar.',dict(kind=kind,pid=row['pid'],start=row['start']))
    for device in devices:
        if not device['active_test']:
            add('Apagar '+device['name'],'Sin prueba Maestro detectada','Apaga solo este simulador; sin estimación de RAM recuperada.',dict(kind='simulator',udid=device['udid']))
    return result


def action(data):
    kind = data.get("kind")
    if kind in {"agent", "agent-child", "priority"}:
        return agent_action(data)
    if kind == "job":
        return cancel_job(str(data.get("id", "")))
    if kind in {"browser", "test"}:
        return process_action(kind, int(data["pid"]), str(data["start"]))
    if kind == "simulator":
        udid = str(data.get("udid", ""))
        if not re.fullmatch(r"[0-9a-fA-F-]{36}", udid):
            raise ValueError("Dispositivo inválido.")
        device = next((d for d in simulators(process_rows()) if d["udid"] == udid), None)
        if not device or device["active_test"]:
            raise ValueError("El simulador ya está apagado o Maestro sigue activo.")
        command(["xcrun", "simctl", "shutdown", udid], timeout=20)
        return "Simulador apagado: " + device["name"]
    raise ValueError("Acción no permitida.")


def serve_panel(port, open_browser=False):
    initialize()
    token = secrets.token_urlsafe(32)
    cache = {"at": 0, "state": None}
    cache_lock = threading.Lock()

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def reply(self, status, data, mime="application/json"):
            payload = json.dumps(data, ensure_ascii=False).encode() if mime == "application/json" else data
            self.send_response(status)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
            self.end_headers()
            self.wfile.write(payload)

        def authorized(self):
            host = self.headers.get("Host", "")
            valid_host = host in {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}
            origin = self.headers.get("Origin")
            valid_origin = origin is None or origin in {f"http://127.0.0.1:{self.server.server_port}", f"http://localhost:{self.server.server_port}"}
            return valid_host and valid_origin and secrets.compare_digest(self.headers.get("X-Recursos-Token", ""), token)

        def do_GET(self):
            if self.path == "/":
                self.reply(200, (ROOT / "assets/panel.html").read_bytes(), "text/html")
            elif urllib.parse.urlsplit(self.path).path == '/api/detail':
                if not self.authorized():
                    return self.reply(403, {'error':'Acceso local no válido.'})
                try:
                    query=urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query,strict_parsing=True,max_num_fields=2)
                    if set(query)!={'pid','start'} or any(len(v)!=1 for v in query.values()):
                        raise ValueError('Solicitud inválida.')
                    self.reply(200,process_detail(int(query['pid'][0]),query['start'][0]))
                except (ValueError,TypeError,OSError,subprocess.SubprocessError) as exc:
                    self.reply(400,{'error':str(exc)})
            elif self.path == "/api/state":
                if not self.authorized():
                    return self.reply(403, {"error": "Abrir el panel desde recursos panel; falta la clave local."})
                try:
                    with cache_lock:
                        if time.monotonic() - cache["at"] > 5:
                            cache.update(state=snapshot(), at=time.monotonic())
                        self.reply(200, cache["state"])
                except (OSError, subprocess.SubprocessError, ValueError) as exc:
                    self.reply(500, {"error": str(exc)})
            else:
                self.reply(404, {"error": "No encontrado."})

        def do_POST(self):
            if self.path != "/api/action":
                return self.reply(404, {"error": "No encontrado."})
            if not self.authorized():
                return self.reply(403, {"error": "Acceso local no válido."})
            try:
                size = int(self.headers.get("Content-Length", 0))
                if not 0 < size <= 4096:
                    raise ValueError("Solicitud inválida.")
                data = json.loads(self.rfile.read(size))
                if not isinstance(data, dict):
                    raise ValueError("Solicitud inválida.")
                message = action(data)
                cache["at"] = 0
                self.reply(200, {"message": message})
            except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError) as exc:
                self.reply(400, {"error": str(exc)})

    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{server.server_port}/#{token}"
    owner = next(r for r in process_rows() if r["pid"] == os.getpid())
    write_json(STATE / "panel.json", {"pid": os.getpid(), "start": owner["start"], "url": url})
    cpu_ticks()  # Prime the first reading without sampling a process-heavy command.
    system_metrics()
    print(url, flush=True)
    if open_browser:
        subprocess.run(["open", url], check=True)
    try:
        server.serve_forever(poll_interval=.5)
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def print_state(data, section=None):
    if section == "claude":
        print(f"{len(data['claude'])} sesiones de Claude abiertas")
        for r in data["claude"]:
            print(f"{r['project']:18} PID {r['pid']:6} {r['tty']:9} CPU {r['cpu']:5.1f}%  RAM {r['rss_bytes']/1024**2:6.0f} MB  {r['age']}")
            print("  " + r["cwd"] + (" · " + r["session_id"] if r["session_id"] else ""))
        return
    if section == "pruebas":
        for j in reversed(data["jobs"][:30]):
            print(f"{j['id']}  {j['status']:12} {j['project']}  {j['display_command']}")
        for r in data["tests"]:
            print(f"Externa PID {r['pid']} · {r['project']} · CPU {r['tree_cpu']}% · {r['command']}")
        return
    if section in {"browsers", "simulators", "diagnostics"}:
        print(json.dumps(data[section], indent=2, ensure_ascii=False))
        return
    s = data["system"]
    cpu = "midiendo" if s["cpu_percent"] is None else f"{s['cpu_percent']:.1f}%"
    print(f"CPU {cpu} · {s['cores']} núcleos · carga {s['load'][0]:.1f}")
    print(f"RAM ocupada {s['used_bytes']/1024**3:.1f}/{s['total_bytes']/1024**3:.0f} GB (incluye caché) · swap {s['swap_bytes']/1024**3:.1f} GB · comprimida {s['compressed_bytes']/1024**3:.1f} GB")
    print(f"Claude {len(data['claude'])} · Playwright {len(data['browsers'])} · simuladores {len(data['simulators'])} · pruebas externas {len(data['tests'])}")
    for r in data["processes"][:10]:
        print(f"PID {r['pid']:6} CPU {r['cpu']:6.1f}% RAM {r['rss_bytes']/1024**2:7.0f} MB  {r['name']}")


def test_main(argv):
    parser = argparse.ArgumentParser(prog="test-safe", description="Vitest con cola global, un trabajador y límite de heap por proceso.")
    parser.add_argument("--cwd", type=Path, default=Path.cwd())
    parser.add_argument("--timeout", type=int, default=1800, help="Máximo de segundos ejecutando, sin contar espera (1800).")
    parser.add_argument("--heap-mb", type=int, default=4096, help="Heap de V8 por proceso; no es un límite de RAM total.")
    args, forwarded = parser.parse_known_args(argv)
    if forwarded[:1] == ["--"]:
        forwarded = forwarded[1:]
    if args.timeout < 1 or args.heap_mb < 128:
        raise ValueError("timeout >= 1 y heap-mb >= 128.")
    cwd = args.cwd.resolve(strict=True)
    if not cwd.is_dir():
        raise ValueError("cwd debe ser un directorio.")
    return run_job(vitest_command(cwd, forwarded), cwd, args.timeout, args.heap_mb)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if Path(sys.argv[0]).name == "test-safe":
        return test_main(argv)
    parser = argparse.ArgumentParser(prog="recursos")
    sub = parser.add_subparsers(dest="action", required=True)
    for name in ("estado", "sesiones", "pruebas", "navegadores", "simuladores", "diagnosticos"):
        sub.add_parser(name).add_argument("--json", action="store_true")
    sub.add_parser("app", help="Abrir la app nativa de macOS.")
    watch = sub.add_parser("observar")
    watch.add_argument("--intervalo", type=float, default=8)
    cancel = sub.add_parser("cancelar")
    cancel.add_argument("id")
    close = sub.add_parser("cerrar")
    close.add_argument("kind", choices=["browser", "test"])
    close.add_argument("pid", type=int)
    close.add_argument("--start", required=True, help="Valor start de la salida JSON; protege contra reutilización de PID.")
    shutdown = sub.add_parser("apagar")
    shutdown.add_argument("udid")
    log = sub.add_parser("log")
    log.add_argument("id")
    panel = sub.add_parser("panel")
    panel.add_argument("--port", type=int, default=8769)
    panel.add_argument("--open", action="store_true")
    panel.add_argument("--background", action="store_true")
    panel.add_argument("--stop", action="store_true", help="Detener el panel local iniciado por esta herramienta.")
    args = parser.parse_args(argv)
    if args.action == "app":
        app = Path.home() / "Applications/Recursos.app"
        if not app.is_dir():
            raise ValueError("Compilar la app con: python3 " + str(ROOT / "native/build.py"))
        subprocess.run(["open", str(app)], check=True)
    elif args.action == "cancelar":
        print(cancel_job(args.id))
    elif args.action == "cerrar":
        print(process_action(args.kind, args.pid, args.start))
    elif args.action == "apagar":
        print(action({"kind": "simulator", "udid": args.udid}))
    elif args.action == "log":
        path = job_path(args.id).with_suffix(".log")
        with path.open() as stream:
            shutil.copyfileobj(stream, sys.stdout)
    elif args.action == "panel":
        initialize()
        previous = read_json(STATE / "panel.json")
        if args.stop:
            if previous and same_process(previous["pid"], previous["start"]):
                os.kill(previous["pid"], signal.SIGTERM)
                print("Panel detenido.")
            else:
                print("El panel no está iniciado.")
            return 0
        if previous and same_process(previous["pid"], previous["start"]):
            print(previous["url"])
            if args.open:
                subprocess.run(["open", previous["url"]], check=True)
            return 0
        if args.background:
            with (STATE / "panel.log").open("a") as log_stream:
                child = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "panel", "--port", str(args.port)], stdout=log_stream, stderr=log_stream, start_new_session=True)
            for _ in range(50):
                previous = read_json(STATE / "panel.json")
                if previous and previous["pid"] == child.pid:
                    print(previous["url"])
                    if args.open:
                        subprocess.run(["open", previous["url"]], check=True)
                    return 0
                if child.poll() is not None:
                    raise ValueError("No se pudo iniciar el panel; revisar " + str(STATE / "panel.log"))
                time.sleep(.1)
            raise ValueError("El panel no respondió a tiempo.")
        serve_panel(args.port, args.open)
    elif args.action == "observar":
        if args.intervalo < 3:
            raise ValueError("Usar intervalos de al menos 3 segundos.")
        while True:
            if sys.stdout.isatty():
                print("\033[2J\033[H", end="")
            print_state(snapshot())
            time.sleep(args.intervalo)
    else:
        data = snapshot()
        section = {"sesiones": "claude", "navegadores": "browsers", "simuladores": "simulators", "diagnosticos": "diagnostics"}.get(args.action, args.action)
        if args.json:
            value = data if args.action == "estado" else ({"jobs": data["jobs"], "external": data["tests"]} if args.action == "pruebas" else data[section])
            print(json.dumps(value, ensure_ascii=False, indent=2))
        else:
            print_state(data, section)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
