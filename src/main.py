import json
import os
import sys
import gi

gi.require_version('Gtk', '4.0')
from gi.repository import Gtk, Gdk, Gio, GLib
from catalog import (AptBusy, DATA, LIB, INSTALLED, RELEASES, check_apt, discover, installed, online,
                     package_version, system_version, requirements)
from dialogs import acknowledge
from execution import UPDATE, exclusive
from network import Network

APP_ID = 'org.zendalona.CocoPatcher'
VERTICAL = Gtk.Orientation.VERTICAL
WARNING = 'No internet connection. Some patches require an internet connection.'
REQUIRED = 'Internet required.'
UNSUPPORTED = ('Patches are unavailable because Coco-Patcher could not detect a supported '
               'Ubuntu release. Supported versions are ' + ', '.join(RELEASES) + '.')


def named(widget, name):
    widget.update_property([Gtk.AccessibleProperty.LABEL], [name])
    return widget


def visual_label(text, *classes):
    # The row already announces both labels in its accessible name.
    return Gtk.Label(label=text, css_classes=list(classes), xalign=0, wrap=True,
                     accessible_role=Gtk.AccessibleRole.NONE)


class PatchList(Gtk.ListBox):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.connect('move-cursor', self.limit_movement)

    def limit_movement(self, rows, step, count, extend, modify):
        # GTK binds Home, End and page keys to the same signal as the arrows.
        if step != Gtk.MovementStep.DISPLAY_LINES:
            rows.stop_emission_by_name('move-cursor')

    def do_focus(self, direction):
        if direction in (Gtk.DirectionType.TAB_FORWARD, Gtk.DirectionType.TAB_BACKWARD):
            # Tab leaves the whole list. Re-enter at the selection from either side.
            if self.get_focus_child() is not None:
                return False
            row = self.get_selected_row() or next((r for r in self if r.get_child_visible()), None)
            return bool(row and row.grab_focus())
        return Gtk.ListBox.do_focus(self, direction)


class Window(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title='Coco-Patcher', default_width=660, default_height=620)
        self.version = package_version()
        versions = system_version()
        self.system = versions[1]
        self.patches = sorted(discover(versions=versions).values(), key=lambda p: p['name'].casefold())
        self.busy = False
        self.patch_timer = None
        # A restart immediately after an upgrade belongs to the same launch.
        self.checked = os.environ.pop('COCO_PATCHER_UPDATED', '') == self.version
        self.update_timer = None
        self.connected = None
        self.connect('close-request', self.request_close)
        if INSTALLED:
            self.launch_file = (LIB / 'main.py').stat()
            GLib.timeout_add_seconds(3, self.check_reinstall)
        layout = Gtk.Box(orientation=VERTICAL, spacing=14, margin_top=20, margin_bottom=18,
                         margin_start=22, margin_end=22)
        self.set_child(layout)
        header = Gtk.Box(spacing=14)
        header.append(Gtk.Image.new_from_file(str(DATA / 'icon.svg')))
        header.get_first_child().set_pixel_size(52)
        heading = Gtk.Box(orientation=VERTICAL, spacing=3, valign=Gtk.Align.CENTER)
        heading.append(Gtk.Label(label='Coco-Patcher', xalign=0, css_classes=['title-1'],
                                 accessible_role=Gtk.AccessibleRole.HEADING))
        version_text = f'Version {self.version}'
        named(self, f'Coco-Patcher, {version_text}')
        self.version_label = named(Gtk.Label(label=version_text, selectable=True,
                                             wrap=True, xalign=0), version_text)
        heading.append(self.version_label)
        header.append(heading)
        self.live = Gtk.Label(accessible_role=Gtk.AccessibleRole.STATUS)
        header.append(self.live)
        layout.append(header)
        self.warning = named(Gtk.Label(
            label=WARNING,
            visible=False, selectable=True, wrap=True, xalign=0,
            css_classes=['heading']), WARNING)
        layout.append(self.warning)
        self.search = named(Gtk.SearchEntry(hexpand=True), 'Search patches')
        self.search.set_property('placeholder-text', 'Search patches...')
        layout.append(self.search)
        self.rows = named(PatchList(selection_mode=Gtk.SelectionMode.SINGLE,
                                      activate_on_single_click=False), 'Patches')
        self.empty = Gtk.Label(selectable=True, wrap=True, justify=Gtk.Justification.CENTER)
        self.results = Gtk.Stack()
        self.results.add_child(self.rows)
        self.results.add_child(self.empty)
        for p in self.patches:
            p['internet'] = online(p)
            content = Gtk.Box(orientation=VERTICAL, spacing=4, margin_top=10, margin_bottom=10,
                              margin_start=14, margin_end=14)
            content.append(visual_label(p['name'], 'heading'))
            description = visual_label(p['description'])
            content.append(description)
            row = named(Gtk.ListBoxRow(child=content), f"{p['name']}. {p['description']}")
            row.patch = p
            row.description = description
            self.rows.append(row)
        self.rows.set_filter_func(self.visible_row)
        self.rows.connect('row-selected', lambda *_: self.refresh())
        self.rows.connect('row-activated', lambda box, row: box.select_row(row))
        layout.append(Gtk.ScrolledWindow(child=self.results, has_frame=True, vexpand=True,
                                         hscrollbar_policy=Gtk.PolicyType.NEVER))
        self.status = Gtk.Label(xalign=0, wrap=True, visible=False,
                                accessible_role=Gtk.AccessibleRole.STATUS)
        layout.append(self.status)
        footer = Gtk.Box(spacing=12, halign=Gtk.Align.END, homogeneous=True)
        self.cancel = Gtk.Button(label='Cancel')
        self.cancel.connect('clicked', self.cancel_or_close)
        footer.append(self.cancel)
        self.apply = Gtk.Button(label='Apply', sensitive=False, css_classes=['suggested-action'])
        self.apply.connect('clicked', self.apply_selected)
        footer.append(self.apply)
        layout.append(footer)
        self.search.connect('changed', self.filter_rows)
        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect('key-pressed', self.shortcuts)
        self.add_controller(keys)
        self.filter_rows(announce=False)
        self.search.set_sensitive(bool(self.system))
        (self.search if self.system else self.empty).grab_focus()
        self.startup = None
        self.starting = INSTALLED and not self.checked
        if self.starting:
            self.authorize_startup()
        else:
            self.network = Network(self.connectivity)

    def authorize_startup(self):
        self.busy = True
        self.cancel.set_sensitive(False)
        self.status.set_text('Waiting for administrator authentication…')
        self.status.set_visible(True)
        try:
            self.startup = Gio.Subprocess.new(
                ['/usr/bin/pkexec', '--disable-internal-agent', str(LIB / 'startup-helper')],
                Gio.SubprocessFlags.STDIN_PIPE | Gio.SubprocessFlags.STDOUT_PIPE)
            self.startup.get_stdout_pipe().read_bytes_async(
                1, GLib.PRIORITY_DEFAULT, None, self.startup_ready)
        except GLib.Error:
            self.startup_complete(False)

    def startup_ready(self, stream, response):
        try:
            authorized = stream.read_bytes_finish(response).get_data() == b'?'
        except GLib.Error:
            authorized = False
        self.startup_complete(authorized)

    def startup_complete(self, authorized):
        if not authorized:
            self.startup = None
            self.checked = True
            self.notify_reader('Startup authentication skipped. Automatic updates are off for this session.')
        self.network = Network(self.connectivity)

    def startup_finished(self, process, response):
        try:
            process.wait_finish(response)
            code = process.get_exit_status() if process.get_if_exited() else 1
        except GLib.Error:
            code = 1
        self.result('apt-busy' if code == os.EX_TEMPFAIL else code, '')

    def cancel_or_close(self, _):
        if self.patch_timer is None:
            self.close()
            return
        GLib.source_remove(self.patch_timer)
        self.patch_timer = None
        self.restore()
        self.notify_reader('Patch cancelled.')

    def request_close(self, _):
        if self.patch_timer is not None:
            self.cancel_or_close(None)
            return True
        if not self.busy:
            return False
        for dialog in Gtk.Window.list_toplevels():
            if dialog.get_transient_for() == self and dialog.get_visible():
                dialog.present()
                return True
        message = 'Operation in progress. Check the launch terminal for input.'
        self.status.set_text(message)
        self.status.set_visible(True)
        self.notify_reader(message)
        return True

    def check_reinstall(self):
        # dpkg may replace files without changing the version number.
        if self.busy:
            return True
        try:
            if os.path.samestat(self.launch_file, (LIB / 'main.py').stat()):
                return True
            with exclusive(DATA), exclusive(LIB):
                check_apt()
                if installed('coco-patcher'):
                    os.execl('/usr/bin/coco-patcher', 'coco-patcher')
        except (ValueError, OSError):
            # Installation or another operation may still be in progress.
            pass
        return True

    def shortcuts(self, _, key, code, state):
        row = self.get_focus()
        in_list = isinstance(row, Gtk.ListBoxRow) and row.get_parent() == self.rows
        if in_list and key in (Gdk.KEY_Left, Gdk.KEY_Right, Gdk.KEY_KP_Left, Gdk.KEY_KP_Right):
            return True
        if in_list and key in (Gdk.KEY_Up, Gdk.KEY_Down, Gdk.KEY_KP_Up, Gdk.KEY_KP_Down):
            # Modified arrows can move GTK's cursor without changing the selection.
            return bool(state & Gtk.accelerator_get_default_mod_mask())
        if (key in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_space, Gdk.KEY_KP_Space)
                and not state & Gtk.accelerator_get_default_mod_mask()):
            if in_list:
                if not self.busy and row.get_child_visible():
                    self.rows.select_row(row)
                    self.apply_selected(None)
                return True
        if state & Gdk.ModifierType.CONTROL_MASK:
            if key == Gdk.KEY_f:
                self.search.grab_focus()
                return True
            if key == Gdk.KEY_q:
                self.close()
                return True
        return False

    def notify_reader(self, text):
        # Some GTK backends have a test AT context without an announce handler.
        context = self.get_at_context() if hasattr(self, 'get_at_context') else None
        if hasattr(self, 'announce') and 'atspi' in type(context).__name__.lower():
            self.announce(text, Gtk.AccessibleAnnouncementPriority.MEDIUM)
        else:
            self.live.update_property([Gtk.AccessibleProperty.LABEL], [text])

    def visible_row(self, row):
        query = self.search.get_text().strip().casefold()
        return query in (row.patch['name'] + ' ' + row.patch['description']).casefold()

    def update_descriptions(self):
        for row in self.rows:
            if not row.patch['internet']:
                continue
            text = row.patch['description']
            if not self.connected:
                text = f'{text} {REQUIRED}'
            if row.description.get_text() != text:
                row.description.set_text(text)
                named(row, f"{row.patch['name']}. {text}")

    def filter_rows(self, *_, announce=True):
        focus = self.get_focus()
        had_focus = focus is not None and focus.is_ancestor(self.results)
        self.rows.unselect_all()
        self.rows.invalidate_filter()
        visible = [row for row in self.rows if row.get_child_visible()]
        message = 'No patches found' if self.system else UNSUPPORTED
        self.empty.set_text(message)
        named(self.empty, message)
        self.results.set_visible_child(self.rows if visible else self.empty)
        if had_focus and not self.busy:
            (visible[0] if visible else self.empty).grab_focus()
        if announce:
            self.notify_reader(f'{len(visible)} patches found' if visible else message)
        self.refresh()

    def connectivity(self, connected):
        if self.connected == connected:
            return
        first = self.connected is None
        if first and self.starting:
            self.starting = False
            self.busy = False
            self.cancel.set_sensitive(True)
        self.connected = connected
        if connected and self.warning.has_focus():
            (self.search if self.system else self.empty).grab_focus()
        self.warning.set_visible(not connected)
        self.update_descriptions()
        if not first or not connected:
            self.notify_reader('Internet connection restored' if connected else WARNING)
        self.refresh()
        self.check_update()
        if self.startup is not None:
            # Offline or locked. Discard this authorization instead of leaving
            # an idle privileged process waiting for a later reconnection.
            self.startup.get_stdin_pipe().close(None)
            self.startup = None

    def check_update(self):
        if (not (INSTALLED and self.system and self.connected) or self.checked
                or self.busy or self.update_timer is not None):
            return
        try:
            with exclusive(DATA), exclusive(LIB):
                check_apt()
        except (OSError, ValueError):
            self.wait_for_update()
            return
        self.checked = True
        self.begin(UPDATE)

    def wait_for_update(self):
        self.checked = False
        if self.update_timer is None:
            self.update_timer = GLib.timeout_add_seconds(5, self.retry_update)
        self.refresh()

    def retry_update(self):
        self.update_timer = None
        if self.get_visible() and not self.checked:
            self.check_update()
            if not self.busy:
                self.refresh()
        return False

    def refresh(self):
        if self.busy:
            return
        row = self.rows.get_selected_row()
        reason = ''
        if row:
            try:
                with exclusive(DATA), exclusive(LIB):
                    requirements(row.patch)
            except AptBusy:
                # Apply can queue this selection even while APT is locked.
                pass
            except (ValueError, OSError) as error:
                reason = str(error)
        if reason and 'Another ' in reason and not getattr(self, 'retry', None):
            self.retry = GLib.timeout_add_seconds(2, self.retry_validation)
        if row and row.patch['internet'] and self.connected is False and not reason:
            reason = 'Connect to the internet to apply ' + row.patch['name'] + '.'
        waiting = self.update_timer is not None and self.connected
        message = reason or ('Waiting for the package manager to finish before checking for updates.'
                             if waiting else '')
        if self.status.get_text() != message:
            self.status.set_text(message)
        self.status.set_visible(bool(message))
        self.apply.set_sensitive(bool(self.system and row and not reason
                                      and (self.connected or not row.patch['internet'])))

    def retry_validation(self):
        self.retry = None
        self.refresh()
        return False

    def apply_selected(self, _):
        if self.apply.get_sensitive():
            self.begin(self.rows.get_selected_row().patch)

    def begin(self, patch):
        self.busy = True
        self.patch = patch
        self.cancel.set_sensitive(False)
        self.apply.set_sensitive(False)
        if patch is not UPDATE:
            for widget in (self.search, self.rows):
                widget.set_sensitive(False)
            if patch.get('apt'):
                self.retry_patch()
                return
        self.start_execution()

    def start_execution(self):
        patch = self.patch
        text = ('Checking for Coco-Patcher updates…' if patch is UPDATE
                else 'Running ' + patch['name'] + '…')
        if patch.get('interactive'):
            text += ' Check the launch terminal for input.'
        self.status.set_text(text)
        self.status.set_visible(True)
        self.notify_reader(text)
        # The startup check was triggered by a successful connectivity probe.
        if patch is not UPDATE and online(patch):
            self.network.check(self.run_patch)
        else:
            self.run_patch(True)

    def wait_for_apt(self):
        message = 'Waiting for the package manager to finish. Press Cancel to stop waiting.'
        self.status.set_text(message)
        self.status.set_visible(True)
        self.cancel.set_sensitive(True)
        self.present()
        self.cancel.grab_focus()
        self.notify_reader(message)
        self.patch_timer = GLib.timeout_add_seconds(5, self.retry_patch)

    def retry_patch(self):
        try:
            check_apt()
        except AptBusy:
            if self.patch_timer is None:
                self.wait_for_apt()
            return True
        except OSError as error:
            self.patch_timer = None
            self.cancel.set_sensitive(False)
            self.result(1, str(error))
            return False
        self.patch_timer = None
        self.cancel.set_sensitive(False)
        self.start_execution()
        return False

    def run_patch(self, ready):
        if not ready:
            self.result(1, 'No internet connection. Reconnect and try again.')
            return
        try:
            if self.patch is UPDATE and self.startup is not None:
                process, self.startup = self.startup, None
                process.get_stdin_pipe().write_all(b'Y', None)
                process.get_stdin_pipe().close(None)
                process.wait_async(None, self.startup_finished)
                return
            process = Gio.Subprocess.new([sys.executable, str(LIB / 'terminal.py'),
                                          self.patch['id']],
                                         Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDIN_INHERIT)
            process.communicate_utf8_async(None, None, self.finished)
        except GLib.Error as error:
            self.result(1, error.message)

    def finished(self, process, response):
        try:
            _, output, _ = process.communicate_utf8_finish(response)
            code, details = json.loads(output)
        except (GLib.Error, ValueError, TypeError):
            code, details = 1, 'The execution worker stopped unexpectedly.'
        # A lock can appear during the network probe or Polkit prompt.
        if code == 'apt-busy' and self.patch is not UPDATE:
            self.wait_for_apt()
            return
        self.result(code, details)

    def result(self, code, details):
        self.status.set_visible(False)
        if self.patch is UPDATE:
            self.busy = False
            self.cancel.set_sensitive(True)
            if code == 'apt-busy':
                self.wait_for_update()
                return
            if code:
                message = ('Update cancelled.' if code == 126 else
                           'Could not update Coco-Patcher. Continuing with the installed version.')
            else:
                version = package_version()
                message = 'Coco-Patcher is up to date.'
                if version != self.version:
                    try:
                        os.execle('/usr/bin/coco-patcher', 'coco-patcher',
                                  dict(os.environ, COCO_PATCHER_UPDATED=version))
                    except OSError:
                        message = 'Restart Coco-Patcher to load the update.'
            self.refresh()
            self.notify_reader(message)
            if self.status.get_visible():
                message += ' ' + self.status.get_text()
            self.status.set_text(message)
            self.status.set_visible(True)
            return
        acknowledge(self, self.patch, code, details, self.restore)

    def restore(self):
        self.present()
        self.busy = False
        for widget in (self.search, self.rows, self.cancel):
            widget.set_sensitive(True)
        self.refresh()
        (self.rows.get_selected_row() or self.search).grab_focus()
        # An offline patch may have been running when connectivity returned.
        self.check_update()


if __name__ == '__main__':
    if not os.geteuid():
        sys.exit('Launch Coco-Patcher as your normal desktop user.')
    GLib.set_prgname(APP_ID)
    Gtk.Window.set_default_icon_name(APP_ID)
    app = Gtk.Application(application_id=APP_ID)
    def activate(app):
        windows = app.get_windows()
        result = next((w for w in windows if w.get_modal()), None)
        (result or app.get_active_window() or (windows[0] if windows else Window(app))).present()

    app.connect('activate', activate)
    sys.exit(app.run())
