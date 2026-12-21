"""Install into a local Git checkout, never push or overwrite existing files."""
import argparse
from pathlib import Path
import subprocess
import sys

SOURCE = Path(__file__).resolve().parent / 'template'

def install(dest, apply=False, ci=False, skip=()):
    dest = Path(dest).resolve(strict=True)
    top = subprocess.check_output(['git', '-C', str(dest), 'rev-parse', '--show-toplevel'],
                                  encoding='utf8').strip()
    if Path(top).resolve() != dest or dest in SOURCE.parents or SOURCE in dest.parents or dest == SOURCE:
        raise SystemExit('Select the root of a separate Git checkout.')
    plan = []
    for src in sorted(SOURCE.rglob('*')):
        if not src.is_file():
            continue
        rel = src.relative_to(SOURCE)
        if '__pycache__' in rel.parts or (not ci and ('.github/workflows' in rel.as_posix() or rel.parts[0]=='team_ci')):
            continue
        if rel.as_posix() in skip:
            continue
        target = dest / rel
        for entry in (target, *target.parents):
            if entry == dest:
                break
            if entry.is_symlink() or getattr(entry, 'is_junction', lambda: False)():
                raise SystemExit('Linked path: ' + str(entry))
            if entry != target and entry.exists() and not entry.is_dir():
                raise SystemExit('Invalid directory: ' + str(entry))
        if target.exists():
            if not target.is_file() or target.read_bytes().replace(b'\r\n',b'\n') != src.read_bytes().replace(b'\r\n',b'\n'):
                print('CONFLICT',rel)
                plan.append((None, target))
            continue
        print('ADD',rel)
        plan.append((src,target))
    if any(src is None for src,_ in plan):
        print('No files written. Merge manually from template/.')
        return 2
    if apply:
        for src,target in plan:
            target.parent.mkdir(parents=True,exist_ok=True)
            with target.open('xb') as f:
                f.write(src.read_bytes())
    print('Installed' if apply else 'Preview',len(plan))
    return 0

if __name__ == '__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('dest')
    a.add_argument('--apply',action='store_true')
    a.add_argument('--ci',action='store_true')
    sys.exit(install(**vars(a.parse_args())))
