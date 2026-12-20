"""Shared, side-effect free discovery for the desktop and isolated helper."""
import json
import os
import platform
import re
import shutil
import stat
import subprocess
from pathlib import Path

LIB = Path(__file__).resolve().parent
INSTALLED = LIB == Path('/usr/lib/coco-patcher')
DATA = (Path('/usr/share') if INSTALLED else LIB.parent / 'share') / 'coco-patcher'
METADATA = (LIB if INSTALLED else LIB.parent) / 'metadata'
RELEASES = ('22.04', '24.04', '26.04')
ID = re.compile(r'[a-z0-9][a-z0-9-]{0,79}')
FIELDS = {
    'network': ('required', 'none', 'conditional'),
    'privilege': ('user', 'root', 'mixed'),
    'operation': ('install', 'update', 'fix', 'configure', 'other'),
}


def system_version():
    try:
        release = platform.freedesktop_os_release()
    except (OSError, UnicodeError):
        return '', ''
    base = release.get('UBUNTU_VERSION_ID') or release.get('VERSION_ID', '')
    if base not in RELEASES:
        return '', ''
    try:
        info = Path('/usr/share/Coconut/customization_details.text').read_text()
    except (OSError, UnicodeError):
        info = ''
    match = re.search(r'Version Accessible-Coconut[^\n]*?(\d{2}\.\d{2}(?:\.\d+)?)', info)
    # Remastered images can retain customization details from an older release.
    coconut = match[1] if match and match[1].startswith(base + '.') else base
    return base, coconut


def package_version():
    p = subprocess.run(['dpkg-query', '-W', '-f=${Version}', 'coco-patcher'],
                       capture_output=True, text=True)
    return p.stdout.strip() or 'development'


def check_path(path, trusted):
    for node in (path, *path.parents):
        mode = node.lstat()
        expected = stat.S_ISREG if node == path else stat.S_ISDIR
        if not expected(mode.st_mode) or (trusted and (mode.st_uid or mode.st_mode & 0o022)):
            raise ValueError(f'Unsafe file or directory: {node}')


def require(ok):
    if not ok:
        raise ValueError('Invalid patch metadata')


def read_patch(file, version, trusted, scripts):
    check_path(file, trusted)
    require(file.stat().st_size <= 16384)
    p = json.loads(file.read_text(encoding='utf-8'))
    require(type(p) is dict and type(p['schema_version']) is int and p['schema_version'] == 1)
    require(p['id'] != 'self-update' and ID.fullmatch(p['id']) and p['id'] == file.stem)
    require(set(p) <= set(FIELDS) | {'schema_version', 'id', 'name', 'description', 'script',
            'supported_versions', 'interactive', 'requires_restart', 'user_script',
            'commands', 'disk_mb', 'packages', 'offline_package', 'architecture', 'apt'})
    for key in ('name', 'description'):
        require(isinstance(p[key], str) and p[key].strip() and p[key].isprintable())
    for key, allowed in FIELDS.items():
        require(p[key] in allowed)
    for key in ('interactive', 'requires_restart'):
        require(type(p[key]) is bool)
    require(type(p.get('apt', False)) is bool)
    versions = p['supported_versions']
    require(type(versions) is list and version in versions and set(versions) <= set(RELEASES))
    require(type(p.get('disk_mb', 0)) is int and p.get('disk_mb', 0) >= 0)
    require(p.get('architecture', 'amd64') in ('amd64', 'arm64'))
    for key in ('commands', 'packages'):
        require(type(p.get(key, [])) is list)
        for word in p.get(key, []):
            require(re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9+._-]*', word))
    require(('user_script' in p) == (p['privilege'] == 'mixed'))
    require(('offline_package' in p) == (p['network'] == 'conditional'))
    if 'offline_package' in p:
        require(re.fullmatch(r'[a-z0-9][a-z0-9+.-]*', p['offline_package']))
    for key in ('script', 'user_script'):
        if key in p:
            require(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*\.sh', p[key]))
            check_path(scripts / p[key], trusted)
    p['folder'] = scripts
    return p


def discover(data=DATA, trusted=INSTALLED, versions=None):
    base, coconut = versions or system_version()
    metadata = METADATA if data == DATA else data
    patches = {}
    if base in RELEASES:
        for folder in dict.fromkeys(('general', base, coconut)):
            for file in sorted((metadata / folder).glob('*.json')):
                try:
                    patches[file.stem] = read_patch(file, base, trusted, data / folder)
                except (ValueError, OSError, TypeError, KeyError, RecursionError):
                    patches.pop(file.stem, None)
    return patches


def installed(package):
    return subprocess.run(['dpkg-query', '-W', '-f=${db:Status-Status}', package],
                          capture_output=True, text=True).stdout == 'installed'


def online(p):
    return p['network'] == 'required' or (
        p['network'] == 'conditional' and not installed(p['offline_package']))


def requirements(p):
    if 'architecture' in p and subprocess.check_output(
            ['dpkg', '--print-architecture'], text=True).strip() != p['architecture']:
        raise ValueError('Unsupported processor architecture')
    for command in ['bash', *p.get('commands', [])]:
        if not shutil.which(command):
            raise ValueError(f'Required command unavailable: {command}')
    targets = [Path.home()] if p['privilege'] == 'user' else [Path('/')]
    if p['privilege'] == 'mixed' and os.geteuid():
        targets.append(Path.home())
    if any(shutil.disk_usage(t).free < p.get('disk_mb', 0) * 1024**2 for t in targets):
        raise ValueError('Insufficient free disk space')
    if p.get('apt'):
        check_apt()


class AptBusy(ValueError):
    """An APT or dpkg lock was found before execution started."""


def check_apt():
    # Query kernel record locks without opening package files for writing.
    locks = Path('/proc/locks').read_text().splitlines()
    for name in ('/var/lib/dpkg/lock-frontend', '/var/lib/dpkg/lock',
                 '/var/lib/apt/lists/lock', '/var/cache/apt/archives/lock'):
        try:
            s = os.stat(name)
        except FileNotFoundError:
            continue
        identity = f'{os.major(s.st_dev):02x}:{os.minor(s.st_dev):02x}:{s.st_ino}'
        if any(identity in line.split() for line in locks):
            raise AptBusy('Another package manager is running.')
