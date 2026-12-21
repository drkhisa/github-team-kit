"""Read-only setup checks for the operator's computer."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
from events import repository
from github_api import api, git_mode

def run(*args):
    try:
        result=subprocess.run(args,stdin=subprocess.DEVNULL,capture_output=True,
                              timeout=25,encoding='utf-8',errors='replace')
        return result.stdout.strip() if not result.returncode else ''
    except (OSError,subprocess.TimeoutExpired):
        return ''

def origin_ok(url,repo):
    url=url.rstrip('/').lower().removesuffix('.git')
    return any(url==prefix+repo.lower() for prefix in (
        'https://github.com/','git@github.com:','ssh://git@github.com/'))

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('repo',type=repository)
    a.add_argument('project',type=Path)
    a.add_argument('--cli',default=os.getenv('CODEX_APP_RUNTIME_CLI_PATH') or shutil.which('codex'))
    x=a.parse_args()
    failures=[]
    def check(key,ok,optional=False):
        print('OK  ' if ok else 'SKIP' if optional else 'FAIL',key)
        if not ok and not optional:
            failures.append(key)
    check('Python 3.11+',sys.version_info>=(3,11))
    check('Git',run('git','--version'))
    check('Git origin matches GitHub.com/'+x.repo,
          origin_ok(run('git','-C',str(x.project),'remote','get-url','origin'),x.repo))
    if git_mode():
        print('INFO Git credential manager mode')
    else:
        check('GitHub CLI with --slurp','--slurp' in run('gh','api','--help'))
    try:
        actual=api(x.repo,'').get('full_name','')
    except Exception:
        actual=''
    check('GitHub API read access',actual.lower()==x.repo.lower())
    check('Team rules installed',all((x.project/f).is_file() for f in
          ['AGENTS.md','docs/team/PROJECT.md','docs/team/WORKFLOW.md','docs/team/AUDITOR.md',
           'docs/team/FORMS.md','docs/team/START.md']+
          ['.agents/skills/'+k+'/SKILL.md' for k in ('team-lead','team-dev','team-audit')]))
    check('Team workflow files',all((x.project/f).is_file() for f in
          ['team_ci/check.py','.github/workflows/team-check.yml']),True)
    cli=x.cli
    helptext=run(cli,'queue','--help') if cli and Path(cli).suffix.lower() not in ('.cmd','.bat','.ps1') else ''
    check('Codex queue (optional)',all(k in helptext for k in ('--thread','--message')),True)
    return int(bool(failures))

if __name__=='__main__':
    sys.exit(main())
