import json
import os
import socket
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

import catalog
import execution
import outcomes
import terminal
from dialogs import report
from network import Network


ADMIN_PATCHES = {'chrome', 'lios', 'snap-store', 'theeram', 'teamviewer',
                 'wine', 'braille', 'snakes-and-ladders', 'maths-tutor', 'safe-graphics'}


class Catalog(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        folder = self.base / 'general'
        folder.mkdir()
        self.script = folder / 'demo.sh'
        self.script.write_text('exit 0')
        self.file = folder / 'demo.json'
        self.p = dict(schema_version=1, id='demo', name='Demo', description='Test script',
                      script='demo.sh', network='none', privilege='user', operation='fix',
                      interactive=False, requires_restart=False, supported_versions=['22.04'])
        self.file.write_text(json.dumps(self.p))

    def load(self):
        return catalog.discover(self.base, False, ('22.04', '22.04.01'))

    def test_package_results(self):
        p = dict(id='braille', operation='update', packages=['libbraille-input', 'ibus-braille'])
        output = (b'libbraille-input is already the newest version (0.9.2-1).\r\n'
                  b'ibus-braille is already the newest version (1.2-1).\r\n')
        versions = ('0.9.2-1', '1.2-1')
        with patch('outcomes.snapshot', return_value=versions):
            self.assertEqual(outcomes.outcome(p, versions, output), 'current')
            self.assertEqual(outcomes.outcome(p, versions, output.splitlines()[0]), 'unchanged')
            self.assertEqual(outcomes.outcome(p, ('', ''), output), 'install')
            self.assertEqual(outcomes.outcome(p, ('0.9.2-1', '1.1'), output), 'update')
            self.assertEqual(outcomes.outcome(p, None, output), '')

    def test_snap_result_requires_matching_channel_revision(self):
        p = dict(id='snap-store', operation='install')
        listing = Mock(stdout='snap-store  1.0  123  latest/stable  canonical  -')
        with patch('outcomes.query', return_value=listing) as query:
            before = outcomes.snapshot(p)
            for rev, expected in [('123', 'current'), ('124', 'unchanged')]:
                info = Mock(stdout=f'  latest/stable: 1.0  ({rev}) 10MB', returncode=0)
                query.side_effect = [listing, info]
                self.assertEqual(outcomes.outcome(p, before, b''), expected)

    def test_telegram_compares_both_downloaded_files(self):
        p = dict(id='telegram-desktop', operation='install')
        target = self.base / '.local/opt/coco-telegram'
        target.mkdir(parents=True)
        with patch('outcomes.Path.home', return_value=self.base):
            before = outcomes.snapshot(p)
            for file in ('Telegram', 'Updater'):
                (target / file).write_text('old')
            self.assertEqual(outcomes.outcome(p, before, b''), 'install')
            before = outcomes.snapshot(p)
            self.assertEqual(outcomes.outcome(p, before, b''), 'current')
            (target / 'Updater').write_text('new')
            self.assertEqual(outcomes.outcome(p, before, b''), 'update')

    def test_local_installation_results(self):
        patches = catalog.discover(versions=('26.04', '26.04'))
        self.assertIsNone(outcomes.snapshot(patches['safe-graphics']))
        for key, program, model in [
                ('llama', 'AI_Models/launch_ai.sh', 'AI_Models/demo.gguf'),
                ('hear2read', '.local/libexec/speech-dispatcher-modules/sd_hear2read',
                 '.local/share/hear2read/Voices/ml-test.onnx')]:
            app = self.base / program
            voice = self.base / model
            with self.subTest(key=key), patch('outcomes.Path') as paths:
                paths.home.return_value = self.base
                paths.side_effect = lambda path: self.base / path.lstrip('/')
                item = patches[key]
                before = outcomes.snapshot(item)
                self.assertEqual(before, ('',))
                app.parent.mkdir(parents=True, exist_ok=True)
                app.write_bytes(b'version one')
                self.assertEqual(outcomes.outcome(item, before, b''), 'install')
                before = outcomes.snapshot(item)
                self.assertEqual(outcomes.outcome(item, before, b''), 'unchanged')
                app.write_bytes(b'version two')
                self.assertEqual(outcomes.outcome(item, before, b''), 'update')
                before = outcomes.snapshot(item)
                voice.parent.mkdir(parents=True, exist_ok=True)
                voice.write_bytes(b'model')
                self.assertEqual(outcomes.outcome(item, before, b''), 'update')
                self.assertEqual(outcomes.outcome(item, None, b''), 'applied')

    def test_gemma_result_uses_model_ids(self):
        item = dict(id='gemma', operation='install')
        launcher = self.base / 'launcher'
        with patch('outcomes.Path', return_value=launcher), patch('outcomes.query') as query:
            before = outcomes.snapshot(item)
            launcher.write_text('launcher')
            query.return_value.stdout = 'gemma:test abc 5GB yesterday'
            self.assertEqual(outcomes.outcome(item, before, b''), 'install')
            before = outcomes.snapshot(item)
            query.return_value.stdout = 'gemma:test abc 5GB today'
            self.assertEqual(outcomes.outcome(item, before, b''), 'unchanged')
            query.return_value.stdout = 'gemma:test def 5GB today'
            self.assertEqual(outcomes.outcome(item, before, b''), 'update')

    def test_stale_coconut_version_uses_ubuntu_catalog(self):
        self.file.write_text(json.dumps(dict(self.p, supported_versions=['26.04'])))
        stale = self.base / '24.04'
        stale.mkdir()
        # An invalid override would suppress the general patch if loaded.
        (stale / 'demo.json').write_text('{}')
        original = Path.read_text
        def read(path, *args, **kwargs):
            if path == Path('/usr/share/Coconut/Version Info.txt'):
                return 'Accessible-Coconut 24.04.2 LTS'
            return original(path, *args, **kwargs)
        with patch('catalog.platform.freedesktop_os_release', return_value={'VERSION_ID': '26.04'}), \
                patch.object(Path, 'read_text', read):
            self.assertEqual(catalog.system_version(), ('26.04', '26.04'))
            self.assertIn('demo', catalog.discover(self.base, False))

    def test_coconut_version_cannot_override_ubuntu_support(self):
        for base, coconut, expected in [('26.04', '26.04.1', ('26.04', '26.04.1')),
                                         ('26.04', '', ('26.04', '26.04')),
                                         ('20.04', '26.04', ('', ''))]:
            with patch('catalog.platform.freedesktop_os_release', return_value={'VERSION_ID': base}), \
                    patch.object(Path, 'read_text', return_value=f'Accessible-Coconut {coconut} Beta LTS'):
                self.assertEqual(catalog.system_version(), expected)

    def test_version_info_source_and_fallback(self):
        with patch('catalog.platform.freedesktop_os_release', return_value={'VERSION_ID': '26.04'}), \
                patch.object(Path, 'read_text', autospec=True) as read:
            read.return_value = 'Accessible-Coconut 26.04.1 Beta LTS\n'
            self.assertEqual(catalog.system_version(), ('26.04', '26.04.1'))
            read.assert_called_once_with(Path('/usr/share/Coconut/Version Info.txt'))
            read.side_effect = FileNotFoundError
            self.assertEqual(catalog.system_version(), ('26.04', '26.04'))

    def test_migration(self):
        for version in catalog.RELEASES:
            patches = catalog.discover(versions=(version, version))
            self.assertEqual(len(patches), 14)
            self.assertEqual([k for k,p in patches.items() if not catalog.online(p)], ['safe-graphics'])
            for key, p in patches.items():
                script = p['folder'] / p['script']
                subprocess.run(['bash', '-n', script], check=True)
                with self.subTest(version=version, patch=key), patch('execution.INSTALLED', True):
                    if key in ADMIN_PATCHES:
                        self.assertEqual(p['privilege'], 'root')
                        self.assertFalse(p['interactive'])
                        self.assertNotRegex(script.read_text(), r'\b(sudo|pkexec|read|EUID)\b')
                        self.assertEqual(list(execution.steps(p)), [[
                            '/usr/bin/pkexec', '--disable-internal-agent',
                            str(catalog.LIB / 'privileged-helper'), key]])
                    else:
                        self.assertEqual(p['privilege'], 'user')
                        self.assertEqual(list(execution.steps(p)), [['/bin/bash', '-e', str(script)]])

    def test_admin_scripts(self):
        # Only fixtures are available on PATH. No network, package or system writes.
        bin_dir = self.base / 'bin'
        bin_dir.mkdir()
        log = self.base / 'calls'
        stub = bin_dir / 'stub'
        stub.write_text("""#!/bin/bash
name=${0##*/}
echo "$name $*" >> "$LOG"
case "$name" in
    grep) exit 1 ;;
    dpkg-deb) if [[ "$3" == Package ]]; then echo "$PACKAGE"; else echo amd64; fi ;;
    apt-get|snap) if [[ "$1" == install ]]; then exit "$INSTALL_STATUS"; fi ;;
esac
""")
        stub.chmod(0o755)
        for name in ('grep', 'apt-get', 'snap', 'dpkg', 'install', 'wget', 'cp',
                     'add-apt-repository', 'dpkg-deb', 'gpg'):
            (bin_dir / name).symlink_to(stub)
        for name in ('mktemp', 'rm'):
            (bin_dir / name).symlink_to('/usr/bin/' + name)
        patches = catalog.discover(versions=('26.04', '26.04'))
        for key in ADMIN_PATCHES - {'safe-graphics'}:
            p = patches[key]
            for status in (0, 42):
                with self.subTest(patch=key, status=status):
                    log.write_text('')
                    env = dict(PATH=str(bin_dir), TMPDIR=str(self.base), LOG=str(log),
                               PACKAGE=next(iter(p['packages']), ''), INSTALL_STATUS=str(status))
                    result = subprocess.run(['/bin/bash', '-e', p['folder'] / p['script']],
                                            capture_output=True, env=env, stdin=subprocess.DEVNULL)
                    self.assertEqual(result.returncode, status, result.stderr)
                    self.assertIn(' install ', log.read_text())
                    self.assertFalse(list(self.base.glob('tmp.*')))

    def test_invalid(self):
        self.assertIn('demo', self.load())
        for key,value in [('script','../demo.sh'), ('id','other'), ('network','conditional'),
                          ('commands', [';']), ('schema_version', True), ('privilege','mixed'),
                          ('supported_versions',['24.04']), ('operation','bad'), ('interactive', 0)]:
            self.file.write_text(json.dumps({**self.p, key:value}))
            self.assertFalse(self.load())
        self.file.write_text('{')
        self.assertFalse(self.load())

    def test_missing_and_symlinks(self):
        self.script.unlink()
        self.assertFalse(self.load())
        self.script.symlink_to('/bin/bash')
        self.assertFalse(self.load())
        with self.assertRaises(ValueError):
            catalog.check_path(self.file, True)

    def test_specific(self):
        folder = self.base / '22.04.01'
        folder.mkdir()
        self.script.rename(folder/self.script.name)
        self.file.rename(folder/self.file.name)
        self.assertIn('demo', self.load())
        self.assertFalse(catalog.discover(self.base, False, ('20.04','20.04')))

    def test_lock(self):
        with execution.exclusive(self.base):
            with self.assertRaises(ValueError):
                with execution.exclusive(self.base):
                    self.fail()
        with execution.exclusive(self.base):
            pass

    def test_steps(self):
        p = self.load()['demo']
        self.assertEqual(next(execution.steps(p))[0], '/bin/bash')
        with patch('execution.INSTALLED', True):
            p.update(privilege='mixed', user_script='user.sh')
            root, user = execution.steps(p)
            self.assertEqual(root[-1], 'demo')
            self.assertEqual(root[0], '/usr/bin/pkexec')
            self.assertTrue(user[-1].endswith('/user.sh'))
            p.update(privilege='root')
            self.assertEqual(list(execution.steps(p)), [root])

    def test_helper(self):
        if os.geteuid():
            result = subprocess.run([catalog.LIB/'privileged-helper','demo'], capture_output=True)
            self.assertNotEqual(result.returncode, 0)

    def test_conditional(self):
        p = dict(network='conditional', offline_package='x')
        for state in [True, False]:
            with patch('catalog.installed', return_value=state):
                self.assertEqual(catalog.online(p), not state)

    def test_apt_lock(self):
        target = self.script.stat()
        lock = f'POSIX WRITE 32 {os.major(target.st_dev):02x}:{os.minor(target.st_dev):02x}:{target.st_ino} 0 EOF'
        with patch('catalog.Path.read_text', return_value=lock), patch('catalog.os.stat', return_value=target):
            with self.assertRaises(catalog.AptBusy):
                catalog.check_apt()

    def test_updates(self):
        with patch('execution.package_version',return_value='1.1'):
            for value,expected in [('1.10',True),('1.0',False),('1.1',False),('(none)',False)]:
                with patch('execution.subprocess.check_output',return_value=' Candidate: '+value):
                    self.assertEqual(execution.candidate(), expected)

    def test_network(self):
        callback = Mock()
        with patch('network.GLib.timeout_add_seconds') as timer, patch.object(Network,'check'):
            net = Network(callback)
            self.assertEqual(timer.call_args.args[0],5)
        net.checking = True
        finish = Mock()
        net.check(finish)
        net.finish(False)
        net.finish(False)
        net.finish(True)
        self.assertEqual(callback.call_count, 2)
        finish.assert_called_once_with(False)

    def test_terminal(self):
        a,b = socket.socketpair()
        with a,b:
            b.sendall(b'test\n')
            output = bytearray()
            code = terminal.run_step(['/bin/bash', '-c', 'read name; echo "Hello $name"; exit 23'], a, output)
            self.assertEqual(code,23)
            self.assertIn(b'Hello test',output)

    def test_report(self):
        data = terminal.clean(b'password\nError: token abc\nError: disk full\nError: https://host/private')
        self.assertEqual(data,'Error: disk full')
        self.assertIn('Exit code: 5',report('1','22.04',self.p,5,data))

    def test_sensitive_reports(self):
        for label in ('PIN', 'user_pin', 'passcode', 'pass code', 'OTP', 'verification code',
                      'security code', 'password', 'token', 'one-time code'):
            text = f'Error: {label}: 123456\nError: Disk full'
            self.assertEqual(terminal.clean(text.encode()), 'Error: Disk full')
            self.assertNotIn('123456', report('1', '26.04', self.p, 1, text))

    def test_root_dispatch_and_postcheck(self):
        p = self.load()['demo']
        with patch('execution.INSTALLED', True), patch('execution.os.geteuid', return_value=0), \
                patch('execution.lookup', return_value=p), patch('execution.subprocess.call',return_value=0) as run:
            with self.assertRaises(ValueError):
                execution.execute_root('demo')
            run.assert_not_called()
            p.update(privilege='root',packages=['demo'])
            with patch('execution.installed',return_value=False), self.assertRaises(ValueError):
                execution.execute_root('demo')
            self.assertEqual(run.call_args.args[0], ['/bin/bash','-e',str(self.script)])
            with patch('execution.installed',return_value=True):
                self.assertEqual(execution.execute_root('demo'),0)

    def test_terminal_disconnected(self):
        a,b = socket.socketpair()
        b.close()
        with a:
            code = terminal.run_step(['/bin/bash','-c','sleep .05; exit 19'], a, bytearray(), interactive=False)
            self.assertEqual(code,19)

    def test_abnormal_exit(self):
        a,b = socket.socketpair()
        with a,b:
            self.assertEqual(terminal.run_step(['/bin/bash','-c','kill -TERM $$'], a, bytearray()),-15)

    def test_update_verification(self):
        with patch('execution.INSTALLED',True), patch('execution.os.geteuid',return_value=0), \
                patch('execution.lookup',return_value=execution.UPDATE), patch('execution.requirements'), \
                patch('execution.candidate',return_value=True), patch('execution.installed',return_value=True), \
                patch('execution.run_update_apt',return_value=0) as run, \
                patch('execution.package_version',side_effect=['1','2']):
            self.assertEqual(execution.execute_root('self-update'),0)
            self.assertEqual(run.call_count, 2)
            self.assertEqual(run.call_args_list[0].args[0][-1], 'update')
            self.assertIn('--only-upgrade',run.call_args.args[0])

    def test_report_save(self):
        from dialogs import save, Gtk, Gio
        target = self.base/'report.txt'
        parent, chooser = Mock(), Mock()
        chooser.get_file.return_value = Gio.File.new_for_path(str(target))
        with patch('dialogs.Gtk.FileChooserNative', return_value=chooser):
            save(parent, 'Example report')
            self.assertFalse(target.exists())
            chooser.connect.call_args.args[1](chooser, Gtk.ResponseType.ACCEPT)
            self.assertEqual(target.read_text(),'Example report')
            parent.close.assert_called_once_with()

    def test_report_cancel_or_failure_keeps_dialog_open(self):
        from dialogs import save, Gtk, Gio
        parent, chooser = Mock(), Mock()
        chooser.get_file.return_value = Gio.File.new_for_path(str(self.base/'missing'/'report.txt'))
        with patch('dialogs.Gtk.FileChooserNative', return_value=chooser), \
                patch('dialogs.Gtk.MessageDialog') as alert:
            for result in (Gtk.ResponseType.CANCEL, Gtk.ResponseType.ACCEPT):
                save(parent, 'Example report')
                chooser.connect.call_args.args[1](chooser, result)
                parent.close.assert_not_called()
                self.assertIsNone(parent.chooser)
            alert.return_value.present.assert_called_once_with()

    def test_terminal_loss_before_second_prompt(self):
        a, b = socket.socketpair()
        b.close()
        with a:
            code = terminal.run_step(['/bin/bash', '-c',
                'read -t 2 first || :; read -t 2 second; exit $?'], a, bytearray())
            self.assertEqual(code, 125)

    def test_disconnect_overrides_ignored_prompt_error(self):
        a, b = socket.socketpair()
        b.close()
        with a:
            code = terminal.run_step(['/bin/bash', '-c', 'read -t 2 answer || true'], a, bytearray())
            self.assertEqual(code, 125)

    def test_lock_after_preflight(self):
        with patch('execution.subprocess.run') as run, patch('execution.sys.stderr'):
            for message in ('Could not get lock /var/lib/dpkg/lock-frontend',
                            'Unable to lock directory /var/lib/apt/lists/, is another process using it?'):
                run.return_value = Mock(stderr='E: ' + message, returncode=100)
                with self.assertRaises(catalog.AptBusy):
                    execution.run_update_apt(['apt-get', 'update'], 3)
            run.return_value = Mock(stderr='E: repository unavailable', returncode=100)
            self.assertEqual(execution.run_update_apt(['apt-get', 'update'], 3), 100)

    def test_startup_refresh_and_version_check(self):
        with patch('execution.INSTALLED', True), patch('execution.os.geteuid', return_value=0), \
                patch('execution.lookup', return_value=execution.UPDATE), patch('execution.requirements'), \
                patch('execution.candidate', return_value=False) as candidate, \
                patch('execution.run_update_apt', return_value=0) as run:
            self.assertEqual(list(execution.steps(execution.UPDATE)), [[
                '/usr/bin/pkexec', '--disable-internal-agent',
                str(catalog.LIB / 'privileged-helper'), 'self-update']])
            self.assertEqual(execution.execute_root('self-update'), 0)
            run.assert_called_once()
            self.assertEqual(run.call_args.args[0][-1], 'update')
            candidate.assert_called_once()
            candidate.reset_mock()
            run.return_value = 100
            self.assertEqual(execution.execute_root('self-update'), 100)
            candidate.assert_not_called()

    def test_hear2read_selected_voices(self):
        p = catalog.discover(versions=('26.04', '26.04'))['hear2read']
        script = (p['folder'] / p['script']).read_text()
        # Only load the two read-only checks, never the system installer.
        def function(name):
            start = script.index(name + '() {')
            return script[start:script.index('\n}', start) + 2]
        check = '\n'.join([function('is_voice_installed'), function('verify_selected_voices'),
                           'declare -A LANG_NAMES=([ml]=Malayalam [hi]=Hindi)',
                           'verify_selected_voices'])
        (self.base / 'hi-test.onnx').write_bytes(b'model')
        (self.base / 'ml-test.onnx').touch()
        def verify(codes):
            return subprocess.run(['/bin/bash', '-ec', check], capture_output=True,
                                  env=dict(SELECTED_CODES=codes, VOICES_DIR_SYS=str(self.base),
                                           VOICES_DIR_USER=str(self.base / 'user')))
        self.assertNotEqual(verify('ml').returncode, 0)
        partial = verify('hi ml')
        self.assertNotEqual(partial.returncode, 0)
        self.assertIn('Partial installation. Missing voices: Malayalam', terminal.clean(partial.stderr))
        (self.base / 'ml-test.onnx').write_bytes(b'model')
        self.assertEqual(verify('hi ml').returncode, 0)
        self.assertEqual(verify('').returncode, 0)

    def test_hear2read_progress_cannot_mask_failure(self):
        p = catalog.discover(versions=('26.04', '26.04'))['hear2read']
        script = (p['folder'] / p['script']).read_text()
        dispatch = script[script.index('if [ -n "$DISPLAY"', script.index('# RUN PIPELINE')):]
        # Simulate a progress viewer that consumes the error and exits successfully.
        fixture = 'python3() { cat; }\nrun_installation_pipeline() { echo ERROR; return 1; }\n'
        for display in ('', ':test'):
            result = subprocess.run(['/bin/bash', '-ec', fixture + dispatch],
                                    env={'DISPLAY': display}, capture_output=True)
            self.assertEqual(result.returncode, 1)
            self.assertIn(b'ERROR', result.stdout)

    def test_offline_grub_patch(self):
        p = catalog.discover(versions=('26.04', '26.04'))['safe-graphics']
        self.assertFalse(catalog.online(p))
        config = self.base / 'grub'
        script = (p['folder'] / p['script']).read_text()
        # Run a copy with the system path replaced and only fixture tools on PATH.
        self.script.write_text(script.replace('/etc/default/grub', str(config)))
        for cmd in ('grep', 'sed', 'mktemp', 'cp', 'mv', 'rm'):
            (self.base / cmd).symlink_to('/usr/bin/' + cmd)
        stub = self.base / 'update-grub'
        stub.write_text('#!/bin/bash\necho updated\n')
        stub.chmod(0o755)
        def run():
            return subprocess.run(['/bin/bash', self.script], env={'PATH': str(self.base)},
                                  capture_output=True, text=True)
        config.write_text('GRUB_CMDLINE_LINUX_DEFAULT="quiet splash"\n')
        for _ in range(2):
            self.assertEqual(run().stdout, 'updated\n')
            self.assertEqual(config.read_text(), 'GRUB_CMDLINE_LINUX_DEFAULT="quiet splash nomodeset"\n')
        for quote in ('"', "'"):
            original = f"GRUB_CMDLINE_LINUX_DEFAULT={quote}quiet splash loglevel=3{quote} # keep\n"
            config.write_text(original)
            self.assertEqual(run().returncode, 0)
            self.assertEqual(config.read_text(), original.replace('loglevel=3', 'loglevel=3 nomodeset'))
        config.write_text(original)
        stub.write_text('#!/bin/bash\nexit 1\n')
        self.assertNotEqual(run().returncode, 0)
        self.assertEqual(config.read_text(), original)
        config.write_text('custom settings\n')
        self.assertNotEqual(run().returncode, 0)
        self.assertEqual(config.read_text(), 'custom settings\n')
