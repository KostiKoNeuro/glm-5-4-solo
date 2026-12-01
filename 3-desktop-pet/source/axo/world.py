"""Where the pet can stand: monitors, the taskbar edge, and the top edges of other windows."""
import ctypes
from ctypes import byref, create_unicode_buffer
from ctypes import wintypes as wt

from . import win

SHELL_CLASSES = {
    "Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd", "Shell_ChangeBand",
    "#32768", "Windows.UI.Core.CoreWindow", "CoreWindow", "tooltips_class32", "SysShadow",
    "Xaml_WindowedPopupClass", "ForegroundStaging", "Mutex", "ReBarWindow32", "NotifyIconOverflowWindow",
    "TopLevelWindowForOverflowXamlIsland", "Shell_Dialog", "Static", "Button", "ComboBox",
    "DV2ControlHost", "TaskListThumbnailWnd", "Windows.UI.Composition.DesktopWindowContentBridge",
}


class Monitor:
    __slots__ = ("l", "t", "r", "b", "wl", "wt", "wr", "wb", "dpi", "hm")

    def __init__(self, l, t, r, b, wl, wt, wr, wb, dpi, hm):
        self.l, self.t, self.r, self.b = l, t, r, b
        self.wl, self.wt, self.wr, self.wb = wl, wt, wr, wb
        self.dpi, self.hm = dpi, hm

    @property
    def floor(self):
        # the work area ends where the taskbar begins; an auto-hidden taskbar is not in the way
        return self.wb

    def contains_x(self, x):
        return self.l <= x < self.r


def _monitor(mi, hm, dpi):
    r, w = mi.rcMonitor, mi.rcWork
    return Monitor(r.left, r.top, r.right, r.bottom, w.left, w.top, w.right, w.bottom, dpi, hm)


FALLBACK = Monitor(0, 0, win.GetSystemMetrics(0), win.GetSystemMetrics(1), 0, 0,
                   win.GetSystemMetrics(0), win.GetSystemMetrics(1) - 48, 96, None)


class World:
    def __init__(self):
        self.own = set()
        self._z_at = 0.0
        self._z = []

    # ---- geometry -------------------------------------------------------
    def primary(self):
        m = win.monitor_at(0, 0)
        if not m:
            return FALLBACK
        return _monitor(*m)

    def monitor(self, x, y):
        m = win.monitor_at(x, y)
        if not m:
            return FALLBACK
        return _monitor(*m)

    def floor(self, x, y):
        return self.monitor(x, y).floor

    def virtual_bounds(self):
        s = win.GetSystemMetrics
        l, t, w, h = s(76), s(77), s(78), s(79)
        return (l, t, l + w, t + h) if w > 0 and h > 0 else (0, 0, s(0), s(1))

    # ---- other people's windows -------------------------------------------
    def _eligible(self, hwnd):
        if hwnd in self.own or not win.IsWindowVisible(hwnd) or win.IsIconic(hwnd):
            return False
        ex = win.GetWindowLongPtrW(hwnd, win.GWL_EXSTYLE)
        if ex & (win.WS_EX_TOOLWINDOW | win.WS_EX_TRANSPARENT | win.WS_EX_NOACTIVATE):
            return False
        buf = create_unicode_buffer(96)
        if not win.GetClassNameW(hwnd, buf, 96) or buf.value in SHELL_CLASSES:
            return False
        cloaked = wt.DWORD(0)
        if win.DwmGetWindowAttribute(hwnd, win.DWMWA_CLOAKED, byref(cloaked),
                                     ctypes.sizeof(cloaked)) == 0 and cloaked.value:
            return False
        return True

    def visible_rect(self, hwnd):
        rc = wt.RECT()
        if win.DwmGetWindowAttribute(hwnd, win.DWMWA_EXTENDED_FRAME_BOUNDS, byref(rc),
                                     ctypes.sizeof(rc)) != 0:
            if not win.GetWindowRect(hwnd, byref(rc)):
                return None
        return (rc.left, rc.top, rc.right, rc.bottom)

    def zlist(self, now):
        """[(hwnd, (l, t, r, b)), ...] of landable windows, top of the z-order first."""
        if now - self._z_at < 0.08 and self._z:
            return self._z
        out = []

        def cb(hwnd, _):
            try:
                if self._eligible(hwnd):
                    rc = self.visible_rect(hwnd)
                    if rc and rc[2] - rc[0] >= 120 and rc[3] - rc[1] >= 60:
                        out.append((hwnd, rc))
            except Exception:
                pass
            return True

        win.EnumWindows(win.WNDENUMPROC(cb), 0)
        self._z, self._z_at = out, now
        return out

    def find_perch(self, x, y0, y1, now):
        """A window whose top edge the pet crossed while falling from y0 to y1 (feet)."""
        z = self.zlist(now)
        for i, (hwnd, (l, t, r, b)) in enumerate(z):
            if not (l + 6 <= x <= r - 6):
                continue
            if not (y0 - 1 <= t <= y1 + 1):
                continue
            if any(hl <= x < hr and ht <= t - 3 < hb for _, (hl, ht, hr, hb) in z[:i]):
                continue            # something is covering that spot
            return hwnd, (l, t, r, b)
        return None

    def occluded(self, hwnd, x, y, now):
        z = self.zlist(now)
        for i, (h, rc) in enumerate(z):
            if h == hwnd:
                return any(l <= x < r and t <= y < b for _, (l, t, r, b) in z[:i])
        return True
