import json
import os
import socket
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request
import urllib.error

SCRIPT=Path(__file__).with_name('recursos.py')

class StorageHTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.root=Path(cls.tmp.name).resolve();(cls.root/'scope').mkdir();(cls.root/'scope/package.json').write_text('{}');(cls.root/'scope/.next').mkdir();(cls.root/'scope/.next/fixture').write_text('HTTP isolated fixture')
        code='''import sys,time
from pathlib import Path
sys.path.insert(0,sys.argv[1]);import recursos as r;import resource_storage as s
original=s.StorageService
class Service(original):
 def __init__(self,*args,**kwargs):super().__init__({'fixture':Path(sys.argv[2])/'scope'},Path(sys.argv[2])/'storage',lambda:dict(enumeration='complete',scope='all-current-effective-uid-processes',effective_uid=__import__('os').geteuid(),processes=[],collector_children=[],reasons=[]),None)
 def _walk(self,*args,**kwargs):
  deadline=time.monotonic()+3
  while not (Path(sys.argv[2])/'release').exists() and time.monotonic()<deadline:time.sleep(.01)
  return super()._walk(*args,**kwargs)
s.StorageService=Service
r.serve_panel(0)
'''
        cls.process=subprocess.Popen([sys.executable,'-B','-c',code,str(SCRIPT.parent),str(cls.root)],env={**os.environ,'RESOURCE_GUARD_STATE':str(cls.root/'state')},stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        deadline=time.monotonic()+5
        while not (cls.root/'state/panel.json').exists() and time.monotonic()<deadline:
            if cls.process.poll() is not None:raise AssertionError(cls.process.stderr.read())
            time.sleep(.01)
        data=json.loads((cls.root/'state/panel.json').read_text());cls.base,cls.token=data['url'].split('#')
    @classmethod
    def tearDownClass(cls):
        (cls.root/'release').touch();cls.process.terminate();cls.process.wait(3);cls.process.stdout.close();cls.process.stderr.close();cls.tmp.cleanup()
    def request(self,path,body=None,auth=True,headers=None):
        head={'X-Recursos-Token':self.token} if auth else {};head.update(headers or {})
        data=None if body is None else (body if isinstance(body,bytes) else json.dumps(body).encode())
        req=urllib.request.Request(self.base+path.lstrip('/'),data=data,headers=head)
        try:
            with urllib.request.urlopen(req,timeout=1) as response:return response.status,json.load(response),dict(response.headers)
        except urllib.error.HTTPError as error:
            with error:return error.code,json.load(error),dict(error.headers)
    def test_auth_schema_and_no_implicit_walk(self):
        for path in ['api/storage/volumes','api/storage/trash','api/storage/scan?id=x','api/storage/operation?id=x']:
            self.assertEqual(self.request(path,auth=False)[0],403)
            self.assertEqual(self.request(path,headers={'Origin':'https://evil.invalid'})[0],403)
        code,volumes,headers=self.request('api/storage/volumes');self.assertEqual(code,200);self.assertEqual(headers['Cache-Control'],'no-store')
        self.assertEqual(self.request('api/storage/volumes?path=/tmp')[0],400)
        self.assertEqual(self.request('api/storage/scan?id=x&id=y')[0],400)
        self.assertEqual(self.request('api/storage/trash?limit=201')[0],400)
        self.assertEqual(self.request('api/storage/scans',{'root_ids':[],'categories':['folders'],'path':'/tmp'})[0],400)
        self.assertEqual(self.request('api/storage/scans',b'{"root_ids":[],"root_ids":[],"categories":["folders"]}')[0],400)
        self.assertEqual(self.request('api/storage/scans',{'root_ids':['/tmp'],'categories':['folders']})[0],400)
        self.assertEqual(self.request('api/storage/scans',b'x'*4097)[0],400)
    def test_cpu_and_poll_independent_during_blocked_scan(self):
        _,volumes,_=self.request('api/storage/volumes');root_id=volumes['roots'][0]['id']
        code,scan,_=self.request('api/storage/scans',{'root_ids':[root_id],'categories':['folders']});self.assertEqual(code,202)
        start=time.monotonic();self.assertEqual(self.request('api/cpu')[0],200)
        self.assertEqual(self.request('api/storage/scan?id='+scan['scan_id'])[0],200)
        self.assertLess(time.monotonic()-start,.5)
        self.assertEqual(self.request('api/storage/scans',{'root_ids':[root_id],'categories':['folders']})[0],409)
        code, maintenance, _ = self.request("api/storage/maintenance/scan", {})
        self.assertEqual(code, 409)
        self.assertEqual(maintenance["scan_id"], scan["scan_id"])
        self.assertEqual(self.request('api/storage/cancel',{'scan_id':scan['scan_id']})[0],200)
        (self.root/'release').touch()

    def test_execute_irreversible_ack_schema_auth_and_original_fixture_removal(self):
        for ack in (None,1,'true'):
            self.assertEqual(self.request('api/storage/execute',{'plan_id':'unknown','nonce':'unknown','confirmation':'unknown','irreversible_acknowledged':ack})[0],400)
        body={'plan_id':'unknown','nonce':'unknown','confirmation':'unknown','irreversible_acknowledged':True}
        self.assertEqual(self.request('api/storage/execute',body,auth=False)[0],403)
        self.assertEqual(self.request('api/storage/execute',{**body,'path':'/tmp'})[0],400)
        (self.root/'release').touch()
        for _ in range(100):
            code,scan,_=self.request('api/storage/scans',{'root_ids':[],'categories':['folders']})
            if code==202:break
            time.sleep(.01)
        self.assertEqual(code,202)
        for _ in range(100):
            code,scan,_=self.request('api/storage/scan?id='+scan['scan_id'])
            if scan['state'] not in ('running','queued'):break
            time.sleep(.01)
        row=next(row for row in scan['objects'] if row['path']==str(self.root/'scope/.next'))
        code,plan,_=self.request('api/storage/plans',{'scan_id':scan['scan_id'],'object_ids':[row['id']],'operation':'purge_generated'});self.assertEqual(code,200);self.assertFalse(plan['blocked_reasons'])
        body={key:plan[key] for key in ('plan_id','nonce','confirmation')}
        self.assertEqual(self.request('api/storage/execute',body)[0],400)
        self.assertEqual(self.request('api/storage/execute',{**body,'irreversible_acknowledged':False})[0],400)
        body['irreversible_acknowledged']=True;code,operation,_=self.request('api/storage/execute',body);self.assertEqual(code,202)
        for _ in range(100):
            code,result,_=self.request('api/storage/operation?id='+operation['operation_id'])
            if result['state'] not in ('running','queued'):break
            time.sleep(.01)
        self.assertEqual(result['state'],'complete',result);self.assertFalse((self.root/'scope/.next').exists());self.assertEqual((self.root/'scope/package.json').read_text(),'{}')
        self.assertEqual(self.request('api/storage/execute',body)[1]['operation_id'],operation['operation_id'])



class MaintenanceStorageHTTPTests(unittest.TestCase):
    ENGINE = '''
import datetime, os, sys, time
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import recursos
import resource_storage as storage
home = Path(sys.argv[2])
mode = sys.argv[3]
if mode == "old":
    row = recursos.process_row(os.getpid())
    recursos.write_json(recursos.STATE / "panel.json", {"pid": os.getpid(), "start": row["start"]})
    time.sleep(8)
    sys.exit(0)
original = storage.StorageService
class FixtureStorage(original):
    def __init__(self, *args, **kwargs):
        if mode == "second":
            raise AssertionError("Competing panel touched Recovery")
        options = dict(home=home, clock=lambda: datetime.datetime(2026, 11, 18, 15, 15, tzinfo=datetime.timezone.utc),
                       capacity_check=lambda seconds: {"decision": "allow", "can_start": True},
                       backup_check=self.backup)
        self.samples = 0
        super().__init__({}, recursos.STATE / "storage", lambda: dict(
            enumeration="complete", scope="all-current-effective-uid-processes", effective_uid=os.geteuid(),
            processes=[], collector_children=[], reasons=[]), None, **options)
        # A volume response with a production-sized history cannot be used for the handshake.
        self._histories = {str(key): [{"description": "x" * 120} for _ in range(720)] for key in range(16)}
        if mode in {"planned", "intent"}:
            self._recovery._run = self.pause_worker

    def backup(self, seconds):
        self.samples += 1
        return {"status": "active" if mode == "backup-race" and self.samples > 1 else "inactive"}

    def pause_worker(self, ident, deadline):
        engine = self._recovery
        operation = engine.operations[ident]
        if mode == "intent":
            operation["state"] = "running"
            engine._checkpoint(operation, operation["_targets"][0], "purge_intent")
        (home / "checkpoint-ready").touch()
        time.sleep(8)
storage.StorageService = FixtureStorage
recursos.system_metrics = lambda: {}
recursos.cpu_ticks = lambda: None
try:
    recursos.serve_panel(int(sys.argv[4]))
except (OSError, ValueError) as error:
    print(str(error), file=sys.stderr)
    sys.exit(1)
'''

    def setUp(self):
        import datetime
        import resource_cleanup_policy as policy
        import resource_storage as storage

        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.state = self.home / "state"
        self.cleanup = self.state / "maintenance" / "cleanup"
        for folder in (self.state, self.cleanup.parent, self.cleanup):
            folder.mkdir(mode=0o700)
        project = self.home / "project"
        project.mkdir()
        (project / "Cargo.toml").touch()
        self.target = project / "target"
        self.target.mkdir()
        (self.target / "fixture").touch()
        self.approval = policy.propose(
            str(self.target), home=self.home, uid=os.geteuid(), generated=storage.GENERATED,
            markers=storage.MARKERS, local_start="15:00", timezone="UTC",
            now=datetime.datetime(2026, 11, 18, 15, 15, tzinfo=datetime.timezone.utc),
        )
        self.put("approval.json", self.approval)
        self.run_state = dict(version=1, generation=self.approval["generation"],
                              last_receipt=None, cooldown_since=None, pending=None)
        self.put("run.json", self.run_state)

    def put(self, name, document):
        path = self.cleanup / name
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as stream:
            json.dump(document, stream)
            stream.flush()
            os.fsync(stream.fileno())

    def start(self, mode, port=0):
        child = subprocess.Popen(
            [sys.executable, "-B", "-c", self.ENGINE, str(SCRIPT.parent), str(self.home), mode, str(port)],
            env={**os.environ, "RESOURCE_GUARD_STATE": str(self.state)},
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        self.addCleanup(self.stop, child)
        return child

    @staticmethod
    def stop(child):
        if child.poll() is None:
            child.terminate()
            try:
                child.wait(2)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait(2)
        child.stdout.close()
        child.stderr.close()

    def until(self, observe):
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            result = observe()
            if result:
                return result
            time.sleep(.01)
        self.fail("Fixture did not reach the expected state")

    def listener(self, child):
        def observe():
            if child.poll() is not None:
                self.fail("Fixture panel exited before publishing: " + child.stderr.read())
            try:
                panel = json.loads((self.state / "panel.json").read_text())
            except FileNotFoundError:
                return None
            return panel if panel["pid"] == child.pid else None
        panel = self.until(observe)
        self.base, self.token = panel["url"].split("#")
        return panel

    def request(self, path, body=None, auth=True):
        headers = {"X-Recursos-Token": self.token} if auth else {}
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(self.base + path, data=data, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=2) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.load(error)

    def plan(self):
        code, scan = self.request("api/storage/maintenance/scan", {})
        self.assertEqual(code, 202)

        def observe():
            code, result = self.request("api/storage/scan?id=" + scan["scan_id"])
            self.assertEqual(code, 200)
            return result if result["state"] not in {"queued", "running"} else None

        scan = self.until(observe)
        self.assertEqual(scan["state"], "complete", scan)
        child = next(row for row in scan["objects"] if row["path"] == str(self.target))
        code, plan = self.request("api/storage/plans", {"scan_id": scan["scan_id"],
                                                        "object_ids": [child["id"]],
                                                        "operation": "purge_generated"})
        self.assertEqual(code, 200)
        self.assertEqual(plan["blocked_reasons"], [])
        self.run_state["pending"] = dict(plan_id=plan["plan_id"], path=str(self.target),
                                         generation=self.approval["generation"],
                                         submitted_at="2026-11-18T15:15:00Z")
        self.put("run.json", self.run_state)
        return plan

    def cut_reply_and_restart(self, mode, expected_state, expected_effect):
        import http.client
        import urllib.parse

        first = self.start(mode)
        self.listener(first)
        panel_bytes = (self.state / "panel.json").read_bytes()
        lock_inode = (self.state / "panel.lock").stat().st_ino
        with socket.socket() as socket_probe:
            socket_probe.bind(("127.0.0.1", 0))
            other_port = socket_probe.getsockname()[1]
        competitor = self.start("second", port=other_port)
        self.assertEqual(competitor.wait(3), 1)
        self.assertIn("already owns", competitor.stderr.read())
        self.assertEqual((self.state / "panel.json").read_bytes(), panel_bytes)
        self.assertFalse((self.state / "storage/recovery.json").exists())
        self.assertEqual(self.request("api/storage/maintenance/capabilities"),
                         (200, {"maintenance_contract": 1}))
        self.assertEqual(self.request("api/storage/maintenance/capabilities", auth=False)[0], 403)
        self.assertEqual(self.request("api/storage/maintenance/capabilities?detail=1")[0], 400)
        plan = self.plan()
        body = {name: plan[name] for name in ("plan_id", "nonce", "confirmation")}
        body["irreversible_acknowledged"] = True
        url = urllib.parse.urlsplit(self.base)
        connection = http.client.HTTPConnection(url.hostname, url.port, timeout=2)
        try:
            connection.request("POST", "/api/storage/execute", json.dumps(body),
                               {"X-Recursos-Token": self.token})
        finally:
            connection.close()
        self.until(lambda: (self.home / "checkpoint-ready").is_file())
        query = "api/storage/operation?plan_id=" + plan["plan_id"]
        code, pending = self.request(query)
        self.assertEqual(code, 200, pending)
        self.assertEqual(pending["state"], "queued")
        self.stop(first)
        if mode == "intent":
            self.target.rename(self.home / "moved")
        restarted = self.start("resume")
        self.listener(restarted)
        self.assertEqual((self.state / "panel.lock").stat().st_ino, lock_inode)
        code, settled = self.request(query)
        self.assertEqual(code, 200, settled)
        self.assertEqual(settled["operation_id"], pending["operation_id"])
        self.assertEqual((settled["state"], settled["effect_status"]), (expected_state, expected_effect))
        self.assertEqual(self.request("api/storage/operation?id=" + pending["operation_id"])[1], settled)
        self.assertEqual(self.request(query + "&id=" + pending["operation_id"])[0], 400)
        self.assertEqual(self.request(query, auth=False)[0], 403)
        self.assertTrue((self.home / "moved/fixture" if mode == "intent" else self.target / "fixture").exists())

    def test_two_ports_and_lost_acceptance_before_effect(self):
        self.cut_reply_and_restart("planned", "failed", "none")

    def test_two_ports_and_lost_acceptance_after_intent(self):
        self.cut_reply_and_restart("intent", "partial", "unknown")

    def test_restart_rejects_scheduled_intent_missing_private_selection(self):
        child = self.start("intent")
        self.listener(child)
        plan = self.plan()
        body = {name: plan[name] for name in ("plan_id", "nonce", "confirmation")}
        body["irreversible_acknowledged"] = True
        code, accepted = self.request("api/storage/execute", body)
        self.assertEqual(code, 202, accepted)
        self.until(lambda: (self.home / "checkpoint-ready").is_file())
        self.stop(child)
        self.target.rename(self.home / "moved")
        journal = self.state / "storage/recovery.json"
        data = json.loads(journal.read_text())
        saved = data["operations"][accepted["operation_id"]]
        self.assertEqual(saved["_targets"][0]["checkpoint"], "purge_intent")
        self.assertEqual(saved["plan_id"], saved["_plan"])
        del saved["_maintenance"]
        invalid = json.dumps(data)
        journal.write_text(invalid)
        self.run_state["pending"] = None
        self.put("run.json", self.run_state)
        self.target.mkdir()
        (self.target / "new").touch()
        self.listener(self.start("resume"))
        for path, request_body, status in (
            ("api/storage/operation?plan_id=" + plan["plan_id"], None, 503),
            ("api/storage/execute", body, 409),
            ("api/storage/maintenance/scan", {}, 409),
        ):
            code, result = self.request(path, request_body)
            self.assertEqual(code, status, result)
            self.assertEqual(result["reason"], "invalid_state")
        self.assertEqual(journal.read_text(), invalid)
        self.assertTrue((self.target / "new").is_file())
        self.assertTrue((self.home / "moved/fixture").is_file())

    def test_fresh_backup_denial_is_authoritative_for_exact_plan(self):
        child = self.start("backup-race")
        self.listener(child)
        plan = self.plan()
        body = {name: plan[name] for name in ("plan_id", "nonce", "confirmation")}
        body["irreversible_acknowledged"] = True
        code, result = self.request("api/storage/execute", body)
        self.assertEqual(code, 409)
        self.assertEqual(result, {"error": "backup_active", "reason": "backup_active",
                                  "accepted": False, "plan_id": plan["plan_id"], "phase": "preacceptance"})
        retry, denial = self.request("api/storage/execute", body)
        self.assertEqual(retry, 404)
        self.assertNotIn("accepted", denial)
        self.assertFalse((self.state / "storage/recovery.json").exists())
        self.assertTrue((self.target / "fixture").is_file())

    def test_live_old_writer_refused_before_loading_recovery(self):
        old = self.start("old")
        self.until(lambda: (self.state / "panel.json").exists())
        original = (self.state / "panel.json").read_bytes()
        contender = self.start("second")
        self.assertEqual(contender.wait(3), 1)
        self.assertIn("previous panel writer is still running", contender.stderr.read())
        self.assertIsNone(old.poll())
        self.assertEqual((self.state / "panel.json").read_bytes(), original)
        self.assertFalse((self.state / "storage").exists())


if __name__ == "__main__":
    unittest.main()
