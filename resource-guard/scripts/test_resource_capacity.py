"""Targeted tests for cooperative capacity admission and CLI behavior."""
import importlib.util
import contextlib
import fcntl
import io
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
MODULE = HERE / "resource_capacity.py"


class CapacityTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue(MODULE.is_file(), "resource_capacity module is not implemented")
        spec = importlib.util.spec_from_file_location("resource_capacity", MODULE)
        self.capacity = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.capacity)

    def metrics(self, *, cpu=20, load=1, pressure=1, free=20 * 1024**3,
                now=1000, age=1, interval=2):
        return (
            {"measured_at": now-age, "cores": 8, "load": [load, load, load],
             "cpu_breakdown": {"status":"ok", "measured_at":now-age,
                               "interval_start":now-age-interval,
                               "interval_end":now-age, "duration_seconds":interval,
                               "user_percent":cpu, "system_percent":0},
             "memory_pressure":{"status":"ok", "measured_at":now-age,
                                "raw_value":pressure,
                                "level":{1:"normal",2:"warning",4:"critical"}.get(pressure)}},
            {"status":"ok", "measured_at":now-age, "total_bytes":100*1024**3,
             "free_bytes":free}, now)

    def test_fresh_capacity_is_allow(self):
        system, disk, now = self.metrics()
        result = self.capacity.assess(system, disk, now)
        self.assertEqual((result["version"], result["decision"], result["can_start"]), (1,"allow",True))
        self.assertEqual(result["measured_at"],999)
        self.assertEqual(result["metrics"]["cpu_measured_at"],999)
        system,disk,now=self.metrics(free=10*1024**3)
        self.assertEqual(self.capacity.assess(system,disk,now)["decision"],"allow")

    def test_warning_pressure_alone_allows(self):
        # 20-nov-2026: «warning» con 40-46 % libre frenaba todo con la Mac casi ociosa; solo frena «critical».
        system, disk, now = self.metrics(pressure=2)
        self.assertEqual(self.capacity.assess(system, disk, now)["decision"], "allow")

    def test_thresholds_defer_and_denial_dominates_unknown(self):
        for kwargs in ({"cpu":85}, {"load":8}, {"pressure":4},
                       {"free":5*1024**3}):
            with self.subTest(kwargs=kwargs):
                system, disk, now = self.metrics(**kwargs)
                result = self.capacity.assess(system, disk, now)
                self.assertEqual(result["decision"], "defer")
                self.assertFalse(result["can_start"])
        system, disk, now = self.metrics(cpu=90)
        system["memory_pressure"]["status"] = "error"
        self.assertEqual(self.capacity.assess(system,disk,now)["decision"], "defer")

    def test_invalid_stale_and_nonfinite_inputs_fail_closed(self):
        for bad in (None, True, math.nan, math.inf, -1, 101):
            with self.subTest(cpu=bad):
                system,disk,now=self.metrics()
                system["cpu_breakdown"]["user_percent"] = bad
                self.assertEqual(self.capacity.assess(system,disk,now)["decision"], "unknown")
        system,disk,now=self.metrics(age=25)
        self.assertEqual(self.capacity.assess(system,disk,now)["decision"], "unknown")
        system,disk,now=self.metrics(age=24)
        self.assertEqual(self.capacity.assess(system,disk,now)["decision"], "unknown")
        system,disk,now=self.metrics(load=8)
        system["measured_at"]=now-24
        self.assertEqual(self.capacity.assess(system,disk,now)["decision"],"unknown")
        system,disk,now=self.metrics()
        system["cores"]=8.0
        self.assertEqual(self.capacity.assess(system,disk,now)["decision"],"unknown")

    def test_disk_failure_is_unknown(self):
        system,disk,now=self.metrics()
        disk["status"]="error"
        self.assertEqual(self.capacity.assess(system,disk,now)["decision"], "unknown")
        with mock.patch.object(self.capacity.shutil, "disk_usage", side_effect=OSError("denied")):
            self.assertEqual(self.capacity.disk_metrics("/tmp")["status"], "error")


class CLIAndQueueTests(unittest.TestCase):
    def setUp(self):
        spec=importlib.util.spec_from_file_location("recursos_capacity_test",HERE/"recursos.py")
        self.rg=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.rg)
        self.temp=tempfile.TemporaryDirectory(prefix="resource-capacity-test-")
        self.state=Path(self.temp.name)/"state"
        self.old_state=self.rg.STATE
        self.rg.STATE=self.state

    def tearDown(self):
        self.rg.STATE=self.old_state
        self.temp.cleanup()

    def test_capacity_cli_does_not_take_snapshot_or_inventory(self):
        result={"version":1,"decision":"unknown","can_start":False,"reasons":["sin lectura"]}
        output=io.StringIO()
        with mock.patch.object(self.rg,"capacity_assessment",return_value=result), \
             mock.patch.object(self.rg,"snapshot",side_effect=AssertionError("snapshot called")), \
             mock.patch.object(self.rg,"process_rows",side_effect=AssertionError("inventory called")), \
             contextlib.redirect_stdout(output):
            code=self.rg.main(["capacidad","--json"])
        self.assertEqual(code,69)
        self.assertIn('"decision":"unknown"',output.getvalue())
        self.assertFalse(self.state.exists())

    def test_executor_usage_errors_exit_two_before_creating_state(self):
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as caught:
                self.rg.main(["ejecutar","--timeout","nan","--espera-max","0","--hilos","1",
                              "--cwd",str(Path(self.temp.name)),"--",sys.executable,"-c","pass"])
        self.assertEqual(caught.exception.code,2)
        self.assertFalse(self.state.exists())

    def test_identity_inspection_passes_exact_start_and_rejects_changed_identity(self):
        with mock.patch.object(self.rg,"process_detail",return_value={"pid":42,"start":"first"}) as detail:
            self.assertEqual(self.rg.main(["inspeccionar","42","--start","first","--json"]),0)
        detail.assert_called_once_with(42,"first")
        with mock.patch.object(self.rg,"process_detail",side_effect=ValueError("El proceso cambió.")):
            with self.assertRaises(ValueError): self.rg.main(["inspeccionar","42","--start","other"])

    def test_defer_or_unknown_never_spawns_and_persists_exit_75(self):
        for decision in ("defer","unknown"):
            with self.subTest(decision=decision):
                self.state=Path(self.temp.name)/decision
                self.rg.STATE=self.state
                assessment={"decision":decision,"can_start":False,"reasons":["no iniciar"]}
                with mock.patch.object(self.rg,"process_rows",return_value=[]), \
                     mock.patch.object(self.rg,"process_row",return_value={"pid":os.getpid(),"start":"test-owner","command":"python"}), \
                     mock.patch.object(self.rg,"capacity_assessment",return_value=assessment), \
                     mock.patch.object(self.rg.subprocess,"Popen",side_effect=AssertionError("child spawned")), \
                     contextlib.redirect_stdout(io.StringIO()):
                    code=self.rg.run_job([sys.executable,"-c","pass"],Path.cwd(),timeout=3,
                                         require_capacity=True,wait_max=0,threads=1)
                self.assertEqual(code,75)
                job=next(self.state.joinpath("jobs").glob("*.json"))
                self.assertEqual(json.loads(job.read_text())["status"],"deferred")

    def test_existing_runner_lock_prevents_second_capacity_attempt(self):
        # Single heavy slot: holding runner.lock (plaza 0) leaves nothing free (N slots: test_resource_plazas.py).
        cfg=self.state.parent/"limites-una-plaza.json";cfg.write_text('{"pruebas": {"plazas": 1}}')
        patcher=mock.patch.dict(os.environ,{"PROFILAXIS_CONFIG":str(cfg)});patcher.start();self.addCleanup(patcher.stop)
        self.rg.initialize()
        lock=(self.state/"runner.lock").open("a")
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        try:
            with mock.patch.object(self.rg,"process_rows",return_value=[]), \
                 mock.patch.object(self.rg,"process_row",return_value={"pid":os.getpid(),"start":"test-owner","command":"python"}), \
                 mock.patch.object(self.rg,"capacity_assessment",side_effect=AssertionError("read before lock")), \
                 mock.patch.object(self.rg.subprocess,"Popen",side_effect=AssertionError("child spawned")), \
                 contextlib.redirect_stdout(io.StringIO()):
                code=self.rg.run_job([sys.executable,"-c","pass"],Path.cwd(),timeout=3,
                                     require_capacity=True,wait_max=0,threads=1)
            self.assertEqual(code,75)
        finally:
            fcntl.flock(lock,fcntl.LOCK_UN)
            lock.close()

    def test_allowed_fixture_runs_through_shared_job_runner_without_heap_override(self):
        self.rg.STATE=Path(self.temp.name)/"allowed"
        assessment={"decision":"allow","can_start":True,"reasons":[]}
        def process_row(pid,**kwargs): return {"pid":pid,"start":"fixture-start","command":"fixture","pgid":pid}
        with mock.patch.dict(os.environ,{"NODE_OPTIONS":"--trace-warnings"}), \
             mock.patch.object(self.rg,"process_rows",return_value=[]), \
             mock.patch.object(self.rg,"process_row",side_effect=process_row), \
             mock.patch.object(self.rg,"capacity_assessment",return_value=assessment), \
             contextlib.redirect_stdout(io.StringIO()):
            code=self.rg.run_job([sys.executable,"-c","import os;print(os.environ['NODE_OPTIONS'])"],
                                 Path.cwd(),timeout=5,require_capacity=True,wait_max=0,threads=1)
        self.assertEqual(code,0)
        import json
        job=json.loads(next(self.rg.STATE.joinpath("jobs").glob("*.json")).read_text())
        self.assertEqual(job["status"],"passed")
        self.assertIn("--trace-warnings",Path(job["log"]).read_text())
        self.assertNotIn("--max-old-space-size",Path(job["log"]).read_text())

    def test_nested_runner_is_rejected(self):
        marker=str(self.state.resolve())
        with mock.patch.dict(os.environ,{"RESOURCE_GUARD_ACTIVE_JOB_STATE":marker}):
            with self.assertRaisesRegex(ValueError,"No se permite anidar"):
                self.rg.run_job([sys.executable,"-c","pass"],Path.cwd(),require_capacity=True,
                                wait_max=0,threads=1)

    def test_metadata_guard_timeout_is_bounded(self):
        self.rg.initialize()
        lock=(self.state/"queue.lock").open("a")
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        started=time.monotonic()
        try:
            with self.assertRaises(TimeoutError):
                with self.rg.queue_guard(timeout=.05): pass
            self.assertLess(time.monotonic()-started,.5)
        finally:
            fcntl.flock(lock,fcntl.LOCK_UN)
            lock.close()

    def test_invalid_executor_deadlines_are_rejected_before_state_creation(self):
        with self.assertRaises(ValueError):
            self.rg.run_job([sys.executable,"-c","pass"],Path.cwd(),timeout=float("nan"),
                            require_capacity=True,wait_max=0,threads=1)
        self.assertFalse(self.state.exists())

    def test_cleanup_refuses_unrelated_member_sharing_group_number(self):
        class Child:
            pid=321
            def poll(self): return 0
            def wait(self,timeout=None): return 0
        leader={"pid":321,"ppid":1,"pgid":321,"start":"launch","command":"fixture","state":"S"}
        unrelated={"pid":654,"ppid":1,"pgid":321,"start":"other","command":"unknown","state":"S"}
        with mock.patch.object(self.rg,"process_row",return_value=leader), \
             mock.patch.object(self.rg,"process_rows",return_value=[leader,unrelated]), \
             mock.patch.object(self.rg.os,"getsid",side_effect=lambda pid:321 if pid==321 else 999), \
             mock.patch.object(self.rg,"same_process",return_value=True), \
             mock.patch.object(self.rg.os,"kill") as kill:
            error=self.rg.stop_group(Child(),grace=.01,expected={"pid":321,"start":"launch","pgid":321,"session_id":321})
        self.assertIsNotNone(error)
        self.assertEqual([call.args[0] for call in kill.call_args_list],[321])

    def test_cleanup_accepts_reaped_fast_child_when_inventory_is_empty(self):
        class Child:
            pid=321
            def poll(self): return 7
            def wait(self,timeout=None): return 7
        with mock.patch.object(self.rg,"process_rows",return_value=[]), \
             mock.patch.object(self.rg.os,"kill") as kill:
            error=self.rg.stop_group(Child(),grace=.01,expected=None)
        self.assertIsNone(error)
        kill.assert_not_called()

    def test_cleanup_refuses_recycled_launch_identity_after_child_exit(self):
        class Child:
            pid=321
            def poll(self): return 7
            def wait(self,timeout=None): return 7
        replacement={"pid":321,"ppid":1,"pgid":321,"start":"replacement-start",
                     "command":"replacement","state":"S"}
        ticks=iter(i/10 for i in range(100))
        with mock.patch.object(self.rg,"process_row",return_value=replacement), \
             mock.patch.object(self.rg,"process_rows",return_value=[replacement]), \
             mock.patch.object(self.rg.os,"getsid",return_value=321), \
             mock.patch.object(self.rg,"same_process",return_value=True), \
             mock.patch.object(self.rg.time,"monotonic",side_effect=lambda:next(ticks)), \
             mock.patch.object(self.rg.time,"sleep"), \
             mock.patch.object(self.rg.os,"kill") as kill:
            error=self.rg.stop_group(
                Child(),grace=0,
                expected={"pid":321,"start":"original-start","pgid":321,"session_id":321})
        self.assertIsNotNone(error)
        kill.assert_not_called()

    def _launched_child(self):
        class Child:
            pid=321
            def poll(self): return 0
            def wait(self,timeout=None): return 0
        return Child(),{"pid":321,"ppid":1,"pgid":321,"start":"launch","command":"fixture","state":"S"}

    def test_cleanup_retries_slow_process_inventory_and_passes_once_verified(self):
        child,leader=self._launched_child()
        slow=subprocess.TimeoutExpired(["ps","-axo"],.5)
        timeouts=[]
        def rows(timeout):
            timeouts.append(timeout)
            if len(timeouts)<3: raise slow
            return []
        ticks=iter(i/100 for i in range(10000))
        with mock.patch.object(self.rg,"process_row",return_value=leader), \
             mock.patch.object(self.rg,"process_rows",side_effect=rows), \
             mock.patch.object(self.rg.os,"getsid",return_value=321), \
             mock.patch.object(self.rg.time,"monotonic",side_effect=lambda:next(ticks)), \
             mock.patch.object(self.rg.time,"sleep"), \
             mock.patch.object(self.rg.os,"kill"):
            error=self.rg.stop_group(child,grace=5,expected={"pid":321,"start":"launch","pgid":321,"session_id":321})
        self.assertIsNone(error)
        self.assertGreater(max(timeouts),.5)

    def test_cleanup_still_reports_when_inventory_never_answers(self):
        child,leader=self._launched_child()
        ticks=iter(i/10 for i in range(10000))
        with mock.patch.object(self.rg,"process_row",return_value=leader), \
             mock.patch.object(self.rg,"process_rows",side_effect=subprocess.TimeoutExpired(["ps"],5)), \
             mock.patch.object(self.rg.os,"getsid",return_value=321), \
             mock.patch.object(self.rg.time,"monotonic",side_effect=lambda:next(ticks)), \
             mock.patch.object(self.rg.time,"sleep"), \
             mock.patch.object(self.rg.os,"kill"):
            error=self.rg.stop_group(child,grace=1,expected={"pid":321,"start":"launch","pgid":321,"session_id":321})
        self.assertIn("No se pudo",error)

    def test_cleanup_still_reports_surviving_members(self):
        child,leader=self._launched_child()
        ticks=iter(i/10 for i in range(10000))
        with mock.patch.object(self.rg,"process_row",return_value=leader), \
             mock.patch.object(self.rg,"process_rows",return_value=[leader]), \
             mock.patch.object(self.rg.os,"getsid",return_value=321), \
             mock.patch.object(self.rg,"same_process",return_value=True), \
             mock.patch.object(self.rg.time,"monotonic",side_effect=lambda:next(ticks)), \
             mock.patch.object(self.rg.time,"sleep"), \
             mock.patch.object(self.rg.os,"kill"):
            error=self.rg.stop_group(child,grace=1,expected={"pid":321,"start":"launch","pgid":321,"session_id":321})
        self.assertEqual(error,"Quedaron procesos propios tras SIGKILL.")

    def test_cleanup_without_launch_identity_fails_if_process_inventory_fails(self):
        class Child:
            pid=321
            def poll(self): return 7
            def wait(self,timeout=None): return 7
        with mock.patch.object(self.rg,"process_rows",side_effect=OSError("ps unavailable")), \
             mock.patch.object(self.rg.os,"kill") as kill:
            error=self.rg.stop_group(Child(),grace=.01,expected=None)
        self.assertIsNotNone(error)
        kill.assert_not_called()

    def test_launch_identity_can_read_zombie_metadata_without_changing_inventory_defaults(self):
        row="321 1 321 0 1 00:00 Mon Nov 17 10:00:00 2026 ?? Z 501 python\n"
        self.assertEqual(self.rg.parse_process_rows(row),[])
        parsed=self.rg.parse_process_rows(row,include_zombies=True)
        self.assertEqual(len(parsed),1)
        self.assertEqual((parsed[0]["pid"],parsed[0]["state"]),(321,"Z"))

    def test_timeout_terminates_child_created_during_term(self):
        self.rg.STATE=Path(self.temp.name)/"term-child"
        assessment={"decision":"allow","can_start":True,"reasons":[]}
        code_text=("import os,signal,subprocess,sys,time; "
                   "def_term=''; "
                   "exec(\"def term(*_):\\n subprocess.Popen([sys.executable,'-c','import time;time.sleep(60)'])\\n os._exit(0)\"); "
                   "signal.signal(signal.SIGTERM,term); time.sleep(60)")
        with mock.patch.object(self.rg,"capacity_assessment",return_value=assessment), \
             mock.patch.object(self.rg,"is_test",return_value=False), \
             contextlib.redirect_stdout(io.StringIO()):
            code=self.rg.run_job([sys.executable,"-c",code_text],Path.cwd(),timeout=.3,
                                 require_capacity=True,wait_max=0,threads=1)
        self.assertEqual(code,124)
        job=json.loads(next(self.rg.STATE.joinpath("jobs").glob("*.json")).read_text())
        self.assertEqual(job["status"],"timed_out")
        rows=self.rg.process_rows(timeout=10)
        self.assertFalse(any(row["pgid"]==job["child_pid"] for row in rows))

if __name__ == "__main__":
    unittest.main()
