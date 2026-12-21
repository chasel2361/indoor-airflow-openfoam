"""Interleave S1-S3 with the running open-door monitor on Linux."""
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

from experiments import runs, base, variants


def pause_after_solve(pid):
    proc = Path('/proc')/str(pid)
    case = runs/'A-open-slot-45'
    fd = os.pidfd_open(pid)
    if b'/A-open-slot-45\0' not in (proc/'cmdline').read_bytes():
        raise ValueError('Expected the open-door monitor')
    print('Waiting for the 1500-step open-door checkpoint',flush=True)
    while not (case/'log.reconstruct.1500').exists():
        if not proc.exists() or (case/'failure.json').exists():
            raise RuntimeError('Open-door monitor exited before checkpoint')
        time.sleep(2)
    try:
        signal.pidfd_send_signal(fd,signal.SIGSTOP)
        # Let the independent docker client complete reconstruction.
        for _ in range(600):
            if 'End' in (case/'log.reconstruct.1500').read_text():
                break
            time.sleep(1)
        else:
            raise RuntimeError('Reconstruction timed out')
        for field in ['U','p','phi','k','epsilon','nut']:
            if not (case/'1500'/field).is_file():
                raise ValueError(f'Missing 1500/{field}')
        print('Open-door checkpoint ready',flush=True)
        subprocess.run(['bash','scripts/model/compare.sh',
                        *(f'{base.name}-{name}' for name in variants)],check=True)
    finally:
        signal.pidfd_send_signal(fd,signal.SIGCONT)
        os.close(fd)
        print('Resumed open-door monitor',flush=True)


if __name__ == '__main__':
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))
    pause_after_solve(int(sys.argv[1]))
