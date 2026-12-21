"""GitHub.com only. Use Git credential manager in memory when gh is absent."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import urllib.request

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args):
        return None

def git_mode():
    return not shutil.which('gh') or os.getenv('TEAM_KIT_AUTH')=='git'

def git_request(repo,endpoint,payload=None):
    if not re.fullmatch(r'[A-Za-z0-9-]+/[A-Za-z0-9_.-]+',repo) or repo.split('/')[1] in ('.','..'):
        raise ValueError('Invalid GitHub repository')
    return _request('repos/'+repo+('/'+endpoint if endpoint else ''),payload)

def _request(path,payload=None):
    env=dict(os.environ,GIT_TERMINAL_PROMPT='0',GCM_INTERACTIVE='Never')
    # Never log or persist the credential. Refuse redirects to other endpoints.
    result=subprocess.run(['git','credential','fill'],input='protocol=https\nhost=github.com\n\n',
                          text=True,capture_output=True,timeout=30,env=env,cwd=Path(__file__).resolve().parent)
    fields=dict(line.split('=',1) for line in result.stdout.splitlines() if '=' in line)
    if result.returncode or not fields.get('password'):
        raise RuntimeError('GitHub credential unavailable')
    url='https://api.github.com/'+path
    request=urllib.request.Request(url,headers={
        'Authorization':'Bearer '+fields['password'],
        'User-Agent':'github-team-kit','Content-Type':'application/json',
        'Accept':'application/vnd.github+json'},
        data=json.dumps(payload).encode() if payload is not None else None)
    with urllib.request.build_opener(NoRedirect).open(request,timeout=30) as response:
        return json.load(response)

def api(repo, endpoint, pages=False):
    if git_mode():
        if not pages:
            return git_request(repo,endpoint)
        items=[]
        for page in range(1,1001):
            batch=git_request(repo,endpoint+('&' if '?' in endpoint else '?')+'page='+str(page))
            items.extend(batch)
            if len(batch)<100:
                return items
        raise RuntimeError('Too many pages, check query')
    cmd=['gh','api','--hostname','github.com','repos/'+repo+('/'+endpoint if endpoint else '')]
    if pages:
        cmd += ['--paginate','--slurp']
    obj=json.loads(subprocess.check_output(cmd,timeout=90,encoding='utf8'))
    return [item for page in obj for item in page] if pages else obj

def wizard_api(path,payload=None):
    if path not in ('user','user/repos') and not path.startswith('repos/'):
        raise ValueError('Unsupported endpoint')
    if git_mode():
        return _request(path,payload)
    cmd=['gh','api','--hostname','github.com',path]
    data=None
    if payload is not None:
        cmd.extend(['--method','POST','--input','-'])
        data=json.dumps(payload).encode()
    return json.loads(subprocess.check_output(cmd,input=data,timeout=60))
