"""Shared authorization and descriptor checks for scheduled generated cleanup."""
from __future__ import annotations

from collections.abc import Collection, Iterator
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone as utc_zone
from functools import cache
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import re
import secrets
import stat
import sys
import time
import unicodedata
from zoneinfo import ZoneInfo, available_timezones

DIRECTORY = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
PRIVATE_FILE = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
APPROVAL_LIMIT = 16 * 1024
INTENT_LIMIT = 64 * 1024
COOLDOWN_SECONDS = 7 * 24 * 60 * 60
DATA_VOLUME = Path("/System/Volumes/Data")
RESERVED = {"library", ".trash", ".git", ".codex", ".claude"}
APPROVAL_FIELDS = {
    "version", "owner_uid", "path", "parent", "operation", "window",
    "expires_at", "cooldown_seconds", "generation", "enabled", "digest",
}


class PolicyError(OSError):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class ApprovalContext:
    document: dict
    directory_fd: int
    fingerprint: tuple[int, ...]
    _directory_path: Path | None = None


def digest(document: dict) -> str:
    payload = {key: value for key, value in document.items() if key != "digest"}
    return hashlib.sha256(json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False,
    ).encode()).hexdigest()


def _strict_object(pairs):
    value = dict(pairs)
    if len(value) != len(pairs):
        raise ValueError("Duplicate state key")
    return value


def _invalid_number(value):
    raise ValueError("Invalid state number")


def _finite_number(value):
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("Non-finite state number")
    return result


def _parse(raw):
    return json.loads(raw, object_pairs_hook=_strict_object, parse_constant=_invalid_number,
                      parse_float=_finite_number)


def _identifier(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,128}", value) is not None


def _absolute(value):
    if not isinstance(value, str) or len(value) > 4096 or "\0" in value:
        raise PolicyError("invalid_scope")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise PolicyError("invalid_scope") from exc
    if any(ord(character) < 32 for character in value):
        raise PolicyError("invalid_scope")
    path = Path(value)
    if not path.is_absolute() or path.anchor != "/" or str(path) != value or ".." in path.parts:
        raise PolicyError("invalid_scope")
    return path


def _scope(value, home, generated):
    path = _absolute(value)
    try:
        parts = path.relative_to(home).parts
    except ValueError as exc:
        raise PolicyError("invalid_scope") from exc
    if (not parts or parts[0].casefold() in RESERVED
            or any(part.casefold() == ".git" for part in parts)
            or path.name not in generated):
        raise PolicyError("invalid_scope")
    return path


@contextmanager
def _open_directory(path):
    fd = os.open("/", DIRECTORY)
    try:
        for component in path.parts[1:]:
            child = os.open(component, DIRECTORY, dir_fd=fd)
            os.close(fd)
            fd = child
        yield fd
    finally:
        os.close(fd)


def _utc(value):
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Clock has no timezone")
    return value.astimezone(utc_zone.utc)


def _timestamp(value):
    return _utc(value).isoformat().replace("+00:00", "Z")


def _parse_time(value):
    if not isinstance(value, str) or not value.endswith("Z"):
        raise ValueError("Expected a UTC timestamp")
    parsed = datetime.fromisoformat(value[:-1] + "+00:00")
    if _timestamp(parsed) != value:
        raise ValueError("Noncanonical UTC timestamp")
    return parsed


@cache
def _timezone_names():
    return available_timezones()


def _window(window):
    if not isinstance(window, dict) or set(window) != {"local_start", "timezone"}:
        raise ValueError("Invalid window")
    hour = window["local_start"]
    name = window["timezone"]
    if not isinstance(hour, str) or not re.fullmatch(r"(?:[01][0-9]|2[0-3]):00", hour):
        raise ValueError("Invalid window start")
    if not isinstance(name, str) or len(name) > 255 or not re.fullmatch(r"[A-Za-z0-9_+.-]+(?:/[A-Za-z0-9_+.-]+)*", name):
        raise ValueError("Invalid timezone")
    # ZoneInfo opens through the host filesystem, which may match different case.
    if name not in _timezone_names():
        raise ValueError("Invalid timezone")
    return int(hour[:2]), ZoneInfo(name)


def _parent_identity(info):
    return dict(device=info.st_dev, inode=info.st_ino, uid=info.st_uid)


def _descriptor_path(fd):
    if sys.platform != "darwin":
        raise OSError("Case-preserving directory paths unavailable")
    # Darwin F_GETPATH returns the vnode spelling. Python 3.9 has no named constant.
    raw = fcntl.fcntl(fd, getattr(fcntl, "F_GETPATH", 50), b"\0" * 1024)
    name, terminator, _ = raw.partition(b"\0")
    value = os.fsdecode(name)
    path = Path(value)
    if not terminator or path.anchor != "/" or str(path) != value or ".." in path.parts:
        raise OSError("Case-preserving directory path unavailable")
    return path


@cache
def _firmlinks():
    # The sealed system volume declares the exact logical/data volume pairs.
    pairs = []
    for line in Path("/usr/share/firmlinks").read_text(encoding="utf-8").splitlines():
        source, separator, destination = line.partition("\t")
        logical, physical = Path(source), Path(destination)
        if (separator and logical.anchor == "/" and logical.name and physical.name
                and not physical.is_absolute() and ".." not in physical.parts):
            pairs.append((logical, DATA_VOLUME / physical))
    return tuple(pairs)


def check_directory_path(fd, expected):
    # APFS may return canonically equivalent Unicode sequences. Keep case significant.
    path = Path(unicodedata.normalize("NFC", str(expected)))
    observed = _descriptor_path(fd)
    actual = Path(unicodedata.normalize("NFC", str(observed)))
    if actual == path:
        return
    if DATA_VOLUME in actual.parents or DATA_VOLUME in path.parents:
        for logical, physical in _firmlinks():
            for source, destination in ((logical, physical), (physical, logical)):
                if (path == source or source in path.parents) and actual == destination / path.relative_to(source):
                    held = os.fstat(fd)
                    if (os.path.samestat(held, os.stat(expected, follow_symlinks=False))
                            and os.path.samestat(held, os.stat(observed, follow_symlinks=False))):
                        return
    raise OSError("Directory no longer has its approved path")


def bind_parent(approval: dict, parent_fd: int, *, markers: Collection[str]) -> None:
    try:
        info = os.fstat(parent_fd)
        if not stat.S_ISDIR(info.st_mode) or _parent_identity(info) != approval["parent"]:
            raise PolicyError("parent_changed")
        found = False
        for marker in markers:
            try:
                evidence = os.stat(marker, dir_fd=parent_fd, follow_symlinks=False)
            except FileNotFoundError:
                continue
            if (evidence.st_uid != info.st_uid or evidence.st_dev != info.st_dev
                    or not (stat.S_ISREG(evidence.st_mode)
                            or marker == ".git" and stat.S_ISDIR(evidence.st_mode))):
                raise PolicyError("invalid_scope")
            found = True
        if not found:
            raise PolicyError("invalid_scope")
    except PolicyError:
        raise
    except OSError as exc:
        raise PolicyError("parent_changed") from exc


def open_child(parent_fd: int, name: str, *, uid: int, generated: Collection[str], deadline: float) -> int | None:
    if (not isinstance(name, str) or name not in generated or name in {".", ".."}
            or "/" in name or "\0" in name):
        raise PolicyError("invalid_scope")
    child = None
    try:
        literal = False
        with os.scandir(parent_fd) as entries:
            for index, entry in enumerate(entries):
                if index >= 10000 or time.monotonic() >= deadline:
                    raise PolicyError("invalid_scope")
                if entry.name == name:
                    literal = True
                    break
        if time.monotonic() >= deadline:
            raise PolicyError("invalid_scope")
        try:
            entry = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
        except FileNotFoundError:
            if literal:
                raise PolicyError("invalid_scope")
            return None
        if (not literal or not stat.S_ISDIR(entry.st_mode) or entry.st_uid != uid
                or entry.st_dev != os.fstat(parent_fd).st_dev):
            raise PolicyError("invalid_scope")
        child = os.open(name, DIRECTORY, dir_fd=parent_fd)
        if _child_identity(entry) != _child_identity(os.fstat(child)):
            raise PolicyError("invalid_scope")
        check_directory_path(child, _descriptor_path(parent_fd) / name)
        if time.monotonic() >= deadline:
            raise PolicyError("invalid_scope")
        result, child = child, None
        return result
    except PolicyError:
        raise
    except OSError as exc:
        raise PolicyError("invalid_scope") from exc
    finally:
        if child is not None:
            os.close(child)


def _child_identity(info):
    return info.st_dev, info.st_ino, info.st_mode, info.st_uid, info.st_ctime_ns


def propose(path: str, *, home: Path, uid: int, generated: Collection[str], markers: Collection[str],
            local_start: str, timezone: str, now: datetime) -> dict:
    target = _scope(path, home, generated)
    window = dict(local_start=local_start, timezone=timezone)
    try:
        _window(window)
        expiration = _timestamp(_utc(now) + timedelta(days=30))
        with _open_directory(target.parent) as parent:
            parent_identity = _parent_identity(os.fstat(parent))
            if parent_identity["uid"] != uid:
                raise PolicyError("invalid_scope")
            bind_parent({"parent": parent_identity}, parent, markers=markers)
            child = open_child(parent, target.name, uid=uid, generated=generated,
                               deadline=time.monotonic() + 35)
            if child is not None:
                try:
                    check_directory_path(child, target)
                finally:
                    os.close(child)
            check_directory_path(parent, target.parent)
    except PolicyError:
        raise
    except (OSError, ValueError, KeyError, OverflowError) as exc:
        raise PolicyError("invalid_scope") from exc
    document = dict(version=1, owner_uid=uid, path=path, parent=parent_identity,
                    operation="purge_generated", window=window, expires_at=expiration,
                    cooldown_seconds=COOLDOWN_SECONDS, generation=secrets.token_hex(16), enabled=True)
    document["digest"] = digest(document)
    return document


def _validate_approval(document, home, uid, generated):
    if not isinstance(document, dict) or set(document) != APPROVAL_FIELDS:
        raise ValueError("Invalid approval fields")
    parent = document["parent"]
    if (type(document["version"]) is not int or document["version"] != 1
            or type(document["owner_uid"]) is not int or document["owner_uid"] != uid
            or not isinstance(parent, dict) or set(parent) != {"device", "inode", "uid"}
            or any(type(value) is not int or value < 0 for value in parent.values())
            or parent["uid"] != uid or document["operation"] != "purge_generated"
            or type(document["cooldown_seconds"]) is not int
            or document["cooldown_seconds"] != COOLDOWN_SECONDS
            or not _identifier(document["generation"]) or type(document["enabled"]) is not bool
            or not isinstance(document["digest"], str)
            or document["digest"] != digest(document)):
        raise ValueError("Invalid approval")
    _scope(document["path"], home, generated)
    _window(document["window"])
    _parse_time(document["expires_at"])


def validate_approval(document: dict, *, home: Path, uid: int, generated: Collection[str]) -> None:
    try:
        _validate_approval(document, home, uid, generated)
    except (ValueError, KeyError, TypeError, RecursionError, OverflowError) as exc:
        raise PolicyError("invalid_state") from exc


def _fingerprint(info):
    return (info.st_dev, info.st_ino, info.st_uid, info.st_mode, info.st_nlink,
            info.st_size, info.st_mtime_ns, info.st_ctime_ns)


@contextmanager
def _private_directory(state, uid):
    state = state.absolute()
    with _open_directory(state) as root:
        info = os.fstat(root)
        if info.st_uid != uid or info.st_mode & 0o7022:
            raise PolicyError("invalid_state")
        with _private_subdirectory(root, "maintenance", uid) as maintenance:
            with _private_subdirectory(maintenance, "cleanup", uid) as cleanup:
                yield cleanup


@contextmanager
def _private_subdirectory(parent, name, uid):
    fd = os.open(name, DIRECTORY, dir_fd=parent)
    try:
        info = os.fstat(fd)
        if info.st_uid != uid or stat.S_IMODE(info.st_mode) != 0o700:
            raise PolicyError("invalid_state")
        yield fd
    finally:
        os.close(fd)


def _read_file(parent, name, limit, uid):
    fd = os.open(name, PRIVATE_FILE, dir_fd=parent)
    with os.fdopen(fd, "rb") as handle:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != uid
                or stat.S_IMODE(info.st_mode) != 0o600
                or info.st_nlink != 1 or info.st_size > limit):
            raise PolicyError("invalid_state")
        original = _fingerprint(info)
        raw = handle.read(limit + 1)
        if len(raw) != info.st_size or original != _fingerprint(os.fstat(fd)):
            raise PolicyError("state_io")
    return _parse(raw), original


def check_approval(context: ApprovalContext) -> None:
    try:
        if context._directory_path is not None:
            with _private_directory(context._directory_path, context.document["owner_uid"]) as directory:
                if _parent_identity(os.fstat(directory)) != _parent_identity(os.fstat(context.directory_fd)):
                    raise PolicyError("disabled")
        current = os.stat("approval.json", dir_fd=context.directory_fd, follow_symlinks=False)
        if _fingerprint(current) != context.fingerprint:
            raise PolicyError("disabled")
    except PolicyError:
        raise
    except OSError as exc:
        raise PolicyError("disabled") from exc


@contextmanager
def read_approval(state: Path, *, home: Path, uid: int, generated: Collection[str]) -> Iterator[ApprovalContext | None]:
    with ExitStack() as stack:
        try:
            directory = stack.enter_context(_private_directory(state, uid))
            document, fingerprint = _read_file(directory, "approval.json", APPROVAL_LIMIT, uid)
        except FileNotFoundError:
            yield None
            return
        except PolicyError:
            raise
        except OSError as exc:
            raise PolicyError("state_io") from exc
        except (ValueError, TypeError, RecursionError) as exc:
            raise PolicyError("invalid_state") from exc
        validate_approval(document, home=home, uid=uid, generated=generated)
        context = ApprovalContext(document, directory, fingerprint, state)
        check_approval(context)
        yield context


def _validate_pending(value):
    if value is None:
        return
    if (not isinstance(value, dict) or set(value) != {"plan_id", "path", "generation", "submitted_at"}
            or not _identifier(value["plan_id"]) or not _identifier(value["generation"])):
        raise ValueError("Invalid pending intent")
    _absolute(value["path"])
    _parse_time(value["submitted_at"])


def read_intent(state: Path, *, uid: int) -> dict | None:
    try:
        with _private_directory(state, uid) as directory:
            document, fingerprint = _read_file(directory, "run.json", INTENT_LIMIT, uid)
            try:
                current = os.stat("run.json", dir_fd=directory, follow_symlinks=False)
            except FileNotFoundError as exc:
                raise PolicyError("state_io") from exc
            if fingerprint != _fingerprint(current):
                raise PolicyError("state_io")
        if (not isinstance(document, dict)
                or set(document) != {"version", "generation", "last_receipt", "cooldown_since", "pending"}
                or type(document["version"]) is not int or document["version"] != 1
                or not _identifier(document["generation"])
                or document["last_receipt"] is not None and not isinstance(document["last_receipt"], dict)):
            raise ValueError("Invalid run state")
        if document["cooldown_since"] is not None:
            _parse_time(document["cooldown_since"])
        _validate_pending(document["pending"])
        if document["pending"] is not None and document["pending"]["generation"] != document["generation"]:
            raise ValueError("Pending intent generation mismatch")
        return document
    except FileNotFoundError:
        return None
    except PolicyError:
        raise
    except OSError as exc:
        raise PolicyError("state_io") from exc
    except (ValueError, TypeError, KeyError, RecursionError, OverflowError) as exc:
        raise PolicyError("invalid_state") from exc


def eligible(approval: dict, run: dict, *, now: datetime, plan_id: str | None = None) -> datetime:
    if not approval["enabled"]:
        raise PolicyError("disabled")
    if not isinstance(run, dict) or run.get("generation") != approval["generation"]:
        raise PolicyError("invalid_state")
    try:
        now = _utc(now)
        expiration = _parse_time(approval["expires_at"])
        hour, zone = _window(approval["window"])
        local = now.astimezone(zone)
        opening = local.replace(hour=hour, minute=0, second=0, microsecond=0, fold=0)
        opening_utc = opening.astimezone(utc_zone.utc)
        closing = min(opening_utc + timedelta(hours=1), expiration)
        cooldown = _parse_time(run["cooldown_since"]) if run["cooldown_since"] is not None else None
        pending = run["pending"]
        if now >= expiration:
            raise PolicyError("expired")
        if (opening_utc.astimezone(zone).replace(tzinfo=None) != opening.replace(tzinfo=None)
                or not opening_utc <= now < closing):
            raise PolicyError("outside_window")
        if cooldown is not None and now - cooldown < timedelta(seconds=approval["cooldown_seconds"]):
            raise PolicyError("cooldown")
        if plan_id is None:
            if pending is not None:
                raise PolicyError("pending_attempt")
        elif (pending is None or pending["plan_id"] != plan_id or pending["path"] != approval["path"]
              or pending["generation"] != approval["generation"] or _parse_time(pending["submitted_at"]) > now):
            raise PolicyError("pending_attempt")
        return closing
    except (KeyError, TypeError, ValueError, OverflowError) as exc:
        raise PolicyError("invalid_state") from exc
