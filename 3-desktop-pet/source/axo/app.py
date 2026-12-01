"""Axo — a desktop pet that lives on the taskbar.

Windows: a hidden owner window (tray icon, clipboard listener) and the visible pet window, which
is a layered, top-most, never-activating window. It is click-through everywhere except on the
pet's own pixels (WS_EX_TRANSPARENT is toggled by hit-testing the cursor against the sprite).
"""
import argparse
import ctypes
import math
import os
import sys
import time
import traceback
from ctypes import byref, c_void_p

import numpy as np
from PIL import Image

from . import lines as L
from . import win
from .bubble import Bubbles
from .clipboard import read_clipboard
from .pet import CATEGORIES, STATE_NAMES, Config, Pet
from .sprites import SpriteSet, resource_dir
from .tray import ID_EXIT, ID_FEED, ID_SLEEP, WM_TRAY, Tray
from .world import World

HOST_CLASS, PET_CLASS = "AxoPetHost", "AxoPetWindow"
HOST_TITLE = "Axo"
MUTEX = "AxoPet_SingleInstance_8f3a2c"
TIMER_MS = 16

# test hooks: only answer when started with --test
Q_STATE, Q_X, Q_Y, Q_DIR, Q_EXSTYLE, Q_HUNGER, Q_CAT, Q_PERCH, Q_FOCUS, Q_BUBBLE = (
    win.WM_APP + 10 + i for i in range(10))
Q_TRAY = win.WM_APP + 20                 # -> shell result for the tray icon rectangle (0 = shown)
Q_CPU, Q_BLIT, Q_FRAMES = (win.WM_APP + 21 + i for i in range(3))   # in-process perf counters
S_FAKE_IDLE, S_SET_IDLE = win.WM_APP + 30, win.WM_APP + 31
Q_FIRST, S_LAST = Q_STATE, S_SET_IDLE


class App:
    def __init__(self, args):
        self.args = args
        self.log_f = open(args.log, "a", encoding="utf-8") if args.log else None
        self.lang = args.lang or L.ui_lang()
        self.cfg = Config(idle_secs=args.idle_secs, perch=not args.no_perch)
        self.world = World()
        self.ready = False
        self.host_hwnd = self.pet_hwnd = None
        self.interactive = False
        self.dragging = False
        self.press_t = 0.0
        self.press_pos = (0, 0)
        self._dibs = {}
        self._last_sig = None
        self._last_render = 0.0
        self.frames = 0
        self.blit_ms = 0.0
        self._last_tick = time.perf_counter()
        self._next_periodic = 0.0
        self._dpi = 0
        self._proc = win.WNDPROC(self._wnd_proc)
        self.taskbar_created = win.RegisterWindowMessageW("TaskbarCreated")
        self._create_windows()
        m = self.world.primary()
        self._dpi = m.dpi
        res = resource_dir()
        self.sprites = SpriteSet(res, m.dpi)
        self.bubbles = Bubbles(self.sprites.sc)
        self.pet = Pet(self.world, self.sprites, self.bubbles, self.lang, self.cfg, self._log)
        self.ui = L.LINES.get(self.lang, L.LINES["en"])["ui"]
        self.tray = Tray(self.host_hwnd, os.path.join(res, "axo.ico"), self.ui["tooltip"])
        if not self.tray.add():
            self._log("tray icon could not be added")
        marker = os.path.join(os.environ.get("LOCALAPPDATA", "."), "Axo", "seen_hint")
        if not os.path.isfile(marker):          # first launch: new tray icons start in the overflow
            os.makedirs(os.path.dirname(marker), exist_ok=True)
            open(marker, "w").close()
            self.tray.notify(self.ui["name"], self.ui["hint"])
        win.AddClipboardFormatListener(self.host_hwnd)
        win.SetTimer(self.host_hwnd, 1, TIMER_MS, None)
        win.ShowWindow(self.pet_hwnd, win.SW_SHOWNOACTIVATE)
        self.ready = True
        self._log(f"start lang={self.lang} dpi={m.dpi} idle={self.cfg.idle_secs}s test={args.test}")

    # ---- setup ---------------------------------------------------------------
    def _log(self, msg):
        if self.log_f:
            self.log_f.write(f"{time.strftime('%H:%M:%S')} {msg}\n")
            self.log_f.flush()

    def _create_windows(self):
        hinst = win.kernel32.GetModuleHandleW(None)
        cursor = win.LoadCursorW(None, win.IDC_ARROW)
        for name in (HOST_CLASS, PET_CLASS):
            cls = win.WNDCLASSEXW()
            cls.cbSize = ctypes.sizeof(win.WNDCLASSEXW)
            cls.lpfnWndProc = self._proc
            cls.hInstance = hinst
            cls.hCursor = cursor
            cls.lpszClassName = name
            if not win.RegisterClassExW(byref(cls)):
                raise OSError("RegisterClassEx failed", ctypes.get_last_error())
        self.host_hwnd = win.CreateWindowExW(
            win.WS_EX_TOOLWINDOW | win.WS_EX_NOACTIVATE, HOST_CLASS, HOST_TITLE, win.WS_POPUP,
            0, 0, 0, 0, None, None, hinst, None)
        self.pet_hwnd = win.CreateWindowExW(
            win.WS_EX_LAYERED | win.WS_EX_TOOLWINDOW | win.WS_EX_TRANSPARENT | win.WS_EX_NOACTIVATE
            | win.WS_EX_TOPMOST, PET_CLASS, "Axo", win.WS_POPUP, 0, 0, 0, 0, None, None, hinst, None)
        if not self.host_hwnd or not self.pet_hwnd:
            raise OSError("CreateWindowEx failed", ctypes.get_last_error())
        self.world.own = {self.host_hwnd, self.pet_hwnd}

    # ---- window procedure ----------------------------------------------------
    def _wnd_proc(self, hwnd, msg, wp, lp):
        try:
            return self._handle(hwnd, msg, wp, lp)
        except Exception:
            self._log("ERROR in window procedure:\n" + traceback.format_exc())
            return win.DefWindowProcW(hwnd, msg, wp, lp)

    def _handle(self, hwnd, msg, wp, lp):
        if not self.ready:            # messages that arrive while the windows are being created
            return win.DefWindowProcW(hwnd, msg, wp, lp)
        if msg == win.WM_TIMER:
            self._tick()
            return 0
        if hwnd == self.pet_hwnd:
            return self._pet_msg(msg, wp, lp)
        if hwnd == self.host_hwnd:
            return self._host_msg(msg, wp, lp)
        return win.DefWindowProcW(hwnd, msg, wp, lp)

    def _pet_msg(self, msg, wp, lp):
        if msg == win.WM_MOUSEMOVE:
            if self.dragging:
                self.pet.move(*win.cursor_pos())
                self._draw(force=True)
            return 0
        if msg == win.WM_LBUTTONDOWN:
            cx, cy = win.cursor_pos()
            win.SetCapture(self.pet_hwnd)
            self.dragging = True
            self.press_t = time.perf_counter()
            self.press_pos = (cx, cy)
            self.pet.press(cx, cy)
            self._draw(force=True)
            return 0
        if msg == win.WM_LBUTTONUP:
            if self.dragging:
                self.dragging = False
                win.ReleaseCapture()
                cx, cy = win.cursor_pos()
                click = (time.perf_counter() - self.press_t < 0.28
                         and math.hypot(cx - self.press_pos[0], cy - self.press_pos[1]) < 6)
                self.pet.release(click)
                self._draw(force=True)
            return 0
        if msg == win.WM_CAPTURECHANGED:
            if self.dragging:            # capture taken away (Alt+Tab, UAC...) -> drop the pet
                self.dragging = False
                self.pet.release(False)
                self._draw(force=True)
            return 0
        if msg == win.WM_SETCURSOR:
            if (lp & 0xFFFF) == win.WM_MOUSEMOVE:
                win.SetCursor(win.LoadCursorW(None, win.IDC_HAND))
                return 1
            return 0
        if msg == win.WM_RBUTTONUP:
            self._menu()
            return 0
        if msg == win.WM_CLOSE:
            return 0                    # closing is done from the tray menu
        return win.DefWindowProcW(self.pet_hwnd, msg, wp, lp)

    def _host_msg(self, msg, wp, lp):
        if msg == WM_TRAY:
            if lp in (win.WM_LBUTTONUP, win.WM_RBUTTONUP, win.WM_CONTEXTMENU):
                self._menu()
            return 0
        if msg == win.WM_CLIPBOARDUPDATE:
            res = read_clipboard(self.host_hwnd)
            if res:
                self.pet.react(*res)
            return 0
        if msg == self.taskbar_created:      # Explorer was restarted
            self.tray.add()
            return 0
        if msg == win.WM_DISPLAYCHANGE:
            self.world._z = []
            self._next_periodic = 0.0
            return 0
        if msg == win.WM_QUERYENDSESSION:
            return 1
        if msg == win.WM_ENDSESSION:
            if wp:
                self._quit()
            return 0
        if msg == win.WM_DESTROY:
            win.PostQuitMessage(0)
            return 0
        if self.args.test and Q_FIRST <= msg <= S_LAST:
            return self._test(msg, wp)
        return win.DefWindowProcW(self.host_hwnd, msg, wp, lp)

    # ---- per-tick ------------------------------------------------------------
    def _tick(self):
        now = time.perf_counter()
        dt = min(0.05, now - self._last_tick)
        self._last_tick = now
        self.pet.tick(now, dt, win.idle_seconds())
        self._update_interactive()
        if now - self._last_render >= 1 / 40:
            items, sig = self.pet.scene()
            if sig != self._last_sig:
                self._last_sig = sig
                self._blit(items)
                self.frames += 1
                self._last_render = now
        if now >= self._next_periodic:
            self._next_periodic = now + 2.0
            self._periodic()

    def _update_interactive(self):
        """Click-through everywhere except on the pet itself."""
        want = self.dragging or self.pet.hit(*win.cursor_pos())
        if want != self.interactive:
            ex = win.GetWindowLongPtrW(self.pet_hwnd, win.GWL_EXSTYLE)
            win.SetWindowLongPtrW(self.pet_hwnd, win.GWL_EXSTYLE,
                                  ex & ~win.WS_EX_TRANSPARENT if want else ex | win.WS_EX_TRANSPARENT)
            self.interactive = want

    def _periodic(self):
        # stay above everything without ever activating
        win.SetWindowPos(self.pet_hwnd, win.HWND_TOPMOST, 0, 0, 0, 0,
                         win.SWP_NOMOVE | win.SWP_NOSIZE | win.SWP_NOACTIVATE)
        dpi = self.world.monitor(self.pet.x, self.pet.y).dpi
        if dpi != self._dpi:
            self._dpi = dpi
            self.sprites = SpriteSet(resource_dir(), dpi)
            self.bubbles = Bubbles(self.sprites.sc)
            self.pet.s, self.pet.bubbles = self.sprites, self.bubbles
            self._log(f"dpi -> {dpi}")

    # ---- drawing ----------------------------------------------------------------
    def _dib(self, w, h):
        ent = self._dibs.get((w, h))
        if ent is None:
            hdc = win.CreateCompatibleDC(None)
            bmi = win.BITMAPINFO()
            bmi.bmiHeader.biSize = ctypes.sizeof(win.BITMAPINFOHEADER)
            bmi.bmiHeader.biWidth, bmi.bmiHeader.biHeight = w, -h     # top-down
            bmi.bmiHeader.biPlanes, bmi.bmiHeader.biBitCount = 1, 32
            bits = c_void_p()
            bmp = win.CreateDIBSection(hdc, byref(bmi), win.DIB_RGB_COLORS, byref(bits), None, 0)
            old = win.SelectObject(hdc, bmp)
            ent = (hdc, bmp, old, bits)
            if len(self._dibs) > 24:
                for hdc0, bmp0, old0, _ in self._dibs.values():
                    win.SelectObject(hdc0, old0)
                    win.DeleteObject(bmp0)
                    win.DeleteDC(hdc0)
                self._dibs.clear()
            self._dibs[(w, h)] = ent
        return ent

    def _blit(self, items):
        t0 = time.perf_counter()
        try:
            self._blit_impl(items)
        finally:
            self.blit_ms += (time.perf_counter() - t0) * 1000

    def _blit_impl(self, items):
        left = min(x for _, x, _ in items)
        top = min(y for _, _, y in items)
        w = max(x + im.width for im, x, _ in items) - left
        h = max(y + im.height for im, _, y in items) - top
        if w <= 0 or h <= 0:
            return
        canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        boxes = []
        for im, x, y in items:
            dx, dy = x - left, y - top
            overlaps = any(not (dx + im.width <= bl or dx >= br or dy + im.height <= bt or dy >= bb)
                           for bl, bt, br, bb in boxes)
            if overlaps:
                canvas.alpha_composite(im, (max(0, dx), max(0, dy)))
            else:
                canvas.paste(im, (dx, dy))
            boxes.append((dx, dy, dx + im.width, dy + im.height))
        arr = np.asarray(canvas)
        a = arr[..., 3:4].astype(np.uint16)
        rgb = (arr[..., :3].astype(np.uint16) * a + 127) // 255     # premultiplied
        out = np.empty((h, w, 4), np.uint8)
        out[..., 0], out[..., 1], out[..., 2] = rgb[..., 2], rgb[..., 1], rgb[..., 0]
        out[..., 3] = arr[..., 3]
        hdc, _bmp, _old, bits = self._dib(w, h)
        ctypes.memmove(bits, out.tobytes(), w * h * 4)
        blend = win.BLENDFUNCTION(win.AC_SRC_OVER, 0, 255, win.AC_SRC_ALPHA)
        win.UpdateLayeredWindow(self.pet_hwnd, None, win.POINT(left, top), win.SIZE(w, h), hdc,
                                win.POINT(0, 0), 0, byref(blend), win.ULW_ALPHA)

    def _draw(self, force=False):
        self._last_sig = None
        if force:
            items, sig = self.pet.scene()
            self._last_sig = sig
            self._blit(items)
            self.frames += 1
            self._last_render = time.perf_counter()

    # ---- actions ----------------------------------------------------------------
    def _menu(self):
        cmd = self.tray.menu(self.ui, self.pet.is_asleep)
        self._log(f"menu -> {cmd}")
        if cmd == ID_FEED:
            self.pet.feed()
        elif cmd == ID_SLEEP:
            self.pet.toggle_sleep()
        elif cmd == ID_EXIT:
            self._quit()
        self._draw(force=True)

    def _quit(self):
        self._log("exit")
        win.KillTimer(self.host_hwnd, 1)
        self.tray.remove()
        win.RemoveClipboardFormatListener(self.host_hwnd)
        if self.pet_hwnd:
            win.DestroyWindow(self.pet_hwnd)
        if self.host_hwnd:
            win.DestroyWindow(self.host_hwnd)
        if self.log_f:
            self.log_f.close()

    # ---- test hooks (only with --test) ---------------------------------------------
    def _test(self, msg, wp):
        p = self.pet
        if msg == Q_STATE:
            return p.state
        if msg == Q_X:
            return int(p.x)
        if msg == Q_Y:
            return int(p.y)
        if msg == Q_DIR:
            return p.dir
        if msg == Q_EXSTYLE:
            return win.GetWindowLongPtrW(self.pet_hwnd, win.GWL_EXSTYLE) & 0x7FFFFFFF
        if msg == Q_HUNGER:
            return int(p.hunger * 1000)
        if msg == Q_CAT:
            return p.last_cat
        if msg == Q_PERCH:
            return p.perch or 0
        if msg == Q_FOCUS:
            fg = win.GetForegroundWindow()
            return int(fg in (self.pet_hwnd, self.host_hwnd))
        if msg == Q_BUBBLE:
            return len(p.bubble or "")
        if msg == Q_CPU:
            return int(time.process_time() * 1000)        # ms, 15.6 ms resolution
        if msg == Q_BLIT:
            return int(self.blit_ms * 1000)               # us spent inside _blit (wall clock)
        if msg == Q_FRAMES:
            return self.frames
        if msg == Q_TRAY:
            return self.tray.rect()[0] & 0xFFFFFFFF
        if msg == S_FAKE_IDLE:
            p.idle_override = float(wp) if wp else None
            return 0
        if msg == S_SET_IDLE:
            self.cfg.idle_secs = float(wp)
            return 0
        return 0

    # ---- loop ------------------------------------------------------------------
    def run(self):
        msg = win.MSG()
        while True:
            r = win.GetMessageW(byref(msg), None, 0, 0)
            if r in (0, -1):
                break
            win.TranslateMessage(byref(msg))
            win.DispatchMessageW(byref(msg))
        return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="Axo", description="Axo, the taskbar axolotl")
    ap.add_argument("--log", metavar="FILE", help="append a debug log (for troubleshooting)")
    ap.add_argument("--lang", choices=["en", "ru"], help="force the pet's language")
    ap.add_argument("--idle-secs", type=float, default=60.0, help=argparse.SUPPRESS)
    ap.add_argument("--no-perch", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--test", action="store_true", help=argparse.SUPPRESS)
    args = ap.parse_args(argv)

    win.set_dpi_awareness()
    win.kernel32.GetModuleHandleW.restype = win.wt.HMODULE
    win.kernel32.GetModuleHandleW.argtypes = [win.wt.LPCWSTR]
    win.CreateMutexW(None, False, MUTEX)
    if ctypes.get_last_error() == win.ERROR_ALREADY_EXISTS:
        return 0                      # already running: keep the one that is there
    try:
        return App(args).run()
    except Exception:
        os.makedirs(os.path.join(os.environ.get("LOCALAPPDATA", "."), "Axo"), exist_ok=True)
        with open(os.path.join(os.environ.get("LOCALAPPDATA", "."), "Axo", "crash.log"), "w",
                  encoding="utf-8") as f:
            f.write(traceback.format_exc())
        return 1
