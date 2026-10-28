#!/usr/bin/env python3
"""Exercise the real reviewed HTTP pipeline only on newly created owned fixtures."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import secrets
import sys
import time
import urllib.parse
import urllib.request

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--run-owned-fixture', action='store_true')
if not parser.parse_args().run_owned_fixture:
    parser.error('Explicit --run-owned-fixture is required; existing workloads are never selected.')
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / 'scripts'))
from resource_docker_actions import DockerService, Session

manifest = json.loads((HERE / 'native-review-manifest.json').read_text())
info = json.loads(Path(manifest['panel_info']).read_text())
url = urllib.parse.urlsplit(info['url'])
assert url.scheme == 'http' and url.hostname == '127.0.0.1' and url.port and url.fragment
origin = urllib.parse.urlunsplit((url.scheme, url.netloc, '', '', ''))
nonce = secrets.token_hex(6)
name = 'recursos-ui-qa-' + nonce
volume = name + '-data'
label = 'mx.marketinc.recursos.fixture'
marker = 'owned-fixture-' + nonce
report_path = HERE / ('live-docker-proof-' + nonce + '.json')
report = dict(started_at=time.time(), scope='New uniquely labeled fixture only; no existing user container selected.',
              name=name, volume=volume, operations=[], marker_verified=False, cleanup=[])
container_id = None

def save():
    report_path.write_text(json.dumps(report, indent=2) + '\n')

def api(path, payload=None):
    body = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(origin + path, data=body, headers={
        'X-Recursos-Token': url.fragment, 'Content-Type': 'application/json'})
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.load(response)

def session():
    return Session(DockerService(Path(manifest['base']) / 'fixture-owner'))

def owned_container(s, ident):
    value = s.run(['inspect', '--type', 'container', '--format',
                   '{{json (index .Config.Labels "' + label + '")}}', ident])
    assert json.loads(value) == nonce, 'Fixture identity label changed'

def action(operation):
    s = session()
    owned_container(s, container_id)
    payload = dict(operation=operation, project_name=name) if operation == 'project_down' else dict(operation=operation, container_id=container_id)
    plan = api('/api/docker/plans', payload)
    assert {t['id'] for t in plan['targets']} == {container_id}
    assert plan['coverage']['complete']
    record = dict(operation=operation, plan={k:v for k,v in plan.items() if k not in ('nonce', 'confirmation')})
    report['operations'].append(record)
    save()
    execute = dict(plan_id=plan['plan_id'], nonce=plan['nonce'], confirmation=plan['confirmation'])
    if operation == 'project_down':
        execute['irreversible_acknowledged'] = True
        assert volume in {v.get('name') for v in plan['retained_volumes']}
    result = api('/api/docker/execute', execute)
    record['operation_id'] = result['operation_id']
    save()
    deadline = time.monotonic() + 60
    while result['active'] and time.monotonic() < deadline:
        time.sleep(.2)
        result = api('/api/docker/operation?' + urllib.parse.urlencode(dict(id=result['operation_id'])))
    record['result'] = result
    save()
    assert result['state'] == 'completed' and not result['active'], 'Fixture operation did not complete; do not retry its effect'
    assert all(step['outcome'] == 'succeeded' for target in result['targets'] for step in target['steps'])

save()
try:
    s = session()
    report['existing_container_count'] = len(s.ids())
    tags = s.run(['image', 'ls', '--format', '{{.Repository}}:{{.Tag}}']).splitlines()
    candidates = [t for t in tags if t.split(':',1)[0] in ('alpine','busybox','redis','postgres') and not t.endswith(':<none>')]
    assert candidates, 'No eligible known local image; no image will be pulled'
    image = s.run(['image', 'inspect', '--format', '{{.Id}}', candidates[0]]).strip()
    assert re.fullmatch(r'sha256:[0-9a-f]{64}', image)
    report.update(image=image, image_tag=candidates[0], expected_marker_sha256=hashlib.sha256(marker.encode()).hexdigest())
    assert s.run(['volume', 'create', '--label', label + '=' + nonce, volume]).strip() == volume
    command = "printf '%s' '" + marker + "' > /fixture-data/marker; dd if=/dev/zero of=/tmp/recursos-writable.bin bs=1024 count=1024 2>/dev/null; exec sleep 600"
    container_id = s.run(['container','create','--pull=never','--name',name,'--init','--network','none',
        '--cpus','0.1','--memory','64m','--pids-limit','16','--cap-drop','ALL','--security-opt','no-new-privileges',
        '--no-healthcheck','--label',label+'='+nonce,'--label','com.docker.compose.project='+name,
        '--label','com.docker.compose.service=fixture','--label','com.docker.compose.project.working_dir='+manifest['base'],
        '--mount','type=volume,src='+volume+',dst=/fixture-data','--entrypoint','/bin/sh',image,'-c',command]).strip()
    assert re.fullmatch(r'[0-9a-f]{64}', container_id)
    report['container_id'] = container_id
    owned_container(s, container_id)
    save()
    for operation in ('start','stop','start','restart','project_down'):
        action(operation)
    s = session()
    assert container_id not in s.ids()
    value = json.loads(s.run(['volume','inspect','--format','{{json (index .Labels "'+label+'")}}',volume]))
    assert value == nonce
    actual = s.run(['run','--rm','--pull=never','--name',name+'-verify','--network','none','--cpus','0.1',
        '--memory','64m','--pids-limit','16','--cap-drop','ALL','--security-opt','no-new-privileges','--label',label+'='+nonce,
        '--mount','type=volume,src='+volume+',dst=/fixture-data,readonly','--entrypoint','/bin/sh',image,'-c','cat /fixture-data/marker'])
    assert actual == marker
    report.update(marker_verified=True, container_removed=True, status='passed')
except Exception as exc:
    report.update(status='failed', error=type(exc).__name__ + ': ' + str(exc)[:200])
    raise
finally:
    try:
        s = session()
        if container_id and container_id in s.ids():
            owned_container(s, container_id)
            row = s.inspect([container_id])[0]
            if row['state'] == 'running':
                s.run(['container','stop','--timeout','10',container_id],15)
            s.run(['container','rm',container_id])
            report['cleanup'].append('Exact owned fixture container removed')
        if report['marker_verified']:
            assert json.loads(s.run(['volume','inspect','--format','{{json (index .Labels "'+label+'")}}',volume])) == nonce
            s.run(['volume','rm',volume])
            report['cleanup'].append('Exact owned fixture volume removed after retained-data proof')
        else:
            report['cleanup'].append('Fixture volume retained for inspection; no unverified content purged')
    except Exception as exc:
        report['cleanup'].append('Cleanup incomplete: ' + type(exc).__name__)
    report['finished_at'] = time.time()
    save()
print(json.dumps(dict(status=report['status'], report=str(report_path), operations=len(report['operations']),
                      retained_volume_data_verified=report['marker_verified'], cleanup=report['cleanup']), indent=2))
