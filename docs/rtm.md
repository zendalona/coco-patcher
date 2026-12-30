# Coco-Patcher 3.0.2 requirements traceability matrix

76 requirements across 14 epics and 14 bundled patches. Accessibility checks are included in the relevant functional requirements. Test results are tracked separately.

- CP stands for Coco-Patcher. In CP-01-002, 01 identifies epic EP-01 and 002 identifies its second requirement.
- P1 is critical and blocks release. P2 covers important functionality. P3 covers minor improvements.
- Dependencies list related prerequisites by ID. None means no prerequisite row. A dependency is not a required test order.
- Use separate disposable snapshots for Ubuntu 22.04, 24.04 and 26.04. Record actual results per release, including Orca and terminal versions for accessibility checks.
- EP-12 uses one requirement per patch. Review shared execution rules once, then verify each patch’s specific effects.

Based on the [design](design.md), [testing notes](testing.md), [source](../src/), [patch metadata](../metadata/general/) and [scripts](../share/coco-patcher/general/).

## EP-01 — Installation and launch

| Epic ID | Epic | Requirement ID | Requirement Description | Priority | Dependencies (Requirement ID) |
| --- | --- | --- | --- | --- | --- |
| EP-01 | Installation and launch | CP-01-001 | The Debian package shall install on a supported Ubuntu release with its dependencies available. | P1 | None |
| EP-01 | Installation and launch | CP-01-002 | The user shall be able to launch Coco-Patcher from the Applications menu. | P1 | CP-01-001 |
| EP-01 | Installation and launch | CP-01-003 | The user shall be able to launch Coco-Patcher using the `coco-patcher` terminal command. | P1 | CP-01-001 |
| EP-01 | Installation and launch | CP-01-004 | The application shall prevent execution as root and display an appropriate error message. This keeps user settings and files from being created under the root account. | P1 | CP-01-001 |
| EP-01 | Installation and launch | CP-01-005 | When the application is idle, closing its window or pressing Ctrl+Q shall exit Coco-Patcher. | P2 | CP-01-001 |
| EP-01 | Installation and launch | CP-01-006 | Orca shall announce the application name and version when the browser receives focus. | P1 | CP-03-001 |

## EP-02 — System compatibility

| Epic ID | Epic | Requirement ID | Requirement Description | Priority | Dependencies (Requirement ID) |
| --- | --- | --- | --- | --- | --- |
| EP-02 | System compatibility | CP-02-001 | The browser shall use UBUNTU_VERSION_ID when present and VERSION_ID otherwise. | P1 | None |
| EP-02 | System compatibility | CP-02-002 | The browser shall accept Ubuntu 22.04, 24.04 and 26.04 as supported base releases. | P1 | CP-02-001 |
| EP-02 | System compatibility | CP-02-003 | If `/usr/share/Coconut/Version Info.txt` is missing or contains no readable version, the application shall still display patches compatible with the Ubuntu base release. | P1 | CP-02-002 |
| EP-02 | System compatibility | CP-02-004 | If the major and minor version numbers in `/usr/share/Coconut/Version Info.txt` differ from the Ubuntu base release, the application shall use the Ubuntu base release to select patches. | P1 | CP-02-002 |
| EP-02 | System compatibility | CP-02-005 | An unsupported Ubuntu release shall block patch application and display the supported releases. | P1 | CP-02-001 |
| EP-02 | System compatibility | CP-02-006 | If the release cannot be detected, the browser shall explain why patches are unavailable and list supported releases. | P1 | CP-02-001 |
| EP-02 | System compatibility | CP-02-007 | The application shall read the Accessible Coconut version from `/usr/share/Coconut/Version Info.txt`. For example, it shall extract `26.04.1` from `Accessible-Coconut 26.04.1 Beta LTS`. | P1 | CP-02-002 |

## EP-03 — User interface

| Epic ID | Epic | Requirement ID | Requirement Description | Priority | Dependencies (Requirement ID) |
| --- | --- | --- | --- | --- | --- |
| EP-03 | User interface | CP-03-001 | The browser header shall display Coco-Patcher and the running package version. | P2 | CP-01-001 |
| EP-03 | User interface | CP-03-002 | Each patch row shall display its title and description. When a row receives focus, Orca shall read its title, description and any “Internet required” warning once. | P1 | CP-04-001 |
| EP-03 | User interface | CP-03-003 | Tab and Shift+Tab shall move forward and backward through enabled controls, treating the patch list as one stop. Only Up and Down shall move keyboard focus between visible patches. The list shall scroll to keep the focused patch in view and restore focus to it on return. | P1 | CP-04-001 |
| EP-03 | User interface | CP-03-004 | Apply shall run only the selected patch. It shall be disabled when no patch is selected, when the selected patch does not meet its requirements, or while an operation is in progress. | P1 | CP-04-001 |
| EP-03 | User interface | CP-03-005 | Cancel shall close the idle browser. | P2 | CP-01-005 |
| EP-03 | User interface | CP-03-006 | When offline, the application shall display “No internet connection. Some patches require an internet connection.” above the search field. The warning shall disappear when the connection returns. | P2 | CP-06-001 |
| EP-03 | User interface | CP-03-007 | The application shall display status text below the patch list and above the action buttons while waiting for authentication or the package manager, while running a patch, or when a requirement blocks Apply. The text shall disappear when there is no message to show. | P2 | CP-01-001 |
| EP-03 | User interface | CP-03-008 | At double font size in high contrast, patch labels and action buttons shall remain readable and reachable. | P2 | CP-03-002 |

## EP-04 — Patch catalogue

| Epic ID | Epic | Requirement ID | Requirement Description | Priority | Dependencies (Requirement ID) |
| --- | --- | --- | --- | --- | --- |
| EP-04 | Patch catalogue | CP-04-001 | Before the first internet check finishes, the application shall list local patches that support the detected Ubuntu release and exclude those that do not. | P1 | CP-02-002 |
| EP-04 | Patch catalogue | CP-04-002 | The application shall include patches from the matching Accessible Coconut point release folder. If valid entries share a patch ID, it shall show only one, preferring the Coconut point release over the Ubuntu release, then the general folder. | P2 | CP-04-001 |
| EP-04 | Patch catalogue | CP-04-003 | The installed application shall exclude patches with invalid JSON metadata, missing scripts or scripts that are symbolic links. Unrelated valid patches shall remain available. | P1 | CP-04-001 |

## EP-05 — Browsing and search

| Epic ID | Epic | Requirement ID | Requirement Description | Priority | Dependencies (Requirement ID) |
| --- | --- | --- | --- | --- | --- |
| EP-05 | Browsing and search | CP-05-001 | Ctrl+F shall focus the search field. Search shall match any part of a patch title or description, ignoring capitalization and leading or trailing spaces. | P1 | CP-04-001 |
| EP-05 | Browsing and search | CP-05-002 | After filtering, Orca shall announce the number of matches. If no patches match on a supported system, the browser shall display and Orca shall announce “No patches found”. Clearing the search shall restore the full compatible list. | P2 | CP-04-001, CP-05-001 |
| EP-05 | Browsing and search | CP-05-003 | Selecting a second row shall deselect the first without running either patch. | P1 | CP-04-001 |
| EP-05 | Browsing and search | CP-05-004 | Changing the search filter shall clear the previous selection and disable Apply. | P1 | CP-05-003, CP-03-004 |

## EP-06 — Internet connectivity

| Epic ID | Epic | Requirement ID | Requirement Description | Priority | Dependencies (Requirement ID) |
| --- | --- | --- | --- | --- | --- |
| EP-06 | Internet connectivity | CP-06-001 | The browser shall check connectivity every five seconds after the initial check. | P2 | CP-01-001 |
| EP-06 | Internet connectivity | CP-06-002 | When offline, the application shall display a warning and mark online patches “Internet required”. Both shall disappear on reconnection. Orca shall announce each change once and remain silent when checks show no change. | P1 | CP-06-001 |
| EP-06 | Internet connectivity | CP-06-003 | For a selected patch that requires internet, Apply shall be disabled offline and enabled again when connectivity returns if all other requirements are met. | P1 | CP-06-002, CP-05-003 |
| EP-06 | Internet connectivity | CP-06-004 | Apply shall remain available offline for an otherwise eligible offline patch. | P1 | CP-06-002, CP-05-003 |

## EP-07 — Authentication and permissions

| Epic ID | Epic | Requirement ID | Requirement Description | Priority | Dependencies (Requirement ID) |
| --- | --- | --- | --- | --- | --- |
| EP-07 | Authentication and permissions | CP-07-001 | On each fresh launch, the installed application shall request Polkit authorization before the first internet connectivity check. | P1 | CP-01-001 |
| EP-07 | Authentication and permissions | CP-07-002 | If the user cancels startup authentication, the application shall skip automatic updates for that session and still allow patch browsing. | P1 | CP-07-001 |
| EP-07 | Authentication and permissions | CP-07-003 | Administrative patches shall require valid authorization even offline. If authorization is denied or authentication is cancelled, the patch script shall not run or change the system. | P1 | CP-09-001 |
| EP-07 | Authentication and permissions | CP-07-004 | User-level patches shall start under the desktop user account. | P1 | CP-09-001 |

## EP-08 — Application self-update

| Epic ID | Epic | Requirement ID | Requirement Description | Priority | Dependencies (Requirement ID) |
| --- | --- | --- | --- | --- | --- |
| EP-08 | Application self-update | CP-08-001 | With startup authorization and internet access, the application shall refresh the APT package index before comparing versions. If APT is busy, it shall retry every five seconds until APT is available. | P2 | CP-07-001, CP-06-001 |
| EP-08 | Application self-update | CP-08-002 | If APT offers a newer version, the application shall upgrade Coco-Patcher. After verifying the upgrade, it shall restart with the new version and skip a second update check for that launch. | P1 | CP-08-001 |
| EP-08 | Application self-update | CP-08-003 | If APT offers no newer version, the application shall report that Coco-Patcher is up to date. | P2 | CP-08-001 |
| EP-08 | Application self-update | CP-08-004 | If the update fails, the application shall display a failure notice and keep the installed version usable. | P1 | CP-08-001 |
| EP-08 | Application self-update | CP-08-005 | After a same-version reinstall, the application shall reload once it is idle and package locks are clear. | P2 | CP-01-001 |

## EP-09 — Patch execution

| Epic ID | Epic | Requirement ID | Requirement Description | Priority | Dependencies (Requirement ID) |
| --- | --- | --- | --- | --- | --- |
| EP-09 | Patch execution | CP-09-001 | Clicking Apply shall run only the selected eligible patch. Pressing Enter or Space on a focused eligible patch shall run that patch. Each activation shall run the patch exactly once. | P1 | CP-05-003, CP-03-003 |
| EP-09 | Patch execution | CP-09-002 | Before execution, the application shall check processor compatibility, free disk space and commands needed at startup. If a check fails, it shall disable Apply and explain why, naming any missing command. Commands the script installs before use shall be excluded from this check. | P1 | CP-05-003 |
| EP-09 | Patch execution | CP-09-003 | For patches that require internet, the application shall recheck connectivity before starting the script and block execution if offline. | P1 | CP-09-001 |
| EP-09 | Patch execution | CP-09-004 | While a patch runs, the application shall disable search, patch selection and Apply and prevent the window from closing. | P1 | CP-09-001 |
| EP-09 | Patch execution | CP-09-005 | After an administrative installation, the application shall verify that all expected packages are installed and report failure if any are missing. | P1 | CP-09-001 |

## EP-10 — Terminal interaction

| Epic ID | Epic | Requirement ID | Requirement Description | Priority | Dependencies (Requirement ID) |
| --- | --- | --- | --- | --- | --- |
| EP-10 | Terminal interaction | CP-10-001 | The application shall reuse the launch terminal for script interaction. | P2 | CP-01-003 |
| EP-10 | Terminal interaction | CP-10-002 | A launch without an attached terminal shall open a terminal for script interaction. | P2 | CP-01-001 |
| EP-10 | Terminal interaction | CP-10-003 | An interactive patch shall accept user input at its terminal prompts. | P1 | CP-09-001 |
| EP-10 | Terminal interaction | CP-10-004 | Losing the terminal during an input prompt shall produce a terminal-disconnected failure. | P1 | CP-09-001 |

## EP-11 — Concurrent operations and locks

| Epic ID | Epic | Requirement ID | Requirement Description | Priority | Dependencies (Requirement ID) |
| --- | --- | --- | --- | --- | --- |
| EP-11 | Concurrent operations and locks | CP-11-001 | The application shall prevent multiple Coco-Patcher instances from running conflicting operations at the same time. | P1 | CP-09-001 |
| EP-11 | Concurrent operations and locks | CP-11-002 | If APT or dpkg holds a lock needed by the selected patch, Coco-Patcher shall wait and check every five seconds without removing the lock. Once the lock clears, the patch shall start automatically exactly once if all requirements are still met. | P1 | CP-09-001 |
| EP-11 | Concurrent operations and locks | CP-11-003 | Selecting Cancel while waiting shall stop the wait, prevent the patch from starting automatically when the lock clears and return keyboard focus to the selected patch. | P1 | CP-11-002 |

## EP-12 — Bundled patches

| Epic ID | Epic | Requirement ID | Requirement Description | Priority | Dependencies (Requirement ID) |
| --- | --- | --- | --- | --- | --- |
| EP-12 | Bundled patches | CP-12-001 | Braille — The Braille patch shall install or update libbraille-input, ibus-braille and sharada-braille-writer. | P2 | CP-09-001, CP-07-003, CP-11-002 |
| EP-12 | Bundled patches | CP-12-002 | Google Chrome — The Chrome patch shall install google-chrome-stable on amd64. | P2 | CP-09-001, CP-07-003, CP-11-002 |
| EP-12 | Bundled patches | CP-12-003 | Gemma — After setup, Ollama shall list the selected Gemma model and Open WebUI shall be accessible. | P2 | CP-09-001, CP-07-004, CP-11-002 |
| EP-12 | Bundled patches | CP-12-004 | Hear2Read — The patch shall install the selected Hear2Read voices and enable Speech Dispatcher to use an installed voice. | P2 | CP-09-001, CP-07-004, CP-11-002 |
| EP-12 | Bundled patches | CP-12-005 | LIOS — The LIOS patch shall install or update the lios package. | P2 | CP-09-001, CP-07-003, CP-11-002 |
| EP-12 | Bundled patches | CP-12-006 | llama.cpp — The local assistant shall load the selected GGUF model and respond to a prompt. | P2 | CP-09-001, CP-07-004, CP-11-002 |
| EP-12 | Bundled patches | CP-12-007 | Maths Tutor — The patch shall install maths-tutor if absent or upgrade it if a newer version is available. | P2 | CP-09-001, CP-07-003, CP-11-002 |
| EP-12 | Bundled patches | CP-12-008 | Safe Graphics Mode — Offline, the patch shall add nomodeset to the default quiet splash configuration and regenerate GRUB. Repeated runs shall leave exactly one nomodeset. For an unrecognized configuration without nomodeset, the patch shall fail without editing the file. | P1 | CP-09-001, CP-07-003, CP-06-004 |
| EP-12 | Bundled patches | CP-12-009 | Snakes and Ladders — The patch shall install snakes-and-ladders if absent or upgrade it if a newer version is available. | P2 | CP-09-001, CP-07-003, CP-11-002 |
| EP-12 | Bundled patches | CP-12-010 | Snap Store — After installation, snap list snap-store shall show the installed Snap Store. | P2 | CP-09-001, CP-07-003 |
| EP-12 | Bundled patches | CP-12-011 | TeamViewer — The patch shall install the teamviewer package on amd64. | P2 | CP-09-001, CP-07-003, CP-11-002 |
| EP-12 | Bundled patches | CP-12-012 | Telegram Desktop — On amd64, the patch shall install Telegram Desktop for the current desktop user or replace an older version with the downloaded version. Telegram Desktop shall open automatically after a successful installation or update. | P2 | CP-09-001, CP-07-004 |
| EP-12 | Bundled patches | CP-12-013 | Theeram — The patch shall install the Theeram Malayalam Dictionary and the Olam dictionary package. | P2 | CP-09-001, CP-07-003, CP-11-002 |
| EP-12 | Bundled patches | CP-12-014 | Wine Stable — The patch shall install winehq-stable on amd64. | P2 | CP-09-001, CP-07-003, CP-11-002 |

## EP-13 — Results and notifications

| Epic ID | Epic | Requirement ID | Requirement Description | Priority | Dependencies (Requirement ID) |
| --- | --- | --- | --- | --- | --- |
| EP-13 | Results and notifications | CP-13-001 | The application shall show “Installation Completed” for a first installation, “Update Completed” for an upgrade and “Patch Applied Successfully” for a successful configuration change. | P2 | CP-09-001 |
| EP-13 | Results and notifications | CP-13-002 | For an unchanged installation, the application shall show “Already Up to Date” if it confirms the latest version is installed, or “Already Installed” if it cannot confirm this. | P2 | CP-09-001 |
| EP-13 | Results and notifications | CP-13-003 | A successful patch marked as requiring a restart shall prompt the user to restart the computer. | P1 | CP-09-001 |
| EP-13 | Results and notifications | CP-13-004 | A failed patch shall show “Patch Failed” with the patch name and reason. | P1 | CP-09-001 |
| EP-13 | Results and notifications | CP-13-005 | Orca shall announce the result when the dialog opens. Escape shall dismiss the dialog. Closing it shall restore focus to the selected patch and enable search, patch selection and Cancel. Apply shall be enabled only if the selected patch meets all requirements. | P1 | CP-09-001 |

## EP-14 — Errors and diagnostic reports

| Epic ID | Epic | Requirement ID | Requirement Description | Priority | Dependencies (Requirement ID) |
| --- | --- | --- | --- | --- | --- |
| EP-14 | Errors and diagnostic reports | CP-14-001 | Users shall be able to expand Error Details with Enter and use the keyboard to read, select and copy the text. Details shall include the application version, operating system, patch name and ID, timestamp, exit code and diagnostics. | P1 | CP-13-004 |
| EP-14 | Errors and diagnostic reports | CP-14-002 | Diagnostic reports shall exclude passwords and authentication secrets. | P1 | CP-14-001 |
| EP-14 | Errors and diagnostic reports | CP-14-003 | Users shall be able to save the report using only the keyboard. The application shall create the file only after the user confirms a location, write the displayed report there and close the error dialog after a successful save. | P1 | CP-14-001 |
| EP-14 | Errors and diagnostic reports | CP-14-004 | Cancelling the file chooser shall leave the error dialog open. If saving fails, the application shall show an error and keep the report available for another save attempt. | P2 | CP-14-001 |
