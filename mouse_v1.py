import gi
import signal
from itertools import cycle

gi.require_version("Xdp", "1.0")
from gi.repository import Xdp, GLib

loop = GLib.MainLoop()
portal = Xdp.Portal.new()
steps = cycle([(5, 0), (0, 5), (-5, 0), (0, -5)])

def started(s, r, *_):
    s.start_finish(r)
    GLib.timeout_add_seconds(
        20, lambda: s.pointer_motion(*next(steps)) or True
    )

def created(p, r, *_):
    s = p.create_remote_desktop_session_finish(r)
    s.connect("closed", lambda *_: loop.quit())
    s.start(None, None, started, None)

portal.create_remote_desktop_session(
    Xdp.DeviceType.POINTER, 0, 0,
    Xdp.CursorMode.HIDDEN, None, created, None
)

signal.signal(signal.SIGINT, lambda *_: loop.quit())
loop.run()