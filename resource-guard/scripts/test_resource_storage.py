import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
import resource_storage as s


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.base=Path(self.temp.name).resolve()
        self.root=self.base/'root';self.root.mkdir()
        self.service=s.StorageService({'test':self.root},self.base/'state',lambda:None,None)
    def tearDown(self):
        if getattr(self.service,'_worker',None):self.service._worker.join(5)
        self.temp.cleanup()
    def scan(self,roots=None,categories=None):
        handle=self.service.start_scan(roots or ['test'],categories or ['folders','development','worktrees'])
        for _ in range(1000):
            result=self.service.scan(handle['scan_id'])
            if result['state'] not in ('queued','running'):return result
            time.sleep(.005)
        self.fail('worker did not finish')
    def test_async_poll_cancel_busy(self):
        import threading
        gate=threading.Event(); entered=threading.Event()
        original=self.service._walk
        def blocked(*args,**kwargs):entered.set();gate.wait(2);return original(*args,**kwargs)
        with patch.object(self.service,'_walk',side_effect=blocked):
            handle=self.service.start_scan(['test'],['folders']);self.assertTrue(entered.wait(1))
            started=time.monotonic();self.service.scan(handle['scan_id']);self.service.cancel_scan(handle['scan_id'])
            self.assertLess(time.monotonic()-started,.1)
            with self.assertRaises(s.StorageError) as cm:self.service.start_scan(['test'],['folders'])
            self.assertEqual(cm.exception.status,409);gate.set();self.service._worker.join(3)
        self.assertEqual(self.service.scan(handle['scan_id'])['state'],'cancelled')
    def test_actual_allocated_sparse_hardlinks_symlink_and_expansion(self):
        project=self.root/'project';project.mkdir();(project/'package.json').write_text('{}')
        generated=project/'node_modules';generated.mkdir();f=generated/'file';f.write_bytes(b'x'*8192)
        os.link(f,generated/'alias')
        with (generated/'sparse').open('wb') as out:out.truncate(1024*1024)
        outside=self.base/'outside';outside.mkdir();(outside/'secret').write_bytes(b'x'*10000)
        (generated/'escape').symlink_to(outside,target_is_directory=True)
        result=self.scan();rows={o['path']:o for o in result['objects']}
        row=rows[str(generated)];self.assertEqual(row['kind'],'generated')
        expected=sum(p.lstat().st_blocks*512 for p in [generated,f,generated/'sparse',generated/'escape'])
        self.assertEqual(row['allocated_bytes'],expected)
        self.assertLess(row['allocated_bytes'],row['apparent_bytes']);self.assertNotIn(str(outside/'secret'),rows)
        self.assertIn('trash_generated',row['supported_operations'])
        expanded=self.scan([rows[str(project)]['id']]);self.assertIn(str(generated),[o['path'] for o in expanded['objects']])
    def test_history_restart_private_and_no_backfill(self):
        first=self.service.volumes();self.assertTrue(first['samples']);self.assertTrue(first['roots'])
        file=self.base/'state'/'history.json';self.assertEqual(file.stat().st_mode&0o777,0o600)
        self.assertEqual(file.parent.stat().st_mode&0o777,0o700)
        restarted=s.StorageService({'test':self.root},self.base/'state',lambda:None,None)
        second=restarted.volumes();self.assertEqual(len(second['samples']),len(first['samples'])+1)
        self.assertTrue(second['samples'][-1]['break_before'])
        file.write_text('{broken');restarted=s.StorageService({'test':self.root},file.parent,lambda:None,None)
        self.assertIn('history', ' '.join(restarted.volumes()['warnings']).lower())
    def test_budget_fair_discovery_and_partial(self):
        for name in ['a','b']:
            folder=self.root/name;folder.mkdir();(folder/'package.json').write_text('{}')
            cache=folder/'node_modules';cache.mkdir()
            for n in range(20):(cache/str(n)).write_text('x')
        with patch.object(s,'MAX_ENTRIES',12):result=self.scan()
        self.assertEqual(result['state'],'partial')
        self.assertTrue(result['coverage']['pending_roots'])
        self.assertTrue({str(self.root/'a'),str(self.root/'b')} <= {o['path'] for o in result['objects']})
    def test_missing_root_unavailable_and_schema(self):
        self.service=s.StorageService({'missing':self.root/'missing'},self.base/'state',lambda:None,None)
        result=self.scan(['missing']);self.assertNotEqual(result['coverage']['status'],'complete')
        self.assertIsNone(result['objects'][0]['allocated_bytes'])
        for roots in [['/tmp'],['missing','missing']]:
            with self.assertRaises(s.StorageError):self.service.start_scan(roots,['folders'])
        with self.assertRaises(s.StorageError):self.service.scan(result['scan_id'],True,200)
    def test_large_regular_file_visible_inspect_only_and_replacement_scope_refused(self):
        large=self.root/'device-simulator5558622061216318514.log'
        with large.open('wb') as out:out.truncate(65*1024*1024)
        folder=self.root/'folder';folder.mkdir();(folder/'source').write_text('original')
        result=self.scan();row=next(o for o in result['objects'] if o['path']==str(large))
        self.assertEqual(row['kind'],'file');self.assertEqual(row['apparent_bytes'],65*1024*1024)
        self.assertEqual(row['allocated_bytes'],large.stat().st_blocks*512);self.assertEqual(row['supported_operations'],[])
        scope=next(o for o in result['objects'] if o['path']==str(folder))
        folder.rename(self.root/'old');folder.mkdir();(folder/'replacement').write_text('keep')
        second=self.scan([scope['id']]);self.assertEqual(second['objects'][0]['coverage']['status'],'unavailable')
        self.assertEqual((folder/'replacement').read_text(),'keep')

    def test_temporary_large_log_visible_before_recursive_object_budget(self):
        for number in range(300):(self.root/('ordinary-'+str(number))).touch()
        tree=self.root/'aaa-tree';tree.mkdir()
        for number in range(s.MAX_OBJECTS):(tree/str(number)).mkdir()
        log=self.root/'device-simulator123456.log'
        with log.open('wb') as output:output.truncate(65*1024*1024)
        self.service=s.StorageService({'User temporary tools':self.root},self.base/'state',lambda:None,None)
        scandir=os.scandir
        class OrderedEntries:
            def __init__(self,entries):self.entries=iter(entries)
            def __enter__(self):return self.entries
            def __exit__(self,*args):pass
        def ordered(fd):
            entries=scandir(fd)
            if os.fstat(fd).st_ino!=self.root.stat().st_ino:return entries
            with entries:values=list(entries)
            return OrderedEntries(sorted(values,key=lambda entry:(entry.name.startswith('device-simulator'),entry.name)))
        with patch.object(s.os,'scandir',side_effect=ordered):result=self.scan(['User temporary tools'])
        rows=list(result['objects'])
        while result['next_offset'] is not None:
            result=self.service.scan(result['scan_id'],result['next_offset'],200);rows.extend(result['objects'])
        row=next((row for row in rows if row['path']==str(log)),None)
        self.assertIsNotNone(row)
        self.assertEqual(row['source'],'device_simulator_log');self.assertIn('purge_generated',row['supported_operations'])
        self.assertEqual(row['apparent_bytes'],log.stat().st_size);self.assertEqual(row['allocated_bytes'],log.stat().st_blocks*512)
        self.assertEqual(result['state'],'partial');self.assertIn('Object limit reached',result['coverage']['reasons'])

    def test_pagination_deadline_permission_and_private_persistence_failure(self):
        for number in range(205):(self.root/str(number)).mkdir()
        result=self.scan();self.assertEqual(len(result['objects']),200)
        page=self.service.scan(result['scan_id'],result['next_offset'],200)
        self.assertEqual(page['total_objects'],206);self.assertEqual(len(page['objects']),6)
        with patch.object(s,'MAX_SECONDS',-1):expired=self.scan()
        self.assertEqual(expired['state'],'partial');self.assertIn('Time budget reached',expired['coverage']['reasons'])
        with patch.object(s,'open_directory',side_effect=PermissionError('fixture denied')):denied=self.scan()
        self.assertEqual(denied['objects'][0]['coverage']['status'],'unavailable')
        with patch.object(self.service,'_save_history',side_effect=OSError(28,'No space left on device')):
            self.assertIn('No space left', ' '.join(self.service.volumes()['warnings']))

    def test_docker_local_inventory_remote_refusal_and_unknown_metrics(self):
        calls=[]
        def runner(argv,**kwargs):
            calls.append(argv)
            if 'context' in argv:return '[{"Endpoints":{"docker":{"Host":"unix:///fixture.sock"}}}]'
            return '{"Images":[{"ID":"sha256:fixture"}],"Volumes":[{"Name":"database"}],"BuildCache":[{"ID":"cache"}]}'
        self.service._command_runner=runner
        with patch.object(s.shutil,'which',return_value='/fixture/docker'),patch.dict(os.environ,{'DOCKER_HOST':''}):result=self.scan(categories=['docker'])
        rows=[o for o in result['objects'] if o['kind'].startswith('docker_')]
        self.assertEqual({o['kind'] for o in rows},{'docker_image','docker_volume','docker_cache'})
        self.assertTrue(all(o['allocated_bytes'] is None and not o['supported_operations'] for o in rows))
        self.assertTrue(all('entry_type' in o and 'source' in o for o in result['objects']))
        calls.clear()
        with patch.object(s.shutil,'which',return_value='/fixture/docker'),patch.dict(os.environ,{'DOCKER_HOST':'tcp://remote.invalid:2375'}):remote=self.scan(categories=['docker'])
        self.assertEqual(calls,[]);self.assertEqual(remote['state'],'partial')
        self.assertTrue(any(o['coverage']['status']=='unavailable' for o in remote['objects']))

    def test_git_registered_external_missing_and_opaque(self):
        import subprocess
        repo=self.root/'repo';repo.mkdir()
        def git(*args):return subprocess.check_output(['git','-C',str(repo),*args],stderr=subprocess.DEVNULL).decode()
        git('init');git('config','user.email','test@example.com');git('config','user.name','Test')
        (repo/'file').write_text('hello');git('add','.');git('commit','-m','initial')
        linked=self.base/'external';git('worktree','add','-b','linked',str(linked));git('worktree','lock',str(linked))
        missing=self.base/'missing';git('worktree','add','-b','missing',str(missing));missing.rename(self.base/'moved')
        result=self.scan();worktrees=[o for o in result['objects'] if o['kind']=='worktree']
        self.assertEqual({o['path'] for o in worktrees},{str(repo),str(linked),str(missing)})
        self.assertTrue(next(o for o in worktrees if o['path']==str(linked))['git']['locked'])
        self.assertTrue(all(not o['id'].startswith('/') for o in worktrees))
        self.assertFalse(next(o for o in worktrees if o['path']==str(missing))['git']['exists'])

if __name__=='__main__':unittest.main()
