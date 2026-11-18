"""Bounded, explicit storage observations. No filesystem mutation in this module's inventory path."""
from contextlib import ExitStack, contextmanager
import copy
import datetime
import json
import os
import re
from pathlib import Path
import secrets
import shutil
import selectors
import subprocess
import sys
import stat
import threading
import time

import resource_cleanup_policy as cleanup_policy

MAX_ENTRIES=500000
MAX_OBJECTS=10000
MAX_SECONDS=120
MAX_DEPTH=64
MAX_APPROVAL_BYTES=64*1024*1024
MAX_APPROVAL_ENTRIES=500000
MAINTENANCE_SCAN_SECONDS = 35
MAINTENANCE_SCAN_STEPS = 250000
MAINTENANCE_PLAN_SECONDS = 35
MAINTENANCE_MANIFEST_ENTRIES = 100000
MAINTENANCE_EXECUTE_SECONDS = 70
LARGE_FILE_BYTES=64*1024*1024
CATEGORIES=('folders','development','worktrees','docker')
_ACK_UNSET=object()
PURGE_GENERATED_CONFIRMATION = "Permanently delete selected generated items without Trash"
GENERATED={'node_modules','.next','.nuxt','.expo','.turbo','dist','build','coverage','__pycache__','.venv','venv','target'}
MARKERS={'package.json','pyproject.toml','Cargo.toml','go.mod','Package.swift','pom.xml','.git','requirements.txt'}
FLAGS=os.O_RDONLY|os.O_DIRECTORY|getattr(os,'O_NOFOLLOW',0)


def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
def opaque():return secrets.token_urlsafe(24)
def coverage(status='complete',processed=0,pending=None,reasons=None,skipped=0,truncated=False):
    return dict(status=status,processed_entries=processed,pending_roots=pending or [],skipped_count=skipped,reasons=(reasons or [])[:32],truncated=truncated)


class StorageError(Exception):
    def __init__(self,status,message,**details):super().__init__(message);self.status=status;self.details=details


class MaintenanceGuard:
    def __init__(self, service, context, seconds, *, plan_id=None, cancelled=None, deadline=None):
        self.service = service
        self.context = context
        self.plan_id = plan_id
        self.cancelled = cancelled
        self.deadline = time.monotonic() + seconds
        if deadline is not None:
            self.deadline = min(self.deadline, deadline)
        self.run = cleanup_policy.read_intent(service._maintenance_state, uid=service._maintenance_uid)
        self.check()

    @property
    def approval(self):
        return self.context.document

    def check(self, *, reload_intent=False):
        if self.cancelled is not None and self.cancelled():
            raise OSError("Cancelled by user")
        if reload_intent:
            self.run = cleanup_policy.read_intent(self.service._maintenance_state, uid=self.service._maintenance_uid)
        cleanup_policy.check_approval(self.context)
        observed_at = time.monotonic()
        now = self.service._maintenance_clock()
        closing = cleanup_policy.eligible(self.approval, self.run, now=now, plan_id=self.plan_id)
        self.deadline = min(self.deadline, observed_at + (closing - now).total_seconds())
        self.remaining()

    def remaining(self):
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            raise OSError("Maintenance deadline reached")
        return remaining

    def probes(self):
        self.check(reload_intent=True)
        capacity = self.service._capacity_check
        backup = self.service._backup_check
        available = capacity(self.remaining()) if capacity else None
        decision = available.get("decision") if isinstance(available, dict) else None
        if decision != "allow" or available.get("can_start") is not True:
            reason = "capacity_defer" if decision == "defer" else "capacity_unknown"
            raise cleanup_policy.PolicyError(reason)
        sampled = backup(self.remaining()) if backup else None
        status = sampled.get("status") if isinstance(sampled, dict) else None
        if status != "inactive":
            reason = "backup_active" if status == "active" else "backup_unknown"
            raise cleanup_policy.PolicyError(reason)
        self.check(reload_intent=True)

    def matches(self, selection):
        return all(self.approval[key] == selection[key] for key in ("generation", "path", "parent", "digest"))

    def bind(self, parent):
        cleanup_policy.bind_parent(self.approval, parent, markers=MARKERS)
        try:
            cleanup_policy.check_directory_path(parent, Path(self.approval["path"]).parent)
        except OSError as exc:
            raise cleanup_policy.PolicyError("parent_changed") from exc

    def child(self, parent, name):
        child = cleanup_policy.open_child(parent, name, uid=self.service._maintenance_uid,
                                          generated=GENERATED, deadline=self.deadline)
        if child is not None:
            try:
                cleanup_policy.check_directory_path(child, Path(self.approval["path"]))
                self.remaining()
            except BaseException:
                os.close(child)
                raise
        return child



def default_roots():
    home=Path.home()
    roots={'Home':home,'Development SaaS':home/'Docs/SaaS','Development Sites':home/'Docs/Sites',
           'Developer storage':home/'Library/Developer','User caches':home/'Library/Caches',
           'npm cache':home/'.npm','Bun cache':home/'.bun','uv cache':home/'.cache/uv',
           'pnpm storage':home/'Library/pnpm','Codex worktrees':home/'.codex/worktrees',
           'Development Code':home/'Docs/Code','Development Workspaces':home/'Docs/Workspaces',
           'Development Projects':home/'Projects','Development Developer':home/'Developer','Claude temporary worktrees':Path('/private/tmp')/f'claude-{os.getuid()}',
           'Docker backing disk':home/'Library/Containers/com.docker.docker/Data/vms/0/data/Docker.raw'}
    # Darwin returns this user's directory; never enumerate other /var/folders users.
    try:
        import subprocess
        temp=subprocess.check_output(['getconf','DARWIN_USER_TEMP_DIR'],timeout=2,text=True).strip()
        candidate=Path(os.path.realpath(temp)).parent/'X/com.google.Chrome.code_sign_clone'
        parent=candidate.parent.parent
        if str(parent).startswith('/private/var/folders/') and parent.stat().st_uid==os.getuid():
            roots['Chrome signing clones (inspect only)']=candidate
            roots['User temporary tools']=Path(os.path.realpath(temp))
    except (OSError,ValueError,subprocess.SubprocessError):pass
    return roots


def open_directory(path):
    """Hold each absolute ancestor and refuse symlinks, including substituted parents."""
    parts=Path(path).parts
    if not parts or parts[0]!='/':raise OSError('Absolute server scope required')
    fd=os.open('/',FLAGS)
    try:
        for part in parts[1:]:
            child=os.open(part,FLAGS,dir_fd=fd);os.close(fd);fd=child
        return fd
    except BaseException:os.close(fd);raise


def bounded_command(argv, timeout=5, env=None, pass_fds=()):
    child=subprocess.Popen(argv,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env,pass_fds=pass_fds)
    selector=selectors.DefaultSelector();output=bytearray();errors=0;deadline=time.monotonic()+timeout
    try:
        for stream in (child.stdout,child.stderr):
            os.set_blocking(stream.fileno(),False);selector.register(stream,selectors.EVENT_READ)
        while selector.get_map():
            remaining=deadline-time.monotonic()
            if remaining<=0:raise TimeoutError('Command deadline exceeded')
            for key,_ in selector.select(min(.1,remaining)):
                chunk=os.read(key.fileobj.fileno(),65536)
                if not chunk:selector.unregister(key.fileobj);continue
                if key.fileobj is child.stdout:
                    if len(output)+len(chunk)>1048576:raise ValueError('Command output truncated')
                    output.extend(chunk)
                else:
                    errors+=len(chunk)
                    if errors>65536:raise ValueError('Command diagnostic truncated')
        child.wait(timeout=max(.001,deadline-time.monotonic()))
        if child.returncode:raise OSError('Command unavailable')
        return output.decode('utf-8','strict')
    finally:
        selector.close()
        if child.poll() is None:
            child.terminate()
            try:child.wait(timeout=.2)
            except subprocess.TimeoutExpired:child.kill();child.wait()
        child.stdout.close();child.stderr.close()


class StorageService:
    def __init__(self,roots,state_dir,process_provider,command_runner, *,
                 maintenance_state=None, home=None, uid=None, clock=None,
                 capacity_check=None, backup_check=None):
        self._lock=threading.RLock();self._history_lock=threading.Lock();self._worker=None;self._accepting=False
        self._scans={};self._catalog={};self._anchors={};self._volumes={};self._histories={};self._warnings=[];self._restart=True
        self._process_provider=process_provider or activity_snapshot;self._command_runner=command_runner or bounded_command
        self.state_dir=Path(state_dir)
        self._maintenance_state = Path(maintenance_state) if maintenance_state is not None else self.state_dir.parent
        self._maintenance_home = Path(home) if home is not None else Path.home()
        self._maintenance_uid = os.geteuid() if uid is None else uid
        self._maintenance_clock = clock or (lambda: datetime.datetime.now(datetime.timezone.utc))
        self._capacity_check, self._backup_check = capacity_check, backup_check
        self._shutting_down = False
        self._created=time.monotonic();self._receipt_inventory=opaque()
        for title,path in roots.items():
            # Configuration is trusted; canonicalize once, never resolve a submitted pathname.
            canonical=os.path.realpath(os.fspath(path));category='development' if any(x in title.lower() for x in ('development','cache','tool','chrome','claude')) else 'folders'
            if 'docker' in title.lower():category='docker'
            self._catalog[opaque()]=dict(id=None,title=str(title)[:512],path=canonical,category=category,protection_reasons=['Observation only; fresh recovery evidence required.'])
        for key,row in self._catalog.items():row['id']=key
        # Friendly configured keys are accepted only internally/tests; HTTP exposes opaque IDs.
        self._configured={key:ident for key,ident in zip(roots,self._catalog)}
        self._initial_ids=list(self._catalog)
        self._load_history()
        self._recovery=Recovery(self)

    def _load_history(self):
        try:
            path=self.state_dir/'history.json'
            parent=open_directory(self.state_dir)
            try:fd=os.open('history.json',os.O_RDONLY|getattr(os,'O_NOFOLLOW',0),dir_fd=parent)
            finally:os.close(parent)
            try:
                info=os.fstat(fd)
                if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or info.st_size>4*1024*1024:raise ValueError('invalid history file')
                value=json.loads(os.read(fd,4*1024*1024+1))
            finally:os.close(fd)
            if set(value)!={'version','histories'} or value['version']!=1 or not isinstance(value['histories'],dict) or len(value['histories'])>16:raise ValueError('invalid history schema')
            for key,rows in value['histories'].items():
                if not isinstance(key,str) or not isinstance(rows,list) or len(rows)>720:raise ValueError('invalid history records')
                for row in rows:
                    if set(row)!={'volume_id','measured_at','available_bytes','total_bytes','break_before'}:raise ValueError('invalid sample')
                    for field in ('available_bytes','total_bytes'):
                        if row[field] is not None and (type(row[field]) is not int or not 0<=row[field]<=2**63-1):raise ValueError('invalid bytes')
                    if not isinstance(row['volume_id'],str) or len(row['volume_id'])>128 or not isinstance(row['measured_at'],str) or len(row['measured_at'])>64 or type(row['break_before']) is not bool:raise ValueError('invalid timestamp')
                    stamp=datetime.datetime.fromisoformat(row['measured_at'].replace('Z','+00:00'))
                    if stamp.tzinfo is None:raise ValueError('timestamp lacks UTC offset')
            self._histories=value['histories']
        except FileNotFoundError:pass
        except (OSError,ValueError,TypeError,KeyError):self._warnings.append('History unavailable: corrupt or unreadable persisted samples.')

    def _save_history(self):
        self.state_dir.mkdir(parents=True,exist_ok=True,mode=0o700)
        parent=open_directory(self.state_dir)
        temporary='.history-'+opaque()
        try:
            info=os.fstat(parent)
            if info.st_uid!=os.getuid():raise OSError('Unsafe storage state directory')
            os.fchmod(parent,0o700)
            fd=os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,'O_NOFOLLOW',0),0o600,dir_fd=parent)
            with os.fdopen(fd,'w') as out:
                json.dump(dict(version=1,histories=self._histories),out,separators=(',',':'));out.flush();os.fsync(out.fileno())
            os.replace(temporary,'history.json',src_dir_fd=parent,dst_dir_fd=parent);os.fsync(parent)
        finally:
            try:os.unlink(temporary,dir_fd=parent)
            except FileNotFoundError:pass
            os.close(parent)

    def _volume(self,path):
        probe=Path(path)
        while not probe.exists() and probe.parent!=probe:probe=probe.parent
        try:
            info=probe.stat();fs=os.statvfs(probe);device=info.st_dev
            mount=probe
            while mount.parent!=mount:
                if mount.parent.stat().st_dev!=device:break
                mount=mount.parent
            # Stable opaque volume ID across restart; no capacity aggregation across devices.
            key=str(device)
            previous=self._histories.get(key,[])
            ident=previous[-1]['volume_id'] if previous else opaque()
            return dict(id=ident,mount_path=str(mount),device=device,container_id=None,total_bytes=fs.f_blocks*fs.f_frsize,
                        available_bytes=fs.f_bavail*fs.f_frsize,measured_at=utc(),status='ready',reason=None)
        except OSError:return None

    def volumes(self):
        # No tree walking, process collection, Git, or Docker here.
        with self._history_lock:
            observed={}
            for row in [self._catalog[key] for key in self._initial_ids]:
                vol=self._volume(row['path'])
                if vol:observed.setdefault(str(vol['device']),vol)
                if len(observed)>=16:break
            for key,vol in observed.items():
                history=self._histories.setdefault(key,[]);stamp=vol['measured_at'];broken=self._restart
                if history:
                    delta=(datetime.datetime.fromisoformat(stamp.replace('Z','+00:00'))-datetime.datetime.fromisoformat(history[-1]['measured_at'].replace('Z','+00:00'))).total_seconds()
                    broken=broken or delta<0 or delta>90 or history[-1]['available_bytes'] is None
                history.append(dict(volume_id=vol['id'],measured_at=stamp,available_bytes=vol['available_bytes'],total_bytes=vol['total_bytes'],break_before=broken));del history[:-720]
            self._histories=dict(list(self._histories.items())[-16:]);self._restart=False
            try:self._save_history()
            except OSError as exc:
                message='History persistence failed: '+str(exc)[:300]
                if message not in self._warnings:self._warnings.append(message)
            with self._lock:
                self._volumes=observed
                result=dict(volumes=list(observed.values()),samples=[sample for rows in self._histories.values() for sample in rows],
                            roots=[self._catalog[key] for key in self._initial_ids],categories=list(CATEGORIES),warnings=(self._warnings[-32:]+self._recovery.notices())[-32:])
            return copy.deepcopy(result)

    def _resolve(self,root_id):return self._configured.get(root_id,root_id)

    def start_scan(self,root_ids,categories):
        if not isinstance(root_ids,list) or len(root_ids)>32 or not all(isinstance(i,str) for i in root_ids) or len(set(root_ids))!=len(root_ids):raise StorageError(400,'Invalid root IDs')
        if not isinstance(categories,list) or not all(isinstance(c,str) for c in categories) or not categories or len(categories)>4 or len(set(categories))!=len(categories) or any(c not in CATEGORIES for c in categories):raise StorageError(400,'Invalid categories')
        with self._lock:
            ids=[self._resolve(i) for i in root_ids] if root_ids else self._initial_ids[:32]
            if any(i not in self._catalog for i in ids):raise StorageError(400,'Unknown server-issued root ID')
            return self._queue_scan(ids, self._run_scan, ids, categories)

    def shutdown(self):
        with self._recovery._accept_lock, self._lock:
            self._shutting_down = True
            for item in self._scans.values():
                item["_cancel"].set()
            for operation in self._recovery.operations.values():
                if operation["state"] in ("queued", "running"):
                    operation["_cancel"] = True
            worker = self._worker
        if worker is not None:
            worker.join()

    def _check_idle(self):
        if self._shutting_down or self._accepting or self._worker and self._worker.is_alive():
            active = next((item for item in self._scans.values() if item["state"] in ("queued", "running")), None)
            raise StorageError(409, "A storage job is already active", scan_id=active["scan_id"] if active else None)

    def _queue_scan(self, pending, worker, *args, maintenance=False):
        self._check_idle()
        ident = opaque()
        item = dict(scan_id=ident, state="queued", started_at=utc(), finished_at=None,
                    current_root=None, coverage=coverage("partial", pending=pending), total_objects=0,
                    objects=[], offset=0, next_offset=None, error=None,
                    _created=time.monotonic(), _cancel=threading.Event(), _scheduled_scan=maintenance)
        self._scans = {key: old for key, old in self._scans.items() if time.monotonic() - old["_created"] < 1800}
        self._scans = dict(list(self._scans.items())[-1:])
        self._scans[ident] = item
        response = self._page(item, 0, 200)
        self._worker = threading.Thread(target=worker, args=(ident, *args), daemon=True, name="resource-storage")
        self._worker.start()
        return response

    @contextmanager
    def _maintenance_guard(self, seconds, **options):
        with cleanup_policy.read_approval(self._maintenance_state, home=self._maintenance_home,
                                          uid=self._maintenance_uid, generated=GENERATED) as context:
            if context is None:
                raise cleanup_policy.PolicyError("disabled")
            yield MaintenanceGuard(self, context, seconds, **options)

    def start_maintenance_scan(self):
        with self._lock:
            self._check_idle()
            if self._recovery.corrupt:
                raise StorageError(409, self._recovery.corrupt, reason="invalid_state")
        started = time.monotonic()
        try:
            with self._maintenance_guard(MAINTENANCE_SCAN_SECONDS, deadline=started + MAINTENANCE_SCAN_SECONDS) as guard:
                with self._lock:
                    return self._queue_scan([guard.approval["path"]], self._run_maintenance_scan,
                                            guard.approval["digest"], guard.deadline, maintenance=True)
        except cleanup_policy.PolicyError as exc:
            raise StorageError(409, str(exc), reason=exc.code) from exc
        except OSError as exc:
            raise StorageError(409, str(exc)) from exc

    def _run_maintenance_scan(self, ident, digest, deadline):
        with self._lock:
            item = self._scans[ident]
            item["state"] = "running"
        ctx = dict(item=item, rows={}, positions={}, entries=0, scope_entries=0,
                   scope_budget=MAINTENANCE_SCAN_STEPS, seen=set(), identities={},
                   reasons=set(), pending=set(), skipped=0, categories=(), single_target=True)
        try:
            with self._maintenance_guard(MAINTENANCE_SCAN_SECONDS, deadline=deadline,
                                         cancelled=item["_cancel"].is_set) as guard:
                if guard.approval["digest"] != digest:
                    raise cleanup_policy.PolicyError("disabled")
                guard.probes()
                path = Path(guard.approval["path"])
                with self._lock:
                    item["current_root"] = str(path)
                parent, chain = open_chain(path.parent)
                try:
                    guard.bind(parent)
                    child = guard.child(parent, path.name)
                    if child is None:
                        guard.check()
                        self._verify_maintenance_parent(guard, parent, path.parent, chain_key(chain, full_mode=True))
                        with self._lock:
                            item.update(state="absent", finished_at=utc(), current_root=None, coverage=coverage())
                        return
                    try:
                        observed = os.fstat(child)
                        parent_row = self._emit(ctx, self._row(path.parent))
                        parent_row.update(entry_type="directory",
                                          coverage=coverage("partial", reasons=["Project context only"]))
                        self._publish(ctx, parent_row)
                        row = self._emit(ctx, self._row(path, "generated", parent_row["id"]))
                        row.update(source="project_generated", supported_operations=["purge_generated"])
                        ctx.update(device=observed.st_dev, deadline=guard.deadline, phase_guard=guard)
                        _, _, complete = self._walk(ctx, child, path, parent_id=parent_row["id"])
                        guard.check()
                        self._verify_maintenance_parent(guard, parent, path.parent, chain_key(chain, full_mode=True))
                        cleanup_policy.check_directory_path(child, path)
                        current = os.stat(path.name, dir_fd=parent, follow_symlinks=False)
                        if selection_identity(observed) != selection_identity(current):
                            raise OSError("Approved child changed during scan")
                        selection = {key: guard.approval[key] for key in ("generation", "path", "parent", "digest")}
                        selection.update(object_id=row["id"], identity=selection_identity(observed))
                    finally:
                        os.close(child)
                finally:
                    os.close(parent)
                if not complete:
                    row["supported_operations"] = []
                    self._publish(ctx, row)
                with self._lock:
                    item.update(state="complete" if complete else "partial", finished_at=utc(), current_root=None,
                                coverage=coverage("complete" if complete else "partial", ctx["entries"],
                                                  sorted(ctx["pending"])[:32], sorted(ctx["reasons"])[:32],
                                                  ctx["skipped"], not complete))
                    if complete:
                        item["_maintenance"] = selection
        except (OSError, ValueError, TypeError, subprocess.SubprocessError) as exc:
            with self._lock:
                for row in item["objects"]:
                    row["supported_operations"] = []
                item.update(state="cancelled" if item["_cancel"].is_set() else "failed",
                            finished_at=utc(), current_root=None,
                            error=str(exc)[:300], coverage=coverage("partial", ctx["entries"], reasons=[str(exc)[:300]]))

    @staticmethod
    def _verify_maintenance_parent(guard, receiver, parent_path, expected_chain):
        # Verify the actual syscall receiver even if a caller supplied a stale or different fd.
        guard.bind(receiver)
        live, chain = open_chain(parent_path)
        try:
            if chain_key(chain, full_mode=True) != expected_chain or directory_identity(os.fstat(live)) != directory_identity(os.fstat(receiver)):
                raise OSError("Approved parent is no longer linked by its original path")
        finally:
            os.close(live)

    def _maintenance_volumes(self, previous=()):
        path = Path("/System/Volumes/Data")
        try:
            sample = self._volume(path) if path.is_dir() else None
        except OSError:
            sample = None
        if not sample or sample["mount_path"] != str(path):
            return []
        if previous and previous[0]["device"] == sample["device"]:
            sample["id"] = previous[0]["id"]
        return [sample]

    @staticmethod
    def _page(item,offset,limit):
        result={k:copy.deepcopy(v) for k,v in item.items() if not k.startswith('_') and k!='objects'}
        result.update(objects=copy.deepcopy(item['objects'][offset:offset+limit]),offset=offset,next_offset=offset+limit if offset+limit<len(item['objects']) else None,total_objects=len(item['objects']))
        return result

    @staticmethod
    def _pagination(offset,limit):
        if type(offset) is not int or type(limit) is not int or offset<0 or not 1<=limit<=200:raise StorageError(400,'Invalid pagination')

    def _get_scan(self,ident):
        if not isinstance(ident,str):raise StorageError(400,'Invalid scan ID')
        item=self._scans.get(ident)
        if item is None:raise StorageError(404,'Unknown scan')
        if time.monotonic()-item['_created']>1800:raise StorageError(410,'Expired scan')
        return item

    def scan(self,scan_id,offset=0,limit=200):
        self._pagination(offset,limit)
        with self._lock:return self._page(self._get_scan(scan_id),offset,limit)

    def cancel_scan(self,scan_id):
        with self._lock:
            item=self._get_scan(scan_id);item['_cancel'].set();return self._page(item,0,200)

    def _row(self,path,kind='folder',parent_id=None):
        return dict(id=opaque(),kind=kind,entry_type='other',source='filesystem',path=str(path)[:4096],title=Path(path).name[:512] or str(path),parent_id=parent_id,volume_id=None,
                    allocated_bytes=None,apparent_bytes=None,measured_at=utc(),coverage=coverage('partial',reasons=['Not measured yet.']),
                    protection_reasons=['Observation only; recovery evidence is not collected by inventory.'],supported_operations=[],git=None)

    def _emit(self,ctx,row):
        key=row['path'] if row['path'] is not None else row['id']
        if key in ctx['rows']:return ctx['rows'][key]
        if len(ctx['rows'])>=MAX_OBJECTS:
            ctx['reasons'].add('Object limit reached');ctx['pending'].add(row['path']);return None
        ctx['rows'][key]=row
        with self._lock:
            ctx['positions'][row['id']]=len(ctx['item']['objects']);ctx['item']['objects'].append(copy.deepcopy(row))
        return row

    def _publish(self,ctx,row):
        with self._lock:
            index=ctx['positions'].get(row['id'])
            if index is not None:ctx['item']['objects'][index]=copy.deepcopy(row)
            ctx['item']['coverage']=coverage('partial',ctx['entries'],sorted(ctx['pending'])[:32],sorted(ctx['reasons'])[:32],ctx['skipped'],bool(ctx['pending']))

    def _stopped(self,ctx,path):
        guard = ctx.get("phase_guard")
        if guard is not None and ctx["entries"] % 128 == 0:
            guard.check()
            ctx["deadline"] = guard.deadline
        reason=None
        if ctx['item']['_cancel'].is_set():reason='Cancelled by user'
        elif time.monotonic()>ctx['deadline']:reason='Time budget reached'
        elif ctx['entries']>=MAX_ENTRIES:reason='Entry budget reached'
        elif ctx['scope_entries']>=ctx['scope_budget']:reason='Per-root entry budget reached'
        if reason:ctx['reasons'].add(reason);ctx['pending'].add(str(path));return True
        return False

    def _file_row(self,ctx,path,info,parent_id):
        if not stat.S_ISREG(info.st_mode) or info.st_size<LARGE_FILE_BYTES:return
        row=ctx['rows'].get(str(path)) or self._emit(ctx,self._row(path,'file',parent_id))
        if row is None:return
        ctx['identities'][row['id']]=(info.st_dev,info.st_ino)
        row.update(entry_type='regular_file',allocated_bytes=info.st_blocks*512,apparent_bytes=info.st_size,coverage=coverage(),measured_at=utc(),
                   volume_id=next((v['id'] for v in self._volumes.values() if v['device']==info.st_dev),None))
        if re.fullmatch(r'device-simulator[0-9]+\.log',Path(path).name) and any(value['title']=='User temporary tools' and value['path']==str(Path(path).parent) for value in self._catalog.values()):row.update(source='device_simulator_log',kind='generated',supported_operations=['trash_generated','purge_generated'])
        self._publish(ctx,row)

    def _walk(self,ctx,fd,path,depth=0,project=False,parent_id=None):
        inventory = not ctx.get("single_target") or depth == 0
        row = (ctx["rows"].get(str(path)) or self._emit(ctx, self._row(path, parent_id=parent_id))) if inventory else None
        if inventory and row is None:return 0,0,False
        if self._stopped(ctx,path):return 0,0,False
        own=os.fstat(fd);allocated=own.st_blocks*512;apparent=own.st_size;complete=True;local=[]
        if row is not None:
            row["entry_type"] = "directory"
            ctx["identities"][row["id"]] = own.st_dev, own.st_ino
            row["volume_id"] = next((v["id"] for v in self._volumes.values() if v["device"] == own.st_dev), None)
        try:
            names=set()
            # Bounded list only for classification and fair sibling order. scandir is fd-relative.
            with os.scandir(fd) as iterator:
                for entry in iterator:
                    if len(names)>=10000:complete=False;local.append('Directory entry ordering truncated');break
                    if self._stopped(ctx,path):complete=False;break
                    ctx['entries']+=1;ctx['scope_entries']+=1
                    names.add(entry.name)
            project=project or bool(names&MARKERS)
            if project and '.git' in names and 'worktrees' in ctx['categories']:self._git_registry(ctx,path,fd)
            ordered=sorted(names,key=lambda name:(name in GENERATED,name))
            for name in ordered:
                childpath=Path(path)/name
                if self._stopped(ctx,childpath):complete=False;break
                ctx['entries']+=1;ctx['scope_entries']+=1
                if ctx['entries']%128==0 and ctx['item']['_cancel'].is_set():complete=False;break
                if ctx['entries']%512==0:time.sleep(.001)
                try:
                    before=os.stat(name,dir_fd=fd,follow_symlinks=False)
                    if before.st_dev!=ctx['device']:
                        ctx['skipped']+=1;complete=False;local.append('Mount boundary skipped');continue
                    key=(before.st_dev,before.st_ino)
                    if stat.S_ISDIR(before.st_mode):
                        if not ctx.get("single_target"):
                            childrow = ctx["rows"].get(str(childpath)) or self._emit(ctx, self._row(childpath, parent_id=row["id"]))
                            if childrow and project and name in GENERATED:
                                childrow.update(kind="generated", source="project_generated",
                                                supported_operations=["trash_generated", "purge_generated"])
                        if depth>=MAX_DEPTH:
                            complete=False;ctx['pending'].add(str(childpath));local.append('Depth limit reached');continue
                        child=os.open(name,FLAGS,dir_fd=fd)
                        try:
                            after=os.fstat(child)
                            if (after.st_dev,after.st_ino)!=(before.st_dev,before.st_ino):raise OSError('Directory identity changed')
                            a,b,ok=self._walk(ctx,child,childpath,depth+1,project and name not in GENERATED,row["id"] if row else None)
                        finally:os.close(child)
                        allocated+=a;apparent+=b;complete=complete and ok
                    else:
                        if not ctx.get("single_target"):self._file_row(ctx,childpath,before,row["id"])
                        if key not in ctx['seen']:
                            allocated+=before.st_blocks*512;apparent+=before.st_size;ctx['seen'].add(key)
                        if stat.S_ISLNK(before.st_mode):
                            ctx['skipped']+=1;local.append('Symlink measured without following target')
                except OSError as exc:
                    complete=False;ctx['skipped']+=1;local.append(str(exc)[:200]);ctx['pending'].add(str(childpath))
        except OSError as exc:complete=False;local.append(str(exc)[:200])
        if any(value>2**63-1 for value in (allocated,apparent)):
            allocated=apparent=None;complete=False;local.append('Accounting overflow')
        if not complete:
            ctx["reasons"].add("Incomplete folder scopes")
            ctx["pending"].add(str(path))
        if row is not None:
            row.update(allocated_bytes=allocated, apparent_bytes=apparent, measured_at=utc(),
                       coverage=coverage("complete" if complete else "partial", ctx["entries"],
                                         reasons=list(dict.fromkeys(local))[:32]))
            if not complete and row["kind"] == "generated":
                row["supported_operations"] = []
            self._publish(ctx, row)
        return allocated or 0,apparent or 0,complete

    def _discover(self,ctx,fd,path,depth=0,parent_id=None):
        """Expose sibling project scopes before sizing a potentially huge first artifact."""
        if depth>3 or self._stopped(ctx,path):return
        row=ctx['rows'].get(str(path)) or self._emit(ctx,self._row(path,parent_id=parent_id))
        if row is None:return
        try:
            names=[]
            with os.scandir(fd) as entries:
                for entry in entries:
                    if len(names)>=256:ctx['reasons'].add('Shallow discovery truncated');ctx['pending'].add(str(path));break
                    if self._stopped(ctx,path):break
                    ctx['entries']+=1;ctx['scope_entries']+=1
                    if ctx['entries']%512==0:time.sleep(.001)
                    names.append(entry.name)
            project=bool(set(names)&MARKERS)
            if project and '.git' in names and 'worktrees' in ctx['categories']:self._git_registry(ctx,path,fd)
            for name in sorted(names):
                before=os.stat(name,dir_fd=fd,follow_symlinks=False)
                childpath=Path(path)/name
                if not stat.S_ISDIR(before.st_mode):
                    if before.st_dev==ctx['device']:self._file_row(ctx,childpath,before,row['id'])
                    continue
                childrow=self._emit(ctx,self._row(childpath,'generated' if project and name in GENERATED else 'folder',row['id']))
                if childrow:
                    childrow['entry_type']='directory'
                    if childrow['kind']=='generated':childrow.update(source='project_generated',supported_operations=['trash_generated','purge_generated'])
                    ctx['identities'][childrow['id']]=(before.st_dev,before.st_ino)
                if before.st_dev!=ctx['device'] or name in GENERATED or name in {'.git','Library','.Trash'}:continue
                child=os.open(name,FLAGS,dir_fd=fd)
                try:
                    after=os.fstat(child)
                    if (after.st_dev,after.st_ino)!=(before.st_dev,before.st_ino):raise OSError('Discovery identity changed')
                    self._discover(ctx,child,childpath,depth+1,childrow['id'] if childrow else None)
                finally:os.close(child)
        except OSError as exc:ctx['reasons'].add(str(exc)[:200]);ctx['pending'].add(str(path))

    def _command(self,argv,pass_fds=()):
        if not self._command_runner:raise OSError('Command reader unavailable')
        if pass_fds:
            argv=[sys.executable,'-c','import os,sys; os.fchdir(int(sys.argv[1])); os.execvp(sys.argv[2],sys.argv[2:])',str(pass_fds[0]),*argv]
        remaining=min(5,max(.001,getattr(self,'_scan_deadline',time.monotonic()+5)-time.monotonic()))
        return self._command_runner(argv,timeout=remaining,env={**os.environ,'GIT_OPTIONAL_LOCKS':'0','LC_ALL':'C'},pass_fds=pass_fds)

    def _git_registry(self,ctx,path,fd):
        # A tiny Python exec launcher fchdirs the inherited descriptor before Git starts.
        if not self._command_runner:return
        held='.'
        # Verify lexical identity around the read; the command's cwd remains descriptor-bound.
        try:
            before=os.fstat(fd);current=os.stat(path,follow_symlinks=False)
            if (before.st_dev,before.st_ino)!=(current.st_dev,current.st_ino):raise OSError('Repository path changed')
            common=self._command(['git','-C',held,'rev-parse','--git-common-dir'],(fd,)).strip()
            common=os.path.realpath(os.path.join(path,common))
            if common in ctx['git_common']:return
            ctx['git_common'].add(common)
            output=self._command(['git','-C',held,'worktree','list','--porcelain','-z'],(fd,))
            if not isinstance(output,str) or len(output.encode())>1048576:raise ValueError('Git output exceeds limit')
            records=[];record={};malformed=not output.endswith('\0\0')
            for field in output.split('\0'):
                if not field:
                    if record:records.append(record);record={}
                    continue
                name,_,value=field.partition(' ')
                if name=='worktree' and record:records.append(record);record={};malformed=True
                record[name]=value
            if record:records.append(record)
            for index,record in enumerate(records):
                registered=record.get('worktree')
                if not registered or not os.path.isabs(registered) or len(registered)>4096 or registered in ctx['worktrees']:
                    malformed=True
                    invalid=self._row('Invalid Git registry record','worktree');invalid.update(path=None,source='git_registry',title='Invalid or duplicate Git registry record',coverage=coverage('partial',reasons=['Registry record malformed, oversized or duplicated; no path is authorized.']))
                    self._emit(ctx,invalid);continue
                ctx['worktrees'].add(registered)
                exists=os.path.isdir(registered)
                identity=None
                if exists:
                    try:
                        registered_fd=open_directory(registered)
                        try:registered_info=os.fstat(registered_fd);identity=(registered_info.st_dev,registered_info.st_ino)
                        finally:os.close(registered_fd)
                    except OSError:exists=None
                row=ctx['rows'].get(registered) or self._emit(ctx,self._row(registered,'worktree'))
                if row is None:break
                if identity:ctx['identities'][row['id']]=identity
                row.update(kind='worktree',source='git_registry',entry_type='directory' if exists else 'other',supported_operations=['remove_worktree'] if exists and index>0 else []);row['git']=dict(common_dir=common,registered_path=registered,head=record.get('HEAD','')[:128] or None,branch=record.get('branch','')[:512] or None,main=index==0,locked='locked' in record,prunable_reason=record.get('prunable','')[:512] or None,exists=exists,tracked_changes=None,untracked=None,ignored=None,detached='detached' in record,upstream=None,ahead=None,backed_by_remote_ref=None,active=None,process_coverage='partial',checked_at=utc())
                row['protection_reasons']=['Worktree status, remote containment and current activity have not been verified.']
                if not exists:row['coverage']=coverage('unavailable',reasons=['Registered worktree is missing or inaccessible.'])
                self._publish(ctx,row)
            if malformed:ctx['reasons'].add('Git registry output malformed or truncated')
            after=os.stat(path,follow_symlinks=False)
            if (before.st_dev,before.st_ino)!=(after.st_dev,after.st_ino):raise OSError('Repository changed during registry observation')
        except (OSError,ValueError,TypeError,subprocess.SubprocessError) as exc:
            ctx['reasons'].add('Git registry unavailable: '+str(exc)[:160])

    def _docker_inventory(self,ctx):
        def unavailable(reason):
            row=self._row('Docker inventory','docker_cache');row.update(path=None,title='Docker inventory unavailable',coverage=coverage('unavailable',reasons=[reason]),protection_reasons=[reason]);self._emit(ctx,row)
            ctx['reasons'].add(reason)
        if not shutil.which('docker'):return unavailable('Docker CLI unavailable; daemon was not started.')
        endpoint=os.environ.get('DOCKER_HOST')
        try:
            if not endpoint:
                context=json.loads(self._command(['docker','context','inspect']))
                endpoint=context[0]['Endpoints']['docker']['Host']
            if not isinstance(endpoint,str) or not endpoint.startswith('unix://'):return unavailable('Remote or unknown Docker endpoint is not inspected.')
            output=json.loads(self._command(['docker','system','df','-v','--format','{{json .}}']))
            if not isinstance(output,dict):raise ValueError('Detailed machine-readable Docker inventory unavailable')
            groups=(('Images','docker_image'),('Volumes','docker_volume'),('BuildCache','docker_cache'))
            if not all(isinstance(output.get(key),list) for key,_ in groups):raise ValueError('Detailed Docker groups missing')
            for key,kind in groups:
                for value in output[key][:MAX_OBJECTS]:
                    if not isinstance(value,dict):ctx['reasons'].add('Malformed Docker record');continue
                    ident=value.get('ID') or value.get('Name') or value.get('Repository') or 'Unknown Docker record'
                    row=self._row(str(ident),kind);row.update(path=None,title=str(ident)[:512],coverage=coverage('partial',reasons=['Docker logical usage; exclusive host allocation unavailable.']),protection_reasons=['Docker inventory is inspect only; no cleanup is authorized.'])
                    raw=value.get('SizeBytes',value.get('Size'))
                    if kind=='docker_volume' and isinstance(value.get('UsageData'),dict):raw=value['UsageData'].get('Size',raw)
                    if type(raw) is int and 0<=raw<=2**63-1:row['apparent_bytes']=raw
                    elif isinstance(raw,str):
                        match=re.fullmatch(r'([0-9]+(?:\.[0-9]+)?) ?(B|kB|KB|MB|GB|TB|KiB|MiB|GiB|TiB)',raw)
                        if match:
                            unit=match[2];power={'B':0,'kB':1,'KB':1,'MB':2,'GB':3,'TB':4,'KiB':1,'MiB':2,'GiB':3,'TiB':4}[unit]
                            size=int(float(match[1])*((1024 if 'i' in unit else 1000)**power))
                            if size<=2**63-1:row['apparent_bytes']=size
                    ctx['reasons'].add('Docker logical usage is separate from exclusive host allocation')
                    self._emit(ctx,row)
                if len(output[key])>MAX_OBJECTS:ctx['reasons'].add('Docker inventory truncated')
        except (OSError,ValueError,KeyError,IndexError,TypeError,subprocess.SubprocessError) as exc:
            unavailable('Docker usage unavailable: '+str(exc)[:200])

    def _run_scan(self,ident,ids,categories):
        with self._lock:item=self._scans[ident];item['state']='running'
        ctx=dict(item=item,rows={},positions={},entries=0,scope_entries=0,scope_budget=max(1,MAX_ENTRIES//max(1,len(ids))),deadline=time.monotonic()+MAX_SECONDS,seen=set(),identities={},reasons=set(),pending=set(),skipped=0,device=None,categories=categories,git_common=set(),worktrees=set())
        self._scan_deadline=ctx['deadline']
        try:
            for root_id in ids:
                with self._lock:source=copy.deepcopy(self._catalog[root_id]);item['current_root']=source['path']
                path=Path(source['path']);ctx['scope_entries']=0;ctx['seen']=set()
                row=self._emit(ctx,self._row(path,'docker_disk' if source['category']=='docker' else 'folder'))
                try:
                    if source['category']=='docker':
                        parent=open_directory(path.parent)
                        try:info=os.stat(path.name,dir_fd=parent,follow_symlinks=False)
                        finally:os.close(parent)
                        if not stat.S_ISREG(info.st_mode):raise OSError('Docker backing storage is not a regular file')
                        row.update(entry_type='regular_file',source='docker_backing_disk',allocated_bytes=info.st_blocks*512,apparent_bytes=info.st_size,coverage=coverage(),protection_reasons=['Docker backing disk: inspect only; logical allocation is separate from host capacity.']);self._publish(ctx,row);continue
                    fd=open_directory(path)
                    try:
                        identity=os.fstat(fd)
                        if root_id in self._anchors and self._anchors[root_id]!=(identity.st_dev,identity.st_ino):raise OSError('Server-issued scope identity changed')
                        ctx['device']=identity.st_dev
                        if source['title']=='User temporary tools':
                            # Publish bounded direct large files before recursive scopes consume the object budget.
                            with os.scandir(fd) as entries:
                                for number,entry in enumerate(entries):
                                    if number>=10000:
                                        ctx['reasons'].add('Direct file discovery truncated');ctx['pending'].add(str(path));break
                                    if self._stopped(ctx,path):break
                                    ctx['entries']+=1;ctx['scope_entries']+=1
                                    if ctx['entries']%512==0:time.sleep(.001)
                                    try:
                                        info=os.stat(entry.name,dir_fd=fd,follow_symlinks=False)
                                        if info.st_dev==ctx['device']:self._file_row(ctx,path/entry.name,info,row['id'])
                                    except OSError as exc:
                                        ctx['skipped']+=1;ctx['reasons'].add(str(exc)[:200]);ctx['pending'].add(str(path/entry.name))
                        self._discover(ctx,fd,path)
                        self._walk(ctx,fd,path)
                    finally:os.close(fd)
                except OSError as exc:
                    if row:row['coverage']=coverage('unavailable',reasons=[str(exc)[:200]]);self._publish(ctx,row)
                    ctx['reasons'].add('Scope unavailable: '+str(path)[:256]);ctx['pending'].add(str(path))
                if item['_cancel'].is_set():break
            if 'docker' in categories and not item['_cancel'].is_set() and time.monotonic()<ctx['deadline']:self._docker_inventory(ctx)
            # Server-issued expansion IDs retain exact canonical root scopes. No submitted paths.
            with self._lock:
                for row in list(ctx['rows'].values()):
                    if row['path'] is not None and row['kind'] not in {'file','docker_disk','docker_image','docker_cache','docker_volume'} and row['id'] not in self._catalog:
                        if len(self._catalog)>=MAX_OBJECTS:break
                        if row['id'] in ctx['identities']:self._anchors[row['id']]=ctx['identities'][row['id']]
                        self._catalog[row['id']]=dict(id=row['id'],title=row['title'],path=row['path'],category='folders',protection_reasons=row['protection_reasons'])
                state='cancelled' if item['_cancel'].is_set() else ('partial' if ctx['reasons'] or ctx['pending'] else 'complete')
                item.update(state=state,finished_at=utc(),current_root=None,coverage=coverage('complete' if state=='complete' else 'partial',ctx['entries'],sorted(ctx['pending'])[:32],sorted(ctx['reasons'])[:32],ctx['skipped'],bool(ctx['pending'])))
        except Exception as exc:
            with self._lock:item.update(state='failed',finished_at=utc(),current_root=None,error='Storage scan failed: '+type(exc).__name__,coverage=coverage('partial',ctx['entries'],reasons=['Worker failure; observations incomplete.']))

    def create_plan(self,scan_id,object_ids,operation):return self._recovery.create_plan(scan_id,object_ids,operation)
    def execute_plan(self,plan_id,nonce,confirmation,irreversible_acknowledged=_ACK_UNSET):return self._recovery.execute_plan(plan_id,nonce,confirmation,irreversible_acknowledged)
    def operation(self,operation_id):return self._recovery.operation(operation_id)
    def cancel_operation(self,operation_id):return self._recovery.cancel_operation(operation_id)
    def trash_receipts(self,offset=0,limit=200):
        self._pagination(offset,limit)
        return self._recovery.trash_receipts(offset,limit)

    def dispatch(self,method,path,query='',body=None):
        """Single strict transport boundary. Paths are route names, never filesystem targets."""
        import urllib.parse
        if len(query)>2048:raise StorageError(400,'Query too large')
        try:
            values = urllib.parse.parse_qs(query, strict_parsing=True, keep_blank_values=True,
                                          max_num_fields=3, errors="strict") if query else {}
        except (ValueError, UnicodeError):
            raise StorageError(400, "Invalid query")
        if any(len(v)!=1 for v in values.values()):raise StorageError(400,'Duplicate query field')
        def fields(expected):
            if not isinstance(body,dict) or set(body)!=set(expected):raise StorageError(400,'Invalid JSON fields')
        def text(value):
            if not isinstance(value,str) or not value or len(value)>256 or any(ord(c)<32 for c in value):raise StorageError(400,'Invalid identifier')
            return value
        def page(allowed):
            if set(values)-set(allowed):raise StorageError(400,'Unknown query fields')
            answer=[]
            for key,default in [('offset','0'),('limit','200')]:
                value=values.get(key,[default])[0]
                if not value.isascii() or not value.isdecimal() or len(value)>10:raise StorageError(400,'Invalid pagination')
                answer.append(int(value))
            self._pagination(*answer);return answer
        if method=='GET':
            if path == "/api/storage/maintenance/capabilities":
                if values:raise StorageError(400, "Unexpected query")
                return 200, {"maintenance_contract": 1}
            if path=='/api/storage/volumes':
                if values:raise StorageError(400,'Unexpected query')
                return 200,self.volumes()
            if path=='/api/storage/scan':
                offset,limit=page(('id','offset','limit'))
                if 'id' not in values:raise StorageError(400,'Missing scan ID')
                return 200,self.scan(text(values['id'][0]),offset,limit)
            if path=='/api/storage/trash':return 200,self.trash_receipts(*page(('offset','limit')))
            if path=='/api/storage/operation':
                if set(values) == {"plan_id"}:
                    return 200, self._recovery.operation_by_plan(text(values["plan_id"][0]))
                if set(values) != {"id"}:raise StorageError(400, "Invalid operation query")
                return 200, self.operation(text(values["id"][0]))
        elif method=='POST':
            if values:raise StorageError(400,'Unexpected query')
            if path == "/api/storage/maintenance/scan":
                fields(())
                return 202, self.start_maintenance_scan()
            if path=='/api/storage/scans':
                fields(('root_ids','categories'))
                roots=body['root_ids']
                if not isinstance(roots,list) or any(not isinstance(i,str) or i not in self._catalog for i in roots):raise StorageError(400,'Unknown server-issued root ID')
                return 202,self.start_scan(roots,body['categories'])
            if path=='/api/storage/cancel':
                fields(('scan_id',));return 200,self.cancel_scan(text(body['scan_id']))
            if path=='/api/storage/plans':
                fields(('scan_id','object_ids','operation'));text(body['scan_id'])
                ids=body['object_ids'];operation=body['operation']
                if not isinstance(ids,list) or not 1<=len(ids)<=32 or any(not isinstance(i,str) for i in ids) or len(set(ids))!=len(ids):raise StorageError(400,'Invalid selected IDs')
                for ident in ids:text(ident)
                if operation not in ('trash_generated','remove_worktree','purge_receipts','purge_generated'):raise StorageError(400,'Unknown operation')
                return 200,self.create_plan(body['scan_id'],ids,operation)
            if path=='/api/storage/execute':
                if not isinstance(body,dict) or set(body) not in ({'plan_id','nonce','confirmation'},{'plan_id','nonce','confirmation','irreversible_acknowledged'}):raise StorageError(400,'Invalid JSON fields')
                args=(text(body['plan_id']),text(body['nonce']),text(body['confirmation']))
                if 'irreversible_acknowledged' in body:
                    if type(body['irreversible_acknowledged']) is not bool:raise StorageError(400,'Irreversible acknowledgment must be a boolean')
                    return 202,self.execute_plan(*args,body['irreversible_acknowledged'])
                return 202,self.execute_plan(*args)
            if path=='/api/storage/cancel-operation':
                fields(('operation_id',));return 200,self.cancel_operation(text(body['operation_id']))
        raise StorageError(404,'Unknown storage route')

# Recovery shares the observation service's serial worker and server-issued inventory.
import hashlib
import ctypes
import struct

HELPER=Path.home()/'Library/Caches/resource-guard/swift-build/out/Products/Debug/RecursosFileHelper'

def identity(info):
    return dict(device=info.st_dev,inode=info.st_ino,mode=stat.S_IFMT(info.st_mode),permissions=stat.S_IMODE(info.st_mode),flags=getattr(info,'st_flags',0),uid=info.st_uid,nlink=info.st_nlink,size=info.st_size,blocks=info.st_blocks,mtime=info.st_mtime_ns,ctime=info.st_ctime_ns)


def directory_identity(info):
    return info.st_dev, info.st_ino, info.st_mode, info.st_uid


def selection_identity(info):
    return [*directory_identity(info), info.st_ctime_ns]


def open_chain(path):
    parts=Path(path).parts
    if not parts or parts[0]!='/' or any(x in ('.','..') for x in parts):raise OSError('Noncanonical absolute path')
    fd=os.open('/',FLAGS);chain=[]
    try:
        chain.append(identity(os.fstat(fd)))
        for part in parts[1:]:
            before=os.stat(part,dir_fd=fd,follow_symlinks=False)
            child=os.open(part,FLAGS,dir_fd=fd)
            after=os.fstat(child)
            if (before.st_dev,before.st_ino)!=(after.st_dev,after.st_ino):os.close(child);raise OSError('Ancestor identity changed')
            os.close(fd);fd=child;chain.append(identity(after))
        return fd,chain
    except BaseException:os.close(fd);raise


def tree_measure(parent, name, device, limit=MAX_ENTRIES, manifest=None, approved=None,
                 manifest_budget=None, *, deadline=None, guard=None, root_identity=None):
    seen = set()
    count = 0
    deadline = min(deadline, time.monotonic() + MAX_SECONDS) if deadline is not None else time.monotonic() + MAX_SECONDS
    fingerprint = hashlib.sha256()
    def walk(fd,name,depth,relative):
        nonlocal count
        count+=1
        if count>limit or depth>MAX_DEPTH or time.monotonic()>deadline:raise OSError('Recovery measurement incomplete')
        if guard is not None and (count - 1) % 128 == 0:
            guard.check()
        before=os.stat(name,dir_fd=fd,follow_symlinks=False)
        if before.st_dev!=device or before.st_uid!=os.geteuid():raise OSError('Mount boundary or foreign-owned generated content')
        if depth and protected_generated_name(name):raise OSError('Protected repository or credential content inside generated target')
        if stat.S_ISLNK(before.st_mode) and depth==0:raise OSError('Selected generated root is a symlink')
        if not (stat.S_ISDIR(before.st_mode) or stat.S_ISREG(before.st_mode) or stat.S_ISLNK(before.st_mode)):raise OSError('Unsupported generated entry type')
        observed=identity(before)
        if depth == 0 and root_identity is not None and observed != root_identity:
            raise OSError("Approved generated child changed before measurement")
        if approved is not None and approved.get(relative)!=observed:raise OSError('Unapproved or changed descendant preserved: '+relative)
        if manifest is not None:
            cost=sys.getsizeof(relative)+sys.getsizeof(observed)+sum(sys.getsizeof(value) for value in observed.values())+96
            if manifest_budget is not None:
                manifest_budget[0]-=1;manifest_budget[1]-=cost
                if min(manifest_budget)<0:raise OSError('Aggregate approval manifest budget exhausted')
            manifest[relative]=observed
        fingerprint.update(json.dumps([relative,observed],sort_keys=True).encode())
        key=(before.st_dev,before.st_ino)
        blocks,size=(0,0) if key in seen else (before.st_blocks*512,before.st_size);seen.add(key)
        if stat.S_ISDIR(before.st_mode):
            child=os.open(name,FLAGS,dir_fd=fd)
            try:
                if identity(os.fstat(child))!=identity(before):raise OSError('Selected entry changed')
                with os.scandir(child) as entries:
                    for entry in entries:
                        a,b=walk(child,entry.name,depth+1,relative+'/'+entry.name if relative else entry.name);blocks+=a;size+=b
                if identity(os.fstat(child))!=identity(before):raise OSError('Selected directory changed during inspection')
            finally:os.close(child)
        if blocks>2**63-1 or size>2**63-1:raise OSError('Accounting overflow')
        return blocks,size
    allocated,apparent=walk(parent,name,0,'')
    if approved is not None and count!=len(approved):raise OSError('Approved descendants are missing or changed')
    return allocated,apparent,fingerprint.hexdigest()


def protected_generated_name(name):
    name = name.casefold()
    return name=='.git' or name.startswith('.env') or name in {'.npmrc','.yarnrc','.yarnrc.yml','.pypirc','.netrc','.ssh','.aws','.gnupg'}


def purge_entry(parent,name,expected,device,depth=0,budget=None,manifest=None,relative='',own_links=None, *, before_effect=None):
    if budget is None:budget=[0,time.monotonic()+MAX_SECONDS]
    if own_links is None:own_links={}
    if manifest is None:
        manifest={};tree_measure(parent,name,device,manifest=manifest,manifest_budget=[MAX_APPROVAL_ENTRIES,MAX_APPROVAL_BYTES])
    budget[0]+=1
    if depth > MAX_DEPTH or budget[0] > MAX_ENTRIES:
        raise OSError("Purge budget exhausted; partial outcome")
    if time.monotonic() >= budget[1]:
        raise OSError("Purge deadline reached; partial outcome")
    if depth and protected_generated_name(name):raise OSError('Protected descendant preserved: '+relative)
    approved=manifest.get(relative)
    if approved is None:raise OSError('New unapproved descendant preserved: '+relative)
    before=os.stat(name,dir_fd=parent,follow_symlinks=False);observed=identity(before);key=(before.st_dev,before.st_ino)
    adjusted=dict(approved)
    if key in own_links:adjusted.update(nlink=own_links[key][0],ctime=own_links[key][1])
    if observed!=adjusted or before.st_dev!=device:raise OSError('Changed approved descendant preserved: '+relative)
    if depth==0 and observed!=expected:raise OSError('Selected purge root changed')
    if stat.S_ISDIR(before.st_mode):
        fd=os.open(name,FLAGS,dir_fd=parent)
        try:
            if identity(os.fstat(fd))!=adjusted:raise OSError('Purge directory replaced')
            with os.scandir(fd) as entries:
                for entry in entries:
                    child=relative+'/'+entry.name if relative else entry.name
                    purge_entry(fd,entry.name,manifest.get(child),device,depth+1,budget,manifest,child,own_links,before_effect=before_effect)
            if before_effect is not None:before_effect(parent, relative, fd)
            current=identity(os.stat(name,dir_fd=parent,follow_symlinks=False))
            if any(current[field]!=approved[field] for field in ('device','inode','mode','permissions','uid','flags')):raise OSError('Purge directory replaced')
            os.rmdir(name,dir_fd=parent)
        finally:os.close(fd)
    else:
        held=None
        try:
            if stat.S_ISREG(before.st_mode) and before.st_nlink>1:
                held=os.open(name,os.O_RDONLY|getattr(os,'O_NOFOLLOW',0),dir_fd=parent)
                if identity(os.fstat(held))!=adjusted:raise OSError('Hardlink changed before unlink')
            if before_effect is not None:before_effect(parent, relative)
            if identity(os.stat(name,dir_fd=parent,follow_symlinks=False))!=adjusted:raise OSError('Purge entry replaced')
            os.unlink(name,dir_fd=parent)
            if held is not None:
                after=identity(os.fstat(held))
                if after['nlink']!=observed['nlink']-1 or any(after[field]!=approved[field] for field in approved if field not in ('nlink','ctime')):raise OSError('Hardlinked content changed; remaining aliases preserved')
                own_links[key]=(after['nlink'],after['ctime'])
        finally:
            if held is not None:os.close(held)


def git_evidence(path,common,runner):
    reasons=[];result=dict(blocked_reasons=reasons)
    fd=None
    try:
        fd,chain=open_chain(path)
        def run(*args):
            argv=[sys.executable,'-c','import os,sys;os.fchdir(int(sys.argv[1]));os.execvp(sys.argv[2],sys.argv[2:])',str(fd),'git','--no-optional-locks',*args]
            value=runner(argv,timeout=5,env={**os.environ,'GIT_OPTIONAL_LOCKS':'0','LC_ALL':'C'},pass_fds=(fd,))
            if not isinstance(value,str) or len(value.encode())>1048576:raise OSError('Git inspection truncated')
            return value
        actual=run('rev-parse','--git-common-dir').strip();actual=os.path.normpath(os.path.join(path,actual))
        if actual!=common:raise OSError('Shared Git repository changed')
        registry=run('worktree','list','--porcelain','-z')
        if not registry.endswith('\0\0'):raise OSError('Worktree registry truncated')
        records=[]
        for block in registry.split('\0\0'):
            if not block:continue
            record={}
            for line in block.split('\0'):
                key,_,value=line.partition(' ')
                if key in record:raise OSError('Ambiguous registry')
                record[key]=value
            records.append(record)
        selected=[r for r in records if r.get('worktree')==path]
        if len(selected)!=1 or not records or selected[0] is records[0]:raise OSError('Only linked registered worktrees can be removed')
        record=selected[0]
        if 'locked' in record or 'prunable' in record or 'detached' in record:raise OSError('Locked, prunable or detached worktree')
        flags=run('ls-files','-v','-z')
        if not flags or not flags.endswith('\0') or any(len(x)<3 or not x.startswith('H ') for x in flags[:-1].split('\0')):raise OSError('Hidden, sparse or ambiguous Git index flags')
        configs=[]
        for args in (('config','--null','--list'),('config','--local','--null','--list'),('config','--worktree','--null','--list')):
            if '--worktree' in args and not any(v.lower() in ('true','yes','on','1') for values in configs for v in values.get('extensions.worktreeconfig',[])):continue
            data=run(*args)
            if data and not data.endswith('\0'):raise OSError('Git configuration truncated')
            entries={}
            for item in data.rstrip('\0').split('\0') if data else []:
                key,separator,value=item.partition('\n')
                if not key:raise OSError('Ambiguous Git configuration')
                entries.setdefault(key.lower(),[]).append(value if separator else 'true')
            configs.append(entries)
        for values in configs:
            for key in ('core.sparsecheckout','core.sparsecheckoutcone','index.sparse'):
                for value in values.get(key,[]):
                    if value.lower() not in ('false','no','off','0'):raise OSError('Sparse checkout/index configuration or unknown boolean')
        sparse=run('rev-parse','--git-path','info/sparse-checkout').strip()
        sparse=os.path.normpath(os.path.join(path,sparse))
        try:sp,unused=open_chain(Path(sparse).parent)
        except FileNotFoundError:sp=None
        if sp is not None:
            try:
                try:os.stat(Path(sparse).name,dir_fd=sp,follow_symlinks=False)
                except FileNotFoundError:pass
                else:raise OSError('Sparse checkout specification exists')
            finally:os.close(sp)
        if run('status','--porcelain=v1','-z','--untracked-files=all','--ignored'):raise OSError('Tracked, untracked or ignored content exists')
        head=run('rev-parse','--verify','HEAD').strip();branch=run('symbolic-ref','--quiet','HEAD').strip()
        if record.get('HEAD')!=head or record.get('branch')!=branch:raise OSError('Registered HEAD or branch changed')
        upstream=run('rev-parse','--symbolic-full-name','@{upstream}').strip()
        if not upstream.startswith('refs/remotes/') or upstream.endswith('/HEAD'):raise OSError('No concrete remote-tracking upstream')
        ahead=run('rev-list','--count',upstream+'..HEAD').strip()
        if ahead!='0':raise OSError('HEAD is not backed by the known remote-tracking ref')
        if run('merge-base',head,upstream).strip()!=head:raise OSError('HEAD containment unknown')
        refs=run('show-ref');configfd,commonchain=open_chain(common)
        mainfd,mainchain=open_chain(records[0]['worktree']);os.close(mainfd)
        try:
            c=os.open('config',os.O_RDONLY|getattr(os,'O_NOFOLLOW',0),dir_fd=configfd)
            try:
                if os.fstat(c).st_size>1048576:raise OSError('Repository configuration too large')
                config=hashlib.sha256(os.read(c,1048577)).hexdigest()
            finally:os.close(c)
        finally:os.close(configfd)
        result.update(head=head,branch=branch,upstream=upstream,refs=refs,config=config,main=records[0]['worktree'],common=common,chain=chain_key(chain),main_chain=chain_key(mainchain),common_chain=chain_key(commonchain))
    except (OSError,ValueError,KeyError,subprocess.SubprocessError) as exc:reasons.append(str(exc)[:400])
    finally:
        if fd is not None:os.close(fd)
    return result

class LibprocReader:
    """SDK proc_info.h layouts; exact byte counts are required before decoding."""
    def __init__(self):
        self.lib=ctypes.CDLL('/usr/lib/libproc.dylib',use_errno=True)
        self.lib.proc_listpids.argtypes=[ctypes.c_uint32,ctypes.c_uint32,ctypes.c_void_p,ctypes.c_int]
        self.lib.proc_pidinfo.argtypes=[ctypes.c_int,ctypes.c_int,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_int]
    def enumerate(self):
        size=self.lib.proc_listpids(4,os.geteuid(),None,0)
        if size<=0 or size>4*1024*1024:raise OSError('Process enumeration failed')
        size+=4096;buffer=ctypes.create_string_buffer(size)
        count=self.lib.proc_listpids(4,os.geteuid(),buffer,size)
        if count<=0 or count>=size or count%4:raise OSError('Process enumeration truncated')
        values=struct.unpack('='+str(count//4)+'i',buffer.raw[:count]);pids=[p for p in values if p>0]
        if len(set(pids))!=len(pids):raise OSError('Duplicate process enumeration')
        return sorted(pids)
    def info(self,pid,flavor,size):
        buffer=ctypes.create_string_buffer(size)
        if self.lib.proc_pidinfo(pid,flavor,0,buffer,size)!=size:raise OSError('Process identity or cwd unavailable')
        return buffer.raw
    def bsd(self,pid):
        value=self.info(pid,3,136);actual=struct.unpack_from('=I',value,12)[0];uid=struct.unpack_from('=I',value,20)[0]
        sec,usec=struct.unpack_from('=QQ',value,120)
        if actual!=pid or uid!=os.geteuid() or not sec:raise OSError('Process identity changed')
        return uid,f'{sec}.{usec:06d}'
    def cwd(self,pid):
        value=self.info(pid,9,2352);device=struct.unpack_from('=I',value,0)[0];inode=struct.unpack_from('=Q',value,8)[0]
        raw=value[152:1176]
        if b'\0' not in raw:raise OSError('Process cwd truncated')
        path=os.fsdecode(raw.split(b'\0',1)[0])
        if not path.startswith('/') or not inode:raise OSError('Process cwd unresolved')
        return path,device,inode


def activity_snapshot(reader=None, *, deadline=None):
    result=dict(started_at=utc(),finished_at=None,enumeration='failed',scope='all-current-effective-uid-processes',effective_uid=os.geteuid(),processes=[],collector_children=[],reasons=[])
    try:
        reader=reader or LibprocReader();before=reader.enumerate();identities={}
        for pid in before:
            check_deadline(deadline)
            identities[pid]=reader.bsd(pid)
        for pid in before:
            check_deadline(deadline)
            uid,start=identities[pid];path,device,inode=reader.cwd(pid)
            if reader.bsd(pid)!=(uid,start):
                result['enumeration']='changed';raise OSError('Process identity changed around cwd observation')
            result['processes'].append(dict(pid=pid,uid=uid,start=start,executable=None,cwd=path,cwd_device=device,cwd_inode=inode,status='resolved',method='libproc-identity',reason=None))
        after=reader.enumerate();afteridentities={}
        for pid in after:
            check_deadline(deadline)
            afteridentities[pid]=reader.bsd(pid)
        if identities!=afteridentities:result['enumeration']='changed';raise OSError('Process membership or start identity changed')
        result['enumeration']='complete'
    except (OSError,ValueError,OverflowError,struct.error) as exc:result['reasons'].append(str(exc)[:400])
    result['finished_at']=utc();return result


def check_deadline(deadline):
    if deadline is not None and time.monotonic() >= deadline:
        raise OSError("Maintenance deadline reached")


def activity_evidence(provider,path, *, deadline=None):
    for _ in range(3):
        check_deadline(deadline)
        snapshot = provider(deadline=deadline) if deadline is not None and provider is activity_snapshot else provider()
        check_deadline(deadline)
        if isinstance(snapshot,dict) and snapshot.get('enumeration')=='complete':break
    values=[]
    if not isinstance(snapshot,dict) or snapshot.get('enumeration')!='complete' or snapshot.get('scope')!='all-current-effective-uid-processes' or snapshot.get('effective_uid')!=os.geteuid() or snapshot.get('reasons'):raise OSError('Complete current-user process activity unavailable')
    processes=snapshot.get('processes')
    if not isinstance(processes,list) or len(processes)>100000:raise OSError('Invalid process coverage')
    ids=set();target=Path(path);aliases={target};targetfd=None
    try:
        try:targetfd,unused=open_chain(path)
        except NotADirectoryError:
            parent,unused=open_chain(Path(path).parent)
            try:targetfd=os.open(Path(path).name,os.O_RDONLY|getattr(os,'O_NOFOLLOW',0),dir_fd=parent)
            finally:os.close(parent)
        targetinfo=os.fstat(targetfd)
        if sys.platform=='darwin':
            import fcntl
            kernelpath=os.fsdecode(fcntl.fcntl(targetfd,50,b'\0'*1024).split(b'\0',1)[0])
            if not kernelpath.startswith('/'):raise OSError('Selected vnode path unavailable')
            aliases.add(Path(kernelpath))
    finally:
        if targetfd is not None:os.close(targetfd)
    for process in processes:
        check_deadline(deadline)
        if not isinstance(process,dict) or process.get('status')!='resolved' or process.get('uid')!=os.geteuid() or type(process.get('pid')) is not int or process['pid'] in ids or not process.get('start'):raise OSError('Unresolved process identity')
        ids.add(process['pid']);cwd=process.get('cwd')
        if not isinstance(cwd,str) or not cwd.startswith('/') or type(process.get('cwd_device')) is not int or type(process.get('cwd_inode')) is not int:raise OSError('Unknown process cwd')
        # Fresh libproc vnode data already resolves cwd identity, including protected directories.
        # F_GETPATH puts the held target into the same vnode namespace as libproc (APFS firmlinks).
        if (process['cwd_device'],process['cwd_inode'])==(targetinfo.st_dev,targetinfo.st_ino) or any(Path(cwd)==alias or alias in Path(cwd).parents for alias in aliases):raise OSError('A current-user process has cwd inside the selected target')
        values.append((process['pid'],process['uid'],process['start'],cwd,process['cwd_device'],process['cwd_inode']))
    return hashlib.sha256(json.dumps(sorted(values),ensure_ascii=True).encode()).hexdigest()


def helper_path():
    source=Path(__file__).resolve()
    if source.parents[2].name=='Resources':return source.parents[3]/'Helpers/RecursosFileHelper'
    return HELPER


def verified_helper():
    path=helper_path();fd,chain=open_chain(path.parent)
    try:
        before=os.stat(path.name,dir_fd=fd,follow_symlinks=False)
        if not stat.S_ISREG(before.st_mode) or before.st_uid!=os.geteuid() or before.st_mode&0o022 or not before.st_mode&0o111:raise OSError('Native Trash helper is not a verified executable')
        child=os.open(path.name,os.O_RDONLY|getattr(os,'O_NOFOLLOW',0),dir_fd=fd)
        try:
            if identity(os.fstat(child))!=identity(before):raise OSError('Native Trash helper changed')
        finally:os.close(child)
        return str(path),identity(before),chain
    finally:os.close(fd)


def closed_simulator_file(path):
    # lsof no-match is exit 1, no diagnostics and empty output; all other outcomes block.
    child=subprocess.Popen(['/usr/sbin/lsof','-nP','-Fpcfn','--',str(path)],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    try:
        output,errors=child.communicate(timeout=5)
        if len(output)>1048576 or len(errors)>65536 or errors or child.returncode!=1 or output:raise OSError('Exact simulator log is open or closed-handle evidence unavailable')
    except subprocess.TimeoutExpired:
        child.terminate();child.communicate();raise OSError('Exact-file handle inspection timed out')

def chain_key(chain, *, full_mode=False):
    fields = ("device", "inode", "mode", "uid")
    if full_mode:
        return [{key: item[key] for key in (*fields, "permissions")} for item in chain]
    return [{key: item[key] for key in fields} for item in chain]


def same_object(a,b):return all(a[k]==b[k] for k in ('device','inode','mode','permissions','flags','uid','nlink','size','blocks','mtime'))

def _journal_bytes(document):
    return json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode()


def _unique_journal_fields(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate recovery journal key")
    return obj


def _invalid_journal_number(value):
    raise ValueError("Invalid recovery journal number")


def _valid_public_id(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,128}", value) is not None


class Recovery:
    def __init__(self,service):
        self.service=service;self.plans={};self.operations={};self.corrupt=None;self._manifests={};self._accept_lock=threading.Lock();self._planning_lock=threading.Lock()
        self._maintenance_public = {}
        self._load()

    def _read_journal(self):
        try:
            parent, _ = open_chain(self.service.state_dir)
        except FileNotFoundError:
            return None
        try:
            try:
                child = os.open("recovery.json", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
            except FileNotFoundError:
                return None
            with os.fdopen(child, "rb") as handle:
                info = os.fstat(child)
                if (info.st_uid != os.geteuid() or not stat.S_ISREG(info.st_mode)
                        or stat.S_IMODE(info.st_mode) != 0o600 or info.st_nlink != 1 or info.st_size > 1048576):
                    raise OSError("Unsafe recovery journal")
                raw = handle.read(1048577)
                after = os.fstat(child)
                stable = ("st_dev", "st_ino", "st_uid", "st_mode", "st_nlink",
                          "st_size", "st_mtime_ns", "st_ctime_ns")
                if len(raw) != info.st_size or any(getattr(info, key) != getattr(after, key) for key in stable):
                    raise OSError("Recovery journal changed while reading")
        finally:
            os.close(parent)
        value = json.loads(raw, object_pairs_hook=_unique_journal_fields, parse_constant=_invalid_journal_number)
        if not isinstance(value, dict):
            raise ValueError("Malformed recovery journal")
        return value

    def _load(self):
        try:
            document = self._read_journal()
            if document is None:
                return
            version = document.get("version")
            if type(version) is not int:
                raise ValueError("Invalid recovery journal version")
            if version == 2 and set(document) == {"version", "operations", "digest"}:
                payload = {key: document[key] for key in ("version", "operations")}
                if document["digest"] != hashlib.sha256(_journal_bytes(payload)).hexdigest():
                    raise ValueError("Recovery journal checksum mismatch")
            elif version != 1 or set(document) != {"version", "operations"}:
                raise ValueError("Malformed recovery journal envelope")

            operations = document["operations"]
            if not isinstance(operations, dict) or len(operations) > 100:
                raise ValueError("Malformed recovery journal operations")
            plans = set()
            for ident, operation in operations.items():
                self._validate_journal_operation(ident, operation, version, plans)

            self.operations = operations
            reconciled = False
            for operation in operations.values():
                if operation["_kind"] == "scheduled":
                    changed = self._reconcile_maintenance(operation)
                    reconciled = reconciled or changed
                else:
                    self._reconcile_manual(operation)
            if reconciled:
                self._persist()
                if self.corrupt:
                    raise OSError(self.corrupt)
            for ident, operation in operations.items():
                if operation["_kind"] == "scheduled":
                    self._maintenance_public[ident] = self._public(operation)
        except (OSError, ValueError, TypeError, KeyError, IndexError, OverflowError, RecursionError) as exc:
            self.operations = {}
            self._maintenance_public.clear()
            self.corrupt = "Recovery journal unavailable or inconsistent: " + str(exc)[:300]

    def _validate_journal_operation(self, ident, operation, version, plans):
        if not isinstance(operation, dict):
            raise ValueError("Invalid operation journal")
        common = {"operation_id", "state", "results", "volumes_before", "volumes_after",
                  "_plan", "_digest", "_action", "_created", "_cancel", "_targets"}
        action = operation.get("_action")
        targets = operation.get("_targets")
        plan_id = operation.get("_plan")
        if (not common <= operation.keys() or not _valid_public_id(ident) or operation["operation_id"] != ident
                or action not in ("trash_generated", "remove_worktree", "purge_receipts", "purge_generated")
                or operation["state"] not in ("queued", "running", "complete", "partial", "failed", "cancelled")
                or type(operation["_cancel"]) is not bool
                or any(not isinstance(operation[key], list) for key in ("results", "volumes_before", "volumes_after"))
                or not isinstance(operation["_created"], str)
                or not isinstance(operation["_digest"], str) or not re.fullmatch("[a-f0-9]{64}", operation["_digest"])
                or not isinstance(targets, list) or not 1 <= len(targets) <= 32):
            raise ValueError("Invalid operation journal")
        if not _valid_public_id(plan_id) or plan_id in plans:
            raise ValueError("Missing or duplicate recovery plan identity")
        plans.add(plan_id)

        # Version 1 predates scheduled cleanup. Accept only its manual writer's record shape.
        kind = "manual" if version == 1 else operation.get("_kind")
        if kind not in ("manual", "scheduled"):
            raise ValueError("Invalid recovery operation kind")
        allowed = common | ({"_kind"} if version == 2 else set())
        if action == "purge_generated":
            allowed.add("_approval")
        if kind == "scheduled":
            allowed.update(("plan_id", "_maintenance", "effect_status"))
        else:
            allowed.add("error")
        if operation.keys() - allowed:
            raise ValueError("Unexpected recovery fields for operation kind")

        for target in targets:
            self._validate_journal_target(target, kind)
        if action == "purge_generated":
            self._validate_irreversible_approval(operation)
        if version == 1:
            operation["_kind"] = "manual"
        if kind == "scheduled":
            self._validate_maintenance(operation)

    @staticmethod
    def _validate_journal_target(target, kind):
        if not isinstance(target, dict) or not {"object_id", "path", "checkpoint", "reason"} <= target.keys():
            raise ValueError("Invalid target journal")
        evidence, row = target.get("evidence"), target.get("row")
        native = target.get("native_result", {})
        path = target["path"]
        if (not isinstance(evidence, dict) or not isinstance(row, dict) or not isinstance(native, dict)
                or not isinstance(path, str) or row.get("path") != path or evidence.get("path") != path
                or not isinstance(evidence.get("identity"), dict)
                or not _valid_public_id(target["object_id"]) or row.get("id") != target["object_id"]
                or target["checkpoint"] not in ("planned", "stage_intent", "staged_verified", "trash_intent",
                                                "trash_done", "purge_intent", "purge_done", "git_remove_intent",
                                                "git_remove_done", "failed", "partial", "unknown")):
            raise ValueError("Invalid target journal")
        for recorded in (path, target.get("staged_path"), native.get("resulting_path")):
            if recorded is not None and (not isinstance(recorded, str) or not recorded.startswith("/")
                                         or len(recorded) > 4096 or "\0" in recorded):
                raise ValueError("Invalid recorded path")
        if "receipt" in target:
            receipt = target["receipt"]
            if (not isinstance(receipt, dict) or not isinstance(receipt.get("identity"), dict)
                    or not _valid_public_id(receipt.get("receipt_id"))
                    or not isinstance(receipt.get("actual_trash_path"), str)
                    or not receipt["actual_trash_path"].startswith("/") or len(receipt["actual_trash_path"]) > 4096
                    or "\0" in receipt["actual_trash_path"] or "chain" not in receipt
                    or receipt.get("status") not in ("ready", "unavailable", "purged", "unknown")):
                raise ValueError("Invalid receipt journal")
        if kind == "manual":
            fields = {"object_id", "path", "row", "evidence", "checkpoint", "reason", "approval",
                      "execution_activity", "staged_path", "parent_identity", "stage_identity", "staged_identity",
                      "native_result", "receipt"}
            chain = evidence.get("chain")
            chain_fields = {"device", "inode", "uid", "mode"}
            manual_operations = {
                ("generated", "device_simulator_log"): ([], ["trash_generated", "purge_generated"]),
                ("generated", "project_generated"): ([], ["trash_generated", "purge_generated"]),
                ("worktree", "git_registry"): ([], ["remove_worktree"]),
                ("generated", "recursos_receipt"): (["purge_receipts"],),
            }
            classification = (row.get("kind"), row.get("source"))
            if (target.keys() - fields or not isinstance(chain, list) or len(chain) != len(Path(path).parent.parts)
                    or any(not isinstance(item, dict) or set(item) != chain_fields
                           or any(type(value) is not int or value < 0 for value in item.values()) for item in chain)
                    or row.get("supported_operations") not in manual_operations.get(classification, ())):
                raise ValueError("Invalid manual recovery evidence")

    def _reconcile_manual(self, operation):
        if operation["state"] in ("complete", "partial", "failed", "cancelled"):
            return
        for target in operation["_targets"]:
            state = target["checkpoint"]
            if state == "planned":
                target.update(checkpoint="failed", reason="Cancelled at restart before mutation")
            elif state in ("stage_intent", "staged_verified"):
                reconcile_staging(target)
            elif state == "purge_intent":
                try:
                    parent, currentchain = open_chain(Path(target["path"]).parent)
                    try:
                        if chain_key(currentchain) != target["evidence"]["chain"]:
                            raise OSError("Receipt parent changed")
                        try:
                            current = identity(os.stat(Path(target["path"]).name, dir_fd=parent, follow_symlinks=False))
                        except FileNotFoundError:
                            current = None
                    finally:
                        os.close(parent)
                    if current is None:
                        target.update(checkpoint="purge_done", reason=None)
                    elif chain_key([current]) == chain_key([target["evidence"]["identity"]]):
                        target.update(checkpoint="partial", reason="Interrupted purge; existing root requires a fresh review")
                    else:
                        raise OSError("Receipt root was replaced")
                except OSError:
                    target.update(checkpoint="unknown", reason="Receipt path cannot be reconciled")
            elif state == "git_remove_intent":
                reconcile_git(target, self.service._command_runner)
            elif state not in ("trash_done", "purge_done", "git_remove_done", "failed", "partial", "unknown"):
                target.update(checkpoint="unknown", reason="Interrupted external effect; no automatic retry")
        operation["state"] = "partial"
        self._results(operation)

    def _validate_maintenance(self, operation):
        selection = operation["_maintenance"]
        target = operation["_targets"][0]
        evidence = target["evidence"]
        row = target["row"]
        expected_fields = {"generation", "path", "parent", "digest", "object_id", "identity"}
        target_fields = {"object_id", "path", "row", "evidence", "checkpoint", "reason", "approval"}
        if (not isinstance(selection, dict) or set(selection) != expected_fields
                or operation["_action"] != "purge_generated" or len(operation["_targets"]) != 1
                or not _valid_public_id(selection["generation"]) or not _valid_public_id(selection["object_id"])
                or not isinstance(selection["digest"], str) or not re.fullmatch("[a-f0-9]{64}", selection["digest"])
                or operation.get("plan_id") != operation["_plan"]
                or target.get("object_id") != selection["object_id"] or target.get("path") != selection["path"]
                or row.get("id") != selection["object_id"] or row.get("path") != selection["path"]
                or row.get("kind") != "generated" or row.get("source") != "project_generated"
                or row.get("entry_type") != "directory" or evidence.get("path") != selection["path"]
                or row.get("supported_operations") != ["purge_generated"]
                or not target_fields <= target.keys()
                or target.keys() - target_fields - {"execution_activity"}):
            raise ValueError("Invalid scheduled operation journal")
        path = Path(selection["path"])
        if (path.anchor != "/" or str(path) != selection["path"] or ".." in path.parts
                or path.name not in GENERATED or any(ord(character) < 32 for character in selection["path"])):
            raise ValueError("Invalid scheduled target path")

        checked = evidence["identity"]
        chain = evidence["chain"]
        chain_fields = {"device", "inode", "uid", "mode", "permissions"}
        if (not isinstance(chain, list) or len(chain) != len(path.parent.parts)
                or any(not isinstance(item, dict) or set(item) != chain_fields
                       or any(type(value) is not int or value < 0 for value in item.values())
                       or item["mode"] != stat.S_IFDIR for item in chain)):
            raise ValueError("Invalid scheduled parent chain")
        parent = chain[-1]
        tree_digest = evidence.get("tree_digest")
        if (not isinstance(selection["identity"], list)
                or any(type(value) is not int for value in selection["identity"])
                or not isinstance(selection["parent"], dict)
                or any(type(value) is not int or value < 0 for value in selection["parent"].values())
                or any(type(checked[key]) is not int for key in (*chain_fields, "ctime"))
                or checked["mode"] != stat.S_IFDIR or checked["uid"] != parent["uid"]
                or checked["device"] != parent["device"]
                or selection["identity"] != [checked["device"], checked["inode"],
                                      checked["mode"] | checked["permissions"], checked["uid"], checked["ctime"]]
                or selection["parent"] != {key: parent[key] for key in ("device", "inode", "uid")}
                or not isinstance(tree_digest, str) or not re.fullmatch("[a-f0-9]{64}", tree_digest)
                or any(type(evidence.get(key)) is not int or evidence[key] < 0
                       for key in ("allocated_bytes", "apparent_bytes"))):
            raise ValueError("Scheduled journal evidence disagrees with the selected target")
        self._validate_maintenance_checkpoint(operation, target)

    @staticmethod
    def _validate_irreversible_approval(operation):
        approval = operation["_approval"]
        stamp = approval["approved_at"]
        if not isinstance(stamp, str) or not stamp.endswith("Z"):
            raise ValueError("Invalid recovery approval timestamp")
        parsed = datetime.datetime.fromisoformat(stamp[:-1] + "+00:00")
        if parsed.isoformat().replace("+00:00", "Z") != stamp:
            raise ValueError("Invalid recovery approval timestamp")
        agreed = dict(irreversible_acknowledged=True, confirmation=PURGE_GENERATED_CONFIRMATION, approved_at=stamp)
        selected = []
        for target in operation["_targets"]:
            target_approval = target["approval"]
            entry = {key: target[key] for key in ("object_id", "path")}
            selected.append(entry)
            if target_approval["irreversible_acknowledged"] is not True or target_approval != dict(agreed, **entry):
                raise ValueError("Invalid irreversible target approval")
        if approval["irreversible_acknowledged"] is not True or approval != dict(agreed, selected=selected):
            raise ValueError("Invalid irreversible operation approval")

    def _validate_maintenance_checkpoint(self, operation, target):
        state = operation["state"]
        checkpoint = target["checkpoint"]
        reason = target["reason"]
        allowed = {
            "queued": {"planned"},
            "running": {"planned", "failed", "purge_intent", "purge_done", "unknown"},
            "complete": {"purge_done"},
            "partial": {"unknown"},
            "failed": {"failed"},
            "cancelled": {"planned", "failed"},
        }
        if checkpoint not in allowed[state]:
            raise ValueError("Invalid scheduled state and checkpoint combination")
        if checkpoint in {"failed", "unknown"} or (state == "cancelled" and checkpoint == "planned"):
            if not isinstance(reason, str) or not reason:
                raise ValueError("A scheduled outcome requires a reason")
        elif reason is not None:
            raise ValueError("Unexpected reason for scheduled checkpoint")
        snapshot = dict(operation)
        if state in ("queued", "running"):
            self._results(snapshot)
            expected = [] if checkpoint == "planned" else snapshot["results"]
            if "effect_status" in operation or _journal_bytes(operation["results"]) != _journal_bytes(expected):
                raise ValueError("Scheduled in-flight result disagrees with its checkpoint")
        else:
            self._finish_maintenance(snapshot)
            if (operation.get("effect_status") != snapshot["effect_status"] or state != snapshot["state"]
                    or _journal_bytes(operation["results"]) != _journal_bytes(snapshot["results"])):
                raise ValueError("Scheduled terminal result disagrees with its checkpoint")

    def _reconcile_maintenance(self, operation):
        if operation["state"] not in ("queued", "running"):
            return False
        target = operation["_targets"][0]
        if target["checkpoint"] == "planned":
            operation["_cancel"] = False
            target.update(checkpoint="failed", reason="Interrupted before the first effect")
        elif target["checkpoint"] == "purge_intent":
            target.update(checkpoint="unknown", reason="Interrupted after durable purge intent")
        self._finish_maintenance(operation)
        return True

    def _persist(self,reserve=False):
        if self.corrupt:raise OSError(self.corrupt)
        self._last_replaced=False
        state=self.service.state_dir;state.mkdir(parents=True,exist_ok=True,mode=0o700)
        parent,unused=open_chain(state);name='.recovery-'+opaque();reservefd=None;reserve_created=False
        try:
            info=os.fstat(parent)
            if info.st_uid!=os.geteuid():raise OSError('Recovery state directory owner mismatch')
            os.fchmod(parent,0o700)
            # _cancel can change during manual acceptance, so hash and write the same snapshot.
            payload = dict(version=2, operations=copy.deepcopy(self.operations))
            data = _journal_bytes(dict(payload, digest=hashlib.sha256(_journal_bytes(payload)).hexdigest()))
            if len(data)>1048576:raise OSError('Recovery journal budget exceeded')
            try:reservefd=os.open('.recovery-reserve',os.O_RDWR|getattr(os,'O_NOFOLLOW',0),dir_fd=parent)
            except FileNotFoundError:
                reservefd=os.open('.recovery-reserve',os.O_RDWR|os.O_CREAT|os.O_EXCL|getattr(os,'O_NOFOLLOW',0),0o600,dir_fd=parent);reserve_created=True
                block=b'\0'*65536
                for _ in range(16):
                    if os.write(reservefd,block)!=len(block):raise OSError('Cannot reserve recovery journal budget')
                os.fsync(reservefd);os.fsync(parent)
            reserved=os.fstat(reservefd)
            if not stat.S_ISREG(reserved.st_mode) or reserved.st_uid!=os.geteuid() or stat.S_IMODE(reserved.st_mode)!=0o600 or reserved.st_size!=1048576:raise OSError('Recovery reserve is unsafe or incomplete')
            def write_checkpoint():
                child=os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,'O_NOFOLLOW',0),0o600,dir_fd=parent)
                with os.fdopen(child,'wb') as output:output.write(data);output.flush();os.fsync(output.fileno())
            try:write_checkpoint()
            except OSError as exc:
                import errno
                if exc.errno!=errno.ENOSPC or reserve:raise
                try:os.unlink(name,dir_fd=parent)
                except FileNotFoundError:pass
                current=os.stat('.recovery-reserve',dir_fd=parent,follow_symlinks=False)
                if (current.st_dev,current.st_ino)!=(reserved.st_dev,reserved.st_ino):raise OSError('Recovery reserve changed')
                os.unlink('.recovery-reserve',dir_fd=parent);os.close(reservefd);reservefd=None;os.fsync(parent)
                write_checkpoint()
                self.corrupt='Recovery journal reserve consumed after ENOSPC; further effects are blocked until restart with sufficient capacity.'
            os.replace(name,'recovery.json',src_dir_fd=parent,dst_dir_fd=parent);self._last_replaced=True;os.fsync(parent)
        finally:
            try:os.unlink(name,dir_fd=parent)
            except FileNotFoundError:pass
            if reservefd is not None:
                unfinished=os.fstat(reservefd);os.close(reservefd)
                if reserve_created and unfinished.st_size!=1048576:
                    try:
                        current=os.stat('.recovery-reserve',dir_fd=parent,follow_symlinks=False)
                        if (current.st_dev,current.st_ino)==(unfinished.st_dev,unfinished.st_ino):os.unlink('.recovery-reserve',dir_fd=parent)
                    except FileNotFoundError:pass
            os.close(parent)
    def _fresh(self, row, operation, manifest=None, approved=None, manifest_budget=None, *,
               guard=None, selection=None):
        path = row["path"]
        candidate = Path(path)
        child = None
        if guard is not None:
            guard.check()
            if not guard.matches(selection) or path != selection["path"]:
                raise cleanup_policy.PolicyError("disabled")
        parent, chain = open_chain(candidate.parent)
        try:
            if guard is None:
                info = os.stat(candidate.name, dir_fd=parent, follow_symlinks=False)
            else:
                guard.bind(parent)
                child = guard.child(parent, candidate.name)
                if child is None:
                    raise OSError("Approved child is absent; create a new scan")
                info = os.fstat(child)
                if selection_identity(info) != selection["identity"]:
                    raise OSError("Approved child changed since scan; create a new scan")
            deadline = guard.deadline if guard is not None else None
            if info.st_uid!=os.geteuid() or stat.S_ISLNK(info.st_mode):raise OSError('Selected object is not current-user owned or is a symlink')
            if path in ('/',str(Path.home())) or info.st_dev!=os.fstat(parent).st_dev:raise OSError('Protected root or mount')
            result = dict(path=path, identity=identity(info), chain=chain_key(chain, full_mode=guard is not None),
                          activity=activity_evidence(self.service._process_provider, path, deadline=deadline))
            if operation=='remove_worktree':
                if row['kind']!='worktree' or not row.get('git') or row['git'].get('main'):raise OSError('Only linked worktrees are eligible')
                git=git_evidence(path,row['git']['common_dir'],self.service._command_runner)
                if git['blocked_reasons']:raise OSError('; '.join(git['blocked_reasons']))
                result['git']=git;result['allocated_bytes']=row['allocated_bytes'];result['apparent_bytes']=row['apparent_bytes']
            elif operation in ('trash_generated','purge_generated'):
                if row['kind']!='generated':raise OSError('Only classified generated objects are eligible')
                if stat.S_ISREG(info.st_mode):
                    if row.get('source')!='device_simulator_log' or info.st_nlink!=1 or not re.fullmatch(r'device-simulator[0-9]+\.log',Path(path).name):raise OSError('Regular file is inspect only')
                    allowed=any(r['title']=='User temporary tools' and r['path']==str(Path(path).parent) for r in self.service._catalog.values())
                    if not allowed:raise OSError('Simulator log is outside the verified current-user temp root')
                    closed_simulator_file(path)
                elif not stat.S_ISDIR(info.st_mode) or Path(path).name not in GENERATED or row.get('source')!='project_generated':raise OSError('Generated target classification unavailable')
                if operation=='trash_generated':
                    helper,helperidentity,helperchain=verified_helper();result.update(helper=helper,helper_identity=helperidentity,helper_chain=chain_key(helperchain))
                    prospective=str(Path(path).parent/('.recursos-escrow-'+'x'*32)/('x'*32))
                    payload=dict(version=1,operation='trash',request_id='x'*32,escrow_path=prospective,expected_device=info.st_dev,expected_inode=info.st_ino)
                    if len(prospective.encode('utf-8'))>2048 or len(json.dumps(payload,separators=(',',':')).encode())>4096:raise OSError('Selected path exceeds the native helper request bound')
                options = {} if guard is None else dict(limit=MAINTENANCE_MANIFEST_ENTRIES, deadline=guard.deadline,
                                                        guard=guard, root_identity=result["identity"])
                allocated, apparent, tree_digest = tree_measure(parent, candidate.name, info.st_dev, manifest=manifest,
                                                                approved=approved, manifest_budget=manifest_budget, **options)
                result.update(allocated_bytes=allocated, apparent_bytes=apparent, tree_digest=tree_digest)
                if stat.S_ISDIR(info.st_mode):
                    context=generated_context(path,self.service._command_runner, deadline=guard.deadline if guard else None)
                    result['generated_context']=context
                    result['activity']=dict(target=result['activity'],context=activity_evidence(self.service._process_provider,context['path'],deadline=deadline))
            else:
                receipt=row.get('_receipt')
                if not receipt or receipt['status']!='ready' or identity(info)!=receipt['identity']:raise OSError('Trash receipt is stale or unknown')
                # Receipt destination was returned by Foundation; this exact parent is anchored.
                allocated,apparent,tree_digest=tree_measure(parent,Path(path).name,info.st_dev,manifest=manifest,approved=approved,manifest_budget=manifest_budget);result.update(allocated_bytes=allocated,apparent_bytes=apparent,tree_digest=tree_digest)
            again=os.stat(Path(path).name,dir_fd=parent,follow_symlinks=False)
            if identity(again)!=result['identity']:raise OSError('Selected object changed during inspection')
            result["activity"] = activity_evidence(self.service._process_provider, path, deadline=deadline)
            if result.get("generated_context"):
                context_activity = activity_evidence(self.service._process_provider, result["generated_context"]["path"],
                                                     deadline=deadline)
                result["activity"] = dict(target=result["activity"], context=context_activity)
            if guard is not None:
                guard.check()
                self.service._verify_maintenance_parent(guard, parent, candidate.parent, result["chain"])
                cleanup_policy.check_directory_path(child, candidate)
            return result
        finally:
            if child is not None:
                os.close(child)
            os.close(parent)
    @staticmethod
    def _purge_measure(parent,name,device):
        total=[0,0];seen=set();count=[0];fingerprint=hashlib.sha256();deadline=time.monotonic()+MAX_SECONDS
        def visit(fd,name,depth):
            count[0]+=1
            if depth>MAX_DEPTH or count[0]>MAX_ENTRIES or time.monotonic()>deadline:raise OSError('Receipt inspection incomplete')
            info=os.stat(name,dir_fd=fd,follow_symlinks=False)
            if info.st_dev!=device:raise OSError('Receipt crosses a mount')
            fingerprint.update(json.dumps([name,identity(info)],sort_keys=True).encode())
            key=(info.st_dev,info.st_ino)
            if key not in seen:total[0]+=info.st_blocks*512;total[1]+=info.st_size;seen.add(key)
            if stat.S_ISDIR(info.st_mode):
                child=os.open(name,FLAGS,dir_fd=fd)
                try:
                    if identity(os.fstat(child))!=identity(info):raise OSError('Receipt directory changed')
                    with os.scandir(child) as entries:
                        for entry in entries:visit(child,entry.name,depth+1)
                finally:os.close(child)
        visit(parent,name,0);return *total,fingerprint.hexdigest()
    def create_plan(self,scan_id,object_ids,operation):
        with self._planning_lock:
            with self.service._lock:
                expired=[key for key,plan in self.plans.items() if plan['_deadline']<=time.monotonic()]
                for key in expired:self.plans.pop(key,None);self._manifests.pop(key,None)
                budget=[MAX_APPROVAL_ENTRIES-sum(item['entries'] for item in self._manifests.values()),MAX_APPROVAL_BYTES-sum(item['bytes'] for item in self._manifests.values())]
            return self._create_plan(scan_id,object_ids,operation,budget)
    def _create_plan(self,scan_id,object_ids,operation,manifest_budget):
        started = time.monotonic()
        selection = None
        if not isinstance(object_ids,list) or not 1<=len(object_ids)<=32 or len(set(object_ids))!=len(object_ids) or not all(isinstance(i,str) for i in object_ids) or operation not in ('trash_generated','remove_worktree','purge_receipts','purge_generated'):raise StorageError(400,'Invalid recovery selection')
        if operation=='purge_receipts':
            with self.service._lock:
                if scan_id!=self.service._receipt_inventory:raise StorageError(404,'Unknown receipt inventory')
            receipts=self._receipts();available={r['receipt_id']:dict(id=r['receipt_id'],path=r['actual_trash_path'],title=Path(r['original_path']).name,kind='generated',entry_type='directory' if r['identity']['mode']==stat.S_IFDIR else 'regular_file',source='recursos_receipt',allocated_bytes=r['allocated_bytes'],apparent_bytes=r['apparent_bytes'],_receipt=r,coverage=coverage(),supported_operations=['purge_receipts'],protection_reasons=[],git=None,measured_at=utc(),volume_id=None,parent_id=None) for r in receipts}
        else:
            with self.service._lock:
                scan=self.service._get_scan(scan_id)
                if scan['state'] in ('queued','running'):raise StorageError(409,'Wait for scan completion')
                if scan.get("_scheduled_scan"):
                    selection = copy.deepcopy(scan.get("_maintenance"))
                    if scan["state"] != "complete" or selection is None:
                        raise StorageError(409, "Maintenance target scan is incomplete or absent")
                    if operation != "purge_generated" or object_ids != [selection["object_id"]]:
                        raise StorageError(400, "Maintenance accepts only the exact approved generated child")
                    manifest_budget[0] = min(manifest_budget[0], MAINTENANCE_MANIFEST_ENTRIES)
                available={r['id']:copy.deepcopy(r) for r in scan['objects']}
        if any(i not in available for i in object_ids):raise StorageError(400,'Unknown server-issued selected ID')
        rows=[available[i] for i in object_ids]
        paths=[r['path'] for r in rows]
        if any(not isinstance(p,str) for p in paths):raise StorageError(400,'Selected object has no recoverable path')
        if any(a==b or Path(a) in Path(b).parents or Path(b) in Path(a).parents for index,a in enumerate(paths) for b in paths[index+1:]):raise StorageError(400,'Nested or aliased selections are not supported')
        evidence=[];reasons=[];manifests={};initial_budget=manifest_budget.copy()
        if self.corrupt:reasons.append(self.corrupt)
        for row in rows:
            try:
                manifest={} if operation in ('purge_generated','purge_receipts') else None
                if selection is None:
                    observation = self._fresh(row, operation, manifest=manifest, manifest_budget=manifest_budget)
                else:
                    with self.service._maintenance_guard(MAINTENANCE_PLAN_SECONDS,
                                                         deadline=started + MAINTENANCE_PLAN_SECONDS,
                                                         cancelled=scan["_cancel"].is_set) as guard:
                        observation = self._fresh(row, operation, manifest=manifest, manifest_budget=manifest_budget,
                                                  guard=guard, selection=selection)
                evidence.append(observation)
                if manifest is not None:manifests[row['id']]=manifest
            except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError) as exc:evidence.append(None);reasons.append(row['path']+': '+str(exc)[:400])
        if len({(x['identity']['device'],x['identity']['inode']) for x in evidence if x})!=sum(x is not None for x in evidence):raise StorageError(400,'Duplicate filesystem identities')
        ident=opaque();nonce=opaque();confirmation={'trash_generated':'Move selected generated items to Trash','remove_worktree':'Permanently remove selected linked worktrees','purge_receipts':'Permanently delete selected Recursos Trash receipts','purge_generated':PURGE_GENERATED_CONFIRMATION}[operation]
        public=dict(plan_id=ident,nonce=nonce,operation=operation,expires_at=(datetime.datetime.now(datetime.timezone.utc)+datetime.timedelta(seconds=60)).isoformat().replace('+00:00','Z'),objects=[{k:v for k,v in row.items() if not k.startswith('_')} for row in rows],exact_effect=confirmation+('. This is irreversible, bypasses Trash and cannot be restored.' if operation=='purge_generated' else '')+'. Concurrent external writers cannot be frozen; uncertain evidence blocks the operation.',irreversible=operation!='trash_generated',allocation_estimate_bytes=sum(x['allocated_bytes'] for x in evidence) if all(evidence) and all(x['allocated_bytes'] is not None for x in evidence) else None,estimate_warning=('Permanent deletion bypasses Trash and cannot be undone. Observed volume recovery may differ from allocated bytes.' if operation=='purge_generated' else 'Same-volume Trash does not free capacity. APFS allocation is not exclusive or guaranteed reclaimable.'),confirmation=confirmation,blocked_reasons=reasons)
        with self.service._lock:
            self.plans={k:v for k,v in self.plans.items() if v['_deadline']>time.monotonic()}
            if len(self.plans)>=100:raise StorageError(409,'Too many active review plans')
            self.plans[ident]=dict(public=public,_deadline=time.monotonic()+60,rows=rows,evidence=evidence,maintenance=selection)
            if manifests and not reasons:self._manifests[ident]=dict(maps=manifests,entries=initial_budget[0]-manifest_budget[0],bytes=initial_budget[1]-manifest_budget[1])
        return copy.deepcopy(public)
    @staticmethod
    def _public(operation):return copy.deepcopy({k:v for k,v in operation.items() if not k.startswith('_')})
    def _reject_maintenance_acceptance(self, plan_id, reason, message=None):
        # Retire the ephemeral plan before confirming that this plan cannot start.
        with self.service._lock:
            self.plans.pop(plan_id, None)
            self._manifests.pop(plan_id, None)
        return StorageError(409, message or reason, reason=reason, accepted=False,
                            plan_id=plan_id, phase="preacceptance")

    def execute_plan(self,plan_id,nonce,confirmation,irreversible_acknowledged=_ACK_UNSET):
        def check_ack(action):
            if action=='purge_generated':
                if type(irreversible_acknowledged) is not bool or not irreversible_acknowledged:raise StorageError(400,'Explicit irreversible acknowledgment is required')
            elif irreversible_acknowledged is not _ACK_UNSET:raise StorageError(400,'Irreversible acknowledgment field is only valid for permanent generated deletion')
        digest=hashlib.sha256(str(nonce).encode()).hexdigest()
        with self._accept_lock:
            with self.service._lock:
                for operation in self.operations.values():
                    if operation.get('_plan')==plan_id:
                        check_ack(operation['_action'])
                        if operation['_digest']!=digest:raise StorageError(403,'Invalid plan nonce')
                        if operation["_kind"] == "scheduled":
                            if confirmation != operation["_approval"]["confirmation"]:
                                raise StorageError(403, "Review nonce or action confirmation does not match")
                            return self._maintenance_operation(operation["operation_id"])
                        return self._public(operation)
                if self.corrupt:
                    raise StorageError(409, self.corrupt, reason="invalid_state")
                plan=self.plans.get(plan_id)
                if not plan:raise StorageError(404,'Unknown review plan')
                public=plan["public"]
                selection = plan.get("maintenance")
                check_ack(public["operation"])
                if nonce != public["nonce"] or confirmation != public["confirmation"]:
                    raise StorageError(403, "Review nonce or action confirmation does not match")
                if plan["_deadline"] <= time.monotonic():
                    if selection is not None:
                        raise self._reject_maintenance_acceptance(plan_id, "expired", "Review plan expired")
                    self.plans.pop(plan_id, None)
                    self._manifests.pop(plan_id, None)
                    raise StorageError(410, "Review plan expired")
                if public["blocked_reasons"]:
                    if selection is not None:
                        raise self._reject_maintenance_acceptance(plan_id, "plan_blocked", "Review plan is blocked")
                    raise StorageError(409, "Review plan is blocked", blocked_reasons=public["blocked_reasons"])
                try:
                    self.service._check_idle()
                except StorageError as exc:
                    if selection is not None:
                        raise self._reject_maintenance_acceptance(plan_id, "engine_busy", str(exc)) from exc
                    raise
                if len(self.operations) >= 100:
                    message = "Recovery journal operation limit reached; existing receipts remain protected"
                    if selection is not None:
                        raise self._reject_maintenance_acceptance(plan_id, "engine_journal_full", message)
                    raise StorageError(409, message)
                ident=opaque();operation=dict(operation_id=ident,state='queued',results=[],volumes_before=[],volumes_after=[],_kind='manual',_plan=plan_id,_digest=digest,_action=public['operation'],_created=utc(),_cancel=False,_targets=[dict(object_id=row['id'],path=row['path'],row=row,evidence=evidence,checkpoint='planned',reason=None) for row,evidence in zip(plan['rows'],plan['evidence'])])
                if public['operation']=='purge_generated':
                    operation['_approval']=dict(irreversible_acknowledged=True,confirmation=confirmation,approved_at=utc(),selected=[dict(object_id=row['id'],path=row['path']) for row in plan['rows']])
                    for target in operation['_targets']:target['approval']=dict(irreversible_acknowledged=True,confirmation=confirmation,approved_at=operation['_approval']['approved_at'],object_id=target['object_id'],path=target['path'])
                if selection is not None:
                    operation.update(_kind="scheduled", plan_id=plan_id, _maintenance=selection)
                    if any(item["_kind"] == "scheduled" and item["state"] in {"queued", "running", "partial"}
                           for item in self.operations.values()):
                        raise StorageError(409, "An earlier scheduled operation requires reconciliation")
                self.service._accepting=True
            deadline = None
            if selection is not None:
                accepted_phase = time.monotonic()
                try:
                    with self.service._maintenance_guard(MAINTENANCE_EXECUTE_SECONDS, plan_id=plan_id,
                                                         deadline=accepted_phase + MAINTENANCE_EXECUTE_SECONDS) as guard:
                        if not guard.matches(selection):
                            raise cleanup_policy.PolicyError("policy_changed")
                        try:
                            parent, _ = open_chain(Path(selection["path"]).parent)
                        except OSError as exc:
                            raise cleanup_policy.PolicyError("parent_changed") from exc
                        try:
                            guard.bind(parent)
                        finally:
                            os.close(parent)
                        guard.probes()
                        if plan["_deadline"] <= time.monotonic():
                            raise cleanup_policy.PolicyError("expired")
                        deadline = guard.deadline
                except Exception as exc:
                    with self.service._lock:
                        self.service._accepting = False
                    reason = exc.code if isinstance(exc, cleanup_policy.PolicyError) else "gate_unavailable"
                    raise self._reject_maintenance_acceptance(plan_id, reason) from exc
            with self.service._lock:
                self.operations[ident] = operation
            try:
                self._persist(reserve=True)
            except (OSError,ValueError) as exc:
                with self.service._lock:
                    self.service._accepting=False
                    if getattr(self,'_last_replaced',False):
                        operation.update(state='failed',error='Accepted journal directory flush failed; no mutation started')
                        self.corrupt=operation['error'];self._results(operation);self.plans.pop(plan_id,None);self._manifests.pop(plan_id,None)
                        if selection is None:
                            return self._public(operation)
                    else:
                        self.operations.pop(ident,None)
                raise StorageError(507,'Recovery journal could not be durably accepted: '+str(exc)[:300])
            with self.service._lock:
                self.plans.pop(plan_id,None)
                if plan_id in self._manifests:self._manifests[ident]=self._manifests.pop(plan_id)
                response = self._public(operation)
                args = (ident,)
                if selection is not None:
                    self._maintenance_public[ident] = response
                    args = (ident, deadline)
                self.service._worker=threading.Thread(target=self._run,args=args,daemon=True,name='resource-recovery')
                self.service._accepting=False;self.service._worker.start();return response
    def _checkpoint(self,operation,target,state,**values):
        previous=target['checkpoint'];target.update(checkpoint=state,**values);self._results(operation)
        try:
            self._persist()
            if self.corrupt:raise OSError(self.corrupt)
        except OSError:
            if previous in ('stage_intent','staged_verified','trash_intent','purge_intent','git_remove_intent') or state in ('trash_done','purge_done','git_remove_done'):target['checkpoint']='unknown'
            raise
    @staticmethod
    def _results(operation):
        operation['results']=[dict(object_id=t['object_id'],path=t['path'],status='succeeded' if t['checkpoint'] in ('trash_done','purge_done','git_remove_done') else ('skipped' if t['checkpoint']=='planned' else 'failed'),reason=t.get('reason'),receipt_id=t.get('receipt',{}).get('receipt_id'),recovery_path=t.get('native_result',{}).get('resulting_path',t.get('staged_path')) if t['checkpoint'] in ('stage_intent','staged_verified','trash_intent','unknown','partial') else None) for t in operation['_targets']]
    def _finish_maintenance(self, operation):
        target = operation["_targets"][0]
        checkpoint = target["checkpoint"]
        if checkpoint == "purge_done":
            state, effect = "complete", "applied"
        elif checkpoint in {"planned", "failed"}:
            state, effect = ("cancelled" if operation.get("_cancel") else "failed"), "none"
        else:
            state, effect = "partial", "unknown"
        operation.update(state=state, effect_status=effect)
        self._results(operation)
        operation["results"][0].update(effect_status=effect,
                                       apparent_bytes=target["evidence"]["apparent_bytes"],
                                       allocated_bytes=target["evidence"]["allocated_bytes"])

    @staticmethod
    def _directory_namespace(fd):
        info = os.fstat(fd)
        return info.st_mtime_ns, info.st_ctime_ns

    def _purge_receiver(self, guard, receiver, path, relative, chain, manifest, parent_namespace, directory_fd):
        guard.check()
        if not relative:
            self.service._verify_maintenance_parent(guard, receiver, path.parent, chain)
            if self._directory_namespace(receiver) != parent_namespace:
                raise OSError("Approved child's parent entries changed during purge")
            cleanup_policy.check_directory_path(directory_fd, path)
            guard.check()
            return
        live, current_chain = open_chain(path.parent)
        try:
            guard.bind(live)
            if chain_key(current_chain, full_mode=True) != chain:
                raise OSError("Approved purge ancestor changed")
            # The project directory is outside the purge, so changes can expose an APFS name alias.
            if self._directory_namespace(live) != parent_namespace:
                raise OSError("Approved child's parent entries changed during purge")
            prefix = ""
            for depth, component in enumerate([path.name, *relative.split("/")[:-1]]):
                guard.remaining()
                child = os.open(component, FLAGS, dir_fd=live)
                os.close(live)
                live = child
                if depth:
                    prefix = prefix + "/" + component if prefix else component
                expected = manifest[prefix]
                stable = (expected["device"], expected["inode"], expected["mode"] | expected["permissions"], expected["uid"])
                if directory_identity(os.fstat(live)) != stable:
                    raise OSError("Approved purge receiver was moved or replaced")
            if directory_identity(os.fstat(live)) != directory_identity(os.fstat(receiver)):
                raise OSError("Approved purge receiver no longer matches its path")
        finally:
            os.close(live)
        effect_path = path / relative
        cleanup_policy.check_directory_path(receiver, effect_path.parent)
        if directory_fd is not None:
            cleanup_policy.check_directory_path(directory_fd, effect_path)
        guard.check()

    def _run(self, ident, deadline=None):
        operation = self.operations[ident]
        operation["state"] = "running"
        selection = operation["_maintenance"] if operation["_kind"] == "scheduled" else None
        guard = None
        with ExitStack() as contexts:
            try:
                if selection is None:
                    operation["volumes_before"] = self.service.volumes()["volumes"]
                else:
                    operation["volumes_before"] = self.service._maintenance_volumes()
                self._persist()
                for target in operation["_targets"]:
                    if operation["_cancel"]:
                        for remaining in operation["_targets"]:
                            if remaining["checkpoint"] == "planned":
                                remaining["reason"] = "Cancelled before this target; no effect"
                        break
                    try:
                        options = {}
                        if selection is not None:
                            guard = contexts.enter_context(self.service._maintenance_guard(
                                MAINTENANCE_EXECUTE_SECONDS, deadline=deadline, plan_id=operation["_plan"],
                                cancelled=lambda: operation["_cancel"],
                            ))
                            options.update(guard=guard, selection=selection)
                        manifest = self._manifests.get(ident, {}).get("maps", {}).get(target["object_id"])
                        if operation["_action"] in ("purge_generated", "purge_receipts") and manifest is None:
                            raise OSError("Approved manifest unavailable; new review required")
                        fresh = self._fresh(target["row"], operation["_action"], approved=manifest, **options)
                        expected = {key: value for key, value in target["evidence"].items() if key != "activity"}
                        if {key: value for key, value in fresh.items() if key != "activity"} != expected:
                            raise OSError("Evidence changed since review; create a new plan")
                        target["execution_activity"] = fresh["activity"]
                        if operation["_action"] == "trash_generated":
                            self._trash(operation, target)
                        elif operation["_action"] in ("purge_receipts", "purge_generated"):
                            path = Path(target["path"])
                            parent, current_chain = open_chain(path.parent)
                            try:
                                if chain_key(current_chain, full_mode=guard is not None) != fresh["chain"]:
                                    raise OSError("Approved purge parent chain changed")
                                if guard is not None:
                                    guard.probes()
                                self._checkpoint(operation, target, "purge_intent")
                                parent_namespace = self._directory_namespace(parent) if guard is not None else None
                                final = self._fresh(target["row"], operation["_action"], approved=manifest, **options)
                                if {key: value for key, value in final.items() if key != "activity"} != expected:
                                    raise OSError("Approved purge evidence changed after durable intent")
                                target["execution_activity"] = final["activity"]
                                purge_options = {}
                                if guard is not None:
                                    self.service._verify_maintenance_parent(guard, parent, path.parent, final["chain"])
                                    guard.check()
                                    def before_effect(receiver, relative, directory_fd=None):
                                        self._purge_receiver(guard, receiver, path, relative, final["chain"],
                                                             manifest, parent_namespace, directory_fd)

                                    purge_options.update(budget=[0, guard.deadline], before_effect=before_effect)
                                purge_entry(parent, path.name, fresh["identity"], fresh["identity"]["device"],
                                            manifest=manifest, **purge_options)
                                if guard is not None:
                                    os.fsync(parent)
                                self._checkpoint(operation, target, "purge_done")
                                if guard is None:
                                    for old in self.operations.values():
                                        for earlier in old["_targets"]:
                                            if earlier.get("receipt", {}).get("receipt_id") == target["object_id"]:
                                                earlier["receipt"]["status"] = "purged"
                                    self._persist()
                            finally:
                                os.close(parent)
                        else:
                            self._remove_worktree(operation, target)
                    except Exception as exc:
                        uncertain = target["checkpoint"] in ("stage_intent", "staged_verified", "trash_intent",
                                                             "purge_intent", "git_remove_intent", "unknown")
                        try:
                            reason = str(exc)[:500] or "Recovery target failed"
                            self._checkpoint(operation, target, "unknown" if uncertain else "failed", reason=reason)
                        except OSError:
                            target.update(checkpoint="unknown", reason="Outcome checkpoint failed; manual reconciliation required")
                            self.corrupt = target["reason"]
                        if uncertain or self.corrupt:
                            break
                if selection is None:
                    operation["volumes_after"] = self.service.volumes()["volumes"]
                    done = sum(t["checkpoint"] in ("trash_done", "purge_done", "git_remove_done") for t in operation["_targets"])
                    operation["state"] = "complete" if done == len(operation["_targets"]) else (
                        "cancelled" if operation["_cancel"] and not done else (
                            "partial" if done or any(t["checkpoint"] == "unknown" for t in operation["_targets"]) else "failed"))
                    self._results(operation)
                    self._persist()
                else:
                    operation["volumes_after"] = self.service._maintenance_volumes(operation["volumes_before"])
                    with self._accept_lock:
                        self._finish_maintenance(operation)
                        self._persist()
                        if self.corrupt:
                            raise OSError(self.corrupt)
                        self._maintenance_public[ident] = self._public(operation)
            except Exception as exc:
                operation.update(state="partial", error="Recovery stopped: " + str(exc)[:300])
                self._results(operation)
                if selection is not None:
                    with self._accept_lock:
                        self.corrupt = operation["error"]
                        self._maintenance_public.pop(ident, None)
            finally:
                with self.service._lock:
                    self._manifests.pop(ident, None)

    def _trash(self,operation,target):
        path=Path(target['path']);evidence=target['evidence'];parent,chain=open_chain(path.parent);stage=None
        try:
            if chain_key(chain)!=evidence['chain']:raise OSError('Original ancestor chain changed')
            if os.fstat(parent).st_uid!=os.geteuid():raise OSError('Escrow parent is not user owned')
            escrow='.recursos-escrow-'+operation['operation_id'];slot=opaque()
            # Intent includes exact escrow name before its creation; no guessed restoration.
            stagepath=str(path.parent/escrow/slot)
            self._checkpoint(operation,target,'stage_intent',staged_path=stagepath,parent_identity=identity(os.fstat(parent)))
            try:os.mkdir(escrow,0o700,dir_fd=parent)
            except FileExistsError:
                prior=[t for t in operation['_targets'] if t is not target and t.get('staged_path') and str(Path(t['staged_path']).parent)==str(path.parent/escrow) and t.get('stage_identity')]
                existing=identity(os.stat(escrow,dir_fd=parent,follow_symlinks=False))
                if not prior or chain_key([existing])!=chain_key([prior[0]['stage_identity']]):raise OSError('Unverified pre-existing escrow')
            stage=os.open(escrow,FLAGS,dir_fd=parent);os.fchmod(stage,0o700)
            stageinfo=os.fstat(stage)
            if stageinfo.st_dev!=evidence['identity']['device'] or stageinfo.st_uid!=os.geteuid():raise OSError('Escrow volume or owner mismatch')
            self._checkpoint(operation,target,'stage_intent',stage_identity=identity(stageinfo))
            if identity(os.stat(path.name,dir_fd=parent,follow_symlinks=False))!=evidence['identity']:raise OSError('Source changed immediately before staging')
            os.rename(path.name,slot,src_dir_fd=parent,dst_dir_fd=stage);os.fsync(parent);os.fsync(stage)
            moved=identity(os.stat(slot,dir_fd=stage,follow_symlinks=False))
            if not same_object(moved,evidence['identity']):raise OSError('Staged source replacement preserved in escrow; no Trash dispatched')
            self._checkpoint(operation,target,'staged_verified',staged_identity=moved)
            helper,helperidentity,helperchain=verified_helper()
            if helper!=evidence['helper'] or helperidentity!=evidence['helper_identity'] or chain_key(helperchain)!=evidence['helper_chain']:raise OSError('Native helper changed')
            if identity(os.stat(slot,dir_fd=stage,follow_symlinks=False))!=moved:raise OSError('Escrow target changed')
            self._checkpoint(operation,target,'trash_intent')
            request=dict(version=1,operation='trash',request_id=opaque(),escrow_path=stagepath,expected_device=moved['device'],expected_inode=moved['inode'])
            # Never cancel/kill a native helper after dispatch; this owned child completes its mutation.
            child=subprocess.Popen([helper],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            output,errors=child.communicate(json.dumps(request,separators=(',',':')).encode())
            if child.returncode or len(output)>4096 or len(errors)>65536:raise OSError('Native Trash outcome unknown; helper failed or output unavailable: '+output[:500].decode('utf-8','replace'))
            result=json.loads(output)
            if set(result)!={'version','request_id','status','resulting_path','device','inode'} or result['version']!=1 or result['request_id']!=request['request_id'] or result['status']!='succeeded' or (result['device'],result['inode'])!=(moved['device'],moved['inode']):raise OSError('Native Trash returned an invalid receipt')
            destination=result['resulting_path']
            if not isinstance(destination,str) or len(destination)>4096 or destination==stagepath:raise OSError('Native Trash destination unavailable')
            # Persist the actual returned URL before any further observation can fail.
            self._checkpoint(operation,target,'trash_intent',native_result=result)
            actual=moved;destchain=None;receiptstatus='unavailable';reason=None
            try:
                destparent,destchain=open_chain(Path(destination).parent)
                try:actual=identity(os.stat(Path(destination).name,dir_fd=destparent,follow_symlinks=False))
                finally:os.close(destparent)
                if not same_object(actual,moved):raise ValueError('Native Trash destination identity differs')
                receiptstatus='ready'
            except OSError as exc:reason='Native helper verified the returned identity; receipt directory inspection unavailable: '+str(exc)[:250]
            receipt=dict(receipt_id=opaque(),original_path=str(path),actual_trash_path=destination,action_time=utc(),allocated_bytes=evidence['allocated_bytes'],apparent_bytes=evidence['apparent_bytes'],identity=actual,chain=chain_key(destchain) if destchain else None,status=receiptstatus,reason=reason)
            self._checkpoint(operation,target,'trash_done',receipt=receipt)
        finally:
            if stage is not None:os.close(stage)
            os.close(parent)
    def _remove_worktree(self,operation,target):
        evidence=target['evidence'];git=evidence['git'];main,unused=open_chain(git['main'])
        try:
            self._checkpoint(operation,target,'git_remove_intent')
            final=self._fresh(target['row'],'remove_worktree')
            if {k:v for k,v in final.items() if k!='activity'}!={k:v for k,v in evidence.items() if k!='activity'}:raise OSError('Worktree changed immediately before removal')
            target['execution_activity']=activity_evidence(self.service._process_provider,target['path'])
            argv=[sys.executable,'-c','import os,sys;os.fchdir(int(sys.argv[1]));os.execvp(sys.argv[2],sys.argv[2:])',str(main),'git','--no-optional-locks','worktree','remove','--',target['path']]
            self.service._command_runner(argv,timeout=30,env={**os.environ,'GIT_OPTIONAL_LOCKS':'0','LC_ALL':'C'},pass_fds=(main,))
            # Read shared refs/config after the command; removal must preserve both.
            def read(*args):return self.service._command_runner(['git','-C',git['main'],*args],timeout=5,env={**os.environ,'GIT_OPTIONAL_LOCKS':'0'},pass_fds=())
            if read('show-ref')!=git['refs']:raise OSError('Branch refs changed during removal')
            common,unused=open_chain(git['common'])
            try:
                fd=os.open('config',os.O_RDONLY|getattr(os,'O_NOFOLLOW',0),dir_fd=common)
                try:config=hashlib.sha256(os.read(fd,1048577)).hexdigest()
                finally:os.close(fd)
            finally:os.close(common)
            if config!=git['config']:raise OSError('Shared configuration changed during removal')
            self._checkpoint(operation,target,'git_remove_done')
        finally:os.close(main)
    def _maintenance_operation(self, ident):
        if ident not in self._maintenance_public:
            raise StorageError(503, self.corrupt or "Durable maintenance operation unavailable")
        return copy.deepcopy(self._maintenance_public[ident])

    def operation_by_plan(self, plan_id):
        with self._accept_lock:
            for ident, operation in self.operations.items():
                if operation["_kind"] == "scheduled" and operation["_plan"] == plan_id:
                    return self._maintenance_operation(ident)
            if self.corrupt:
                raise StorageError(503, self.corrupt, reason="invalid_state")
            raise StorageError(404, "Unknown scheduled operation")

    def operation(self, ident):
        with self.service._lock:
            if ident not in self.operations:
                raise StorageError(404, "Unknown operation")
            operation = self.operations[ident]
            if operation["_kind"] == "manual":
                return self._public(operation)
        with self._accept_lock:
            if ident not in self.operations:
                raise StorageError(404, "Unknown operation")
            return self._maintenance_operation(ident)

    def cancel_operation(self, ident):
        with self.service._lock:
            if ident not in self.operations:
                raise StorageError(404, "Unknown operation")
            operation = self.operations[ident]
            if operation["_kind"] == "manual":
                operation["_cancel"] = True
                return self._public(operation)
        with self._accept_lock, self.service._lock:
            if ident not in self.operations:
                raise StorageError(404, "Unknown operation")
            if operation["state"] in ("queued", "running"):
                operation["_cancel"] = True
            return self._maintenance_operation(ident)
    def _receipts(self):
        receipts=[]
        with self.service._lock:targets=[dict(checkpoint=target['checkpoint'],receipt=copy.deepcopy(target['receipt'])) for operation in self.operations.values() for target in operation['_targets'] if target.get('receipt')]
        for target in targets:
            if not target.get('receipt'):continue
            receipt=copy.deepcopy(target['receipt'])
            if receipt['status']=='purged':continue
            if target['checkpoint']!='trash_done':
                receipt['status']='unknown';receipt['reason']='Outcome checkpoint is uncertain; purge is unavailable';receipts.append(receipt);continue
            try:
                fd,chain=open_chain(Path(receipt['actual_trash_path']).parent)
                try:current=identity(os.stat(Path(receipt['actual_trash_path']).name,dir_fd=fd,follow_symlinks=False))
                finally:os.close(fd)
                if receipt['chain'] is None and same_object(current,receipt['identity']):receipt.update(identity=current,chain=chain_key(chain),status='ready',reason=None)
                elif current!=receipt['identity'] or chain_key(chain)!=receipt['chain']:receipt['status']='changed'
            except OSError:receipt['status']='unavailable'
            receipts.append(receipt)
        return receipts
    def notices(self):
        with self.service._lock:
            warnings=[self.corrupt] if self.corrupt else []
            for operation in self.operations.values():
                for target in operation['_targets']:
                    if target['checkpoint'] not in ('staged_verified','unknown','partial'):continue
                    path=target.get('native_result',{}).get('resulting_path') or target.get('staged_path') or target['path']
                    warnings.append(('Recovery '+operation['operation_id']+': '+target['path']+'; recorded recovery path: '+path+'; '+(target.get('reason') or 'Manual recovery required; no automatic continuation.'))[:8700])
                    if len(warnings)>=32:return warnings
            return warnings
    def trash_receipts(self,offset=0,limit=200):
        self.service._pagination(offset,limit);receipts=self._receipts()
        return dict(inventory_id=self.service._receipt_inventory,receipts=receipts[offset:offset+limit],offset=offset,next_offset=offset+limit if offset+limit<len(receipts) else None,total_receipts=len(receipts))


def reconcile_staging(target):
    """Inspect only the two recorded exact slots; never restore or repeat movement."""
    expected=target['evidence']['identity']
    def probe(path,chain=None):
        try:parent,current=open_chain(Path(path).parent)
        except FileNotFoundError:return None
        try:
            if chain is not None and chain_key(current)!=chain:raise OSError('Recorded parent chain changed')
            if path==target.get('staged_path') and target.get('stage_identity'):
                stage=identity(os.fstat(parent))
                if chain_key([stage])!=chain_key([target['stage_identity']]) or stage['permissions']!=0o700:raise OSError('Recorded escrow directory changed')
            try:return identity(os.stat(Path(path).name,dir_fd=parent,follow_symlinks=False))
            except FileNotFoundError:return None
        finally:os.close(parent)
    try:
        original=probe(target['path'],target['evidence']['chain']);staged=probe(target['staged_path'])
        if original and same_object(original,expected) and staged is None:target.update(checkpoint='failed',reason='Cancelled after restart; original target remains unchanged')
        elif original is None and staged and same_object(staged,expected):target.update(checkpoint='staged_verified',staged_identity=staged,reason='Verified escrow preserved after restart; manual recovery required')
        else:target.update(checkpoint='unknown',reason='Recorded original/escrow slots are inconsistent; no automatic action')
    except (OSError,ValueError,KeyError,TypeError):target.update(checkpoint='unknown',reason='Recorded staging identity cannot be resolved safely')


def reconcile_git(target,runner):
    """Read registered path, refs and config; never prune or repeat removal."""
    git=target['evidence']['git'];main=None;common=None
    try:
        main,mainchain=open_chain(git['main']);common,commonchain=open_chain(git['common'])
        if chain_key(mainchain)!=git['main_chain'] or chain_key(commonchain)!=git['common_chain']:raise OSError('Shared repository identity changed')
        def run(*args):
            return runner([sys.executable,'-c','import os,sys;os.fchdir(int(sys.argv[1]));os.execvp(sys.argv[2],sys.argv[2:])',str(main),'git','--no-optional-locks',*args],timeout=5,env={**os.environ,'GIT_OPTIONAL_LOCKS':'0','LC_ALL':'C'},pass_fds=(main,))
        registry=run('worktree','list','--porcelain','-z')
        if not registry.endswith('\0\0'):raise OSError('Registry unavailable')
        registered=any(line=='worktree '+target['path'] for line in registry.split('\0'))
        parent,chain=open_chain(Path(target['path']).parent)
        try:
            try:info=os.stat(Path(target['path']).name,dir_fd=parent,follow_symlinks=False)
            except FileNotFoundError:info=None
        finally:os.close(parent)
        if chain_key(chain)!=target['evidence']['chain']:raise OSError('Worktree parent changed')
        fd=os.open('config',os.O_RDONLY|getattr(os,'O_NOFOLLOW',0),dir_fd=common)
        try:
            if os.fstat(fd).st_size>1048576:raise OSError('Config unavailable')
            config=hashlib.sha256(os.read(fd,1048577)).hexdigest()
        finally:os.close(fd)
        if config!=git['config'] or run('show-ref')!=git['refs']:raise OSError('Refs/config changed')
        if info is None and not registered:target.update(checkpoint='git_remove_done',reason=None)
        elif info and identity(info)==target['evidence']['identity'] and registered:
            fresh=git_evidence(target['path'],git['common'],runner)
            if fresh.get('head')!=git['head']:raise OSError('HEAD changed')
            target.update(checkpoint='failed',reason='Interrupted Git operation did not remove the verified worktree; a new review is required')
        else:raise OSError('Existence and registration disagree')
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError):target.update(checkpoint='unknown',reason='Interrupted Git removal cannot be reconciled safely')
    finally:
        if main is not None:os.close(main)
        if common is not None:os.close(common)


def generated_context(path,runner, *, deadline=None):
    """Bind the nearest project scope and prove that the exact generated subtree is untracked."""
    parent=Path(path).parent;project=None;repository=None;ancestors=[parent,*parent.parents]
    if len(ancestors)>MAX_DEPTH:raise OSError('Generated project ancestry exceeds inspection bound')
    for ancestor in ancestors:
        check_deadline(deadline)
        fd,chain=open_chain(ancestor)
        try:
            markers=set()
            for marker in MARKERS:
                try:info=os.stat(marker,dir_fd=fd,follow_symlinks=False)
                except FileNotFoundError:continue
                if stat.S_ISLNK(info.st_mode):raise OSError('Project marker is a symlink; context is uncertain')
                if not (stat.S_ISREG(info.st_mode) or marker=='.git' and stat.S_ISDIR(info.st_mode)):raise OSError('Project marker has an unknown type')
                markers.add(marker)
            if markers and project is None:project=dict(path=str(ancestor),chain=chain_key(chain))
            if '.git' in markers:repository=ancestor;break
        finally:os.close(fd)
    if project is None:raise OSError('Generated target has no freshly verified project context')
    if repository is not None:
        fd,chain=open_chain(repository)
        try:
            relative=str(Path(path).relative_to(repository))
            argv=[sys.executable,'-c','import os,sys;os.fchdir(int(sys.argv[1]));os.execvp(sys.argv[2],sys.argv[2:])',str(fd),'git','--no-optional-locks','--literal-pathspecs','ls-files','--cached','--full-name','-z','--',relative]
            env={k:v for k,v in os.environ.items() if not k.startswith('GIT_')};env.update(GIT_OPTIONAL_LOCKS='0',LC_ALL='C')
            check_deadline(deadline)
            timeout = min(5, deadline - time.monotonic()) if deadline is not None else 5
            if timeout <= 0:
                raise OSError("Maintenance deadline reached")
            tracked=runner(argv,timeout=timeout,env=env,pass_fds=(fd,))
            if not isinstance(tracked,str) or len(tracked.encode())>1048576:raise OSError('Generated tracked-file inspection is unavailable or truncated')
            if tracked:raise OSError('Generated target contains Git-tracked content; it is protected')
            project['git']=dict(path=str(repository),chain=chain_key(chain),tracked_files=0)
        finally:os.close(fd)
    else:project['git']=None
    return project
