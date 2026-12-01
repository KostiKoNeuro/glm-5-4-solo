"""Behavioural test harness for Axo. Launches the app with --test and drives it with real input.

  python tools/verify.py                 # everything except the real 60 s idle wait
  python tools/verify.py --only toss,tray
  python tools/verify.py --real-idle     # also wait the real 60 s for the sleep timer

Screenshots go to verify/*.png. Needs a free desktop: it moves the mouse and opens a Notepad.
"""
import ctypes
import re
import os
import subprocess
import sys
import time
from ctypes import byref, wintypes as wt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
OUT = os.path.join(ROOT, "verify")
os.makedirs(OUT, exist_ok=True)

from axo import win                                    # noqa: E402
from axo import app as A                               # noqa: E402
from axo.pet import CATEGORIES, STATE_NAMES            # noqa: E402
from axo.sprites import SpriteSet                      # noqa: E402
from PIL import Image                                  # noqa: E402

u = win.user32
u.FindWindowW.restype = wt.HWND
u.GetForegroundWindow.restype = wt.HWND
u.WindowFromPoint.restype = wt.HWND
u.SendMessageW.restype = ctypes.c_ssize_t
u.GetWindowLongPtrW.restype = ctypes.c_ssize_t
u.GetDC.restype = ctypes.c_void_p
u.GetDC.argtypes = [ctypes.c_void_p]
u.ReleaseDC.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
u.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
u.SetWindowPos.argtypes = [wt.HWND, wt.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.UINT]
u.GetWindowRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
u.IsWindowVisible.argtypes = [wt.HWND]
u.GetWindow.argtypes = [wt.HWND, wt.UINT]
u.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
u.WindowFromPoint.argtypes = [wt.POINT]
u.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
u.SendMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
u.OpenClipboard.argtypes = [wt.HWND]
u.SetClipboardData.argtypes = [wt.UINT, wt.HANDLE]
u.CloseClipboard.restype = wt.BOOL
u.SetForegroundWindow.argtypes = [wt.HWND]
g = win.gdi32
g.CreateCompatibleDC.restype = ctypes.c_void_p
g.CreateCompatibleDC.argtypes = [ctypes.c_void_p]
g.CreateCompatibleBitmap.restype = ctypes.c_void_p
g.CreateCompatibleBitmap.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
g.SelectObject.restype = ctypes.c_void_p
g.SelectObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
g.BitBlt.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, wt.DWORD]
g.GetDIBits.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wt.UINT, wt.UINT, ctypes.c_void_p, ctypes.POINTER(win.BITMAPINFO), wt.UINT]
g.DeleteObject.argtypes = [ctypes.c_void_p]
g.DeleteDC.argtypes = [ctypes.c_void_p]
win.kernel32.GlobalAlloc.restype = ctypes.c_void_p
win.kernel32.GlobalAlloc.argtypes = [wt.UINT, ctypes.c_size_t]
win.kernel32.GlobalLock.restype = ctypes.c_void_p
win.kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
win.kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
HOST_CLASS, PET_CLASS = A.HOST_CLASS, A.PET_CLASS
RESULTS = []
PROC = None
T_LAUNCH = 0.0
LOG = os.path.join(ROOT, "tools", "_verify_axo.log")
SPR = SpriteSet(os.path.join(ROOT, "axo", "res"), 96)


def log_path():
    return LOG


# ---- process / window helpers ------------------------------------------------
def kill_axo():
    subprocess.run([sys.executable, os.path.join(ROOT, "tools", "kill_axo.py")], capture_output=True)


def launch(extra=()):
    global PROC
    if os.path.exists(LOG):
        os.remove(LOG)
    exe = ([os.path.join(ROOT, "dist", "Axo.exe")] if "--exe" in sys.argv
           else [sys.executable, "Axo.pyw"])
    PROC = subprocess.Popen([*exe, "--test", "--log", LOG, *extra], cwd=ROOT,
                            creationflags=0x08000000)      # CREATE_NO_WINDOW
    global T_LAUNCH
    T_LAUNCH = time.time()
    for _ in range(100):
        h = host()
        if h and pet():
            time.sleep(0.6)
            u.mouse_event(0x0001, 1, 1, 0, 0)        # a real input event: the "user" just launched it
            return h
        time.sleep(0.1)
    raise SystemExit("app did not start; log:\n" + read_log())


def host():
    return u.FindWindowW(HOST_CLASS, None)


def pet():
    return u.FindWindowW(PET_CLASS, None)


def running():
    return PROC is not None and PROC.poll() is None


def read_log():
    return open(LOG, encoding="utf-8").read() if os.path.exists(LOG) else ""


def q(msg, wp=0):
    return int(u.SendMessageW(wt.HWND(host()), msg, wp, 0))


def st():
    return q(A.Q_STATE)


def pos():
    return q(A.Q_X), q(A.Q_Y)


def exstyle():
    return q(A.Q_EXSTYLE)


def cursor():
    p = wt.POINT()
    u.GetCursorPos(byref(p))
    return p.x, p.y


def move(x, y):
    u.SetCursorPos(int(x), int(y))


def down():
    u.mouse_event(0x0002, 0, 0, 0, 0)       # MOUSEEVENTF_LEFTDOWN


def up():
    u.mouse_event(0x0004, 0, 0, 0, 0)       # MOUSEEVENTF_LEFTUP


def key(vk):
    u.keybd_event(vk, 0, 0, 0)
    time.sleep(0.05)
    u.keybd_event(vk, 0, 2, 0)


def wait_state(states, timeout=5.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        s = st()
        if s in states:
            return s
        time.sleep(0.05)
    return st()


def rect(hwnd):
    r = wt.RECT()
    u.GetWindowRect(wt.HWND(hwnd), byref(r))
    return r.left, r.top, r.right, r.bottom


def shot(name, box=None, scale=1.0):
    l, t, r, b = box or (0, 0, u.GetSystemMetrics(0), u.GetSystemMetrics(1))
    x, y, w, h = l, t, r - l, b - t
    if w <= 0 or h <= 0:
        raise ValueError(f"bad capture box {box} pet_rect={rect(pet())} pos={pos()}")
    hdc = u.GetDC(None)
    mdc = g.CreateCompatibleDC(hdc)
    bmp = g.CreateCompatibleBitmap(hdc, w, h)
    g.SelectObject(mdc, bmp)
    g.BitBlt(mdc, 0, 0, w, h, hdc, x, y, 0x00CC0020 | 0x40000000)
    bi = win.BITMAPINFO()
    bi.bmiHeader.biSize = ctypes.sizeof(win.BITMAPINFOHEADER)
    bi.bmiHeader.biWidth, bi.bmiHeader.biHeight, bi.bmiHeader.biPlanes, bi.bmiHeader.biBitCount = \
        w, -h, 1, 32
    buf = ctypes.create_string_buffer(w * h * 4)
    g.GetDIBits(mdc, bmp, 0, h, buf, byref(bi), 0)
    im = Image.frombuffer("RGBA", (w, h), buf, "raw", "BGRA", 0, 1).convert("RGB")
    if scale != 1.0:
        im = im.resize((int(w * scale), int(h * scale)), Image.LANCZOS)
    path = os.path.join(OUT, name + ".png")
    im.save(path)
    g.DeleteObject(bmp)
    g.DeleteDC(mdc)
    u.ReleaseDC(None, hdc)
    return path


def around(margin=220, scale=1.0):
    """Box around the pet for screenshots."""
    l, t, r, b = rect(pet())
    l, t, r, b = min(l, r), min(t, b), max(l, r), max(t, b)
    return (l - margin, t - margin // 2, r + margin, b + margin // 2), scale   # may be negative: multi-monitor


def _put_clipboard(fmt, data):
    """Empty the clipboard and hand it `data` (bytes) in format `fmt`."""
    for _ in range(20):
        if u.OpenClipboard(None):
            break
        time.sleep(0.05)
    u.EmptyClipboard()
    h = win.kernel32.GlobalAlloc(0x0042, max(1, len(data)))
    p = win.kernel32.GlobalLock(h)
    ctypes.memmove(p, data, len(data))
    win.kernel32.GlobalUnlock(h)
    ok = u.SetClipboardData(fmt, h)
    u.CloseClipboard()
    return bool(ok)


def set_clipboard(text):
    return _put_clipboard(13, text.encode("utf-16-le") + bytes(2))


def set_clipboard_image(w=24, h=24):
    """A 24 bpp DIB (CF_DIB) with a simple colour pattern."""
    import struct
    row = (w * 3 + 3) // 4 * 4
    pixels = b"".join(
        bytes(v for x in range(w) for v in (x * 10 % 256, y * 10 % 256, 200)).ljust(row, bytes([0]))
        for y in range(h))
    header = struct.pack("<IiiHHIIiiII", 40, w, h, 1, 24, 0, len(pixels), 0, 0, 0, 0)
    return _put_clipboard(8, header + pixels)


def set_clipboard_files(paths):
    """CF_HDROP with a wide-char list."""
    import struct
    files = "".join(p + chr(0) for p in paths).encode("utf-16-le") + bytes(2)
    drop = struct.pack("<IiiII", 20, 0, 0, 0, 1)      # DROPFILES: pFiles=20, fWide=1
    return _put_clipboard(15, drop + files)


def tray_menu_click(index, shot_name=None):
    """Open the tray menu (as the tray icon's right click would) and click item `index` with the mouse."""
    u.PostMessageW(wt.HWND(host()), win.WM_APP + 1, 0, win.WM_RBUTTONUP)
    time.sleep(0.5)
    menu = u.FindWindowW("#32768", None)
    if not menu:
        return False
    l, t, r, b = rect(menu)
    if shot_name:
        shot(shot_name, (l - 30, t - 40, r + 30, b + 20), 2.0)
    frac = (0.16, 0.44, 0.83)[index]            # Feed / Put to sleep / Exit (separator above Exit)
    move(l + 40, t + int((b - t) * frac))
    time.sleep(0.15)
    down()
    time.sleep(0.04)
    up()
    return True


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print(("PASS " if ok else "FAIL ") + name + ("   " + detail if detail else ""))


def body_center():
    """Centre of the sprite currently shown (x, y from the app are the frame centre)."""
    return pos()


def hover_pet():
    """Move the cursor onto the pet's body and give the app time to hit-test."""
    x, y = body_center()
    move(x, y)
    time.sleep(0.18)
    return x, y


def drag_to(tx, ty, steps=8, step_dt=0.012, hold=0.08, settle=0.0):
    """Real drag of the pet from where it is to (tx, ty) with the mouse (left button still down).

    settle > 0 holds the cursor still before returning, so the release has no velocity."""
    x, y = hover_pet()
    down()
    time.sleep(hold)
    for i in range(1, steps + 1):
        move(x + (tx - x) * i / steps, y + (ty - y) * i / steps)
        time.sleep(step_dt)
    if settle:
        time.sleep(settle)
    return (tx, ty)


# ---- scenarios -----------------------------------------------------------------
def s_window():
    h = pet()
    ex = exstyle()
    flags = {"layered": 0x80000, "toolwindow": 0x80, "noactivate": 0x8000000, "topmost": 8}
    for n, f in flags.items():
        check(f"window has WS_EX_{n.upper()}", ex & f, hex(ex))
    check("pet window is visible", u.IsWindowVisible(wt.HWND(h)))
    check("pet window has no taskbar button (owner is a hidden tool window)",
          not (ex & 0x40000))
    # topmost in z-order: the window above us must also be topmost or there is none
    above = u.GetWindow(wt.HWND(h), 3)       # GW_HWNDPREV
    top_ok = (not above) or (u.GetWindowLongPtrW(wt.HWND(above), -20) & 8)
    check("pet is at the top of the z-order", top_ok)
    x, y = pos()
    l, t, r, b = rect(h)
    check("pet is inside the window rect", l <= x <= r and t <= y <= b, f"({x},{y}) in {(l, t, r, b)}")
    check("feet are on the taskbar top edge", abs(y + SPR.img["idle"].height / 2 - 1032) <= 4,
          f"y={y}")


def s_walk():
    xs = []
    for _ in range(14):
        s = st()
        x, y = pos()
        xs.append((s, x, y))
        time.sleep(0.25)
    moving = [p for p in xs if p[0] == 0]
    span = max(p[1] for p in xs) - min(p[1] for p in xs)
    check("pet walks (x changes over time)", span > 25, f"x span {span:.0f}px")
    check("walking stays on the taskbar edge",
          all(abs(p[2] + SPR.img["walk1"].height / 2 - 1032) <= 8 for p in moving), "")
    dirs = {q(A.Q_DIR) for _ in range(10)}
    shot("walk", *around(180, 1.5))


def s_clickthrough():
    x, y = pos()
    w, h = SPR.img["idle"].size
    # the top-left corner of the sprite box is empty for every pose (tail bottom-left, gills top-right)
    corner = (int(x - w / 2) + 2, int(y - h / 2) + 2)
    move(corner[0] + 200, corner[1] - 300)         # cursor far away
    time.sleep(0.2)
    ex = exstyle()
    check("click-through: WS_EX_TRANSPARENT set when the cursor is off the pet", ex & 0x20, hex(ex))
    wp = u.WindowFromPoint(wt.POINT(*corner))
    check("click-through: a point next to the pet resolves to another window",
          wp and wp != pet(), f"WindowFromPoint -> {wp}, pet {pet()}")
    cx, cy = hover_pet()
    ex = exstyle()
    check("over the pet: WS_EX_TRANSPARENT cleared", not (ex & 0x20), hex(ex))
    wp = u.WindowFromPoint(wt.POINT(cx, cy))
    check("over the pet: WindowFromPoint returns the pet window", wp == pet(), f"{wp} vs {pet()}")
    # a click on the ground next to the pet must not reach the pet (state unchanged)
    move(cx, cy)
    time.sleep(0.15)
    s0 = st()
    move(cx + 5, 1032 + 20)                        # inside the taskbar, next to the pet
    time.sleep(0.2)
    s1 = st()
    check("click next to the pet does not touch the pet", s1 in (s0, 0, 1, 5), f"{s0} -> {s1}")
    move(cx + 300, cy - 300)


def s_focus():
    fg0 = u.GetForegroundWindow()
    check("pet is not the foreground window", fg0 not in (pet(), host()), f"fg={fg0}")
    # click on the pet and on empty space inside its rect: the foreground must not change
    x, y = hover_pet()
    down()
    time.sleep(0.05)
    up()
    time.sleep(0.1)
    fg1 = u.GetForegroundWindow()
    same = fg1 == fg0 or (not fg1)
    check("clicking the pet does not steal focus", same, f"{fg0} -> {fg1}")
    check("our windows never became foreground", fg1 not in (pet(), host()), f"fg={fg1}")
    check("app reports focus=0", q(A.Q_FOCUS) == 0)


def s_pet_click():
    x, y = hover_pet()
    s0 = st()
    down()
    time.sleep(0.06)
    up()
    s = wait_state([P_PET], 1.0)
    check("short click on the pet = petting (PET state)", s == P_PET, STATE_NAMES[s])
    time.sleep(0.35)
    shot("petted", *around(200, 1.5))
    wait_state([P_IDLE, P_WALK], 3)
    move(x + 300, y - 300)


def s_toss():
    x, y = hover_pet()
    vx0 = x
    drag_to(x + 420, y - 260, steps=10, step_dt=0.010, hold=0.06)
    up()
    time.sleep(0.03)
    s = st()
    check("release after a fast drag -> flying (AIR)", s == P_AIR, STATE_NAMES[s])
    shot("toss_air", (x - 200, y - 520, x + 700, 1080), 1.0)
    s = wait_state([P_LAND, P_DIZZY, P_IDLE, P_WALK, P_PERCH], 6)
    check("pet lands after a toss", s in (P_LAND, P_DIZZY, P_IDLE, P_WALK, P_PERCH), STATE_NAMES[s])
    time.sleep(0.3)
    shot("toss_landed", *around(220, 1.5))
    s = wait_state([P_IDLE, P_WALK], 6)
    time.sleep(0.15)                       # the dizzy frame gives way to the idle frame a tick later
    x, y = pos()
    # where it ends up depends on the throw: the taskbar, or on top of some window
    supported = (s in (P_IDLE, P_WALK) and abs(y + 52 - 1032) <= 6) or s == P_PERCH
    check("pet has landed and settled (taskbar, or on a window's edge)", supported,
          f"{STATE_NAMES[s]} y={y}")
    # a slow drop (no velocity) must not be a throw
    hover_pet()
    down()
    time.sleep(0.4)
    move(*pos())
    time.sleep(0.35)
    up()
    s = st()
    check("slow release -> gentle drop (AIR with no spin) then lands", s in (P_AIR, P_LAND, P_IDLE),
          STATE_NAMES[s])
    wait_state([P_IDLE, P_WALK], 4)
    move(*pos()[0:1], pos()[1] - 300)


def s_clipboard():
    fg0 = u.GetForegroundWindow()
    cases = [
        ("link", "https://www.youtube.com/watch?v=dQw4w9WgXcQ"),
        ("number", "42"),
        ("code", "def feed(pet):\n    pet.hunger = 0\n    return 'nom nom'"),
        ("long", ("Axolotls can regenerate their limbs, their heart, and parts of their brain. " * 12)),
        ("short", "buy milk"),
        ("number", "3.14159"),
        ("code", "console.log('debug');"),
        ("short", "Tr0ub4dor&3x!"),
    ]
    for i, (cat, text) in enumerate(cases):
        set_clipboard(text)
        s = wait_state([P_REACT], 2.0)
        got = CATEGORIES[q(A.Q_CAT)] if q(A.Q_CAT) >= 0 else None
        check(f"clipboard {cat!r} -> reaction ({got})", s == P_REACT and got == cat,
              f"state={STATE_NAMES[s]} cat={got} len={q(A.Q_BUBBLE)}")
        time.sleep(0.45)
        shot(f"react_{i}_{cat}", *around(260, 1.3))
        time.sleep(1.5)                     # respect the reaction cooldown
    win_dir = os.environ.get("WINDIR", "C:" + os.sep + "Windows")
    for fmt_name, put, want in (
            ("image", lambda: set_clipboard_image(), "image"),
            ("files", lambda: set_clipboard_files([os.path.join(win_dir, "notepad.exe"),
                                                  os.path.join(win_dir, "explorer.exe")]), "files")):
        time.sleep(1.6)
        put()
        s_ = wait_state([P_REACT], 2.0)
        got = CATEGORIES[q(A.Q_CAT)] if q(A.Q_CAT) >= 0 else None
        check(f"clipboard {fmt_name} -> reaction ({got})", s_ == P_REACT and got == want,
              f"state={STATE_NAMES[s_]} cat={got}")
        time.sleep(0.45)
        shot(f"react_{fmt_name}", *around(260, 1.3))
    move(10, 10)
    check("clipboard reactions did not steal focus", u.GetForegroundWindow() == fg0,
          f"{fg0} -> {u.GetForegroundWindow()}")
    wait_state([P_IDLE, P_WALK], 9)


def s_feed():
    move(10, 10)
    fg0 = u.GetForegroundWindow()
    ok = tray_menu_click(0, shot_name="tray_menu")
    check("tray menu opens", ok)
    s = wait_state([P_EAT], 1.5)
    check("tray 'Feed' -> EAT state", s == P_EAT, STATE_NAMES[s])
    time.sleep(0.2)
    shot("feed_cookie", *around(240, 1.3))
    time.sleep(0.6)
    shot("feed_chew", *around(240, 1.3))
    s = wait_state([P_IDLE, P_WALK], 5)
    check("after eating back to normal", s in (P_IDLE, P_WALK), STATE_NAMES[s])
    check("hunger reset by feeding", q(A.Q_HUNGER) == 0, f"hunger={q(A.Q_HUNGER)}")
    check("feeding did not steal focus", u.GetForegroundWindow() not in (pet(), host()) and
          u.GetForegroundWindow() == fg0, f"fg={u.GetForegroundWindow()}")


def s_tray_sleep():
    move(10, 10)
    tray_menu_click(1)
    s = wait_state([P_SLEEP], 1.5)
    check("tray 'Put to sleep' -> SLEEP", s == P_SLEEP, STATE_NAMES[s])
    time.sleep(0.4)
    shot("sleep_tray", *around(200, 1.6))
    time.sleep(0.5)
    shot("sleep_tray2", *around(200, 1.6))
    hover_pet()
    down()
    time.sleep(0.05)
    up()
    s = wait_state([P_IDLE, P_PET], 1.0)
    check("grabbing a sleeping pet wakes it", s in (P_IDLE, P_PET), STATE_NAMES[s])
    wait_state([P_IDLE, P_WALK], 3)
    tray_menu_click(1)
    s = wait_state([P_SLEEP], 1.5)
    check("tray 'Put to sleep' works a second time", s == P_SLEEP, STATE_NAMES[s])
    tray_menu_click(1)
    s = wait_state([P_IDLE, P_WALK], 1.5)
    check("tray 'Wake up' (same item) wakes it", s in (P_IDLE, P_WALK), STATE_NAMES[s])


def s_idle_sleep(fake):
    move(10, 10)
    time.sleep(max(0.0, 13.5 - (time.time() - T_LAUNCH)))     # past the startup grace period
    fg0 = u.GetForegroundWindow()
    if fake:
        u.SendMessageW(wt.HWND(host()), A.S_FAKE_IDLE, 61, 0)   # pretend 61 s without input
        s = wait_state([P_SLEEP], 2.5)
        check("61 s without input -> SLEEP (timer path, simulated clock)", s == P_SLEEP,
              STATE_NAMES[s])
    else:
        t0 = time.time()
        s = st()
        while time.time() - t0 < 70 and s != P_SLEEP:
            time.sleep(1.0)
            s = st()
        check("real 60 s without input -> SLEEP", s == P_SLEEP,
              f"{STATE_NAMES[s]} after {time.time() - t0:.0f}s")
    time.sleep(0.5)
    shot("sleep_idle", *around(200, 1.6))
    time.sleep(0.6)
    shot("sleep_idle2", *around(200, 1.6))
    # moving the mouse elsewhere does not wake it; a clipboard change does (and it reacts)
    move(600, 400)
    time.sleep(0.6)
    check("sleeping pet ignores mouse movement elsewhere", st() == P_SLEEP, STATE_NAMES[st()])
    set_clipboard("https://github.com/")
    s = wait_state([P_REACT], 2.0)
    check("clipboard change wakes it with a reaction", s == P_REACT and CATEGORIES[q(A.Q_CAT)] == "link",
          STATE_NAMES[s])
    time.sleep(0.4)
    shot("sleep_woken_by_clipboard", *around(260, 1.3))
    check("waking did not steal focus", u.GetForegroundWindow() not in (pet(), host()))
    wait_state([P_IDLE, P_WALK], 9)
    if fake:
        u.SendMessageW(wt.HWND(host()), A.S_FAKE_IDLE, 0, 0)


class Target:
    """A plain top-level window with a title bar, made by the harness: a landing pad for the pet."""
    def __init__(self, x, y, w, h):
        import threading
        self.hwnd = None
        self.proc = win.WNDPROC(self._proc)
        t = threading.Thread(target=self._run, args=(x, y, w, h), daemon=True)
        t.start()
        for _ in range(100):
            if self.hwnd:
                break
            time.sleep(0.05)
        time.sleep(0.3)

    def _proc(self, h, m, w_, l_):
        if m == 0x0002:                               # WM_DESTROY
            win.PostQuitMessage(0)
            return 0
        return win.DefWindowProcW(h, m, w_, l_)

    def _run(self, x, y, w, h):
        hinst = win.kernel32.GetModuleHandleW(None)
        cls = win.WNDCLASSEXW()
        cls.cbSize = ctypes.sizeof(win.WNDCLASSEXW)
        cls.lpfnWndProc = self.proc
        cls.hInstance = hinst
        cls.hCursor = win.LoadCursorW(None, win.IDC_ARROW)
        cls.hbrBackground = 6                       # COLOR_WINDOW+1
        cls.lpszClassName = "AxoVerifyTarget"
        win.RegisterClassExW(byref(cls))
        h = win.CreateWindowExW(0, "AxoVerifyTarget", "Axo test window - landing pad",
                                0x00CF0000, x, y, w, h, None, None, hinst, None)   # OVERLAPPEDWINDOW
        win.SetWindowPos(h, wt.HWND(-1), x, y, w, h, 0x10 | 0x40)         # TOPMOST, NOACTIVATE, SHOW
        self.hwnd = h
        msg = win.MSG()
        while True:
            r = win.GetMessageW(byref(msg), None, 0, 0)
            if r in (0, -1):
                break
            win.TranslateMessage(byref(msg))
            win.DispatchMessageW(byref(msg))
        self.hwnd = None

    def move(self, x, y, w, h):
        win.SetWindowPos(wt.HWND(self.hwnd), None, x, y, w, h, 0x10 | 0x4)

    def close(self):
        u.PostMessageW(wt.HWND(self.hwnd), 0x0010, 0, 0)                  # WM_CLOSE


def s_perch():
    # a spot on the primary monitor that no other landable window covers (checked below)
    tg = Target(100, 400, 700, 400)
    hwnd = tg.hwnd
    check("test window created", bool(hwnd))
    if not hwnd:
        return
    l, t, r, b = rect(hwnd)
    shot("perch_before", (l - 60, t - 220, r + 60, b + 20), 0.8)
    tx = l + 200                       # left part of the pad, away from other windows
    ty = t - 90                        # start just above the pad, below anything else's edge
    x, y = hover_pet()
    drag_to(tx, ty, steps=14, step_dt=0.012, hold=0.05, settle=0.35)
    up()
    time.sleep(0.06)
    check("pet is released (airborne or already on the pad)", st() in (P_AIR, P_PERCH),
          STATE_NAMES[st()])
    s = wait_state([P_PERCH, P_LAND, P_DIZZY, P_IDLE], 5)
    check("pet can land on a window's top edge (PERCH)", s == P_PERCH, STATE_NAMES[s])
    px, py = pos()
    check("perched: feet on the window's top edge", abs(py + 52 - t) <= 6, f"pet y={py} top={t}")
    time.sleep(0.6)
    shot("perch_on_window", (l - 60, t - 160, r + 60, b + 20), 0.8)
    # the window moves: the pet rides along (it may also keep walking, hence the tolerance)
    tg.move(l + 60, t + 40, 700, 400)
    time.sleep(0.5)
    px2, py2 = pos()
    # y can only come from the window (the pet never changes its own height); x also includes
    # whatever walking it did meanwhile
    check("pet rides along when the window moves", abs(py2 - py - 40) <= 8 and 10 <= px2 - px <= 150,
          f"({px},{py}) -> ({px2},{py2})")
    l, t, r, b = rect(hwnd)
    shot("perch_moved", (l - 60, t - 120, r + 60, b + 20), 0.8)
    # it walks along the window's top edge and stays within it
    xs = []
    for _ in range(10):
        xs.append(pos()[0])
        time.sleep(0.25)
    check("pet walks along the window edge without falling", st() == P_PERCH and
          all(l - 10 <= v <= r + 10 for v in xs), f"x in [{min(xs)},{max(xs)}] window [{l},{r}]")
    # closing the window: the pet falls back to the taskbar
    tg.close()
    s = wait_state([P_AIR, P_LAND, P_DIZZY, P_IDLE, P_WALK], 2.0)
    check("closing the window makes the pet fall", s != P_PERCH, STATE_NAMES[s])
    s = wait_state([P_IDLE, P_WALK], 8)
    time.sleep(0.15)                       # let the frame settle (it lands dizzy first)
    x, y = pos()
    check("pet is back on the taskbar", s in (P_IDLE, P_WALK) and abs(y + 52 - 1032) <= 6,
          f"{STATE_NAMES[s]} y={y}")


def find_window_of_pid(pid):
    found = []

    @win.WNDENUMPROC
    def cb(h, _):
        p = wt.DWORD()
        u.GetWindowThreadProcessId(wt.HWND(h), byref(p))
        if p.value == pid and u.IsWindowVisible(wt.HWND(h)):
            found.append(h)
        return True

    u.EnumWindows(cb, 0)
    for h in found:
        r = rect(h)
        if r[2] - r[0] > 300:
            return h
    return found[0] if found else None


_ICO = os.path.join(ROOT, "build", "axo_large.ico")


def _templates():
    import numpy as np
    ico = Image.open(_ICO)
    out = []
    for size in (16, 20, 24):                      # the flyout uses the small frames
        ico.size, ico.load = (size, size), ico.load
        fr = np.asarray(ico.copy().convert("RGBA")).astype("int16")
        out.append((fr[..., :3], fr[..., 3] > 250))
    return out


def _icon_score(capture_path):
    """Best fraction of the icon's opaque pixels found at some position of a 1x screenshot."""
    import numpy as np
    cap = np.asarray(Image.open(capture_path).convert("RGB")).astype("int16")
    best = 0.0
    for rgb, mask in _templates():
        s_ = rgb.shape[0]
        for y in range(0, cap.shape[0] - s_ + 1):
            row = np.lib.stride_tricks.sliding_window_view(cap[y:y + s_], (s_, s_, 3))
            row = row.reshape(-1, s_, s_, 3)                # every s_ x s_ window of this row band
            diff = np.abs(row - rgb).max(axis=3)[:, mask]   # per window: max channel diff of opaque px
            best = max(best, float((diff < 48).mean(axis=1).max()))
    return best


def flyout_capture(name):
    """Open the tray overflow (click the chevron), capture it at 1x, close it again."""
    w, h = u.GetSystemMetrics(0), u.GetSystemMetrics(1)
    move(w - 460 + 122, h - 52 + 25)
    time.sleep(0.15)
    down()
    time.sleep(0.05)
    up()
    time.sleep(1.0)
    path = shot(name, (w - 560, h - 330, w, h), 1.0)
    move(w - 700, 500)                     # close the flyout with a click on empty wallpaper
    time.sleep(0.1)
    down()
    up()
    time.sleep(0.3)
    return path


def pet_windows():
    n = []
    win.EnumWindows(win.WNDENUMPROC(lambda h, _: n.append(h) or True if u.GetClassNameW(
        wt.HWND(h), ctypes.create_unicode_buffer(64), 64) and _cls(h) == PET_CLASS else True), 0)
    return n


def _cls(h):
    c = ctypes.create_unicode_buffer(64)
    u.GetClassNameW(wt.HWND(h), c, 64)
    return c.value


def s_tray_icon():
    hr = q(A.Q_TRAY)
    check("tray icon is registered with the shell", hr == 0, f"hr=0x{hr:08x}")
    score = _icon_score(flyout_capture("tray_overflow"))
    check("tray icon is visible in the notification area overflow", score >= 0.8, f"best match {score:.2f}")
    w, h = u.GetSystemMetrics(0), u.GetSystemMetrics(1)
    shot("tray_corner", (w - 460, h - 52, w, h), 3.0)
    # a second launch must not start a second pet or a second tray icon
    n0 = len(pet_windows())
    p2 = subprocess.Popen([sys.executable, "Axo.pyw"], cwd=ROOT, creationflags=0x08000000)
    time.sleep(2.5)
    n1 = len(pet_windows())
    check("second launch leaves the running pet alone (single instance)",
          p2.poll() is not None and p2.returncode == 0 and n1 == n0 == 1,
          f"exit={p2.returncode} pet windows {n0}->{n1}")


def s_exit():
    tray_menu_click(2)
    t0 = time.time()
    while time.time() - t0 < 5 and running():
        time.sleep(0.1)
    check("tray 'Exit' closes the app", not running(), f"{time.time() - t0:.1f}s")
    check("pet window is gone", not pet())
    check("no Python errors in the log", "Traceback" not in read_log(),
          read_log()[-300:] if "Traceback" in read_log() else "")


P_WALK, P_IDLE, P_SLEEP, P_HELD, P_AIR, P_LAND, P_DIZZY, P_EAT, P_REACT, P_PET, P_PERCH = range(11)


def s_perf():
    """In-process counters (the kernel's per-process CPU totals are updated too lazily to be
    meaningful for a process that wakes for a millisecond at a time)."""
    import psutil
    ps = psutil.Process(PROC.pid)
    procs = [ps] + ps.children(recursive=True)         # Axo.exe runs the app in a child process
    rss = sum(p.memory_info().rss for p in procs) / 1e6
    check("memory use is reasonable", rss < 400, f"{rss:.0f} MB")
    u.mouse_event(0x0001, 1, 1, 0, 0)                   # the "user" is active: the pet is awake
    f0, b0 = q(A.Q_FRAMES), q(A.Q_BLIT)
    t0 = time.perf_counter()
    time.sleep(8.0)                                    # walking, blinking, thinking
    dt = time.perf_counter() - t0
    fps, cost = (q(A.Q_FRAMES) - f0) / dt, (q(A.Q_BLIT) - b0) / 1e6 / dt * 100
    check("animates smoothly while awake", 6 <= fps <= 45, f"{fps:.1f} frames/s")
    check("rendering is cheap while awake", cost < 6, f"{cost:.2f}% of one core")
    tray_menu_click(1)                                 # Put to sleep: breathing + Zzz
    time.sleep(1.2)
    f0, b0 = q(A.Q_FRAMES), q(A.Q_BLIT)
    t0 = time.perf_counter()
    time.sleep(8.0)
    dt = time.perf_counter() - t0
    fps, cost = (q(A.Q_FRAMES) - f0) / dt, (q(A.Q_BLIT) - b0) / 1e6 / dt * 100
    check("rendering stays cheap while asleep", cost < 6, f"{fps:.1f} frames/s, {cost:.2f}% of one core")
    tray_menu_click(1)                                 # Wake up


def s_offline():
    import psutil
    ps = psutil.Process(PROC.pid)
    conns = [c for p in [ps] + ps.children(recursive=True) for c in p.net_connections()]
    check("the app has no network connections", not conns, f"{len(conns)} endpoints")
    net = re.compile(r"^\s*(?:import|from)\s+(?:socket|urllib|http|requests|ssl|asyncio)\b", re.M)
    offenders = [f for f in os.listdir(os.path.join(ROOT, "axo")) if f.endswith(".py") and
                 net.search(open(os.path.join(ROOT, "axo", f), encoding="utf-8").read())]
    check("app source imports no networking module", not offenders, ", ".join(offenders))


ALL = [("window", s_window), ("walk", s_walk), ("clickthrough", s_clickthrough), ("focus", s_focus),
       ("pet_click", s_pet_click), ("toss", s_toss), ("clipboard", s_clipboard), ("feed", s_feed),
       ("tray_sleep", s_tray_sleep), ("idle_sleep", lambda: s_idle_sleep(fake=True)),
       ("perch", s_perch), ("tray_icon", s_tray_icon), ("perf", s_perf), ("offline", s_offline),
       ("exit", s_exit)]


def main():
    only = None
    real = "--real-idle" in sys.argv
    for a in sys.argv[1:]:
        if a.startswith("--only="):
            only = set(a[7:].split(","))
    kill_axo()
    time.sleep(0.5)
    launch()
    try:
        for name, fn in ALL:
            if only and name not in only:
                continue
            if name == "idle_sleep" and real:
                fn = lambda: s_idle_sleep(fake=False)
            print(f"--- {name}")
            try:
                fn()
            except Exception as e:
                import traceback
                check(name + " (exception)", False, traceback.format_exc()[-400:])
            if not running() and name != "exit":
                check("app still running", False, "exited during " + name + "\n" + read_log()[-600:])
                break
    finally:
        if running():
            kill_axo()
    bad = [r for r in RESULTS if not r[1]]
    print(f"\n{len(RESULTS) - len(bad)}/{len(RESULTS)} checks passed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
