"""Local X11 output. Only the GUI thread owns the separate XTest connection."""
import ctypes as ct
import os

from gestures import Gestures, Action


def _bind(lib, name, result, *args):
    method = getattr(lib, name)
    method.argtypes, method.restype = args, result
    return method


class XPointer:
    def __init__(self):
        if os.environ.get("XDG_SESSION_TYPE") == "wayland":
            raise RuntimeError("Fare kontrolü için X11 oturumu gerekli.")
        x, xt = ct.CDLL('libX11.so.6'), ct.CDLL('libXtst.so.6')
        D, I, U, L = ct.c_void_p, ct.c_int, ct.c_uint, ct.c_ulong
        ip, lp = ct.POINTER(I), ct.POINTER(L)
        self._close = _bind(x, 'XCloseDisplay', I, D)
        self._flush = _bind(x, 'XFlush', I, D)
        self._query = _bind(x, 'XQueryPointer', I, D, L, lp, lp, ip, ip, ip, ip, ct.POINTER(U))
        self._keys = _bind(x, 'XQueryKeymap', I, D, ct.POINTER(ct.c_ubyte))
        self._move = _bind(xt, 'XTestFakeMotionEvent', I, D, I, I, I, L)
        self._button = _bind(xt, 'XTestFakeButtonEvent', I, D, U, I, L)
        self.display = _bind(x, 'XOpenDisplay', D, ct.c_char_p)(None)
        self.held = False
        if not self.display:
            raise RuntimeError("X11 bağlantısı kurulamadı.")
        info = [I() for _ in range(4)]
        if not _bind(xt, 'XTestQueryExtension', I, D, ip, ip, ip, ip)(self.display, *info):
            self.close()
            raise RuntimeError("X11 oturumunda XTest etkin değil.")
        self.screen = _bind(x, 'XDefaultScreen', I, D)(self.display)
        self.root = _bind(x, 'XDefaultRootWindow', L, D)(self.display)
        self.width = _bind(x, 'XDisplayWidth', I, D, I)(self.display, self.screen)
        self.height = _bind(x, 'XDisplayHeight', I, D, I)(self.display, self.screen)
        self.esc = _bind(x, 'XKeysymToKeycode', ct.c_ubyte, D, L)(self.display, 0xff1b)
        if not self.esc:
            self.close()
            raise RuntimeError("Esc tuşu bulunamadı.")
        self.rounding = (0., 0.)

    def escape(self):
        keys = (ct.c_ubyte * 32)()
        # Only the current Escape bit is tested. No key events are recorded.
        self._keys(self.display, keys)
        return bool(keys[self.esc//8] & (1 << (self.esc%8)))

    def position(self):
        root, child, mask = ct.c_ulong(), ct.c_ulong(), ct.c_uint()
        x, y, wx, wy = (ct.c_int() for _ in range(4))
        if not self._query(self.display, self.root, root, child, x, y, wx, wy, mask):
            raise RuntimeError("İmleç konumu alınamadı.")
        return x.value, y.value, bool(mask.value & 256)

    def button(self, state):
        if state != self.held:
            if not self._button(self.display, 1, int(state), 0):
                raise RuntimeError("Sol tuş komutu uygulanamadı.")
            self.held = state
            self._flush(self.display)

    def _tap(self, button):
        if not self._button(self.display, button, 1, 0):
            raise RuntimeError("Fare komutu uygulanamadı.")
        if not self._button(self.display, button, 0, 0):
            self._button(self.display, button, 0, 0)
            self._flush(self.display)
            raise RuntimeError("Fare tuşu bırakılamadı.")
        self._flush(self.display)

    def send(self, action):
        if self.held and not action.held:
            self.button(False)
        if not (action.click or action.held or action.right or action.wheel or any(action.delta)):
            self.rounding = (0., 0.)
            return
        x, y, pressed = self.position()
        if pressed != self.held:
            self.button(False)
            raise RuntimeError("Fiziksel fare kullanıldı. Kontrol durdu.")
        if action.held or action.click:
            self.button(True)
        if action.click:
            self.button(False)
        if action.right:
            self._tap(3)
        for _ in range(abs(action.wheel)):
            self._tap(4 if action.wheel < 0 else 5)
        if any(action.delta):
            dx = action.delta[0]*self.width+self.rounding[0]
            dy = action.delta[1]*self.height+self.rounding[1]
            self.rounding = dx-round(dx), dy-round(dy)
            tx = max(0, min(self.width-1, x+round(dx)))
            ty = max(0, min(self.height-1, y+round(dy)))
            if not self._move(self.display, self.screen, tx, ty, 0):
                raise RuntimeError("İmleç hareket ettirilemedi.")
            self._flush(self.display)

    def close(self):
        if self.display:
            try:
                self.button(False)
            finally:
                self._close(self.display)
                self.display = None


class Controller:
    """Preview and desktop execute the same actions, with mutually exclusive outputs."""
    def __init__(self, pointer=None):
        self.pointer = pointer
        self.engine = Gestures()
        self.live = False
        self.paused = False
        self.preview = (.50, .50)
        self.action = Action("missing")
        self.speed = 1.
        self.last_frame = None
        self.flash, self.flash_at = "", -10.

    def switch(self, live=False):
        if self.pointer:
            self.pointer.button(False)
            self.pointer.rounding = (0., 0.)
        self.engine = Gestures()
        self.live = bool(live and self.pointer)
        self.paused = False
        self.action = Action("missing")
        self.last_frame = None
        self.flash, self.flash_at = "", -10.

    def check(self, now):
        if self.live and self.pointer.escape():
            self.switch()
            return "paused"
        if self.last_frame is not None and now-self.last_frame > .26:
            self.switch()
            return "timeout"
        return None

    def feed(self, pose, t):
        self.last_frame = t
        self.action = act = self.engine.step(pose, t, self.speed, paused=self.paused)
        if act.pause:
            self.paused = not self.paused
            if self.live:
                self.pointer.button(False)
        elif self.live and not self.paused:
            self.pointer.send(act)
        elif not self.paused:
            self.preview = tuple(min(1., max(0., x+d)) for x, d in zip(self.preview, act.delta))
        if act.wheel:
            self.flash = "up" if act.wheel < 0 else "down"
            self.flash_at = t
        elif act.click or act.right or act.pause or act.name == "release":
            self.flash = ("paused" if self.paused else "resumed") if act.pause else act.name
            self.flash_at = t
        return act

    def status(self, now):
        if self.action.held:
            return "drag"
        if now-self.flash_at < (.33 if self.flash in ("up", "down") else .52):
            return self.flash
        if self.paused and self.action.name != "ready_pause":
            return "paused"
        return self.action.name
