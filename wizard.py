"""Two-answer setup for an empty directory or a clean existing checkout."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

from chats import guide
from events import open_db, poll
from github_api import api, wizard_api
from install import SOURCE, install
from labels import LABELS

KIT = SOURCE.parent
BRANCH = 'codex/team-exercise'


def stop(message):
    raise SystemExit(message)


def git(path, *args, optional=False):
    r = subprocess.run(['git','-C',str(path),*args], capture_output=True, encoding='utf8',
                       errors='replace', env=dict(os.environ, GIT_TERMINAL_PROMPT='0'))
    if r.returncode and not optional:
        stop('Git failed: '+args[0]+' (check permissions, branch and remote)')
    return r.stdout.strip() if not r.returncode else ''


def save(path, data):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf8')
    tmp.replace(path)


def scaffold(path, state):
    new = state['mode'] != 'existing'
    repo = state.get('repo')
    project = state['project']
    ci = new
    # Existing owner rules always take precedence. Supply a separate integration note.
    skip = set()
    if not new:
        for folder in (path/'docs',path/'docs/team',path/'.agents',path/'.github'):
            if folder.is_symlink() or getattr(folder,'is_junction',lambda:False)():
                stop('Resolve linked project folders first')
        for f in SOURCE.rglob('*'):
            if f.is_file() and (path/f.relative_to(SOURCE)).exists():
                skip.add(f.relative_to(SOURCE).as_posix())
        if (path/'.github').exists():
            skip.update(f.relative_to(SOURCE).as_posix() for f in (SOURCE/'.github').rglob('*') if f.is_file())
    if install(path, True, ci, skip):
        stop('Resolve template conflicts first')
    docs = path/'docs/team'
    project_file = docs/'PROJECT.md'
    if 'docs/team/PROJECT.md' not in skip:
        text = project_file.read_text(encoding='utf8')
        text = text.replace('Заполните вместе с владельцем перед первой задачей.', 'Уточните незаполненные поля до начала разработки.')
        values = [f"{repo or 'локально'}, {state['base']}",project+' • остановка после настройки',
                  'владелец '+state.get('owner','текущего проекта')+', подтверждение в чате координатора',
                  'Codex 00, Codex 01, отдельный ChatGPT',
                  'только настройка и учебная проверка' if state['mode']=='github' else 'только локальная настройка',
                  'владелец сверяет исходный чат аудитора', 'одна задача за раз',
                  'python team_ci/check.py' if ci else 'git diff --check',
                  'Team check и независимый аудит учебной задачи' if ci else 'сохранить действующие проверки, уточнить перед работой',
                  'без секретов и персональных данных', 'только по решению владельца']
        it = iter(values)
        lines = [line+' '+next(it) if line.startswith('- ') and line.endswith('—') else line for line in text.splitlines()]
        project_file.write_text('\n'.join(lines)+'\n',encoding='utf8')
    if not (docs/'CONNECT.md').exists():
        with (docs/'CONNECT.md').open('x',encoding='utf8') as out:
            out.write(guide(repo,branch=state['base'],pending_setup=not new))
    if skip:
        print('PRESERVED (compare before integration):', *sorted(skip))
    if ci:
        subprocess.run([sys.executable,'-B','team_ci/check.py'],cwd=path,check=True)
    git(path,'diff','--check')


def commit(path,state,message,files):
    identity = state.get('email','team-kit@users.noreply.github.com')
    git(path,'add','--',*files)
    git(path,'diff','--cached','--check')
    git(path,'-c','user.name='+state.get('owner','Team Kit'),'-c','user.email='+identity,
        'commit','-m',message,'--',*files)
    return git(path,'rev-parse','HEAD')


def exercise(path, state, journal):
    repo = state['repo']
    url = 'https://github.com/'+repo
    def mark(**fields):
        state.update(fields)
        save(journal,state)
    def post(route, payload):
        return wizard_api('repos/'+repo+'/'+route,payload)
    if 'id' not in state:
        # Never adopt an existing name on a retry.
        created = wizard_api('user/repos',{'name':state['name'],'private':True,'auto_init':False,
                                          'has_wiki':False,'has_issues':True})
        if created['full_name'].lower()!=repo.lower() or not created['private']:
            stop('Unexpected GitHub repository')
        mark(id=created['id'])
    remote = api(repo,'')
    if remote['id']!=state['id'] or not remote['private']:
        stop('Repository ID or visibility changed')
    origin = url+'.git'
    if 'origin' not in git(path,'remote').splitlines():
        git(path,'remote','add','origin',origin)
    if git(path,'remote','get-url','--push','--all','origin')!=origin or git(path,'remote','get-url','origin')!=origin:
        stop('Unexpected remote')
    if not state.get('main_pushed'):
        git(path,'push','-u','origin','main:main')
        mark(main_pushed=True)
    if not state.get('labels'):
        current = {x['name'].lower() for x in api(repo,'labels?per_page=100',True)}
        for name,color in LABELS.items():
            if name not in current:
                post('labels',dict(name=name,color=color))
        mark(labels=True)
    if 'issue' not in state:
        title = 'Учебная задача • проверить запуск Team Kit'
        issues = api(repo,'issues?state=all&per_page=100',True)
        item = next((i for i in issues if i['title']==title and 'pull_request' not in i),None)
        if not item:
            item = post('issues',dict(title=title,labels=['needs-review','rework:0'],
                body='M1. Добавить в docs/team/EXERCISE.md команду проверки комплекта.\n\nM2. Указать, что она не тестирует продукт. Проверить Team check. Без слияния.'))
        mark(issue=int(item['number']))
    if 'head' not in state:
        git(path,'switch','-c',BRANCH)
        file = 'docs/team/EXERCISE.md'
        with (path/file).open('x',encoding='utf8') as f:
            f.write('# Пробная проверка\n\nИз корня выполните `python team_ci/check.py` (на Mac `python3 team_ci/check.py`). Проверяются файлы комплекта. Тесты продукта запускаются отдельно.\n')
        mark(head=commit(path,state,'Document the setup check',[file]))
    if 'pr' not in state:
        git(path,'push','-u','origin',BRANCH+':'+BRANCH)
        items = api(repo,'pulls?state=all&head='+state['owner']+':'+BRANCH)
        pr = items[0] if items else post('pulls',dict(title='Проверить подключение Team Kit',
             head=BRANCH,base='main',body='Refs #'+str(state['issue'])+'\n\nУчебный PR без слияния. Проверить M1, M2 и CI.'))
        if pr['head']['sha']!=state['head'] or pr['state']!='open':
            stop('Exercise PR changed')
        mark(pr=int(pr['number']))
    n = state['pr']
    if not state.get('signal'):
        route = f'issues/{n}'
        pr = api(repo,f'pulls/{n}')
        if pr['head']['sha']!=state['head'] or pr['state']!='open':
            stop('Exercise PR changed')
        post(route+'/labels',{'labels':['needs-review','rework:0']})
        def comment(number,body):
            endpoint = f'issues/{number}/comments'
            for c in api(repo,endpoint+'?per_page=100',True):
                if c['body']==body and c['user']['login']==state['owner']:
                    return c
            return post(endpoint,dict(body=body))
        result = comment(n,'DEV · Учебная передача. HEAD '+state['head']+
                         '. Локальная проверка файлов пройдена. Проверьте M1, M2 и статус Actions.')
        comment(state['issue'],'Передача в PR '+result['html_url'])
        signal = comment(n,'AUDIT · TEST · Проверка доставки. Без решения о приёмке.')
        mark(signal=signal['id'])
    if git(path,'branch','--show-current')==BRANCH:
        git(path,'switch','main')
    if git(path,'rev-parse','main')!=state['main']:
        stop('Base changed, review manually')
    report=guide(repo,state['issue'],n)
    (journal.parent/'CHATS.md').write_text(report,encoding='utf8')
    print(report,flush=True)
    db=open_db(journal.parent/'exercise.sqlite')
    try:
        for attempt in range(4):
            poll(db,repo,state['owner'],False,runs=False,now=int(time.time()))
            if db.execute('select count(*) from inbox where id like ?',('comment-'+str(state['signal'])+'-%',)).fetchone()[0]:
                break
            time.sleep(2)
        else:
            stop('Signal not seen. Check clock and GitHub access.')
        print('PASS: test comment reached local inbox')
    finally:
        db.close()
    for _ in range(20):
        runs=api(repo,'actions/runs?event=pull_request&head_sha='+state['head'])['workflow_runs']
        run=next((x for x in runs if x['name']=='Team check'),None)
        if run and run['status']=='completed':
            print('CI:',run['conclusion'],run['html_url'])
            if run['conclusion']!='success':
                stop('Review CI before continuing')
            mark(verified=run['html_url'])
            return
        time.sleep(5)
    stop('CI pending. Re-run the same command to check again.')

def setup(path,project,mode,name=None):
    if not project.strip() or len(project)>180 or not project.isprintable():
        stop('Use a short single-line project description')
    path=Path(path).resolve()
    if path==KIT or KIT in path.parents or path in KIT.parents:
        stop('Select another folder')
    path.mkdir(parents=True,exist_ok=True)
    top=git(path,'rev-parse','--show-toplevel',optional=True)
    if top and Path(top).resolve()!=path:
        stop('Nested checkout: select its root')
    if mode=='github' and (not name or not re.fullmatch('[A-Za-z0-9][A-Za-z0-9_-]{0,79}',name)):
        stop('Supply --name with a new repository name')
    state=dict(mode=mode,project=project,name=name,base='main')
    if not top:
        if mode=='existing' or any(path.iterdir()):
            stop('Use an empty folder or a clean committed Git project')
        git(path,'init','-b','main')
    journal=Path(git(path,'rev-parse','--absolute-git-dir'))/'team-kit-setup.json'
    if journal.is_file():
        old=json.loads(journal.read_text(encoding='utf8'))
        if any(old.get(k)!=state[k] for k in ('mode','project','name')):
            stop('Setup already exists with different parameters')
        state=old
        if not (path/'docs/team/CONNECT.md').is_file():
            stop('Return to the original setup branch before resuming')
        if state.get('verified') or mode!='github':
            print('Already configured. No changes.')
            print(guide(state.get('repo'),state.get('issue'),state.get('pr'),state['base'],pending_setup=mode=='existing'))
            return
        if git(path,'status','--porcelain') or git(path,'rev-parse','main')!=state['main']:
            stop('Local checkout changed. Review before continuing.')
        if state.get('head') and git(path,'rev-parse',BRANCH)!=state['head']:
            stop('Exercise branch changed')
    else:
        if mode=='existing':
            if not git(path,'rev-parse','--verify','HEAD',optional=True) or git(path,'status','--porcelain'):
                stop('Select a clean checkout with a commit')
            state['base']=git(path,'branch','--show-current')
            if not state['base']:
                stop('Select an existing base branch')
            origin=git(path,'remote','get-url','origin',optional=True).removesuffix('.git')
            match=re.fullmatch(r'(?:https://github[.]com/|git@github[.]com:)([A-Za-z0-9-]+/[A-Za-z0-9_.-]+)',origin)
            if match:
                state['repo']=match.group(1)
            git(path,'switch','-c','codex/team-setup')
        else:
            if any(x.name!='.git' for x in path.iterdir()) or git(path,'remote') or git(path,'show-ref',optional=True) or git(path,'ls-files'):
                stop('New project requires an empty checkout without history or remotes')
            git(path,'symbolic-ref','HEAD','refs/heads/main')
        if mode=='github':
            user=wizard_api('user')
            login=user['login']
            state.update(owner=login,repo=login+'/'+name,email=f"{user['id']}+{login}@users.noreply.github.com")
            print('New private repository:',state['repo'],flush=True)
        scaffold(path,state)
        if mode!='existing':
            files=[f.relative_to(SOURCE).as_posix() for f in SOURCE.rglob('*')
                   if f.is_file() and '__pycache__' not in f.parts]+['docs/team/CONNECT.md']
            state['main']=commit(path,state,'Set up team workflow',files)
        save(journal,state)
    if mode=='github':
        print('Local handoff:',journal.parent/'CHATS.md')
        exercise(path,state,journal)
    else:
        print(guide(state.get('repo'),branch=state['base'],pending_setup=mode=='existing'))


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('path',type=Path)
    a.add_argument('--project',required=True,help='Short description without confidential information')
    a.add_argument('--mode',choices=['local','github','existing'],default='local')
    a.add_argument('--name',help='New private repository name, only for github mode')
    options=a.parse_args()
    try:
        setup(**vars(options))
    except Exception as exc:
        print('Setup interrupted:',type(exc).__name__,getattr(exc,'code',''),file=sys.stderr)
        print('Review access and existing state. Do not repeat outside the original folder.',file=sys.stderr)
        raise SystemExit(1)
