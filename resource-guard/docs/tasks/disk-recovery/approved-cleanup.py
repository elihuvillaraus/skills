#!/usr/bin/env python3
"""Run only the six conversation-approved targets through the reviewed engine.

Default is observation and review only. --execute consumes the recorded approval;
the engine still performs all fresh safety checks. No caller paths are accepted.
"""
import argparse
import datetime
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / 'scripts'))
import resource_storage as storage

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--execute', action='store_true')
args = parser.parse_args()
if args.execute and datetime.date.today() != datetime.date(2026, 10, 27):
    parser.error('This authorization is restricted to the 2026-10-27 incident.')
authorization = json.loads((HERE / 'cleanup-authorization.json').read_text())
paths = [os.path.realpath(p) for approval in authorization['approvals'] for p in approval['paths']]
assert len(paths) == 6 and len(set(paths)) == 6
identities = {x['path']: x for x in json.loads((HERE / 'approved-root-identities.json').read_text())['targets']}
roots = {'Approved development ' + str(i): Path(p).parent for i, p in enumerate(paths[:-1])}
roots['User temporary tools'] = Path(paths[-1]).parent
state = Path.home() / 'Library/Application Support/resource-guard/approved-disk-recovery-20261027'
service = storage.StorageService(roots, state, None, None)
report = dict(started_at=storage.utc(), execute=args.execute, authorization='cleanup-authorization.json',
              free_before_bytes=shutil.disk_usage('/System/Volumes/Data').free, targets=[])
previously_completed = set()
for previous in HERE.glob('cleanup-execution*.json'):
    previous_report = json.loads(previous.read_text())
    previously_completed.update(t['path'] for t in previous_report['targets'] if t.get('status') == 'complete')
report_path = HERE / (('cleanup-execution-' + str(time.time_ns()) + '.json') if args.execute else 'cleanup-preflight.json')

def save():
    report_path.write_text(json.dumps(report, indent=2) + '\n')

save()
for index, path in enumerate(paths):
    target = dict(path=path, exists_before=os.path.lexists(path))
    report['targets'].append(target)
    if path in previously_completed:
        target['status'] = 'previously_completed_no_repeat'
        save()
        continue
    if not target['exists_before']:
        target['status'] = 'already_absent'
        save()
        continue
    observed = os.lstat(path)
    if identities[path] != dict(path=path, device=observed.st_dev, inode=observed.st_ino, mode=stat.S_IFMT(observed.st_mode), uid=observed.st_uid):
        target.update(status='blocked', reason='Original approved root identity changed')
        save()
        continue
    scope = list(roots)[index]
    scan = service.start_scan([scope], ['folders', 'development'])
    while scan['state'] in ('queued', 'running'):
        time.sleep(.2)
        scan = service.scan(scan['scan_id'])
    rows = list(scan['objects'])
    while scan.get('next_offset') is not None:
        scan = service.scan(scan['scan_id'], scan['next_offset'])
        rows.extend(scan['objects'])
    target['scan'] = {k: scan[k] for k in ('scan_id', 'state', 'coverage', 'total_objects')}
    matches = [row for row in rows if row.get('path') == path]
    if len(matches) != 1:
        target.update(status='blocked', reason='Exact approved object not uniquely inventoried')
        save()
        continue
    observed = os.lstat(path)
    if identities[path] != dict(path=path, device=observed.st_dev, inode=observed.st_ino, mode=stat.S_IFMT(observed.st_mode), uid=observed.st_uid):
        target.update(status='blocked', reason='Original approved root identity changed during scan')
        save()
        continue
    try:
        for attempt in range(3):
            plan = service.create_plan(scan['scan_id'], [matches[0]['id']], 'purge_generated')
            if not plan['blocked_reasons'] or not all('Complete current-user process activity unavailable' in reason for reason in plan['blocked_reasons']):
                break
            if attempt < 2:
                time.sleep(.2)
        target['review'] = {k: v for k, v in plan.items() if k != 'nonce'}
        if plan['blocked_reasons']:
            target['status'] = 'blocked'
        elif args.execute:
            result = service.execute_plan(plan['plan_id'], plan['nonce'], plan['confirmation'], True)
            target['operation_id'] = result['operation_id']
            save()
            while result['state'] in ('queued', 'running'):
                time.sleep(.1)
                result = service.operation(result['operation_id'])
            target.update(status=result['state'], operation=result, exists_after=os.path.lexists(path))
        else:
            target['status'] = 'review_only'
    except (storage.StorageError, OSError) as exc:
        target.update(status='blocked', reason=str(exc))
    save()
report.update(finished_at=storage.utc(), free_after_bytes=shutil.disk_usage('/System/Volumes/Data').free)
report['observed_free_delta_bytes'] = report['free_after_bytes'] - report['free_before_bytes']
report['measurement_note'] = 'Observed system-wide delta includes concurrent activity and APFS accounting; not a guaranteed exclusive reclaim measurement.'
save()
print(json.dumps(dict(report=str(report_path), targets=[dict(path=t['path'], status=t['status']) for t in report['targets']],
                      free_before_bytes=report['free_before_bytes'], free_after_bytes=report['free_after_bytes']), indent=2))
