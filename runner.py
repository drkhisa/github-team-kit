"""Run a configured, non-service Windows Actions runner on its dedicated host."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from events import repository

def verify(folder,repo):
    folder=Path(folder).resolve(strict=True)
    if (folder/'.service').exists():
        raise ValueError('Service installation detected. Use the Windows service instead.')
    cfg=json.loads((folder/'.runner').read_text(encoding='utf-8-sig'))
    if {k.lower():v for k,v in cfg.items()}.get('githuburl','').rstrip('/').casefold() != ('https://github.com/'+repo).casefold():
        raise ValueError('Runner repository mismatch or unsupported configuration.')
    cmd=folder/'run.cmd'
    if not cmd.is_file() or cmd.is_symlink():
        raise ValueError('Missing or linked run.cmd')
    return folder

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('repo',type=repository)
    a.add_argument('folder')
    a.add_argument('--start',action='store_true')
    args=a.parse_args()
    path=verify(args.folder,args.repo)
    print('Runner config matches',args.repo,flush=True)
    if args.start:
        if os.name!='nt':
            a.error('Windows runner only')
        if any(os.getenv(k) for k in ('GH_TOKEN','GITHUB_TOKEN','OPENAI_API_KEY','CODEX_API_KEY')):
            a.error('Use a dedicated account without personal tokens')
        sys.exit(subprocess.call([str(Path(os.environ['SystemRoot'])/'System32/cmd.exe'),
                                  '/d','/c',r'.\run.cmd'],cwd=path))
