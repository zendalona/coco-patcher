# Requirements traceability and accessibility report

Test date 15 December 2026. Host Ubuntu 26.04.1 amd64, GTK 4.22,
system Python 3.14. The host has no Accessible Coconut customization file.
The desktop run passed 23 tests in 0.888 seconds. A separate GNOME Terminal
smoke test ran an unprivileged fixture and returned its diagnostic and exit
code 23 as expected. Run it with
`PYTHONPATH=src /usr/bin/python3 tests/terminal_smoke.py`.

The Debian binary build, desktop file validation, policy XML parsing and
Bash syntax checks passed. Lintian initially reported a groff execution
warning in the sandbox. The installed manual rendered directly, and a
second Lintian run on the desktop returned no diagnostics. The package
has not been installed on this host. No real patch or update was applied.

| Brief sections | Implementation | Actual verification | Remaining validation |
|---|---|---|---|
| 1–3, 15 | main.py, dialogs.py, desktop launcher | GTK startup, filtering, category and selection changes passed | Visual review at small screen sizes |
| 4 | network.py | Simulated transitions, deduplication, five-second timer and revalidation passed | Real network interruption and captive portals |
| 5 | catalog.py, 13 JSON files | Three version fixtures, malformed inputs, missing files, symlinks and conditional network flag passed | Actual Coconut version files and upstream availability |
| 6–7 | execution.py, privileged-helper, policy | Unprivileged rejection, simulated root and mixed dispatch passed | Live Polkit approval, denial, temporary reuse and expiry |
| 8 | terminal.py | GNOME Terminal smoke test, PTY input, failure, signal and disconnect passed | Orca interaction and long-running package prompts |
| 9–10 | execution.py, catalog.py | Competing flock descriptors, simulated APT locks and failed postcheck passed | Separate logins, Synaptic, disk exhaustion, closing windows during APT |
| 11–12 | dialogs.py | Success and failure dialog focus, codes 126/127, report filtering and temporary file write with mocked chooser passed | Native chooser navigation and review of real diagnostic samples |
| 13 | execution.py, main.py | Debian version comparison and simulated upgrade verification passed | Live repository upgrade, offline fallback and restart |
| 14 | main.py, dialogs.py | Status role, category keys, Ctrl+F handler, busy close guard and focus restoration passed | Full keyboard and speech pass below |
| 16–20 | Debian package, documentation, tests | Build and static checks passed | Release gates below |

## Accessibility findings and manual release gates

The initial Broadway test crashed in the GTK announcement call. The updated UI
uses a status label fallback when no AT-SPI announcement context is available.
The corrected suite passed on Broadway and on the host desktop. The HighContrast
test requests double DPI and checks that search and Apply remain mapped. It
cannot determine visual clipping, contrast or spoken output. No Orca speech
test has been completed. GNOME Terminal remains provisional.

Run the following cases separately on fresh Accessible Coconut 22.04, 24.04
and 26.04 snapshots. All three release runs remain pending.

1. Enable Orca before launch. Start offline and online. Confirm heading, version,
   selected category and warning. Disconnect, reconnect and wait two polls.
   Verify exactly one announcement per change and unchanged focus.
2. Navigate using Tab, Shift+Tab, arrows, Space and Enter. Search by title and
   description using Ctrl+F, then try an empty result. Listen for row labels,
   result counts, state and disabled Apply. Check focus and clipping in light,
   dark and high-contrast themes at normal and doubled font size.
3. Apply a harmless test patch of each privilege class. Cancel authentication,
   deny it, approve it, repeat within and after the authorization period.
   Confirm only system steps run as root. Verify speech and typing in the
   terminal, status announcements, modal results and restored focus.
4. Trigger a known failure. Expand, copy and save details with only the
   keyboard. Confirm no credentials or automatic report files. Press Escape
   on dialogs and Ctrl+Q while idle and while busy.
5. Start another session and Synaptic. Check contention and recovery. Close
   the terminal during a long fixture, then interrupt connectivity during a
   test download. Check that the lock survives and no APT lock is removed.
6. Run each bundled patch against a disposable snapshot and check its effects,
   especially speech settings, external repositories, model downloads and
   boot changes. Test a signed package upgrade, failed upgrade and restart.
   Record results per OS, GTK, terminal and Orca version before release.
