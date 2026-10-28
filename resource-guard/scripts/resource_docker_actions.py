"""Local, bounded Docker observations and durable reviewed exact-ID operations."""
import copy
import datetime
import json
import math
import os
from pathlib import Path
import re
import secrets
import shutil
import stat
import threading
import time
import urllib.parse
import resource_docker as docker

JOURNAL_LIMIT=4*1024*1024
MAX_INVENTORY=docker.MAX_INVENTORY
MAX_ACTION_TARGETS=64
FULL=re.compile(r'[0-9a-f]{64}')
FIELDS={'id':'.Id','name':'.Name','state':'.State.Status','created_at':'.Created','started_at':'.State.StartedAt','finished_at':'.State.FinishedAt','image_id':'.Image'}
LABELS={'compose_project':'project','compose_service':'service','compose_working_dir':'project.working_dir','compose_config_files':'project.config_files'}
IDENTITY=tuple(FIELDS)+tuple(LABELS)

def coverage(*reasons):return dict(complete=not reasons,reasons=list(reasons))
def timestamp(value):
    try:
        value=datetime.datetime.fromisoformat(value.replace('Z','+00:00')).timestamp()
        return value if math.isfinite(value) and value>0 else None
    except (ValueError,TypeError,AttributeError,OverflowError):return None

def size(value):return value if type(value) is int and 0<=value<=2**63-1 else None

def step(action):return dict(action=action,intent_at=None,outcome='pending',verified_at=None,error_code=None)

class DockerError(Exception):
    def __init__(self,status,message):self.status=status;super().__init__(message)

class Session:
    def __init__(self,service,seconds=10):
        self.service=service;self.deadline=time.monotonic()+seconds
        env=dict(os.environ if service.environ is None else service.environ)
        self.env={k:v for k,v in env.items() if not k.startswith('DOCKER_')}
        self.cli=service.which('docker');self.endpoint=None
        if not self.cli:raise DockerError(503,'Docker CLI unavailable')
        config=['--config',env['DOCKER_CONFIG']] if env.get('DOCKER_CONFIG') else []
        context=env.get('DOCKER_CONTEXT')
        mode='context_override' if context else 'host_override' if env.get('DOCKER_HOST') else 'current_context'
        if context:self.endpoint=json.loads(self.raw(config+['context','inspect',context,'--format','{{json .Endpoints.docker.Host}}']))
        elif env.get('DOCKER_HOST'):self.endpoint=env['DOCKER_HOST']
        else:
            context=self.raw(config+['context','show']).strip()
            if not context or len(context)>256 or any(ord(c)<32 for c in context):raise DockerError(409,'Invalid local context')
            self.endpoint=json.loads(self.raw(config+['context','inspect',context,'--format','{{json .Endpoints.docker.Host}}']))
        if mode!='host_override' and (not isinstance(context,str) or not context or len(context)>256 or any(ord(c)<32 for c in context)):raise DockerError(409,'Invalid local context')
        config_path=env.get('DOCKER_CONFIG') or os.path.join(env.get('HOME') or str(Path.home()),'.docker')
        self.context=dict(mode=mode,name=context if mode!='host_override' else None,config=os.path.realpath(config_path))
        if not isinstance(self.endpoint,str) or not self.endpoint.startswith('unix:///') or any(ord(c)<32 for c in self.endpoint):raise DockerError(409,'Local UNIX Docker endpoint required')
        self.daemon=json.loads(self.run(['info','--format','{{json .ID}}']))
        if not isinstance(self.daemon,str) or not self.daemon or len(self.daemon)>256:raise DockerError(503,'Daemon identity unavailable')
    def raw(self,args,timeout=3):
        remaining=self.deadline-time.monotonic()
        if remaining<=0:raise TimeoutError()
        output=self.service.runner([self.cli]+args,min(timeout,remaining),self.env)
        if time.monotonic()>=self.deadline:raise TimeoutError()
        return output
    def run(self,args,timeout=3):return self.raw(['--host',self.endpoint]+args,timeout)
    def ids(self):
        raw=self.run(['ps','-a','--no-trunc','--format','{{.ID}}'])
        ids=list(dict.fromkeys(raw.split()))
        if len(ids)>MAX_INVENTORY or any(not FULL.fullmatch(x) for x in ids):raise DockerError(409,'Complete bounded inventory required')
        return ids
    def inspect(self,ids,sized=False):
        if not ids:return []
        parts=['"'+k+'":{{json '+v+'}}' for k,v in FIELDS.items()]
        parts+=['"'+k+'":{{json (index .Config.Labels "com.docker.compose.'+v+'")}}' for k,v in LABELS.items()]
        parts+=['"mounts":[{{range $i,$m := .Mounts}}{{if $i}},{{end}}{"type":{{json (index $m "Type")}},"name":{{json (index $m "Name")}},"destination":{{json (index $m "Destination")}},"read_write":{{json (index $m "RW")}}}{{end}}]',
                '"networks":[{{$sep := ""}}{{range $name,$n := .NetworkSettings.Networks}}{{$sep}}{"id":{{json (index $n "NetworkID")}},"name":{{json $name}}}{{$sep = ","}}{{end}}]']
        if sized:parts+=['"writable_bytes":{{json .SizeRw}}','"rootfs_bytes":{{json .SizeRootFs}}']
        output=self.run(['inspect','--type','container']+(['--size'] if sized else [])+['--format','{'+','.join(parts)+'}']+ids)
        rows=docker._json_lines(output)
        if len(rows)!=len(ids) or {r.get('id') for r in rows}!=set(ids):raise DockerError(409,'Container identity unavailable')
        result=[]
        for raw in rows:
            row={k:raw.get(k) for k in IDENTITY};row['name']=str(row['name'] or '').lstrip('/')
            row['mounts']=[{k:m.get(k) for k in ('type','name','destination','read_write')} for m in raw.get('mounts',[])[:64]]
            row['networks']=[{k:n.get(k) for k in ('id','name')} for n in raw.get('networks',[])[:64]]
            if len(raw.get('mounts',[]))>64 or len(raw.get('networks',[]))>64:raise DockerError(409,'Container metadata truncated')
            row.update(writable_bytes=size(raw.get('writable_bytes')),rootfs_bytes=size(raw.get('rootfs_bytes')))
            if not row['created_at'] or not row['image_id']:raise DockerError(409,'Immutable identity unavailable')
            result.append(row)
        return result

class DockerService:
    def __init__(self,state_dir,runner=None,clock=time.time,environ=None,which=shutil.which):
        self.state_dir=Path(state_dir);self.runner=runner or docker.bounded_run;self.clock=clock;self.environ=environ;self.which=which
        self.lock=threading.RLock();self.write_lock=threading.RLock();self.worker=None;self.disk_worker=None;self.plans={};self.operations={};self.samples={};self.epoch=None;self.last_visible=None;self.observed_daemon=None;self.observed_context=None
        self.session_id=secrets.token_hex(16);self.disk=self._disk('idle');self._load()
    def _disk(self,status):return dict(status=status,active=status in ('queued','running'),measured_at=None,containers=[],volumes=[],images=[],docker_backing_bytes=None,docker_backing_logical_bytes=None,coverage=coverage('Not measured'))
    def _load(self):
        path=self.state_dir/'journal.json'
        try:
            if path.is_symlink() or path.stat().st_size>JOURNAL_LIMIT:raise OSError()
            data=json.loads(path.read_text());self.plans=data['plans'];self.operations=data['operations']
            if not isinstance(self.plans,dict) or not isinstance(self.operations,dict):raise ValueError('Invalid journal')
            for plan_id,plan in self.plans.items():
                if not isinstance(plan,dict) or plan.get('plan_id')!=plan_id:raise ValueError('Invalid plan mapping')
                operation_id=plan.get('_operation_id')
                if operation_id and self.operations.get(operation_id,{}).get('plan_id')!=plan_id:raise ValueError('Invalid consumed mapping')
            for operation_id,operation in self.operations.items():
                if not isinstance(operation,dict) or operation.get('operation_id')!=operation_id or self.plans.get(operation.get('plan_id'),{}).get('_operation_id')!=operation_id:raise ValueError('Invalid operation mapping')
            for op in self.operations.values():
                if op['active']:
                    op.update(state='unknown',active=False,finished_at=self.clock(),reinspection_required=True)
                    op['warnings'].append('Service restarted; unresolved effects were not replayed. External actions may have changed state.')
                    for target in op['targets']:
                        for s in target['steps']:
                            if s['intent_at'] is not None and s['outcome']=='pending':s.update(outcome='unknown',error_code='service_restarted')
        except FileNotFoundError:pass
        except (OSError,ValueError,KeyError,TypeError,AttributeError):
            self.plans={};self.operations={};self.journal_invalid=True
    def _persist(self):
        # Serial durability I/O never holds the lock used by operation/disk polling.
        with self.write_lock:
            if getattr(self,'journal_invalid',False):raise OSError('Journal unavailable')
            with self.lock:data=copy.deepcopy(dict(plans=self.plans,operations=self.operations))
            encoded=json.dumps(data,allow_nan=False,separators=(',',':')).encode('utf-8')
            if len(encoded)>JOURNAL_LIMIT:raise OSError('Journal size limit reached')
            self.state_dir.mkdir(mode=0o700,parents=True,exist_ok=True)
            if self.state_dir.is_symlink() or self.state_dir.stat().st_uid!=os.getuid():raise OSError('Unsafe journal directory')
            os.chmod(self.state_dir,0o700)
            path=self.state_dir/('journal-'+secrets.token_hex(8)+'.tmp')
            fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            try:
                with os.fdopen(fd,'wb') as f:f.write(encoded);f.flush();os.fsync(f.fileno())
                os.replace(path,self.state_dir/'journal.json')
                directory=os.open(self.state_dir,os.O_RDONLY|os.O_DIRECTORY)
                try:os.fsync(directory)
                finally:os.close(directory)
            finally:
                try:path.unlink()
                except FileNotFoundError:pass
    def _checkpoint(self,*updates):
        with self.write_lock:
            with self.lock:
                for record,changes in updates:record.update(changes)
            self._persist()
    def wait(self):
        for worker in (self.worker,self.disk_worker):
            if worker:worker.join(35)
    def dispatch(self,method,path,query='',body=None):
        try:
            pairs=urllib.parse.parse_qsl(query,keep_blank_values=True,strict_parsing=True,max_num_fields=2)
            q=dict(pairs)
            if len(q)!=len(pairs):raise DockerError(400,'Duplicate query key')
            if method=='GET' and path in ('/api/docker/detail','/api/docker/operation'):
                if set(q)!={'id'}:raise DockerError(400,'Exact id query required')
                if path.endswith('/detail'):
                    if not FULL.fullmatch(q['id']):raise DockerError(400,'Full container identity required')
                    return 200,self.detail(q['id'])
                with self.lock:
                    if q['id'] not in self.operations:raise DockerError(404,'Operation not found')
                    return 200,copy.deepcopy(self.operations[q['id']])
            if q:raise DockerError(400,'Query keys not allowed')
            if path=='/api/docker/disk' and method in ('GET','POST'):
                with self.lock:
                    if method=='POST':
                        if body!={} or not isinstance(body,dict):raise DockerError(400,'Empty object required')
                        if not self.disk['active']:
                            self.disk=self._disk('queued');self.disk_worker=threading.Thread(target=self._measure_disk,daemon=True);self.disk_worker.start()
                    return 200,copy.deepcopy(self.disk)
            if method=='POST' and path=='/api/docker/plans':return 200,self.plan(body)
            if method=='POST' and path=='/api/docker/execute':return 202,self.execute(body)
            raise DockerError(404,'Docker route not found')
        except DockerError as exc:
            result=dict(error=str(exc))
            if method=='POST' and path=='/api/docker/execute' and isinstance(body,dict) and isinstance(body.get('plan_id'),str):
                with self.lock:
                    plan=self.plans.get(body['plan_id'])
                    if not getattr(self,'journal_invalid',False) and plan is not None and not plan.get('_operation_id'):result['accepted']=False
            return exc.status,result
        except (ValueError,TypeError,KeyError):return 400,dict(error='Invalid Docker request')
        except Exception:return 503,dict(error='Docker request unavailable')
    def detail(self,id):
        session=Session(self)
        if id not in session.ids():raise DockerError(404,'Container not inventoried')
        rows=session.inspect([id]);row=rows[0];reason=None
        try:row=session.inspect([id],True)[0]
        except Exception:reason='size_unavailable'
        started=timestamp(row['started_at']);now=self.clock()
        row.update(uptime_seconds=now-started if row['state']=='running' and started is not None and started<=now else None,disk_status='unavailable' if row['writable_bytes'] is None else 'ready',disk_reason=reason or ('size_unavailable' if row['writable_bytes'] is None else None))
        row.update(cpu_percent=None,memory_bytes=None,stats_measured_at=None,accounting_domain='container',project_id=None,ownership_status='unverified',source='docker-inspect-compose-labels')
        with self.lock:row['activity']=self._activity(session.daemon,row)
        return dict(status='ready',measured_at=now,daemon_id=session.daemon,container=row,coverage=coverage())
    def observe_visible(self,inventory,epoch):
        """Enrich only existing visible state requests; never collect in a background loop."""
        inventory=copy.deepcopy(inventory);now=self.clock()
        with self.lock:
            if not epoch or epoch!=self.epoch or self.last_visible is None or not 0<=now-self.last_visible<=15:self.samples={}
            self.epoch=epoch;self.last_visible=now
            daemon=inventory.get('daemon_id')
            if daemon!=self.observed_daemon or inventory.get('context')!=self.observed_context or inventory.get('status')!='ready':self.samples={}
            self.observed_daemon=daemon;self.observed_context=inventory.get('context')
            rows=inventory.get('containers',[])[:MAX_INVENTORY]
            visible_keys={(daemon,r.get('id'),r.get('started_at')) for r in rows}
            self.samples={k:v for k,v in self.samples.items() if k in visible_keys}
            for index,row in enumerate(rows):
                key=(daemon,row.get('id'),row.get('started_at'))
                sample=dict(measured_at=row.get('stats_measured_at'),**{k:row.get(k) for k in ('cpu_percent','memory_bytes','network_rx_bytes','network_tx_bytes','block_read_bytes','block_write_bytes')})
                old=self.samples.get(key,[])
                valid=index<64 and epoch and daemon and inventory.get('status')=='ready' and row.get('state')=='running' and row.get('io_counters_exact') is True and sample['measured_at'] is not None and 0<=now-sample['measured_at']<=75 and all(type(sample[k]) in (int,float) and math.isfinite(sample[k]) and sample[k]>=0 for k in ('cpu_percent','network_rx_bytes','network_tx_bytes','block_read_bytes','block_write_bytes'))
                if not valid:self.samples.pop(key,None)
                elif not old or sample['measured_at']!=old[-1]['measured_at']:
                    if old and (not 0<sample['measured_at']-old[-1]['measured_at']<=75 or any(sample[k]<old[-1][k] for k in ('network_rx_bytes','network_tx_bytes','block_read_bytes','block_write_bytes'))):old=[]
                    self.samples[key]=(old+[sample])[-60:]
                row['activity']=self._activity(daemon,row)
            while len(self.samples)>64:self.samples.pop(next(iter(self.samples)))
        return inventory
    def _activity(self,daemon,row):
        samples=self.samples.get((daemon,row['id'],row['started_at']),[])
        if self.last_visible is None or self.clock()-self.last_visible>15:samples=[]
        seconds=samples[-1]['measured_at']-samples[0]['measured_at'] if samples else 0
        active=any(s['cpu_percent']>=1 for s in samples) or (len(samples)>1 and any(samples[-1][k]>samples[0][k] for k in ('network_rx_bytes','network_tx_bytes','block_read_bytes','block_write_bytes')))
        classification='stopped_review' if row['state'] in ('exited','created') else 'active' if active else 'quiet_candidate' if seconds>=120 else 'insufficient'
        return dict(classification=classification,observed_seconds=seconds,sample_count=len(samples),measured_at=samples[-1]['measured_at'] if samples else None,coverage=coverage() if seconds>=120 else coverage('Continuous observation incomplete'),reasons=['Application usefulness and request counts are unknown.']+([] if seconds>=120 else ['At least 120 seconds of continuous complete visible observations required.','Exact byte I/O counters are required; rounded formatter sizes cannot establish quiet activity.']),samples=copy.deepcopy(samples))
    def _target(self,row,actions):return dict(kind='container',**{k:copy.deepcopy(row.get(k)) for k in ('id','name','created_at','started_at','state','compose_project','compose_service','writable_bytes','mounts')},steps=[step(x) for x in actions])
    def plan(self,body):
        if not isinstance(body,dict):raise DockerError(400,'Object required')
        operation=body.get('operation');project=operation=='project_down'
        if operation not in ('start','stop','restart','project_down') or set(body)!={'operation','project_name' if project else 'container_id'}:raise DockerError(400,'Invalid plan fields')
        value=body.get('project_name' if project else 'container_id')
        if not isinstance(value,str) or not value or len(value)>256 or (not project and not FULL.fullmatch(value)):raise DockerError(400,'Invalid target')
        session=Session(self);ids=session.ids();allrows=session.inspect(ids)
        rows=[r for r in allrows if r.get('compose_project')==value] if project else [r for r in allrows if r['id']==value]
        if not rows:raise DockerError(404,'Known target required')
        if len(rows)>MAX_ACTION_TARGETS:raise DockerError(409,'Project exceeds the 64 reviewed action target limit')
        if project and len({(r.get('compose_working_dir'),r.get('compose_config_files')) for r in rows})!=1:raise DockerError(409,'Ambiguous project identity')
        allowed={'start':('created','exited'),'stop':('running',),'restart':('running','created','exited'),'project_down':('running','created','exited')}
        if any(r['state'] not in allowed[operation] for r in rows):raise DockerError(409,'Container state does not permit operation')
        targets=[self._target(r,(['stop'] if r['state']=='running' else [])+['remove_container'] if project else [operation]) for r in rows]
        volumes={m['name'] for r in rows for m in r['mounts'] if m.get('type')=='volume' and m.get('name')}
        networks={n['id']:n for r in rows for n in r['networks'] if n.get('id')}
        now=self.clock();plan=dict(plan_id=secrets.token_hex(16),operation=operation,created_at=now,expires_at=now+60,nonce=secrets.token_urlsafe(24),confirmation='Confirm '+operation+' '+secrets.token_hex(4),effect=('Stop reviewed containers and remove their writable layers; retain all volumes, images and build cache.' if project else operation.capitalize()+' the reviewed exact container. Observed state does not establish application health.'),requires_irreversible_acknowledgement=project,targets=targets,retained_volumes=[dict(name=n,reason='preserved') for n in sorted(volumes)],retained_images=[dict(id=i,reason='preserved') for i in sorted({r['image_id'] for r in rows})],retained_networks=[dict(id=i,name=n.get('name'),reason='external_or_unverified') for i,n in networks.items()],coverage=coverage(),warnings=[])
        if operation in ('stop','restart') or project:plan['warnings'].append('Service interruption: Docker allows 10 seconds of grace, then may send SIGKILL.')
        if operation=='restart':plan['warnings'].append('Restart starts an already stopped service.')
        if project:plan['warnings']+=['Writable-layer data is lost; unknown size does not mean no data loss.','Anonymous volumes remain, but future Compose up may not reattach them automatically.','Networks are retained because external/shared ownership cannot be established safely.']
        with self.lock:
            self.plans={k:p for k,p in self.plans.items() if p.get('_operation_id') or (p.get('_session_id')==self.session_id and p['expires_at']>now)}
            if len(self.plans)>=100:raise DockerError(409,'Plan limit reached')
            self.plans[plan['plan_id']]=dict(plan,_endpoint=session.endpoint,_daemon=session.daemon,_context=session.context,_session_id=self.session_id,_rows=rows,_project=value if project else None)
        return plan
    def execute(self,body):
        if not isinstance(body,dict):raise DockerError(400,'Object required')
        # Duplicate acceptances serialize here; GET polling uses only the short state lock.
        with self.write_lock:
            with self.lock:
                p=self.plans.get(body.get('plan_id'))
                if not p:raise DockerError(409,'Plan unavailable')
                fields={'plan_id','nonce','confirmation'}|({'irreversible_acknowledged'} if p['operation']=='project_down' else set())
                if set(body)!=fields or ('irreversible_acknowledged' in fields and body['irreversible_acknowledged'] is not True):raise DockerError(400,'Exact confirmation and boolean acknowledgement required')
                if not all(isinstance(body.get(k),str) and secrets.compare_digest(body[k],p[k]) for k in ('nonce','confirmation')):raise DockerError(409,'Confirmation mismatch')
                if p.get('_operation_id'):return copy.deepcopy(self.operations[p['_operation_id']])
                if p.get('_session_id')!=self.session_id:raise DockerError(409,'Plan belongs to an earlier server session')
                if self.clock()>p['expires_at']:raise DockerError(409,'Plan expired')
                if self.worker and self.worker.is_alive():raise DockerError(409,'Another Docker operation is active')
                operation_id=secrets.token_hex(16)
                warnings=list(p['warnings'])
                for kind,key in (('volume','retained_volumes'),('image','retained_images'),('network','retained_networks')):
                    for resource in p[key]:warnings.append('Retained '+kind+': '+' '.join(str(resource[k]) for k in ('name','id') if resource.get(k))+' ('+resource['reason']+').')
                op=dict(operation_id=operation_id,plan_id=p['plan_id'],operation=p['operation'],state='queued',active=True,started_at=self.clock(),finished_at=None,targets=copy.deepcopy(p['targets']),warnings=warnings,reinspection_required=False)
                p['_operation_id']=operation_id;self.operations[operation_id]=op
            try:self._persist()
            except OSError:
                with self.lock:p.pop('_operation_id',None);self.operations.pop(operation_id,None)
                raise DockerError(503,'Durable journal unavailable; no action accepted')
            with self.lock:
                self.worker=threading.Thread(target=self._perform,args=(p,op),daemon=True,name='docker-action');result=copy.deepcopy(op)
            self.worker.start()
            return result
    def _fresh(self,p,expected):
        session=Session(self,20)
        if (session.endpoint,session.daemon,session.context)!=(p['_endpoint'],p['_daemon'],p['_context']):raise DockerError(409,'Daemon or context changed')
        ids=session.ids()
        if p['_project']:
            rows=session.inspect(ids);members=[r for r in rows if r.get('compose_project')==p['_project']]
            if {r['id'] for r in members}!={r['id'] for r in expected.values()}:raise DockerError(409,'Project membership changed')
        else:rows=session.inspect([i for i in expected if i in ids])
        current={r['id']:r for r in rows}
        for id,row in expected.items():
            if id not in current or any(current[id].get(k)!=row.get(k) for k in IDENTITY) or current[id]['mounts']!=row['mounts'] or current[id]['networks']!=row['networks']:raise DockerError(409,'Reviewed container identity changed')
        return session
    def _perform(self,p,op):
        expected={r['id']:copy.deepcopy(r) for r in p['_rows']};done=0
        try:
            self._checkpoint((op,dict(state='running')))
            for target in op['targets']:
                for s in target['steps']:
                    try:
                        self._fresh(p,expected)
                        self._checkpoint((s,dict(intent_at=self.clock())))
                        session=self._fresh(p,expected)
                        action=s['action'];id=target['id']
                        args=['container',{'remove_container':'rm'}.get(action,action)]+(['--timeout','10'] if action in ('stop','restart') else [])+[id]
                        session.deadline=time.monotonic()+15
                        session.run(args,15)
                        fresh=Session(self,10)
                        if (fresh.endpoint,fresh.daemon,fresh.context)!=(p['_endpoint'],p['_daemon'],p['_context']):raise DockerError(409,'Daemon changed after action')
                        ids=fresh.ids()
                        if action=='remove_container':
                            if id in ids:raise DockerError(409,'Removal postcondition failed')
                            expected.pop(id)
                        else:
                            row=fresh.inspect([id])[0];before=expected[id]
                            immutable=[k for k in IDENTITY if k not in ('state','started_at','finished_at')]
                            if any(row.get(k)!=before.get(k) for k in immutable):raise DockerError(409,'Postcondition identity changed')
                            if action=='stop':valid=row['state'] in ('created','exited') and row['started_at']==before['started_at']
                            else:
                                start=timestamp(row['started_at']);valid=row['state']=='running' and start is not None and start>=s['intent_at'] and row['started_at']!=before['started_at']
                            if not valid:raise DockerError(409,'Action postcondition failed')
                            expected[id]=row
                        self._checkpoint((s,dict(outcome='succeeded',verified_at=self.clock())))
                        done+=1
                    except TimeoutError:
                        with self.lock:s.update(outcome='unknown',error_code='action_timeout');op.update(state='unknown',reinspection_required=True)
                        raise
                    except Exception:
                        with self.lock:s.update(outcome='blocked' if s['intent_at'] is None else 'failed',error_code='revalidation_or_action_failed');op.update(state='partial' if done else 'failed',reinspection_required=True)
                        raise
            with self.lock:op['state']='completed'
        except Exception:
            with self.lock:
                if op['state'] in ('queued','running'):op.update(state='unknown',reinspection_required=True)
        finally:
            try:self._checkpoint((op,dict(active=False,finished_at=self.clock())))
            except OSError:
                with self.lock:op.update(state='unknown',active=False,reinspection_required=True)
            docker.invalidate()
    def _measure_disk(self):
        result=self._disk('running');reasons=[];result['coverage']=coverage()
        with self.lock:self.disk=copy.deepcopy(result)
        try:
            session=Session(self,30);ids=session.ids()
            if len(ids)>MAX_ACTION_TARGETS:reasons.append('Container size measurements limited to 64 of '+str(len(ids))+' containers')
            # One bounded batch and one explicit formatter call share the 30-second budget.
            try:rows=session.inspect(ids[:MAX_ACTION_TARGETS],True)
            except Exception:
                rows=[];reasons.append('Container size measurement unavailable')
            if any(r['writable_bytes'] is None or r['rootfs_bytes'] is None for r in rows):reasons.append('Some container sizes unavailable')
            result['containers']=[dict(id=r['id'],writable_bytes=r['writable_bytes'],rootfs_bytes=r['rootfs_bytes'],disk_status='ready' if r['writable_bytes'] is not None else 'unavailable',disk_reason=None if r['writable_bytes'] is not None else 'size_unavailable') for r in rows]
            try:
                raw=json.loads(session.run(['system','df','-v','--format','{{json .}}'],8))
                for name in ('Volumes','Images'):
                    group=raw.get(name,[])
                    if not isinstance(group,list):raise ValueError()
                    if len(group)>64:reasons.append('Disk rows truncated')
                    for r in group[:64]:
                        if name=='Volumes':result['volumes'].append(dict(name=r.get('Name'),size_bytes=docker._memory(r.get('Size')),links=int(r['Links']) if str(r.get('Links','')).isdigit() else None,status='estimate' if docker._memory(r.get('Size')) is not None else 'unavailable'))
                        else:result['images'].append(dict(id=r.get('ID'),size_bytes=docker._memory(r.get('Size')),shared_bytes=docker._memory(r.get('SharedSize')),unique_bytes=docker._memory(r.get('UniqueSize')),status='estimate' if docker._memory(r.get('Size')) is not None else 'unavailable'))
            except Exception:reasons.append('Verbose disk usage unavailable; sizes remain unknown')
            backing=Path.home()/'Library/Containers/com.docker.docker/Data/vms/0/data/Docker.raw'
            try:
                st=backing.lstat()
                if stat.S_ISREG(st.st_mode):result.update(docker_backing_bytes=st.st_blocks*512,docker_backing_logical_bytes=st.st_size)
            except OSError:pass
            result['coverage']=coverage(*reasons)
            result.update(status='completed' if result['coverage']['complete'] else 'partial',active=False,measured_at=self.clock())
        except Exception:result.update(status='failed',active=False,measured_at=self.clock(),coverage=coverage('Docker disk measurement unavailable'))
        with self.lock:self.disk=result
