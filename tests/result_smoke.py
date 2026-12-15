"""Check result focus and descriptions over AT-SPI without applying patches."""
import os
import subprocess
import sys
import time
import gi

gi.require_version('Atspi', '2.0')
from gi.repository import Atspi, GLib


def fixture(code):
    from unittest.mock import patch
    from main import Window, Gtk
    app = Gtk.Application()
    app.register(None)
    with patch('main.Network'):
        window = Window(app)
    window.present()
    window.busy = True
    window.patch = dict(name='Example Patch', id='example', operation='fix', requires_restart=True)
    loop = GLib.MainLoop()
    GLib.timeout_add(300, window.hide)
    GLib.timeout_add(750, window.result, code, 'Example error')
    GLib.timeout_add_seconds(9, loop.quit)
    loop.run()


def nodes(node):
    yield node
    for i in range(node.get_child_count()):
        child = node.get_child_at_index(i)
        if child:
            yield from nodes(child)


def verify(code):
    desktop = Atspi.get_desktop(0)
    title = 'Patch Failed' if code else 'Patch Applied Successfully'
    text = 'Authentication was cancelled.' if code else 'Restart your computer'
    button = 'Close' if code else 'OK'
    with subprocess.Popen([sys.executable, __file__, str(code)],
                          env=dict(os.environ, GTK_A11Y='atspi')) as process:
        messages = []

        def announced(event, *_):
            if event.source and event.source.get_process_id() == process.pid:
                messages.append(event.any_data)

        listener = Atspi.EventListener.new(announced, None)
        listener.register('object:announcement')
        try:
            context = GLib.MainContext.default()
            for _ in range(28):
                time.sleep(.12)
                while context.pending():
                    context.iteration(False)
                for i in range(desktop.get_child_count()):
                    app = desktop.get_child_at_index(i)
                    if not app or app.get_process_id() != process.pid:
                        continue
                    for dialog in nodes(app):
                        if dialog.get_name() != title or text not in dialog.get_description():
                            continue
                        for item in nodes(dialog):
                            if item.get_name() == button and item.get_state_set().contains(Atspi.StateType.FOCUSED):
                                assert 'Example Patch' in dialog.get_description()
                                assert not item.get_description(), item.get_description()
                                if not messages:
                                    continue
                                assert messages == [f'{title}. {dialog.get_description()}'], messages
                                print(button, messages[0])
                                assert item.do_action(0)
                                time.sleep(.35)
                                assert any(n.get_role() == Atspi.Role.ENTRY and
                                           n.get_state_set().contains(Atspi.StateType.FOCUSED)
                                           for n in nodes(app)), 'Browser focus was not restored'
                                return
            raise AssertionError(f'{title} did not expose a focused result button and one dialog announcement')
        finally:
            listener.deregister('object:announcement')
            process.terminate()


if __name__ == '__main__':
    if len(sys.argv) > 1:
        fixture(int(sys.argv[1]))
    else:
        verify(0)
        verify(126)
