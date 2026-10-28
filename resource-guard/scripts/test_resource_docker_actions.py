import copy
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
import resource_docker_actions as a

ID='a'*64
BASE=dict(id=ID,name='service',created_at='2026-01-01T00:00:00Z',started_at='2026-01-01T00:00:00Z',state='exited',image_id='sha256:image',compose_project='p',compose_service='s',mounts=[dict(type='volume',name='data',destination='/data',read_write=True)],networks=[],writable_bytes=None,rootfs_bytes=None)
class Fake:
    def __init__(self): self.rows=[copy.deepcopy(BASE)]; self.calls=[]; self.fail=False
    def __call__(self,argv,timeout,env):
        self.calls.append(argv)
        if 'context' in argv: return json.dumps('unix:///tmp/test.sock') if 'inspect' in argv else 'test'
        if 'info' in argv:return json.dumps('daemon')
        if 'ps' in argv:return '\n'.join(r['id'] for r in self.rows)
        if 'inspect' in argv:return '\n'.join(json.dumps(r) for r in self.rows if r['id'] in argv)
        if 'container' in argv:
            if self.fail:raise TimeoutError()
            action=argv[argv.index('container')+1]
            if action=='rm':self.rows=[]
            else:self.rows[0].update(state='exited' if action=='stop' else 'running',started_at='2026-10-28T12:00:01Z')
        return ''
class Actions(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.fake=Fake();self.now=1793188800
        self.s=a.DockerService(Path(self.tmp.name)/'docker',runner=self.fake,clock=lambda:self.now,environ={},which=lambda _: '/docker')
    def tearDown(self):self.s.wait();self.tmp.cleanup()
    def plan(self,op='start'):
        status,p=self.s.dispatch('POST','/api/docker/plans',body=dict(operation=op,container_id=ID));self.assertEqual(status,200,p);return p
    def execute(self,p):return self.s.dispatch('POST','/api/docker/execute',body={k:p[k] for k in ('plan_id','nonce','confirmation')})
    def test_start_steps_exact_argv_and_durable_replay(self):
        p=self.plan();self.assertEqual(p['targets'][0]['steps'][0]['action'],'start')
        status,result=self.execute(p);self.assertEqual(status,202,result);self.s.wait()
        self.assertEqual(self.s.dispatch('GET','/api/docker/operation','id='+result['operation_id'])[1]['state'],'completed')
        self.assertIn(['/docker','--host','unix:///tmp/test.sock','container','start',ID],self.fake.calls)
        before=sum('container' in c and '--type' not in c for c in self.fake.calls)
        reloaded=a.DockerService(self.s.state_dir,runner=self.fake,clock=lambda:self.now,environ={},which=lambda _: '/docker')
        self.assertEqual(reloaded.dispatch('POST','/api/docker/execute',body={k:p[k] for k in ('plan_id','nonce','confirmation')})[1]['operation_id'],result['operation_id'])
        self.assertEqual(sum('container' in c and '--type' not in c for c in self.fake.calls),before)
    def test_timeout_unknown_no_replay(self):
        p=self.plan();self.fake.fail=True;_,r=self.execute(p);self.s.wait()
        op=self.s.dispatch('GET','/api/docker/operation','id='+r['operation_id'])[1]
        self.assertEqual(op['state'],'unknown');self.assertEqual(op['targets'][0]['steps'][0]['outcome'],'unknown')
        self.execute(p);self.s.wait();self.assertEqual(sum('container' in c and '--type' not in c for c in self.fake.calls),1)
    def test_expiry_and_schema(self):
        p=self.plan();self.now+=61;self.assertEqual(self.execute(p)[0],409)
        self.assertEqual(self.s.dispatch('POST','/api/docker/plans',body=dict(operation='start',container_id=ID,force=True))[0],400)
    def test_state_and_failed_postcondition(self):
        self.fake.rows[0]['state']='running';self.assertEqual(self.s.dispatch('POST','/api/docker/plans',body=dict(operation='start',container_id=ID))[0],409)
        self.fake.rows[0]['state']='exited';p=self.plan();self.now+=100000000
        # Expiry is checked independently of postcondition.
        self.assertEqual(self.execute(p)[0],409)
    def test_journal_failure_blocks_effect(self):
        p=self.plan();self.s._persist=lambda: (_ for _ in ()).throw(OSError('disk'))
        self.assertEqual(self.execute(p)[0],503);self.assertFalse(any('container' in c and '--type' not in c for c in self.fake.calls))
    def test_project_requires_boolean_and_retains_volumes(self):
        status,p=self.s.dispatch('POST','/api/docker/plans',body=dict(operation='project_down',project_name='p'));self.assertEqual(status,200,p)
        self.assertEqual(p['retained_volumes'][0]['name'],'data');self.assertEqual(self.execute(p)[0],400)
        body={k:p[k] for k in ('plan_id','nonce','confirmation')};body['irreversible_acknowledged']=True
        self.assertEqual(self.s.dispatch('POST','/api/docker/execute',body=body)[0],202);self.s.wait()
        self.assertIn(['/docker','--host','unix:///tmp/test.sock','container','rm',ID],self.fake.calls)
    def test_detail_null_and_disk_explicit(self):
        self.assertEqual(self.s.dispatch('GET','/api/docker/disk')[1]['status'],'idle');self.assertEqual(self.fake.calls,[])
        status,r=self.s.dispatch('GET','/api/docker/detail','id='+ID);self.assertEqual(status,200,r);self.assertIsNone(r['container']['writable_bytes'])

if __name__=='__main__':unittest.main()

class Safety(Actions):
    def test_65_inventory_containers_allow_exact_selected_detail(self):
        self.fake.rows=[dict(BASE,id='%064x'%i,name='container-'+str(i)) for i in range(65)]
        selected=self.fake.rows[-1]['id']
        status,result=self.s.dispatch('GET','/api/docker/detail','id='+selected)
        self.assertEqual(status,200,result);self.assertEqual(result['container']['id'],selected)
    def test_65_project_targets_are_blocked_before_any_effect(self):
        self.fake.rows=[dict(BASE,id='%064x'%i,name='container-'+str(i)) for i in range(65)]
        status,result=self.s.dispatch('POST','/api/docker/plans',body=dict(operation='project_down',project_name='p'))
        self.assertEqual(status,409,result);self.assertIn('64',result['error'])
        self.assertFalse(any('rm' in c or 'stop' in c for c in self.fake.calls))
    def test_disk_sizes_only_first_64_with_honest_partial_coverage(self):
        self.fake.rows=[dict(BASE,id='%064x'%i,writable_bytes=1,rootfs_bytes=2) for i in range(65)]
        original=self.s.runner
        def runner(argv,*args):
            if 'system' in argv:return json.dumps(dict(Volumes=[],Images=[]))
            return original(argv,*args)
        self.s.runner=runner;self.s.dispatch('POST','/api/docker/disk',body={});self.s.wait()
        result=self.s.dispatch('GET','/api/docker/disk')[1]
        self.assertEqual(result['status'],'partial');self.assertFalse(result['coverage']['complete'])
        self.assertEqual(len(result['containers']),64);self.assertIn('64',' '.join(result['coverage']['reasons']))
        sized=next(c for c in self.fake.calls if '--size' in c)
        self.assertEqual(sum(a.FULL.fullmatch(x) is not None for x in sized),64)
    def test_bind_mount_optional_name_uses_safe_template_lookup(self):
        original=self.s.runner
        def runner(argv,*args):
            if 'inspect' in argv and '--type' in argv:
                template=argv[argv.index('--format')+1]
                if '$m.Name' in template:raise RuntimeError('template parsing error: map has no entry for key "Name"')
                self.assertIn('index $m "Name"',template)
                self.assertIn('index $n "NetworkID"',template)
            return original(argv,*args)
        self.fake.rows[0]['mounts']=[dict(type='bind',destination='/data',read_write=True)]
        self.s.runner=runner
        status,result=self.s.dispatch('GET','/api/docker/detail','id='+ID)
        self.assertEqual(status,200,result)
        self.assertEqual(result['container']['mounts'],[dict(type='bind',name=None,destination='/data',read_write=True)])
    def test_context_alias_change_after_effect_prevents_success_claim(self):
        original=self.s.runner;context=['reviewed']
        def runner(argv,*args):
            if 'context' in argv and 'show' in argv:return context[0]
            result=original(argv,*args)
            if 'start' in argv:context[0]='replacement'
            return result
        self.s.runner=runner;p=self.plan();_,r=self.execute(p);self.s.wait()
        op=self.s.operations[r['operation_id']]
        self.assertEqual(op['state'],'failed');self.assertNotEqual(op['targets'][0]['steps'][0]['outcome'],'succeeded')
    def test_review_plan_is_session_bound_but_consumed_replay_survives(self):
        p=self.plan();self.s._persist()
        reloaded=a.DockerService(self.s.state_dir,runner=self.fake,clock=lambda:self.now,environ={},which=lambda _: '/docker')
        status,result=reloaded.dispatch('POST','/api/docker/execute',body={k:p[k] for k in ('plan_id','nonce','confirmation')})
        reloaded.wait();self.assertEqual(status,409);self.assertIs(result.get('accepted'),False)
        self.assertFalse(any('start' in c for c in self.fake.calls))
    def test_execute_refusal_acceptance_is_only_stated_when_proven(self):
        p=self.plan();self.now+=61
        status,result=self.execute(p);self.assertEqual(status,409);self.assertIs(result.get('accepted'),False)
        self.now-=61;original=self.s._persist
        self.s._persist=lambda: (_ for _ in ()).throw(OSError('initial fsync'))
        status,result=self.execute(p);self.assertEqual(status,503);self.assertIs(result.get('accepted'),False)
        self.s._persist=original;_,result=self.execute(p);self.s.wait()
        body={k:p[k] for k in ('plan_id','nonce','confirmation')};body['nonce']='wrong'
        status,result=self.s.dispatch('POST','/api/docker/execute',body=body)
        self.assertEqual(status,409);self.assertNotIn('accepted',result)
        self.assertNotIn('accepted',self.s.dispatch('POST','/api/docker/execute',body=dict(plan_id='missing'))[1])
    def test_corrupt_journal_does_not_claim_no_prior_acceptance(self):
        self.s.state_dir.mkdir();(self.s.state_dir/'journal.json').write_text('{broken')
        service=a.DockerService(self.s.state_dir,runner=self.fake,clock=lambda:self.now,environ={},which=lambda _: '/docker')
        _,p=service.dispatch('POST','/api/docker/plans',body=dict(operation='start',container_id=ID))
        status,result=service.dispatch('POST','/api/docker/execute',body={k:p[k] for k in ('plan_id','nonce','confirmation')})
        self.assertEqual(status,503);self.assertNotIn('accepted',result)
    def test_same_endpoint_config_and_override_mode_changes_block_mutation(self):
        for replacement in ({'DOCKER_HOST':'unix:///tmp/test.sock'},{'DOCKER_CONFIG':'/tmp/other-docker-config'},{'DOCKER_CONTEXT':'test'}):
            self.s.environ={};p=self.plan();self.s.environ=replacement
            before=sum('start' in c for c in self.fake.calls)
            self.execute(p);self.s.wait()
            self.assertEqual(sum('start' in c for c in self.fake.calls),before)
    def test_blocked_acceptance_persistence_does_not_block_poll_or_duplicate_effects(self):
        p=self.plan();entered=threading.Event();release=threading.Event();polled=threading.Event();results=[]
        original=self.s._persist
        def persist():
            entered.set();release.wait(2);original()
        self.s._persist=persist
        first=threading.Thread(target=lambda:results.append(self.execute(p)))
        duplicate=threading.Thread(target=lambda:results.append(self.execute(p)))
        first.start();self.assertTrue(entered.wait(1))
        operation_id=next(iter(self.s.operations))
        poll=threading.Thread(target=lambda:(self.s.dispatch('GET','/api/docker/operation','id='+operation_id),polled.set()))
        poll.start();duplicate.start()
        responsive=polled.wait(.2)
        release.set();first.join(2);duplicate.join(2);poll.join(2);self.s.wait()
        self.assertTrue(responsive,'Operation polling blocked on journal I/O')
        self.assertEqual(len(results),2);self.assertEqual(results[0][1]['operation_id'],results[1][1]['operation_id'])
        self.assertEqual(sum('start' in c for c in self.fake.calls),1)
    def test_changed_started_identity_during_intent_persistence_blocks_effect(self):
        p=self.plan();original=self.s._persist
        def persist():
            original()
            if any(t['steps'][0]['intent_at'] is not None for op in self.s.operations.values() for t in op['targets']):
                self.fake.rows[0]['started_at']='2026-10-28T11:59:59Z'
        self.s._persist=persist;_,result=self.execute(p);self.s.wait()
        self.assertFalse(any('start' in c for c in self.fake.calls))
        self.assertEqual(self.s.operations[result['operation_id']]['state'],'failed')
    def test_added_member_during_intent_persistence_blocks_removal(self):
        _,p=self.s.dispatch('POST','/api/docker/plans',body=dict(operation='project_down',project_name='p'))
        original=self.s._persist
        def persist():
            original()
            if any(t['steps'][0]['intent_at'] is not None for op in self.s.operations.values() for t in op['targets']) and len(self.fake.rows)==1:
                self.fake.rows.append(dict(BASE,id='b'*64))
        self.s._persist=persist;body={k:p[k] for k in ('plan_id','nonce','confirmation')};body['irreversible_acknowledged']=True
        self.s.dispatch('POST','/api/docker/execute',body=body);self.s.wait()
        self.assertFalse(any('rm' in c for c in self.fake.calls))
    def test_rounded_io_never_establishes_quiet_and_snapshot_is_enriched(self):
        row=dict(BASE,state='running',cpu_percent=0,memory_bytes=100,io_counters_exact=False,network_rx_bytes=10*1024**2,network_tx_bytes=10*1024**2,block_read_bytes=10*1024**2,block_write_bytes=10*1024**2)
        for elapsed in range(0,121,10):
            self.now=1793188800+elapsed;row['stats_measured_at']=self.now
            inventory=dict(status='ready',daemon_id='daemon',containers=[row])
            enriched=self.s.observe_visible(inventory,'epoch')
        self.assertEqual(self.s._activity('daemon',row)['classification'],'insufficient')
        self.assertIsNotNone(enriched);self.assertEqual(enriched['containers'][0]['activity']['classification'],'insufficient')
        self.assertNotIn('activity',inventory['containers'][0])
    def test_encoded_journal_limit_blocks_acceptance_before_effect(self):
        from unittest.mock import patch
        p=self.plan()
        with patch.object(a,'JOURNAL_LIMIT',1024):
            self.assertEqual(self.execute(p)[0],503)
        self.assertFalse((self.s.state_dir/'journal.json').exists())
        self.assertFalse(any('start' in c for c in self.fake.calls))
    def test_result_discloses_retained_resource_identities(self):
        network='c'*64;self.fake.rows[0]['networks']=[dict(id=network,name='retained-network')]
        _,p=self.s.dispatch('POST','/api/docker/plans',body=dict(operation='project_down',project_name='p'))
        body={k:p[k] for k in ('plan_id','nonce','confirmation')};body['irreversible_acknowledged']=True
        _,r=self.s.dispatch('POST','/api/docker/execute',body=body);self.s.wait()
        warnings=' '.join(self.s.operations[r['operation_id']]['warnings'])
        self.assertIn(network,warnings);self.assertIn('retained-network',warnings);self.assertIn('data',warnings)
    def test_fsync_failure_blocks_effect_and_private_modes(self):
        from unittest.mock import patch
        p=self.plan()
        with patch.object(a.os,'fsync',side_effect=OSError('fsync failed')):
            self.assertEqual(self.execute(p)[0],503)
        self.assertFalse(any('container' in c and '--type' not in c for c in self.fake.calls))
        self.assertEqual(self.s.state_dir.stat().st_mode & 0o777,0o700)
    def test_counter_reset_and_visibility_gap_reset_continuity(self):
        row=dict(BASE,state='running',cpu_percent=0,memory_bytes=100,io_counters_exact=True,network_rx_bytes=100,network_tx_bytes=100,block_read_bytes=100,block_write_bytes=100)
        for elapsed in range(0,121,10):
            self.now=1793188800+elapsed;row['stats_measured_at']=self.now
            self.s.observe_visible(dict(status='ready',daemon_id='daemon',containers=[row]),'epoch')
        self.assertEqual(self.s._activity('daemon',row)['classification'],'quiet_candidate')
        self.now+=10;row.update(stats_measured_at=self.now,network_rx_bytes=0)
        self.s.observe_visible(dict(status='ready',daemon_id='daemon',containers=[row]),'epoch')
        self.assertEqual(self.s._activity('daemon',row)['sample_count'],1)
        self.now+=20;self.assertEqual(self.s._activity('daemon',row)['sample_count'],0)
    def test_added_member_blocks_all_effects(self):
        _,p=self.s.dispatch('POST','/api/docker/plans',body=dict(operation='project_down',project_name='p'))
        self.fake.rows.append(dict(BASE,id='b'*64))
        b={k:p[k] for k in ('plan_id','nonce','confirmation')};b['irreversible_acknowledged']=True
        _,r=self.s.dispatch('POST','/api/docker/execute',body=b);self.s.wait()
        op=self.s.dispatch('GET','/api/docker/operation','id='+r['operation_id'])[1]
        self.assertEqual(op['state'],'failed');self.assertFalse(any('container' in c and '--type' not in c for c in self.fake.calls))
    def test_changed_daemon_blocks_all_effects(self):
        p=self.plan();original=self.s.runner
        self.s.runner=lambda argv,*args: json.dumps('changed') if 'info' in argv else original(argv,*args)
        _,r=self.execute(p);self.s.wait();self.assertEqual(self.s.operations[r['operation_id']]['state'],'failed')
        self.assertFalse(any('container' in c and '--type' not in c for c in self.fake.calls))
    def test_failed_start_postcondition(self):
        p=self.plan();original=self.s.runner
        self.s.runner=lambda argv,*args: '' if 'start' in argv else original(argv,*args)
        _,r=self.execute(p);self.s.wait();self.assertEqual(self.s.operations[r['operation_id']]['state'],'failed')
    def test_stop_policy_and_restart_stopped_warning(self):
        self.fake.rows[0]['state']='running';p=self.plan('stop');self.assertIn('SIGKILL',' '.join(p['warnings']))
        # Stop preserves StartedAt, unlike start/restart.
        original=self.s.runner
        def runner(argv,*args):
            if 'stop' in argv:self.fake.calls.append(argv);self.fake.rows[0]['state']='exited';return ''
            return original(argv,*args)
        self.s.runner=runner;_,r=self.execute(p);self.s.wait();self.assertEqual(self.s.operations[r['operation_id']]['state'],'completed')
        self.assertIn(['/docker','--host','unix:///tmp/test.sock','container','stop','--timeout','10',ID],self.fake.calls)
        p=self.plan('restart');self.assertIn('already stopped',' '.join(p['warnings']))
    def test_unknown_resume_does_not_issue_mutation(self):
        p=self.plan();op=dict(operation_id='old',plan_id=p['plan_id'],operation='start',state='running',active=True,started_at=self.now,finished_at=None,targets=copy.deepcopy(p['targets']),warnings=[],reinspection_required=False)
        op['targets'][0]['steps'][0]['intent_at']=self.now
        self.s.operations['old']=op;self.s.plans[p['plan_id']]['_operation_id']='old';self.s._persist()
        before=len(self.fake.calls);new=a.DockerService(self.s.state_dir,runner=self.fake)
        self.assertEqual(new.operations['old']['state'],'unknown');self.assertEqual(len(self.fake.calls),before)
    def test_visibility_samples_and_counter_reset(self):
        row=dict(BASE,state='running',cpu_percent=0,memory_bytes=100,io_counters_exact=True,network_rx_bytes=0,network_tx_bytes=0,block_read_bytes=0,block_write_bytes=0)
        for elapsed in (0,10,20,30,40,50,60,70,80,90,100,110,120):
            self.now=1793188800+elapsed;row['stats_measured_at']=self.now
            self.s.observe_visible(dict(status='ready',daemon_id='daemon',containers=[row]),'epoch')
        self.assertEqual(self.s._activity('daemon',row)['classification'],'quiet_candidate')
        self.s.observe_visible(dict(status='ready',daemon_id='daemon',containers=[row]),'new-epoch')
        self.assertEqual(self.s._activity('daemon',row)['classification'],'insufficient')
    def test_detail_size_failure_preserves_identity(self):
        original=self.s.runner
        def runner(argv,*args):
            if '--size' in argv:raise TimeoutError()
            return original(argv,*args)
        self.s.runner=runner;status,r=self.s.dispatch('GET','/api/docker/detail','id='+ID)
        self.assertEqual(status,200);self.assertEqual(r['container']['id'],ID);self.assertIsNone(r['container']['writable_bytes'])
