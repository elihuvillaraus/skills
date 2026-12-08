"""Candado 8-dic-2026: la cola pesada admite N plazas (pruebas.plazas en limites.json), no una sola.

Motivo: con una sola plaza para toda la Mac (18 núcleos, 48 GB), 7 hilos esperaron entre 20 y 50 min.
"""
import importlib.util, json, os, subprocess, sys, tempfile, time, unittest
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parent / "recursos.py"
HARNESS = """
import importlib.util, os, sys
from pathlib import Path
s=importlib.util.spec_from_file_location('rg',sys.argv[1])
m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
root=Path(sys.argv[2]);tag,decision,secs,wait,mode=sys.argv[3:8]
exclusive=mode=='excl'
m.is_test=lambda row:False
m.capacity_assessment=lambda:{'decision':decision,'can_start':decision=='allow','reasons':['sin capacidad']}
code="from pathlib import Path;import time;r=Path("+repr(str(root))+");(r/'%s.start').write_text(str(time.time()));time.sleep(%s);(r/'%s.end').write_text(str(time.time()))"%(tag,secs,tag)
argv=[sys.executable,'-c',code]
if mode=='safe':
    sys.exit(m.run_job(argv,root,timeout=20))
sys.exit(m.run_job(argv,root,timeout=20,require_capacity=True,wait_max=float(wait),threads=1,exclusive=exclusive))
"""


def load():
    s = importlib.util.spec_from_file_location("rg_plazas", SCRIPT)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
    return m


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="rg-plazas-")
        self.root = Path(self.tmp.name)
        self.cfg = self.root / "limites.json"
        self.env = dict(os.environ, RESOURCE_GUARD_STATE=str(self.root / "state"), PROFILAXIS_CONFIG=str(self.cfg))
        self.env.pop("RESOURCE_GUARD_ACTIVE_JOB_STATE", None)
        patcher = mock.patch.dict(os.environ, {"RESOURCE_GUARD_STATE": self.env["RESOURCE_GUARD_STATE"], "PROFILAXIS_CONFIG": str(self.cfg)})
        patcher.start(); self.addCleanup(patcher.stop)
        self.procs = []

    def tearDown(self):
        for p in self.procs:
            if p.poll() is None: p.kill()
            p.wait()
        self.tmp.cleanup()

    def plazas(self, n, workers=2):
        self.cfg.write_text(json.dumps({"pruebas": {"plazas": n, "workers_por_plaza": workers}}))

    def start(self, tag, decision="allow", secs=3, wait=30, mode="ejecutar"):
        p = subprocess.Popen([sys.executable, "-c", HARNESS, str(SCRIPT), str(self.root), tag, decision, str(secs), str(wait), mode],
                             cwd=self.root, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.procs.append(p); return p

    def t(self, tag, ext): return float((self.root / f"{tag}.{ext}").read_text())
    def started(self, tag): return (self.root / f"{tag}.start").exists()
    def overlap(self, a, b): return self.t(a, "start") < self.t(b, "end") and self.t(b, "start") < self.t(a, "end")


class PlazasTests(Base):
    def test_three_slots_run_three_jobs_at_once(self):
        self.plazas(3)
        ps = [self.start(x) for x in "abc"]
        self.assertEqual([p.wait(60) for p in ps], [0, 0, 0], [p.stdout.read() for p in ps])
        for a, b in (("a", "b"), ("a", "c"), ("b", "c")):
            with self.subTest(pair=a + b): self.assertTrue(self.overlap(a, b))

    def test_one_slot_runs_one_at_a_time(self):
        self.plazas(1)
        ps = [self.start(x, secs=1) for x in "abc"]
        self.assertEqual([p.wait(60) for p in ps], [0, 0, 0])
        for a, b in (("a", "b"), ("a", "c"), ("b", "c")):
            with self.subTest(pair=a + b): self.assertFalse(self.overlap(a, b))

    def test_test_safe_path_also_uses_slots(self):
        self.plazas(3)
        ps = [self.start(x, mode="safe") for x in "abc"]
        self.assertEqual([p.wait(60) for p in ps], [0, 0, 0])
        self.assertTrue(self.overlap("a", "b") and self.overlap("b", "c") and self.overlap("a", "c"))

    def test_capacity_defer_admits_none(self):
        self.plazas(3)
        ps = [self.start(x, decision="defer", wait=2) for x in "abc"]
        self.assertEqual([p.wait(60) for p in ps], [75, 75, 75])
        self.assertFalse(any(self.started(x) for x in "abc"))

    def test_capacity_defer_holds_test_safe_too(self):
        self.plazas(3)
        p = self.start("a", decision="defer", mode="safe")
        time.sleep(4)
        self.assertIsNone(p.poll()); self.assertFalse(self.started("a"))

    def test_fourth_job_waits_for_a_free_slot(self):
        self.plazas(3)
        ps = [self.start(x) for x in "abc"]
        end = time.monotonic() + 20
        while not all(self.started(x) for x in "abc") and time.monotonic() < end: time.sleep(.05)
        d = self.start("d", secs=0)
        self.assertEqual([p.wait(60) for p in ps + [d]], [0, 0, 0, 0])
        self.assertGreaterEqual(self.t("d", "start"), min(self.t(x, "end") for x in "abc"))


class ExclusiveTests(Base):
    """La limpieza de disco (ejecutar --exclusivo) sigue corriendo sola aunque haya varias plazas."""
    def wait_started(self, tags):
        end = time.monotonic() + 20
        while not all(self.started(x) for x in tags) and time.monotonic() < end: time.sleep(.05)

    def test_exclusive_with_zero_wait_defers_while_any_slot_runs(self):
        self.plazas(3)
        a = self.start("a", secs=4); self.wait_started("a")
        x = self.start("x", wait=0, mode="excl", secs=0)
        self.assertEqual(x.wait(30), 75); self.assertFalse(self.started("x"))
        self.assertEqual(a.wait(30), 0)

    def test_exclusive_never_overlaps_and_blocks_later_jobs(self):
        self.plazas(3)
        a = self.start("a", secs=2); self.wait_started("a")
        x = self.start("x", mode="excl", secs=2); time.sleep(.5)
        b = self.start("b", secs=1)
        self.assertEqual([p.wait(60) for p in (a, x, b)], [0, 0, 0])
        self.assertFalse(self.overlap("a", "x")); self.assertFalse(self.overlap("x", "b"))


class SettingsTests(Base):
    def test_defaults_and_clamping(self):
        self.assertEqual(load().queue_settings()["plazas"], 4)
        self.plazas(99, workers=0)
        s = load().queue_settings()
        self.assertEqual((s["plazas"], s["workers"]), (16, 1))

    def test_vitest_workers_from_config(self):
        self.plazas(4, workers=3)
        (self.root / "node_modules/vitest").mkdir(parents=True)
        (self.root / "node_modules/vitest/vitest.mjs").write_text("")
        argv = load().vitest_command(self.root, ["a.test.ts"])
        m = load()
        self.assertIn("--maxWorkers=3", argv); self.assertNotIn("--no-file-parallelism", argv)
        with self.assertRaises(ValueError): m.vitest_command(self.root, ["--watch"])

    def test_slot_status_reports_holder(self):
        self.plazas(3)
        p = self.start("a", secs=4)
        end = time.monotonic() + 20
        while not self.started("a") and time.monotonic() < end: time.sleep(.05)
        m = load(); status = m.slot_status(m.jobs())
        self.assertEqual(len(status), 3)
        busy = [s for s in status if s["ocupada"]]
        self.assertEqual(len(busy), 1); self.assertEqual(busy[0]["plaza"], 0); self.assertIsNotNone(busy[0]["job"])
        self.assertEqual(p.wait(30), 0)


if __name__ == "__main__":
    unittest.main()
