"""Stage the compact recipe for a 40 × 20 × 15 mm simulation-only pick."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def replace_once(path, old, new):
    content = path.read_text(encoding='utf-8')
    if content.count(old) != 1:
        raise ValueError(f'Unexpected conveyor-pick revision: {path.name}')
    path.write_text(content.replace(old, new), encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--view', action='store_true', help='replay the run in MuJoCo')
    args = parser.parse_args()
    recipe = Path(os.environ['CONVEYOR_COOKBOOK_RECIPE']).resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix='conveyor-pick-40mm-') as tmp:
        staged = Path(tmp)
        for name in ('run.sh', 'main.py', 'cell.py', 'control.py', 'compact_arm.py',
                     'custom.json', 'pdutypes.json', 'replay.py'):
            shutil.copyfile(recipe / name, staged / name)
        replace_once(staged / 'cell.py', '(.012, .010, .010, .012) if compact',
                     '(.020, .010, .0075, .012) if compact')
        replace_once(staged / 'control.py', '.21 if self.compact else .18',
                     '.2075 if self.compact else .18')
        return subprocess.run(
            ['bash', str(staged / 'run.sh'), '--compact'] + (['--view'] if args.view else []),
            check=False
        ).returncode


if __name__ == '__main__':
    sys.exit(main())
