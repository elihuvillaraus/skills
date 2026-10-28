import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request
import urllib.error

SCRIPT=Path(__file__).with_name('recursos.py')

class DockerHTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.root=Path(cls.tmp.name).resolve();(cls.root/'scope').mkdir();(cls.root/'scope/package.json').write_text('{}');(cls.root/'scope/.next').mkdir();(cls.root/'scope/.next/fixture').write_text('HTTP isolated fixture')
        code='''import sys,time,json
from pathlib import Path
sys.path.insert(0,sys.argv[1]);import recursos as r;import resource_docker_actions as d
original=d.DockerService
class Service(original):
 def __init__(self,*args,**kwargs):super().__init__(Path(sys.argv[2])/'docker',runner=self.fake,environ={},which=lambda _: '/docker')
 def fake(self,argv,timeout,env):
  if 'context' in argv:return json.dumps('unix:///tmp/test.sock') if 'inspect' in argv else 'test'
  if 'info' in argv:return json.dumps('daemon')
  if 'system' in argv:time.sleep(.4);raise TimeoutError()
  return ''
d.DockerService=Service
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
    def test_auth_and_strict_schema(self):
        for path in ('api/docker/disk','api/docker/detail?id='+'a'*64,'api/docker/operation?id=x'):
            self.assertEqual(self.request(path,auth=False)[0],403)
            self.assertEqual(self.request(path,headers={'Origin':'https://evil.invalid'})[0],403)
        self.assertEqual(self.request('api/docker/disk')[1]['status'],'idle')
        self.assertEqual(self.request('api/docker/disk?path=/tmp')[0],400)
        self.assertEqual(self.request('api/docker/detail?id=x&id=y')[0],400)
        self.assertEqual(self.request('api/docker/disk',b'{"a":1,"a":2}')[0],400)
        self.assertEqual(self.request('api/docker/disk',b'{"a":NaN}')[0],400)
        self.assertEqual(self.request('api/docker/disk',b'x'*4097)[0],400)
    def test_disk_worker_keeps_cpu_responsive(self):
        self.assertEqual(self.request('api/docker/disk',{})[0],200)
        started=time.monotonic();self.assertEqual(self.request('api/cpu')[0],200)
        self.assertLess(time.monotonic()-started,.3)
        deadline=time.monotonic()+2
        while time.monotonic()<deadline:
            result=self.request('api/docker/disk')[1]
            if not result['active']:break
            time.sleep(.02)
        self.assertEqual(result['status'],'partial');self.assertFalse(result['coverage']['complete'])
