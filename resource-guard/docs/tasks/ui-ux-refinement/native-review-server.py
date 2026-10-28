#!/usr/bin/env python3
"""Private review engine with real read-only system data and isolated app state."""
import json
import os
from pathlib import Path
import sys
import tempfile

root = Path(__file__).resolve().parents[3]
cache = Path.home() / 'Library/Caches/resource-guard'
cache.mkdir(parents=True, exist_ok=True)
base = Path(tempfile.mkdtemp(prefix='ui-review-', dir=cache))
os.environ['RESOURCE_GUARD_STATE'] = str(base / 'state')
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
sys.path.insert(0, str(root / 'scripts'))
import recursos

Path(__file__).with_name('native-review-manifest.json').write_text(json.dumps(dict(
    base=str(base), state=str(base / 'state'), panel_info=str(base / 'state/panel.json'),
    server_pid=os.getpid(), scope='Real system observations; isolated queue/preferences/journal. No user Docker mutation authorized by this launcher.'
), indent=2) + '\n')
recursos.serve_panel(0)
