import importlib.util
from pathlib import Path
import tempfile
import json
import unittest
from unittest.mock import patch
import time
s=importlib.util.spec_from_file_location('project_rg',Path(__file__).with_name('recursos.py'))
r=importlib.util.module_from_spec(s);s.loader.exec_module(r)
_state_tmp=tempfile.TemporaryDirectory();r.STATE=Path(_state_tmp.name)

class ProjectTests(unittest.TestCase):
    def test_paths_worktrees_and_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve(); a=root/'a'/'same';b=root/'b'/'same'
            a.mkdir(parents=True);b.mkdir(parents=True);(a/'.git').mkdir();(b/'.git').write_text('gitdir: ../metadata')
            (a/'child').mkdir();(root/'link').symlink_to(a)
            self.assertEqual(r.project_identity(str(a/'child'))['id'],'path:'+str(a))
            self.assertEqual(r.project_identity(str(root/'link'))['id'],'path:'+str(a))
            self.assertNotEqual(r.project_identity(str(a))['id'],r.project_identity(str(b))['id'])
    def test_own_totals_deduplicate_and_null(self):
        rows=[dict(pid=1,start='a',cpu=100,cpu_status='measured',rss_bytes=10,interval_start=1,interval_end=2),dict(pid=2,start='b',cpu=500,cpu_status='fallback',rss_bytes=20)]
        origins={(x['pid'],x['start']):dict(project_id='unknown',canonical_path=None,display_name='Origen desconocido') for x in rows}
        p=r.build_projects(rows+[rows[0]],[],origins)[0]
        self.assertEqual((p['own_cpu'],p['rss_bytes'],p['process_count'],p['measured_count']),(100,30,2,1))
    def test_preferences_validate_and_failed_replace(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(r,'STATE',Path(tmp)):
            r.save_alert_preferences({'settings':dict(r.DEFAULT_ALERT_SETTINGS),'suppressions':[]})
            before=(Path(tmp)/'alert-preferences.json').read_bytes()
            with patch.object(r.os,'replace',side_effect=OSError('failure')):
                with self.assertRaises(OSError):r.save_alert_preferences({'settings':dict(r.DEFAULT_ALERT_SETTINGS,age_seconds=120),'suppressions':[]})
            self.assertEqual(before,(Path(tmp)/'alert-preferences.json').read_bytes())
            with self.assertRaises(ValueError):r.save_alert_preferences({'settings':dict(r.DEFAULT_ALERT_SETTINGS,age_seconds=True),'suppressions':[]})
    def test_epoch_and_cached_intervals(self):
        r._alert_runs.clear();r._observation_epoch=None
        settings=dict(r.DEFAULT_ALERT_SETTINGS,low_cpu_seconds=15)
        def row(a,b):return dict(pid=12,start='x',age_seconds=100000,cpu=0,cpu_status='measured',interval_start=a,interval_end=b,observed_seconds=b-a,rss_bytes=1,_alert_eligible=True)
        r.observe_alerts([row(90,100)],[],settings,100,100,'11111111-1111-4111-8111-111111111111')
        self.assertFalse(r._alert_runs)
        r.observe_alerts([row(100,108)],[],settings,108,108,'11111111-1111-4111-8111-111111111111')
        r.observe_alerts([row(100,108)],[],settings,108,108,'11111111-1111-4111-8111-111111111111')
        alerts=r.observe_alerts([row(108,116)],[],settings,116,116,'11111111-1111-4111-8111-111111111111')
        self.assertEqual(alerts[0]['kind'],'possible_forgotten')
        alerts=r.observe_alerts([row(116,124)],[],settings,124,124,'22222222-2222-4222-8222-222222222222')
        self.assertEqual(alerts[0]['kind'],'age')
    def test_origin_reads_do_not_wait(self):
        with patch.object(r,'_origin_worker',side_effect=lambda *args:time.sleep(.2)):
            start=time.monotonic();r.collect_origins([dict(pid=444,start='a',cpu=1,uid=r.os.getuid(),ppid=1,command='node')],time.time())
            self.assertLess(time.monotonic()-start,.05)

class AdversarialTests(unittest.TestCase):
    def setUp(self):
        r._alert_runs.clear();r._observation_epoch=None;r._observation_clock=None
    def test_metadata_fifo_large_and_ancestor_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);r.os.mkfifo(root/'.git')
            with self.assertRaises(ValueError):r.project_identity(str(root))
            (root/'.git').unlink();(root/'.git').write_bytes(b'x'*8193)
            with self.assertRaises(ValueError):r.project_identity(str(root))
            (root/'.git').unlink();p=root
            for n in range(65):p=p/'d';p.mkdir()
            with self.assertRaises(ValueError):r.project_identity(str(p))
    def test_stream_limit_and_timeout_reap(self):
        with self.assertRaises(ValueError):r.bounded_command([r.sys.executable,'-c','import os;os.write(1,b"x"*2000000)'],stdout_limit=1000)
        start=time.monotonic()
        with self.assertRaises(r.subprocess.TimeoutExpired):r.bounded_command([r.sys.executable,'-c','import time;time.sleep(10)'],timeout=.05)
        self.assertLess(time.monotonic()-start,.5)
    def test_mixed_and_null_windows(self):
        rows=[dict(pid=i,start='a',cpu=10,cpu_status='measured',rss_bytes=1,interval_start=i,interval_end=i+1) for i in [1,2]]
        projects=r.build_projects(rows,[],{})
        self.assertFalse(projects[0]['intervals_equal']);self.assertEqual(projects[0]['own_cpu'],20)
        for row in rows:row['cpu_status']='fallback'
        self.assertIsNone(r.build_projects(rows,[],{})[0]['own_cpu'])
    def test_persistence_corruption_restart_and_concurrency(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(r,'STATE',Path(tmp)):
            settings=dict(r.DEFAULT_ALERT_SETTINGS,age_seconds=120)
            r.save_alert_preferences(dict(settings=settings,suppressions=[dict(id='i',episode='e',mode='snooze',until=1000)]))
            self.assertEqual(r.load_alert_preferences()['settings'],settings)
            self.assertEqual((Path(tmp)/'alert-preferences.json').stat().st_mode&0o777,0o600)
            for invalid in [dict(settings=dict(settings,version=2)),dict(settings=dict(settings,low_cpu_percent=float('nan'))),dict(settings=settings,suppressions=[{}])]:
                with self.assertRaises(ValueError):r.save_alert_preferences(invalid)
            (Path(tmp)/'alert-preferences.json').write_text('{}')
            self.assertIsNotNone(r.load_alert_preferences()['warning'])
    def test_origin_dedup_budget_and_single_stalled_worker(self):
        rows=[dict(pid=1000+i,start='s',cpu=i,uid=r.os.getuid(),ppid=1,command='node',rss_bytes=1) for i in range(600)]
        gate=r.threading.Event();calls=[]
        def worker(selected,now):calls.append(selected);gate.wait(1)
        with patch.object(r,'_origin_worker',side_effect=worker):
            r._origin_thread=None;r._origin_cache.clear()
            start=time.monotonic();origins,coverage=r.collect_origins(rows+rows,100)
            for _ in range(10):r.collect_origins(rows,100)
            self.assertLess(time.monotonic()-start,.05)
            self.assertEqual(len(calls),1);self.assertEqual(len(calls[0]),64)
            self.assertTrue(coverage['truncated']);self.assertEqual(len(origins),600)
            gate.set();r._origin_thread.join()
    def test_snapshot_never_falls_back_to_cwd(self):
        with patch.object(r,'cwd_for',side_effect=AssertionError('synchronous cwd')),patch.object(r,'cache_working_directories',side_effect=AssertionError('synchronous cwd')):
            row=dict(pid=999999,ppid=1,pgid=999999,start='s',cpu=0,rss_bytes=1,uid=r.os.getuid(),age_seconds=0,command='claude',tty='?',state='S',activity='unknown')
            self.assertEqual(r.agent_sessions([row],cached_only=True)[0]['cwd'],'Desconocido')
    def test_busy_child_prevents_forgotten_and_stale_project_cpu(self):
        settings=dict(r.DEFAULT_ALERT_SETTINGS,low_cpu_seconds=15)
        row=dict(pid=99,start='s',_alert_eligible=True,_busy_descendants=True,age_seconds=100000,cpu=0,cpu_status='measured',interval_start=100,interval_end=116,observed_seconds=16,rss_bytes=1)
        r._observation_baseline=100
        alerts=r.evaluate_alerts([row],[],settings,116,116)
        self.assertEqual(alerts[0]['kind'],'low_cpu')
        row.update(interval_start=1,interval_end=100,measured_at=100)
        self.assertIsNone(r.build_projects([row],[],{})[0]['own_cpu'])
    def test_pid_reuse_rejected_after_lsof_and_negative_cache(self):
        row=dict(pid=123,start='old',command='node',uid=r.os.getuid(),ppid=1,cpu=1)
        output='p123\0n/tmp\0'
        with patch.object(r,'bounded_command',side_effect=[output,'']),patch.object(r,'project_identity',side_effect=AssertionError('reused PID must not resolve')):
            r._origin_worker([row],100)
        self.assertEqual(r._origin_cache[(123,'old')][1]['status'],'unknown')
        with patch.object(r,'_origin_worker',side_effect=AssertionError('negative cached')):
            r._origin_thread=None
            _,coverage=r.collect_origins([row],101)
            self.assertEqual(coverage['cached_count'],1)
    def test_nested_agent_does_not_inherit_outer_and_vm_shared(self):
        rows=[dict(pid=1,start='a',command='claude',uid=r.os.getuid(),ppid=0,cpu=1),dict(pid=2,start='b',command='claude',uid=r.os.getuid(),ppid=1,cpu=1),dict(pid=3,start='c',command='Virtualization.VirtualMachine',uid=r.os.getuid(),ppid=1,cpu=1)]
        origin=dict(status='known',cwd='/tmp',canonical_path='/tmp',project_id='path:/tmp',display_name='/tmp',source='cwd:lsof',observed_at=100,reason=None)
        with patch.object(r,'_origin_worker'):
            r._origin_cache.clear();r._origin_cache[(1,'a')]=(100,origin)
            origins,_=r.collect_origins(rows,100)
            self.assertEqual(origins[(2,'b')]['status'],'unknown')
            self.assertEqual(origins[(3,'c')]['status'],'shared')
    def test_gap_sleep_overlap_and_missing_reset(self):
        settings=dict(r.DEFAULT_ALERT_SETTINGS,low_cpu_seconds=15)
        def row(a,b,**kw):return dict(pid=88,start='s',_alert_eligible=True,age_seconds=100000,cpu=0,cpu_status='measured',interval_start=a,interval_end=b,observed_seconds=b-a,**kw)
        r._observation_baseline=100
        r.evaluate_alerts([row(100,110)],[],settings,110,110)
        r.evaluate_alerts([row(105,115)],[],settings,115,115)
        self.assertFalse(r._alert_runs)
        r.evaluate_alerts([row(115,200)],[],settings,200,200)
        self.assertFalse(r._alert_runs)
        r.evaluate_alerts([row(200,210)],[],settings,210,210)
        r.evaluate_alerts([],[],settings,211,211)
        self.assertFalse(r._alert_runs)
    def test_docker_review_separate_domain_ack(self):
        inventory=dict(status='ready',context='local',measured_at=100000,containers=[dict(id='c',name='db',state='exited',finished_at='1970-01-01T00:00:01Z')],images=[dict(id='image',created_at='yesterday')])
        alerts=r.observe_alerts([],[],r.DEFAULT_ALERT_SETTINGS,100000,100000,None,inventory)
        self.assertEqual(len(alerts),2);self.assertTrue(all(a['identity'] is None for a in alerts))
        a=alerts[0];r.acknowledge_alert(dict(id=a['id'],episode=a['episode'],mode='acknowledge'))
        alerts=r.observe_alerts([],[],r.DEFAULT_ALERT_SETTINGS,100001,100001,None,inventory)
        self.assertEqual(len(alerts),1)
        self.assertEqual(r.docker_review_alerts(inventory,dict(r.DEFAULT_ALERT_SETTINGS,enabled=False),100000),[])
    def test_concurrent_settings_and_ack_preserve_both(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(r,'STATE',Path(tmp)):
            r._alert_current['alert']=dict(id='alert',episode='episode')
            def settings():r.update_alert_preferences(dict(settings=dict(r.DEFAULT_ALERT_SETTINGS,age_seconds=120)))
            def ack():r.acknowledge_alert(dict(id='alert',episode='episode',mode='snooze',seconds=3600))
            threads=[r.threading.Thread(target=f) for f in [settings,ack]]
            for t in threads:t.start()
            for t in threads:t.join()
            saved=json.loads((Path(tmp)/'alert-preferences.json').read_text())
            self.assertEqual(saved['settings']['age_seconds'],120);self.assertEqual(saved['suppressions'][0]['id'],'alert')
    def test_snooze_across_epoch_and_docker_expiry(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(r,'STATE',Path(tmp)):
            settings=dict(r.DEFAULT_ALERT_SETTINGS,low_cpu_seconds=15)
            def row(a,b):return dict(pid=9,start='s',_alert_eligible=True,cpu=0,cpu_status='measured',interval_start=a,interval_end=b,observed_seconds=b-a,age_seconds=100000)
            epoch='11111111-1111-4111-8111-111111111111'
            r.observe_alerts([row(90,100)],[],settings,100,100,epoch)
            r.observe_alerts([row(100,108)],[],settings,108,108,epoch)
            alert=r.observe_alerts([row(108,116)],[],settings,116,116,epoch)[0]
            r.save_alert_preferences(dict(settings=settings,suppressions=[dict(id=alert['id'],episode=alert['episode'],mode='snooze',until=10000)]))
            epoch='22222222-2222-4222-8222-222222222222'
            r.observe_alerts([row(116,120)],[],settings,120,120,epoch)
            r.observe_alerts([row(120,128)],[],settings,128,128,epoch)
            self.assertEqual(r.observe_alerts([row(128,136)],[],settings,136,136,epoch),[])
            inv=dict(status='ready',context='local',measured_at=10000,containers=[dict(id='c',name='db',state='running',cpu_percent=0,stats_measured_at=10000)],images=[])
            alert=r.docker_review_alerts(inv,settings,10000)[0]
            r.save_alert_preferences(dict(settings=settings,suppressions=[dict(id=alert['id'],episode=alert['episode'],mode='snooze',until=10001)]))
            self.assertEqual(r.observe_alerts([],[],settings,10002,10002,None,inv),[])
            inv['measured_at']=10010;inv['containers'][0]['stats_measured_at']=10010
            self.assertEqual(len(r.observe_alerts([],[],settings,10010,10010,None,inv)),1)
    def test_origin_refresh_retains_recent_evidence_without_identity_reuse(self):
        row=dict(pid=456,start='same',command='node',uid=r.os.getuid(),ppid=1,cpu=10,rss_bytes=1)
        origin=dict(status='known',cwd='/previous',canonical_path='/previous',project_id='path:/previous',display_name='/previous',source='cwd:lsof',observed_at=100,reason=None)
        gate=r.threading.Event()
        def stalled(*args):gate.wait(1)
        r._origin_thread=None;r._origin_cache.clear();r._origin_cache[(456,'same')]=(100,origin)
        try:
            with patch.object(r,'_origin_worker',side_effect=stalled):
                origins,_=r.collect_origins([row],161)
                retained=origins[(456,'same')]
                self.assertEqual(retained['status'],'known')
                self.assertEqual(retained['observed_at'],100)
                self.assertEqual(retained['reason'],'Carpeta anterior; actualización pendiente')
                self.assertIn('Carpeta anterior; actualización pendiente',r.build_projects([row],[],origins)[0]['limitations'])
                self.assertIsNone(origin['reason'])
                expired,_=r.collect_origins([row],221)
                self.assertEqual(expired[(456,'same')]['status'],'unknown')
                new=dict(origin,cwd='/new',canonical_path='/new',project_id='path:/new',display_name='/new',observed_at=222)
                with r._resource_lock:r._origin_cache[(456,'same')]=(222,new)
                refreshed,_=r.collect_origins([row],222)
                self.assertEqual(refreshed[(456,'same')]['project_id'],'path:/new')
                with r._resource_lock:r._origin_cache[(456,'same')]=(222,r._unknown_origin('Consulta fallida.'))
                failed,_=r.collect_origins([row],222)
                self.assertEqual(failed[(456,'same')]['status'],'unknown')
                reused,_=r.collect_origins([dict(row,start='reused')],222)
                self.assertEqual(reused[(456,'reused')]['status'],'unknown')
        finally:
            gate.set();r._origin_thread.join()
