"""Snapshot-triggered, bounded, read-only Docker inventory."""
import copy
import datetime
import json
import os
import re
import selectors
import shutil
import subprocess
import threading
import time

MAX_INVENTORY=256

class OutputLimit(Exception):
    pass

def bounded_run(argv, timeout, env):
    process = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    selector = selectors.DefaultSelector()
    buffers = {process.stdout: bytearray(), process.stderr: bytearray()}
    deadline = time.monotonic() + timeout
    try:
        for stream in buffers:
            os.set_blocking(stream.fileno(), False)
            selector.register(stream, selectors.EVENT_READ)
        while selector.get_map():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError()
            for key, _ in selector.select(min(remaining, .1)):
                chunk = os.read(key.fileobj.fileno(), 65536)
                if not chunk:
                    selector.unregister(key.fileobj)
                    continue
                target = buffers[key.fileobj]
                limit = 1048576 if key.fileobj is process.stdout else 65536
                if len(target) + len(chunk) > limit:
                    raise OutputLimit()
                target.extend(chunk)
        process.wait(timeout=max(.001, deadline-time.monotonic()))
        if process.returncode:
            raise RuntimeError('docker_command_failed')
        return buffers[process.stdout].decode('utf-8', 'replace')
    finally:
        selector.close()
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=.1)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        process.stdout.close()
        process.stderr.close()

_lock = threading.Lock()
_worker = None
_cache = None
_attempt = None
_runner = bounded_run
_clock = time.monotonic
_environ = None
_which = shutil.which
_resolver = None

def configure(project_resolver=None):
    global _resolver
    _resolver = project_resolver

def _empty(status='loading', reason=None):
    return dict(status=status, measured_at=None, context=None, containers=[], images=[], truncated=False, reason=reason)

def _reset_for_tests(runner=bounded_run, clock=time.monotonic, environ=None, which=shutil.which, project_resolver=None):
    global _worker, _cache, _attempt, _runner, _clock, _environ, _which, _resolver
    _wait_for_tests()
    _worker = _cache = _attempt = None
    _runner, _clock, _environ, _which, _resolver = runner, clock, environ, which, project_resolver

def _wait_for_tests():
    worker = _worker
    if worker:
        worker.join(5)

def docker_inventory_cached(now):
    global _worker, _attempt
    with _lock:
        if (_worker is None or not _worker.is_alive()) and (_attempt is None or now-_attempt >= 60):
            _attempt = now
            _worker = threading.Thread(target=_refresh, args=(now,), daemon=True, name='resource-docker')
            _worker.start()
        result = copy.deepcopy(_cache or _empty())
        if result['status'] == 'ready' and now-result['measured_at'] >= 60:
            result['status'] = 'stale'
            result['reason'] = 'refresh_pending'
        return result

def _json_lines(value):
    return [json.loads(line) for line in value.splitlines() if line.strip()]

def _ids(value,limit=64):
    values = list(dict.fromkeys(line.strip() for line in value.splitlines() if re.fullmatch(r'(?:sha256:)?[0-9a-f]{12,64}', line.strip())))
    return values[:limit], len(values)>limit

def _memory(value):
    match = re.match(r'([\d]+(?:\.\d+)?)\s*(B|KiB|MiB|GiB|TiB|kB|MB|GB)(?=\s|/|$)', str(value))
    if not match:
        return None
    powers={'B':1,'KiB':1024,'MiB':1024**2,'GiB':1024**3,'TiB':1024**4,'kB':1000,'MB':1000**2,'GB':1000**3}
    return int(float(match[1])*powers[match[2]])

def _refresh(now):
    global _cache
    result = _empty()
    deadline = _clock()+10
    env = dict(os.environ if _environ is None else _environ)
    clean = {k:v for k,v in env.items() if not k.startswith('DOCKER_')}
    cli = _which('docker')
    endpoint = None
    def run(args, pinned=True):
        remaining=deadline-_clock()
        if remaining <= 0:
            raise TimeoutError()
        output = _runner([cli]+(['--config',env['DOCKER_CONFIG']] if not pinned and env.get('DOCKER_CONFIG') else [])+(['--host',endpoint] if pinned else [])+args, min(3,remaining), clean)
        if _clock() >= deadline:
            raise TimeoutError()
        return output
    try:
        if not cli:
            raise FileNotFoundError()
        context = env.get('DOCKER_CONTEXT')
        if context:
            endpoint = json.loads(run(['context','inspect',context,'--format','{{json .Endpoints.docker.Host}}'],False))
            result['context']=context
        elif env.get('DOCKER_HOST'):
            endpoint = env['DOCKER_HOST']
            result['context']='environment'
        else:
            context=run(['context','show'],False).strip()
            if not context or len(context)>256 or any(ord(c)<32 for c in context):
                raise ValueError()
            result['context']=context
            endpoint=json.loads(run(['context','inspect',context,'--format','{{json .Endpoints.docker.Host}}'],False))
        if not isinstance(endpoint,str) or not endpoint.startswith('unix:///') or '\x00' in endpoint or any(ord(c)<32 for c in endpoint):
            result.update(status='unsupported_context',reason='remote_or_invalid_endpoint')
        else:
            try:
                daemon=json.loads(run(['info','--format','{{json .ID}}']))
                result['daemon_id']=daemon if isinstance(daemon,str) and daemon else None
            except (ValueError,TypeError,RuntimeError):
                result['daemon_id']=None
            ids,truncated=_ids(run(['ps','-a','--format','{{.ID}}','--no-trunc']),MAX_INVENTORY)
            result['truncated']=truncated
            fields={'id':'.Id','name':'.Name','state':'.State.Status','created_at':'.Created','started_at':'.State.StartedAt','finished_at':'.State.FinishedAt'}
            labels={'compose_project':'project','compose_service':'service','compose_working_dir':'project.working_dir','compose_config_files':'project.config_files'}
            parts=['"'+k+'":{{json '+v+'}}' for k,v in fields.items()]
            parts += ['"'+k+'":{{json (index .Config.Labels "com.docker.compose.'+v+'")}}' for k,v in labels.items()]
            if ids:
                records=_json_lines(run(['inspect','--type','container','--format','{'+','.join(parts)+'}']+ids))
                for raw in records[:MAX_INVENTORY]:
                    if raw.get('id') not in ids:
                        continue
                    container={k:raw.get(k) for k in list(fields)+list(labels)}
                    container['name']=str(container['name'] or '').lstrip('/')
                    container.update(project_id=None,ownership_status='unverified' if container['compose_working_dir'] else 'unknown',source='docker-inspect-compose-labels',cpu_percent=None,memory_bytes=None,stats_measured_at=None,accounting_domain='container')
                    path=container['compose_working_dir']
                    if _resolver and isinstance(path,str) and os.path.isabs(path) and not any(ord(c)<32 for c in path):
                        identity=_resolver(path)
                        if identity and identity.get('canonical_path'):
                            container.update(project_id=identity.get('id') or identity.get('project_id'),ownership_status='known')
                    try:
                        started=datetime.datetime.fromisoformat(container['started_at'].replace('Z','+00:00')).timestamp()
                        container['uptime_seconds']=now-started if container['state']=='running' and 0<started<=now else None
                    except (ValueError,TypeError,AttributeError,OverflowError):container['uptime_seconds']=None
                    result['containers'].append(container)
                running=[c['id'] for c in result['containers'] if c['state']=='running']
                if running:
                    try:
                        stats=_json_lines(run(['stats','--no-stream','--no-trunc','--format','{{json .}}']+running))
                        for stat in stats:
                            for container in result['containers']:
                                if stat.get('ID')==container['id']:
                                    cpu=float(stat.get('CPUPerc','').rstrip('%'))
                                    if 0<=cpu<float('inf'):
                                        container.update(cpu_percent=cpu,memory_bytes=_memory(stat.get('MemUsage')),stats_measured_at=now)
                                        container['io_counters_exact']=True
                                        for field,raw in (('network',stat.get('NetIO')),('block',stat.get('BlockIO'))):
                                            values=str(raw or '').split('/')
                                            container['io_counters_exact'] &= len(values)==2 and all(re.fullmatch(r'\d+\s*B',v.strip()) is not None for v in values)
                                            keys=('network_rx_bytes','network_tx_bytes') if field=='network' else ('block_read_bytes','block_write_bytes')
                                            container.update(dict(zip(keys,[_memory(v.strip()) for v in values] if len(values)==2 else [None,None])))
                    except (ValueError,TypeError,RuntimeError):
                        pass
            image_ids,more=_ids(run(['image','ls','--filter','dangling=true','--quiet','--no-trunc']))
            result['truncated'] |= more
            if image_ids:
                images=_json_lines(run(['image','inspect','--format','{"id":{{json .Id}},"created_at":{{json .Created}},"size_bytes":{{json .Size}}}']+image_ids))
                result['images']=[dict(id=i['id'],created_at=i.get('created_at'),size_bytes=i.get('size_bytes'),kind='dangling_image',reason='review_dangling_image') for i in images[:64] if i.get('id') in image_ids]
            result.update(status='ready',measured_at=now)
    except TimeoutError:
        result.update(status='timeout',reason='refresh_timeout')
    except OutputLimit:
        result.update(status='unavailable',reason='output_limit',truncated=True)
    except FileNotFoundError:
        result.update(status='unavailable',reason='cli_absent')
    except Exception:
        result.update(status='unavailable',reason='docker_unavailable')
    with _lock:
        if result['status']!='ready' and _cache and _cache['measured_at'] is not None:
            old=copy.deepcopy(_cache)
            old.update(status='stale',reason=result['reason'],truncated=old['truncated'] or result['truncated'])
            result=old
        _cache=result

def invalidate():
    global _attempt
    with _lock:_attempt=None
