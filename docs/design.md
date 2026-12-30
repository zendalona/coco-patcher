# Coco-Patcher 3.0.2 design

## Patch browser

The GTK 4 browser runs as the desktop user. It loads local JSON metadata
for the Ubuntu base release. The browser reads the Accessible Coconut point release
from `/usr/share/Coconut/Version Info.txt`. For example,
`Accessible-Coconut 26.04.1 Beta LTS` selects the `26.04.1` patch folder
on Ubuntu 26.04. If the version is missing or conflicts with
Ubuntu, the browser uses the general and Ubuntu release folders. All compatible
patches appear in one searchable list before the first network check.

Connectivity is checked every five seconds. When offline, the browser
shows a warning and disables Apply for patches that need internet.
Tab moves into or out of the patch list. Up and Down select patches.
Each row has one accessible name so the screen reader reads the title,
description and any “Internet required” message once.

## Authentication and updates

Each fresh launch of the installed app requests Polkit authentication
before checking connectivity. Cancelling skips automatic updates for that
session. Privileged patches still require authorization, even offline.

When online and the package manager is free, Coco-Patcher refreshes APT's
package index and checks for a newer version of the `coco-patcher` package.
Updates come from configured APT repositories, such as the Accessible
Coconut PPA. If APT becomes busy during the check, the browser waits five
seconds before retrying. The browser displays and announces when the package
is current. A successful upgrade restarts the app automatically.

## Running a patch

Coco-Patcher validates the selection and allows one operation at a time.
If APT or dpkg is busy before a patch starts, Coco-Patcher checks again
every five seconds and continues automatically when the lock clears.
Cancel stops the wait and returns focus to the selected patch.
The browser stays visible during execution and shows the running patch.
Interactive scripts use the launch terminal for input and output. Losing that
terminal during a prompt produces a disconnection error. The result dialog
announces the outcome and returns focus to the browser when dismissed.

For Hear2Read, llama.cpp and Gemma, Coco-Patcher compares installed files
and model inventories before and after a successful run. It uses a generic
success message if the state cannot be determined. Failure summaries and
exported reports use filtered diagnostics, excluding lines with identifiable
credentials such as PINs, passcodes and tokens.

See [Writing patches](writing-patches/README.md) for metadata examples
and instructions for using the Polkit helper.
