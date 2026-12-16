#!/usr/bin/env python3
"""Check historical planning records from a specific public Git commit."""

import argparse
import io
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tarfile
import tempfile


ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / 'tests' / 'scripts'
V02_PHASES = '.planning/milestones/v0.2-phases'
UAT_PHASE = V02_PHASES + '/GB-15-cgb-acceptance-support-ledger-and-v0-2-0-release'
CLOSEOUT_PHASE = V02_PHASES + '/GB-15.1-release-hardening-and-milestone-debt-closure'
V03_DISPOSITIONS = '.planning/milestones/v0.3-phases/GB-16-tune-up-and-v0-2-debt-closure/16-DISPOSITIONS.json'
HYGIENE_CHECKS = {
    'state-size': ('--state', '.planning/STATE.md'),
    'lessons-ids': ('--lessons', '.planning/context/LESSONS.md'),
}
SUMMARY_ROOTS = {
    'archived-summary': V02_PHASES,
    'preserved-summary': '.planning/phases',
    'summary-controls': V02_PHASES,
}
ARCHIVED_TESTS = {
    'diagnostic-admission-assessment': ('verify-diagnostic-admission.py', '--check-closeout',
                                        '--closeout-kind', 'acid2', '--require-approved', '--require-recorded-acid2'),
    'diagnostic-contract': ('verify-diagnostic-evidence.py', '--check'),
    'diagnostic-controls': ('verify-diagnostic-evidence.py', '--self-test-controls'),
    'ppu-qualification-contract': ('verify-ppu-qualification.py', '--check-contract'),
    'ppu-qualification-controls': ('verify-ppu-qualification.py', '--self-test'),
    'ppu-driver-controls': ('run-ppu-qualification.py', '--self-test'),
}


def git(*arguments):
    return subprocess.check_output(['git', *arguments], cwd=ROOT, timeout=30)


def summaries(revision, folder):
    records = git('ls-tree', '-r', '-z', '--name-only', revision, '--', folder).decode().split('\0')
    return [path for path in records if path.endswith('-SUMMARY.md')]


def write_records(revision, paths, destination):
    if not paths:
        raise ValueError('No published planning records matched the requested check.')
    expected = set(paths)
    raw = git('archive', '--format=tar', revision, '--', *paths)
    with tarfile.open(fileobj=io.BytesIO(raw)) as archive:
        for record in archive:
            if record.isdir():
                continue
            if record.name not in expected or not record.isfile():
                raise ValueError('The published planning archive contained an unexpected record.')
            target = destination.joinpath(*PurePosixPath(record.name).parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.extractfile(record) as source:
                target.write_bytes(source.read())
            expected.remove(record.name)
    if expected:
        raise ValueError('The published planning archive omitted a requested record.')


def closeout_inputs(revision):
    dispositions = CLOSEOUT_PHASE + '/15.1-DISPOSITIONS.json'
    document = json.loads(git('show', f'{revision}:{dispositions}'))
    pins = document['evidence_pins']
    if any(PurePosixPath(name).name != name or name in {'.', '..'} or '\\' in name for name in pins):
        raise ValueError('The archived dispositions contain an invalid evidence filename.')
    return [dispositions, CLOSEOUT_PHASE + '/15.1-DISPOSITIONS.md', CLOSEOUT_PHASE + '/15.1-SCOPE.json',
            UAT_PHASE + '/15-delivery-receipt.json', *(f'{CLOSEOUT_PHASE}/{name}' for name in pins)]


def run_archived_test(revision, check, destination):
    # Some historical verifiers compare committed inputs with a working copy.
    # Give them the public source they measured, with only local Git objects.
    subprocess.run(['git', 'clone', '--quiet', '--shared', '--no-checkout', str(ROOT), destination],
                   check=True, timeout=30)
    subprocess.run(['git', '-c', 'core.autocrlf=false', '-C', destination, 'checkout', '--quiet', '--detach',
                    '--no-recurse-submodules', revision], check=True, timeout=30)
    script, *arguments = ARCHIVED_TESTS[check]
    command = [sys.executable, '-I', destination / 'tests' / 'scripts' / script, *arguments]
    if check.startswith('diagnostic-'):
        command.extend(['--repo-root', destination, '--source-revision', revision])
    if check == 'ppu-qualification-contract':
        command.extend(['--rev', revision])
    if check == 'diagnostic-contract':
        build = destination / 'build'
        subprocess.run(['cmake', '-S', destination, '-B', build, '-G', 'Ninja', '-DBUILD_TESTING=ON'],
                       check=True, timeout=45, stdout=subprocess.DEVNULL)
        command.extend(['--build-dir', build])
    return subprocess.run(command, cwd=destination).returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rev', required=True)
    parser.add_argument('check', choices=[*HYGIENE_CHECKS, *SUMMARY_ROOTS, *ARCHIVED_TESTS, 'uat-controls', 'uat-optimize',
                                          'closeout-controls', 'v03-dispositions-scope'])
    args = parser.parse_args()
    if not re.fullmatch(r'[0-9a-f]{40}', args.rev):
        parser.error('--rev must name a full Git commit')
    if git('cat-file', '-t', args.rev) != b'commit\n':
        raise ValueError('The published planning revision does not identify a Git commit.')

    with tempfile.TemporaryDirectory(prefix='gabbaboy-published-planning-') as temporary:
        destination = Path(temporary)
        if args.check in ARCHIVED_TESTS:
            return run_archived_test(args.rev, args.check, destination)
        python = [sys.executable, '-I']
        if args.check in HYGIENE_CHECKS:
            flag, path = HYGIENE_CHECKS[args.check]
            write_records(args.rev, [path], destination)
            command = ['verify-planning-hygiene.py', '--check', args.check, flag, destination / path]
        elif args.check in SUMMARY_ROOTS:
            folder = SUMMARY_ROOTS[args.check]
            write_records(args.rev, summaries(args.rev, folder), destination)
            command = ['verify-summary-coverage.py', '--phases-dir', destination / folder]
            if args.check == 'summary-controls':
                command.append('--self-test')
            elif args.check == 'archived-summary':
                command.extend(['--since', '9', '--min-files', '143'])
            else:
                command.extend(['--since', '16'])
        elif args.check.startswith('uat-'):
            write_records(args.rev, [*summaries(args.rev, UAT_PHASE), UAT_PHASE + '/15-UAT.md'], destination)
            command = ['verify-uat-closure.py', destination / UAT_PHASE]
            if args.check == 'uat-controls':
                command.append('--self-test')
            else:
                python.append('-O')
        elif args.check == 'closeout-controls':
            write_records(args.rev, closeout_inputs(args.rev), destination)
            command = ['verify-closeout-dispositions.py', '--self-test', '--root', destination]
        else:
            write_records(args.rev, [V03_DISPOSITIONS], destination)
            command = ['verify-closeout-dispositions.py', '--check', '--dispositions',
                       destination / V03_DISPOSITIONS]
        return subprocess.run([*python, SCRIPTS / command[0], *command[1:]], cwd=ROOT).returncode


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, OSError, KeyError, TypeError, tarfile.TarError, subprocess.SubprocessError) as error:
        sys.exit(f'Published planning evidence unavailable: {error}')
