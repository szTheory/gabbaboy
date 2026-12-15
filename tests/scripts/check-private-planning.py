#!/usr/bin/env python3
"""Run the live planning checks from an initialized private checkout."""

import argparse
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / 'tests' / 'scripts'


def check(script, *args):
    subprocess.run([sys.executable, '-I', str(SCRIPTS / script), *map(str, args)],
                   cwd=ROOT, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT,
                        help='product checkout containing the private planning submodule')
    args = parser.parse_args()
    root = args.root.resolve()
    planning = root / '.planning'
    gitlink = subprocess.check_output(['git', '-C', root, 'ls-files', '--stage', '--', '.planning'],
                                    text=True)
    metadata, _, path = gitlink.rstrip('\n').partition('\t')
    if not metadata.startswith('160000 ') or not metadata.endswith(' 0') or path != '.planning':
        raise SystemExit('The checkout does not track a planning submodule.')
    top = subprocess.run(['git', '-C', planning, 'rev-parse', '--show-toplevel'],
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    if top.returncode or Path(top.stdout.strip()).resolve() != planning:
        raise SystemExit('Initialize the private planning submodule before running this check.')

    phases = planning / 'phases'
    archive = planning / 'milestones' / 'v0.2-phases'
    hygiene = 'verify-planning-hygiene.py'
    check(hygiene, '--check', 'plan-cap', '--roadmap', planning / 'ROADMAP.md', '--phases-dir', phases)
    check(hygiene, '--check', 'state-size', '--state', planning / 'STATE.md')
    check(hygiene, '--check', 'lessons-ids', '--lessons', planning / 'context' / 'LESSONS.md')
    check('verify-summary-coverage.py', '--phases-dir', phases, '--since', '16')
    check('verify-summary-coverage.py', '--phases-dir', archive, '--since', '9', '--min-files', '143')
    check('verify-uat-closure.py', archive / 'GB-15-cgb-acceptance-support-ledger-and-v0-2-0-release', '--self-test')
    for directory in sorted({record.parent for record in phases.glob('*/*-UAT.md')}):
        check('verify-uat-closure.py', directory)


if __name__ == '__main__':
    try:
        main()
    except subprocess.CalledProcessError as error:
        sys.exit(error.returncode)
