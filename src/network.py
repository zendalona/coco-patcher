from gi.repository import Gio, GLib


class Network:
    def __init__(self, changed):
        self.changed = changed
        self.monitor = Gio.NetworkMonitor.get_default()
        self.online = None
        self.checking = False
        self.pending = []
        self.timer = GLib.timeout_add_seconds(5, self.check)
        self.check()

    def check(self, callback=None):
        if callback:
            self.pending.append(callback)
        if self.checking:
            return True
        self.checking = True
        if not self.monitor.get_network_available():
            GLib.idle_add(self.finish, False)
        else:
            self.client = Gio.SocketClient(timeout=3, tls=True)
            self.cancel = Gio.Cancellable()
            self.deadline = GLib.timeout_add(4000, self.cancel.cancel)
            self.client.connect_to_host_async('archive.ubuntu.com', 443, self.cancel, self.connected)
        return True

    def connected(self, client, result):
        if not self.cancel.is_cancelled():
            GLib.source_remove(self.deadline)
        try:
            client.connect_to_host_finish(result).close_async(0, None, None)
            success = True
        except GLib.Error:
            success = False
        self.finish(success)

    def finish(self, online):
        self.checking = False
        callbacks, self.pending = self.pending, []
        if online != self.online:
            self.online = online
            self.changed(online)
        for callback in callbacks:
            callback(online)
