"""Limit displayed and exported errors to short, non-sensitive diagnostics."""
import re
import unicodedata

PREFIX = re.compile(
    r'^(E:|W:|Error|Failed|Unable|dpkg:|apt-get:|wget:|curl:|pkexec|No |Another |Required |'
    r'Insufficient |Package |Unsafe |Unsupported |Patch |/usr/share/coco-patcher/)', re.I)
SENSITIVE = re.compile(
    r'pass[\s_-]*(?:word|phrase|code|wd)|\bpwd\b|secret|token|key|cookie|bearer|auth|credential|'
    r'(?<![a-z])(?:pin|otp|totp|mfa|2fa)(?![a-z])|(?:one[ _-]?time|verification|recovery|security|access|backup)'
    r'[\s_-]*(?:code|number|pin)|@|://|/home/|=|[A-Za-z0-9_-]{32}', re.I)
ANSI = re.compile(r'\x1b\[[0-9;?]*[ -/]*[@-~]')


def safe_details(text, *, terminal=False):
    lines = []
    for line in text.splitlines():
        line = ''.join(c for c in ANSI.sub('', line) if c.isprintable() or c == '\t').strip()
        if not line or (terminal and not PREFIX.match(line)):
            continue
        if SENSITIVE.search(unicodedata.normalize('NFKC', line)):
            continue
        lines.append(line[:300])
    return '\n'.join(lines[-20:])


def failure_reason(code, details):
    reason = {125: 'The terminal disconnected.', 126: 'Authentication was cancelled.',
              127: 'Authorization was denied or a required command is missing.'}.get(code)
    if reason:
        return reason
    lines = details.splitlines()
    for line in lines:
        if line.lower().startswith(('error:', 'e:', 'failed', 'unable', 'package verification')):
            return line
    for line in lines:
        if not line.startswith('W:'):
            return line
    if code < 0:
        return f'The patch stopped unexpectedly (signal {-code}).'
    return f'The patch exited with code {code}. No further details were available.'
