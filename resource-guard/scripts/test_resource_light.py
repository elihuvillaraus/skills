"""Carril ligero: exclusivo por defecto (runner.lock), un solo ligero adicional (light.lock)."""
import contextlib, importlib.util, io, os, subprocess, sys, tempfile, time, unittest
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parent / "recursos.py"
HARNESS = """
import importlib.util, sys
from pathlib import Path
s=importlib.util.spec_from_file_location('rg',sys.argv[1])
m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
root=Path(sys.argv[2]);tag,lane,decision,secs,wait=sys.argv[3:8]
import os
m.is_test=(lambda row:'#marktest' in row['command'] and 'importlib' not in row['command']) if os.environ.get('MARK') else (lambda row:False)
m.capacity_assessment=lambda:{'decision':decision,'can_start':decision=='allow','reasons':['sin capacidad']}
gc="import subprocess;subprocess.Popen(['sleep','4'],start_new_session=True,close_fds=False);" if tag=='gc' else ""
code=("#marktest\\n" if os.environ.get('MARK') else "")+gc+"from pathlib import Path;import time;r=Path("+repr(str(root))+");(r/'%s.start').write_text(str(time.time()));time.sleep(%s);(r/'%s.end').write_text(str(time.time()))"%(tag,secs,tag)
sys.exit(m.run_job([sys.executable,'-c',code],root,timeout=20,require_capacity=True,wait_max=float(wait),threads=1,light=lane=='light'))
"""


def load():
    s = importlib.util.spec_from_file_location("rg_l", SCRIPT)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
    return m


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="rg-light-")
        self.root = Path(self.tmp.name)
        # Lane semantics with a single heavy slot (8-dic-2026: N slots are covered by test_resource_plazas.py).
        (self.root / "limites.json").write_text('{"pruebas": {"plazas": 1}}')
        self.env = dict(os.environ, RESOURCE_GUARD_STATE=str(self.root / "state"), PROFILAXIS_CONFIG=str(self.root / "limites.json"))
        self.env.pop("RESOURCE_GUARD_ACTIVE_JOB_STATE", None)
        self.procs = []

    def tearDown(self):
        for p in self.procs:
            if p.poll() is None: p.kill()
            p.wait()
        self.tmp.cleanup()

    def start(self, tag, lane="excl", decision="allow", secs=1, wait=30):
        p = subprocess.Popen([sys.executable, "-c", HARNESS, str(SCRIPT), str(self.root), tag, lane, decision, str(secs), str(wait)],
                             cwd=self.root, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.procs.append(p); return p

    def t(self, tag, ext):
        return float((self.root / f"{tag}.{ext}").read_text())

    def wait_for(self, f, timeout=20):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if f(): return
            time.sleep(.05)
        self.fail("timeout")

    def started(self, tag): return (self.root / f"{tag}.start").exists()

    def overlap(self, a, b):
        return self.t(a, "start") < self.t(b, "end") and self.t(b, "start") < self.t(a, "end")


class LaneTests(Base):
    def test_two_exclusive_never_overlap(self):
        a = self.start("a"); self.wait_for(lambda: self.started("a")); b = self.start("b")
        self.assertEqual((a.wait(30), b.wait(30)), (0, 0))
        self.assertFalse(self.overlap("a", "b"))

    def test_old_runner_lock_holder_blocks_new_exclusive(self):
        (self.root / "state").mkdir(mode=0o700, exist_ok=True)
        old = subprocess.Popen([sys.executable, "-c", "import fcntl,sys,time;f=open(sys.argv[1],'a');fcntl.flock(f,fcntl.LOCK_EX);print('ok',flush=True);time.sleep(3)",
                                str(self.root / "state/runner.lock")], stdout=subprocess.PIPE, text=True)
        self.procs.append(old); old.stdout.readline(); t0 = time.time()
        a = self.start("a"); self.assertEqual(a.wait(30), 0)
        self.assertGreaterEqual(self.t("a", "start"), t0 + 2.5)

    def test_light_and_exclusive_overlap(self):
        a = self.start("a", secs=2); self.wait_for(lambda: self.started("a"))
        b = self.start("b", lane="light", secs=2)
        self.assertEqual((a.wait(30), b.wait(30)), (0, 0))
        self.assertTrue(self.overlap("a", "b"))

    def test_exclusive_does_not_ignore_light_test_processes(self):
        self.env["MARK"] = "1"
        b = self.start("b", lane="light", secs=2); self.wait_for(lambda: self.started("b"))
        a = self.start("a", secs=1)
        self.assertEqual((a.wait(30), b.wait(30)), (0, 0))
        self.assertGreaterEqual(self.t("a", "start"), self.t("b", "end"))

    def test_two_light_never_overlap(self):
        a = self.start("a", lane="light"); self.wait_for(lambda: self.started("a")); b = self.start("b", lane="light")
        self.assertEqual((a.wait(30), b.wait(30)), (0, 0))
        self.assertFalse(self.overlap("a", "b"))

    def test_light_deferred_by_capacity(self):
        p = self.start("a", lane="light", decision="defer", wait=2)
        self.assertEqual(p.wait(30), 75)
        self.assertFalse(self.started("a"))

    def test_finished_task_releases_lock_even_with_live_descendant(self):
        # Igual que el instalado: una tarea terminada libera su turno (si no, quedaría tomado sin poder cancelarse).
        a = self.start("gc", secs=0)
        self.assertEqual(a.wait(30), 0)
        b = self.start("b", secs=0)
        self.assertEqual(b.wait(30), 0)
        self.assertTrue(self.started("b"))


class ClassifyTests(unittest.TestCase):
    def test_whitelist(self):
        m = load()
        for c in (["tsc", "--noEmit"], ["npx", "tsc", "--noEmit", "-p", "x"], ["pnpm", "exec", "tsc", "--noEmit"],
                  ["bunx", "tsc", "--noEmit"], ["yarn", "exec", "tsc", "--noEmit"]):
            with self.subTest(c=c): self.assertTrue(m.is_light_command(c))

    def test_default_exclusive(self):
        m = load()
        for c in (["bash", "-c", "curl $URL"], ["curl", "http://x"], ["tsc"], ["vitest"], ["vitest", "run"], ["vitest", "run", "-c=x"], ["vitest", "run", "src/a.test.ts"],
                  ["pnpm", "exec", "vitest", "run"], ["vitest", "run", "--config", "x.ts"],
                  ["vitest", "run", "--config=x.ts"], ["vitest", "run", "-c", "x.ts"], ["vitest", "run", "a.db.test.ts"],
                  ["vitest", "run", "e2e/a.ts"], ["vitest", "run", "claro-flows"], ["bash", "-c", "tsc --noEmit"],
                  ["bash", "gate-local.sh"], ["psql", "-p", "15461"]):
            with self.subTest(c=c): self.assertFalse(m.is_light_command(c))


class CliTests(unittest.TestCase):
    def run_cli(self, *argv):
        m = load(); err = io.StringIO()
        with tempfile.TemporaryDirectory() as d, mock.patch.object(m, "run_job", return_value=0) as run, contextlib.redirect_stderr(err):
            m.main(["ejecutar", "--hilos", "1", "--cwd", d, *argv])
        return run.call_args, err.getvalue()

    def test_espera_max_clamped(self):
        call, err = self.run_cli("--espera-max", "7200", "--", "true")
        self.assertEqual(call.kwargs["wait_max"], 3600); self.assertIn("3600", err)

    def test_light_flag_and_default(self):
        self.assertTrue(self.run_cli("--ligero", "--", "bash", "x")[0].kwargs["light"])
        self.assertFalse(self.run_cli("--", "bash", "-c", "curl $URL")[0].kwargs["light"])
        self.assertTrue(self.run_cli("--", "tsc", "--noEmit")[0].kwargs["light"])


if __name__ == "__main__":
    unittest.main()
