"""Admission checks and dispatch. Only the installed helper calls execute_root."""
import fcntl
import os
import subprocess
import sys
from contextlib import contextmanager

from catalog import (AptBusy, DATA, LIB, ID, INSTALLED, discover, installed, requirements,
                     package_version, system_version)

UPDATE = dict(id='self-update', name='Coco-Patcher', privilege='root',
              operation='update', network='required', requires_restart=False,
              disk_mb=64, commands=['apt-get', 'apt-cache', 'dpkg'], apt=True)


@contextmanager
def exclusive(directory):
    # Package-owned directories are shared across sessions and cannot be unlinked
    # by the desktop user. Closing the last descriptor releases the kernel lock.
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError('Another Coco-Patcher operation is running.') from None
        yield fd
    finally:
        os.close(fd)


def lookup(key, trusted):
    if ID.fullmatch(key) and system_version()[0]:
        if key == UPDATE['id']:
            return UPDATE
        p = discover(trusted=trusted).get(key)
        if p:
            return p
    raise ValueError('Patch missing, unsafe or incompatible with this operating system.')


def candidate():
    current = package_version()
    if current == 'development':
        return False
    reply = subprocess.check_output(['apt-cache', 'policy', 'coco-patcher'],
                                    env=dict(os.environ, LC_ALL='C'), text=True, timeout=15)
    for line in reply.splitlines():
        if line.strip().startswith('Candidate:'):
            version = line.split()[-1]
            return version != '(none)' and subprocess.call(
                ['dpkg', '--compare-versions', version, 'gt', current]) == 0
    return False


def run_update_apt(args, guard):
    # APT may lose the race after the preflight lock check. Other APT errors
    # also return 100, so only retry explicit lock contention diagnostics.
    result = subprocess.run(args, pass_fds=(guard,), stdin=subprocess.DEVNULL,
                            stderr=subprocess.PIPE, text=True, errors='replace',
                            env=dict(os.environ, LC_ALL='C'))
    if result.stderr:
        print(result.stderr, file=sys.stderr, end='')
    if result.returncode and any(
            'Could not get lock ' in line or 'is another process using it?' in line
            for line in result.stderr.splitlines() if line.startswith('E:')):
        raise AptBusy('Another package manager is running.')
    return result.returncode


def execute_root(key):
    if os.geteuid() or not INSTALLED:
        raise ValueError('Use the installed administrative helper.')
    with exclusive(LIB) as guard:
        p = lookup(key, True)
        if p['privilege'] not in ('mixed', 'root'):
            raise ValueError('This patch cannot run as administrator.')
        requirements(p)
        if p is UPDATE:
            print('Checking for Coco-Patcher updates…', flush=True)
            refresh = run_update_apt(
                ['apt-get', '-o', 'Acquire::Retries=1', '-o', 'Acquire::http::Timeout=15',
                 '-o', 'Acquire::https::Timeout=15', '-o', 'APT::Update::Error-Mode=any', 'update'],
                guard)
            if refresh:
                return refresh
            if not candidate():
                print('Coco-Patcher is up to date.')
                return 0
            before = package_version()
            code = run_update_apt(['apt-get', 'install', '--only-upgrade', '-y', 'coco-patcher'], guard)
        else:
            args = ['/bin/bash', '-e', str(p['folder'] / p['script'])]
            code = subprocess.call(args, pass_fds=(guard,),
                                   stdin=None if p.get('interactive') else subprocess.DEVNULL)
        if code:
            return code
        if p is UPDATE and (not installed('coco-patcher') or package_version() == before):
            raise ValueError('Coco-Patcher did not update.')
        for pkg in p.get('packages', []):
            if not installed(pkg):
                raise ValueError(f'Package verification failed: {pkg}')
    return 0


def steps(p):
    if p['privilege'] != 'user':
        if not INSTALLED:
            raise ValueError('Install the Debian package before applying administrative patches.')
        yield ['/usr/bin/pkexec', '--disable-internal-agent', str(LIB / 'privileged-helper'), p['id']]
    if p['privilege'] != 'root':
        yield ['/bin/bash', '-e', str(p['folder'] / p.get('user_script', p['script']))]
