# Coco-Patcher

Coco-Patcher helps Accessible Coconut users find and apply patches.
See the [design overview](docs/design.md) for accessibility, authentication
and automatic updates.

## Add a patch

See [How to add a Coco-Patcher patch](docs/writing-patches/README.md) for
the Polkit setup, matching Bash and JSON templates, and validation commands.

## Preview the browser

On Ubuntu with Python 3.10+, python3-gi and gir1.2-gtk-4.0, run
`./coco-patcher` from this directory as a desktop user. The preview uses this
checkout's metadata. Patches using the shared Polkit helper and self-update
require the installed Debian package.

Use Ctrl+F to search, Tab and Shift+Tab to navigate, arrow keys to select
a patch and Ctrl+Q to quit when idle. Press Enter or Space on a focused
patch to apply it immediately.

## Build and install for testing

Install debhelper and dpkg-dev. From a clean development checkout run

```sh
dpkg-buildpackage -us -uc -b
sudo apt install ../coco-patcher_3.0.0_all.deb
coco-patcher
```

Run the app as a normal desktop user. It reuses the launch terminal or
opens one when necessary. Test this development build in a disposable VM
because installation can replace an existing release.

## Tests

```sh
PYTHONPATH=src /usr/bin/python3 -m unittest discover -s tests -v
desktop-file-validate share/applications/org.zendalona.CocoPatcher.desktop
xmllint --noout polkit/*.policy
```

The UI suite requires a GTK display. The tests use harmless fixture commands
and mocks for package management.
