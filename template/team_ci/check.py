"""Smoke test for the collaboration kit only. No product tests."""
from pathlib import Path
root=Path(__file__).resolve().parents[1]
files=['AGENTS.md']+['docs/team/'+n+'.md' for n in ('PROJECT','WORKFLOW','AUDITOR','FORMS')]
for name in ('team-lead','team-dev','team-audit'):
    files.append('.agents/skills/'+name+'/SKILL.md')
for name in files:
    content=(root/name).read_text(encoding='utf8')
    if not content.strip() or '\ufffd' in content:
        raise SystemExit('Invalid: '+name)
print('Team files readable. Product tests are separate.')
