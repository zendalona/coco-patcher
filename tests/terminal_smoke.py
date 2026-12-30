"""Simulate a launch terminal and run a harmless interactive Bash fixture."""
import json
import os
from pathlib import Path
import pty
import select
import subprocess
import sys
import tempfile
import termios
from unittest.mock import patch

from terminal import worker


def fixture(directory):
    os.setsid()
    demo = dict(id='demo', name='Coco-Patcher terminal test', script='demo.sh',
                folder=Path(directory), privilege='user', interactive=True)
    with patch('terminal.lookup', return_value=demo):
        print(json.dumps(worker('demo')))


def smoke(disconnect=False):
    with tempfile.TemporaryDirectory() as folder:
        (Path(folder)/'demo.sh').write_text(
            'test -t 0 && test -t 1 || exit 2\necho Ready\nread -n 1 key\n'
            'test "$key" = y || exit 3\necho\necho "Error: fixture"\nexit 23\n')
        master, slave = pty.openpty()
        original = termios.tcgetattr(slave)
        try:
            with subprocess.Popen([sys.executable, __file__, folder], stdin=slave,
                                  stderr=slave, stdout=subprocess.PIPE) as process:
                try:
                    output = b''
                    while b'Ready' not in output:
                        assert select.select([master], [], [], 3)[0], output
                        output += os.read(master, 4096)
                    if disconnect:
                        os.close(master)
                        master = None
                        result, _ = process.communicate(timeout=5)
                        assert json.loads(result) == [125, 'The terminal disconnected.'], result
                        print('Launch terminal disconnection during an input prompt passed.')
                        return
                    os.write(master, b'y')
                    result, _ = process.communicate(timeout=5)
                    assert json.loads(result) == [23, 'Error: fixture'], result
                    assert termios.tcgetattr(slave) == original
                finally:
                    if process.poll() is None:
                        process.terminate()
        finally:
            if master is not None:
                os.close(master)
            os.close(slave)
        print('Launch terminal input, output, exit code and terminal restoration passed.')


if __name__ == '__main__':
    if len(sys.argv) > 1:
        fixture(sys.argv[1])
    else:
        smoke()
        smoke(disconnect=True)
