"""Observation gaps and cancellation must not create fictitious live work."""
import ctypes
import fcntl
import importlib.util
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

SCRIPT = Path(__file__).with_name("recursos.py")
spec = importlib.util.spec_from_file_location("recursos_temporal", SCRIPT)
rg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rg)


class CoreObservationTests(unittest.TestCase):
    def setUp(self):
        previous = rg._core_previous
        self.addCleanup(setattr, rg, "_core_previous", previous)
        rg._core_previous = None
        self.ticks = (100, 0, 100, 0)
        self.buffers = []
        self.lib = Mock()
        self.lib.mach_host_self.return_value = 1
        self.lib.mach_task_self.return_value = 1
        self.lib.host_processor_info.side_effect = self.counters

    def counters(self, host, flavor, count, pointer, size):
        array = (ctypes.c_uint32 * 4)(*self.ticks)
        self.buffers.append(array)
        count._obj.value = 1
        size._obj.value = 4
        ctypes.cast(pointer, ctypes.POINTER(ctypes.POINTER(ctypes.c_uint32)))[0] = ctypes.cast(array, ctypes.POINTER(ctypes.c_uint32))
        return 0

    def observe(self, at, ticks):
        self.ticks = ticks
        with patch.object(rg.ctypes, "CDLL", return_value=self.lib), \
                patch.object(rg.time, "time", return_value=at), \
                patch.object(rg, "command", return_value="0"), \
                patch.object(rg.subprocess, "check_output", side_effect=OSError("GPU absent")):
            return rg.hardware_metrics()

    def test_first_window_and_long_gap_require_new_baseline(self):
        first = self.observe(100, (100, 0, 100, 0))
        self.assertEqual(first["per_core"], [])
        self.assertNotEqual(first["per_core_measurement"]["status"], "ok")
        active = self.observe(102, (200, 0, 100, 0))
        self.assertEqual(active["per_core"], [100])
        self.assertEqual(active["per_core_measurement"]["interval_start"], 100)
        self.assertEqual(active["per_core_measurement"]["duration_seconds"], 2)
        gap = self.observe(140, (4000, 0, 600, 0))
        self.assertEqual(gap["per_core"], [])
        self.assertNotEqual(gap["per_core_measurement"]["status"], "ok")
        resumed = self.observe(142, (4010, 0, 610, 0))
        self.assertEqual(resumed["per_core"], [50])
        self.assertEqual(resumed["per_core_measurement"]["measured_at"], 142)
        self.assertEqual(resumed["per_core_measurement"]["interval_start"], 140)

    def test_counter_reset_and_clock_regression_are_not_zero_usage(self):
        self.observe(100, (100, 0, 100, 0))
        reset = self.observe(102, (1, 0, 1, 0))
        self.assertEqual(reset["per_core"], [])
        self.assertNotEqual(reset["per_core_measurement"]["status"], "ok")
        clock = self.observe(101, (2, 0, 2, 0))
        self.assertEqual(clock["per_core"], [])
        self.assertNotEqual(clock["per_core_measurement"]["status"], "ok")


class AdmissionCancellationTests(unittest.TestCase):
    def test_signal_during_sensor_read_never_launches_child_and_releases_slot(self):
        harness = """
import importlib.util, sys, time
from pathlib import Path
spec=importlib.util.spec_from_file_location('admission_fixture',sys.argv[1])
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
root=Path(sys.argv[2]);m.is_test=lambda row:False
def capacity():
    (root/'reading').touch();time.sleep(.7)
    return {'decision':'allow','can_start':True,'reasons':[]}
m.capacity_assessment=capacity
sys.exit(m.run_job([sys.executable,'-c',"from pathlib import Path;Path("+repr(str(root/'spawned'))+").touch()"],root,timeout=2,heap_mb=None,require_capacity=True,wait_max=8,threads=1))
"""
        with tempfile.TemporaryDirectory(prefix="recursos-admission-cancel-") as directory:
            root = Path(directory)
            env = {**os.environ, "RESOURCE_GUARD_STATE": str(root / "state"), "PYTHONDONTWRITEBYTECODE": "1"}
            child = subprocess.Popen([sys.executable, "-B", "-c", harness, str(SCRIPT), str(root)], env=env,
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
            try:
                deadline = time.monotonic() + 6
                while not (root / "reading").exists():
                    if child.poll() is not None or time.monotonic() >= deadline:
                        self.fail("Own admission fixture did not reach the sensor read")
                    time.sleep(.02)
                child.send_signal(signal.SIGTERM)
                output, _ = child.communicate(timeout=6)
                self.assertEqual(child.returncode, 143, output)
                self.assertFalse((root / "spawned").exists(), output)
                records = list((root / "state/jobs").glob("*.json"))
                self.assertEqual(len(records), 1)
                job = json.loads(records[0].read_text())
                self.assertEqual(job["status"], "cancelled")
                self.assertNotIn("child_pid", job)
                with (root / "state/runner.lock").open("a") as slot:
                    fcntl.flock(slot, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    fcntl.flock(slot, fcntl.LOCK_UN)
            finally:
                if child.poll() is None:
                    child.terminate()
                    try:
                        child.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        child.kill()
                        child.wait(timeout=2)
                if child.stdout:
                    child.stdout.close()


if __name__ == "__main__":
    unittest.main()
