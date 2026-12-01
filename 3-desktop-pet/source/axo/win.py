"""Win32 bindings (ctypes) — only what Axo needs, declared 64-bit safe."""
import ctypes
from ctypes import wintypes as wt

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
shell32 = ctypes.WinDLL("shell32", use_last_error=True)
dwmapi = ctypes.WinDLL("dwmapi", use_last_error=True)
shcore = ctypes.WinDLL("shcore", use_last_error=True)

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)
WNDENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

# --- window styles / ex styles -------------------------------------------------
WS_POPUP = 0x80000000
WS_CAPTION = 0x00C00000
WS_VISIBLE = 0x10000000
WS_EX_LAYERED = 0x00080000
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_APPWINDOW = 0x00040000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_NOACTIVATE = 0x08000000
WS_EX_TOPMOST = 0x00000008

HWND_TOPMOST = wt.HWND(-1)
SWP_NOSIZE, SWP_NOMOVE, SWP_NOZORDER, SWP_NOACTIVATE = 0x1, 0x2, 0x4, 0x10
SW_SHOWNOACTIVATE = 4
ULW_ALPHA = 2
AC_SRC_OVER, AC_SRC_ALPHA = 0, 1
GWL_STYLE, GWL_EXSTYLE = -16, -20
HTCLIENT, HTTRANSPARENT = 1, -1
DIB_RGB_COLORS = 0
IMAGE_ICON, LR_LOADFROMFILE = 1, 0x10
GA_ROOT = 2
MONITOR_DEFAULTTONULL, MONITOR_DEFAULTTONEAREST = 0, 2
DWMWA_EXTENDED_FRAME_BOUNDS, DWMWA_CLOAKED = 9, 14
ABM_GETSTATE, ABM_GETTASKBARPOS = 4, 5
ABS_AUTOHIDE, ABE_LEFT, ABE_TOP, ABE_RIGHT, ABE_BOTTOM = 1, 0, 1, 2, 3
NIM_ADD, NIM_MODIFY, NIM_DELETE = 0, 1, 2
NIF_MESSAGE, NIF_ICON, NIF_TIP, NIF_SHOWTIP = 0x1, 0x2, 0x4, 0x80
MF_STRING, MF_SEPARATOR = 0x0, 0x800
TPM_LEFTALIGN, TPM_LEFTBUTTON, TPM_RIGHTBUTTON = 0x0, 0x0, 0x2
TPM_BOTTOMALIGN, TPM_NONOTIFY, TPM_RETURNCMD = 0x20, 0x80, 0x100
CF_UNICODETEXT, CF_DIB, CF_DIBV5, CF_HDROP = 13, 8, 17, 15
IDC_HAND, IDC_ARROW = ctypes.c_void_p(32649), ctypes.c_void_p(32512)

# --- messages ------------------------------------------------------------------
WM_NULL, WM_DESTROY, WM_CLOSE = 0x0, 0x2, 0x10
WM_QUERYENDSESSION, WM_ENDSESSION = 0x11, 0x16
WM_SETCURSOR, WM_SETTINGCHANGE = 0x20, 0x1A
WM_TIMER, WM_MOUSEMOVE = 0x113, 0x200
WM_LBUTTONDOWN, WM_LBUTTONUP, WM_LBUTTONDBLCLK = 0x201, 0x202, 0x203
WM_RBUTTONUP, WM_MBUTTONUP = 0x205, 0x208
WM_CAPTURECHANGED = 0x215
WM_DISPLAYCHANGE, WM_DPICHANGED = 0x7E, 0x2E0
WM_CLIPBOARDUPDATE = 0x031D
WM_CONTEXTMENU = 0x007B
WM_APP = 0x8000


class WNDCLASSEXW(ctypes.Structure):
    _fields_ = [("cbSize", wt.UINT), ("style", wt.UINT), ("lpfnWndProc", WNDPROC),
                ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int),
                ("hInstance", wt.HINSTANCE), ("hIcon", wt.HICON), ("hCursor", wt.HANDLE),
                ("hbrBackground", wt.HBRUSH), ("lpszMenuName", wt.LPCWSTR),
                ("lpszClassName", wt.LPCWSTR), ("hIconSm", wt.HICON)]


class BLENDFUNCTION(ctypes.Structure):
    _fields_ = [("BlendOp", ctypes.c_byte), ("BlendFlags", ctypes.c_byte),
                ("SourceConstantAlpha", ctypes.c_byte), ("AlphaFormat", ctypes.c_byte)]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG),
                ("biPlanes", wt.WORD), ("biBitCount", wt.WORD), ("biCompression", wt.DWORD),
                ("biSizeImage", wt.DWORD), ("biXPelsPerMeter", wt.LONG),
                ("biYPelsPerMeter", wt.LONG), ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD)]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", wt.DWORD * 3)]


class GUID(ctypes.Structure):
    _fields_ = [("Data1", wt.DWORD), ("Data2", wt.WORD), ("Data3", wt.WORD),
                ("Data4", ctypes.c_ubyte * 8)]


class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [("cbSize", wt.UINT), ("hWnd", wt.HWND), ("uID", wt.UINT), ("uFlags", wt.UINT),
                ("uCallbackMessage", wt.UINT), ("hIcon", wt.HICON), ("szTip", wt.WCHAR * 128),
                ("dwState", wt.DWORD), ("dwStateMask", wt.DWORD), ("szInfo", wt.WCHAR * 256),
                ("uTimeoutOrVersion", wt.UINT), ("szInfoTitle", wt.WCHAR * 64),
                ("dwInfoFlags", wt.DWORD), ("guidItem", GUID), ("hBalloonIcon", wt.HICON)]


class APPBARDATA(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("hWnd", wt.HWND), ("uCallbackMessage", wt.UINT),
                ("uEdge", wt.UINT), ("rc", wt.RECT), ("lParam", wt.LPARAM)]


class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", wt.UINT), ("dwTime", wt.DWORD)]


POINT = wt.POINT
SIZE = wt.SIZE
RECT = wt.RECT
MSG = wt.MSG


class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("rcMonitor", wt.RECT), ("rcWork", wt.RECT),
                ("dwFlags", wt.DWORD)]


class NOTIFYICONIDENTIFIER(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("hWnd", wt.HWND), ("uID", wt.UINT), ("guidItem", GUID)]


class TPMPARAMS(ctypes.Structure):
    _fields_ = [("cbSize", wt.UINT), ("rcExclude", wt.RECT)]


def _sig(dll, name, restype, *argtypes):
    fn = getattr(dll, name)
    fn.restype = restype
    fn.argtypes = list(argtypes)
    return fn


L, P = wt.LPARAM, wt.WPARAM
SetProcessDpiAwarenessContext = _sig(user32, "SetProcessDpiAwarenessContext", wt.BOOL, ctypes.c_void_p)
RegisterClassExW = _sig(user32, "RegisterClassExW", wt.ATOM, ctypes.POINTER(WNDCLASSEXW))
CreateWindowExW = _sig(user32, "CreateWindowExW", wt.HWND, wt.DWORD, wt.LPCWSTR, wt.LPCWSTR,
                       wt.DWORD, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                       wt.HWND, wt.HMENU, wt.HINSTANCE, wt.LPVOID)
DefWindowProcW = _sig(user32, "DefWindowProcW", LRESULT, wt.HWND, wt.UINT, P, L)
DestroyWindow = _sig(user32, "DestroyWindow", wt.BOOL, wt.HWND)
ShowWindow = _sig(user32, "ShowWindow", wt.BOOL, wt.HWND, ctypes.c_int)
SetWindowPos = _sig(user32, "SetWindowPos", wt.BOOL, wt.HWND, wt.HWND, ctypes.c_int, ctypes.c_int,
                    ctypes.c_int, ctypes.c_int, wt.UINT)
GetWindowRect = _sig(user32, "GetWindowRect", wt.BOOL, wt.HWND, ctypes.POINTER(wt.RECT))
IsWindowVisible = _sig(user32, "IsWindowVisible", wt.BOOL, wt.HWND)
IsIconic = _sig(user32, "IsIconic", wt.BOOL, wt.HWND)
IsWindow = _sig(user32, "IsWindow", wt.BOOL, wt.HWND)
GetWindow = _sig(user32, "GetWindow", wt.HWND, wt.HWND, wt.UINT)
GetAncestor = _sig(user32, "GetAncestor", wt.HWND, wt.HWND, wt.UINT)
WindowFromPoint = _sig(user32, "WindowFromPoint", wt.HWND, wt.POINT)
GetWindowTextW = _sig(user32, "GetWindowTextW", ctypes.c_int, wt.HWND, wt.LPWSTR, ctypes.c_int)
GetClassNameW = _sig(user32, "GetClassNameW", ctypes.c_int, wt.HWND, wt.LPWSTR, ctypes.c_int)
GetWindowLongPtrW = _sig(user32, "GetWindowLongPtrW", ctypes.c_ssize_t, wt.HWND, ctypes.c_int)
SetWindowLongPtrW = _sig(user32, "SetWindowLongPtrW", ctypes.c_ssize_t, wt.HWND, ctypes.c_int,
                         ctypes.c_ssize_t)
UpdateLayeredWindow = _sig(user32, "UpdateLayeredWindow", wt.BOOL, wt.HWND, wt.HDC,
                           ctypes.POINTER(wt.POINT), ctypes.POINTER(wt.SIZE), wt.HDC,
                           ctypes.POINTER(wt.POINT), wt.COLORREF, ctypes.POINTER(BLENDFUNCTION),
                           wt.DWORD)
GetMessageW = _sig(user32, "GetMessageW", wt.BOOL, ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT)
TranslateMessage = _sig(user32, "TranslateMessage", wt.BOOL, ctypes.POINTER(wt.MSG))
DispatchMessageW = _sig(user32, "DispatchMessageW", LRESULT, ctypes.POINTER(wt.MSG))
PostMessageW = _sig(user32, "PostMessageW", wt.BOOL, wt.HWND, wt.UINT, P, L)
PostQuitMessage = _sig(user32, "PostQuitMessage", None, ctypes.c_int)
SetTimer = _sig(user32, "SetTimer", ctypes.c_size_t, wt.HWND, ctypes.c_size_t, wt.UINT, ctypes.c_void_p)
KillTimer = _sig(user32, "KillTimer", wt.BOOL, wt.HWND, ctypes.c_size_t)
GetCursorPos = _sig(user32, "GetCursorPos", wt.BOOL, ctypes.POINTER(wt.POINT))
SetCapture = _sig(user32, "SetCapture", wt.HWND, wt.HWND)
GetCapture = _sig(user32, "GetCapture", wt.HWND)
ReleaseCapture = _sig(user32, "ReleaseCapture", wt.BOOL)
GetForegroundWindow = _sig(user32, "GetForegroundWindow", wt.HWND)
SetForegroundWindow = _sig(user32, "SetForegroundWindow", wt.BOOL, wt.HWND)
GetLastInputInfo = _sig(user32, "GetLastInputInfo", wt.BOOL, ctypes.POINTER(LASTINPUTINFO))
GetTickCount = _sig(kernel32, "GetTickCount", wt.DWORD)
LoadCursorW = _sig(user32, "LoadCursorW", wt.HANDLE, wt.HINSTANCE, ctypes.c_void_p)
SetCursor = _sig(user32, "SetCursor", wt.HANDLE, wt.HANDLE)
MonitorFromPoint = _sig(user32, "MonitorFromPoint", wt.HMONITOR, wt.POINT, wt.DWORD)
GetMonitorInfoW = _sig(user32, "GetMonitorInfoW", wt.BOOL, wt.HMONITOR, ctypes.POINTER(MONITORINFO))
EnumWindows = _sig(user32, "EnumWindows", wt.BOOL, WNDENUMPROC, L)
RegisterWindowMessageW = _sig(user32, "RegisterWindowMessageW", wt.UINT, wt.LPCWSTR)
LoadImageW = _sig(user32, "LoadImageW", wt.HANDLE, wt.HINSTANCE, wt.LPCWSTR, wt.UINT, ctypes.c_int,
                  ctypes.c_int, wt.UINT)
AddClipboardFormatListener = _sig(user32, "AddClipboardFormatListener", wt.BOOL, wt.HWND)
RemoveClipboardFormatListener = _sig(user32, "RemoveClipboardFormatListener", wt.BOOL, wt.HWND)
OpenClipboard = _sig(user32, "OpenClipboard", wt.BOOL, wt.HWND)
CloseClipboard = _sig(user32, "CloseClipboard", wt.BOOL)
GetClipboardData = _sig(user32, "GetClipboardData", wt.HANDLE, wt.UINT)
IsClipboardFormatAvailable = _sig(user32, "IsClipboardFormatAvailable", wt.BOOL, wt.UINT)
RegisterClipboardFormatW = _sig(user32, "RegisterClipboardFormatW", wt.UINT, wt.LPCWSTR)
GetSystemMetrics = _sig(user32, "GetSystemMetrics", ctypes.c_int, ctypes.c_int)

CreateCompatibleDC = _sig(gdi32, "CreateCompatibleDC", wt.HDC, wt.HDC)
DeleteDC = _sig(gdi32, "DeleteDC", wt.BOOL, wt.HDC)
CreateDIBSection = _sig(gdi32, "CreateDIBSection", wt.HBITMAP, wt.HDC, ctypes.POINTER(BITMAPINFO),
                        wt.UINT, ctypes.POINTER(ctypes.c_void_p), wt.HANDLE, wt.DWORD)
SelectObject = _sig(gdi32, "SelectObject", wt.HGDIOBJ, wt.HDC, wt.HGDIOBJ)
DeleteObject = _sig(gdi32, "DeleteObject", wt.BOOL, wt.HGDIOBJ)
GdiFlush = _sig(gdi32, "GdiFlush", wt.BOOL)

Shell_NotifyIconW = _sig(shell32, "Shell_NotifyIconW", wt.BOOL, wt.DWORD, ctypes.POINTER(NOTIFYICONDATAW))
Shell_NotifyIconGetRect = _sig(shell32, "Shell_NotifyIconGetRect", ctypes.c_long,
                               ctypes.POINTER(NOTIFYICONIDENTIFIER), ctypes.POINTER(wt.RECT))
SHAppBarMessage = _sig(shell32, "SHAppBarMessage", ctypes.c_size_t, wt.DWORD,
                       ctypes.POINTER(APPBARDATA))
CreatePopupMenu = _sig(user32, "CreatePopupMenu", wt.HMENU)
AppendMenuW = _sig(user32, "AppendMenuW", wt.BOOL, wt.HMENU, wt.UINT, ctypes.c_size_t, wt.LPCWSTR)
TrackPopupMenuEx = _sig(user32, "TrackPopupMenuEx", wt.BOOL, wt.HMENU, wt.UINT, ctypes.c_int,
                        ctypes.c_int, wt.HWND, ctypes.POINTER(TPMPARAMS))
DestroyMenu = _sig(user32, "DestroyMenu", wt.BOOL, wt.HMENU)
DwmGetWindowAttribute = _sig(dwmapi, "DwmGetWindowAttribute", ctypes.c_long, wt.HWND, wt.DWORD,
                             ctypes.c_void_p, wt.DWORD)
GetDpiForMonitor = _sig(shcore, "GetDpiForMonitor", ctypes.c_long, wt.HMONITOR, ctypes.c_int,
                        ctypes.POINTER(wt.UINT), ctypes.POINTER(wt.UINT))
GlobalLock = _sig(kernel32, "GlobalLock", ctypes.c_void_p, wt.HGLOBAL)
GlobalUnlock = _sig(kernel32, "GlobalUnlock", wt.BOOL, wt.HGLOBAL)
GlobalSize = _sig(kernel32, "GlobalSize", ctypes.c_size_t, wt.HGLOBAL)
CreateMutexW = _sig(kernel32, "CreateMutexW", wt.HANDLE, ctypes.c_void_p, wt.BOOL, wt.LPCWSTR)
DragQueryFileW = _sig(shell32, "DragQueryFileW", wt.UINT, wt.HANDLE, wt.UINT, wt.LPWSTR, wt.UINT)
ERROR_ALREADY_EXISTS = 183


def set_dpi_awareness():
    try:
        SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))   # PER_MONITOR_AWARE_V2
    except (AttributeError, OSError):
        pass


def idle_seconds():
    lii = LASTINPUTINFO(cbSize=ctypes.sizeof(LASTINPUTINFO), dwTime=0)
    if not GetLastInputInfo(ctypes.byref(lii)):
        return 0.0
    return ((GetTickCount() - lii.dwTime) & 0xFFFFFFFF) / 1000.0


def cursor_pos():
    p = wt.POINT()
    GetCursorPos(ctypes.byref(p))
    return p.x, p.y


def monitor_at(x, y):
    """MONITORINFO of the monitor nearest to (x, y) or None."""
    hm = MonitorFromPoint(wt.POINT(int(x), int(y)), MONITOR_DEFAULTTONEAREST)
    mi = MONITORINFO(cbSize=ctypes.sizeof(MONITORINFO))
    if not hm or not GetMonitorInfoW(hm, ctypes.byref(mi)):
        return None
    dpi = wt.UINT(96)
    if GetDpiForMonitor(hm, 0, ctypes.byref(dpi), ctypes.byref(dpi)) != 0:
        dpi.value = 96
    return mi, hm, dpi.value


def monitor_dpi(hm):
    dpi = wt.UINT(96)
    if GetDpiForMonitor(hm, 0, ctypes.byref(dpi), ctypes.byref(dpi)) != 0:
        dpi.value = 96
    return dpi.value
