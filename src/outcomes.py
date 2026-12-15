"""Classify successful package operations without changing installer scripts."""
import hashlib
import os
from pathlib import Path
import re
import subprocess


def query(*args):
    return subprocess.run(args, capture_output=True, text=True, timeout=10,
                          env=dict(os.environ, LC_ALL='C'))


def deb_version(package):
    result = query('dpkg-query', '-W', '-f=${db:Status-Status} ${Version}', package)
    if result.returncode == 1 and 'no packages found matching' in result.stderr:
        return ''
    result.check_returncode()
    status, _, version = result.stdout.strip().partition(' ')
    return version if status == 'installed' else ''


def telegram_files():
    folder = Path.home() / '.local/opt/coco-telegram'
    hashes = []
    for name in ('Telegram', 'Updater'):
        path = folder / name
        if path.is_symlink() or not path.is_file():
            return ('',)
        digest = hashlib.sha256()
        with path.open('rb') as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b''):
                digest.update(block)
        hashes.append(digest.digest())
    return tuple(hashes)


def snapshot(patch):
    """Empty items mean absent. None means unknown or outside package handling."""
    if patch.get('operation') not in ('install', 'update'):
        return None
    try:
        if patch.get('packages'):
            return tuple(deb_version(pkg) for pkg in patch['packages'])
        if patch['id'] == 'telegram-desktop':
            return telegram_files()
        if patch['id'] == 'snap-store':
            result = query('snap', 'list', 'snap-store')
            for line in result.stdout.splitlines():
                fields = line.split()
                if len(fields) >= 4 and fields[0] == 'snap-store':
                    return (fields[2], fields[3])
            if 'no matching snaps installed' in result.stderr:
                return ('',)
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return None


def snap_current(revision, channel):
    result = query('snap', 'info', 'snap-store')
    if result.returncode:
        return False
    if '/' not in channel:
        channel = 'latest/' + channel
    return bool(re.search(r'^\s*' + re.escape(channel) + r':[^\n]*\(' +
                          re.escape(revision) + r'\)', result.stdout, re.MULTILINE))


def outcome(patch, before, output):
    if not before:
        return ''
    after = snapshot(patch)
    if not after or not all(after):
        return ''
    if not all(before):
        return 'install'
    if patch['id'] == 'snap-store':
        if before[0] != after[0]:
            return 'update'
        try:
            return 'current' if snap_current(*after) else 'unchanged'
        except (OSError, subprocess.SubprocessError, UnicodeError):
            return 'unchanged'
    if before != after:
        return 'update'
    if patch.get('packages'):
        # Require APT's confirmation for every target, including multi-package patches.
        lines = {line.strip() for line in output.decode(errors='replace').splitlines()}
        if not all(f'{pkg} is already the newest version ({version}).' in lines
                   for pkg, version in zip(patch['packages'], after)):
            return 'unchanged'
    return 'current'
