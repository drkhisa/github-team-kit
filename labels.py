"""Preview or create missing GitHub labels without altering existing ones."""
import argparse
import subprocess
from events import repository
from github_api import api, git_mode, git_request

LABELS = dict(zip('ready in-progress needs-review rework blocked approved done rework:0 rework:1 rework:2'.split(),
                  'C5DEF5 1D76DB FBCA04 E99695 B60205 0E8A16 5319E7 D4C5F9 D4C5F9 D4C5F9'.split()))
if __name__ == '__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('repo',type=repository)
    a.add_argument('--apply',action='store_true')
    args=a.parse_args()
    current={x['name'].lower() for x in api(args.repo,'labels?per_page=100',True)}
    for name,color in LABELS.items():
        if name.lower() not in current:
            print('CREATE' if args.apply else 'PREVIEW',name)
            if args.apply:
                if git_mode():
                    git_request(args.repo,'labels',dict(name=name,color=color))
                    continue
                subprocess.run(['gh','api','--hostname','github.com','--method','POST',
                                'repos/'+args.repo+'/labels','-f','name='+name,'-f','color='+color,
                                '--silent'],check=True)
