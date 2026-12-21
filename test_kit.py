"""Offline checks. No live repository, notifications or runner registration."""
import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from events import deliver, open_db, poll, queue
from install import install
from runner import verify
from doctor import origin_ok

class Kit(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/'test project'
        self.path.mkdir()
        subprocess.run(['git','init','-q',str(self.path)],check=True)

    def test_install(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(install(self.path),0)
            file=self.path/'AGENTS.md'
            self.assertFalse(file.exists())
            file.write_text('local')
            self.assertEqual(install(self.path,True),2)
            self.assertEqual(file.read_text(),'local')
            self.assertFalse((self.path/'.agents').exists())
            file.unlink()
            self.assertEqual(install(self.path,True),0)
            self.assertFalse((self.path/'.github/workflows').exists())
            self.assertEqual(install(self.path,True,True),0)
            self.assertEqual(install(self.path,True,True),0)
            self.assertTrue((self.path/'.github/workflows/team-check.yml').is_file())
            subprocess.run([sys.executable,str(self.path/'team_ci/check.py')],check=True)

    def test_restart(self):
        dbpath=self.path/'events.db'
        db=open_db(dbpath)
        audit=dict(id=1,user=dict(login='Alice'),body='AUDIT · rework do not forward',
                   issue_url='https://api.github.com/repos/o/r/issues/7',updated_at='2026-01-01T00:00:00Z')
        def fetch(repo,url,*args):
            if url.startswith('actions/'):
                return {'workflow_runs':[dict(id=9,run_attempt=1,conclusion='success')]}
            return [audit,audit,dict(audit,id=2,user=dict(login='bob')),dict(audit,id=3,body='DEV ·')]
        poll(db,'o/r','alice',True,fetch=fetch)
        with self.assertRaises(TimeoutError):
            deliver(db,lambda link: (_ for _ in ()).throw(TimeoutError()))
        db.close()
        db=open_db(dbpath)
        poll(db,'o/r','alice',True,fetch=fetch)
        out=[]
        deliver(db,out.append)
        deliver(db,out.append)
        self.assertEqual(out,['https://github.com/o/r/issues/7#issuecomment-1'])
        self.assertEqual(db.execute('select count(*) from inbox').fetchone()[0],2)
        audit['updated_at']='2026-01-01T00:01:00Z'
        poll(db,'o/r','alice',True,fetch=fetch)
        deliver(db,out.append)
        self.assertEqual(len(out),2)
        db.close()

    def test_no_send(self):
        db=open_db(':memory:')
        audit=dict(id=7,user=dict(login='A'),body='AUDIT ·',issue_url='/issues/5',updated_at='T')
        poll(db,'o/r','a',False,False,fetch=lambda *args:[audit])
        deliver(db,self.fail)
        db.close()

    def test_origin(self):
        self.assertTrue(origin_ok('git@github.com:org/project.git','ORG/project'))
        self.assertTrue(origin_ok('https://github.com/org/project','org/project'))
        self.assertFalse(origin_ok('https://github.com.invalid/org/project','org/project'))
        self.assertFalse(origin_ok('https://github.com/org/other','org/project'))

    def test_pagination(self):
        from github_api import api
        with patch('github_api.git_mode',return_value=True), patch('github_api.git_request') as read:
            read.side_effect=[list(range(100)),[100]]
            self.assertEqual(api('o/r','labels?per_page=100',True),list(range(101)))
            self.assertIn('&page=2',read.call_args.args[1])

    def test_cli(self):
        with patch('events.subprocess.run') as run:
            run.return_value.returncode=0
            run.return_value.stderr=b''
            queue('codex.exe','id','https://github.com/o/r/issues/1')
            self.assertEqual(run.call_args.args[0][:5],['codex.exe','queue','--thread','id','--message'])
            run.return_value.returncode=1
            self.assertRaises(RuntimeError,queue,'codex.exe','id','link')

    def test_runner(self):
        (self.path/'.runner').write_text(json.dumps(dict(gitHubUrl='https://github.com/o/r')))
        (self.path/'run.cmd').touch()
        self.assertEqual(verify(self.path,'O/R'),self.path.resolve())
        self.assertRaises(ValueError,verify,self.path,'o/other')
        (self.path/'.service').touch()
        self.assertRaises(ValueError,verify,self.path,'o/r')

if __name__=='__main__':
    unittest.main()
