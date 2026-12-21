import contextlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from wizard import setup,git


class Wizard(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p=Path(tmp.name)/'Проект 1'
        self.p.mkdir()
        out=contextlib.redirect_stdout(io.StringIO())
        self.output=out.__enter__()
        self.addCleanup(out.__exit__,None,None,None)

    def test_github_access_handoff(self):
        from chats import guide
        message=guide('owner/new-project',1,2)
        for part in ('https://github.com/settings/installations','ChatGPT Codex Connector',
                     'Configure','Repository access','Only select repositories',
                     'Select repositories','**owner/new-project**','Save',
                     'All repositories','организации','404','HEAD','/pull/2'):
            self.assertIn(part,message)
        self.assertLess(message.index('Repository access'),message.index('Settings → Plugins'))
        self.assertNotIn('settings/installations/',message)
        self.assertNotIn('settings/installations',guide())
        self.assertNotIn('Settings → Plugins',guide())

    def test_handoff_for_unmerged_rules_and_local_setup(self):
        from chats import guide
        pending=guide('owner/project',branch='trunk',pending_setup=True)
        self.assertNotIn('/tree/trunk/docs/team',pending)
        self.assertIn('Приложите согласованные',pending)
        self.assertIn('без записи в GitHub',guide())
        self.assertIn('/tree/main/docs/team',guide('owner/project',3,4))

    def test_new(self):
        setup(self.p,'Первый проект','local')
        sha=git(self.p,'rev-parse','HEAD')
        self.assertFalse(git(self.p,'remote'))
        self.assertFalse(git(self.p,'status','--porcelain'))
        self.assertIn('Первый проект',(self.p/'docs/team/PROJECT.md').read_text(encoding='utf8'))
        self.assertIn('Ты независимый аудитор',self.output.getvalue())
        setup(self.p,'Первый проект','local')
        self.assertEqual(git(self.p,'rev-parse','HEAD'),sha)
        self.assertIn('Already configured',self.output.getvalue())
        self.assertRaises(SystemExit,setup,self.p,'Первый проект','github','different')

    def test_existing(self):
        git(self.p,'init','-b','main')
        files={'AGENTS.md':'local policy','app.py':'print(42)',
               '.github/workflows/ci.yml':'name: original', 'docs/team/PROJECT.md':'existing scope'}
        for name,body in files.items():
            target=self.p/name
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(body.encode())
        git(self.p,'add','.')
        git(self.p,'-c','user.name=Test','-c','user.email=test@example.invalid','commit','-m','before')
        sha=git(self.p,'rev-parse','HEAD')
        setup(self.p,'Проверка','existing')
        self.assertEqual(git(self.p,'branch','--show-current'),'codex/team-setup')
        self.assertEqual(git(self.p,'rev-parse','main'),sha)
        self.assertFalse((self.p/'.github/workflows/team-check.yml').exists())
        for name,body in files.items():
            self.assertEqual((self.p/name).read_bytes(),body.encode())
        self.assertTrue((self.p/'.agents/skills/team-dev/SKILL.md').exists())
        setup(self.p,'Проверка','existing')
        self.assertFalse(git(self.p,'diff','--name-only'))

    def test_refuse_publish_existing(self):
        (self.p/'private.txt').write_text('secret')
        with patch('wizard.wizard_api') as api:
            self.assertRaises(SystemExit,setup,self.p,'Demo','github','demo')
            self.assertFalse(api.called)
        self.assertFalse((self.p/'.git').exists())

    def test_never_publish_from_parent(self):
        git(self.p,'init','-b','main')
        sub=self.p/'empty'
        sub.mkdir()
        self.assertRaises(SystemExit,setup,sub,'Demo','local')

if __name__=='__main__':
    unittest.main()
