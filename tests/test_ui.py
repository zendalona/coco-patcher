"""Run with a display. No patch or network action is allowed in this suite."""
import os
import unittest
from unittest.mock import Mock, patch
from catalog import AptBusy
from main import Window, Gtk, Gdk, GLib
from dialogs import acknowledge


def drain():
    context = GLib.MainContext.default()
    while context.pending():
        context.iteration(False)


@unittest.skipUnless(Gdk.Display.get_default(), 'GTK display required')
class Browser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = Gtk.Application()
        cls.app.register(None)

    def setUp(self):
        # Real package managers may be running on the test machine.
        for target in ('catalog.check_apt', 'main.check_apt'):
            mock = patch(target)
            mock.start()
            self.addCleanup(mock.stop)
        with patch('main.Network'), patch('main.INSTALLED', False):
            self.win = Window(self.app)
        self.win.present()
        drain()

    def tearDown(self):
        self.win.destroy()

    def test_all_patches_visible_before_network_result(self):
        w = self.win
        self.assertIsNone(w.connected)
        self.assertIs(w.results.get_visible_child(), w.rows)
        self.assertTrue(w.patches)
        self.assertEqual([row.patch for row in w.rows if row.get_child_visible()], w.patches)
        self.assertTrue(all(row.get_header() is None for row in w.rows))

    def test_unsupported_system_focuses_warning_and_blocks_apply(self):
        with patch('main.Network'), patch('main.INSTALLED', False), \
                patch('main.system_version', return_value=('', '')):
            w = Window(self.app)
        self.addCleanup(w.destroy)
        w.present()
        drain()
        for state in (False, True):
            w.connectivity(state)
            self.assertEqual(w.results.get_visible_child(), w.empty)
            self.assertEqual(w.get_focus(), w.empty)
            self.assertIn('Patches are unavailable', w.empty.get_text())
            self.assertIn('22.04, 24.04, 26.04', w.empty.get_text())
            self.assertFalse(w.apply.get_sensitive())

    def test_offline_and_reconnect(self):
        w = self.win
        w.connectivity(False)
        self.assertTrue(w.warning.get_visible())
        self.assertIn('Some patches require an internet connection', w.warning.get_text())
        self.assertEqual(len(list(w.rows)), len(w.patches))
        for row in w.rows:
            self.assertTrue(row.get_child_visible())
            self.assertEqual('Internet required.' in row.description.get_text(), row.patch['internet'])
        w.connectivity(True)
        self.assertFalse(w.warning.get_visible())
        self.assertTrue(all(row.description.get_text() == row.patch['description'] for row in w.rows))

    def test_filter_and_accessibility(self):
        w = self.win
        w.connectivity(True)
        w.search.set_text('optical')
        w.filter_rows()
        rows = [r for r in w.rows if r.get_child_visible() and isinstance(r, Gtk.ListBoxRow)]
        self.assertEqual([r.patch['id'] for r in rows], ['lios'])
        w.rows.select_row(rows[0])
        self.assertTrue(w.apply.get_sensitive())
        w.connectivity(False)
        self.assertFalse(w.apply.get_sensitive())
        w.search.set_text('xyz-no-results')
        w.filter_rows()
        self.assertIsNone(w.rows.get_selected_row())
        self.assertTrue(w.shortcuts(None, Gdk.KEY_f, 0, Gdk.ModifierType.CONTROL_MASK))
        self.assertEqual(w.status.get_accessible_role(), Gtk.AccessibleRole.STATUS)

    def test_tab_preserves_patch_for_apply(self):
        w = self.win
        w.connectivity(True)
        row = next(r for r in w.rows if r.patch['id'] == 'lios')
        row.grab_focus()
        w.rows.select_row(row)
        for direction, target in [(Gtk.DirectionType.TAB_FORWARD, w.cancel),
                                  (Gtk.DirectionType.TAB_FORWARD, w.apply),
                                  (Gtk.DirectionType.TAB_BACKWARD, w.cancel),
                                  (Gtk.DirectionType.TAB_BACKWARD, row)]:
            self.assertTrue(w.child_focus(direction))
            self.assertEqual(w.get_focus(), target)
            self.assertEqual(w.rows.get_selected_row(), row)
        with patch.object(w, 'begin') as begin:
            w.apply.emit('clicked')
            begin.assert_called_once_with(row.patch)
        w.child_focus(Gtk.DirectionType.DOWN)
        self.assertNotEqual(w.get_focus(), row)
        self.assertEqual(w.get_focus(), w.rows.get_selected_row())

    def test_enter_toggles_error_details(self):
        w = self.win
        w.patch = w.patches[0]
        w.result(1, 'Test')
        drain()
        dialog = next(d for d in Gtk.Window.list_toplevels() if d.get_transient_for() == w)
        self.addCleanup(dialog.destroy)
        expander = next(c for c in dialog.get_child() if isinstance(c, Gtk.Expander))
        expander.grab_focus()
        keys = next(c for c in dialog.observe_controllers() if isinstance(c, Gtk.EventControllerKey)
                    and c.get_propagation_phase() == Gtk.PropagationPhase.CAPTURE)
        for key, expanded in [(Gdk.KEY_Return, True), (Gdk.KEY_KP_Enter, False)]:
            self.assertTrue(keys.emit('key-pressed', key, 0, Gdk.ModifierType(0)))
            self.assertEqual(expander.get_expanded(), expanded)
            self.assertTrue(dialog.get_visible())

    def test_error_details_first_focus_starts_at_top(self):
        w = self.win
        w.patch = w.patches[0]
        w.result(1, '\n'.join(f'Error: diagnostic line {i}' for i in range(20)))
        drain()
        dialog = next(d for d in Gtk.Window.list_toplevels() if d.get_transient_for() == w)
        self.addCleanup(dialog.destroy)
        expander = next(c for c in dialog.get_child() if isinstance(c, Gtk.Expander))
        expander.grab_focus()
        expander.set_expanded(True)
        drain()
        scroll = expander.get_child()
        view = scroll.get_child()
        self.assertTrue(dialog.child_focus(Gtk.DirectionType.TAB_FORWARD))
        drain()
        self.assertEqual(dialog.get_focus(), view)
        buffer = view.get_buffer()
        self.assertGreater(buffer.get_line_count(), 20)
        self.assertEqual(buffer.get_iter_at_mark(buffer.get_insert()).get_offset(), 0)
        self.assertEqual(scroll.get_vadjustment().get_value(), 0)

    def test_navigation_keys(self):
        w = self.win
        w.connectivity(True)
        row = next(r for r in w.rows if r.patch['id'] == 'lios')
        row.grab_focus()
        w.rows.select_row(row)
        self.assertTrue(w.shortcuts(None, Gdk.KEY_Down, 0, Gdk.ModifierType.CONTROL_MASK))
        self.assertFalse(w.shortcuts(None, Gdk.KEY_Down, 0, 0))
        for step in (Gtk.MovementStep.BUFFER_ENDS, Gtk.MovementStep.PAGES):
            for count in (-1, 1):
                w.rows.emit('move-cursor', step, count, False, False)
                self.assertEqual(w.get_focus(), row)
                self.assertEqual(w.rows.get_selected_row(), row)
        w.rows.emit('move-cursor', Gtk.MovementStep.DISPLAY_LINES, 1, False, False)
        self.assertNotEqual(w.get_focus(), row)
        self.assertEqual(w.get_focus(), w.rows.get_selected_row())

    def test_apply_from_focused_row(self):
        w = self.win
        w.connectivity(True)
        row = next(r for r in w.rows if r.patch['id'] == 'lios')
        row.grab_focus()
        with patch.object(w, 'begin') as begin:
            for key in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_space, Gdk.KEY_KP_Space):
                w.rows.unselect_all()
                self.assertTrue(w.shortcuts(None, key, 0, 0))
                begin.assert_called_once_with(row.patch)
                begin.reset_mock()
            self.assertFalse(w.shortcuts(None, Gdk.KEY_space, 0, Gdk.ModifierType.CONTROL_MASK))
            w.busy = True
            self.assertTrue(w.shortcuts(None, Gdk.KEY_Return, 0, 0))
            w.busy = False
            w.connectivity(False)
            for key in (Gdk.KEY_Return, Gdk.KEY_space):
                self.assertTrue(w.shortcuts(None, key, 0, 0))
            w.connectivity(True)
            w.search.grab_focus()
            for key in (Gdk.KEY_Return, Gdk.KEY_space):
                self.assertFalse(w.shortcuts(None, key, 0, 0))
            begin.assert_not_called()

    def test_dialog_and_focus(self):
        w = self.win
        w.connectivity(False)
        row = next(r for r in w.rows if isinstance(r, Gtk.ListBoxRow) and r.patch['id']=='safe-graphics')
        w.rows.select_row(row)
        for code in (0, 1, 126, 127):
            w.busy = True
            w.close()
            self.assertTrue(w.get_visible())
            w.patch = row.patch
            w.result(code, 'Test')
            drain()
            dialog = next(d for d in Gtk.Window.list_toplevels() if d.get_transient_for()==w)
            self.assertTrue(dialog.get_modal())
            self.assertEqual(dialog.get_accessible_role(), Gtk.AccessibleRole.ALERT_DIALOG)
            self.assertEqual(dialog.get_default_widget(), dialog.get_focus())
            body = dialog.get_child().get_first_child().get_next_sibling()
            self.assertTrue(body.get_selectable())
            self.assertIn(row.patch['name'], body.get_text())
            if not code:
                self.assertIn('Restart your computer', body.get_text())
            self.assertEqual(dialog.get_focus().get_label(), 'Close' if code else 'OK')
            dialog.close()
            drain()
            self.assertEqual(w.get_focus(), row)
            self.assertFalse(w.busy)

    def test_voice_failures(self):
        w = self.win
        w.patch = next(p for p in w.patches if p['id'] == 'hear2read')
        for prefix, title in [('', 'Patch Failed'),
                              ('Partial installation. ', 'Installation Partially Completed')]:
            w.result(1, f'ERROR: {prefix}Missing voices: Malayalam')
            drain()
            dialog = next(d for d in Gtk.Window.list_toplevels() if d.get_transient_for() == w)
            self.assertEqual(dialog.get_title(), title)
            self.assertIn('Malayalam', dialog.get_child().get_first_child().get_next_sibling().get_text())
            dialog.close()
            drain()

    def test_package_acknowledgements(self):
        w = self.win
        w.connectivity(True)
        row = next(r for r in w.rows if r.patch['id'] == 'chrome')
        w.rows.select_row(row)
        for result, title in [('install', 'Installation Completed'), ('update', 'Update Completed'),
                              ('current', 'Already Up to Date'), ('unchanged', 'Already Installed')]:
            w.busy = True
            w.patch = row.patch
            w.result(0, result)
            drain()
            dialog = next(d for d in Gtk.Window.list_toplevels() if d.get_transient_for() == w)
            self.assertEqual(dialog.get_title(), title)
            self.assertEqual(dialog.get_focus().get_label(), 'OK')
            if result == 'current':
                body = dialog.get_child().get_first_child().get_next_sibling()
                self.assertEqual(body.get_text(), 'Google Chrome is already at the latest available version.')
            dialog.close()
            drain()
            self.assertEqual(w.get_focus(), row)

    def test_theme_and_scale(self):
        settings = Gtk.Settings.get_default()
        theme = settings.get_property('gtk-theme-name')
        dpi = settings.get_property('gtk-xft-dpi')
        try:
            settings.set_property('gtk-theme-name', 'HighContrast')
            settings.set_property('gtk-xft-dpi', 192*1024)
            self.win.connectivity(True)
            drain()
            self.assertTrue(self.win.search.get_mapped())
            self.assertTrue(self.win.apply.get_mapped())
        finally:
            settings.set_property('gtk-theme-name', theme)
            settings.set_property('gtk-xft-dpi', dpi)

    def test_patch_waits_for_apt_then_resumes_once(self):
        w = self.win
        w.connectivity(True)
        row = next(r for r in w.rows if r.patch['id'] == 'lios')
        with patch('catalog.check_apt', side_effect=AptBusy), \
                patch('main.check_apt', side_effect=[AptBusy(), AptBusy(), None]), \
                patch('main.GLib.timeout_add_seconds', return_value=42) as timer, \
                patch.object(w, 'run_patch') as run:
            w.rows.select_row(row)
            self.assertTrue(w.apply.get_sensitive())
            w.apply_selected(None)
            self.assertTrue(w.busy)
            self.assertTrue(w.cancel.get_sensitive())
            self.assertFalse(w.apply.get_sensitive())
            self.assertIn('Waiting for the package manager', w.status.get_text())
            self.assertTrue(w.retry_patch())
            timer.assert_called_once_with(5, w.retry_patch)
            w.network.check.assert_not_called()
            self.assertFalse(w.retry_patch())
            self.assertIsNone(w.patch_timer)
            self.assertFalse(w.cancel.get_sensitive())
            self.assertIs(w.patch, row.patch)
            w.network.check.assert_called_once_with(run)
            w.network.check.call_args.args[0](True)
            run.assert_called_once_with(True)

    def test_late_apt_lock_and_cancel(self):
        w = self.win
        w.connectivity(True)
        row = next(r for r in w.rows if r.patch['id'] == 'lios')
        w.rows.select_row(row)
        w.apply_selected(None)
        w.hide()
        process = Mock()
        process.communicate_utf8_finish.return_value = (True, '["apt-busy", "locked"]', '')
        with patch('main.acknowledge') as dialog:
            w.finished(process, None)
            drain()
            timer = w.patch_timer
            self.assertIsNotNone(timer)
            self.assertTrue(w.get_visible())
            self.assertEqual(w.get_focus(), w.cancel)
            w.cancel.emit('clicked')
            drain()
            self.assertIsNone(GLib.MainContext.default().find_source_by_id(timer))
            self.assertFalse(w.busy)
            self.assertEqual(w.get_focus(), row)
            self.assertTrue(w.apply.get_sensitive())
            dialog.assert_not_called()

    def test_visible_execution_and_offline_reason(self):
        w = self.win
        w.connectivity(False)
        row = next(r for r in w.rows if r.patch['id'] == 'lios')
        w.rows.select_row(row)
        self.assertFalse(w.apply.get_sensitive())
        self.assertTrue(w.status.get_visible())
        self.assertIn('internet', w.status.get_text())
        w.connectivity(True)
        self.assertFalse(w.status.get_visible())
        with patch('main.Gio.Subprocess.new') as spawn:
            w.apply_selected(None)
            w.run_patch(True)
            spawn.assert_called_once()
            self.assertTrue(w.get_visible())
            self.assertTrue(w.status.get_visible())
            self.assertIn('Running LIOS', w.status.get_text())
            self.assertFalse(w.apply.get_sensitive())
            self.assertFalse(w.rows.get_sensitive())
            self.assertFalse(w.search.get_sensitive())

    def test_safe_failure_summary(self):
        w = self.win
        w.patch = w.patches[0]
        for code, expected in [(100, 'E: Repository unavailable'), (125, 'terminal disconnected')]:
            w.result(code, 'Error: PIN: 123456\nW: Warning\nE: Repository unavailable')
            drain()
            dialog = next(d for d in Gtk.Window.list_toplevels() if d.get_transient_for() == w)
            message = dialog.get_child().get_first_child().get_next_sibling().get_text()
            self.assertIn(expected, message)
            self.assertNotIn('123456', message)
            dialog.close()
            drain()

    def test_run_validation(self):
        w = self.win
        w.connectivity(True)
        row = next(r for r in w.rows if isinstance(r, Gtk.ListBoxRow) and r.patch['id']=='lios')
        w.rows.select_row(row)
        w.apply_selected(None)
        self.assertTrue(w.busy)
        self.assertFalse(w.apply.get_sensitive())
        w.network.check.assert_called_once()
        with patch.object(w, 'result') as result:
            w.network.check.call_args.args[0](False)
            self.assertEqual(result.call_args.args[0], 1)

    def test_version_and_warning_keyboard_access(self):
        w = self.win
        w.connectivity(False)
        loop = GLib.MainLoop()
        GLib.timeout_add(120, loop.quit)
        loop.run()
        # A headless Broadway session may not deliver another layout frame.
        if not w.warning.get_height():
            w.get_child().allocate(w.get_width(), w.get_height(), -1, None)
        self.assertTrue(w.search.is_ancestor(w) and w.get_focus().is_ancestor(w.search))
        self.assertTrue(w.child_focus(Gtk.DirectionType.TAB_BACKWARD))
        self.assertEqual(w.get_focus().get_text(), w.warning.get_text())
        self.assertTrue(w.child_focus(Gtk.DirectionType.TAB_BACKWARD))
        self.assertEqual(w.get_focus(), w.version_label)
        self.assertIn(w.version, w.version_label.get_text())

    def test_offline_results_and_recovery(self):
        w = self.win
        w.connectivity(True)
        w.search.set_text('optical')
        row = next(r for r in w.rows if r.get_child_visible())
        row.grab_focus()
        w.rows.select_row(row)
        w.connectivity(False)
        drain()
        self.assertEqual(w.rows.get_selected_row(), row)
        self.assertFalse(w.apply.get_sensitive())
        self.assertTrue(row.get_child_visible())
        self.assertIn('Internet required.', row.description.get_text())
        self.assertEqual(w.get_focus(), row)
        w.connectivity(True)
        self.assertTrue(w.apply.get_sensitive())
        self.assertEqual(w.get_focus(), row)
        w.search.set_text('')
        w.connectivity(False)
        safe = next(r for r in w.rows if r.patch['id'] == 'safe-graphics')
        w.rows.select_row(safe)
        self.assertTrue(w.apply.get_sensitive())
        self.assertNotIn('Internet required.', safe.description.get_text())
        self.assertTrue(all(r.get_child_visible() for r in w.rows))

    def test_same_version_reinstall_waits_for_idle(self):
        from main import LIB
        w = self.win
        w.launch_file = (LIB / 'main.py').stat()
        with patch('main.os.execl') as restart, patch('main.check_apt') as check, \
                patch('main.installed', return_value=True):
            w.check_reinstall()
            restart.assert_not_called()
            w.launch_file = (LIB / 'catalog.py').stat()
            w.busy = True
            w.check_reinstall()
            restart.assert_not_called()
            w.busy = False
            check.side_effect = ValueError('Still installing')
            w.check_reinstall()
            restart.assert_not_called()
            check.side_effect = None
            w.check_reinstall()
            restart.assert_called_once_with('/usr/bin/coco-patcher', 'coco-patcher')

    def test_authorized_check_once_per_launch(self):
        from main import UPDATE
        w = self.win
        with patch('main.INSTALLED', True), patch.object(w, 'run_patch') as run, \
                patch('main.package_version', return_value=w.version), patch('main.acknowledge') as dialog:
            w.connectivity(False)
            run.assert_not_called()
            w.connectivity(True)
            run.assert_called_once_with(True)
            self.assertIs(w.patch, UPDATE)
            self.assertTrue(w.search.get_sensitive())
            self.assertFalse(w.apply.get_sensitive())
            w.result(0, '')
            dialog.assert_not_called()
            self.assertFalse(w.busy)
            self.assertTrue(w.cancel.get_sensitive())
            w.connectivity(False)
            w.connectivity(True)
            run.assert_called_once()

    def test_update_after_offline_patch_and_cancellation(self):
        w = self.win
        w.busy = True
        with patch('main.INSTALLED', True), patch.object(w, 'run_patch') as run:
            w.connectivity(True)
            run.assert_not_called()
            w.restore()
            run.assert_called_once_with(True)
            with patch('main.acknowledge') as dialog:
                w.result(126, '')
                dialog.assert_not_called()
                self.assertIn('cancelled', w.status.get_text())
            self.assertFalse(w.busy)
            self.assertTrue(w.cancel.get_sensitive())
            run.assert_called_once()

    def test_no_second_prompt_after_upgrade_restart(self):
        with patch('main.Network'), patch('main.package_version', return_value='3.0.2'), \
                patch.dict('os.environ', COCO_PATCHER_UPDATED='3.0.2'), patch('main.INSTALLED', True):
            w = Window(self.app)
            try:
                with patch.object(w, 'begin') as begin:
                    w.connectivity(True)
                    begin.assert_not_called()
            finally:
                w.destroy()

    def test_late_update_lock_retries_both_paths(self):
        from main import UPDATE
        w = self.win
        w.connectivity(True)
        for startup in (True, False):
            w.patch = UPDATE
            w.checked = w.busy = True
            process = Mock()
            with patch('main.INSTALLED', True), patch.object(w, 'begin') as begin, \
                    patch('main.GLib.timeout_add_seconds', return_value=42) as timer:
                if startup:
                    process.get_exit_status.return_value = os.EX_TEMPFAIL
                    w.startup_finished(process, None)
                else:
                    process.communicate_utf8_finish.return_value = (True, '["apt-busy", "locked"]', '')
                    w.finished(process, None)
                self.assertFalse(w.busy)
                self.assertFalse(w.checked)
                self.assertIn('Waiting for the package manager', w.status.get_text())
                w.check_update()
                timer.assert_called_once_with(5, w.retry_update)
                begin.assert_not_called()
                w.retry_update()
                begin.assert_called_once_with(UPDATE)
                self.assertTrue(w.checked)

    def test_startup_waits_for_synaptic(self):
        w = self.win
        with patch('main.INSTALLED', True), patch.object(w, 'run_patch') as run, \
                patch('main.check_apt', side_effect=ValueError('Locked')) as lock, \
                patch('main.GLib.timeout_add_seconds') as timer:
            w.connectivity(True)
            w.check_update()
            timer.assert_called_once_with(5, w.retry_update)
            self.assertFalse(w.busy)
            self.assertFalse(w.checked)
            self.assertTrue(w.cancel.get_sensitive())
            run.assert_not_called()
            lock.side_effect = None
            w.retry_update()
            run.assert_called_once_with(True)
            self.assertTrue(w.checked)

    def test_fresh_launch_authenticates_before_network(self):
        for online in (False, True):
            with patch('main.INSTALLED', True), patch('main.Gio.Subprocess.new') as spawn, \
                    patch('main.Network') as network, patch('main.acknowledge') as dialog:
                w = Window(self.app)
                try:
                    spawn.assert_called_once()
                    self.assertTrue(spawn.call_args.args[0][-1].endswith('/startup-helper'))
                    network.assert_not_called()
                    w.startup_complete(True)
                    network.assert_called_once()
                    w.connectivity(online)
                    pipe = spawn.return_value.get_stdin_pipe.return_value
                    if online:
                        pipe.write_all.assert_called_once_with(b'Y', None)
                        self.assertTrue(w.busy)
                    else:
                        pipe.write_all.assert_not_called()
                        self.assertTrue(w.warning.get_visible())
                        self.assertFalse(w.busy)
                    pipe.close.assert_called_once()
                    dialog.assert_not_called()
                finally:
                    w.destroy()

    def test_silent_restart_after_upgrade(self):
        from main import UPDATE
        w = self.win
        w.patch = UPDATE
        w.version = '3.0.1'
        with patch('main.package_version', return_value='3.0.2'), patch('main.os.execle') as restart, \
                patch('main.acknowledge') as dialog:
            w.result(0, '')
            restart.assert_called_once()
            self.assertEqual(restart.call_args.args[-1]['COCO_PATCHER_UPDATED'], '3.0.2')
            dialog.assert_not_called()

    def test_startup_process_pipe(self):
        import sys
        from gi.repository import Gio
        spawn = Gio.Subprocess.new
        # A nonprivileged process exercises the same ready byte, EOF and exit handling.
        def fixture(args, flags):
            program = "import os; os.write(1,b'?'); assert os.read(0,1)==b'Y'"
            return spawn([sys.executable, '-c', program], flags)
        with patch('main.INSTALLED', True), patch('main.Gio.Subprocess.new', side_effect=fixture), \
                patch('main.Network') as network, patch('main.acknowledge') as dialog:
            network.side_effect = lambda callback: GLib.idle_add(callback, True)
            w = Window(self.app)
            try:
                loop = GLib.MainLoop()
                def done():
                    if not w.busy:
                        loop.quit()
                    return w.busy
                timeout = GLib.timeout_add_seconds(4, loop.quit)
                GLib.timeout_add(20, done)
                loop.run()
                self.assertFalse(w.busy)
                GLib.source_remove(timeout)
                self.assertTrue(w.status.get_visible())
                self.assertIn('up to date', w.status.get_text())
                self.assertTrue(w.checked)
                dialog.assert_not_called()
            finally:
                w.destroy()
