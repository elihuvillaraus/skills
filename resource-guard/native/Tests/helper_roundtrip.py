"""Disposable native Trash proof. Restore only the returned exact fixture identity."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import uuid

helper = Path.home() / 'Library/Caches/resource-guard/swift-build/debug/RecursosFileHelper'
escrow = Path(tempfile.mkdtemp(prefix='.recursos-escrow-', dir=Path.home()))
os.chmod(escrow, 0o700)
source = escrow / 'fixture'
content = ('Recursos disposable helper proof ' + uuid.uuid4().hex).encode()
source.write_bytes(content)
identity = source.lstat()
request = dict(version=1, operation='trash', request_id=uuid.uuid4().hex, escrow_path=str(source), expected_device=identity.st_dev, expected_inode=identity.st_ino)
for changes in ({'expected_device': identity.st_dev + 1}, {'operation': 'purge'}, {'extra': True}):
    refused = subprocess.run([str(helper)], input=json.dumps(request | changes), text=True, capture_output=True, timeout=20)
    assert refused.returncode != 0 and source.read_bytes() == content
    assert source.lstat().st_ino == identity.st_ino
result = subprocess.run([str(helper)], input=json.dumps(request), text=True, capture_output=True, timeout=20)
report = dict(exit_code=result.returncode, stdout=result.stdout, stderr=result.stderr, source=str(source))
try:
    reply = json.loads(result.stdout)
    assert result.returncode == 0 and reply['status'] == 'succeeded', report
    destination = Path(reply['resulting_path'])
    actual = destination.lstat()
    assert (actual.st_dev, actual.st_ino) == (identity.st_dev, identity.st_ino)
    assert (reply['device'], reply['inode']) == (actual.st_dev, actual.st_ino)
    assert destination.read_bytes() == content and not source.exists()
    # The destination belongs exclusively to this fixture, and the original slot is absent.
    assert not source.exists()
    os.rename(destination, source)
    assert source.read_bytes() == content and source.lstat().st_ino == identity.st_ino
    report.update(restored=True, exact_bytes=True, returned_identity=True, preflight_refusals=3, resulting_path=str(destination))
finally:
    output = Path(__file__).resolve().parents[2] / 'docs/tasks/disk-recovery/helper-roundtrip.json'
    output.write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report))
