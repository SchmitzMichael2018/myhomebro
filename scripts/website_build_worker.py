"""Queue and process private website drafts on a Linux staging host."""

import argparse
import fcntl
from pathlib import Path
import shutil
import sys
import tempfile
import time

from run_website_build_agent import build_workspace, prepare_workspace
from website_revision_transport import configured_transport, run_remote_revision


def serve(queue, executable, once):
    transport = configured_transport()
    with (queue / '.worker.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        # A claimed job left by a stopped worker requires a deliberate retry.
        for job in queue.glob('website-*'):
            if (job / 'running').is_file():
                (job / 'running').rename(job / 'interrupted')

        while True:
            jobs = sorted(
                queue.glob('website-*/queued'),
                key=lambda marker: marker.stat().st_mtime_ns,
            )
            for marker in jobs:
                job = marker.parent
                running = job / 'running'
                marker.rename(running)
                print(f'{job.name}: running', flush=True)
                result = build_workspace(job / "work", executable)
                state = 'failed' if result else 'ready'
                running.rename(job / state)
                print(f'{job.name}: {state}', flush=True)

            if once:
                return
            if transport:
                run_remote_revision(transport, queue, executable)
            time.sleep(5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--queue', required=True, type=Path, help='Private staging queue directory')
    commands = parser.add_subparsers(dest='command', required=True)
    submit = commands.add_parser('enqueue')
    submit.add_argument('brief', type=Path)
    submit.add_argument('baseline', type=Path)
    worker = commands.add_parser('serve')
    worker.add_argument('--once', action='store_true', help='Process the current queue and exit')
    args = parser.parse_args()
    queue = args.queue.resolve()
    try:
        queue.mkdir(parents=True, exist_ok=True, mode=0o700)
        if queue.stat().st_mode & 0o077:
            raise ValueError('The queue directory must be private (chmod 700).')
        if args.command == 'enqueue':
            if queue.is_relative_to(args.baseline.resolve()):
                raise ValueError('Choose a queue outside the baseline.')
            job = Path(tempfile.mkdtemp(prefix='website-', dir=queue))
            try:
                prepare_workspace(args.brief, args.baseline, job).rename(job / 'work')
            except (OSError, ValueError):
                shutil.rmtree(job)
                raise
            (job / 'queued').touch(exist_ok=False)
            print(job.name)
            return
        executable = shutil.which('codex')
        if not executable:
            raise ValueError('Install and authenticate the Codex CLI on the worker host.')
        serve(queue, executable, args.once)
    except BlockingIOError:
        parser.exit(1, 'Another worker already owns this queue.\n')
    except (OSError, ValueError) as exc:
        parser.exit(1, f'{exc}\n')


if __name__ == '__main__':
    sys.exit(main())
