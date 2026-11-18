"""Read-only disk and Time Machine observations with private, bounded history."""
import argparse
from contextlib import closing, contextmanager
import fcntl
import json
import os
from pathlib import Path
import plistlib
import secrets
import selectors
import stat
import subprocess
import sys
import syslog
import time
from xml.parsers.expat import ExpatError

import resource_capacity
from resource_storage import open_directory


VOLUME = "/System/Volumes/Data"
TMUTIL = ("/usr/bin/tmutil", "status", "--plist")
WARNING_PERCENT = 85
CRITICAL_PERCENT = 90
MIN_AVAILABLE_BYTES = 100 * 1024**3
PERIODIC_SECONDS = 10
COMMAND_LIMIT = 64 * 1024
STATE_LIMIT = 1024**2
HISTORY_LIMIT = 120
STATE_NAME = "audit.json"
OPEN_FILE = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK


def docker_path():
    return Path.home() / "Library/Containers/com.docker.docker/Data/vms/0/data/Docker.raw"


def nonnegative_int(value):
    return type(value) is int and value >= 0


def valid_time(value):
    return type(value) in (int, float) and 0 <= value <= sys.float_info.max


def classify(total, available):
    occupied = total - available
    if occupied * 100 >= total * CRITICAL_PERCENT or available < MIN_AVAILABLE_BYTES:
        return "critical"
    if occupied * 100 >= total * WARNING_PERCENT:
        return "warning"
    return "normal"


def volume_sample():
    started = time.time()
    try:
        reading = resource_capacity.disk_metrics(VOLUME)
    except (OSError, ValueError):
        reading = {}
    if not isinstance(reading, dict):
        reading = {}
    measured = reading.get("measured_at")
    total = reading.get("total_bytes")
    available = reading.get("free_bytes")
    # APFS availability is shared. The helper's separate used count can be per volume.
    used = reading.get("used_bytes")
    result = dict(source="resource_capacity.disk_metrics", path=VOLUME,
                  measured_at=measured if valid_time(measured) else started,
                  severity="unknown", total_bytes=None, available_bytes=None,
                  reported_used_bytes=None, used_percent=None)
    if (reading.get("status") == "ok" and valid_time(measured)
            and all(nonnegative_int(value) for value in (total, available, used))
            and 0 < total <= 2**64-1 and available <= total and used <= total):
        result.update(severity=classify(total, available), total_bytes=total,
                      available_bytes=available, reported_used_bytes=used,
                      used_percent=(total - available) * 100 / total)
    return result


def identity(info):
    return info.st_dev, info.st_ino


def docker_sample(path):
    result = dict(source="Docker.raw stat", measured_at=time.time(),
                  status="unknown", apparent_bytes=None, allocated_bytes=None)
    try:
        with directory(path.parent) as parent:
            expected = os.stat(path.name, dir_fd=parent, follow_symlinks=False)
            if not stat.S_ISREG(expected.st_mode) or expected.st_uid != os.getuid():
                return result
            fd = os.open(path.name, OPEN_FILE, dir_fd=parent)
            try:
                info = os.fstat(fd)
                if (identity(info) != identity(expected) or not stat.S_ISREG(info.st_mode)
                        or info.st_uid != os.getuid()):
                    return result
                with directory(path.parent) as current_parent:
                    current = os.stat(path.name, dir_fd=current_parent, follow_symlinks=False)
                    if (identity(os.fstat(parent)) != identity(os.fstat(current_parent))
                            or identity(info) != identity(current)):
                        return result
            finally:
                os.close(fd)
    except OSError:
        return result
    if nonnegative_int(info.st_size) and nonnegative_int(info.st_blocks):
        result.update(status="ok", apparent_bytes=info.st_size, allocated_bytes=info.st_blocks*512)
    return result


class OutputLimitError(ValueError):
    pass


class AuditBusyError(OSError):
    pass


def time_left(deadline):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError("Plazo de auditoría agotado.")
    return remaining


def read_command(command, timeout):
    deadline = time.monotonic() + timeout
    # Reserve a fraction of the budget to kill and reap only our child on failure.
    work_deadline = deadline - min(0.1, timeout / 4)
    with selectors.DefaultSelector() as selector:
        child = subprocess.Popen(command, stdin=subprocess.DEVNULL,
                                 stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        with closing(child.stdout):
            try:
                selector.register(child.stdout, selectors.EVENT_READ)
                data = bytearray()
                while True:
                    if not selector.select(time_left(work_deadline)):
                        raise TimeoutError("Plazo de tmutil agotado.")
                    chunk = os.read(child.stdout.fileno(), min(8192, COMMAND_LIMIT+1-len(data)))
                    if not chunk:
                        break
                    data.extend(chunk)
                    if len(data) > COMMAND_LIMIT:
                        raise OutputLimitError("La salida de tmutil supera 64 KiB.")
                if child.wait(timeout=time_left(work_deadline)):
                    raise OSError("tmutil status no disponible.")
                return data
            finally:
                if child.poll() is None:
                    child.kill()
                    try:
                        child.wait(timeout=max(0, deadline-time.monotonic()))
                    except subprocess.TimeoutExpired:
                        # A child in a blocked kernel call receives SIGKILL when it returns.
                        pass


def backup_sample(command=TMUTIL, timeout=2):
    result = dict(source="tmutil status --plist", measured_at=time.time(),
                  status="unknown", reason=None)
    try:
        raw = read_command(command, timeout)
        try:
            plist = plistlib.loads(raw)
        except AttributeError:
            # plistlib's XML date parser can raise this for malformed dates.
            result["reason"] = "invalid_plist"
            return result
        running = plist.get("Running") if isinstance(plist, dict) else None
        if type(running) in (bool, int) and running in (0, 1):
            result["status"] = "active" if running else "inactive"
        else:
            result["reason"] = "invalid_plist"
    except (TimeoutError, subprocess.TimeoutExpired):
        result["reason"] = "timeout"
    except OutputLimitError:
        result["reason"] = "output_limit"
    except (OSError, subprocess.SubprocessError):
        result["reason"] = "unavailable"
    except (ValueError, TypeError, ExpatError, RecursionError, OverflowError):
        result["reason"] = "invalid_plist"
    return result


def collect(deadline=None):
    if deadline is not None:
        time_left(deadline)
    sample = {"volume": volume_sample()}
    if deadline is not None:
        time_left(deadline)
    sample["docker"] = docker_sample(docker_path())
    if deadline is not None:
        sample["backup"] = backup_sample(timeout=min(time_left(deadline), 2))
    return sample


@contextmanager
def directory(path):
    if ".." in path.parts:
        raise OSError("La ruta contiene un componente ..")
    fd = open_directory(path)
    try:
        yield fd
    finally:
        os.close(fd)


def ensure_private_dir(parent, name, *, private=True):
    created = False
    try:
        os.mkdir(name, 0o700, dir_fd=parent)
        created = True
    except FileExistsError:
        pass
    fd = os.open(name, OPEN_FILE | os.O_DIRECTORY, dir_fd=parent)
    try:
        info = os.fstat(fd)
        if (info.st_uid != os.getuid() or info.st_mode & 0o7022
                or (private and stat.S_IMODE(info.st_mode) != 0o700)):
            raise PermissionError("Directorio de auditoría ajeno o con permisos inseguros.")
        if created:
            os.fsync(parent)
        return fd
    except BaseException:
        os.close(fd)
        raise


@contextmanager
def audit_directory(state):
    state = state.absolute()
    with directory(state.parent) as parent:
        root = ensure_private_dir(parent, state.name, private=False)
        try:
            fd = ensure_private_dir(root, "maintenance")
            try:
                yield fd
            finally:
                os.close(fd)
        finally:
            os.close(root)


def checked_file(fd, limit, *, single_link=True):
    info = os.fstat(fd)
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
            or info.st_mode & 0o7177 or info.st_size > limit
            or (single_link and info.st_nlink != 1)):
        raise PermissionError("Archivo ajeno, irregular, demasiado grande o con permisos inseguros.")
    return info


def fingerprint(info, *, single_link=True):
    key = (info.st_dev, info.st_ino, info.st_uid, info.st_mode, info.st_size, info.st_mtime_ns)
    # An installer can see the new inode while the publisher is removing its temporary link.
    return key + (info.st_nlink, info.st_ctime_ns) if single_link else key


def read_private(parent, name, limit, *, single_link=True):
    fd = os.open(name, OPEN_FILE, dir_fd=parent)
    with os.fdopen(fd, "rb") as handle:
        initial = checked_file(fd, limit, single_link=single_link)
        data = handle.read(limit+1)
        try:
            current = os.stat(name, dir_fd=parent, follow_symlinks=False)
        except FileNotFoundError as exc:
            raise OSError("El archivo desapareció durante la lectura.") from exc
        if (len(data) > limit
                or fingerprint(initial, single_link=single_link) != fingerprint(current, single_link=single_link)):
            raise OSError("El archivo cambió durante la lectura.")
    return data, initial


@contextmanager
def temporary_file(parent, contents):
    name = ".disk-audit-" + secrets.token_hex(12)
    fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(contents)
            handle.flush()
            os.fsync(handle.fileno())
        yield name
    finally:
        try:
            os.unlink(name, dir_fd=parent)
        except FileNotFoundError:
            pass  # The caller may have moved this file into its final name.


def create_exclusive(parent, name, contents):
    with temporary_file(parent, contents) as temporary:
        os.link(temporary, name, src_dir_fd=parent, dst_dir_fd=parent, follow_symlinks=False)
    os.fsync(parent)


def unique_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Claves duplicadas en el JSON de auditoría.")
    return result


def validate_sensor(name, sensor):
    if not isinstance(sensor, dict) or not valid_time(sensor.get("measured_at")):
        return False
    if name == "volume":
        total, available, used, percent = (sensor.get(key) for key in
            ("total_bytes", "available_bytes", "reported_used_bytes", "used_percent"))
        severity = sensor.get("severity")
        if (set(sensor) != {"source", "path", "measured_at", "severity", "total_bytes",
                            "available_bytes", "reported_used_bytes", "used_percent"}
                or sensor["source"] != "resource_capacity.disk_metrics" or sensor["path"] != VOLUME):
            return False
        if severity == "unknown":
            return total is available is used is percent is None
        return (all(nonnegative_int(value) for value in (total, available, used))
                and 0 < total <= 2**64-1 and available <= total and used <= total
                and type(percent) in (int, float) and percent == (total-available)*100/total
                and severity == classify(total, available))
    if name == "docker":
        if (set(sensor) != {"source", "measured_at", "status", "apparent_bytes", "allocated_bytes"}
                or sensor["source"] != "Docker.raw stat"):
            return False
        apparent, allocated = sensor["apparent_bytes"], sensor["allocated_bytes"]
        return ((sensor["status"] == "ok" and nonnegative_int(apparent) and nonnegative_int(allocated))
                or (sensor["status"] == "unknown" and apparent is allocated is None))
    return (set(sensor) == {"source", "measured_at", "status", "reason"}
            and sensor["source"] == "tmutil status --plist"
            and ((sensor["status"] in ("active", "inactive") and sensor["reason"] is None)
                 or (sensor["status"] == "unknown"
                     and sensor["reason"] in ("invalid_plist", "output_limit", "timeout", "unavailable"))))


def known(name, sensor):
    return sensor["severity" if name == "volume" else "status"] != "unknown"


def load_history(parent, deadline):
    empty = dict(version=1, history=[], last_good={})
    try:
        data, info = read_private(parent, STATE_NAME, STATE_LIMIT)
    except FileNotFoundError:
        return empty, None
    time_left(deadline)
    names = {"volume", "docker", "backup"}
    try:
        state = json.loads(data, object_pairs_hook=unique_object)
        if (isinstance(state, dict) and set(state) == set(empty)
                and type(state["version"]) is int and state["version"] == 1
                and isinstance(state["history"], list) and len(state["history"]) <= HISTORY_LIMIT
                and isinstance(state["last_good"], dict) and state["last_good"].keys() <= names
                and all(isinstance(row, dict) and row.keys() == names
                        and all(validate_sensor(name, sensor) for name, sensor in row.items())
                        for row in state["history"])
                and all(validate_sensor(name, sensor) and known(name, sensor)
                        for name, sensor in state["last_good"].items())):
            return state, info
    except (ValueError, RecursionError):
        pass
    raise ValueError("JSON de auditoría corrupto o incompatible.")


def save_history(parent, data, previous, deadline):
    contents = json.dumps(data, allow_nan=False, separators=(",", ":")).encode()
    if len(contents) > STATE_LIMIT:
        raise ValueError("El historial de auditoría excede 1 MiB.")
    with temporary_file(parent, contents) as temporary:
        time_left(deadline)
        if previous is None:
            os.link(temporary, STATE_NAME, src_dir_fd=parent, dst_dir_fd=parent, follow_symlinks=False)
        else:
            current = os.stat(STATE_NAME, dir_fd=parent, follow_symlinks=False)
            if fingerprint(current) != fingerprint(previous):
                raise OSError("El historial de auditoría cambió antes de guardar.")
            time_left(deadline)
            os.replace(temporary, STATE_NAME, src_dir_fd=parent, dst_dir_fd=parent)
    time_left(deadline)
    os.fsync(parent)
    time_left(deadline)


def record(state, deadline=None):
    if deadline is None:
        deadline = time.monotonic() + PERIODIC_SECONDS
    time_left(deadline)
    with audit_directory(state) as parent:
        time_left(deadline)
        lock = os.open("audit.lock", OPEN_FILE | os.O_CREAT, 0o600, dir_fd=parent)
        try:
            expected = checked_file(lock, 0)
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise AuditBusyError("Otra auditoría tiene el bloqueo.") from exc
            current = os.stat("audit.lock", dir_fd=parent, follow_symlinks=False)
            if fingerprint(expected) != fingerprint(current):
                raise OSError("El bloqueo de auditoría cambió.")
            time_left(deadline)
            data, previous = load_history(parent, deadline)
            sample = collect(deadline)
            data["history"].append(sample)
            del data["history"][:-HISTORY_LIMIT]
            data["last_good"].update({name: sensor for name, sensor in sample.items() if known(name, sensor)})
            with directory(state.absolute() / "maintenance") as current_parent:
                if identity(os.fstat(parent)) != identity(os.fstat(current_parent)):
                    raise OSError("El directorio de auditoría cambió.")
                save_history(parent, data, previous, deadline)
            return data
        finally:
            os.close(lock)


def main(argv, state):
    deadline = time.monotonic() + PERIODIC_SECONDS
    parser = argparse.ArgumentParser(prog="recursos disco")
    commands = parser.add_subparsers(dest="action", required=True)
    read = commands.add_parser("estado", help="Leer capacidad y Docker.raw.")
    audit = commands.add_parser("auditar", help="Guardar una lectura incluyendo el estado de Time Machine.")
    for command in (read, audit):
        command.add_argument("--json", action="store_true")
    audit.add_argument("--periodico", action="store_true", help="Guardar el resultado sin salida estándar.")
    args = parser.parse_args(argv)
    periodic = getattr(args, "periodico", False)
    try:
        if args.action == "estado":
            result = {"sample": collect()}
        else:
            data = record(state, deadline)
            if periodic:
                return 0
            now = time.time()
            result = {"sample": data["history"][-1], "history": data["history"],
                      "last_good": {name: {**sensor, "age_seconds": max(0, now-sensor["measured_at"])}
                                    for name, sensor in data["last_good"].items()}}
    except AuditBusyError:
        return 75
    except (OSError, ValueError) as exc:
        message = "Auditoría de disco: " + str(exc)[:256]
        if periodic:
            # The system log owns diagnostic retention. Each failed run emits one capped record.
            syslog.openlog("agency.marketinc.disk-audit")
            syslog.syslog(syslog.LOG_ERR, message)
        else:
            print(message, file=sys.stderr)
        return 1
    if not periodic:
        result["thresholds"] = dict(warning_used_percent=WARNING_PERCENT,
                                    critical_used_percent=CRITICAL_PERCENT,
                                    critical_available_below_bytes=MIN_AVAILABLE_BYTES)
        if args.json:
            print(json.dumps(result, allow_nan=False))
        else:
            sample = result["sample"]
            volume, docker = sample["volume"], sample["docker"]
            print(f"Disco {VOLUME}: {volume['severity']}")
            if volume["severity"] != "unknown":
                print(f"  Ocupación de capacidad compartida: {volume['used_percent']:.2f} %")
                print(f"  Disponible: {volume['available_bytes']} bytes")
            print(f"  Docker.raw: {docker['status']}")
            if docker["status"] == "ok":
                print(f"  Docker.raw aparente: {docker['apparent_bytes']} bytes")
                print(f"  Docker.raw asignado: {docker['allocated_bytes']} bytes")
            if "backup" in sample:
                print(f"  Time Machine: {sample['backup']['status']}")
            print(f"  Umbrales: warning ≥ {WARNING_PERCENT} %, critical ≥ {CRITICAL_PERCENT} % "
                  f"o disponible < {MIN_AVAILABLE_BYTES // 1024**3} GiB.")
    return 0
