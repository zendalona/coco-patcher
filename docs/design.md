# Coco-Patcher 3.0.1 design

## Patch browser

The GTK 4 browser runs as the desktop user. It loads local JSON metadata
for the Ubuntu base release. A matching Accessible Coconut point release
can supply additional patches. If its version is missing or conflicts with
Ubuntu, the browser uses the general and Ubuntu release folders. All compatible
patches appear in one searchable list before the first network check.

Connectivity is checked every five seconds. When offline, the browser
shows a warning and disables Apply for patches that need internet.
Each row has one accessible name so the screen reader reads the title,
description and any “Internet required” message once.

## Authentication and updates

Each fresh launch of the installed app requests Polkit authentication
before checking connectivity. Cancelling skips automatic updates for that
session. Privileged patches still require authorization, even offline.

When online and the package manager is free, Coco-Patcher refreshes APT's
package index and checks for a newer version of the `coco-patcher` package.
Updates come from configured APT repositories, such as the Accessible
Coconut PPA. A successful upgrade restarts the app automatically.

## Running a patch

Coco-Patcher validates the selection and allows one operation at a time.
If APT or dpkg is busy before a patch starts, Coco-Patcher checks again
every five seconds and continues automatically when the lock clears.
Cancel stops the wait and returns focus to the selected patch.
Scripts use the launch terminal for input and output. The result dialog
announces the outcome and returns focus to the browser when dismissed.

See [Writing patches](writing-patches/README.md) for metadata examples
and instructions for using the Polkit helper.
