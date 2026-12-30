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


def file_digest(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.digest()


def telegram_files():
    folder = Path.home() / '.local/opt/coco-telegram'
    hashes = []
    for name in ('Telegram', 'Updater'):
        path = folder / name
        if path.is_symlink() or not path.is_file():
            return ('',)
        hashes.append(file_digest(path))
    return tuple(hashes)


LOCAL_INSTALLERS = {'hear2read', 'llama', 'gemma'}


def local_installation(key):
    """Compare the installed program and model inventory, never hash multi-GB models."""
    home = Path.home()
    if key == 'hear2read':
        files = [Path('/usr/lib/speech-dispatcher-modules/sd_hear2read'),
                 home / '.local/libexec/speech-dispatcher-modules/sd_hear2read',
                 Path('/usr/share/hear2read/version.txt'), home / '.local/share/hear2read/version.txt']
        folders = [Path('/usr/share/hear2read/Voices'), home / '.local/share/hear2read/Voices']
        pattern = '*.onnx'
        required = files[:2]
    elif key == 'llama':
        files = [home / 'AI_Models/launch_ai.sh', home / 'AI_Models/web_ui/index.html',
                 home / '.local/share/applications/Launch_AI.desktop']
        required = files[:1]
        folders = [home / 'AI_Models']
        pattern = '*.gguf'
    else:
        files = [Path('/usr/local/bin/run_local_llm_gemma')]
        required = files
        folders = []
    if not any(path.is_file() for path in required):
        return ('',)
    program = tuple(file_digest(path) for path in files if path.is_file())
    if key == 'gemma':
        # Ignore the relative timestamps in the last column of ollama list.
        listing = query('ollama', 'list')
        listing.check_returncode()
        models = sorted(tuple(line.split()[:2]) for line in listing.stdout.splitlines()
                        if line.lower().startswith('gemma'))
    else:
        models = sorted((path.name, path.stat().st_size, path.stat().st_mtime_ns)
                        for folder in folders for path in folder.glob(pattern) if path.is_file())
    return ((program, tuple(models)),)


def snapshot(patch):
    """Empty items mean absent. None means unknown or outside package handling."""
    if patch.get('operation') not in ('install', 'update'):
        return None
    try:
        if patch.get('packages'):
            return tuple(deb_version(pkg) for pkg in patch['packages'])
        if patch['id'] in LOCAL_INSTALLERS:
            return local_installation(patch['id'])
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
    if patch['id'] in LOCAL_INSTALLERS:
        after = snapshot(patch)
        if not before or not after or not all(after):
            return 'applied'
        if not all(before):
            return 'install'
        return 'update' if before != after else 'unchanged'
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
