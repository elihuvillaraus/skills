import json
import threading
import time
import unittest
import resource_docker as d

class DockerTests(unittest.TestCase):
    def tearDown(self):
        d._wait_for_tests()
    def run_inventory(self, runner, env=None):
        d._reset_for_tests(runner=runner, environ=env or {}, which=lambda _: '/docker')
        d.docker_inventory_cached(100)
        d._wait_for_tests()
        return d.docker_inventory_cached(101)
    def test_absent(self):
        d._reset_for_tests(which=lambda _: None)
        d.docker_inventory_cached(100)
        d._wait_for_tests()
        self.assertEqual(d.docker_inventory_cached(101)['status'], 'unavailable')
    def test_remote_override(self):
        calls=[]
        result=self.run_inventory(lambda *a: calls.append(a), {'DOCKER_HOST':'tcp://secret:password@remote'})
        self.assertEqual(result['status'], 'unsupported_context')
        self.assertEqual(calls, [])
        self.assertNotIn('password', str(result))
    def test_pinned_filtered_and_commas(self):
        calls=[]
        def runner(argv, timeout, env):
            calls.append((argv, timeout, env))
            if 'ps' in argv: return 'a'*64+'\n'
            if 'inspect' in argv: return json.dumps({'id':'a'*64,'name':'/hello','state':'running','created_at':'x','started_at':'y','finished_at':None,'compose_project':'p','compose_service':'s','compose_working_dir':None,'compose_config_files':'a,b'})+'\n'
            if 'stats' in argv: return json.dumps({'ID':'a'*64,'CPUPerc':'2.5%','MemUsage':'2MiB / 1GiB'})+'\n'
            return ''
        result=self.run_inventory(runner, {'DOCKER_HOST':'unix:///tmp/docker.sock','DOCKER_TLS_VERIFY':'1','PATH':'/bin'})
        self.assertEqual(result['status'],'ready')
        self.assertEqual(result['containers'][0]['compose_config_files'],'a,b')
        self.assertEqual(result['containers'][0]['memory_bytes'],2097152)
        for argv, timeout, env in calls:
            self.assertEqual(argv[1:3],['--host','unix:///tmp/docker.sock'])
            self.assertFalse(any(k.startswith('DOCKER_') for k in env))
            self.assertLessEqual(timeout,3)
        self.assertNotIn('.Config.Env',str(calls))
    def test_io_exactness_rejects_rounded_formatter_counters(self):
        for value,exact in (('10MiB / 10MiB',False),('10B / 20B',True),('unknown / 0B',False)):
            def runner(argv,timeout,env):
                if 'info' in argv:return json.dumps('daemon')
                if 'ps' in argv:return 'a'*64
                if 'inspect' in argv:return json.dumps(dict(id='a'*64,state='running',name='test'))
                if 'stats' in argv:return json.dumps(dict(ID='a'*64,CPUPerc='0%',MemUsage='1MiB / 1GiB',NetIO=value,BlockIO='0B / 0B'))
                return ''
            result=self.run_inventory(runner,{'DOCKER_HOST':'unix:///tmp/test.sock'})
            self.assertEqual(result['containers'][0]['io_counters_exact'],exact)
    def test_single_worker_and_no_self_poll(self):
        gate=threading.Event(); entered=threading.Event(); calls=[]
        def runner(*args):
            calls.append(args); entered.set(); gate.wait(2); return ''
        d._reset_for_tests(runner=runner,environ={'DOCKER_HOST':'unix:///tmp/s'},which=lambda _: '/docker')
        start=time.monotonic()
        for _ in range(30): d.docker_inventory_cached(100)
        self.assertLess(time.monotonic()-start,.2)
        entered.wait(1); self.assertEqual(len(calls),1)
        gate.set(); d._wait_for_tests(); count=len(calls); time.sleep(.02)
        self.assertEqual(len(calls),count)
    def test_stale(self):
        fail=[False]
        def runner(*args):
            if fail[0]: raise TimeoutError()
            return ''
        self.run_inventory(runner,{'DOCKER_HOST':'unix:///tmp/s'})
        fail[0]=True; d.docker_inventory_cached(200); d._wait_for_tests()
        result=d.docker_inventory_cached(201)
        self.assertEqual(result['status'],'stale'); self.assertEqual(result['measured_at'],100)
    def test_context_override_and_pin(self):
        calls=[]
        def runner(argv, timeout, env):
            calls.append(argv)
            if 'context' in argv: return json.dumps('unix:///tmp/context.sock')
            return ''
        result=self.run_inventory(runner, {'DOCKER_CONTEXT':'chosen','DOCKER_HOST':'tcp://remote'})
        self.assertEqual(result['status'],'ready')
        self.assertEqual(calls[0],['/docker','context','inspect','chosen','--format','{{json .Endpoints.docker.Host}}'])
        for argv in calls[1:]: self.assertEqual(argv[1:3],['--host','unix:///tmp/context.sock'])
    def test_inventory_bound(self):
        calls=[]
        ids=['%064x'%i for i in range(270)]
        def runner(argv, timeout, env):
            calls.append(argv)
            if 'ps' in argv: return '\n'.join(ids)
            if 'inspect' in argv and '--type' in argv:return '\n'.join(json.dumps(dict(id=id,state='exited',name=id)) for id in ids[:256])
            return ''
        result=self.run_inventory(runner, {'DOCKER_HOST':'unix:///tmp/s'})
        self.assertTrue(result['truncated']);self.assertEqual(len(result['containers']),256)
        inspect=next(a for a in calls if 'inspect' in a)
        self.assertEqual(len(inspect[8:]),256)
    def test_inventory_65_rows_and_independent_dangling_image_limit(self):
        ids=['%064x'%i for i in range(65)]
        def runner(argv,timeout,env):
            if 'info' in argv:return json.dumps('daemon')
            if 'ps' in argv:return '\n'.join(ids)
            if 'inspect' in argv and '--type' in argv:return '\n'.join(json.dumps(dict(id=id,state='exited',name=id)) for id in ids)
            return ''
        result=self.run_inventory(runner,{'DOCKER_HOST':'unix:///tmp/test.sock'})
        self.assertEqual(len(result['containers']),65);self.assertFalse(result['truncated'])
        bounded,truncated=d._ids('\n'.join('%064x'%i for i in range(257)),d.MAX_INVENTORY)
        self.assertEqual(len(bounded),256);self.assertTrue(truncated)
        images,truncated=d._ids('\n'.join(ids));self.assertEqual(len(images),64);self.assertTrue(truncated)
    def test_total_deadline(self):
        value=[0]
        def runner(*args): value[0]+=6; return ''
        d._reset_for_tests(runner=runner,clock=lambda:value[0],environ={'DOCKER_HOST':'unix:///tmp/s'},which=lambda _: '/docker')
        d.docker_inventory_cached(100); d._wait_for_tests()
        self.assertEqual(d.docker_inventory_cached(101)['status'],'timeout')
        # A third command after two six-second fake waits cannot be scheduled.
        value[0]=0
        def slow(argv, timeout, env):
            value[0]+=6
            if 'ps' in argv: return 'a'*64
            return ''
        d._reset_for_tests(runner=slow,clock=lambda:value[0],environ={'DOCKER_HOST':'unix:///tmp/s'},which=lambda _: '/docker')
        d.docker_inventory_cached(100); d._wait_for_tests()
        self.assertEqual(d.docker_inventory_cached(101)['status'],'timeout')
    def test_stream_overflow(self):
        import sys
        with self.assertRaises(d.OutputLimit):
            d.bounded_run([sys.executable,'-c','import os; os.write(1,b"x"*2000000)'],2,{})
    def test_timeout(self):
        import sys
        with self.assertRaises(TimeoutError):
            d.bounded_run([sys.executable,'-c','import time; time.sleep(5)'],.05,{})

if __name__=='__main__': unittest.main()
