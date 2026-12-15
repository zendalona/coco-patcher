# How to add a Coco-Patcher patch

A patch has two parts. The [Bash script](install-tree.sh) does the work.
The [JSON metadata](install-tree.json) tells Coco-Patcher how to display,
authorize and check it. This example installs the Ubuntu package `tree`.
It stays outside the live catalog until you copy it into the project.

## 1. Copy the example

From the project directory containing `debian/`, `src/` and `metadata/`,
pick a new ID. Replace `install-my-tool` below with your own ID.

```bash
id=install-my-tool
cp -n docs/writing-patches/install-tree.sh "share/coco-patcher/general/$id.sh"
cp -n docs/writing-patches/install-tree.json "metadata/general/$id.json"
```

Edit both copies before building. Change the package name in the script and
the JSON `packages` list. Set `id` to the JSON filename without `.json`,
set `script` to the exact Bash filename, and update the name and description.
Use lowercase letters, digits and hyphens for the ID. Start with a letter or
digit. The ID `self-update` is reserved.

Use `general` for shared patches. For a release-specific patch, use matching
directories such as `share/coco-patcher/24.04/` and `metadata/24.04/`.
The existing Debian install rules cover both trees.

## 2. Choose how authentication works

**Coco-Patcher handles administrator authorization through Polkit.** Never
ask for a password in a script, store one, or add `sudo` or `pkexec`.
Launch Coco-Patcher as the desktop user. The startup authorization covers
the update check. A privileged patch has its own authorization check, and
Polkit decides whether to reuse a valid authorization or show a prompt.

| JSON privilege | When to choose it | What runs |
| --- | --- | --- |
| `user` | Personal settings, files in the home directory, GSettings | `script` runs as the desktop user. |
| `root` | APT installation or system configuration | The installed helper validates the patch ID and files, then runs `script` as administrator. |
| `mixed` | System installation followed by personal settings | `script` runs as administrator first. On success, `user_script` runs as the desktop user. Put both files in the same script directory. |

For a mixed patch add `"user_script": "configure-my-tool.sh"` and create
that file. Omit this field for other privilege levels. Keep all home-directory
and desktop settings in the user step. Use fixed package names and trusted
paths in root scripts. The helper rejects symlinks and files or directories
with unsafe ownership or write permissions.

Internet access and administrator access are independent. An offline system
fix uses `"network": "none"` with `"privilege": "root"`. See the
[Safe Graphics metadata](../../metadata/general/safe-graphics.json).

## 3. Complete the JSON and script

Keep all required fields shown in the example, including `schema_version`
set to 1. JSON booleans are lowercase and unquoted.

| Field | What to enter |
| --- | --- |
| `name`, `description` | A short title and one sentence about the effect. Both are read by screen readers. |
| `network` | `required` for downloads or `none` for offline use. With `conditional`, add `offline_package`. The script must work offline when that package is installed. |
| `supported_versions` | List the releases the patch supports from `22.04`, `24.04` and `26.04`. |
| `operation` | Choose `install`, `update`, `fix`, `configure` or `other` for the completion message. |
| `requires_restart` | Set to `true` to show restart advice. Leave restarting to the user. |
| `interactive` | Set to `true` only if the script needs terminal input. Polkit handles authentication separately. |
| `apt` | Optional. Set to `true` when using APT so Coco-Patcher checks package manager locks. |
| `commands` | Optional. List commands that must already exist before the patch starts. |
| `packages` | Optional. List Debian packages that must be installed after the system step. |
| `disk_mb`, `architecture` | Optional. Minimum free space in MiB and a processor restriction of `amd64` or `arm64`. |

Use `set -euo pipefail`, quote paths, and let failures return a nonzero exit
code. For a custom failure, print a short `Error:` message to standard error
and exit 1. Coco-Patcher displays the result. Skip final keypress prompts and
extra success dialogs.

## 4. Check your work

Run these checks in the same shell after editing. They validate syntax and
metadata without executing the patch.

```bash
bash -n "share/coco-patcher/general/$id.sh"
PYTHONPATH=src /usr/bin/python3 - "$id" <<'PY'
import sys
from catalog import DATA, METADATA, read_patch
import json

file = METADATA / 'general' / (sys.argv[1] + '.json')
versions = json.loads(file.read_text())['supported_versions']
assert versions, 'Choose at least one supported release'
for version in versions:
    patch = read_patch(file, version, False, DATA / 'general')
    print(version, patch['name'], patch['privilege'], patch['network'])
PY
```

For a version-specific patch, replace `general` in both paths with the
release directory. Check the second script with `bash -n` for mixed patches.

Preview the list with `./coco-patcher`. Review the catalog count, privilege
and offline expectations in [test_core.py](../../tests/test_core.py) when
adding a patch. Add tests for success and failure. Follow the
[build instructions](../../README.md#build-and-install-for-testing) in a
disposable test system. The installed package is required for Polkit testing.
Check cancellation, the intended system changes and the final message on
each supported release.
