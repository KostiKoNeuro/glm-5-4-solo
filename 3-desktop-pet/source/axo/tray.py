"""Notification-area icon and its menu."""
from ctypes import byref

from . import win

WM_TRAY = win.WM_APP + 1
ID_FEED, ID_SLEEP, ID_EXIT = 1, 2, 3
LR_SHARED = 0x8000
NIF_INFO, NIIF_RESPECT_QUIET_TIME = 0x10, 0x80


class Tray:
    def __init__(self, hwnd, icon_path, tooltip):
        self.hwnd = hwnd
        self.added = False
        size = win.GetSystemMetrics(49) or 16          # SM_CXSMICON
        # LR_SHARED is required: Explorer draws the icon in its own process and silently drops
        # a non-shared handle (Shell_NotifyIcon still reports success).
        flags = win.LR_LOADFROMFILE | LR_SHARED
        hicon = win.LoadImageW(None, icon_path, win.IMAGE_ICON, size, size, flags)
        if not hicon:
            hicon = win.LoadImageW(None, icon_path, win.IMAGE_ICON, 0, 0, flags)
        self.hicon = hicon
        self.nid = win.NOTIFYICONDATAW()
        self.nid.cbSize = win.ctypes.sizeof(win.NOTIFYICONDATAW)
        self.nid.hWnd = hwnd
        self.nid.uID = 1
        self.nid.uFlags = win.NIF_MESSAGE | win.NIF_ICON | win.NIF_TIP | win.NIF_SHOWTIP
        self.nid.uCallbackMessage = WM_TRAY
        self.nid.hIcon = hicon
        self.nid.szTip = tooltip[:127]

    def add(self):
        if win.Shell_NotifyIconW(win.NIM_ADD, byref(self.nid)):
            self.added = True
        elif win.Shell_NotifyIconW(win.NIM_MODIFY, byref(self.nid)):   # left over from a crash
            self.added = True
        return self.added

    def remove(self):
        if self.added:
            win.Shell_NotifyIconW(win.NIM_DELETE, byref(self.nid))
            self.added = False

    def rect(self):
        """(hresult, rect) from the shell: S_OK (0) only if the tray is really showing the icon."""
        ident = win.NOTIFYICONIDENTIFIER()
        ident.cbSize = win.ctypes.sizeof(win.NOTIFYICONIDENTIFIER)
        ident.hWnd, ident.uID = self.nid.hWnd, self.nid.uID
        rc = win.RECT()
        hr = win.Shell_NotifyIconGetRect(byref(ident), byref(rc))
        return hr, (rc.left, rc.top, rc.right, rc.bottom)

    def notify(self, title, text):
        """Balloon / toast from the tray icon (used once, to point out where the icon lives)."""
        if not self.added:
            return
        nid = win.NOTIFYICONDATAW.from_buffer_copy(self.nid)
        nid.uFlags = NIF_INFO
        nid.szInfoTitle = title[:63]
        nid.szInfo = text[:255]
        nid.dwInfoFlags = NIIF_RESPECT_QUIET_TIME
        win.Shell_NotifyIconW(win.NIM_MODIFY, byref(nid))

    def menu(self, ui, sleeping):
        """Show the context menu; returns the chosen command id (0 if dismissed).

        SetForegroundWindow is needed for the menu to close when the user clicks elsewhere, so the
        previously focused window is remembered and given the focus back afterwards."""
        hmenu = win.CreatePopupMenu()
        win.AppendMenuW(hmenu, win.MF_STRING, ID_FEED, ui["feed"])
        win.AppendMenuW(hmenu, win.MF_STRING, ID_SLEEP, ui["wake"] if sleeping else ui["sleep"])
        win.AppendMenuW(hmenu, win.MF_SEPARATOR, 0, None)
        win.AppendMenuW(hmenu, win.MF_STRING, ID_EXIT, ui["exit"])
        x, y = win.cursor_pos()
        prev = win.GetForegroundWindow()
        win.SetForegroundWindow(self.hwnd)
        win.PostMessageW(self.hwnd, win.WM_NULL, 0, 0)
        cmd = win.TrackPopupMenuEx(
            hmenu, win.TPM_RETURNCMD | win.TPM_NONOTIFY | win.TPM_RIGHTBUTTON | win.TPM_BOTTOMALIGN,
            x, y, self.hwnd, None)
        win.DestroyMenu(hmenu)
        if prev and prev != self.hwnd and win.IsWindow(prev):
            win.SetForegroundWindow(prev)
        return cmd & 0xFFFF if cmd else 0
