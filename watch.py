"""Double-click launcher. Store settings beside this script, outside the repo."""
from pathlib import Path
import json
import sys
import subprocess

base=Path(__file__).resolve().parent
config=base/'local.json'
if not config.exists():
    raise SystemExit('Copy local.example.json to local.json and edit it first.')
opts=json.loads(config.read_text(encoding='utf-8-sig'))
cmd=[sys.executable,str(base/'events.py'),opts['repo'],'--author',opts['author'],'--watch']
if opts.get('thread'):
    cmd+=['--thread',opts['thread']]
    if opts.get('cli'):
        cmd+=['--cli',opts['cli']]
if opts.get('ci') is False:
    cmd+=['--no-ci']
try:
    sys.exit(subprocess.call(cmd,cwd=base))
except KeyboardInterrupt:
    pass
