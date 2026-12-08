"""Schedule one exact, explicitly approved generated tree through Storage Recovery."""
import argparse
from contextlib import contextmanager, suppress
from datetime import datetime, timezone
import fcntl
import hmac
import http.client
import json
import math
import os
from pathlib import Path
import plistlib
import re
import socket
import stat
import subprocess
import sys
import threading
import time
from urllib.parse import urlencode

import resource_cleanup_policy as policy
import resource_disk_audit as audit
from resource_cleanup_policy import PolicyError
from resource_storage import GENERATED, MARKERS

LABEL = "agency.marketinc.disk-cleanup"
SCRIPT = Path(__file__).resolve().with_name("recursos.py")
RUN_SECONDS = 180
PHASE_SECONDS = 35
PANEL_LIMIT = 4096
REPLY_LIMIT = 1024 * 1024
JSON_LIMIT = 1024
ACTIVATION = "activation.json"
STORAGE = "/api/storage"
ENV_JOB_STATE = "RESOURCE_GUARD_ACTIVE_JOB_STATE"
ENV_CLEANUP_GENERATION = "RESOURCE_GUARD_CLEANUP_GENERATION"
ENV_CLEANUP_DEADLINE = "RESOURCE_GUARD_CLEANUP_DEADLINE"
ACTIVE = {"queued", "running"}
DEFERRED = {"disabled", "expired", "outside_window", "cooldown", "approval_changed",
            "runner_busy", "engine_unavailable", "storage_busy", "deadline", "capacity_defer",
            "capacity_unknown", "backup_active", "backup_unknown", "target_absent", "scan_blocked",
            "plan_blocked", "queue_deferred", "clock_changed", "activation_pending"}
STATE_REASONS = DEFERRED | {"invalid_scope", "invalid_state", "state_io", "pending_attempt", "parent_changed"}
PREACCEPT_REASONS = {"backup_active", "backup_unknown", "capacity_defer", "capacity_unknown",
                     "outside_window", "expired", "disabled", "cooldown", "policy_changed",
                     "parent_changed", "engine_busy", "engine_journal_full", "pending_attempt",
                     "invalid_scope", "invalid_state", "state_io", "gate_unavailable", "plan_blocked"}


def utc_now():
    return datetime.now(timezone.utc)


def stamp(value):
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def time_value(value):
    return datetime.fromisoformat(value.removesuffix("Z") + "+00:00")


def invalid_constant(_):
    raise ValueError("Non-finite number")


def strict_json(raw):
    def finite_float(value):
        result = float(value)
        if not math.isfinite(result):
            raise ValueError("Non-finite number")
        return result

    # Decode only UTF-8. json.loads(bytes) otherwise accepts alternate encodings.
    return json.loads(raw.decode("utf-8"), object_pairs_hook=audit.unique_object,
                      parse_constant=invalid_constant, parse_float=finite_float)


def identifier(value):
    return isinstance(value, str) and re.fullmatch("[A-Za-z0-9_-]{1,128}", value) is not None


def response_reason(value, fallback):
    reason = value.get("reason")
    return reason if isinstance(reason, str) and reason in STATE_REASONS else fallback


def remaining(deadline, clock=time.monotonic):
    duration = deadline - clock()
    if duration <= 0:
        raise PolicyError("deadline")
    return duration


def render_plist(state):
    return plistlib.dumps({
        "Label": LABEL,
        "ProgramArguments": [str(Path(sys.executable).absolute()), "-B", str(SCRIPT),
                             "disco", "limpieza", "periodico"],
        "WorkingDirectory": "/",
        "EnvironmentVariables": {
            "PYTHONDONTWRITEBYTECODE": "1",
            "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
            "RESOURCE_GUARD_STATE": str(state.absolute()),
        },
        "StandardOutPath": "/dev/null",
        "StandardErrorPath": "/dev/null",
        "StartInterval": 1800,
        "Nice": 15,
        "LowPriorityIO": True,
        "RunAtLoad": False,
    })


def panel_peer(panel, budget):
    """Check the advertised epoch and the listener owned by that process."""
    deadline = time.monotonic() + min(2, budget)
    pid = str(panel["pid"])
    owner = str(os.getuid())
    bundled_script = Path.home() / "Applications/Recursos.app/Contents/Resources/engine/scripts/recursos.py"
    role_paths = "|".join(re.escape(str(path)) for path in (SCRIPT, bundled_script))
    role = re.compile(r"/(?:[^\n]*/)?(?:Python|python3(?:\.[0-9]+)?)(?: -B)? (?:" + role_paths
                      + r") panel(?: --port [0-9]+)?(?: --open)?")
    try:
        def process():
            raw = audit.read_command(("/bin/ps", "-ww", "-p", pid, "-o", "uid=,lstart=,command="),
                                     remaining(deadline)).decode("utf-8")
            fields = raw.split(None, 6)
            return (len(fields) == 7 and fields[0] == owner
                    and " ".join(fields[1:6]) == panel["start"]
                    and role.fullmatch(fields[6].rstrip("\n")) is not None)

        if not process():
            return False
        listening = audit.read_command(
            ("/usr/sbin/lsof", "-nP", "-a", "-p", pid, "-iTCP", "-sTCP:LISTEN", "-Fpn"),
            remaining(deadline),
        ).decode("utf-8").splitlines()
        return ("p" + pid in listening and f"n127.0.0.1:{panel['port']}" in listening and process())
    except (ValueError, OSError, subprocess.SubprocessError):
        return False


def close_socket(sock):
    with suppress(OSError):
        sock.shutdown(socket.SHUT_RDWR)


class Panel:
    def __init__(self, state, *, peer_check, clock=time.monotonic):
        self.state = state
        self.peer_check = peer_check
        self.clock = clock
        self.epoch = None

    def _info(self):
        with audit.directory(self.state) as parent:
            info = os.fstat(parent)
            if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
                raise ValueError("Invalid panel state directory")
            raw, file_info = audit.read_private(parent, "panel.json", PANEL_LIMIT)
            if stat.S_IMODE(file_info.st_mode) != 0o600:
                raise ValueError("Invalid panel file mode")
        data = strict_json(raw)
        if (not isinstance(data, dict) or set(data) != {"pid", "start", "url"}
                or type(data["pid"]) is not int or not 1 < data["pid"] <= 2**31 - 1
                or not isinstance(data["start"], str) or not 1 <= len(data["start"]) <= 128
                or not isinstance(data["url"], str)):
            raise ValueError("Invalid panel metadata")
        address = re.fullmatch(r"http://127\.0\.0\.1:([1-9][0-9]{0,4})/#([A-Za-z0-9_-]{1,128})",
                               data["url"])
        if not address or int(address[1]) > 65535:
            raise ValueError("Invalid panel address")
        return dict(pid=data["pid"], start=data["start"], port=int(address[1]),
                    token=address[2], fingerprint=audit.fingerprint(file_info))

    def request(self, method, path, deadline, payload=None, limit=REPLY_LIMIT):
        try:
            identity = self._info()
            if self.epoch is not None and identity != self.epoch:
                raise PolicyError("engine_unavailable")
            timeout = remaining(deadline, self.clock)
            conn = http.client.HTTPConnection("127.0.0.1", identity["port"], timeout=timeout)
            try:
                conn.connect()
                sock = conn.sock
                if (not self.peer_check({key: identity[key] for key in ("pid", "start", "port")},
                                        remaining(deadline, self.clock)) or self._info() != identity):
                    raise PolicyError("engine_unavailable")
                timeout = remaining(deadline, self.clock)
                sock.settimeout(timeout)
                # Bound the entire exchange, including headers that arrive a byte at a time.
                timer = threading.Timer(timeout, close_socket, args=(sock,))
                timer.daemon = True
                timer.start()
                try:
                    body = None if payload is None else json.dumps(
                        payload, allow_nan=False, separators=(",", ":")).encode()
                    headers = {"X-Recursos-Token": identity["token"], "Connection": "close"}
                    if body is not None:
                        headers["Content-Type"] = "application/json"
                    conn.request(method, path, body=body, headers=headers)
                    with conn.getresponse() as resp:
                        if 300 <= resp.status < 400:
                            raise PolicyError("engine_unavailable")
                        if resp.length is not None and resp.length > limit:
                            raise ValueError("Panel response too large")
                        status = resp.status
                        raw = resp.read(limit + 1)
                        if len(raw) > limit:
                            raise ValueError("Panel response too large")
                    remaining(deadline, self.clock)
                    value = strict_json(raw)
                    if not isinstance(value, dict):
                        raise ValueError("Invalid panel response")
                    self.epoch = identity
                    return status, value
                finally:
                    timer.cancel()
            finally:
                conn.close()
        except PolicyError:
            raise
        except (OSError, http.client.HTTPException, ValueError, RecursionError):
            raise PolicyError("engine_unavailable") from None

    def handshake(self, deadline):
        status, value = self.request("GET", STORAGE + "/maintenance/capabilities",
                                     deadline, limit=JSON_LIMIT)
        if status != 200 or value != {"maintenance_contract": 1} or type(value["maintenance_contract"]) is not int:
            raise PolicyError("engine_unavailable")


@contextmanager
def private_child(parent, name, create=False):
    child = audit.ensure_private_dir(parent, name) if create else os.open(
        name, audit.OPEN_FILE | os.O_DIRECTORY, dir_fd=parent)
    try:
        verify_private_directory(child)
        yield child
    finally:
        os.close(child)


def verify_private_directory(directory):
    info = os.fstat(directory)
    if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
        raise PolicyError("invalid_state")


def write_document(parent, name, document, limit):
    data = json.dumps(document, allow_nan=False, sort_keys=True, separators=(",", ":")).encode()
    if len(data) > limit:
        raise PolicyError("invalid_state")
    with audit.temporary_file(parent, data) as temporary:
        os.replace(temporary, name, src_dir_fd=parent, dst_dir_fd=parent)
        os.fsync(parent)


def data_measurement(rows):
    if not isinstance(rows, list):
        return None
    data = [row for row in rows if isinstance(row, dict) and row.get("mount_path") == audit.VOLUME]
    if len(data) != 1:
        return None
    row = data[0]
    total, free, device = (row.get(k) for k in ("total_bytes", "available_bytes", "device"))
    measured = row.get("measured_at")
    if (row.get("status") != "ready" or not identifier(row.get("id"))
            or not all(audit.nonnegative_int(v) for v in (total, free, device))
            or not 0 <= free <= total or total == 0
            or not isinstance(measured, str) or len(measured) > 64):
        return None
    try:
        if not measured.endswith("Z") or stamp(time_value(measured)) != measured:
            return None
    except ValueError:
        return None
    return {k: row[k] for k in ("id", "device", "mount_path", "total_bytes", "available_bytes", "measured_at")}


def operation_measurements(operation, result):
    apparent, allocated = result.get("apparent_bytes"), result.get("allocated_bytes")
    before, after = (data_measurement(operation.get(k)) for k in ("volumes_before", "volumes_after"))
    delta = None
    if (before and after and all(before[key] == after[key] for key in ("id", "device", "total_bytes"))
            and time_value(after["measured_at"]) >= time_value(before["measured_at"])):
        delta = after["available_bytes"] - before["available_bytes"]
    return dict(apparent_bytes=apparent if audit.nonnegative_int(apparent) else None,
                allocated_bytes=allocated if audit.nonnegative_int(allocated) else None,
                data_before=before, data_after=after, observed_available_delta_bytes=delta)


def run_fifo(state, deadline, generation):
    # Leave time for the FIFO manager to release its slot before the outer deadline.
    work_deadline = deadline - min(4, remaining(deadline) / 4)
    env = dict(os.environ, RESOURCE_GUARD_STATE=str(state),
               **{ENV_CLEANUP_GENERATION: generation, ENV_CLEANUP_DEADLINE: str(work_deadline)})
    interpreter = [str(Path(sys.executable).absolute()), "-B", str(SCRIPT)]
    # --exclusivo: with N queue slots (8-dic-2026) the cleanup must still run with no test beside it.
    cmd = [*interpreter, "ejecutar", "--exclusivo", "--timeout", str(RUN_SECONDS), "--espera-max", "0",
           "--hilos", "1", "--cwd", "/", "--", *interpreter, "disco", "limpieza", "ejecutar", "--json"]
    # The parent sends cancellation to the existing FIFO manager, which owns its child group.
    child = subprocess.Popen(cmd, cwd="/", env=env, stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        return child.wait(timeout=remaining(work_deadline))
    except (subprocess.TimeoutExpired, PolicyError):
        if child.poll() is None:
            with suppress(ProcessLookupError):
                child.terminate()
        # The FIFO manager performs the existing process-group cleanup on SIGTERM.
        try:
            child.wait(timeout=max(0, deadline - time.monotonic() - .1))
        except subprocess.TimeoutExpired:
            with suppress(ProcessLookupError):
                child.kill()
            child.wait(timeout=max(0, deadline - time.monotonic()))
        return 75


class Cleanup:
    def __init__(self, state, *, home=None, uid=None, capacity_check=None,
                 backup_check=None, peer_check=None, now=utc_now, clock=time.monotonic,
                 sleep=time.sleep):
        self.state = Path(state).absolute()
        self.home = Path.home() if home is None else home
        self.uid = os.getuid() if uid is None else uid
        self.capacity_check = capacity_check
        self.backup_check = backup_check or (lambda seconds: audit.backup_sample(timeout=min(2, seconds)))
        self.peer_check = peer_check or panel_peer
        self.now = now
        self.clock = clock
        self.sleep = sleep

    @contextmanager
    def directory(self, create=False):
        with audit.directory(self.state.parent if create else self.state) as outer:
            if create:
                with private_child(outer, self.state.name, True) as root:
                    with private_child(root, "maintenance", True) as maintenance:
                        with private_child(maintenance, "cleanup", True) as cleanup:
                            yield cleanup
            else:
                verify_private_directory(outer)
                with private_child(outer, "maintenance") as maintenance:
                    with private_child(maintenance, "cleanup") as cleanup:
                        yield cleanup

    @contextmanager
    def lock(self, name="cleanup.lock", *, create=False):
        with self.directory(create=create) as parent:
            fd = os.open(name, audit.OPEN_FILE | os.O_CREAT, 0o600, dir_fd=parent)
            try:
                initial = audit.checked_file(fd, 0)
                if stat.S_IMODE(initial.st_mode) != 0o600:
                    raise PolicyError("invalid_state")
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError as exc:
                    raise PolicyError("runner_busy") from exc
                current = os.stat(name, dir_fd=parent, follow_symlinks=False)
                if audit.fingerprint(initial) != audit.fingerprint(current):
                    raise PolicyError("state_io")
                yield parent
            finally:
                os.close(fd)

    def approval_context(self):
        return policy.read_approval(self.state, home=self.home, uid=self.uid, generated=GENERATED)

    def intent(self):
        return policy.read_intent(self.state, uid=self.uid)

    def write(self, parent, name, value, limit):
        with self.directory() as current:
            if audit.identity(os.fstat(current)) != audit.identity(os.fstat(parent)):
                raise PolicyError("state_io")
            write_document(parent, name, value, limit)

    def read_activation(self, parent):
        try:
            raw, info = audit.read_private(parent, ACTIVATION, JSON_LIMIT)
            transaction = strict_json(raw)
        except FileNotFoundError:
            return None
        except (ValueError, RecursionError) as exc:
            raise PolicyError("invalid_state") from exc
        if (stat.S_IMODE(info.st_mode) != 0o600 or not isinstance(transaction, dict)
                or set(transaction) != {"before", "proposal", "generation", "run", "cancelled", "digest"}
                or not identifier(transaction["generation"]) or type(transaction["cancelled"]) is not bool
                or any(not isinstance(transaction[key], str) or not re.fullmatch("[0-9a-f]{64}", transaction[key])
                       for key in transaction.keys() - {"generation", "cancelled"}
                       if key != "before" or transaction[key] is not None)
                or transaction["digest"] != policy.digest(transaction)):
            raise PolicyError("invalid_state")
        return transaction

    def write_activation(self, parent, transaction):
        self.write(parent, ACTIVATION, dict(transaction, digest=policy.digest(transaction)), JSON_LIMIT)

    def activation_run(self, transaction, approval, run):
        approval_digest = approval["digest"] if approval else None
        if transaction["cancelled"] and approval:
            if approval["enabled"]:
                raise PolicyError("invalid_state")
            if approval_digest != transaction["before"]:
                approval_digest = policy.digest(dict(approval, enabled=True))
        installed = approval_digest == transaction["proposal"]
        generation = transaction["generation"]
        if installed:
            if approval["generation"] != generation or not run or run["generation"] != generation:
                raise PolicyError("invalid_state")
        elif approval_digest != transaction["before"]:
            raise PolicyError("invalid_state")
        if run is None:
            if approval is not None:
                raise PolicyError("invalid_state")
            run = dict(version=1, last_receipt=None, cooldown_since=None, pending=None)
        elif run["pending"] is not None or run["generation"] not in (
                generation, approval["generation"] if approval else None):
            raise PolicyError("invalid_state")
        updated = dict(run, generation=generation)
        if policy.digest(updated) != transaction["run"]:
            raise PolicyError("invalid_state")
        return installed, updated

    def status(self):
        try:
            with self.lock() as parent, self.approval_context() as context:
                approval = context.document if context else None
                run = self.intent()
                transaction = self.read_activation(parent)
                if transaction is not None:
                    self.activation_run(transaction, approval, run)
                    return dict(approval=approval, run=run, activation_pending=True)
                if (approval and approval["enabled"]
                        and (run is None or run["generation"] != approval["generation"])):
                    raise PolicyError("invalid_state")
                return dict(approval=approval, run=run)
        except FileNotFoundError:
            return dict(approval=None, run=None)

    def propose(self, path, hour, zone):
        approval = policy.propose(path, home=self.home, uid=self.uid, generated=GENERATED,
                                  markers=MARKERS, local_start=hour, timezone=zone, now=self.now())
        with self.lock(create=True) as parent:
            if self.read_activation(parent) is not None:
                raise PolicyError("activation_pending")
            self.read_proposal(parent)
            self.write(parent, "proposal.json", approval, policy.APPROVAL_LIMIT)
        return dict(approval=approval, irreversible=True,
                    effect="Borrado permanente del directorio generado y su contenido, sin Papelera.",
                    required_condition="Sin compilaciones ni otros escritores durante la ventana.",
                    limits=dict(window_seconds=3600, scan_seconds=PHASE_SECONDS, scan_steps=250000,
                                plan_seconds=PHASE_SECONDS, manifest_entries=100000,
                                execution_seconds=70, runner_seconds=RUN_SECONDS, max_trees=1))

    def read_proposal(self, parent):
        try:
            raw, info = audit.read_private(parent, "proposal.json", policy.APPROVAL_LIMIT)
        except FileNotFoundError:
            return None
        if stat.S_IMODE(info.st_mode) != 0o600:
            raise PolicyError("invalid_state")
        proposal = strict_json(raw)
        policy.validate_approval(proposal, home=self.home, uid=self.uid, generated=GENERATED)
        return proposal

    def activate(self, confirmation):
        try:
            with self.lock() as parent:
                proposal = self.read_proposal(parent)
                if (not proposal or not isinstance(confirmation, str) or not confirmation.isascii()
                        or not hmac.compare_digest(proposal["digest"], confirmation)):
                    raise PolicyError("confirmation_mismatch")
                if not proposal["enabled"] or self.now() >= time_value(proposal["expires_at"]):
                    raise PolicyError("expired")
                with self.approval_context() as context:
                    current = context.document if context else None
                    previous = self.intent()
                    if previous and previous["pending"] is not None:
                        raise PolicyError("pending_attempt")
                    if context:
                        policy.check_approval(context)
                    transaction = self.read_activation(parent)
                    if transaction is not None:
                        if (transaction["cancelled"] or transaction["proposal"] != proposal["digest"]
                                or transaction["generation"] != proposal["generation"]):
                            raise PolicyError("activation_pending")
                        _, run = self.activation_run(transaction, current, previous)
                        # A prior rename could have succeeded before its directory flush failed.
                        os.fsync(parent)
                    else:
                        if (current is None) != (previous is None) or (
                                current and previous["generation"] != current["generation"]):
                            raise PolicyError("invalid_state")
                        if current and proposal["generation"] == current["generation"]:
                            if proposal == current:
                                return dict(approval=proposal)
                            raise PolicyError("new_proposal_required")
                        run = dict(previous or dict(version=1, last_receipt=None, cooldown_since=None, pending=None),
                                   generation=proposal["generation"])
                        self.write_activation(parent, dict(
                            before=current["digest"] if current else None, proposal=proposal["digest"],
                            generation=proposal["generation"], run=policy.digest(run), cancelled=False))
                    self.write(parent, "run.json", run, policy.INTENT_LIMIT)
                    self.write(parent, "approval.json", proposal, policy.APPROVAL_LIMIT)
                    os.unlink(ACTIVATION, dir_fd=parent)
                    os.fsync(parent)
        except FileNotFoundError as exc:
            raise PolicyError("confirmation_mismatch") from exc
        return dict(approval=proposal)

    def disable(self):
        try:
            with self.lock() as parent, self.approval_context() as context:
                disabled = None
                if context:
                    # Revoke even when a damaged journal blocks activation.
                    policy.check_approval(context)
                    disabled = dict(context.document, enabled=False)
                    disabled["digest"] = policy.digest(disabled)
                    self.write(parent, "approval.json", disabled, policy.APPROVAL_LIMIT)
                try:
                    transaction = self.read_activation(parent)
                    if transaction is None:
                        return dict(approval=disabled)
                    cancelled = dict(transaction, cancelled=True)
                    previous = self.intent()
                    installed, run = self.activation_run(cancelled, disabled, previous)
                except PolicyError:
                    return dict(approval=disabled)
                self.write_activation(parent, cancelled)
                if not installed:
                    if disabled is not None:
                        self.write(parent, "run.json", dict(run, generation=disabled["generation"]),
                                   policy.INTENT_LIMIT)
                    elif previous is not None:
                        os.unlink("run.json", dir_fd=parent)
                        os.fsync(parent)
                os.unlink(ACTIVATION, dir_fd=parent)
                os.fsync(parent)
                return dict(approval=disabled)
        except FileNotFoundError:
            return dict(approval=None)

    def authorized(self, approval, now, *, plan_id=None):
        with self.approval_context() as context:
            current = context.document if context else None
            if current is None or current["enabled"] is not True:
                raise PolicyError("disabled")
            if approval is not None and current != approval:
                raise PolicyError("approval_changed")
            with self.directory() as parent:
                if self.read_activation(parent) is not None:
                    raise PolicyError("activation_pending")
            run = self.intent()
            closing = policy.eligible(current, run, now=now, plan_id=plan_id)
            policy.check_approval(context)
            return current, closing

    def publish(self, approval, plan_id, started_at=None):
        if not identifier(plan_id):
            raise PolicyError("plan_blocked")
        with self.lock() as parent:
            now = self.now()
            self.authorized(approval, now)
            run = self.intent()
            pending = dict(plan_id=plan_id, path=approval["path"], generation=approval["generation"],
                           submitted_at=stamp(now))
            receipt = self.receipt(pending, "pending", "execute", "intent_recorded")
            if started_at is not None:
                receipt["started_at"] = started_at
            run.update(pending=pending, last_receipt=receipt)
            self.write(parent, "run.json", run, policy.INTENT_LIMIT)
            return pending

    def receipt(self, pending, state, stage, reason, **values):
        return dict(state=state, stage=stage, reason=reason, path=pending["path"],
                    plan_id=pending.get("plan_id"), generation=pending["generation"],
                    started_at=pending["submitted_at"], resolved_at=None, blockers=[],
                    **values)

    def record(self, pending, receipt, *, resolved=False):
        with self.lock() as parent, self.approval_context():
            run = self.intent()
            if (run is None or run["generation"] != pending["generation"]
                    or run["pending"] != pending):
                raise PolicyError("pending_attempt")
            previous = run["last_receipt"]
            if previous and previous.get("plan_id") == pending["plan_id"]:
                receipt["started_at"] = previous.get("started_at", receipt["started_at"])
            run["last_receipt"] = receipt
            if resolved:
                run["pending"] = None
                if receipt["state"] == "complete":
                    action = max(self.now(), time_value(pending["submitted_at"]))
                    old = run["cooldown_since"]
                    run["cooldown_since"] = stamp(max(action, time_value(old))) if old else stamp(action)
            self.write(parent, "run.json", run, policy.INTENT_LIMIT)

    def remember_preflight(self, status, receipt):
        with self.lock() as parent, self.approval_context() as context:
            if (context is None or context.document != status["approval"]
                    or self.read_activation(parent) is not None):
                return
            run = self.intent()
            if run != status["run"] or run is None or run["pending"] is not None:
                return
            run["last_receipt"] = receipt
            self.write(parent, "run.json", run, policy.INTENT_LIMIT)

    def fresh_gates(self, deadline):
        capacity = self.capacity_check(remaining(deadline, self.clock)) if self.capacity_check else {}
        if (not isinstance(capacity, dict) or capacity.get("decision") != "allow"
                or capacity.get("can_start") is not True):
            raise PolicyError("capacity_defer" if isinstance(capacity, dict)
                              and capacity.get("decision") == "defer" else "capacity_unknown")
        backup = self.backup_check(remaining(deadline, self.clock))
        status = backup.get("status") if isinstance(backup, dict) else None
        if status != "inactive":
            raise PolicyError("backup_active" if status == "active" else "backup_unknown")

    def pause(self, deadline):
        self.sleep(min(1, remaining(deadline, self.clock)))
        remaining(deadline, self.clock)

    def observe(self, panel, pending, deadline):
        path = STORAGE + "/operation?" + urlencode({"plan_id": pending["plan_id"]})
        stage, reason, resolved = "recover", "operation_unknown", False
        item, measurement, operation_id = {}, {}, None
        try:
            while True:
                status, operation = panel.request("GET", path, deadline)
                if (status != 200 or operation.get("plan_id") != pending["plan_id"]
                        or not identifier(operation.get("operation_id"))):
                    break
                operation_id = operation["operation_id"]
                state = operation.get("state")
                if isinstance(state, str) and state in ACTIVE:
                    self.pause(deadline)
                    continue
                results = operation.get("results")
                if (isinstance(results, list) and len(results) == 1 and isinstance(results[0], dict)
                        and results[0].get("path") == pending["path"]):
                    item = results[0]
                    measurement = operation_measurements(operation, item)
                    if (state == "complete" and item.get("status") == "succeeded"
                            and operation.get("effect_status") in (None, "applied")
                            and item.get("effect_status") in (None, "applied")):
                        reason, resolved = "complete", True
                    elif (state in ("failed", "cancelled") and item.get("status") in ("failed", "skipped")
                          and (operation.get("effect_status") == "none" or item.get("effect_status") == "none")
                          and operation.get("effect_status") in (None, "none")
                          and item.get("effect_status") in (None, "none")):
                        reason, resolved = "no_effect", True
                    elif state == "partial":
                        reason = "partial"
                break
        except PolicyError as exc:
            reason = exc.code
        receipt = self.receipt(pending, reason if resolved or reason == "partial" else "unknown",
                               stage, reason, operation_id=operation_id, **measurement)
        if resolved:
            receipt["resolved_at"] = stamp(max(self.now(), time_value(pending["submitted_at"])))
        else:
            receipt["blockers"] = [reason]
        self.record(pending, receipt, resolved=resolved)
        return receipt

    def reject(self, pending, state, reason):
        receipt = self.receipt(pending, state, "execute", reason)
        receipt["resolved_at"] = stamp(max(self.now(), time_value(pending["submitted_at"])))
        receipt["blockers"] = [reason]
        self.record(pending, receipt, resolved=True)
        return receipt

    def scan(self, panel, limit):
        stage = STORAGE + "/maintenance/scan"
        phase = min(limit(), self.clock() + PHASE_SECONDS)
        status, scan = panel.request("POST", stage, phase, {})
        if status == 409:
            raise PolicyError(response_reason(scan, "storage_busy"))
        if status not in (200, 202) or not identifier(scan.get("scan_id")):
            raise PolicyError("scan_blocked")
        scan_id = scan["scan_id"]
        while isinstance(scan.get("state"), str) and scan["state"] in ACTIVE:
            self.pause(phase)
            status, scan = panel.request("GET", STORAGE + "/scan?" + urlencode({"id": scan_id, "limit": 3}),
                                         min(phase, limit()))
            if status != 200 or scan.get("scan_id") != scan_id:
                raise PolicyError("scan_blocked")
        if scan.get("state") == "absent":
            raise PolicyError("target_absent")
        if (scan.get("state") != "complete" or not isinstance(scan.get("coverage"), dict)
                or scan["coverage"].get("status") != "complete" or not isinstance(scan.get("objects"), list)
                or scan.get("next_offset") is not None):
            raise PolicyError("scan_blocked")
        return scan

    def run(self, *, generation=None, deadline=None, observe_only=False):
        deadline = min(math.inf if deadline is None else deadline, self.clock() + RUN_SECONDS)
        pending, snapshot, stage, started = None, None, "preflight", None
        try:
            initial = self.intent()
            if initial is None and observe_only:
                return dict(state="deferred", stage=stage, reason="disabled")
            with self.lock("runner.lock"):
                run = self.intent()
                pending = run["pending"] if run else None
                panel = Panel(self.state, peer_check=self.peer_check, clock=self.clock)
                if pending is not None:
                    try:
                        panel.handshake(deadline)
                    except PolicyError as exc:
                        receipt = self.receipt(pending, "unknown", "recover", exc.code)
                        receipt["blockers"] = [exc.code]
                        self.record(pending, receipt)
                        return receipt
                    return self.observe(panel, pending, deadline)
                if observe_only:
                    return dict(state="deferred", stage=stage, reason="no_pending")
                snapshot = self.status()
                previous_now = self.now()
                approval, closing = self.authorized(snapshot["approval"], previous_now)
                if generation is not None and approval["generation"] != generation:
                    raise PolicyError("approval_changed")
                started = stamp(previous_now)
                work_deadline = min(deadline, self.clock() + (closing - previous_now).total_seconds())

                def check(plan_id=None):
                    nonlocal previous_now, work_deadline
                    now = self.now()
                    if now < previous_now:
                        raise PolicyError("clock_changed")
                    previous_now = now
                    _, closes = self.authorized(approval, now, plan_id=plan_id)
                    work_deadline = min(work_deadline, self.clock() + (closes - now).total_seconds())
                    remaining(work_deadline, self.clock)
                    return work_deadline

                stage = "engine"
                panel.handshake(check())
                stage = "scan"
                self.fresh_gates(check())
                scan = self.scan(panel, check)
                objects = [row for row in scan["objects"] if isinstance(row, dict)
                           and row.get("kind") == "generated"]
                if (len(objects) != 1 or objects[0].get("path") != approval["path"]
                        or not identifier(objects[0].get("id"))
                        or not isinstance(objects[0].get("coverage"), dict)
                        or objects[0]["coverage"].get("status") != "complete"
                        or not isinstance(objects[0].get("supported_operations"), list)
                        or "purge_generated" not in objects[0]["supported_operations"]):
                    raise PolicyError("scan_blocked")
                object_id = objects[0]["id"]
                stage = "plan"
                code, plan = panel.request("POST", STORAGE + "/plans", min(check(), self.clock() + PHASE_SECONDS),
                                           dict(scan_id=scan["scan_id"], object_ids=[object_id],
                                                operation="purge_generated"))
                if code == 409:
                    raise PolicyError(response_reason(plan, "storage_busy"))
                selected = plan.get("objects")
                if (code != 200 or plan.get("operation") != "purge_generated" or plan.get("irreversible") is not True
                        or plan.get("blocked_reasons") != [] or not identifier(plan.get("plan_id"))
                        or not identifier(plan.get("nonce")) or not isinstance(plan.get("confirmation"), str)
                        or not 1 <= len(plan["confirmation"]) <= 256
                        or not isinstance(selected, list) or len(selected) != 1 or not isinstance(selected[0], dict)
                        or selected[0].get("id") != object_id or selected[0].get("path") != approval["path"]):
                    raise PolicyError("plan_blocked")
                stage = "execute"
                self.fresh_gates(check())
                check()
                expiration = plan.get("expires_at")
                try:
                    expires = time_value(expiration) if isinstance(expiration, str) else None
                    if expires is None or stamp(expires) != expiration or self.now() >= expires:
                        raise ValueError("Invalid or expired plan date")
                except ValueError:
                    raise PolicyError("plan_blocked") from None
                pending = self.publish(approval, plan["plan_id"], started_at=started)
                try:
                    execute_deadline = min(check(plan["plan_id"]),
                                           self.clock() + (expires - self.now()).total_seconds())
                    remaining(execute_deadline, self.clock)
                except PolicyError as exc:
                    return self.reject(pending, "no_effect", exc.code)
                # Only a synchronous, explicit rejection proves this POST was never accepted.
                code, reply = None, {}
                with suppress(PolicyError):
                    code, reply = panel.request(
                        "POST", STORAGE + "/execute", execute_deadline,
                        {key: plan[key] for key in ("plan_id", "nonce", "confirmation")}
                        | {"irreversible_acknowledged": True})
                reason = reply.get("reason")
                if (code == 409 and reply.get("accepted") is False
                        and reply.get("phase") == "preacceptance" and reply.get("plan_id") == pending["plan_id"]
                        and isinstance(reason, str) and reason in PREACCEPT_REASONS):
                    return self.reject(pending, "deferred", reason)
                return self.observe(panel, pending, deadline)
        except FileNotFoundError:
            reason = "disabled" if snapshot is None and pending is None else "state_io"
        except PolicyError as exc:
            reason = exc.code
        except (OSError, ValueError, subprocess.SubprocessError, RecursionError):
            reason = "state_io"
        result = dict(state="unknown" if pending is not None else
                      "deferred" if reason in DEFERRED else "failed", stage=stage, reason=reason,
                      blockers=[reason])
        if pending is None and snapshot is not None and snapshot["approval"] is not None and stage != "preflight":
            try:
                approved = snapshot["approval"]
                attempt = dict(path=approved["path"], generation=approved["generation"], submitted_at=started)
                saved = self.receipt(attempt, result["state"], stage, reason)
                saved["blockers"] = [reason]
                saved["resolved_at"] = stamp(self.now())
                self.remember_preflight(snapshot, saved)
                return saved
            except (PolicyError, OSError, ValueError):
                return dict(state="failed", stage=stage, reason="state_io", blockers=["state_io"])
        return result

    def scheduled(self, *, queue=run_fifo):
        deadline = self.clock() + RUN_SECONDS
        try:
            run = self.intent()
            if run and run["pending"] is not None:
                return self.run(deadline=deadline, observe_only=True)
            now = self.now()
            approval, _ = self.authorized(None, now)
            remaining(deadline, self.clock)
            code = queue(self.state, deadline, approval["generation"])
            current = self.intent()
            if current and current["generation"] == approval["generation"]:
                receipt = current["last_receipt"]
                if receipt is not None and (current["pending"] is not None
                                            or code == 0 and receipt.get("state") == "complete"
                                            or current != run and receipt.get("state") in ("deferred", "no_effect", "failed")):
                    return receipt
            reason = "queue_deferred" if code == 75 else "runner_failed"
            attempt = dict(path=approval["path"], generation=approval["generation"], submitted_at=stamp(now))
            receipt = self.receipt(attempt, "deferred" if code == 75 else "failed", "queue", reason)
            receipt.update(resolved_at=stamp(self.now()), blockers=[reason])
            self.remember_preflight({"approval": approval, "run": run}, receipt)
            return receipt
        except PolicyError as exc:
            if exc.code == "pending_attempt":
                return self.run(deadline=deadline, observe_only=True)
            return dict(state="deferred" if exc.code in DEFERRED else "failed", stage="preflight",
                        reason=exc.code, blockers=[exc.code])
        except (OSError, ValueError, subprocess.SubprocessError):
            return dict(state="failed", stage="queue", reason="state_io", blockers=["state_io"])


def main(argv, state, *, capacity_check, panel_peer_check=None):
    parser = argparse.ArgumentParser(prog="recursos disco limpieza")
    commands = parser.add_subparsers(dest="action", required=True)
    for name, description in (
        ("propuesta", "Preparar una autorización para un directorio generado."),
        ("activar", "Autorizar el alcance, el borrado permanente y la ventana sin escritores."),
        ("desactivar", "Revocar la autorización vigente."),
        ("estado", "Leer la autorización y el último recibo."),
        ("programar", "Escribir un plist de revisión."),
        ("periodico", "Consultar un intento o pedir turno durante la ventana autorizada."),
        ("ejecutar", "Ejecutar dentro del turno FIFO."),
    ):
        command = commands.add_parser(name, help=description)
        command.add_argument("--json", action="store_true")
        if name == "propuesta":
            command.add_argument("--ruta", required=True)
            command.add_argument("--hora", required=True)
            command.add_argument("--zona", required=True)
        elif name == "activar":
            command.add_argument("--confirmacion", required=True)
        elif name == "programar":
            command.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    client = Cleanup(state, capacity_check=capacity_check, peer_check=panel_peer_check)
    quiet = args.action == "periodico" or args.action == "ejecutar" and ENV_CLEANUP_GENERATION in os.environ
    code = 0
    try:
        if args.action == "propuesta":
            result = client.propose(args.ruta, args.hora, args.zona)
        elif args.action == "activar":
            result = client.activate(args.confirmacion)
        elif args.action == "desactivar":
            result = client.disable()
        elif args.action == "estado":
            result = client.status()
        elif args.action == "programar":
            from install_disk_audit import write_plist

            write_plist(args.output, render_plist(state))
            result = dict(label=LABEL, path=str(args.output.absolute()), prepared=True)
        elif args.action == "periodico":
            result = client.scheduled()
        else:
            if os.environ.get(ENV_JOB_STATE) != str(client.state.resolve()):
                raise PolicyError("fifo_required")
            generation = os.environ.get(ENV_CLEANUP_GENERATION)
            raw_deadline = os.environ.get(ENV_CLEANUP_DEADLINE)
            deadline = float(raw_deadline) if raw_deadline is not None else None
            if ((generation is not None and not identifier(generation))
                    or (deadline is not None and not math.isfinite(deadline))):
                raise PolicyError("invalid_state")
            result = client.run(generation=generation, deadline=deadline)
        if args.action in ("periodico", "ejecutar"):
            code = 0 if result["state"] == "complete" else 75 if result["state"] in ("deferred", "no_effect") else 1
    except PolicyError as exc:
        result, code = dict(state="failed", reason=exc.code), 1
    except (OSError, ValueError, subprocess.SubprocessError, RecursionError):
        result, code = dict(state="failed", reason="state_io"), 1
    if not quiet:
        print(json.dumps(result, ensure_ascii=False, indent=None if args.json else 2, allow_nan=False))
    return code
