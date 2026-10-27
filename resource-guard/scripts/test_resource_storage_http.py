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

if __name__=='__main__':unittest.main()
