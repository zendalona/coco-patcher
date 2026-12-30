import gi
gi.require_version("Gtk", "4.0")
from datetime import datetime
from gi.repository import Gtk, Gio, GLib, Gdk

from diagnostics import failure_reason, safe_details


def report(version, system, patch, code, details):
    details = safe_details(details)
    now = datetime.now().astimezone()
    return (f'Coco-Patcher {version}\nOS: {system}\nPatch: {patch["name"]} ({patch["id"]})\n'
            f'Date: {now.isoformat(timespec="seconds")}\nExit code: {code}\n{details}')


def save(parent, text):
    chooser = Gtk.FileChooserNative(title='Save Error Report', transient_for=parent,
                                    modal=True, action=Gtk.FileChooserAction.SAVE,
                                    accept_label='Save', cancel_label='Cancel')
    chooser.set_current_name(datetime.now().strftime('coco-patcher-error-%Y-%m-%d-%H-%M.txt'))

    def response(dialog, result):
        saved = False
        if result == Gtk.ResponseType.ACCEPT:
            target = dialog.get_file()
            try:
                saved, _ = target.replace_contents(text.encode(), None, False, Gio.FileCreateFlags.PRIVATE, None)
            except GLib.Error as error:
                alert = Gtk.MessageDialog(transient_for=parent, modal=True,
                                          buttons=Gtk.ButtonsType.CLOSE, text='Unable to save report',
                                          secondary_text=error.message)
                alert.connect('response', lambda d, _: d.destroy())
                alert.present()
        dialog.destroy()
        parent.chooser = None
        if saved:
            parent.close()

    parent.chooser = chooser
    chooser.connect('response', response)
    chooser.show()


def acknowledge(parent, patch, code, details, done):
    name = patch['name']
    if code:
        title = 'Patch Failed'
        details = safe_details(details)
        reason = failure_reason(code, details)
        if patch['id'] == 'hear2read':
            for line in details.splitlines():
                if line.startswith('ERROR: Partial installation. Missing voices:'):
                    title = 'Installation Partially Completed'
                    reason = line.removeprefix('ERROR: Partial installation. ')
                    break
                if line.startswith('ERROR: Missing voices:'):
                    reason = line.removeprefix('ERROR: ')
        message = f'{name}\n{reason}'
    elif details == 'current':
        title = 'Already Up to Date'
        message = f'{name} is already at the latest available version.'
    elif details == 'unchanged':
        title = 'Already Installed'
        message = f'{name} is already installed. The version has not changed.'
    else:
        operation = details if details in ('install', 'update', 'applied') else patch['operation']
        title, action = {'install': ('Installation Completed', 'installed'),
                         'update': ('Update Completed', 'updated')}.get(
                             operation, ('Patch Applied Successfully', 'applied'))
        message = f'{name} has been {action} successfully.'
        if patch['requires_restart']:
            message += '\nRestart your computer for the changes to take effect.'
    dialog = Gtk.Window(title=title, transient_for=parent, modal=True, default_width=440,
                        application=parent.get_application(), destroy_with_parent=True,
                        accessible_role=Gtk.AccessibleRole.ALERT_DIALOG)
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16,
                  margin_start=24, margin_end=24, margin_top=24, margin_bottom=24)
    dialog.set_child(box)
    box.append(Gtk.Label(label=title, css_classes=['title-2'], wrap=True, xalign=0,
                         accessible_role=Gtk.AccessibleRole.HEADING))
    box.append(Gtk.Label(label=message, wrap=True, xalign=0, selectable=True))
    dialog.update_property([Gtk.AccessibleProperty.DESCRIPTION], [message])
    buttons = Gtk.Box(spacing=12, halign=Gtk.Align.END)
    if code:
        text = report(parent.version, parent.system, patch, code, details or reason)
        expander = Gtk.Expander(label='Error Details', receives_default=True)
        view = Gtk.TextView(editable=False, wrap_mode=Gtk.WrapMode.WORD_CHAR)
        buffer = view.get_buffer()
        buffer.set_text(text)
        # Start keyboard and screen reader navigation at the report heading.
        buffer.place_cursor(buffer.get_start_iter())
        view.update_property([Gtk.AccessibleProperty.LABEL], ['Error details'])
        expander.set_child(Gtk.ScrolledWindow(child=view, min_content_height=155, vexpand=True))
        box.append(expander)
        export = Gtk.Button(label='Save to File')
        export.connect('clicked', lambda _: save(dialog, text))
        buttons.append(export)
    ok = Gtk.Button(label='Close' if code else 'OK', css_classes=['suggested-action'])
    buttons.append(ok)
    box.append(buttons)
    ok.connect('clicked', lambda _: dialog.close())

    def handle_key(_, key, keycode, state):
        if key == Gdk.KEY_Escape:
            dialog.close()
            return True
        if code and key in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and expander.has_focus():
            expander.set_expanded(not expander.get_expanded())
            return True
        return False

    keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
    keys.connect('key-pressed', handle_key)
    dialog.add_controller(keys)
    dialog.connect('close-request', lambda _: GLib.idle_add(done) and False)
    dialog.set_default_widget(ok)
    dialog.set_focus(ok)

    def announce_result(window, _):
        if not window.is_active():
            return
        window.disconnect(activation)
        # Let the initial focus event finish before sending the result once.
        def speak():
            if window.is_active() and window.get_focus() == ok:
                context = window.get_at_context() if hasattr(window, 'get_at_context') else None
                if hasattr(window, 'announce') and 'atspi' in type(context).__name__.lower():
                    window.announce(f'{title}. {message}', Gtk.AccessibleAnnouncementPriority.HIGH)
            return False

        GLib.idle_add(speak)

    activation = dialog.connect('notify::is-active', announce_result)
    dialog.present()
