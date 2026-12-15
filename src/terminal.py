"""Relay interactive patches to the launch terminal while holding the operation lock."""
import errno
import json
import os
import pty
import re
import select
import signal
import sys
import termios
import tty

from catalog import AptBusy, DATA, LIB, INSTALLED, installed, requirements
from execution import exclusive, lookup, steps
from outcomes import outcome, snapshot


class LaunchTerminal:
    """Standard input and error share the launch terminal. Stdout carries JSON."""

    def fileno(self):
        return 0

    def recv(self, size):
        return os.read(0, size)

    def sendall(self, data):
        sys.stderr.buffer.write(data)
        sys.stderr.buffer.flush()


def run_step(args, connection, output):
    size = termios.tcgetwinsize(0) if hasattr(termios, 'tcgetwinsize') and os.isatty(0) else None
    pid, master = pty.fork()
    if pid == 0:
        try:
            if size:
                termios.tcsetwinsize(0, size)
            os.execv(args[0], args)
        except OSError as error:
            print(error, file=sys.stderr)
            os._exit(127)
    status = None
    eof_retries = 0
    try:
        while True:
            sources = [master, connection] if connection else [master]
            ready = select.select(sources, [], [], 0.5)[0]
            if not ready:
                # A background program can retain the PTY after the script exits.
                finished, state = os.waitpid(pid, os.WNOHANG)
                if finished:
                    status = state
                    break
                if not connection and eof_retries:
                    # A pending line or a password prompt can consume the first EOF.
                    # Only retry in canonical mode, never inject a key into raw input.
                    if termios.tcgetattr(master)[3] & termios.ICANON:
                        os.write(master, b'\x04')
                        eof_retries -= 1
                continue
            if master in ready:
                try:
                    data = os.read(master, 8192)
                except OSError as error:
                    if error.errno != errno.EIO:
                        raise
                    break
                if not data:
                    break
                output.extend(data)
                del output[:-16384]
                if connection:
                    try:
                        connection.sendall(data)
                    except OSError:
                        connection = None
            if connection and connection in ready:
                try:
                    data = connection.recv(4096)
                except OSError:
                    data = b''
                if data:
                    os.write(master, data)
                else:
                    connection = None
            if len(sources) == 2 and not connection:
                # Leave the lock held while the child handles terminal loss.
                eof_retries = 3
                if termios.tcgetattr(master)[3] & termios.ICANON:
                    os.write(master, b'\x04')
    finally:
        if status is None:
            _, status = os.waitpid(pid, 0)
        os.close(master)
    return os.waitstatus_to_exitcode(status)


def clean(output):
    # Keep only recognized diagnostics. Arbitrary terminal lines may echo input.
    lines = []
    for line in output.decode(errors='replace').splitlines():
        line = re.sub(r'\x1b\[[0-9;?]*[ -/]*[@-~]', '', line).strip()
        if not re.match(r'^(E:|W:|Error|Failed|Unable|dpkg:|apt-get:|wget:|curl:|pkexec|No |Another |Required |Insufficient |Package |Unsafe |Unsupported |Patch |/usr/share/coco-patcher/)', line, re.I):
            continue
        if re.search(r'password|passphrase|secret|token|key|cookie|bearer|auth|credential|@|://|/home/|=|[A-Za-z0-9_-]{32}', line, re.I):
            continue
        lines.append(''.join(c for c in line if c.isprintable())[:300])
    return '\n'.join(lines[-20:])


def worker(key):
    if not os.isatty(0) or not os.isatty(2):
        raise ValueError('Start Coco-Patcher from a terminal or the application menu.')
    with exclusive(DATA):
        with exclusive(LIB):
            patch = lookup(key, INSTALLED)
            requirements(patch)
            commands = list(steps(patch))
        before = snapshot(patch)
        output = bytearray()
        connection = LaunchTerminal()
        print(patch['name'], file=sys.stderr, flush=True)
        original = termios.tcgetattr(0)
        try:
            tty.setraw(0)
            for command in commands:
                code = run_step(command, connection, output)
                if code == os.EX_TEMPFAIL and command[0] == '/usr/bin/pkexec':
                    raise AptBusy('Another package manager is running.')
                if code:
                    return [code, clean(output)]
        finally:
            try:
                termios.tcsetattr(0, termios.TCSADRAIN, original)
            except termios.error:
                pass  # The launch terminal closed during execution.
        for package in patch.get('packages', []):
            if not installed(package):
                return [1, f'Package verification failed: {package}']
        return [0, outcome(patch, before, output)]


if __name__ == '__main__':
    if os.geteuid() == 0:
        sys.exit('Run as the desktop user.')
    os.setsid()
    signal.signal(signal.SIGHUP, signal.SIG_IGN)
    try:
        result = worker(sys.argv[1])
    except AptBusy as error:
        result = ['apt-busy', str(error)]
    except (ValueError, OSError, termios.error) as error:
        result = [1, str(error)]
    print(json.dumps(result))
