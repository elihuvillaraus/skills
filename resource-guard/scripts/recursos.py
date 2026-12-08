#!/usr/bin/env python3
"""Local macOS resource monitor and cooperative FIFO test queue. Standard library only."""
import argparse
import concurrent.futures
import contextlib
import ctypes
import datetime
import fcntl
import functools
import http.server
import json
import os
import plistlib
import urllib.parse
from pathlib import Path
import re
import secrets
import shlex
import shutil
import signal
import subprocess
import sys
import threading
import time
import uuid

sys.path.insert(0,str(Path(__file__).resolve().parent))
from resource_docker import docker_inventory_cached, configure as configure_docker
import resource_storage
import resource_docker_actions
import resource_worktrees
import resource_capacity

ROOT = Path(__file__).resolve().parent.parent
STATE = Path(os.environ.get("RESOURCE_GUARD_STATE", str(Path.home() / "Library/Application Support/resource-guard")))
ACTIVE = {"queued", "running"}
_cwd_cache = {}
_cpu_previous = None
_core_previous = None
_process_previous = {}
_process_history = {}
_process_lock = threading.Lock()


# Project attribution and review evidence use cached, identity-bound observations.
import copy
import math
import stat
import selectors

_resource_lock = threading.RLock()
_origin_cache = {}
_origin_thread = None
_origin_started = 0
_alert_runs = {}
_observation_epoch = None
_observation_baseline = 0
_observation_clock = None
_alert_current = {}
DEFAULT_ALERT_SETTINGS = dict(version=1, age_seconds=86400, low_cpu_percent=1, low_cpu_seconds=900, max_gap_seconds=24, enabled=True)


def bounded_command(argv, timeout=3, env=None, stdout_limit=1048576, allowed_returncodes=(0,)):
    """Drain bounded pipes and reap only this invocation's child on any failure."""
    child=subprocess.Popen(argv,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env or {**os.environ,'LC_ALL':'C'})
    selector=selectors.DefaultSelector();output=bytearray();errors=0;deadline=time.monotonic()+timeout
    for stream in (child.stdout,child.stderr):
        os.set_blocking(stream.fileno(),False);selector.register(stream,selectors.EVENT_READ)
    try:
        while selector.get_map():
            remaining=deadline-time.monotonic()
            if remaining<=0:raise subprocess.TimeoutExpired(argv,timeout)
            for key,_ in selector.select(min(remaining,.1)):
                chunk=os.read(key.fileobj.fileno(),65536)
                if not chunk:selector.unregister(key.fileobj);continue
                if key.fileobj is child.stdout:
                    if len(output)+len(chunk)>stdout_limit:raise ValueError('Salida excede el límite permitido.')
                    output.extend(chunk)
                else:
                    errors+=len(chunk)
                    if errors>65536:raise ValueError('Diagnóstico excede el límite permitido.')
        child.wait(timeout=max(.001,deadline-time.monotonic()))
        if child.returncode not in allowed_returncodes:raise OSError('Consulta local no disponible.')
        return output.decode('utf-8',errors='strict')
    finally:
        selector.close()
        if child.poll() is None:
            child.terminate()
            try:child.wait(timeout=.2)
            except subprocess.TimeoutExpired:child.kill();child.wait()
        child.stdout.close();child.stderr.close()


def _safe_metadata(path,limit=8192):
    fd=os.open(path,os.O_RDONLY|os.O_NONBLOCK|getattr(os,'O_NOFOLLOW',0))
    try:
        info=os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size>limit:raise ValueError('Metadatos no regulares o demasiado grandes.')
        value=os.read(fd,limit+1)
        if len(value)>limit:raise ValueError('Metadatos demasiado grandes.')
        return value.decode('utf-8')
    finally:os.close(fd)


def _unknown_origin(reason='Origen pendiente de recopilación.'):
    return dict(status='unknown',cwd=None,canonical_path=None,project_id='unknown',display_name='Origen desconocido',source='none',observed_at=None,reason=reason)


def project_identity(cwd, budget=None):
    if not isinstance(cwd,str) or not os.path.isabs(cwd) or any(ord(c)<32 or ord(c)==127 for c in cwd):raise ValueError('Carpeta no fiable.')
    canonical=os.path.realpath(cwd)
    if not os.path.isdir(canonical):raise ValueError('Carpeta desaparecida o sin permiso.')
    folder=Path(canonical);repository=None
    for _ in range(64):
        if budget is not None:
            budget['probes']+=1
            if budget['probes']>256 or time.monotonic()>budget['deadline']:raise TimeoutError('Presupuesto de origen agotado.')
        marker=folder/'.git'
        try:
            info=marker.lstat()
            if stat.S_ISDIR(info.st_mode):repository=str(folder);break
            text=_safe_metadata(marker)
            if not text.startswith('gitdir: ') or '\n' in text.strip():raise ValueError('Metadatos git inválidos.')
            target=text.strip()[8:]
            if not target or any(ord(c)<32 for c in target):raise ValueError('Metadatos git inválidos.')
            repository=str(folder);break
        except FileNotFoundError:pass
        if folder.parent==folder:break
        folder=folder.parent
    else:raise ValueError('Más de 64 carpetas antecesoras.')
    path=repository or canonical
    return dict(id='path:'+path,name=path,canonical_path=path,repository_path=repository)


def _cached_project_identity(path):
    with _resource_lock:
        return next((dict(id=o["project_id"],canonical_path=o["canonical_path"]) for _,o in _origin_cache.values() if o.get("status")=="known" and path in {o.get("cwd"),o.get("canonical_path")}),None)

configure_docker(project_resolver=_cached_project_identity)

def _origin_worker(selected, now):
    global _origin_thread
    results={};deadline=time.monotonic()+3
    try:
        output=bounded_command(['lsof','-a','-p',','.join(str(r['pid']) for r in selected),'-d','cwd','-F0pn'],timeout=max(.001,deadline-time.monotonic()),allowed_returncodes=(0,1))
        found={};pid=None;invalid=set()
        for field in output.split('\0'):
            field=field.lstrip('\n')
            if field.startswith('p') and field[1:].isdigit():pid=int(field[1:])
            elif field.startswith('n') and pid is not None:
                path=field[1:]
                if any(ord(c)<32 or ord(c)==127 for c in path):invalid.add(pid)
                elif pid in found and found[pid]!=path:invalid.add(pid)
                else:found[pid]=path
        live=parse_process_rows(bounded_command(['ps','-p',','.join(str(r['pid']) for r in selected),'-o','pid=,ppid=,pgid=,%cpu=,rss=,etime=,lstart=,tty=,state=,uid=,command='],timeout=max(.001,deadline-time.monotonic())))
        identities={(r['pid'],r['start']) for r in live};budget=dict(probes=0,deadline=deadline);directories={}
        for row in selected:
            key=(row['pid'],row['start']);origin=_unknown_origin('Sin carpeta fiable; permiso insuficiente o carpeta ausente.')
            try:
                if key not in identities:raise ValueError('El proceso terminó o cambió de identidad.')
                if row['pid'] in invalid:raise ValueError('Ruta con caracteres de control; evidencia rechazada.')
                if row['pid'] in found:
                    path=found[row['pid']]
                    if path not in directories:directories[path]=project_identity(path,budget)
                    project=directories[path]
                    origin=dict(status='known',cwd=found[row['pid']],canonical_path=project['canonical_path'],project_id=project['id'],display_name=project['name'],repository_path=project['repository_path'],source='cwd:lsof',observed_at=now,reason=None)
            except (OSError,ValueError,TimeoutError) as exc:origin=_unknown_origin(str(exc))
            results[key]=(now,origin)
    except (OSError,ValueError,UnicodeError,subprocess.SubprocessError):
        results={(r['pid'],r['start']):(now,_unknown_origin('Permiso insuficiente, tiempo agotado o evidencia incompleta.')) for r in selected}
    finally:
        with _resource_lock:
            _origin_cache.update(results)
            while len(_origin_cache)>512:_origin_cache.pop(next(iter(_origin_cache)))


def collect_origins(rows, now):
    global _origin_thread,_origin_started
    unique={(r['pid'],r['start']):r for r in rows};live=set(unique)
    roots=agent_roots(list(unique.values()));root_ids={r['pid'] for r in roots}
    eligible=[r for r in unique.values() if r.get('uid')==os.getuid() and r.get('pid',0)>1]
    chosen=sorted(eligible,key=lambda r:(-r.get('cpu',0),r['pid']))[:64]+sorted(roots,key=lambda r:r['pid'])[:64]
    associated=[]
    for root in roots:associated.extend(children(list(unique.values()),root['pid']))
    chosen+=sorted(associated,key=lambda r:r['pid'])[:128]
    chosen=list({(r['pid'],r['start']):r for r in chosen}.values())[:256];chosen_keys={(r['pid'],r['start']) for r in chosen}
    with _resource_lock:
        for key in list(_origin_cache):
            if key not in chosen_keys:_origin_cache.pop(key,None)
        cached={key:value for key,value in _origin_cache.items() if key in live and 0<=now-value[0]<60}
        retained={key:dict(value[1],reason='Carpeta anterior; actualización pendiente') for key,value in _origin_cache.items() if key in live and 60<=now-value[0]<=120 and value[1]['status']=='known'}
        pending=[r for r in chosen if (r['pid'],r['start']) not in cached]
        if pending and (_origin_thread is None or not _origin_thread.is_alive()):
            _origin_started=time.monotonic();_origin_thread=threading.Thread(target=_origin_worker,args=(pending,now),daemon=True);_origin_thread.start()
        timed_out=time.monotonic()-_origin_started>3
    origins={key:copy.deepcopy(cached[key][1]) if key in cached else copy.deepcopy(retained[key]) if key in retained else _unknown_origin('No recopilado por límite de presupuesto.' if key not in chosen_keys else 'Origen incompleto: tiempo agotado.' if timed_out else 'Origen pendiente de recopilación.') for key in live}
    by_pid={r['pid']:r for r in unique.values()}
    for key,row in unique.items():
        if origins[key]['status']=='known' or row['pid'] in root_ids:continue
        parent=row.get('ppid');seen={row['pid']}
        for _ in range(64):
            if parent in seen or parent not in by_pid:break
            seen.add(parent);ancestor=by_pid[parent];ancestor_key=(parent,ancestor['start'])
            if parent in root_ids:
                if origins[ancestor_key]['status']=='known':
                    origins[key]=dict(origins[ancestor_key],source='ancestor-session',reason=origins[ancestor_key].get('reason') or 'Sesión antecesora reconocida más cercana')
                break
            parent=ancestor.get('ppid')
    for key,row in unique.items():
        if process_family(row)=='virtualization':
            origins[key]=dict(_unknown_origin('Proceso de virtualización compartido; sin atribución exclusiva.'),status='shared',project_id='shared',display_name='Compartido')
    known=sum(o['status']=='known' for o in origins.values())
    return origins,dict(eligible_count=len(unique),queried_count=len(pending),cached_count=len(cached)+len(retained),known_count=known,unknown_count=len(unique)-known,truncated=len(chosen_keys)<len(unique),measured_at=now,max_identities=256)


def build_projects(rows,agents,origins):
    groups={};sessions={(a['pid'],a['start']) for a in agents}
    newest=max((r.get('measured_at') or 0 for r in rows),default=0)
    for key,row in {(r['pid'],r['start']):r for r in rows}.items():
        origin=origins.get(key) or _unknown_origin();pid=origin['project_id']
        group=groups.setdefault(pid,dict(id=pid,name=origin['display_name'],canonical_path=origin.get('canonical_path'),repository_path=origin.get('repository_path'),identities=[],session_identities=[],providers=[],own_cpu=None,core_equivalents=None,rss_bytes=0,measured_count=0,process_count=0,interval_start=None,interval_end=None,intervals_equal=True,limitations=['Suma de RSS; puede contar páginas compartidas varias veces.']))
        if origin.get('reason')=='Carpeta anterior; actualización pendiente' and origin['reason'] not in group['limitations']:group['limitations'].append(origin['reason'])
        identity=dict(pid=key[0],start=key[1]);group['identities'].append(identity)
        if key in sessions:group['session_identities'].append(identity)
        provider=row.get('provider') or (agent_provider(row) if 'command' in row else None)
        if provider and provider not in group['providers']:group['providers'].append(provider)
        group['rss_bytes']+=row.get('rss_bytes',0);group['process_count']+=1
        if row.get('cpu_status')=='measured' and row.get('cpu') is not None and (row.get('interval_start') is None or 0<(row.get('interval_end') or 0)-row['interval_start']<=24) and (not newest or row.get('interval_end') is not None and 0<=newest-row['interval_end']<=24):
            group['own_cpu']=(group['own_cpu'] or 0)+row['cpu'];group['measured_count']+=1
            window=(row.get('interval_start'),row.get('interval_end'))
            if group['measured_count']==1:group['interval_start'],group['interval_end']=window
            elif window!=(group['interval_start'],group['interval_end']):group['intervals_equal']=False
    for group in groups.values():
        if group['own_cpu'] is not None:group['core_equivalents']=group['own_cpu']/100
        if group['measured_count']<group['process_count']:group['limitations'].append('CPU parcial; identidades sin medición excluidas.')
        if not group['intervals_equal']:group['limitations'].append('Ventanas mezcladas; suma sin reconciliación exacta del host.')
    return sorted(groups.values(),key=lambda p:-(p['own_cpu'] or 0))


def _validated_preferences(value):
    if not isinstance(value,dict) or set(value)-{'settings','suppressions','warning'}:raise ValueError('Preferencias inválidas.')
    settings=value.get('settings')
    if not isinstance(settings,dict) or set(settings)!=set(DEFAULT_ALERT_SETTINGS):raise ValueError('Campos de preferencias inválidos.')
    if type(settings['version']) is not int or settings['version']!=1 or type(settings['enabled']) is not bool:raise ValueError('Versión inválida.')
    for key,lo,hi in [('age_seconds',60,31536000),('low_cpu_percent',0,100),('low_cpu_seconds',15,604800),('max_gap_seconds',1,300)]:
        n=settings[key]
        if type(n) not in (int,float) or not math.isfinite(n) or not lo<=n<=hi:raise ValueError('Umbral inválido.')
    suppressions=value.get('suppressions',[])
    if not isinstance(suppressions,list) or len(suppressions)>512:raise ValueError('Supresiones inválidas.')
    for item in suppressions:
        if not isinstance(item,dict) or set(item)!={'id','episode','mode','until'} or any(not isinstance(item[k],str) or not 0<len(item[k])<=256 for k in ['id','episode']) or item['mode'] not in ['acknowledge','snooze']:raise ValueError('Supresión inválida.')
        until=item['until']
        if item['mode']=='snooze' and (type(until) not in (int,float) or not math.isfinite(until)):raise ValueError('Vencimiento inválido.')
        if item['mode']=='acknowledge' and until is not None:raise ValueError('Reconocimiento inválido.')
    return dict(settings=dict(settings),suppressions=copy.deepcopy(suppressions),warning=None)


def load_alert_preferences():
    with _resource_lock:
        try:return _validated_preferences(json.loads(_safe_metadata(STATE/'alert-preferences.json',131072)))
        except FileNotFoundError:return dict(settings=dict(DEFAULT_ALERT_SETTINGS),suppressions=[],warning=None)
        except (OSError,ValueError,UnicodeError):return dict(settings=dict(DEFAULT_ALERT_SETTINGS),suppressions=[],warning='Preferencias dañadas; valores predeterminados recuperables.')


def save_alert_preferences(value):
    validated=_validated_preferences(value)
    with _resource_lock:
        initialize();write_json(STATE/'alert-preferences.json',validated)


def evaluate_alerts(rows,projects,settings,now,monotonic_now):
    global _alert_current
    alerts=[];live={(r['pid'],r['start']) for r in rows}
    for key in list(_alert_runs):
        if key not in live:_alert_runs.pop(key,None)
    if not settings['enabled']:_alert_runs.clear();return []
    for row in {(r['pid'],r['start']):r for r in rows}.values():
        if not row.get('_alert_eligible') and not row.get('provider') and not ('command' in row and agent_provider(row)):continue
        key=(row['pid'],row['start']);a=row.get('interval_start');b=row.get('interval_end');run=_alert_runs.get(key)
        valid=row.get('cpu_status')=='measured' and type(a) in (int,float) and type(b) in (int,float) and 0<b-a<=settings['max_gap_seconds'] and 0<=now-b<=settings['max_gap_seconds']
        if valid and run and b==run['end']:pass
        elif valid and a>=_observation_baseline and row.get('own_cpu',row.get('cpu',0))<settings['low_cpu_percent'] and (not run or a>=run['end'] and a-run['end']<=.05):
            if not run:run=dict(seconds=0,end=a,episode=str(uuid.uuid4()))
            run.update(seconds=run['seconds']+(row.get('observed_seconds') or b-a),end=b);_alert_runs[key]=run
        else:_alert_runs.pop(key,None);run=None
        age=row.get('age_seconds',0)>=settings['age_seconds'];low=bool(run and run['seconds']>=settings['low_cpu_seconds'])
        if not age and not low:continue
        active=row.get('_active_managed_test',False) or row.get('_busy_descendants',False)
        kind='possible_forgotten' if age and low and not active else 'low_cpu' if low else 'age'
        subject=f"{key[0]}:{key[1]}";episode=run['episode'] if low else 'age:'+subject
        facts=[]
        if age:facts.append(('Sesión antigua' if row.get('provider') else 'Proceso antiguo')+'; edad no prueba inactividad.')
        if low:facts.append(f"CPU propia baja observada durante {run['seconds']:.0f} segundos; CPU baja no prueba abandono; los hijos tienen actividad independiente.")
        if row.get('ppid')==1:facts.append('PPID 1 es contexto, no prueba abandono.')
        alerts.append(dict(id=kind+':'+subject,episode=episode,kind=kind,subject_id=subject,title='Posiblemente olvidada' if kind=='possible_forgotten' else 'CPU baja observada' if low else ('Sesión antigua' if row.get('provider') else 'Proceso antiguo'),evidence=facts,measured_at=now,observed_seconds=run['seconds'] if low else 0,coverage='continuous' if low else 'age_only',confidence='possible' if kind=='possible_forgotten' else 'observed',review_action='process_detail',identity=dict(pid=key[0],start=key[1]),snoozed_until=None,acknowledged=False))
    _alert_current={a['id']:a for a in alerts}
    return alerts


def docker_review_alerts(inventory,settings,now):
    if not settings['enabled'] or inventory.get('status')!='ready':return []
    alerts=[];context=inventory.get('context') or 'local'
    for item in inventory.get('containers',[])[:64]:
        reason=None;observed=0;state=item.get('state')
        if state in {'exited','dead','created'}:
            try:
                stamp=item.get('finished_at') or item.get('created_at')
                age=now-datetime.datetime.fromisoformat(stamp.replace('Z','+00:00')).timestamp()
                if age>=settings['age_seconds']:reason='Contenedor detenido antiguo; puede retener datos y espacio. Su estado no autoriza eliminarlo.'
            except (ValueError,TypeError,AttributeError):pass
        elif state=='running' and type(item.get('cpu_percent')) in (int,float) and item['cpu_percent']<settings['low_cpu_percent'] and item.get('stats_measured_at') is not None and 0<=now-item['stats_measured_at']<=settings['max_gap_seconds']:
            reason='Servicio con CPU baja; uso no determinado. Medición del contenedor, separada del host.'
        if reason:
            subject=context+':'+item['id'];episode=state+':'+str(item.get('finished_at') or item.get('created_at'))
            alerts.append(dict(id='docker_review:'+subject,episode=episode,kind='docker_review',subject_id=subject,title='Revisar contenedor · '+item.get('name',item['id']),evidence=[reason],measured_at=inventory.get('measured_at') or now,observed_seconds=observed,coverage='age_only' if state!='running' else 'partial',confidence='possible',review_action='docker_detail',identity=None,snoozed_until=None,acknowledged=False))
    for item in inventory.get('images',[])[:64]:
        subject=context+':image:'+item['id']
        alerts.append(dict(id='docker_review:'+subject,episode='dangling:'+str(item.get('created_at')),kind='docker_review',subject_id=subject,title='Revisar imagen sin etiqueta',evidence=['Imagen dangling; puede ocupar espacio. No demuestra que sea seguro eliminarla.'],measured_at=inventory.get('measured_at') or now,observed_seconds=0,coverage='age_only',confidence='possible',review_action='docker_detail',identity=None,snoozed_until=None,acknowledged=False))
    return alerts


def observe_alerts(rows,projects,settings,now,monotonic_now,epoch,docker=None):
    global _observation_epoch,_observation_baseline,_observation_clock
    if epoch is not None:
        try:
            if len(epoch)!=36 or str(uuid.UUID(epoch))!=epoch.lower():raise ValueError()
        except (ValueError,TypeError,AttributeError):raise ValueError('Observación inválida.')
    with _resource_lock:
        reset=epoch!=_observation_epoch or epoch is None
        if _observation_clock:
            wall,mono=_observation_clock
            reset=reset or now<wall or monotonic_now<mono or abs((now-wall)-(monotonic_now-mono))>2 or monotonic_now-mono>settings['max_gap_seconds']
        if reset:_alert_runs.clear();_observation_baseline=now
        _observation_epoch=epoch;_observation_clock=(now,monotonic_now)
        candidates=[dict(r,_alert_eligible=True) for r in rows if r.get('provider') or r.get('_alert_eligible') or ('command' in r and agent_provider(r))]
        if reset or epoch is None:candidates=[dict(r,cpu_status='unavailable') for r in candidates]
        alerts=evaluate_alerts(candidates,projects,settings,now,monotonic_now)
        alerts.extend(docker_review_alerts(docker or {},settings,now))
        _alert_current.update({a['id']:a for a in alerts})
        prefs=load_alert_preferences();suppressed=set();suppressed_ids=set()
        current_episodes={(a['id'],a['episode']) for a in alerts}
        subjects={f"{r['pid']}:{r['start']}" for r in rows}|{a['subject_id'] for a in alerts}
        retained=[s for s in prefs['suppressions'] if any(s['id'].endswith(':'+subject) for subject in subjects) and (s['mode']!='acknowledge' or (s['id'],s['episode']) in current_episodes)]
        if retained!=prefs['suppressions']:
            prefs['suppressions']=retained
            try:save_alert_preferences(prefs)
            except OSError:pass
        ends={f"{r['pid']}:{r['start']}":r.get('interval_end') or 0 for r in rows}
        for alert in alerts:
            if alert['review_action']=='docker_detail':ends[alert['subject_id']]=(docker or {}).get('measured_at') or 0
        for suppression in prefs['suppressions']:
            if suppression['mode']=='acknowledge':
                suppressed.add((suppression['id'],suppression['episode']))
            elif suppression['until']>now or any(a['id']==suppression['id'] and ends.get(a['subject_id'],0)<=suppression['until'] for a in alerts):
                suppressed_ids.add(suppression['id'])
        return [a for a in alerts if a['id'] not in suppressed_ids and (a['id'],a['episode']) not in suppressed]


def update_alert_preferences(data):
    if set(data)!={'settings'}:raise ValueError('Campos desconocidos.')
    with _resource_lock:
        value=load_alert_preferences();value['settings']=data['settings'];save_alert_preferences(value);return load_alert_preferences()


def acknowledge_alert(data):
    if set(data)-{'id','episode','mode','seconds'} or not {'id','episode','mode'}<=set(data):raise ValueError('Campos inválidos.')
    with _resource_lock:
        alert=_alert_current.get(data['id'])
        if not alert or alert['episode']!=data['episode']:raise ValueError('Episodio desconocido.')
        if data['mode'] not in ['acknowledge','snooze']:raise ValueError('Modo inválido.')
        if data['mode']=='snooze' and (type(data.get('seconds')) is not int or data['seconds'] not in [3600,86400]):raise ValueError('Duración inválida.')
        if data['mode']=='acknowledge' and 'seconds' in data:raise ValueError('Duración inesperada.')
        value=load_alert_preferences();now=time.time()
        value['suppressions']=[s for s in value['suppressions'] if s['id']!=data['id'] and (s['mode']=='acknowledge' or s['until']>now)][-511:]
        value['suppressions'].append(dict(id=data['id'],episode=data['episode'],mode=data['mode'],until=now+data['seconds'] if data['mode']=='snooze' else None))
        save_alert_preferences(value);return load_alert_preferences()


def command(args, timeout=10):
    return subprocess.check_output(args, text=True, stderr=subprocess.DEVNULL, timeout=timeout, env={**os.environ,'LC_ALL':'C'}).strip()


def initialize():
    STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    STATE.chmod(0o700)
    (STATE / "jobs").mkdir(exist_ok=True, mode=0o700)


def write_json(path, value):
    temp = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as stream:
        json.dump(value, stream, ensure_ascii=False)
    os.replace(temp, path)


def read_json(path):
    try:
        return json.loads(path.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def job_path(job_id):
    if not re.fullmatch(r"[0-9a-f]{12}", job_id):
        raise ValueError("ID de tarea inválido.")
    return STATE / "jobs" / (job_id + ".json")


@contextlib.contextmanager
def queue_guard(timeout=None, cancelled=None):
    initialize()
    with (STATE / "queue.lock").open("a") as lock:
        deadline = None if timeout is None else time.monotonic() + max(0, timeout)
        while True:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if cancelled and cancelled():
                    raise InterruptedError("Adquisición de metadatos cancelada.")
                if deadline is not None and time.monotonic() >= deadline:
                    raise TimeoutError("Tiempo agotado al adquirir la guarda de metadatos.")
                time.sleep(min(.05, max(.001, deadline-time.monotonic())) if deadline is not None else .05)
        yield


def elapsed_seconds(value):
    days, _, clock = value.rpartition("-")
    values = [int(x) for x in clock.split(":")]
    seconds = sum(v * 60**i for i, v in enumerate(reversed(values)))
    return seconds + (int(days) * 86400 if days else 0)


PROCESS_FIELDS="pid=,ppid=,pgid=,%cpu=,rss=,etime=,lstart=,tty=,stat=,uid=,command="


def parse_process_rows(output, include_zombies=False):
    rows = []
    for line in output.splitlines():
        p = line.split(None, 14)
        if len(p) != 15 or (p[12].startswith("Z") and not include_zombies):
            continue
        rows.append({"pid": int(p[0]), "ppid": int(p[1]), "pgid": int(p[2]),
                     "cpu": float(p[3]), "rss_bytes": int(p[4]) * 1024,
                     "age": p[5], "age_seconds": elapsed_seconds(p[5]),
                     "start": " ".join(p[6:11]), "tty": p[11], "state": p[12], "uid": int(p[13]), "command": p[14]})
    return rows



def process_rows(timeout=10):
    return parse_process_rows(command(['ps','-axo',PROCESS_FIELDS],timeout=timeout))


def process_row(pid,timeout=10,include_zombies=False):
    if isinstance(pid,bool) or not isinstance(pid,int) or pid<=0:
        return None
    rows=parse_process_rows(command(['ps','-p',str(pid),'-o',PROCESS_FIELDS],timeout=timeout),include_zombies)
    return next((row for row in rows if row['pid']==pid),None)


def normalized_start(value):
    if not isinstance(value,str): return None
    tokens=value.lower().split()
    if len(tokens)!=5: return None
    weekdays={'mon':0,'tue':1,'wed':2,'thu':3,'fri':4,'sat':5,'sun':6,'lun.':0,'mar.':1,'mié.':2,'jue.':3,'vie.':4,'sáb.':5,'dom.':6}
    months={name:index+1 for index,name in enumerate(['jan','feb','mar','apr','may','jun','jul','aug','sep','oct','nov','dec'])}
    months.update(ene=1,abr=4,ago=8,sept=9,dic=12)
    weekday,second,third,clock,year=tokens
    month,day=(third,second) if second.isdigit() else (second,third)
    try:
        hour,minute,sec=map(int,clock.split(':'))
        date=datetime.datetime(int(year),months[month],int(day),hour,minute,sec)
        if weekdays.get(weekday)!=date.weekday(): return None
        return date
    except (ValueError,KeyError):
        return None


def same_start(first,second):
    if isinstance(first,str) and first and first==second: return True
    parsed=normalized_start(first)
    return parsed is not None and parsed==normalized_start(second)

@functools.cache
def mach_seconds_per_tick():
    lib=ctypes.CDLL('/usr/lib/libSystem.B.dylib')
    timebase=(ctypes.c_uint32 * 2)()
    lib.mach_timebase_info.argtypes=[ctypes.c_void_p]
    lib.mach_timebase_info.restype=ctypes.c_int
    if lib.mach_timebase_info(ctypes.byref(timebase)) or not timebase[1]:
        raise OSError('Mach timebase unavailable')
    return timebase[0]/timebase[1]/1e9


def process_cpu_seconds(pid):
    # rusage_info_v2 starts with UUID, then user/system Mach absolute ticks.
    try:
        lib = ctypes.CDLL('/usr/lib/libproc.dylib')
        lib.proc_pid_rusage.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_void_p]
        buf = ctypes.create_string_buffer(256)
        if lib.proc_pid_rusage(pid, 2, ctypes.byref(buf)) != 0:
            return None
        values = (ctypes.c_uint64 * 2).from_buffer(buf, 16)
        return sum(values) * mach_seconds_per_tick()
    except (OSError, AttributeError):
        return None


def measure_processes(rows, cumulative=None, now=None):
    global _process_previous
    now = time.monotonic() if now is None else now
    measured_at=time.time()
    with _process_lock:
        previous = _process_previous
        current = {}
        for row in rows:
            seconds = process_cpu_seconds(row['pid']) if cumulative is None else cumulative.get(row['pid'])
            key = (row['pid'], row['start'])
            old = previous.get(key)
            row.update(cpu_seconds=seconds, observed_seconds=None, cpu_method='ps suavizado: sin línea base',cpu_status='fallback',cpu_reason='Sin línea base legible; estimación ps suavizada',interval_start=None,interval_end=None,measured_at=measured_at)
            if seconds is not None:
                current[key] = (now, seconds)
                if old and now > old[0] and seconds >= old[1]:
                    row.update(cpu=100 * (seconds-old[1])/(now-old[0]), observed_seconds=now-old[0], cpu_method='intervalo libproc', interval_start=measured_at-(now-old[0]), interval_end=measured_at,cpu_status='measured',cpu_reason=None)
            history=_process_history.setdefault(key,{'observed_since':time.time(),'last_cpu_activity':None})
            if row['cpu_method']=='intervalo libproc' and row['cpu']>.1:
                history['last_cpu_activity']=time.time()
            row.update(history)
            row['activity'] = ('CPU observada' if row['cpu'] > .1 else 'Sin CPU significativa en la observación') if row['cpu_method']=='intervalo libproc' else 'Actividad no determinada: lectura ps suavizada'
        _process_previous = current
        live = {(r['pid'],r['start']) for r in rows}
        for key in list(_process_history):
            if key not in live:
                _process_history.pop(key,None)
        for key in list(_cwd_cache):
            if key not in live:
                _cwd_cache.pop(key,None)
    return rows


def command_tokens(row):
    cached=row.get('_tokens')
    if cached is not None and row.get('_tokens_command') is row['command']:
        return cached
    try:
        lexer=shlex.shlex(row['command'][:4096],posix=True)
        lexer.whitespace_split=True
        lexer.commenters=''
        tokens=[]
        for _ in range(8):
            token=lexer.get_token()
            if token is None: break
            tokens.append(token)
    except ValueError:
        tokens=[]
    row['_tokens']=tokens
    row['_tokens_command']=row['command']
    return tokens


def executable(row):
    if row.get('_executable_name'): return row['_executable_name']
    args=command_tokens(row)
    if '/Contents/MacOS/' in row['command'][:1024]:
        return row['command'].split('/Contents/MacOS/',1)[1].split(' --',1)[0][:128]
    return Path(args[0]).name if args else 'Proceso'


def workload_name(row):
    binary=executable(row)
    text=row['command']
    label=None
    if is_test(row):
        label='Vitest'
    elif is_browser(row) or ('playwright' in text and binary in {'node','bun','playwright'}):
        label='Playwright / navegador'
    elif is_maestro_test(row):
        label='Maestro'
    elif binary in {'node','bun','next','vite','tsc'}:
        if re.search(r'(?:/|\s)(?:vite|next)(?:/|\s|$)',text):
            label='Servidor de desarrollo'
        elif re.search(r'(?:/|\s)tsc(?:\s|$)',text):
            label='TypeScript'
    elif binary.lstrip('-') in {'sh','bash','zsh','fish'}:
        label='Shell'
    elif binary in {'tail','less','more','log'}:
        label='Lector de logs'
    return binary + (' · '+label if label else '')


def agent_provider(row):
    try:
        args = command_tokens(row)
    except ValueError:
        return None
    if not args:
        return None
    binary = Path(args[0]).name
    if binary == 'claude' or '/claude/versions/' in args[0]:
        return 'Claude'
    if binary in {'codex','opencode','copilot'}:
        return {'codex':'Codex','opencode':'OpenCode','copilot':'Copilot'}[binary]
    if binary == 'gh' and len(args)>1 and args[1]=='copilot':
        return 'Copilot'
    if binary in {'node','bun'} and len(args)>1:
        script=args[1]
        for marker,provider in [('@openai/codex/','Codex'),('@anthropic-ai/claude-code/','Claude'),('@github/copilot/','Copilot'),('opencode-ai/','OpenCode')]:
            if marker in script and script.endswith(('.js','.mjs','.cjs')):
                return provider
    return None


def agent_roots(rows):
    by_id={r['pid']:r for r in rows}
    result=[]
    for row in rows:
        provider=agent_provider(row)
        if not provider:
            continue
        parent=by_id.get(row['ppid'])
        # Collapse only known runtime launchers, not independent nested agent CLIs.
        if parent and agent_provider(parent)==provider and executable(parent) in {'node','bun','gh'}:
            continue
        result.append(row)
    return result


def cpu_capacity(cpu, cores):
    return {'core_equivalents':cpu/100, 'capacity_percent':cpu/cores if cores else None}


def agent_sessions(rows, cached_only=False):
    roots=agent_roots(rows)
    if not cached_only: cache_working_directories(roots)
    result=[]
    for row in roots:
        item=enrich(row,rows,cached_only=cached_only)
        match=re.search(r'(?:--resume|-r)\s+([0-9a-f-]{36})(?:\s|$)',row['command'])
        item.update(provider=agent_provider(row),name=executable(row),command=executable(row),session_id=match[1] if match else None)
        item.update(action_capability(row,rows))
        result.append(item)
    return sorted(result,key=lambda r:-r['tree_cpu'])


def same_process(pid, start, expected_command=None, timeout=10):
    try:
        p = process_row(pid,timeout=timeout)
        return bool(p and same_start(p["start"],start) and
                    (expected_command is None or p["command"] == expected_command))
    except (subprocess.SubprocessError, OSError):
        return False


def children(rows, pid):
    result, pending = [], [pid]
    by_parent = {}
    for r in rows:
        by_parent.setdefault(r["ppid"], []).append(r)
    seen = {pid}
    while pending:
        for row in by_parent.get(pending.pop(), []):
            if row["pid"] not in seen:
                seen.add(row["pid"])
                result.append(row)
                pending.append(row["pid"])
    return result


def is_claude(row):
    try:
        binary = command_tokens(row)[0]
    except (ValueError, IndexError):
        return False
    return Path(binary).name == "claude" or "/claude/versions/" in binary


def is_test(row):
    c = row["command"]
    try:
        binary = executable(row)
    except (ValueError, IndexError):
        return False
    return binary in {"node", "bun", "vitest"} and bool(
        re.search(r"(?:/\.bin/vitest|/vitest(?:\.mjs)?)(?:\s|$)", c))


def is_browser(row):
    return ("/Contents/MacOS/Google Chrome --" in row["command"] and
            "--user-data-dir=" in row["command"] and
            "playwright_chromiumdev_profile" in row["command"])


def is_maestro_test(row):
    c = row["command"]
    return "maestro.cli.AppKt" in c and bool(re.search(r"\s+test(?:\s|$)", c)) and "java" in executable(row)


def cache_working_directories(rows):
    now=time.monotonic()
    pending=[r for r in rows if now-_cwd_cache.get((r['pid'],r['start']),(float('-inf'),''))[0]>=60]
    if not pending:
        return
    found={}; current=None
    try:
        text=command(['lsof','-a','-p',','.join(str(r['pid']) for r in pending),'-d','cwd','-Fpn'],timeout=3)
        for line in text.splitlines():
            if line.startswith('p') and line[1:].isdigit():
                current=int(line[1:])
            elif line.startswith('n') and current is not None:
                found[current]=line[1:]
    except (OSError,subprocess.SubprocessError):
        pass
    # Cache negative results too; never retry one lsof per missing root.
    for row in pending:
        _cwd_cache[(row['pid'],row['start'])]=(now,found.get(row['pid'],'Desconocido'))


def cwd_for(row):
    key = (row["pid"], row["start"])
    cached = _cwd_cache.get(key)
    if cached and time.monotonic() - cached[0] < 60:
        return cached[1]
    try:
        out = command(["lsof", "-a", "-p", str(row["pid"]), "-d", "cwd", "-Fn"], timeout=3)
        cwd = next((s[1:] for s in out.splitlines() if s.startswith("n")), "Desconocido")
    except (subprocess.SubprocessError, OSError):
        cwd = "Desconocido"
    _cwd_cache[key] = (time.monotonic(), cwd)
    return cwd


def project_name(cwd):
    parts = Path(cwd).parts
    for anchor in ("SaaS", "Sites"):
        if anchor in parts and parts.index(anchor) + 1 < len(parts):
            return parts[parts.index(anchor) + 1]
    return Path(cwd).name


def enrich(row, rows, cached_only=False):
    out = {k:v for k,v in row.items() if not k.startswith("_")}
    out["cwd"] = (_cwd_cache.get((row["pid"],row["start"]),(0,"Desconocido"))[1] if cached_only else cwd_for(row))
    if row.get("origin") is not None: out["origin"]=row["origin"]
    out["project"] = project_name(out["cwd"])
    if cached_only:out["command"]=executable(row)
    tree = [row] + children(rows, row["pid"])
    out['last_cpu_activity'] = max((r.get('last_cpu_activity') for r in tree if r.get('last_cpu_activity') is not None),default=None)
    out['own_cpu'] = row['cpu']
    out['children_cpu'] = sum(r['cpu'] for r in tree[1:])
    out['own_rss_bytes'] = row['rss_bytes']
    out['children_rss_bytes'] = sum(r['rss_bytes'] for r in tree[1:])
    windows = {(r.get('cpu_method'),r.get('observed_seconds')) for r in tree}
    out['cpu_method'] = 'intervalo libproc' if len(windows)==1 and row.get('cpu_method')=='intervalo libproc' else 'mixto/respaldo: árbol vivo'
    dominant='CPU de descendientes domina' if out['children_cpu']>out['own_cpu'] else row.get('activity','Actividad no determinada')
    parent='; sin padre de sesión (PPID 1), no prueba abandono' if row['ppid']==1 else ''
    out['activity'] = dominant + '; alcance: árbol vivo; edad es duración del proceso' + parent
    out.update(cpu_capacity(sum(r['cpu'] for r in tree),os.cpu_count()))
    out["tree_cpu"] = round(sum(r["cpu"] for r in tree), 3)
    out["tree_rss_bytes"] = sum(r["rss_bytes"] for r in tree)
    return out


def claude_sessions(rows):
    return [row for row in agent_sessions(rows) if row['provider']=='Claude']


def browser_sessions(rows, cached_only=False):
    by_id = {r["pid"]: r for r in rows}
    result = []
    for row in rows:
        if not is_browser(row):
            continue
        parent = by_id.get(row["ppid"], {})
        r = enrich(row, rows,cached_only=cached_only)
        m = re.search(r"--daemon-session=(\S+)", parent.get("command", ""))
        r["session"] = Path(m[1]).name if m else "Playwright"
        r["command"] = "Chrome automatizado"
        result.append(r)
    return sorted(result, key=lambda r: -r["age_seconds"])


def simulators(rows):
    try:
        data = json.loads(command(["xcrun", "simctl", "list", "devices", "booted", "--json"], timeout=8))
    except (subprocess.SubprocessError, OSError, json.JSONDecodeError):
        return []
    tests = [r for r in rows if is_maestro_test(r)]
    result = []
    for runtime, devices in data.get("devices", {}).items():
        for d in devices:
            if d.get("state") != "Booted":
                continue
            active = any(d["udid"] in r["command"] or "--device" not in r["command"] for r in tests)
            result.append({"name": d["name"], "udid": d["udid"], "runtime": runtime.rsplit(".", 1)[-1], "active_test": active})
    return result


def diagnostic_services(rows, devices):
    by_id = {r["pid"]: r for r in rows}
    by_device = {d["udid"]: d for d in devices}
    result = []
    for row in rows:
        if not row["command"].endswith("/usr/libexec/diagnosticd"):
            continue
        item = {k:v for k,v in row.items() if not k.startswith("_")}
        parent = by_id.get(row["ppid"], {})
        match = re.search(r"/Devices/([A-Fa-f0-9-]{36})/", parent.get("command", ""))
        device = by_device.get(match[1]) if match else None
        item.update(name="diagnosticd", source=device["name"] if device else ("Simulador de iOS" if match else "macOS"),
                    device_udid=match[1] if match else None, active_test=device["active_test"] if device else False)
        result.append(item)
    return sorted(result, key=lambda r: -r["cpu"])


def jobs():
    initialize()
    return sorted((j for path in (STATE / "jobs").glob("*.json") if (j := read_json(path))),
                  key=lambda j: j["created_ns"], reverse=True)


def reap_jobs(rows):
    if not rows:  # ps failed or timed out under load: no evidence that any owner died.
        return
    by_id = {r["pid"]: r for r in rows}
    for job in jobs():
        owner = by_id.get(job["owner_pid"])
        if job["status"] in ACTIVE and (not owner or not same_start(owner["start"],job["owner_start"])):
            job.update(status="abandoned", finished=time.time())
            write_json(job_path(job["id"]), job)


def external_tests(rows, all_jobs, cached_only=False):
    managed = set()
    for j in all_jobs:
        # Include surviving children of a wrapper that was killed.
        if j["status"] in ACTIVE and j.get("child_pid") and same_row(rows, j["child_pid"], j.get("child_start")):
            managed.add(j["child_pid"])
            managed.update(r["pid"] for r in children(rows, j["child_pid"]))
    return [enrich(r, rows,cached_only=cached_only) for r in rows if is_test(r) and r["pid"] not in managed]


def same_row(rows, pid, start):
    return any(r["pid"] == pid and r["start"] == start for r in rows)


def cpu_ticks():
    lib = ctypes.CDLL("/usr/lib/libSystem.B.dylib")
    lib.mach_host_self.restype = ctypes.c_uint
    lib.mach_host_self.argtypes = []
    lib.host_statistics.argtypes = [ctypes.c_uint, ctypes.c_int, ctypes.POINTER(ctypes.c_uint32), ctypes.POINTER(ctypes.c_uint)]
    lib.host_statistics.restype = ctypes.c_int
    ticks, count = (ctypes.c_uint32 * 4)(), ctypes.c_uint(4)
    if lib.host_statistics(lib.mach_host_self(), 3, ticks, ctypes.byref(count)) or count.value != 4:
        return None
    return tuple(ticks)


def hardware_metrics():
    global _core_previous
    per_core=[];core_record=dict(status='error',measured_at=time.time(),interval_start=None,interval_end=None,duration_seconds=None,reason='Per-core Mach counters unavailable.')
    try:
        lib=ctypes.CDLL('/usr/lib/libSystem.B.dylib')
        lib.mach_host_self.restype=ctypes.c_uint
        lib.mach_task_self.restype=ctypes.c_uint
        lib.mach_host_self.argtypes=[]
        lib.mach_task_self.argtypes=[]
        lib.host_processor_info.argtypes=[ctypes.c_uint,ctypes.c_int,ctypes.POINTER(ctypes.c_uint),ctypes.POINTER(ctypes.POINTER(ctypes.c_uint32)),ctypes.POINTER(ctypes.c_uint)]
        lib.host_processor_info.restype=ctypes.c_int
        lib.vm_deallocate.argtypes=[ctypes.c_uint,ctypes.c_uint64,ctypes.c_uint64]
        ptr=ctypes.POINTER(ctypes.c_uint32)(); count=ctypes.c_uint(); n=ctypes.c_uint()
        if lib.host_processor_info(lib.mach_host_self(),2,ctypes.byref(n),ctypes.byref(ptr),ctypes.byref(count))==0:
            current=[tuple(ptr[i*4:i*4+4]) for i in range(n.value)]
            lib.vm_deallocate(lib.mach_task_self(),ctypes.cast(ptr,ctypes.c_void_p).value,count.value*4)
            now=time.time();old_record=_core_previous
            _core_previous=(now,current)
            if old_record and len(old_record[1])==len(current):
                duration=now-old_record[0]
                deltas=[[(a-b)%2**32 for a,b in zip(ticks,old)] for ticks,old in zip(current,old_record[1])]
                if 1<=duration<=24 and all(sum(delta)>0 and all(value<2**31 for value in delta) for delta in deltas):
                    per_core=[100*(sum(delta)-delta[2])/sum(delta) for delta in deltas]
                    core_record=dict(status='ok',measured_at=now,interval_start=old_record[0],interval_end=now,duration_seconds=duration,reason=None)
                else:
                    core_record=dict(status='error',measured_at=now,interval_start=old_record[0],interval_end=now,duration_seconds=duration,reason='Per-core counters reset, regressed, or exceeded the 24-second freshness window.')
            else:
                core_record=dict(status='unavailable',measured_at=now,interval_start=None,interval_end=now,duration_seconds=None,reason='Waiting for a per-core baseline.')
    except (OSError,AttributeError):
        pass
    groups=[]
    try:
        levels=int(command(['sysctl','-n','hw.nperflevels']))
        for i in range(min(levels,8)):
            name=command(['sysctl','-n',f'hw.perflevel{i}.name'])
            cores=int(command(['sysctl','-n',f'hw.perflevel{i}.logicalcpu']))
            groups.append({'name':name,'cores':cores})
    except (OSError,ValueError,subprocess.SubprocessError):
        pass
    gpu={'percent':None,'status':'No disponible: el controlador no publica utilización GPU; sin atribución por proceso o núcleo'}
    try:
        data=plistlib.loads(subprocess.check_output(['/usr/sbin/ioreg','-a','-r','-c','AGXAccelerator'],timeout=3,stderr=subprocess.DEVNULL))
        for device in data:
            value=device.get('PerformanceStatistics',{}).get('Device Utilization %')
            if isinstance(value,(int,float)) and not isinstance(value,bool) and 0<=value<=100:
                gpu={'percent':value,'status':'GPU global: IORegistry; sin atribución por proceso o núcleo'}
                break
    except (OSError,ValueError,subprocess.SubprocessError,plistlib.InvalidFileException):
        pass
    return dict(per_core=per_core,per_core_measurement=core_record,core_groups=groups,gpu=gpu,measurement='CPU: deltas Mach; GPU: propiedad opcional del controlador. RAM ocupada incluye caché; RSS no es memoria exclusiva. Sin atribución de proceso a tipo de núcleo.')


def measurement(source, status='ok', reason=None):
    return dict(status=status,source=source,measured_at=time.time(),reason=reason)


def read_memory_pressure():
    result=dict(measurement('sysctl.kern.memorystatus_vm_pressure_level'),raw_value=None,level=None)
    try:
        raw=command(['sysctl','-n','kern.memorystatus_vm_pressure_level'],timeout=2)
        if not re.fullmatch(r'-?\d+',raw): raise ValueError('Invalid integer pressure')
        value=int(raw)
        if not -(2**31)<=value<2**31: raise ValueError('Invalid pressure width')
        result.update(raw_value=value,level={1:'normal',2:'warning',4:'critical'}.get(value))
        if result['level'] is None: result.update(status='unavailable',reason='Unknown pressure value')
    except OSError as exc:
        result.update(status='unavailable',reason=str(exc))
    except (ValueError,TypeError,subprocess.SubprocessError) as exc:
        result.update(status='error',reason=str(exc))
    return result


def memory_metrics():
    fields=['total_bytes','app_bytes','wired_bytes','compressed_bytes','cache_bytes','used_bytes','occupied_including_cache_bytes','swap_bytes']
    result=dict(measurement('vm_stat; sysctl.hw.memsize; sysctl.vm.swapusage'),**dict.fromkeys(fields))
    try:
        total=int(command(['sysctl','-n','hw.memsize']))
        if total<=0: raise ValueError('Invalid physical memory')
        result['total_bytes']=total
        vm=command(['vm_stat'])
        match=re.search(r'page size of (\d+) bytes',vm)
        if not match or int(match[1]) not in {4096,16384}: raise ValueError('Invalid VM page size')
        size=int(match[1])
        stats={k:int(v) for k,v in re.findall(r'^([^:\n]+):\s+(\d+)\.?$',vm,re.M)}
        active,inactive,speculative,wired,compressed,purgeable,external,free=[stats[k] for k in ['Pages active','Pages inactive','Pages speculative','Pages wired down','Pages occupied by compressor','Pages purgeable','File-backed pages','Pages free']]
        app=active+inactive+speculative-purgeable-external
        values=dict(app_bytes=app*size,wired_bytes=wired*size,compressed_bytes=compressed*size,cache_bytes=(purgeable+external)*size,used_bytes=(app+wired+compressed)*size,occupied_including_cache_bytes=total-(free+speculative)*size)
        if any(v<0 or v>total for v in values.values()): raise ValueError('Impossible memory partition')
        result.update(values)
    except (OSError,ValueError,KeyError,subprocess.SubprocessError) as exc:
        result.update(status='error',reason=str(exc))
    try:
        swap=command(['sysctl','-n','vm.swapusage'])
        match=re.search(r'used\s*=\s*([\d.]+)([KMGT])(?:\s|$)',swap)
        if not match: raise ValueError('Invalid swap usage')
        result['swap_bytes']=int(float(match[1])*1024**('KMGT'.index(match[2])+1))
    except (OSError,ValueError,subprocess.SubprocessError) as exc:
        result['reason']='; '.join(filter(None,[result['reason'],'Swap unavailable: '+str(exc)]))
    return result


def sample_cpu(previous, now=None):
    if now is None: now=time.time()
    breakdown=dict(status='unavailable',source='host_statistics.HOST_CPU_LOAD_INFO',measured_at=now,reason='No valid baseline',**dict.fromkeys(['user_percent','system_percent','idle_percent','interval_start','interval_end','duration_seconds']))
    try:
        current=cpu_ticks()
    except (OSError,AttributeError):
        current=None
    valid=current is not None and len(current)==4 and all(isinstance(v,int) and 0<=v<2**32 for v in current)
    baseline=(now,current) if valid else None
    if baseline and previous:
        old_time,old=previous
        delta=[(a-b)%2**32 for a,b in zip(current,old)]
        duration=now-old_time
        if 0<duration<=24 and sum(delta) and all(d<2**31 for d in delta):
            breakdown.update(status='ok',reason=None,user_percent=100*(delta[0]+delta[3])/sum(delta),system_percent=100*delta[1]/sum(delta),idle_percent=100*delta[2]/sum(delta),interval_start=old_time,interval_end=now,duration_seconds=duration)
        else:
            breakdown['reason']='Invalid or stale counter interval'
            # A fresh counter after a long gap starts a new observation window.
            if duration<=0 or not sum(delta) or any(d>=2**31 for d in delta): baseline=None
    if not valid: breakdown.update(status='error',reason='Host counters unavailable')
    return {'cpu_percent':None if breakdown['status']!='ok' else breakdown['user_percent']+breakdown['system_percent'],'cpu_breakdown':breakdown},baseline


class CPUReader:
    def __init__(self):
        self.previous=None
        self.cached=None
        self.lock=threading.Lock()

    def read(self):
        with self.lock:
            now=time.time()
            if self.cached is not None and 0<=now-self.cached['cpu_breakdown']['measured_at']<1:
                return self.cached
            self.cached,self.previous=sample_cpu(self.previous,now)
            return self.cached


def system_metrics():
    global _cpu_previous
    cpu,_cpu_previous=sample_cpu(_cpu_previous)
    breakdown=cpu['cpu_breakdown']
    memory=memory_metrics()
    return {'measured_at':time.time(),'cpu_percent':None if breakdown['status']!='ok' else breakdown['user_percent']+breakdown['system_percent'],'cpu_breakdown':breakdown,'cores':os.cpu_count(),'load':os.getloadavg(),'memory_pressure':read_memory_pressure(),'memory':memory,'total_bytes':memory['total_bytes'] or 0,'used_bytes':memory['occupied_including_cache_bytes'] or 0,'compressed_bytes':memory['compressed_bytes'] or 0,'swap_bytes':memory['swap_bytes'] or 0,**hardware_metrics()}


def capacity_assessment():
    first, baseline=sample_cpu(None)
    time.sleep(1.05)
    system,_=sample_cpu(baseline)
    system.update(measured_at=time.time(),cores=os.cpu_count(),memory_pressure=read_memory_pressure())
    try: system['load']=list(os.getloadavg())
    except (AttributeError,OSError): system['load']=None
    return resource_capacity.assess(system,resource_capacity.disk_metrics(),time.time())


def process_family(row):
    binary=executable(row)
    if binary in {'clang','clang++','cc','cc1','swift-frontend','swiftc','rustc','tsc'} or (binary in {'node','bun'} and len(command_tokens(row))>1 and Path(command_tokens(row)[1]).name=='tsc'): return 'compiler'
    if is_browser(row) or binary in {'Google Chrome','Google Chrome Helper','Google Chrome Helper (Renderer)','Google Chrome Helper (GPU)','Google Chrome Helper (Plugin)','Safari','firefox','chromium','chrome-headless-shell','playwright'}: return 'browser'
    if agent_provider(row): return 'agent'
    if binary in {'Simulator','emulator','qemu-system-aarch64','qemu-system-x86_64','Virtualization.VirtualMachine','com.apple.Virtualization.VirtualMachine'}: return 'virtualization'
    return 'other'


def process_coverage(rows,cores,started_at,finished_at):
    measured=[r for r in rows if r.get('cpu_method')=='intervalo libproc']
    fallback=sum(r.get('cpu_method','').startswith('ps') for r in rows)
    def totals(items):
        selected=[r for r in items if r.get('cpu_method')=='intervalo libproc']
        cpu=sum(r['cpu'] for r in selected) if selected else None
        return dict(process_count=len(items),measured_count=len(selected),own_cpu_sum=cpu,capacity_percent=cpu/cores if cpu is not None and cores>0 else None)
    families=[dict(id=name,**totals([r for r in rows if process_family(r)==name])) for name in ['compiler','browser','agent','virtualization','other']]
    intervals=[r for r in measured if r.get('interval_start',r.get('cpu_interval_start')) is not None]
    result=totals(rows);result.pop('process_count')
    return dict(result,inventory_count=len(rows),returned_count=len(rows),fallback_count=fallback,unavailable_count=len(rows)-len(measured)-fallback,cores=cores,inventory_started_at=started_at,inventory_finished_at=finished_at,source='libproc own CPU deltas; ps fallback excluded',interval_start=min((r.get('interval_start',r.get('cpu_interval_start')) for r in intervals),default=None),interval_end=max((r.get('interval_end',r.get('cpu_interval_end')) for r in intervals),default=None),intervals_match_host=False,limitations=['Host and process windows differ; no exact residual attribution','Unreadable baselines or permissions exclude CPU; short-lived processes may be missed','Kernel accounting differs from process accounting'],families=families)


def snapshot():
    started=time.time()
    rows = measure_processes(process_rows())
    try:
        names={int(parts[0]):Path(parts[1]).name[:128] for line in command(['ps','-axo','pid=,comm=']).splitlines() if len(parts:=line.split(None,1))==2}
    except (OSError,ValueError,subprocess.SubprocessError):
        names={}
    for row in rows:
        if row['pid'] in names: row['_executable_name']=names[row['pid']]
    finished=time.time()
    origins,origin_coverage=collect_origins(rows,time.time())
    for row in rows: row["origin"]=origins[(row["pid"],row["start"])]
    with queue_guard():
        reap_jobs(rows)
        all_jobs = jobs()
    allowed={'pid','ppid','pgid','cpu','rss_bytes','age','age_seconds','start','tty','state','uid','cpu_seconds','observed_seconds','cpu_method','observed_since','last_cpu_activity','activity','cpu_status','cpu_reason','interval_start','interval_end','measured_at','origin','_alert_eligible','_active_managed_test','_busy_descendants'}
    for row in rows:
        row['_alert_eligible']=row.get('uid')==os.getuid() and (agent_provider(row) is not None or executable(row).lower() in {'node','bun','python','python3','blender','ruby','java','deno','php','postgres','mysqld','redis-server'})
        descendants=children(rows,row['pid']) if row['_alert_eligible'] else []
        row['_busy_descendants']=any(c.get('cpu_status')!='measured' or c.get('cpu',0)>=1 for c in descendants)
        row['_active_managed_test']=any(j.get('status')=='running' and j.get('child_pid') in {row['pid']}|{c['pid'] for c in descendants} for j in all_jobs)
    top=[dict({k:v for k,v in r.items() if k in allowed},name=executable(r),family=process_family(r),provider=agent_provider(r)) for r in sorted(rows,key=lambda r:-r['cpu'])]
    devices = simulators(rows)
    agents = agent_sessions(rows,cached_only=True)
    projects=build_projects(rows,agents,origins)
    for agent in agents:
        descendants={r["pid"] for r in children(rows,agent["pid"])}|{agent["pid"]}
        agent["_busy_descendants"]=next((r["_busy_descendants"] for r in rows if r["pid"]==agent["pid"]),False)
        agent["_active_managed_test"]=any(j.get("status")=="running" and j.get("child_pid") in descendants for j in all_jobs)
    preferences=load_alert_preferences()
    system=system_metrics()
    capacity=resource_capacity.assess(system,resource_capacity.disk_metrics(),time.time())
    return {"timestamp": time.time(), "system": system, "capacity":capacity, "process_coverage": process_coverage(rows,os.cpu_count() or 1,started,finished), "jobs": all_jobs[:100],
            "agents": agents, "optimization": optimization_candidates(rows, agents, devices, all_jobs),
            "claude": [r for r in agents if r["provider"]=="Claude"], "browsers": browser_sessions(rows,cached_only=True),
            "tests": external_tests(rows, all_jobs,cached_only=True), "plazas": slot_status(all_jobs), "simulators": devices, "processes": top,
            "diagnostics": diagnostic_services(rows, devices), "projects":projects,"origin_coverage":origin_coverage,"alerts":[],"alert_settings":preferences["settings"],"alert_preferences_warning":preferences["warning"],"docker":docker_inventory_cached(time.time())}


# 8-dic-2026: una sola plaza para toda la Mac (18 núcleos, 48 GB) dejó 7 hilos esperando 20-50 min.
# Plaza 0 sigue siendo runner.lock (compatible con versiones anteriores y con la limpieza de disco).
PLAZAS_MAX = 16


def slot_name(index):
    return "runner.lock" if index == 0 else f"runner-{index}.lock"


def queue_settings():
    """pruebas.plazas y pruebas.workers_por_plaza de ~/.config/profilaxis/limites.json (o PROFILAXIS_CONFIG)."""
    cfg = {}
    try:
        path = Path(os.environ.get("PROFILAXIS_CONFIG") or Path.home() / ".config/profilaxis/limites.json")
        cfg = (json.loads(path.read_text()) or {}).get("pruebas") or {}
    except (OSError, ValueError, AttributeError):
        cfg = {}
    def clamp(value, default, high):
        return max(1, min(high, value)) if type(value) is int else default
    return {"plazas": clamp(cfg.get("plazas"), 4, PLAZAS_MAX),
            "workers": clamp(cfg.get("workers_por_plaza"), 2, os.cpu_count() or 1)}


def slot_status(all_jobs):
    """Estado de cada plaza: quién la ocupa (tarea administrada) o si la retiene un proceso ajeno a la cola nueva."""
    plazas = queue_settings()["plazas"]
    running = {j.get("plaza", 0): j for j in all_jobs if j.get("status") == "running" and j.get("lane") != "light"}
    result = []
    for index in range(plazas):
        job = running.get(index)
        busy = job is not None
        if not busy:
            try:
                with (STATE / slot_name(index)).open("a") as probe:
                    fcntl.flock(probe, fcntl.LOCK_SH | fcntl.LOCK_NB)
                    fcntl.flock(probe, fcntl.LOCK_UN)
            except BlockingIOError:
                busy = True  # versión anterior, limpieza de disco u otro dueño sin plaza registrada
            except OSError:
                pass
        result.append({"plaza": index, "archivo": slot_name(index), "ocupada": busy,
                       "job": None if job is None else {k: job.get(k) for k in ("id", "project", "display_command", "started", "child_pid")}})
    return result


def vitest_command(cwd, args):
    forbidden = {"--watch", "-w", "--ui", "--api", "--maxWorkers", "--max-workers", "--fileParallelism", "--file-parallelism", "--execArgv"}
    if any(a.split("=", 1)[0] in forbidden for a in args):
        raise ValueError("test-safe usa ejecución finita y fija los trabajadores (pruebas.workers_por_plaza). Usar test:watch fuera de la cola solo de forma explícita.")
    workers = queue_settings()["workers"]
    tail = [f"--maxWorkers={workers}"] + (["--no-file-parallelism"] if workers == 1 else [])
    for base in [cwd, *cwd.parents]:
        # pnpm's .bin/vitest is a sh shim; node must run the real entry
        real = base / "node_modules/vitest/vitest.mjs"
        entry = real if real.is_file() else base / "node_modules/.bin/vitest"
        if entry.is_file():
            node = shutil.which("node")
            if not node:
                raise ValueError("No se encuentra Node en PATH.")
            return [node, str(entry), "run", *args, *tail]
    raise ValueError("No se encuentra Vitest instalado en este proyecto. No instalar dependencias automáticamente.")


def stop_group(child, grace=5, expected=None):
    if child is None:
        return None
    deadline=time.monotonic()+max(0,grace)
    # A loaded host can need >1 s for `ps -axo`; a failed check is retried and
    # only reported if no later observation succeeds before hard_deadline.
    hard_deadline=deadline+5
    owned={}
    cleanup_error=None
    verify_error=None
    def observe(timeout):
        rows=process_rows(timeout=max(.05,min(5,timeout)))
        live={}
        for row in rows:
            if row.get("pgid")!=child.pid or row.get("state","").startswith("Z"):
                continue
            remaining=hard_deadline-time.monotonic()
            if remaining<=.01: raise TimeoutError("Plazo agotado al validar miembros propios.")
            try: session=os.getsid(row["pid"])
            except ProcessLookupError: continue
            if session!=child.pid:
                raise RuntimeError("El identificador del grupo aparece en otra sesión; no se enviaron señales.")
            fresh=process_row(row["pid"],timeout=min(.25,remaining))
            try: confirmed_session=os.getsid(row["pid"])
            except ProcessLookupError: continue
            if (fresh and fresh.get("start")==row.get("start") and fresh.get("command")==row.get("command")
                    and fresh.get("pgid")==child.pid and confirmed_session==session):
                live[row["pid"]]=fresh
                owned[row["pid"]]=fresh
        return live
    try:
        if (not expected or expected.get("pgid")!=child.pid or expected.get("pid")!=child.pid
                or expected.get("session_id")!=child.pid):
            if child.poll() is None:
                child.terminate()
                with contextlib.suppress(subprocess.TimeoutExpired): child.wait(timeout=.5)
                return "No hay identidad de lanzamiento para validar descendientes."
            if expected is not None:
                return "La identidad de lanzamiento no coincide; no se enviaron señales."
            try:
                rows=process_rows(timeout=5)
            except (OSError,subprocess.SubprocessError,ValueError) as exc:
                return f"No se pudo verificar el grupo sin identidad de lanzamiento: {exc}"
            if any(row.get("pgid")==child.pid and not row.get("state","").startswith("Z") for row in rows):
                return "Hay miembros del grupo, pero falta la identidad de lanzamiento para validarlos."
            return None
        try:
            initial=process_row(child.pid,timeout=.5)
        except subprocess.CalledProcessError as exc:
            if child.poll() is None or exc.returncode!=1:
                raise
            initial=None
        try: launch_session=os.getsid(child.pid) if initial else None
        except ProcessLookupError: launch_session=None
        if (initial and initial.get("start")==expected.get("start") and initial.get("pgid")==child.pid
                and launch_session==expected.get("session_id")):
            owned[child.pid]=initial
            with contextlib.suppress(ProcessLookupError): os.kill(child.pid,signal.SIGTERM)
        elif initial and (initial.get("start")!=expected.get("start")
                          or initial.get("pgid")!=child.pid
                          or (launch_session is not None and launch_session!=expected.get("session_id"))):
            if child.poll() is None:
                child.terminate()
                with contextlib.suppress(subprocess.TimeoutExpired): child.wait(timeout=.5)
            return "La identidad del proceso de lanzamiento cambió; solo se terminó el hijo directo."
        elif child.poll() is None:
            child.terminate()
            with contextlib.suppress(subprocess.TimeoutExpired): child.wait(timeout=.5)
            return "No se pudo validar el proceso de lanzamiento; solo se terminó el hijo directo."
        while time.monotonic()<deadline:
            child.poll()
            try:
                live=observe(deadline-time.monotonic())
            except (OSError,subprocess.SubprocessError,ValueError,RuntimeError) as exc:
                verify_error=f"No se pudo verificar el grupo propio: {exc}"
                time.sleep(min(.1,max(0,deadline-time.monotonic())))
                continue
            verify_error=None
            for pid,row in live.items():
                identity=owned.get(pid)
                remaining=hard_deadline-time.monotonic()
                if identity and remaining>.01 and row.get("start")==identity.get("start") and same_process(pid,row["start"],row["command"],timeout=min(.25,remaining)):
                    try: os.kill(pid,signal.SIGTERM)
                    except ProcessLookupError: pass
                    except OSError as exc: cleanup_error=f"No se pudo terminar el PID propio {pid}: {exc}"
            if not live and child.poll() is not None:
                with contextlib.suppress(subprocess.TimeoutExpired): child.wait(timeout=.1)
                return cleanup_error
            time.sleep(min(.1,max(0,deadline-time.monotonic())))
        try:
            live=observe(hard_deadline-time.monotonic())
            verify_error=None
        except (OSError,subprocess.SubprocessError,ValueError,RuntimeError) as exc:
            verify_error=f"No se pudo verificar la limpieza del grupo propio: {exc}"
            live={}
        for pid,row in live.items():
            identity=owned.get(pid)
            remaining=hard_deadline-time.monotonic()
            if identity and remaining>.01 and row.get("start")==identity.get("start") and same_process(pid,row["start"],row["command"],timeout=min(.25,remaining)):
                try: os.kill(pid,signal.SIGKILL)
                except ProcessLookupError: pass
                except OSError as exc: cleanup_error=f"No se pudo escalar el PID propio {pid}: {exc}"
        while time.monotonic()<hard_deadline:
            try: live=observe(hard_deadline-time.monotonic())
            except (OSError,subprocess.SubprocessError,ValueError,RuntimeError) as exc:
                verify_error=f"No se pudo comprobar el cierre del grupo propio: {exc}"
                time.sleep(min(.1,max(0,hard_deadline-time.monotonic())))
                continue
            verify_error=None
            if not live: break
            time.sleep(min(.1,max(0,hard_deadline-time.monotonic())))
        if live:
            cleanup_error=cleanup_error or "Quedaron procesos propios tras SIGKILL."
        cleanup_error=cleanup_error or verify_error
        if child.poll() is None:
            with contextlib.suppress(subprocess.TimeoutExpired): child.wait(timeout=.25)
        if child.poll() is None: cleanup_error=cleanup_error or "El hijo propio no terminó dentro del plazo."
        return cleanup_error
    except Exception as exc:
        if child.poll() is None:
            with contextlib.suppress(OSError): child.terminate()
            with contextlib.suppress(subprocess.TimeoutExpired): child.wait(timeout=.25)
        return f"Limpieza acotada con error: {exc}"


def is_light_command(argv):
    """Lista blanca exacta: solo `tsc --noEmit` (con prefijo npx/bunx/pnpm exec/yarn exec). Lo demás es exclusivo salvo --ligero."""
    a=list(argv)
    if a[:1] in (["npx"],["bunx"]): a=a[1:]
    elif a[:2] in (["pnpm","exec"],["yarn","exec"]): a=a[2:]
    return a[:1]==["tsc"] and "--noEmit" in a[1:]


def run_job(argv, cwd, timeout=1800, heap_mb=4096, *, require_capacity=False,
            wait_max=None, threads=None, light=False, exclusive=False):
    """FIFO queue with `pruebas.plazas` machine-wide slots (plaza 0 = runner.lock), each released on success,
    failure, signal or timeout. A job enters only among the first N queued and when capacity allows."""
    started_at=time.monotonic()
    if os.environ.get("RESOURCE_GUARD_ACTIVE_JOB_STATE")==str(STATE.resolve()):
        raise ValueError("No se permite anidar test-safe o recursos ejecutar en el mismo turno.")
    if require_capacity:
        if (isinstance(timeout,bool) or not isinstance(timeout,(int,float)) or not math.isfinite(timeout)
                or timeout<=0 or timeout>7200 or isinstance(wait_max,bool)
                or not isinstance(wait_max,(int,float)) or not math.isfinite(wait_max)
                or wait_max<0 or wait_max>3600):
            raise ValueError("timeout debe estar entre 0 y 7200; espera-max entre 0 y 3600 segundos.")
        if (not isinstance(argv,(list,tuple)) or not argv or any(not isinstance(arg,str) or not arg for arg in argv)
                or type(threads) is not int or not 1<=threads<=(os.cpu_count() or 1)
                or not isinstance(cwd,(str,Path)) or not Path(cwd).is_dir()):
            raise ValueError("Comando, carpeta de trabajo o número de hilos inválido.")
    initialize()
    wait_deadline=started_at+wait_max if require_capacity else None
    owner = process_row(os.getpid())
    job_id = uuid.uuid4().hex[:12]
    job = {"id": job_id, "owner_pid": os.getpid(), "owner_start": owner["start"],
           "owner_command": owner["command"], "cwd": str(cwd), "project": project_name(str(cwd)),
           "command": argv, "display_command": shlex.join(argv), "created": time.time(),
           "created_ns": time.time_ns(), "status": "queued", "timeout": timeout, "heap_mb": heap_mb,
           "lane": "light" if light else "exclusive", "exclusive": bool(exclusive) and not light}
    path = job_path(job_id)
    requested = {"signal": None}
    old_handlers = {}
    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        old_handlers[sig] = signal.signal(sig, lambda signum, frame: requested.update(signal=signum))
    child, slot, acquired, code, status = None, None, False, 1, "failed"
    extra_slots = []  # an --exclusivo job also holds plazas 1..PLAZAS_MAX-1
    launch_identity=None
    capacity_result=None
    try:
        with queue_guard(timeout=max(0,wait_deadline-time.monotonic()) if require_capacity else None,
                         cancelled=lambda:bool(requested["signal"])):
            write_json(path, job)
        print(f"Tarea {job_id}: en cola · {job['project']}", flush=True)
        waiting_message = None
        capacity_message = None
        def release():
            nonlocal slot, acquired
            for handle in [slot, *extra_slots]:
                with contextlib.suppress(OSError, AttributeError):
                    fcntl.flock(handle, fcntl.LOCK_UN)
                    handle.close()
            extra_slots.clear()
            slot, acquired = None, False
        while not requested["signal"]:
            if require_capacity and wait_max>0 and time.monotonic()>wait_deadline:
                code,status=75,"deferred"
                break
            rows = process_rows()
            plazas = queue_settings()["plazas"]
            with queue_guard(timeout=max(.01,wait_deadline-time.monotonic()) if require_capacity else None,
                             cancelled=lambda:bool(requested["signal"])):
                reap_jobs(rows)
                if (read_json(path) or {}).get("status") not in ACTIVE:
                    write_json(path, job)  # this owner is alive; undo a mistaken reap.
                active = [j for j in jobs() if j["status"] in ACTIVE]
                pending = sorted((j for j in active if j.get("lane")!="light"), key=lambda j: j["created_ns"])
                # Cooperate with already-running unwrapped suites; never terminate them automatically.
                # Children of heavy-lane jobs are managed, not outside suites (light-lane processes still block).
                managed = set()
                for j in pending:
                    if j.get("child_pid") and same_row(rows, j["child_pid"], j.get("child_start")):
                        managed.add(j["child_pid"])
                        managed.update(r["pid"] for r in children(rows, j["child_pid"]))
                outside = [r for r in rows if is_test(r) and r["pid"] not in managed]
                position = next((i for i, j in enumerate(pending) if j["id"] == job_id), None)
                # FIFO: only the first `plazas` jobs may take a free slot, never past a waiting exclusive job.
                eligible = (position is not None and position < (1 if exclusive else plazas) and not outside
                            and not any(j.get("exclusive") for j in pending[:position or 0]))
                if exclusive and eligible:
                    # Exclusive (disk cleanup): every slot, so nothing else runs beside it.
                    handles = []
                    for index in range(PLAZAS_MAX):
                        handle = (STATE / slot_name(index)).open("a")
                        handles.append(handle)
                        try:
                            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                        except BlockingIOError:
                            for h in handles:
                                with contextlib.suppress(OSError): fcntl.flock(h, fcntl.LOCK_UN)
                                h.close()
                            handles = []
                            break
                    if handles:
                        slot, acquired = handles[0], True
                        extra_slots.extend(handles[1:])
                        job["plaza"] = 0
                candidates = ["light.lock"] if light else ([slot_name(i) for i in range(plazas)] if eligible and not exclusive else [])
                for index, name in enumerate(candidates):
                    handle = (STATE / name).open("a")
                    try:
                        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    except BlockingIOError:
                        handle.close()
                        continue
                    slot, acquired = handle, True
                    job["plaza"] = None if light else index
                    break
            if acquired:
                # Capacity is read with the slot held: a saturated machine admits nobody, even with free slots.
                capacity_result=capacity_assessment()
                job["capacity"]=capacity_result
                if requested["signal"]:
                    release()
                    code,status=128+requested["signal"],"cancelled"
                    break
                if require_capacity and wait_max>0 and time.monotonic()>=wait_deadline:
                    release()
                    print("Capacidad: venció espera-max durante la lectura.",flush=True)
                    code,status=75,"deferred"
                    break
                if capacity_result.get("decision")!="allow" or capacity_result.get("can_start") is not True:
                    release()
                    message="Capacidad: "+" ".join(capacity_result.get("reasons",[]))
                    if require_capacity or message!=capacity_message:
                        print(message,flush=True)
                    capacity_message=message
                    if require_capacity and (wait_max==0 or time.monotonic()>=wait_deadline):
                        code,status=75,"deferred"
                        break
                    time.sleep(min(3,max(0,wait_deadline-time.monotonic())) if require_capacity else 3)
                    continue
                job.update(status="running",started=time.time(),capacity=capacity_result)
                with queue_guard(timeout=max(.01,wait_deadline-time.monotonic()) if require_capacity else None,
                                 cancelled=lambda:bool(requested["signal"])):
                    write_json(path,job)
                break
            if require_capacity and wait_max==0:
                code,status=75,"deferred"
                break
            message = ("Esperando pruebas externas: " + ", ".join(str(r["pid"]) for r in outside) if outside
                       else f"Esperando turno en la cola (puesto {position + 1 if position is not None else '?'}, {plazas} plazas).")
            if message != waiting_message:
                print(message, flush=True)
                waiting_message = message
            time.sleep(min(.5,max(.01,wait_deadline-time.monotonic())) if require_capacity else .5)
        if requested["signal"]:
            code, status = 128 + requested["signal"], "cancelled"
        elif status!="deferred":
            env = os.environ.copy()
            env["RESOURCE_GUARD_ACTIVE_JOB_STATE"]=str(STATE.resolve())
            if not require_capacity:
                env["NODE_OPTIONS"] = (env.get("NODE_OPTIONS", "") + f" --max-old-space-size={heap_mb}").strip()
            else:
                if threads is not None:
                    for key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","VECLIB_MAXIMUM_THREADS","NUMEXPR_NUM_THREADS"):
                        env[key]=str(threads)
            log_path = STATE / "jobs" / (job_id + ".log")
            fd = os.open(log_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb") as log:
                if requested["signal"]:
                    code,status=128+requested["signal"],"cancelled"
                elif require_capacity and wait_max>0 and time.monotonic()>=wait_deadline:
                    code,status=75,"deferred"
                else:
                    child = subprocess.Popen(argv, cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT,
                                             start_new_session=True, pass_fds=(slot.fileno(), *(h.fileno() for h in extra_slots)))
                    # Preserve an already-lower inherited priority; this is not a CPU cap.
                    with contextlib.suppress(OSError):
                        current_nice=os.getpriority(os.PRIO_PROCESS,child.pid)
                        os.setpriority(os.PRIO_PROCESS,child.pid,max(current_nice,10))
                    child_row = process_row(child.pid,timeout=1,include_zombies=True)
                    if child_row and child_row.get("pgid")==child.pid:
                        try: session_id=os.getsid(child.pid)
                        except ProcessLookupError: session_id=None
                        if session_id==child.pid:
                            launch_identity=dict(pid=child.pid,start=child_row["start"],pgid=child_row["pgid"],session_id=session_id)
                    job.update(child_pid=child.pid, child_start=child_row["start"] if child_row else None, log=str(log_path))
                    write_json(path, job)
                    print(f"Tarea {job_id}: ejecutando · plaza {job.get('plaza')} · PID {child.pid} · log {log_path}", flush=True)
                    deadline = time.monotonic() + timeout
                    with log_path.open("rb") as reader:
                        while True:
                            chunk = reader.read()
                            if chunk:
                                sys.stdout.write(chunk.decode("utf-8", errors="replace"))
                                sys.stdout.flush()
                            result = child.poll()
                            if requested["signal"]:
                                code, status = 128 + requested["signal"], "cancelled"
                                break
                            if time.monotonic() >= deadline:
                                code, status = 124, "timed_out"
                                break
                            if result is not None:
                                code = result if result >= 0 else 128 - result
                                status = "passed" if code == 0 else "failed"
                                sys.stdout.write(reader.read().decode("utf-8", errors="replace"))
                                break
                            time.sleep(.1)
    except (OSError, subprocess.SubprocessError, TimeoutError, InterruptedError, ValueError) as exc:
        if require_capacity and wait_deadline is not None and time.monotonic()>=wait_deadline:
            status="deferred";code=75
        elif status!="deferred":
            status="failed";code=1
        print(f"Error de tarea {job_id}: {exc}",file=sys.stderr,flush=True)
    finally:
        try: cleanup_error=stop_group(child,expected=launch_identity)
        except Exception as exc: cleanup_error=f"Limpieza acotada con error: {exc}"
        if cleanup_error:
            status="cleanup_failed";code=1
            job["cleanup_error"]=cleanup_error
            print(f"Limpieza incompleta de {job_id}: {cleanup_error}",file=sys.stderr,flush=True)
        job.update(status=status, exit_code=code, finished=time.time())
        try:
            with queue_guard(timeout=120 if require_capacity else None):  # 2-dic-2026: con 5 s una tarea terminada quedaba metadata_failed cuando la cola estaba concurrida
                write_json(path, job)
        except Exception as exc:
            code=1;status="metadata_failed"
            print(f"No se pudo persistir el resultado de {job_id}: {exc}",file=sys.stderr,flush=True)
        try:
            for handle in [h for h in [slot, *extra_slots] if h]:
                if acquired: fcntl.flock(handle, fcntl.LOCK_UN)  # igual que el instalado: la tarea terminada siempre libera su turno
                handle.close()
        except OSError as exc:
            code=1;status="lock_release_failed"
            print(f"No se pudo liberar la cola de {job_id}: {exc}",file=sys.stderr,flush=True)
        finally:
            for sig, handler in old_handlers.items():
                with contextlib.suppress(ValueError,OSError): signal.signal(sig, handler)
        print(f"\nTarea {job_id}: {status} · salida {code}", flush=True)
    return code


def cancel_job(job_id):
    with queue_guard():
        job = read_json(job_path(job_id))
        if not job or job["status"] not in ACTIVE:
            raise ValueError("La tarea ya no está activa.")
        if not same_process(job["owner_pid"], job["owner_start"], job["owner_command"]):
            raise ValueError("La tarea cambió o su proceso terminó. Actualizar el panel.")
        os.kill(job["owner_pid"], signal.SIGTERM)
    return "Cancelación solicitada para " + job_id


def process_action(kind, pid, start):
    rows = process_rows()
    target = next((r for r in rows if r["pid"] == pid and r["start"] == start), None)
    predicate = {"test": is_test, "browser": is_browser}.get(kind)
    if not target or not predicate or not predicate(target):
        raise ValueError("El proceso cambió o no corresponde a la acción. Actualizar el panel.")
    targets = list(reversed(children(rows, pid))) + [target]
    # PID and creation time are checked again immediately before every signal.
    for row in targets:
        if same_process(row["pid"], row["start"], row["command"]):
            with contextlib.suppress(ProcessLookupError):
                os.kill(row["pid"], signal.SIGTERM)
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        live = process_rows()
        if not any(same_row(live, r["pid"], r["start"]) for r in targets):
            return f"Cerrado PID {pid}."
        time.sleep(.2)
    for row in targets:
        if same_process(row["pid"], row["start"], row["command"]):
            with contextlib.suppress(ProcessLookupError):
                os.kill(row["pid"], signal.SIGKILL)
    return f"Finalizado PID {pid} tras agotar el cierre normal."


def checked_agent_target(data,rows):
    pid=data.get('pid'); start=data.get('start')
    if isinstance(pid,bool) or not isinstance(pid,int) or pid<=1 or not isinstance(start,str) or not start or len(start)>128:
        raise ValueError('Identidad inválida.')
    by_id={r['pid']:r for r in rows}
    target=by_id.get(pid)
    if not target or target['start']!=start or target.get('uid')!=os.getuid():
        raise ValueError('El proceso cambió o pertenece a otro usuario.')
    protected=set(); cursor=os.getpid()
    while cursor and cursor not in protected:
        protected.add(cursor); cursor=by_id.get(cursor,{}).get('ppid',0)
    binary=executable(target)
    if pid in protected or binary.lstrip('-') in {'sh','bash','zsh','fish','login','sshd','Terminal','iTerm2','launchd'} or target['command'].startswith(('/System/','/usr/libexec/','/usr/sbin/')):
        raise ValueError('Proceso protegido.')
    roots={r['pid']:r for r in agent_roots(rows)}
    if data.get('kind')=='agent' or (data.get('kind')=='priority' and data.get('owner_pid') is None):
        if pid not in roots:
            raise ValueError('No es una sesión de agente actual.')
    else:
        owner=roots.get(data.get('owner_pid'))
        if not owner or owner['start']!=data.get('owner_start') or owner.get('uid')!=os.getuid() or pid in roots:
            raise ValueError('Sesión propietaria inválida o agente independiente protegido.')
        descendants={r['pid'] for r in children(rows,owner['pid'])}
        if pid not in descendants:
            raise ValueError('El proceso no es descendiente de la sesión.')
        # A nested agent owns its own subtree independently.
        cursor=target['ppid']; seen=set()
        while cursor!=owner['pid'] and cursor and cursor not in seen:
            if cursor in roots:
                raise ValueError('El proceso pertenece a un agente independiente.')
            seen.add(cursor); cursor=by_id.get(cursor,{}).get('ppid',0)
    return target


def action_capability(row,rows,owner=None):
    payload=dict(kind='agent-child' if owner else 'agent',pid=row['pid'],start=row['start'])
    if owner:
        payload.update(owner_pid=owner['pid'],owner_start=owner['start'])
    try:
        checked_agent_target(payload,rows)
        return dict(can_stop=True,action_blocked_reason=None)
    except ValueError as exc:
        return dict(can_stop=False,action_blocked_reason=str(exc))


def agent_action(data):
    # Repeat all checks using a fresh process inventory immediately before mutation.
    target=checked_agent_target(data,process_rows())
    if data['kind']=='priority':
        nice=os.getpriority(os.PRIO_PROCESS,target['pid'])
        os.setpriority(os.PRIO_PROCESS,target['pid'],max(nice,10))
        return f"Prioridad reducida o conservada para PID {target['pid']}."
    os.kill(target['pid'],signal.SIGTERM)
    return f"SIGTERM solicitado solo para PID {target['pid']}; puede haber trabajo sin guardar. Verificar en la próxima actualización."


def process_executable_path(pid):
    try:
        lib=ctypes.CDLL('/usr/lib/libproc.dylib')
        lib.proc_pidpath.argtypes=[ctypes.c_int,ctypes.c_void_p,ctypes.c_uint32]
        lib.proc_pidpath.restype=ctypes.c_int
        buf=ctypes.create_string_buffer(4096)
        if lib.proc_pidpath(pid,buf,len(buf))<=0: return None
        return os.fsdecode(buf.value)
    except (OSError,AttributeError):
        return None


def checked_process_target(data,rows):
    pid=data.get('pid');start=data.get('start')
    if isinstance(pid,bool) or not isinstance(pid,int) or pid<=1 or not isinstance(start,str) or not start or len(start)>128:
        raise ValueError('Identidad inválida.')
    by_id={r['pid']:r for r in rows}
    target=by_id.get(pid)
    if not target or target['start']!=start or target.get('uid')!=os.getuid():
        raise ValueError('El proceso cambió o pertenece a otro usuario.')
    args=command_tokens(target);binary=executable(target)
    actual=process_executable_path(pid)
    if not actual or Path(actual).name!=binary or actual.startswith(('/System/','/usr/libexec/','/usr/sbin/')):
        raise ValueError('Identidad ejecutable no verificable o protegida.')
    protected=set();cursor=os.getpid()
    while cursor and cursor not in protected:
        protected.add(cursor);cursor=by_id.get(cursor,{}).get('ppid',0)
    if not args or pid in protected or binary.lstrip('-') in {'sh','bash','zsh','fish','login','sshd','Terminal','iTerm2','launchd','cmux','Orca','orca','Recursos'} or args[0].startswith(('/System/','/usr/libexec/','/usr/sbin/')):
        raise ValueError('Proceso protegido o identidad no disponible.')
    cursor=target['ppid'];seen=set()
    while cursor and cursor not in seen:
        seen.add(cursor)
        parent=by_id.get(cursor)
        if not parent: break
        if agent_provider(parent):
            raise ValueError('El proceso pertenece a un agente independiente; usar su control de sesión.')
        cursor=parent['ppid']
    allowed={'clang','clang++','cc','cc1','swift-frontend','swiftc','rustc','tsc','vite','next','qemu-system-aarch64','qemu-system-x86_64','emulator','Simulator'}
    entry=Path(args[1]).name if len(args)>1 else ''
    runtime=binary in {'node','bun'} and (entry in {'tsc','vitest','vitest.mjs','playwright','vite','next'} or bool(re.search(r'/(?:typescript/bin/tsc|vitest/vitest\.mjs|playwright/cli\.js|vite/bin/vite\.js|next/dist/bin/next)$',args[1] if len(args)>1 else '')))
    if binary not in allowed and not runtime and not (binary not in {'node','bun'} and is_test(target)) and not is_browser(target) and not agent_provider(target):
        raise ValueError('Carga de trabajo desconocida; cierre protegido.')
    return target


def process_capability(row,rows):
    try:
        checked_process_target(dict(pid=row['pid'],start=row['start']),rows)
        return dict(can_stop=True,action_blocked_reason=None)
    except ValueError as exc:
        return dict(can_stop=False,action_blocked_reason=str(exc))


def process_ports(pids):
    result={pid:[] for pid in pids}
    try:
        text=command(['lsof','-nP','-a','-p',','.join(map(str,pids)),'-iTCP','-sTCP:LISTEN','-Fpn'],timeout=2)
        current=None
        for line in text.splitlines():
            if line.startswith('p') and line[1:].isdigit():
                current=int(line[1:])
            elif line.startswith('n') and current in result and len(result[current])<32:
                result[current].append(line[1:])
    except (OSError,subprocess.SubprocessError):
        pass
    return result


def process_detail(pid,start):
    if isinstance(pid,bool) or not isinstance(pid,int) or pid<=1 or not isinstance(start,str) or not start or len(start)>128:
        raise ValueError('Identidad inválida.')
    rows=process_rows()
    row=next((r for r in rows if r['pid']==pid and r['start']==start),None)
    if not row:
        raise ValueError('El proceso cambió o no está disponible para inspección.')
    all_descendants=children(rows,pid)
    descendants=all_descendants[:128]
    selected=[row]+descendants
    # Read-only details reuse the current overview baseline without advancing it.
    with _process_lock:
        baseline=dict(_process_previous)
        history={key:dict(value) for key,value in _process_history.items()}
    now=time.monotonic()
    measured_at=time.time()
    for item in selected:
        seconds=process_cpu_seconds(item['pid']); old=baseline.get((item['pid'],item['start']))
        item.update(history.get((item['pid'],item['start']),{}))
        item.update(cpu_seconds=seconds,cpu_method='ps suavizado: sin línea base',cpu_status='fallback',cpu_reason='Sin línea base legible; estimación ps suavizada',interval_start=None,interval_end=None,measured_at=measured_at,observed_seconds=None,activity='Actividad no determinada: lectura ps suavizada')
        if old and seconds is not None and seconds>=old[1] and now>old[0]:
            item.update(cpu=100*(seconds-old[1])/(now-old[0]),cpu_method='intervalo libproc',observed_seconds=now-old[0],cpu_status='measured',cpu_reason=None,interval_start=measured_at-(now-old[0]),interval_end=measured_at)
            item['activity']='CPU observada' if item['cpu']>.1 else 'Sin CPU significativa en la observación'
    observed_at=time.time()
    live={(item['pid'],item['start']) for item in rows}
    with _process_lock:
        for key in list(_process_history):
            if key not in live and _process_history[key]['observed_since']<=observed_at:
                _process_history.pop(key,None)
        for item in selected:
            key=(item['pid'],item['start'])
            if item['cpu_method']=='intervalo libproc' and item['cpu']>.1:
                entry=_process_history.setdefault(key,{'observed_since':observed_at,'last_cpu_activity':None})
                entry['last_cpu_activity']=max(entry.get('last_cpu_activity') or observed_at,observed_at)
            if key in _process_history:
                item.update(_process_history[key])
    ports=process_ports([pid]+[r['pid'] for r in descendants])
    origins,_=collect_origins(rows,time.time())
    row["origin"]=origins.get((pid,start),_unknown_origin())
    result=enrich(row,selected,cached_only=True)
    result.pop('cwd',None)
    result.update(measured_at=measured_at,family=process_family(row),provider=agent_provider(row),name=executable(row),command=executable(row),ports=ports.get(pid,[]))
    result.update(action_capability(row,rows) if agent_provider(row) else process_capability(row,rows))
    result.update(descendants_truncated=len(all_descendants)>len(descendants),descendant_count=len(all_descendants))
    result['descendants']=[]
    for child in descendants:
        item={k:child.get(k) for k in ['pid','ppid','start','cpu','rss_bytes','age','state','cpu_method','observed_seconds','cpu_seconds','observed_since','last_cpu_activity','cpu_status','cpu_reason','interval_start','interval_end','measured_at']}
        item['origin']=origins.get((child['pid'],child['start']),_unknown_origin())
        item.update(family=process_family(child),name=workload_name(child),command=executable(child),ports=ports.get(child['pid'],[]))
        item.update(action_capability(child,rows,row) if agent_provider(row) else process_capability(child,rows))
        result['descendants'].append(item)
    result['activity'] += '; GPU y tipo de núcleo por proceso no disponibles.'
    return result


def optimization_candidates(rows,agents,devices,all_jobs):
    result=[]; seen=set()
    def add(title,reason,effect,payload):
        key=(payload['kind'],payload.get('pid',payload.get('udid')))
        if key not in seen:
            seen.add(key); result.append(dict(id=':'.join(map(str,key)),title=title,reason=reason,effect=effect,payload=payload,selected=False))
    for agent in agents:
        payload=dict(kind='agent',pid=agent['pid'],start=agent['start'])
        try:
            checked_agent_target(payload,rows)
        except ValueError:
            continue
        label=f"{agent['provider']} · {agent.get('project','Desconocido')} · {agent.get('tty','?')} · PID {agent['pid']}"
        if agent.get('own_cpu',0)>.1:
            add(f"Cerrar {label}",f"CPU propia observada {agent['own_cpu']:.1f}% ({agent.get('cpu_method')}); la edad no prueba abandono",'Solicita SIGTERM solo a la raíz; puede perder trabajo sin guardar. No garantiza RAM recuperada.',payload)
            add(f"Reducir prioridad {label}",'Proceso de agente con consumo CPU','Solo la raíz; los hijos existentes conservan su prioridad. No impone un límite de CPU ni termina procesos.',dict(payload,kind='priority'))
    for kind,selected in [('browser',[r for r in rows if is_browser(r)]),('test',external_tests(rows,all_jobs))]:
        for row in selected:
            add(f"Revisar {kind} · {row.get('project') or row.get('origin',{}).get('display_name','Origen desconocido')} · {row.get('tty','?')} · PID {row['pid']}",'Proceso detectado; requiere selección explícita, edad no prueba abandono','Cierra el árbol mediante el control existente; puede terminar trabajo sin guardar.',dict(kind=kind,pid=row['pid'],start=row['start']))
    for device in devices:
        if not device['active_test']:
            add('Apagar '+device['name'],'Sin prueba Maestro detectada','Apaga solo este simulador; sin estimación de RAM recuperada.',dict(kind='simulator',udid=device['udid']))
    return result


def action(data):
    kind = data.get("kind")
    if kind in {'process','process-priority'}:
        target=checked_process_target(data,process_rows())
        if kind=='process-priority':
            target=checked_process_target(data,process_rows())
            nice=os.getpriority(os.PRIO_PROCESS,target['pid'])
            os.setpriority(os.PRIO_PROCESS,target['pid'],max(nice,10))
            return f"Prioridad reducida o conservada para PID {target['pid']}."
        target=checked_process_target(data,process_rows())
        os.kill(target['pid'],signal.SIGTERM)
        return f"SIGTERM solicitado solo para PID {target['pid']}; puede haber trabajo sin guardar. Verificar en la próxima actualización."
    if kind in {"agent", "agent-child", "priority"}:
        return agent_action(data)
    if kind == "job":
        return cancel_job(str(data.get("id", "")))
    if kind in {"browser", "test"}:
        return process_action(kind, int(data["pid"]), str(data["start"]))
    if kind == "simulator":
        udid = str(data.get("udid", ""))
        if not re.fullmatch(r"[0-9a-fA-F-]{36}", udid):
            raise ValueError("Dispositivo inválido.")
        device = next((d for d in simulators(process_rows()) if d["udid"] == udid), None)
        if not device or device["active_test"]:
            raise ValueError("El simulador ya está apagado o Maestro sigue activo.")
        command(["xcrun", "simctl", "shutdown", udid], timeout=20)
        return "Simulador apagado: " + device["name"]
    raise ValueError("Acción no permitida.")


def maintenance_capacity_check(remaining):
    # The established capacity sample sleeps 1.05 s and its sysctl is bounded at 2 s.
    if remaining < 3.1:
        return {"decision": "unknown", "can_start": False}
    return capacity_assessment()


def _refuse_unlocked_panel(state_fd):
    try:
        descriptor = os.open("panel.json", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=state_fd)
    except FileNotFoundError:
        return
    with os.fdopen(descriptor, "rb") as handle:
        info = os.fstat(descriptor)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
                or stat.S_IMODE(info.st_mode) != 0o600 or info.st_nlink != 1 or info.st_size > 4096):
            raise OSError("Panel state is unsafe; the previous writer cannot be verified.")
        recorded = json.loads(handle.read(4097))
    if not isinstance(recorded, dict):
        raise ValueError("Panel state cannot identify its previous writer.")
    pid, start = recorded.get("pid"), recorded.get("start")
    if type(pid) is not int or not 0 < pid < 2**31 or normalized_start(start) is None:
        raise ValueError("Panel state cannot identify its previous writer.")
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return
    except PermissionError as exc:
        raise OSError("The previous panel writer could not be verified.") from exc
    # A live old engine never took panel.lock. PID reuse must prove a different start.
    try:
        observed = process_row(pid, timeout=2, include_zombies=True)
    except subprocess.CalledProcessError:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return
        raise
    if observed is None or not normalized_start(observed["start"]) or same_start(observed["start"], start):
        raise ValueError("A previous panel writer is still running or could not be verified.")


def serve_panel(port, open_browser=False):
    STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    state_fd = resource_storage.open_directory(STATE.absolute())
    try:
        info = os.fstat(state_fd)
        if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) != 0o700:
            raise OSError("Panel state directory must be private and owned by the current user.")
        lock = os.open("panel.lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600, dir_fd=state_fd)
        try:
            info = os.fstat(lock)
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
                    or stat.S_IMODE(info.st_mode) != 0o600 or info.st_nlink != 1):
                raise OSError("Unsafe panel lock.")
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise ValueError("A panel already owns this Recursos state.") from exc
            current = os.stat("panel.lock", dir_fd=state_fd, follow_symlinks=False)
            if (current.st_dev, current.st_ino) != (info.st_dev, info.st_ino):
                raise OSError("Panel lock identity changed.")
            _refuse_unlocked_panel(state_fd)
            _serve_panel(port, open_browser)
        finally:
            os.close(lock)
    finally:
        os.close(state_fd)


def _serve_panel(port, open_browser):
    from resource_disk_audit import backup_sample
    initialize()
    token = secrets.token_urlsafe(32)
    cache = {"at": 0, "state": None}
    cache_lock = threading.Lock()
    cpu_reader = CPUReader()
    storage = resource_storage.StorageService(
        resource_storage.default_roots(), STATE / "storage", None, None,
        maintenance_state=STATE, capacity_check=maintenance_capacity_check,
        backup_check=lambda remaining: backup_sample(timeout=min(remaining, 2)),
    )

    docker_service = resource_docker_actions.DockerService(STATE / "docker")

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def reply(self, status, data, mime="application/json"):
            payload = json.dumps(data, ensure_ascii=False).encode() if mime == "application/json" else data
            self.send_response(status)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
            self.end_headers()
            self.wfile.write(payload)

        def authorized(self):
            host = self.headers.get("Host", "")
            valid_host = host in {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}
            origin = self.headers.get("Origin")
            valid_origin = origin is None or origin in {f"http://127.0.0.1:{self.server.server_port}", f"http://localhost:{self.server.server_port}"}
            return valid_host and valid_origin and secrets.compare_digest(self.headers.get("X-Recursos-Token", ""), token)

        def storage_request(self, method, service=None):
            service = service or storage
            if not self.authorized():
                return self.reply(403, {"error": "Acceso local no válido."})
            try:
                parsed=urllib.parse.urlsplit(self.path)
                data=None
                if method=='POST':
                    sizes=self.headers.get_all('Content-Length',[])
                    if len(sizes)!=1 or self.headers.get_all('Transfer-Encoding',[]):raise resource_storage.StorageError(400,'Invalid request framing')
                    try:size=int(sizes[0])
                    except ValueError:raise resource_storage.StorageError(400,'Invalid request size')
                    if not 0<size<=4096:raise resource_storage.StorageError(400,'Invalid request size')
                    def pairs(items):
                        result={}
                        for key,value in items:
                            if key in result:raise ValueError('Duplicate JSON key')
                            result[key]=value
                        return result
                    try:data=json.loads(self.rfile.read(size),object_pairs_hook=pairs,parse_constant=lambda value: (_ for _ in ()).throw(ValueError('Invalid JSON number')))
                    except (ValueError,UnicodeError,RecursionError):raise resource_storage.StorageError(400,'Invalid JSON')
                status,result=service.dispatch(method,parsed.path,parsed.query,data)
                return self.reply(status,result)
            except resource_storage.StorageError as exc:
                return self.reply(exc.status,dict(error=str(exc)[:512],**exc.details))
            except Exception:
                return self.reply(500,{'error':'Storage request failed.'})

        def do_GET(self):
            if urllib.parse.urlsplit(self.path).path.startswith('/api/docker/'):
                return self.storage_request('GET', docker_service)
            if urllib.parse.urlsplit(self.path).path.startswith('/api/storage/'):
                return self.storage_request('GET')
            if self.path == "/":
                self.reply(200, (ROOT / "assets/panel.html").read_bytes(), "text/html")
            elif urllib.parse.urlsplit(self.path).path == '/api/detail':
                if not self.authorized():
                    return self.reply(403, {'error':'Acceso local no válido.'})
                try:
                    query=urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query,strict_parsing=True,max_num_fields=2)
                    if set(query)!={'pid','start'} or any(len(v)!=1 for v in query.values()):
                        raise ValueError('Solicitud inválida.')
                    self.reply(200,process_detail(int(query['pid'][0]),query['start'][0]))
                except (ValueError,TypeError,OSError,subprocess.SubprocessError) as exc:
                    self.reply(400,{'error':str(exc)})
            elif self.path == "/api/cpu":
                if not self.authorized():
                    return self.reply(403, {"error": "Acceso local no válido."})
                self.reply(200, cpu_reader.read())
            elif self.path == "/api/state":
                if not self.authorized():
                    return self.reply(403, {"error": "Abrir el panel desde recursos panel; falta la clave local."})
                try:
                    with cache_lock:
                        if time.monotonic() - cache["at"] > 5:
                            cache.update(state=snapshot(), at=time.monotonic())
                        state=dict(cache["state"])
                    state["alerts"]=observe_alerts(state.get("processes",[]),state.get("projects",[]),state["alert_settings"],time.time(),time.monotonic(),self.headers.get("X-Recursos-Observation"),state.get("docker"))
                    state["docker"]=docker_service.observe_visible(state.get("docker", {}), self.headers.get("X-Recursos-Observation"))
                    self.reply(200,state)
                except (OSError, subprocess.SubprocessError, ValueError) as exc:
                    self.reply(500, {"error": str(exc)})
            else:
                self.reply(404, {"error": "No encontrado."})

        def do_POST(self):
            if urllib.parse.urlsplit(self.path).path.startswith('/api/docker/'):
                return self.storage_request('POST', docker_service)
            if urllib.parse.urlsplit(self.path).path.startswith('/api/storage/'):
                return self.storage_request('POST')
            if self.path not in {"/api/action","/api/alerts/preferences","/api/alerts/ack"}:
                return self.reply(404, {"error": "No encontrado."})
            if not self.authorized():
                return self.reply(403, {"error": "Acceso local no válido."})
            try:
                size = int(self.headers.get("Content-Length", 0))
                if not 0 < size <= 4096:
                    raise ValueError("Solicitud inválida.")
                data = json.loads(self.rfile.read(size))
                if not isinstance(data, dict):
                    raise ValueError("Solicitud inválida.")
                if self.path.startswith("/api/alerts/"):
                    try:
                        result=update_alert_preferences(data) if self.path.endswith("preferences") else acknowledge_alert(data)
                    except OSError:
                        return self.reply(500,{"error":"No se pudieron guardar las preferencias."})
                    cache["at"]=0
                    return self.reply(200,result)
                message = action(data)
                cache["at"] = 0
                self.reply(200, {"message": message})
            except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError) as exc:
                self.reply(400, {"error": str(exc)})

    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{server.server_port}/#{token}"
    owner = process_row(os.getpid())
    write_json(STATE / "panel.json", {"pid": os.getpid(), "start": owner["start"], "url": url})
    cpu_ticks()  # Prime the first reading without sampling a process-heavy command.
    system_metrics()
    print(url, flush=True)
    if open_browser:
        subprocess.run(["open", url], check=True)
    try:
        server.serve_forever(poll_interval=.5)
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        storage.shutdown()


def print_state(data, section=None):
    if section == "claude":
        print(f"{len(data['claude'])} sesiones de Claude abiertas")
        for r in data["claude"]:
            print(f"{r['project']:18} PID {r['pid']:6} {r['tty']:9} CPU {r['cpu']:5.1f}%  RAM {r['rss_bytes']/1024**2:6.0f} MB  {r['age']}")
            print("  " + r["cwd"] + (" · " + r["session_id"] if r["session_id"] else ""))
        return
    if section == "pruebas":
        plazas = data.get("plazas") or []
        print(f"Plazas pesadas: {sum(p['ocupada'] for p in plazas)}/{len(plazas)} ocupadas · {queue_settings()['workers']} workers por plaza")
        for p in plazas:
            j = p["job"]
            who = (f"{j['id']} · {j['project']} · PID {j.get('child_pid')} · {j['display_command']}" if j
                   else ("ocupada fuera de la cola nueva (versión anterior o limpieza)" if p["ocupada"] else "libre"))
            print(f"  plaza {p['plaza']} ({p['archivo']}): {who}")
        queued = [j for j in data["jobs"] if j["status"] == "queued"]
        if queued: print(f"En espera: {len(queued)}")
        for j in reversed(data["jobs"][:30]):
            print(f"{j['id']}  {j['status']:12} {j['project']}  {j['display_command']}")
        for r in data["tests"]:
            print(f"Externa PID {r['pid']} · {r['project']} · CPU {r['tree_cpu']}% · {r['command']}")
        return
    if section in {"browsers", "simulators", "diagnostics"}:
        print(json.dumps(data[section], indent=2, ensure_ascii=False))
        return
    s = data["system"]
    cpu = "midiendo" if s["cpu_percent"] is None else f"{s['cpu_percent']:.1f}%"
    print(f"CPU {cpu} · {s['cores']} núcleos · carga {s['load'][0]:.1f}")
    print(f"RAM ocupada {s['used_bytes']/1024**3:.1f}/{s['total_bytes']/1024**3:.0f} GB (incluye caché) · swap {s['swap_bytes']/1024**3:.1f} GB · comprimida {s['compressed_bytes']/1024**3:.1f} GB")
    print(f"Claude {len(data['claude'])} · Playwright {len(data['browsers'])} · simuladores {len(data['simulators'])} · pruebas externas {len(data['tests'])}")
    for r in data["processes"][:10]:
        print(f"PID {r['pid']:6} CPU {r['cpu']:6.1f}% RAM {r['rss_bytes']/1024**2:7.0f} MB  {r['name']}")


def test_main(argv):
    parser = argparse.ArgumentParser(prog="test-safe", description="Vitest con cola global de N plazas (pruebas.plazas), workers por plaza fijos y límite de heap por proceso.")
    parser.add_argument("--cwd", type=Path, default=Path.cwd())
    parser.add_argument("--timeout", type=int, default=1800, help="Máximo de segundos ejecutando, sin contar espera (1800).")
    parser.add_argument("--heap-mb", type=int, default=4096, help="Heap de V8 por proceso; no es un límite de RAM total.")
    args, forwarded = parser.parse_known_args(argv)
    if forwarded[:1] == ["--"]:
        forwarded = forwarded[1:]
    if args.timeout < 1 or args.heap_mb < 128:
        raise ValueError("timeout >= 1 y heap-mb >= 128.")
    cwd = args.cwd.resolve(strict=True)
    if not cwd.is_dir():
        raise ValueError("cwd debe ser un directorio.")
    return run_job(vitest_command(cwd, forwarded), cwd, args.timeout, args.heap_mb)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if Path(sys.argv[0]).name == "test-safe":
        return test_main(argv)
    if argv[:1] in (["docker"], ["profilaxis"]):  # profilaxis de recursos: resource_profilaxis.py
        import resource_profilaxis
        return resource_profilaxis.main(argv if argv[0] == "docker" else argv[1:])
    if argv[:1] == ["disco"]:
        if argv[1:2] == ["limpieza"]:
            from resource_disk_cleanup import main as cleanup_main
            return cleanup_main(argv[2:], STATE, capacity_check=maintenance_capacity_check)
        from resource_disk_audit import main as disk_main
        return disk_main(argv[1:], STATE)
    parser = argparse.ArgumentParser(prog="recursos")
    sub = parser.add_subparsers(dest="action", required=True)
    capacity=sub.add_parser("capacidad",help="Lectura breve de capacidad cooperativa, sin inventario de procesos.")
    capacity.add_argument("--json",action="store_true")
    inspect=sub.add_parser("inspeccionar",help="Inspección de solo lectura ligada a PID e inicio.")
    inspect.add_argument("pid",type=int)
    inspect.add_argument("--start",required=True)
    inspect.add_argument("--json",action="store_true")
    execute=sub.add_parser("ejecutar",help="Ejecutar un comando mediante la cola FIFO compartida.")
    execute.add_argument("--timeout",type=float,default=900)
    execute.add_argument("--espera-max",type=float,default=3600)  # 2-dic-2026: con 120 s los gates se rendían sin correr cuando la cola estaba llena (18 veces en 2 h)
    execute.add_argument("--exclusivo",action="store_true",help="Toma todas las plazas: no corre junto a ninguna otra tarea pesada (limpieza de disco).")
    execute.add_argument("--ligero",action="store_true",help="Carril ligero (light.lock): corre junto a un exclusivo; un solo ligero a la vez.")
    execute.add_argument("--hilos",type=int,default=min(2,os.cpu_count() or 1))
    execute.add_argument("--cwd",type=Path,default=Path.cwd())
    execute.add_argument("comando",nargs=argparse.REMAINDER)
    for name in ("estado", "sesiones", "pruebas", "navegadores", "simuladores", "diagnosticos"):
        sub.add_parser(name).add_argument("--json", action="store_true")
    sub.add_parser("app", help="Abrir la app nativa de macOS.")
    watch = sub.add_parser("observar")
    watch.add_argument("--intervalo", type=float, default=8)
    cancel = sub.add_parser("cancelar")
    cancel.add_argument("id")
    close = sub.add_parser("cerrar")
    close.add_argument("kind", choices=["browser", "test"])
    close.add_argument("pid", type=int)
    close.add_argument("--start", required=True, help="Valor start de la salida JSON; protege contra reutilización de PID.")
    shutdown = sub.add_parser("apagar")
    shutdown.add_argument("udid")
    log = sub.add_parser("log")
    log.add_argument("id")
    wt = sub.add_parser("worktrees", help="Inventario y cierre seguro de worktrees de git.")
    wt.add_argument("accion", nargs="?", choices=["listar", "cerrar", "podar", "aligerar", "archivar", "restaurar"], default="listar")
    wt.add_argument("rutas", nargs="*", help="cerrar: rutas de worktrees.")
    wt.add_argument("--repo", help="Limitar a un repo (cualquier ruta dentro de él).")
    wt.add_argument("--todos", action="store_true", help="listar: incluir los activos.")
    wt.add_argument("--cerrables", action="store_true", help="cerrar: todos los cerrables (de --repo o de todos los repos).")
    wt.add_argument("--json", action="store_true")
    wt.add_argument("--simular", action="store_true", help="aligerar/archivar: solo medir, no tocar nada.")
    wt.add_argument("--revisar", action="store_true", help="archivar: todos los «revisar» y «cerrable» inactivos.")
    wt.add_argument("--dias", type=int, default=14, help="archivar --revisar: solo con N días o más sin actividad (14).")
    wt.add_argument("--ruta", help="restaurar: carpeta destino (por defecto la original).")
    panel = sub.add_parser("panel")
    panel.add_argument("--port", type=int, default=8769)
    panel.add_argument("--open", action="store_true")
    panel.add_argument("--background", action="store_true")
    panel.add_argument("--stop", action="store_true", help="Detener el panel local iniciado por esta herramienta.")
    args = parser.parse_args(argv)
    if args.action=="capacidad":
        result=capacity_assessment()
        if args.json:
            print(json.dumps(result,ensure_ascii=False,separators=(",",":"),sort_keys=True))
        else:
            title={"allow":"Capacidad disponible para otra tarea.","defer":"Posponer trabajo pesado.","unknown":"Capacidad sin lectura suficiente."}[result["decision"]]
            print(title)
            for reason in result["reasons"]: print("- "+reason)
            print("Lectura breve y cooperativa; no reserva capacidad ni mide cargas de cada proceso.")
        return {"allow":0,"defer":75,"unknown":69}[result["decision"]]
    elif args.action=="inspeccionar":
        result=process_detail(args.pid,args.start)
        if args.json: print(json.dumps(result,ensure_ascii=False,separators=(",",":"),sort_keys=True))
        else:
            print(f"{result['name']} · PID {result['pid']} · inicio {result['start']}")
            print(f"CPU propia {result.get('own_cpu')}% · RAM residente {result.get('own_rss_bytes')} bytes")
            print(result.get("activity","Actividad no determinada"))
        return 0
    elif args.action=="ejecutar":
        argv=args.comando[1:] if args.comando[:1]==["--"] else args.comando
        if not argv or not all(isinstance(part,str) and part for part in argv):
            parser.error("ejecutar requiere un comando y sus argumentos después de --")
        if math.isfinite(args.espera_max) and args.espera_max>3600:
            print("Aviso: --espera-max recortado a 3600 s.",file=sys.stderr)
            args.espera_max=3600
        if (isinstance(args.timeout,bool) or not math.isfinite(args.timeout) or not 0<args.timeout<=7200
                or isinstance(args.espera_max,bool) or not math.isfinite(args.espera_max)
                or not 0<=args.espera_max<=3600):
            parser.error("timeout debe ser >0 y <=7200; espera-max debe estar entre 0 y 3600 segundos")
        cores=os.cpu_count() or 1
        if not 1<=args.hilos<=cores: parser.error(f"hilos debe estar entre 1 y {cores}")
        try: cwd=args.cwd.expanduser().resolve(strict=True)
        except OSError as exc: parser.error("cwd no está disponible: "+str(exc))
        if not cwd.is_dir(): parser.error("cwd debe ser un directorio")
        return run_job(argv,cwd,args.timeout,require_capacity=True,wait_max=args.espera_max,threads=args.hilos,
                       light=args.ligero or is_light_command(argv), exclusive=args.exclusivo)
    elif args.action == "app":
        app = Path.home() / "Applications/Recursos.app"
        if not app.is_dir():
            raise ValueError("Compilar la app con: python3 " + str(ROOT / "native/build.py"))
        subprocess.run(["open", str(app)], check=True)
    elif args.action == "worktrees":
        if args.accion == "listar":
            rows = resource_worktrees.inventory(args.repo)
            print(json.dumps(rows, ensure_ascii=False, indent=2) if args.json else resource_worktrees.report(rows, args.todos))
        elif args.accion == "podar":
            done = resource_worktrees.prune(args.repo)
            print("Registros huérfanos quitados en: " + (", ".join(done) or "ninguno"))
        elif args.accion == "aligerar":
            from concurrent.futures import ThreadPoolExecutor
            rows = {r["path"]: r for r in resource_worktrees.inventory(args.repo)}
            paths = [str(Path(p).expanduser().resolve()) for p in args.rutas] or [p for p, r in rows.items() if r["clase"] in ("cerrable", "revisar")]
            def one(path):
                try:
                    return resource_worktrees.lighten(path, args.simular, rows.get(path)), None
                except (ValueError, subprocess.SubprocessError, OSError) as error:
                    return None, str(error)
            total = failed = 0
            with ThreadPoolExecutor(4) as pool:
                for res, err in pool.map(one, paths):
                    if err:
                        failed += 1
                        print(err, file=sys.stderr)
                    elif res[0]:
                        total += res[0]
                        print(res[1], flush=True)
            print(f"Total: {total / 1048576:.1f} GB {'recuperables' if args.simular else 'liberados'} en {len(paths)} worktrees.")
            return 1 if failed else 0
        elif args.accion == "restaurar":
            if len(args.rutas) != 1:
                raise ValueError("restaurar: indicar una ref (refs/archivo/...), su slug o la ruta original.")
            print(resource_worktrees.restore(args.rutas[0], args.ruta))
        elif args.accion == "archivar":
            targets = args.rutas or ([r["path"] for r in resource_worktrees.inventory(args.repo)
                                      if r["clase"] in ("revisar", "cerrable") and r.get("dias", 0) >= args.dias] if args.revisar else [])
            if not targets:
                raise ValueError("Indicar rutas o --revisar.")
            failed = 0
            for path in targets:
                try:
                    print(resource_worktrees.archive(path, args.simular), flush=True)
                except (ValueError, subprocess.SubprocessError, OSError) as error:
                    failed += 1
                    print(str(error), file=sys.stderr, flush=True)
            print(f"{len(targets) - failed} de {len(targets)} {'archivables' if args.simular else 'archivados'}.")
            return 1 if failed else 0
        else:
            targets = args.rutas or ([r["path"] for r in resource_worktrees.inventory(args.repo) if r["clase"] == "cerrable"] if args.cerrables else [])
            if not targets:
                raise ValueError("Indicar rutas o --cerrables.")
            failed = 0
            for path in targets:
                try:
                    print(resource_worktrees.close(path))
                except (ValueError, subprocess.SubprocessError) as error:
                    failed += 1
                    print(str(error), file=sys.stderr)
            return 1 if failed else 0
    elif args.action == "cancelar":
        print(cancel_job(args.id))
    elif args.action == "cerrar":
        print(process_action(args.kind, args.pid, args.start))
    elif args.action == "apagar":
        print(action({"kind": "simulator", "udid": args.udid}))
    elif args.action == "log":
        path = job_path(args.id).with_suffix(".log")
        with path.open() as stream:
            shutil.copyfileobj(stream, sys.stdout)
    elif args.action == "panel":
        initialize()
        previous = read_json(STATE / "panel.json")
        if args.stop:
            if previous and same_process(previous["pid"], previous["start"]):
                os.kill(previous["pid"], signal.SIGTERM)
                print("Panel detenido.")
            else:
                print("El panel no está iniciado.")
            return 0
        if previous and same_process(previous["pid"], previous["start"]):
            print(previous["url"])
            if args.open:
                subprocess.run(["open", previous["url"]], check=True)
            return 0
        if args.background:
            with (STATE / "panel.log").open("a") as log_stream:
                child = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "panel", "--port", str(args.port)], stdout=log_stream, stderr=log_stream, start_new_session=True)
            for _ in range(50):
                previous = read_json(STATE / "panel.json")
                if previous and previous["pid"] == child.pid:
                    print(previous["url"])
                    if args.open:
                        subprocess.run(["open", previous["url"]], check=True)
                    return 0
                if child.poll() is not None:
                    raise ValueError("No se pudo iniciar el panel; revisar " + str(STATE / "panel.log"))
                time.sleep(.1)
            raise ValueError("El panel no respondió a tiempo.")
        serve_panel(args.port, args.open)
    elif args.action == "observar":
        if args.intervalo < 3:
            raise ValueError("Usar intervalos de al menos 3 segundos.")
        while True:
            if sys.stdout.isatty():
                print("\033[2J\033[H", end="")
            print_state(snapshot())
            time.sleep(args.intervalo)
    else:
        data = snapshot()
        section = {"sesiones": "claude", "navegadores": "browsers", "simuladores": "simulators", "diagnosticos": "diagnostics"}.get(args.action, args.action)
        if args.json:
            value = data if args.action == "estado" else ({"plazas": data["plazas"], "jobs": data["jobs"], "external": data["tests"]} if args.action == "pruebas" else data[section])
            print(json.dumps(value, ensure_ascii=False, indent=2))
        else:
            print_state(data, section)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
