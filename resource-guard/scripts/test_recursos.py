"""Behavioral tests: real processes, isolated state; no real apps are cancelled."""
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
from unittest import mock
import urllib.error
import urllib.request

SCRIPT = Path(__file__).with_name("recursos.py")
spec = importlib.util.spec_from_file_location("recursos", SCRIPT)
rg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rg)

# Ignore the user's live Vitest suites only in this isolated test harness.
HARNESS = """
import importlib.util,sys
from pathlib import Path
s=importlib.util.spec_from_file_location('recursos',sys.argv[1])
m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
m.is_test=lambda row:False
sys.exit(m.run_job([sys.executable,'-c',sys.argv[2]],Path.cwd(),int(sys.argv[3])))
"""


class IdentityReadTests(unittest.TestCase):
    def test_inspection_commands_pin_locale_without_mutating_child_environment(self):
        from unittest.mock import patch
        original=os.environ.get('LC_ALL')
        with patch.object(subprocess,'check_output',return_value='value\n') as run:
            self.assertEqual(rg.command(['ps','-p','123']),'value')
        self.assertEqual(run.call_args.kwargs['env']['LC_ALL'],'C')
        self.assertEqual(os.environ.get('LC_ALL'),original)

    def test_selected_identity_does_not_inventory_all_processes(self):
        from unittest.mock import patch
        output='123 1 123 0.0 12 00:20 Sun Oct 25 19:30:53 2026 ?? S 501 /opt/bin/python worker.py'
        with patch.object(rg,'command',return_value=output) as command:
            self.assertTrue(rg.same_process(123,'dom. 25 oct 19:30:53 2026','/opt/bin/python worker.py'))
        self.assertIn('-p',command.call_args.args[0])
        self.assertNotIn('-axo',command.call_args.args[0])
        with patch.object(rg,'command',return_value=output):
            self.assertFalse(rg.same_process(123,'dom. 25 oct 19:30:54 2026'))
            self.assertFalse(rg.same_process(123,'lun. 25 oct 19:30:53 2026'))
            self.assertFalse(rg.same_process(123,'dom. 25 oct 19:30:53 2026','another command'))

    def test_legacy_job_identity_is_not_marked_abandoned_for_locale(self):
        from unittest.mock import patch
        job=dict(id='abcdef123456',owner_pid=123,owner_start='dom. 25 oct 19:30:53 2026',status='running')
        rows=[dict(pid=123,start='Sun Oct 25 19:30:53 2026')]
        with patch.object(rg,'jobs',return_value=[job]),patch.object(rg,'write_json') as write:
            rg.reap_jobs(rows)
        write.assert_not_called()


class DiagnosticTests(unittest.TestCase):
    def test_services_are_attributed_to_their_simulator_or_macos(self):
        device_id = "8AD926A5-5F39-4C80-BEBF-1EA8FF10537F"
        rows = [
            {"pid":10,"ppid":1,"cpu":0,"command":"launchd_sim /Users/test/Devices/"+device_id+"/data/var/run/launchd_bootstrap.plist"},
            {"pid":11,"ppid":10,"cpu":90,"command":"/simulator/usr/libexec/diagnosticd"},
            {"pid":20,"ppid":1,"cpu":0,"command":"/usr/libexec/diagnosticd"},
        ]
        result = rg.diagnostic_services(rows,[{"udid":device_id,"name":"iPhone 18 Pro Max","active_test":False}])
        self.assertEqual(result[0]["source"], "iPhone 18 Pro Max")
        self.assertEqual(result[0]["device_udid"], device_id)
        self.assertEqual(result[1]["source"], "macOS")
        self.assertIsNone(result[1]["device_udid"])


class QueueTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="resource-guard-test-")
        self.root = Path(self.temp.name)
        self.env = {**os.environ, "RESOURCE_GUARD_STATE": str(self.root / "state")}
        self.processes = []

    def tearDown(self):
        for p in self.processes:
            if p.poll() is None:
                p.terminate()
                try:
                    p.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    os.killpg(p.pid, signal.SIGKILL)
                    p.wait()
            if p.stdout:
                p.stdout.close()
        self.temp.cleanup()

    def start(self, code, timeout=30):
        p = subprocess.Popen([sys.executable, "-c", HARNESS, str(SCRIPT), code, str(timeout)],
                             cwd=self.root, env=self.env, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, start_new_session=True)
        self.processes.append(p)
        return p

    def jobs(self):
        return [json.loads(p.read_text()) for p in (self.root / "state/jobs").glob("*.json")]

    def wait_for(self, predicate, timeout=15):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            result = predicate()
            if result:
                return result
            time.sleep(.05)
        self.fail("No se alcanzó el estado esperado dentro del plazo.")

    def running(self):
        return next((j for j in self.jobs() if j["status"] == "running" and "child_pid" in j), None)

    def test_fifo_non_overlap_and_failure_exit_code(self):
        release=self.root / 'release-first'
        code = "import time,os,pathlib;print(os.environ['NODE_OPTIONS'],flush=True);p=pathlib.Path("+repr(str(release))+");\nwhile not p.exists(): time.sleep(.01)"
        a = self.start(code)
        first = self.wait_for(self.running)
        b = self.start("import sys;sys.exit(7)")
        self.wait_for(lambda: any(j["owner_pid"]==b.pid for j in self.jobs()))
        release.touch()
        self.assertEqual(a.wait(timeout=20), 0)
        self.assertEqual(b.wait(timeout=20), 7)
        result = sorted(self.jobs(), key=lambda j: j["created_ns"])
        self.assertEqual([j["status"] for j in result], ["passed", "failed"])
        self.assertGreaterEqual(result[1]["started"], result[0]["finished"])
        self.assertIn("--max-old-space-size=4096", Path(first["log"]).read_text())
        self.assertEqual((self.root / "state").stat().st_mode & 0o777, 0o700)

    def test_timeout_kills_descendants_and_releases_slot(self):
        p = self.start("import subprocess,sys,time;subprocess.Popen([sys.executable,'-c','import time;time.sleep(60)']);time.sleep(60)", timeout=1)
        j = self.wait_for(self.running)
        result = p.wait(timeout=15)
        self.assertEqual(result, 124, p.stdout.read() if result != 124 else "")
        time.sleep(.1)
        self.assertFalse(any(r["pgid"] == j["child_pid"] for r in rg.process_rows()), "No live descendants may remain after timeout.")
        self.assertEqual(self.start("pass").wait(timeout=15), 0)
        self.assertEqual(next(x for x in self.jobs() if x["id"] == j["id"])["status"], "timed_out")

    def test_cancel_running_and_waiting_jobs(self):
        a = self.start("import time;time.sleep(60)")
        first = self.wait_for(self.running)
        b = self.start("raise RuntimeError('must never run')")
        second = self.wait_for(lambda: next((j for j in self.jobs() if j["owner_pid"] == b.pid), None))
        for j in (second, first):
            result = subprocess.run([sys.executable, str(SCRIPT), "cancelar", j["id"]], env=self.env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(a.wait(timeout=15), 143)
        self.assertEqual(b.wait(timeout=15), 143)
        self.assertTrue(all(j["status"] == "cancelled" for j in self.jobs()))
        self.assertEqual(self.start("pass").wait(timeout=15), 0)

    def test_stale_owner_does_not_block_next_job(self):
        state = self.root / "state/jobs"
        state.mkdir(parents=True)
        (state / "aaaaaa000000.json").write_text(json.dumps({"id":"aaaaaa000000","owner_pid":99999999,"owner_start":"old","created_ns":1,"created":0,"status":"queued"}))
        self.assertEqual(self.start("pass").wait(timeout=15), 0)
        self.assertEqual(json.loads((state / "aaaaaa000000.json").read_text())["status"], "abandoned")

    def test_process_identity_rejects_unrelated_target(self):
        with self.assertRaises(ValueError):
            rg.process_action("browser", os.getpid(), "not this process")
        with self.assertRaises(ValueError):
            rg.process_action("test", os.getpid(), "not this process")
        self.assertTrue(rg.same_process(os.getpid(), next(r["start"] for r in rg.process_rows() if r["pid"] == os.getpid())))

    def test_vitest_command_uses_local_install_and_workers_per_slot(self):
        # 8-dic-2026: workers por plaza (pruebas.workers_por_plaza, 2 por omisión), ya no fijo en 1.
        entry = self.root / "node_modules/.bin/vitest"
        entry.parent.mkdir(parents=True)
        entry.write_text("// fixture")
        with mock.patch.dict(os.environ, {"PROFILAXIS_CONFIG": str(self.root / "sin-config.json")}):
            argv = rg.vitest_command(self.root, ["src/unit.test.ts", "-t", "one"])
        self.assertEqual(argv[-1:], ["--maxWorkers=2"])
        self.assertNotIn("--no-file-parallelism", argv)
        (self.root / "una.json").write_text('{"pruebas": {"workers_por_plaza": 1}}')
        with mock.patch.dict(os.environ, {"PROFILAXIS_CONFIG": str(self.root / "una.json")}):
            self.assertEqual(rg.vitest_command(self.root, ["a"])[-2:], ["--maxWorkers=1", "--no-file-parallelism"])
        self.assertEqual(argv[1:6], [str(entry), "run", "src/unit.test.ts", "-t", "one"])
        with self.assertRaises(ValueError):
            rg.vitest_command(self.root, ["--watch"])

    def test_browser_classification_does_not_count_helpers(self):
        prefix = "/Applications/Google Chrome.app/Contents/MacOS/"
        suffix = " --user-data-dir=/tmp/playwright_chromiumdev_profile-test"
        self.assertTrue(rg.is_browser({"command": prefix + "Google Chrome" + suffix}))
        self.assertFalse(rg.is_browser({"command": prefix + "Google Chrome Helper" + suffix}))

    def test_explicit_cancel_escalates_if_owned_fixture_ignores_term(self):
        import shutil
        node = shutil.which("node")
        if not node:
            self.skipTest("Node no está instalado")
        fixture = self.root / ".bin/vitest"
        fixture.parent.mkdir()
        ready = self.root / "ready"
        fixture.write_text("require('fs').writeFileSync(" + json.dumps(str(ready)) + ", 'ready');process.on('SIGTERM',()=>{});setInterval(()=>{},1000)")
        p = subprocess.Popen([node, str(fixture), "run"], start_new_session=True)
        self.processes.append(p)
        self.wait_for(ready.exists)
        row = next(r for r in rg.process_rows() if r["pid"] == p.pid)
        self.assertTrue(rg.is_test(row))
        result = rg.process_action("test", p.pid, row["start"])
        self.assertIn("agotar el cierre normal", result)
        self.assertEqual(p.wait(timeout=3), -signal.SIGKILL)

    def test_panel_rejects_unauthenticated_and_cross_origin_requests(self):
        p = subprocess.Popen([sys.executable, str(SCRIPT), "panel", "--port", "0"], env=self.env,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
        self.processes.append(p)
        data = self.wait_for(lambda: rg.read_json(self.root / "state/panel.json"))
        base, token = data["url"].split("#")
        with urllib.request.urlopen(base) as r:
            self.assertEqual(r.status, 200)
            self.assertIn("frame-ancestors 'none'", r.headers["Content-Security-Policy"])
            self.assertIn("Recursos", r.read().decode())
        for headers in ({}, {"X-Recursos-Token": token, "Origin": "https://example.com"}):
            req = urllib.request.Request(base + "api/detail?pid=1&start=invalid", headers=headers)
            with self.assertRaises(urllib.error.HTTPError) as cm:
                urllib.request.urlopen(req)
            self.assertEqual(cm.exception.code, 403)
            req = urllib.request.Request(base + "api/cpu", headers=headers)
            with self.assertRaises(urllib.error.HTTPError) as cm:
                urllib.request.urlopen(req)
            self.assertEqual(cm.exception.code, 403)
            req = urllib.request.Request(base + "api/state", headers=headers)
            with self.assertRaises(urllib.error.HTTPError) as cm:
                urllib.request.urlopen(req)
            self.assertEqual(cm.exception.code, 403)
        req = urllib.request.Request(base + "api/cpu", headers={"X-Recursos-Token": token})
        with urllib.request.urlopen(req) as response:
            cpu=json.load(response)
        self.assertEqual(set(cpu), {"cpu_percent", "cpu_breakdown"})
        self.assertIsNone(cpu["cpu_percent"])
        req = urllib.request.Request(base + "api/detail?pid=1&start=invalid", headers={"X-Recursos-Token": token})
        with self.assertRaises(urllib.error.HTTPError) as cm:
            urllib.request.urlopen(req)
        self.assertEqual(cm.exception.code, 400)
        req = urllib.request.Request(base + "api/action", data=b'{"kind":"arbitrary-shell"}', headers={"X-Recursos-Token": token, "Content-Type":"application/json"})
        with self.assertRaises(urllib.error.HTTPError) as cm:
            urllib.request.urlopen(req)
        self.assertEqual(cm.exception.code, 400)


class AttributionTests(unittest.TestCase):
    def row(self, pid=900001, ppid=1, cmd='codex', **extra):
        return dict(pid=pid, ppid=ppid, start='identity', command=cmd, cpu=20., rss_bytes=100,
                    age='00:20', age_seconds=20, state='S', tty='ttys1', uid=os.getuid(), **extra)

    def test_interval_baseline_reuse_and_live_pruning(self):
        rows=[self.row()]
        rg.measure_processes(rows, {900001: 1.}, 10.)
        self.assertEqual(rows[0]['cpu_method'], 'ps suavizado: sin línea base')
        rg.measure_processes(rows, {900001: 4.843}, 11.)
        self.assertAlmostEqual(rows[0]['cpu'],384.3)
        rows[0]['start']='reused'
        rg.measure_processes(rows, {900001: 0.}, 12.)
        self.assertIsNone(rows[0]['observed_seconds'])
        rg.measure_processes([], {}, 13.)
        self.assertEqual(rg._process_previous,{})

    def test_provider_detection_and_wrapper_deduplication(self):
        for cmd, expected in [('codex','Codex'),('node /x/@openai/codex/bin/codex.js','Codex'),('opencode','OpenCode'),('copilot','Copilot'),('gh copilot explain hello','Copilot'),('gh pr list',None),('python codex.py',None)]:
            self.assertEqual(rg.agent_provider(self.row(cmd=cmd)),expected)
        rows=[self.row(cmd='node /x/@openai/codex/bin/codex.js'),self.row(900002,900001,'/x/vendor/codex/codex')]
        self.assertEqual(len(rg.agent_roots(rows)),1)
        rows[0]['command']='codex'
        self.assertEqual(len(rg.agent_roots(rows)),2)

    def test_normalization_and_mixed_tree(self):
        row=self.row(cpu_method='intervalo libproc',observed_seconds=2.,cpu_seconds=3.)
        child=self.row(900002,900001,'node',cpu_method='ps suavizado: sin línea base',observed_seconds=None,cpu_seconds=None)
        from unittest.mock import patch
        with patch.object(rg,'cwd_for',return_value='/tmp/project'):
            result=rg.enrich(row,[row,child])
        self.assertEqual(result['cpu_method'],'mixto/respaldo: árbol vivo')
        self.assertEqual(result['own_cpu'],20.)
        self.assertAlmostEqual(rg.cpu_capacity(384.3,18)['core_equivalents'],3.843)
        self.assertAlmostEqual(rg.cpu_capacity(384.3,18)['capacity_percent'],21.35)

    def test_actions_validate_and_only_signal_selected_target(self):
        from unittest.mock import patch
        root=self.row(); child=self.row(900002,900001,'node'); nested=self.row(900003,900001,'opencode')
        for kind,target,owner in [('agent',root,{}),('agent-child',child,dict(owner_pid=root['pid'],owner_start=root['start']))]:
            with patch.object(rg,'process_rows',return_value=[root,child,nested]), patch.object(os,'kill') as kill:
                rg.action(dict(kind=kind,pid=target['pid'],start=target['start'],**owner))
                kill.assert_called_once_with(target['pid'],signal.SIGTERM)
        invalid=[dict(kind='agent-child',pid=nested['pid'],start='identity',owner_pid=root['pid'],owner_start='identity'),dict(kind='agent',pid=root['pid'],start='stale'),dict(kind='agent-child',pid=child['pid'],start='identity',owner_pid=root['pid'],owner_start='stale')]
        for payload in invalid:
            with patch.object(rg,'process_rows',return_value=[root,child,nested]),patch.object(os,'kill') as kill:
                with self.assertRaises(ValueError): rg.action(payload)
                kill.assert_not_called()

    def test_priority_never_raises_existing_nice(self):
        from unittest.mock import patch
        row=self.row()
        for nice in [0,15,19]:
            with patch.object(rg,'process_rows',return_value=[row]),patch.object(os,'getpriority',return_value=nice),patch.object(os,'setpriority') as setter:
                rg.action(dict(kind='priority',pid=row['pid'],start=row['start']))
                setter.assert_called_once_with(os.PRIO_PROCESS,row['pid'],max(nice,10))

    def test_protected_boundaries(self):
        from unittest.mock import patch
        root=self.row(); mine=self.row(os.getpid(),root['pid'],'python'); shell=self.row(900002,root['pid'],'/bin/zsh'); service=self.row(900003,root['pid'],'/usr/libexec/diagnosticd'); foreign=self.row(900004,root['pid'],'node'); foreign['uid']=os.getuid()+1
        for target in [root,mine,shell,service,foreign,self.row(1,0,'codex')]:
            rows=[root,mine,shell,service,foreign]
            if target['pid']==1: rows.append(target)
            with patch.object(rg,'process_rows',return_value=rows),patch.object(os,'kill') as kill:
                with self.assertRaises(ValueError): rg.action(dict(kind='agent-child',pid=target['pid'],start=target['start'],owner_pid=root['pid'],owner_start=root['start']))
                kill.assert_not_called()

    def test_descendants_cannot_cross_nested_agent_or_unrelated_tree(self):
        from unittest.mock import patch
        root=self.row(); nested=self.row(900002,900001,'opencode'); child=self.row(900003,900002,'node'); unrelated=self.row(900004,1,'node')
        for target in [nested,child,unrelated]:
            with patch.object(rg,'process_rows',return_value=[root,nested,child,unrelated]),patch.object(os,'kill') as kill:
                with self.assertRaises(ValueError): rg.action(dict(kind='agent-child',pid=target['pid'],start=target['start'],owner_pid=root['pid'],owner_start=root['start']))
                kill.assert_not_called()

    def test_each_protected_target_independently(self):
        from unittest.mock import patch
        root=self.row()
        cases=[self.row(900002,900001,'-zsh'),self.row(900002,900001,'-bash'),self.row(900002,900001,'/bin/zsh'),self.row(900002,900001,'/usr/libexec/diagnosticd'),self.row(900002,900001,'node')]
        cases[-1]['uid']=os.getuid()+1
        for target in cases:
            with patch.object(rg,'process_rows',return_value=[root,target]),patch.object(os,'kill') as kill:
                with self.assertRaises(ValueError): rg.action(dict(kind='agent-child',pid=target['pid'],start=target['start'],owner_pid=root['pid'],owner_start=root['start']))
                kill.assert_not_called()

    def test_detail_sanitizes_prompts_and_ports_are_on_demand(self):
        from unittest.mock import patch
        root=self.row(cmd='codex secret-prompt'); child=self.row(900002,900001,'node /secret/script.js private-prompt')
        with patch.object(rg,'process_rows',return_value=[root,child]),patch.object(rg,'cwd_for',return_value='/secret/project'),patch.object(rg,'process_cpu_seconds',return_value=None),patch.object(rg,'process_ports',return_value={900001:['*:3000'],900002:['*:4000']}) as ports:
            detail=rg.process_detail(root['pid'],root['start'])
        self.assertEqual(detail['command'],'codex')
        self.assertEqual(detail['descendants'][0]['command'],'node')
        self.assertEqual(detail['descendants'][0]['ports'],['*:4000'])
        self.assertNotIn('/secret',json.dumps(detail))
        self.assertNotIn('private-prompt',json.dumps(detail))
        ports.assert_called_once_with([900001,900002])

    def test_candidates_have_explicit_identity_and_no_selected_defaults(self):
        from unittest.mock import patch
        root=self.row(); root.update(provider='Codex',own_cpu=20.,cpu_method='intervalo libproc')
        with patch.object(rg,'external_tests',return_value=[]):
            candidates=rg.optimization_candidates([root],[root],[],[])
        self.assertEqual([c['payload']['kind'] for c in candidates],['agent','priority'])
        for candidate in candidates:
            self.assertFalse(candidate['selected'])
            self.assertEqual(candidate['payload']['start'],'identity')

    def test_workload_labels_are_fixed_and_private_arguments_not_exposed(self):
        for cmd,label in [('node /x/node_modules/vitest/vitest.mjs private','Vitest'),('node /x/node_modules/vite/bin/vite.js secret','Servidor de desarrollo'),('node /x/node_modules/typescript/bin/tsc private','TypeScript'),('-zsh','Shell'),('tail -f /private/log','Lector de logs')]:
            name=rg.workload_name(self.row(cmd=cmd))
            self.assertIn(label,name)
            self.assertNotIn('private',name)
            self.assertNotIn('secret',name)

    def test_ports_queries_only_tcp_listeners(self):
        from unittest.mock import patch
        with patch.object(rg,'command',return_value='p900001\nn*:3000') as command:
            self.assertEqual(rg.process_ports([900001]),{900001:['*:3000']})
        self.assertIn('-iTCP',command.call_args.args[0])
        self.assertIn('-sTCP:LISTEN',command.call_args.args[0])

    def test_cpu_activity_history_retains_only_live_identity(self):
        from unittest.mock import patch
        rg.measure_processes([],{},1.)
        rows=[self.row()]
        with patch.object(time,'time',return_value=100.):
            rg.measure_processes(rows,{900001:1.},10.)
        self.assertEqual(rows[0]['observed_since'],100.)
        self.assertIsNone(rows[0]['last_cpu_activity'])
        with patch.object(time,'time',return_value=101.):
            rg.measure_processes(rows,{900001:2.},11.)
        self.assertEqual(rows[0]['last_cpu_activity'],101.)
        with patch.object(time,'time',return_value=102.):
            rg.measure_processes(rows,{900001:2.},12.)
        self.assertEqual(rows[0]['last_cpu_activity'],101.)
        rows[0]['start']='reused'
        with patch.object(time,'time',return_value=103.):
            rg.measure_processes(rows,{900001:0.},13.)
        self.assertEqual(rows[0]['observed_since'],103.)
        self.assertIsNone(rows[0]['last_cpu_activity'])
        rg.measure_processes([],{},14.)
        self.assertEqual(rg._process_history,{})

    def test_real_busy_child_cumulative_cpu_matches_its_own_accounting(self):
        child=subprocess.Popen([sys.executable,'-c',"import resource,time,json; end=time.monotonic()+.8; x=0\nwhile time.monotonic()<end: x+=1\nr=resource.getrusage(resource.RUSAGE_SELF); print(json.dumps(r.ru_utime+r.ru_stime),flush=True); time.sleep(5)"],stdout=subprocess.PIPE,text=True)
        try:
            own=float(child.stdout.readline())
            measured=rg.process_cpu_seconds(child.pid)
            self.assertIsNotNone(measured)
            self.assertGreater(own,.1)
            self.assertAlmostEqual(measured,own,delta=max(.08,own*.15))
            ps_time=rg.command(['ps','-p',str(child.pid),'-o','time='])
            minutes,seconds=ps_time.split(':')
            self.assertAlmostEqual(measured,int(minutes)*60+float(seconds),delta=.1)
        finally:
            child.terminate();child.wait(timeout=3);child.stdout.close()

    def test_action_capabilities_reflect_server_protection(self):
        root=self.row(); shell=self.row(900002,900001,'-zsh'); worker=self.row(900003,900001,'node')
        self.assertFalse(rg.action_capability(shell,[root,shell,worker],root)['can_stop'])
        self.assertTrue(rg.action_capability(worker,[root,shell,worker],root)['can_stop'])
        self.assertTrue(rg.action_capability(root,[root,shell,worker])['can_stop'])

    def test_agent_cwd_lookup_is_one_bounded_batch_and_caches_missing(self):
        from unittest.mock import patch
        rows=[self.row(),self.row(900002,1,'claude')]
        rg._cwd_cache.clear()
        with patch.object(rg,'command',return_value='p900001\nn/private/project') as command:
            agents=rg.agent_sessions(rows)
        self.assertEqual(command.call_count,1)
        self.assertEqual(command.call_args.kwargs['timeout'],3)
        self.assertEqual(agents[0]['cwd'],'/private/project')
        self.assertEqual(agents[1]['cwd'],'Desconocido')
        with patch.object(rg,'command') as command:
            rg.agent_sessions(rows)
            command.assert_not_called()

    def test_active_detail_updates_activity_history_without_advancing_baseline(self):
        from unittest.mock import patch
        row=self.row()
        key=(row['pid'],row['start'])
        rg._process_previous={key:(10.,1.)}
        rg._process_history={key:{'observed_since':100.,'last_cpu_activity':None}}
        with patch.object(rg,'process_rows',return_value=[row]),patch.object(rg,'cwd_for',return_value='/tmp/project'),patch.object(rg,'process_cpu_seconds',return_value=2.),patch.object(rg,'process_ports',return_value={}),patch.object(time,'monotonic',return_value=11.),patch.object(time,'time',return_value=101.):
            detail=rg.process_detail(row['pid'],row['start'])
        self.assertEqual(detail['last_cpu_activity'],101.)
        self.assertEqual(rg._process_history[key]['last_cpu_activity'],101.)
        self.assertEqual(rg._process_previous[key],(10.,1.))


class SemanticEngineTests(unittest.TestCase):
    def setUp(self):
        from unittest.mock import patch
        self.identity=patch.object(rg,'process_executable_path',return_value='/opt/bin/clang',create=True)
        self.identity.start()
        self.addCleanup(self.identity.stop)

    def test_generic_denies_spoofed_or_unreadable_executable(self):
        from unittest.mock import patch
        row=AttributionTests().row(cmd='/opt/clang -c x')
        for path in [None,'/usr/bin/python3','/System/clang']:
            with patch.object(rg,'process_executable_path',return_value=path):
                with self.assertRaises(ValueError): rg.checked_process_target(dict(pid=row['pid'],start=row['start']),[row])

    def test_coverage_excludes_fallback_and_counts_families_once(self):
        rows=[dict(pid=i,start='s',command='/usr/bin/clang -c x',cpu=2.,cpu_method='intervalo libproc',cpu_interval_start=1.,cpu_interval_end=2.) for i in range(40)]
        rows.append(dict(pid=41,start='s',command='node arbitrary',cpu=90.,cpu_method='ps suavizado: sin línea base'))
        result=rg.process_coverage(rows,4,1.,2.)
        self.assertEqual(result['inventory_count'],41)
        self.assertEqual(result['measured_count'],40)
        self.assertEqual(result['own_cpu_sum'],80.)
        self.assertEqual(result['capacity_percent'],20.)
        self.assertFalse(result['intervals_match_host'])
        self.assertEqual(sum(f['own_cpu_sum'] or 0 for f in result['families']),80.)

    def test_pressure_checked_unknown_and_failure(self):
        from unittest.mock import patch
        for raw,level in [('1','normal'),('2','warning'),('4','critical'),('0',None),('3',None),('6',None),('8',None),('-1',None),('2147483648',None),('true',None),('',None),(True,None)]:
            with patch.object(rg,'command',return_value=raw):
                result=rg.read_memory_pressure()
            self.assertEqual(result['level'],level)
            if level is None: self.assertNotEqual(result['status'],'ok')
        with patch.object(rg,'command',side_effect=OSError('unavailable')):
            self.assertEqual(rg.read_memory_pressure()['status'],'unavailable')

    def test_generic_action_and_protection(self):
        from unittest.mock import patch
        row=dict(pid=900091,ppid=1,start='s',uid=os.getuid(),command='/opt/bin/clang -c x')
        payload=dict(kind='process',pid=row['pid'],start='s')
        with patch.object(rg,'process_rows',return_value=[row]),patch.object(os,'kill') as kill:
            rg.action(payload)
            kill.assert_called_once_with(row['pid'],signal.SIGTERM)
        for command in ['python arbitrary.py','node arbitrary.js','/Applications/Orca.app/Contents/MacOS/Orca','zsh','/System/tool/clang']:
            row['command']=command;row.pop('_tokens',None)
            with self.assertRaises(ValueError): rg.checked_process_target(payload,[row])
        with self.assertRaises(ValueError): rg.process_detail(True,'s')

    def test_detail_below_top16_only_reads_bounded_selection(self):
        from unittest.mock import patch
        factory=AttributionTests().row
        rows=[factory(900000+i,1,'/opt/clang -c x') for i in range(160)]
        target=rows[-1]
        with patch.object(rg,'process_rows',return_value=rows),patch.object(rg,'process_cpu_seconds',return_value=1.) as counter,patch.object(rg,'cwd_for',return_value='Desconocido'),patch.object(rg,'process_ports',return_value={}):
            result=rg.process_detail(target['pid'],target['start'])
        self.assertEqual(result['pid'],target['pid'])
        self.assertEqual(counter.call_count,1)
        with patch.object(rg,'process_rows',return_value=rows):
            with self.assertRaises(ValueError): rg.process_detail(target['pid'],'stale')

    def test_generic_revalidates_owner_and_never_raises_priority(self):
        from unittest.mock import patch
        factory=AttributionTests().row
        row=factory(cmd='/opt/clang -c x');foreign=dict(row,uid=os.getuid()+1)
        payload=dict(kind='process',pid=row['pid'],start=row['start'],can_stop=True)
        with patch.object(rg,'process_rows',side_effect=[[row],[foreign]]),patch.object(os,'kill') as kill:
            with self.assertRaises(ValueError): rg.action(payload)
            kill.assert_not_called()
        for nice,expected in [(0,10),(15,15)]:
            with patch.object(rg,'process_rows',return_value=[row]),patch.object(os,'getpriority',return_value=nice),patch.object(os,'setpriority') as change:
                rg.action(dict(payload,kind='process-priority'))
                change.assert_called_once_with(os.PRIO_PROCESS,row['pid'],expected)
        root=factory(900090,1,'codex');child=factory(900091,root['pid'],'/opt/clang -c x')
        with self.assertRaises(ValueError): rg.checked_process_target(dict(pid=child['pid'],start=child['start']),[root,child])

    def test_live_cpu_has_independent_short_windows_and_resets(self):
        from unittest.mock import patch
        reader=rg.CPUReader()
        ticks=[(1,2,3,4),(11,12,33,14),(21,22,43,24),None,(31,32,53,34),(31,32,53,34),(41,42,63,44)]
        with patch.object(rg,'cpu_ticks',side_effect=ticks),patch.object(time,'time',side_effect=[100,102,130,132,134,136,138]),patch.object(rg,'command',side_effect=AssertionError('heavy command')):
            self.assertIsNone(reader.read()['cpu_percent'])
            value=reader.read()
            self.assertEqual(value['cpu_percent'],50.)
            self.assertEqual(value['cpu_breakdown']['duration_seconds'],2.)
            for _ in range(5): self.assertIsNone(reader.read()['cpu_percent'])

    def test_system_cpu_rejects_long_gap_and_nonpositive_window(self):
        from unittest.mock import patch
        memory={k:None for k in ['total_bytes','occupied_including_cache_bytes','compressed_bytes','swap_bytes']}
        with patch.object(rg,'memory_metrics',return_value=memory),patch.object(rg,'read_memory_pressure',return_value={}),patch.object(rg,'hardware_metrics',return_value={}),patch.object(rg,'cpu_ticks',return_value=(20,20,20,20)),patch.object(time,'time',return_value=100.):
            for baseline in [(1.,(1,1,1,1)),(100.,(1,1,1,1)),(101.,(1,1,1,1))]:
                rg._cpu_previous=baseline
                self.assertIsNone(rg.system_metrics()['cpu_percent'])
        reader=rg.CPUReader()
        with patch.object(rg,'cpu_ticks',side_effect=OSError('counter failed')):
            self.assertEqual(reader.read()['cpu_breakdown']['status'],'error')
            self.assertIsNone(reader.previous)

    def test_live_cpu_clients_share_minimum_window_without_advancing_baseline(self):
        from unittest.mock import patch
        reader=rg.CPUReader()
        with patch.object(rg,'cpu_ticks',side_effect=[(1,2,3,4),(11,12,33,14),(21,22,43,24)]) as counters,patch.object(time,'time',side_effect=[100.,100.1,102.,102.1,104.]):
            first=reader.read()
            self.assertIsNone(first['cpu_percent'])
            self.assertEqual(reader.read(),first)
            second=reader.read()
            self.assertEqual(second['cpu_breakdown']['duration_seconds'],2.)
            self.assertEqual(reader.read(),second)
            third=reader.read()
            self.assertEqual(third['cpu_breakdown']['duration_seconds'],2.)
            self.assertEqual(counters.call_count,3)

    def test_live_cpu_simultaneous_clients_sample_once(self):
        from concurrent.futures import ThreadPoolExecutor
        from unittest.mock import patch
        reader=rg.CPUReader()
        with patch.object(rg,'cpu_ticks',return_value=(1,2,3,4)) as counters,patch.object(time,'time',return_value=100.):
            with ThreadPoolExecutor(max_workers=4) as clients:
                values=list(clients.map(lambda _: reader.read(),range(8)))
            self.assertEqual(counters.call_count,1)
            self.assertTrue(all(v==values[0] for v in values))
            self.assertIsNone(values[0]['cpu_percent'])
            self.assertEqual(reader.previous[0],100.)

    def test_live_cpu_wrap_and_counter_reset(self):
        from unittest.mock import patch
        reader=rg.CPUReader()
        with patch.object(rg,'cpu_ticks',side_effect=[(2**32-2,0,0,0),(2,2,2,0),(1,1,1,0)]),patch.object(time,'time',side_effect=[100,102,104]):
            reader.read()
            self.assertEqual(reader.read()['cpu_percent'],75.)
            self.assertIsNone(reader.read()['cpu_percent'])

    def test_cpu_breakdown_shared_delta_and_failure_reset(self):
        from unittest.mock import patch
        rg._cpu_previous=None
        with patch.object(rg,'memory_metrics',return_value={k:None for k in ['total_bytes','occupied_including_cache_bytes','compressed_bytes','swap_bytes']}),patch.object(rg,'read_memory_pressure',return_value={}),patch.object(rg,'hardware_metrics',return_value={}),patch.object(rg,'cpu_ticks',side_effect=[(1,2,3,4),(11,12,33,14),None,(21,22,43,24)]),patch.object(time,'time',side_effect=range(100,200)):
            self.assertIsNone(rg.system_metrics()['cpu_percent'])
            value=rg.system_metrics()
            b=value['cpu_breakdown']
            self.assertAlmostEqual(sum(b[k] for k in ['user_percent','system_percent','idle_percent']),100.)
            self.assertEqual(value['cpu_percent'],50.)
            self.assertEqual(rg.system_metrics()['cpu_breakdown']['status'],'error')
            self.assertIsNone(rg.system_metrics()['cpu_percent'])

    def test_generic_control_hosts_and_nested_targets_are_protected(self):
        from unittest.mock import patch
        factory=AttributionTests().row
        for name in ['cmux','Orca','orca','launchd','Terminal','iTerm2','-zsh']:
            row=factory(cmd='/opt/'+name)
            with patch.object(rg,'process_executable_path',return_value='/opt/'+name):
                self.assertFalse(rg.process_capability(row,[row])['can_stop'])
        for command,path in [('node /opt/vite/bin/vite.js','/opt/node'),('node arbitrary.js','/opt/node'),('node arbitrary.js /vitest','/opt/node'),('bun /opt/tsc','/opt/bun')]:
            row=factory(cmd=command)
            with patch.object(rg,'process_executable_path',return_value=path):
                self.assertEqual(rg.process_capability(row,[row])['can_stop'],'arbitrary' not in command)

    def test_process_observations_emit_exact_status_and_intervals(self):
        row=AttributionTests().row(cmd='/opt/clang')
        rg._process_previous={}
        rg.measure_processes([row],{row['pid']:1.},now=10.)
        self.assertEqual(row['cpu_status'],'fallback')
        self.assertIsNone(row['interval_start'])
        rg.measure_processes([row],{row['pid']:2.},now=11.)
        self.assertEqual(row['cpu_status'],'measured')
        self.assertAlmostEqual(row['interval_end']-row['interval_start'],1.)
        self.assertIsNone(row['cpu_reason'])
        self.assertIsNotNone(row['measured_at'])

    def test_actual_browser_virtualization_and_compiler_families(self):
        cases=[('/opt/chrome-headless-shell --type=renderer','browser'),('/System/Library/com.apple.Virtualization.VirtualMachine','virtualization'),('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome Helper (Renderer) --type=renderer','browser'),('node /opt/typescript/bin/tsc','compiler')]
        for command,family in cases:
            self.assertEqual(rg.process_family(dict(command=command)),family)

    def test_snapshot_returns_all_allowlisted_records(self):
        from unittest.mock import patch
        factory=AttributionTests().row
        rows=[factory(900000+i,1,'/opt/clang -c private-source') for i in range(40)]
        rg._process_previous={}
        with patch.object(rg,'process_rows',return_value=rows),patch.object(rg,'process_cpu_seconds',return_value=1.),patch.object(rg,'cache_working_directories'),patch.object(rg,'queue_guard',return_value=__import__('contextlib').nullcontext()),patch.object(rg,'reap_jobs'),patch.object(rg,'jobs',return_value=[]),patch.object(rg,'system_metrics',return_value={}),patch.object(rg,'simulators',return_value=[]),patch.object(rg,'agent_sessions',return_value=[]),patch.object(rg,'browser_sessions',return_value=[]),patch.object(rg,'external_tests',return_value=[]),patch.object(rg,'optimization_candidates',return_value=[]):
            result=rg.snapshot()
        self.assertEqual(len(result['processes']),40)
        self.assertEqual(result['process_coverage']['returned_count'],40)
        for row in result['processes']:
            self.assertNotIn('command',row)
            self.assertNotIn('_tokens',row)
            self.assertEqual(row['name'],'clang')

    def test_memory_16k_invalid_categories_and_optional_swap(self):
        from unittest.mock import patch
        counters={'Pages free':10,'Pages active':30,'Pages inactive':20,'Pages speculative':5,'Pages wired down':10,'Pages occupied by compressor':5,'Pages purgeable':3,'File-backed pages':12}
        def read(args,**kw):
            if args[0]=='vm_stat': return 'Mach Virtual Memory Statistics: (page size of 16384 bytes)\n'+'\n'.join(f'{k}: {v}.' for k,v in counters.items())
            if args[-1]=='hw.memsize': return str(100*16384)
            raise OSError('swap source missing')
        with patch.object(rg,'command',side_effect=read): result=rg.memory_metrics()
        self.assertEqual(result['status'],'ok')
        self.assertEqual(result['app_bytes'],40*16384)
        self.assertIsNone(result['swap_bytes'])
        for value in [-1,100000]:
            counters['Pages active']=value
            with patch.object(rg,'command',side_effect=read): result=rg.memory_metrics()
            self.assertEqual(result['status'],'error')
            self.assertIsNone(result['app_bytes'])
        with patch.object(rg,'command',side_effect=subprocess.CalledProcessError(1,['sysctl'])):
            self.assertEqual(rg.read_memory_pressure()['status'],'error')

    def test_host_counter_wrap_is_unsigned_and_zero_delta_unavailable(self):
        from unittest.mock import patch
        memory={k:None for k in ['total_bytes','occupied_including_cache_bytes','compressed_bytes','swap_bytes']}
        rg._cpu_previous=(99.,(2**32-2,0,0,0))
        with patch.object(rg,'memory_metrics',return_value=memory),patch.object(rg,'read_memory_pressure',return_value={}),patch.object(rg,'hardware_metrics',return_value={}),patch.object(rg,'cpu_ticks',return_value=(2,2,2,0)),patch.object(time,'time',return_value=100.):
            result=rg.system_metrics()['cpu_breakdown']
            self.assertEqual(result['status'],'ok')
            self.assertEqual(result['user_percent'],50.)
            rg._cpu_previous=(99.,(2,2,2,0))
            self.assertIsNone(rg.system_metrics()['cpu_percent'])

    def test_memory_partition_and_missing_counter(self):
        from unittest.mock import patch
        vm='Mach Virtual Memory Statistics: (page size of 4096 bytes)\n'+ '\n'.join(f'{k}: {v}.' for k,v in {'Pages free':10,'Pages active':30,'Pages inactive':20,'Pages speculative':5,'Pages wired down':10,'Pages occupied by compressor':5,'Pages purgeable':3,'File-backed pages':12}.items())
        def read(args,**kw):
            return vm if args[0]=='vm_stat' else ('409600' if args[-1]=='hw.memsize' else 'total = 1G used = 0.5G free = 0.5G')
        with patch.object(rg,'command',side_effect=read): result=rg.memory_metrics()
        self.assertEqual(result['app_bytes'],40*4096)
        self.assertEqual(result['used_bytes'],55*4096)
        self.assertEqual(result['swap_bytes'],512*1024**2)
        vm=vm.replace('Pages active: 30.','')
        with patch.object(rg,'command',side_effect=read): result=rg.memory_metrics()
        self.assertNotEqual(result['status'],'ok')
        self.assertIsNone(result['app_bytes'])

if __name__ == "__main__":
    unittest.main()
