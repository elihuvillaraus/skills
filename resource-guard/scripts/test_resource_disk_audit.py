"""Passive disk audit acceptance tests, using only owned state and children."""
import contextlib
import fcntl
import importlib
import io
import json
import math
import os
from pathlib import Path
import plistlib
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

import recursos

HERE = Path(__file__).resolve().parent
GIB = 1024**3
TEST_FIXTURE = HERE.parent / "docs/tasks/disk-maintenance-20261117/evidence/tmutil-status-active.plist"


class EntryPointTests(unittest.TestCase):
    def test_disk_cli_exists(self):
        result = subprocess.run([sys.executable, "-B", str(HERE / "recursos.py"), "disco", "--help"],
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("auditar", result.stdout)


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.audit = importlib.import_module("resource_disk_audit")
        self.install = importlib.import_module("install_disk_audit")
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.state = self.root / "state"
        self.history = self.state / "maintenance/audit.json"

    def disk(self, used=80, available=150, measured_at=10.25):
        return dict(status="ok", measured_at=measured_at, path=self.audit.VOLUME,
                    total_bytes=1000*GIB, used_bytes=used*10*GIB, free_bytes=available*GIB)

    def sensor(self, reading):
        return mock.patch.object(self.audit.resource_capacity, "disk_metrics", return_value=reading)

    def test_bytes_distinguish_apfs_free_and_available_and_exact_thresholds(self):
        for available, expected in ((160, "normal"), (151, "normal"), (150, "warning"),
                                    (109, "warning"), (100, "critical"), (99, "critical")):
            with self.subTest(available=available):
                with self.sensor(self.disk(available=available)) as read:
                    volume = self.audit.volume_sample()
                read.assert_called_once_with("/System/Volumes/Data")
                self.assertEqual(volume["reported_used_bytes"], 800*GIB)
                self.assertEqual(volume["available_bytes"], available*GIB)
                self.assertEqual(volume["used_percent"], (1000-available)/10)
                self.assertEqual(volume["severity"], expected)
                self.assertEqual(volume["measured_at"], 10.25)

    def test_available_threshold_applies_independently_of_percent(self):
        for available, severity in ((99*GIB, "critical"), (100*GIB, "normal")):
            reading = {**self.disk(), "total_bytes": 500*GIB,
                       "used_bytes": 400*GIB, "free_bytes": available}
            with self.subTest(available=available), self.sensor(reading):
                volume = self.audit.volume_sample()
                self.assertEqual(volume["severity"], severity)
                self.assertLess(volume["used_percent"], 85)

    def test_invalid_sensor_data_is_unknown(self):
        for fields in ({"status": "error"}, {"total_bytes": 0}, {"free_bytes": math.nan},
                       {"free_bytes": True}, {"used_bytes": -1}, {"measured_at": math.inf},
                       {"used_bytes": 1001*GIB}, {"free_bytes": 1001*GIB}):
            with self.subTest(fields=fields), self.sensor({**self.disk(), **fields}):
                self.assertEqual(self.audit.volume_sample()["severity"], "unknown")
        with mock.patch.object(self.audit.resource_capacity, "disk_metrics", side_effect=PermissionError):
            self.assertEqual(self.audit.volume_sample()["severity"], "unknown")

    def test_docker_reads_only_owned_regular_file_through_real_ancestors(self):
        parent = self.root / "data"
        parent.mkdir()
        disk = parent / "Docker.raw"
        with disk.open("wb") as handle:
            handle.truncate(8*1024**2)
        reading = self.audit.docker_sample(disk)
        self.assertEqual(reading["apparent_bytes"], 8*1024**2)
        self.assertEqual(reading["allocated_bytes"], disk.stat().st_blocks*512)
        link = self.root / "link"
        link.symlink_to(parent, target_is_directory=True)
        bad = parent / "bad"
        bad.symlink_to(disk)
        fifo = parent / "fifo"
        os.mkfifo(fifo)
        for invalid in (link / "Docker.raw", bad, fifo, parent, parent / "missing"):
            with self.subTest(invalid=invalid):
                self.assertEqual(self.audit.docker_sample(invalid)["status"], "unknown")
        with mock.patch.object(self.audit.os, "getuid", return_value=os.getuid()+1):
            self.assertEqual(self.audit.docker_sample(disk)["status"], "unknown")

    def test_backup_uses_tmutil_arguments_and_real_xml_and_exact_running_types(self):
        with mock.patch.object(self.audit, "read_command", return_value=TEST_FIXTURE.read_bytes()) as run:
            self.assertEqual(self.audit.backup_sample()["status"], "active")
        self.assertEqual(run.call_args.args[0], ("/usr/bin/tmutil", "status", "--plist"))
        for value, expected in ((True, "active"), (1, "active"), (False, "inactive"),
                                (0, "inactive"), (1.0, "unknown"), ("1", "unknown"),
                                (2, "unknown"), ([1], "unknown")):
            with self.subTest(value=value):
                with mock.patch.object(self.audit, "read_command", return_value=plistlib.dumps({"Running": value})):
                    self.assertEqual(self.audit.backup_sample()["status"], expected)
        for invalid in (b"", b"bad XML", plistlib.dumps({}), plistlib.dumps([])):
            with mock.patch.object(self.audit, "read_command", return_value=invalid):
                self.assertEqual(self.audit.backup_sample()["status"], "unknown")

    def test_real_owned_children_enforce_timeout_and_streaming_limit(self):
        for code, timeout, reason in (
            ("import time; time.sleep(30)", 0.25, "timeout"),
            ("import os; os.write(1, b'x' * 131072)", 2, "output_limit"),
            ("raise SystemExit(5)", 2, "unavailable"),
        ):
            with self.subTest(reason=reason):
                started = time.monotonic()
                with mock.patch.object(self.audit.subprocess, "Popen", wraps=subprocess.Popen) as launch:
                    backup = self.audit.backup_sample((sys.executable, "-B", "-c", code), timeout)
                self.assertEqual(backup["status"], "unknown")
                self.assertEqual(backup["reason"], reason)
                self.assertEqual(launch.call_count, 1)
                self.assertLess(time.monotonic()-started, 2)

    def record(self, reading=None):
        with self.sensor(self.disk() if reading is None else reading), \
             mock.patch.object(self.audit, "read_command", return_value=plistlib.dumps({"Running": False})), \
             mock.patch.object(self.audit, "docker_path", return_value=self.root / "missing"):
            return self.audit.record(self.state)

    def test_malformed_plist_date_from_real_child_preserves_last_good_backup(self):
        last_good = self.record()["last_good"]["backup"]
        xml = b'<plist version="1.0"><dict><key>Running</key><date>bad</date></dict></plist>'
        command = (sys.executable, "-B", "-c", f"import os; os.write(1, {xml!r})")
        sample_backup = self.audit.backup_sample
        with self.sensor(self.disk()), \
             mock.patch.object(self.audit, "docker_path", return_value=self.root / "missing"), \
             mock.patch.object(self.audit, "backup_sample", side_effect=lambda timeout: sample_backup(command, timeout)), \
             contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(self.audit.main(["auditar", "--json"], self.state), 0)
        backup = json.loads(output.getvalue())["sample"]["backup"]
        self.assertEqual((backup["status"], backup["reason"]), ("unknown", "invalid_plist"))
        history = json.loads(self.history.read_bytes())
        self.assertEqual(history["history"][-1]["backup"], backup)
        self.assertEqual(history["last_good"]["backup"], last_good)

    def test_persistence_retains_original_dates_bounds_history_and_is_private(self):
        first = self.record()
        original = first["last_good"]["volume"]
        self.assertEqual(original["measured_at"], 10.25)
        first["history"] *= 120
        self.history.write_text(json.dumps(first))
        for index in range(2):
            last = self.record({"status": "error", "measured_at": 20+index})
        self.assertEqual(last["last_good"]["volume"], original)
        self.assertEqual(last["history"][-1]["volume"]["severity"], "unknown")
        self.assertEqual(len(last["history"]), 120)
        self.assertEqual([r["volume"]["measured_at"] for r in last["history"][-2:]], [20, 21])
        self.assertEqual(json.loads(self.history.read_bytes()), last)
        self.assertEqual(self.history.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.history.parent.stat().st_mode & 0o777, 0o700)

    def test_periodic_cli_is_quiet_and_only_calls_the_passive_sensors(self):
        for args in (["estado", "--json"], ["auditar", "--json"], ["auditar", "--periodico", "--json"]):
            with self.subTest(args=args), self.sensor(self.disk()) as disk, \
                 mock.patch.object(self.audit, "docker_path", return_value=self.root / "missing"), \
                 mock.patch.object(self.audit, "read_command", return_value=plistlib.dumps({"Running": False})) as child, \
                 mock.patch.object(subprocess, "Popen", side_effect=AssertionError("unexpected child")), \
                 mock.patch.object(recursos, "STATE", self.state), \
                 contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(recursos.main(["disco", *args]), 0)
                self.assertEqual(disk.call_count, 1)
                self.assertEqual(child.call_count, int(args[0] == "auditar"))
                if "--periodico" in args:
                    self.assertEqual(output.getvalue(), "")
                else:
                    self.assertTrue(json.loads(output.getvalue()))
                if args[0] == "estado":
                    self.assertFalse(self.state.exists())

    def test_distinct_process_cannot_wait_or_change_locked_state(self):
        self.record()
        before = self.history.read_bytes()
        with (self.history.parent / "audit.lock").open("rb") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            result = subprocess.run([sys.executable, "-B", str(HERE / "recursos.py"), "disco",
                                     "auditar", "--periodico"],
                                    env={**os.environ, "RESOURCE_GUARD_STATE": str(self.state)},
                                    capture_output=True, timeout=4)
        self.assertEqual(result.returncode, 75, result.stderr)
        self.assertEqual(self.history.read_bytes(), before)

    def test_unsafe_or_corrupt_state_is_never_replaced(self):
        self.record()
        original = self.history.read_bytes()
        for contents, mode in ((b'{', 0o600), (b'{"history":[]}', 0o600), (b"x"*(1024**2+1), 0o600),
                               (original, 0o644)):
            with self.subTest(mode=mode, size=len(contents)):
                self.history.write_bytes(contents)
                self.history.chmod(mode)
                with self.assertRaises((ValueError, OSError)):
                    self.record()
                self.assertEqual(self.history.read_bytes(), contents)
        target = self.root / "unrelated"
        target.write_bytes(b"keep")
        self.history.unlink()
        self.history.symlink_to(target)
        with self.assertRaises(OSError):
            self.record()
        self.assertTrue(self.history.is_symlink())
        self.assertEqual(target.read_bytes(), b"keep")

    def test_existing_state_with_unexpected_uid_is_unchanged(self):
        self.record()
        previous = self.history.read_bytes()
        real_fstat = os.fstat

        def foreign_history(fd):
            info = real_fstat(fd)
            if info.st_ino == self.history.stat().st_ino:
                fields = list(info)
                fields[4] = os.getuid()+1
                return os.stat_result(fields)
            return info

        with mock.patch.object(self.audit.os, "fstat", side_effect=foreign_history):
            with self.assertRaises(PermissionError):
                self.record()
        self.assertEqual(self.history.read_bytes(), previous)

    def test_periodic_reports_one_bounded_system_diagnostic_on_persistence_error(self):
        with mock.patch.object(self.audit, "record", side_effect=OSError("x"*4096)), \
             mock.patch.object(self.audit.syslog, "openlog") as openlog, \
             mock.patch.object(self.audit.syslog, "syslog") as log, \
             contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(self.audit.main(["auditar", "--periodico"], self.state), 1)
        self.assertEqual(output.getvalue(), "")
        openlog.assert_called_once_with("agency.marketinc.disk-audit")
        self.assertEqual(log.call_count, 1)
        self.assertLess(len(log.call_args.args[1]), 300)

    def test_fsync_error_is_visible(self):
        self.record()
        before = self.history.read_bytes()
        with mock.patch.object(self.audit.os, "fsync", side_effect=OSError("fixture fsync failure")):
            with self.assertRaisesRegex(OSError, "fixture fsync failure"):
                self.record()
        self.assertEqual(self.history.read_bytes(), before)

    def test_expired_periodic_deadline_does_not_start_sensors(self):
        with mock.patch.object(self.audit, "volume_sample", side_effect=AssertionError("unexpected sensor")):
            with self.assertRaises(TimeoutError):
                self.audit.record(self.state, deadline=time.monotonic()-1)

    def test_plist_is_private_atomic_and_passive(self):
        data = self.install.render_plist(self.state)
        plist = plistlib.loads(data)
        self.assertEqual(plist["Label"], "agency.marketinc.disk-audit")
        self.assertEqual(plist["StartInterval"], 21600)
        self.assertEqual(plist["Nice"], 15)
        self.assertIs(plist["LowPriorityIO"], True)
        self.assertIs(plist["RunAtLoad"], True)
        self.assertTrue(Path(plist["ProgramArguments"][0]).is_absolute())
        self.assertEqual(plist["ProgramArguments"][1:],
                         ["-B", str(HERE / "recursos.py"), "disco", "auditar", "--periodico"])
        self.assertEqual(plist["EnvironmentVariables"]["RESOURCE_GUARD_STATE"], str(self.state))
        self.assertEqual(plist["EnvironmentVariables"]["PYTHONDONTWRITEBYTECODE"], "1")
        path = self.root / "test.plist"
        self.assertTrue(self.install.write_plist(path, data))
        info = path.stat()
        self.assertEqual(info.st_mode & 0o777, 0o600)
        self.assertFalse(self.install.write_plist(path, data))
        self.assertEqual(path.stat().st_ino, info.st_ino)
        with self.assertRaises(FileExistsError):
            self.install.write_plist(path, b"different")
        path.chmod(0o644)
        with self.assertRaises(OSError):
            self.install.write_plist(path, data)
        self.assertEqual(path.read_bytes(), data)

    def test_output_race_preserves_winning_file(self):
        path = self.root / "race.plist"
        data = self.install.render_plist(self.state)
        real_link = os.link

        def competing_link(*args, **kwargs):
            path.write_bytes(b"another owner of this name")
            path.chmod(0o600)
            return real_link(*args, **kwargs)

        with mock.patch.object(self.install.os, "link", side_effect=competing_link):
            with self.assertRaises(FileExistsError):
                self.install.write_plist(path, data)
        self.assertEqual(path.read_bytes(), b"another owner of this name")
        self.assertEqual(list(self.root.iterdir()), [path])

    def test_identical_output_won_by_another_publisher_is_reused(self):
        path = self.root / "race.plist"
        data = self.install.render_plist(self.state)
        real_link = os.link

        def competing_link(*args, **kwargs):
            path.write_bytes(data)
            path.chmod(0o600)
            return real_link(*args, **kwargs)

        with mock.patch.object(self.install.os, "link", side_effect=competing_link):
            self.assertFalse(self.install.write_plist(path, data))
        self.assertEqual(path.read_bytes(), data)
        self.assertEqual(list(self.root.iterdir()), [path])

    def test_installer_does_not_follow_plist_symlinks(self):
        target = self.root / "other.plist"
        data = self.install.render_plist(self.state)
        target.write_bytes(data)
        target.chmod(0o600)
        path = self.root / "audit.plist"
        path.symlink_to(target)
        with self.assertRaises(FileExistsError):
            self.install.write_plist(path, data)
        self.assertTrue(path.is_symlink())
        self.assertEqual(target.read_bytes(), data)

    def test_install_rejects_canonical_plist_swapped_during_enable(self):
        path = self.root / "disk-audit.plist"
        replacement = self.root / "other.plist"
        foreign = plistlib.dumps({"Label": "independent.fixture.unrelated"})
        replacement.write_bytes(foreign)
        replacement.chmod(0o600)
        data = self.install.render_plist(self.state)
        self.install.write_plist(path, data)

        def launchctl(action, *args):
            if action == "print":
                return 1
            if action == "enable":
                replacement.replace(path)
            if action == "bootstrap":
                label = plistlib.loads(Path(args[-1]).read_bytes())["Label"]
                self.fail(f"bootstrap ran after replacement with Label={label}")
            return 0

        with mock.patch.object(self.install, "launchctl", side_effect=launchctl):
            with self.assertRaises(OSError):
                self.install.install_job(path, data)
        self.assertEqual(path.read_bytes(), foreign)
        self.assertCountEqual(self.root.iterdir(), [path, self.state])

    def test_install_preserves_unrelated_files_when_staging_is_replaced(self):
        path = self.root / "disk-audit.plist"
        data = self.install.render_plist(self.state)
        moved = self.root / "moved-stage"
        stages = []

        def launchctl(action, *args):
            if action == "print":
                return 1
            if action == "enable":
                stages.extend(self.root.glob("disk-audit-*/"))
                stages.extend((self.state / "maintenance").glob("disk-audit-*/"))
                self.assertEqual(len(stages), 1)
                stage = stages[0]
                stage.rename(moved)
                stage.mkdir(mode=0o700)
                (stage / "unrelated-fixture.txt").write_bytes(b"keep unrelated fixture")
            return 0

        with mock.patch.object(tempfile, "gettempdir", return_value=str(self.root)), \
             mock.patch.object(self.install, "launchctl", side_effect=launchctl) as launch:
            with self.assertRaisesRegex(OSError, "directorio .* cambió durante la instalación"):
                self.install.install_job(path, data)
        self.assertEqual([call.args[0] for call in launch.call_args_list], ["print", "enable"])
        self.assertEqual(path.read_bytes(), data)
        self.assertEqual((moved / f"{self.install.LABEL}.plist").read_bytes(), data)
        self.assertEqual((stages[0] / "unrelated-fixture.txt").read_bytes(), b"keep unrelated fixture")

    def test_install_rejects_conflict_and_launches_only_the_new_job(self):
        path = self.root / "disk-audit.plist"
        data = self.install.render_plist(self.state)
        path.write_bytes(b"someone else's plist")
        path.chmod(0o600)
        with mock.patch.object(self.install, "launchctl") as launch:
            with self.assertRaises(FileExistsError):
                self.install.install_job(path, data)
        launch.assert_not_called()
        path.unlink()
        domain = f"gui/{os.getuid()}"

        def launchctl(action, *args):
            if action == "bootstrap":
                staged = Path(args[-1])
                self.assertNotEqual(staged, path)
                self.assertNotEqual(staged.stat().st_ino, path.stat().st_ino)
                self.assertEqual(staged.read_bytes(), data)
                self.assertEqual(staged.stat().st_mode & 0o777, 0o600)
                self.assertEqual(staged.stat().st_uid, os.getuid())
                self.assertEqual(staged.parent.stat().st_mode & 0o777, 0o700)
                self.assertEqual(staged.parent.stat().st_uid, os.getuid())
            return int(action == "print")

        with mock.patch.object(self.install, "launchctl", side_effect=launchctl) as launch:
            self.install.install_job(path, data)
        staged = Path(launch.call_args.args[-1])
        self.assertEqual(launch.call_args_list, [
            mock.call("print", f"{domain}/agency.marketinc.disk-audit"),
            mock.call("enable", f"{domain}/agency.marketinc.disk-audit"),
            mock.call("bootstrap", domain, str(staged)),
        ])
        self.assertEqual(staged.parent.parent, self.state / "maintenance")
        self.assertEqual(list(staged.parent.iterdir()), [staged])
        self.assertEqual(staged.read_bytes(), data)
        self.assertEqual(path.read_bytes(), data)
        with mock.patch.object(self.install, "launchctl", return_value=0) as launch:
            self.install.install_job(path, data)
        launch.assert_called_once_with("print", f"{domain}/agency.marketinc.disk-audit")
        self.assertEqual(list((self.state / "maintenance").iterdir()), [staged.parent])


if __name__ == "__main__":
    unittest.main()
