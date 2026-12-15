"""Win32 helpers: panel placement, focus, autostart, the tray icon's taskbar setting."""
import ctypes
import ctypes.wintypes as wt
import logging
import os
import sys
import winreg

import appmodel

log = logging.getLogger("glowtray.win")
user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
dwmapi = ctypes.WinDLL("dwmapi")

user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
user32.GetWindowLongPtrW.argtypes = [wt.HWND, ctypes.c_int]
user32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
user32.SetWindowLongPtrW.argtypes = [wt.HWND, ctypes.c_int, ctypes.c_ssize_t]
user32.SetWindowPos.argtypes = [wt.HWND, wt.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.UINT]
user32.GetForegroundWindow.restype = wt.HWND
user32.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
user32.GetAncestor.restype = wt.HWND
user32.GetAncestor.argtypes = [wt.HWND, wt.UINT]
user32.MonitorFromPoint.restype = wt.HANDLE
user32.MonitorFromPoint.argtypes = [wt.POINT, wt.DWORD]
user32.GetMonitorInfoW.argtypes = [wt.HANDLE, ctypes.c_void_p]
user32.MonitorFromWindow.restype = wt.HANDLE
user32.MonitorFromWindow.argtypes = [wt.HWND, wt.DWORD]
user32.FindWindowW.restype = wt.HWND
user32.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]

GWL_EXSTYLE = -20
WS_EX_TOOLWINDOW = 0x80
WS_EX_APPWINDOW = 0x40000
HWND_TOPMOST = wt.HWND(-1)
SWP_NOSIZE, SWP_NOZORDER, SWP_NOACTIVATE, SWP_FRAMECHANGED = 0x1, 0x4, 0x10, 0x20

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "Glowtray"
LEGACY_RUN_NAME = "HueKontrol"  # autostart entry used before the rename


class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("rcMonitor", wt.RECT), ("rcWork", wt.RECT), ("dwFlags", wt.DWORD)]


class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", wt.UINT), ("dwTime", wt.DWORD)]


def hwnd_of(window):
    try:
        return int(window.native.Handle.ToInt64())
    except Exception:
        return None


def make_tool_window(hwnd):
    """Hide from the taskbar and Alt+Tab."""
    ex = user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE)
    user32.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, (ex | WS_EX_TOOLWINDOW) & ~WS_EX_APPWINDOW)


def round_corners(hwnd):
    pref = ctypes.c_int(2)  # DWMWCP_ROUND
    dwmapi.DwmSetWindowAttribute(wt.HWND(hwnd), 33, ctypes.byref(pref), 4)


def dark_frame(hwnd, dark):
    v = ctypes.c_int(1 if dark else 0)
    dwmapi.DwmSetWindowAttribute(wt.HWND(hwnd), 20, ctypes.byref(v), 4)


def place_near_tray(hwnd, margin_logical=12):
    """Place the panel next to the taskbar on the taskbar's monitor."""
    tray = user32.FindWindowW("Shell_TrayWnd", None)
    if tray:
        mon = user32.MonitorFromWindow(wt.HWND(tray), 2)
    else:
        pt = wt.POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        mon = user32.MonitorFromPoint(pt, 2)
    mi = MONITORINFO()
    mi.cbSize = ctypes.sizeof(MONITORINFO)
    user32.GetMonitorInfoW(mon, ctypes.byref(mi))
    work, full = mi.rcWork, mi.rcMonitor
    r = wt.RECT()
    user32.GetWindowRect(wt.HWND(hwnd), ctypes.byref(r))
    w, h = r.right - r.left, r.bottom - r.top
    try:
        scale = user32.GetDpiForWindow(wt.HWND(hwnd)) / 96 or 1
    except Exception:
        scale = 1
    m = int(margin_logical * scale)
    x = work.right - w - m
    y = work.bottom - h - m
    if work.left > full.left:      # taskbar on the left
        x = work.left + m
    if work.top > full.top:        # taskbar at the top
        y = work.top + m
    user32.SetWindowPos(wt.HWND(hwnd), HWND_TOPMOST, x, y, 0, 0, SWP_NOSIZE | SWP_NOACTIVATE)


def force_foreground(hwnd):
    hwnd = wt.HWND(hwnd)
    fg = user32.GetForegroundWindow()
    cur = kernel32.GetCurrentThreadId()
    fg_thread = user32.GetWindowThreadProcessId(fg, None) if fg else 0
    attached = False
    if fg_thread and fg_thread != cur:
        attached = bool(user32.AttachThreadInput(cur, fg_thread, True))
    try:
        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)
        user32.SetFocus(hwnd)
    finally:
        if attached:
            user32.AttachThreadInput(cur, fg_thread, False)


def foreground_pid():
    fg = user32.GetForegroundWindow()
    if not fg:
        return None, None
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(fg, ctypes.byref(pid))
    root = user32.GetAncestor(fg, 3)  # GA_ROOTOWNER
    return pid.value, root


def idle_seconds():
    li = LASTINPUTINFO()
    li.cbSize = ctypes.sizeof(LASTINPUTINFO)
    if not user32.GetLastInputInfo(ctypes.byref(li)):
        return 0
    return ((kernel32.GetTickCount() - li.dwTime) & 0xFFFFFFFF) / 1000


def system_dark_mode():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            return winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 0
    except OSError:
        return True


def taskbar_light():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            return winreg.QueryValueEx(k, "SystemUsesLightTheme")[0] == 1
    except OSError:
        return False


# ---------- autostart ----------

def exe_command():
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --tray'
    pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return f'"{pyw}" "{os.path.abspath(sys.argv[0])}" --tray'


STARTUP_SETTINGS_HINT = "Windows Settings → Apps → Startup"


def get_autostart():
    """Is Start with Windows on? Portable: the Run value exists. Store version: the startup task is enabled."""
    if appmodel.is_packaged():
        return appmodel.startup_task_state() in ("enabled", "enabled_by_policy")
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            return bool(winreg.QueryValueEx(k, RUN_NAME)[0])
    except OSError:
        return False


def autostart_blocked():
    """Why Glowtray can't turn Start with Windows on by itself, or None. Store version only: once the user turns the
    startup task off in Windows Settings or Task Manager (or a policy controls it), only they can turn it back on."""
    state = appmodel.startup_task_state() if appmodel.is_packaged() else None
    if state == "disabled_by_user":
        return f"Start with Windows is turned off for Glowtray in {STARTUP_SETTINGS_HINT}. Turn it on there."
    if state in ("disabled_by_policy", "enabled_by_policy"):
        return "Start with Windows for Glowtray is managed by your organization."
    return None


def sync_autostart(enabled):
    """At start-up, make the portable exe's Run value match the setting (it may have moved since). The Store version
    keeps no copy of this choice: the startup task's state, which the user can change in Windows, is the setting."""
    if appmodel.is_packaged() or not getattr(sys, "frozen", False):
        return
    set_autostart(enabled)


def set_autostart(enabled):
    if appmodel.is_packaged():
        state = appmodel.set_startup_task(bool(enabled))
        return state in (("enabled", "enabled_by_policy") if enabled else ("disabled", "disabled_by_user",
                                                                          "disabled_by_policy"))
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            try:
                winreg.DeleteValue(k, LEGACY_RUN_NAME)
            except FileNotFoundError:
                pass
            if enabled:
                winreg.SetValueEx(k, RUN_NAME, 0, winreg.REG_SZ, exe_command())
            else:
                try:
                    winreg.DeleteValue(k, RUN_NAME)
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        log.exception("autostart")
        return False


NOTIFY_ICON_SETTINGS = r"Control Panel\NotifyIconSettings"


def _tray_icon_entry():
    """Name of Windows 11's NotifyIconSettings entry for this exe, or None (not frozen, Windows 10, not shown yet,
    or the Store version)."""
    if not getattr(sys, "frozen", False):
        return None  # from source the entry would be python(w).exe's, shared with other scripts
    if appmodel.is_packaged():
        # Inside an MSIX package, writes under HKCU go to a private copy of the registry that Explorer never reads,
        # so the switch could not work. Users of the Store version use Windows Settings → Personalization →
        # Taskbar → Other system tray icons, which is the same setting.
        return None
    target = os.path.normcase(os.path.abspath(sys.executable))
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, NOTIFY_ICON_SETTINGS) as root:
            i = 0
            while True:
                try:
                    sub = winreg.EnumKey(root, i)
                except OSError:
                    return None
                i += 1
                try:
                    with winreg.OpenKey(root, sub) as k:
                        path = winreg.QueryValueEx(k, "ExecutablePath")[0]
                except OSError:
                    continue
                if os.path.normcase(os.path.abspath(os.path.expandvars(path))) == target:
                    return sub
    except OSError:
        return None


def get_tray_icon_promoted():
    """Windows 11: True if the icon is shown on the taskbar, False if it is in the hidden (^) overflow menu, None if
    Windows has no such setting for this exe. Only read, never changed, unless the user asks for it in Settings."""
    sub = _tray_icon_entry()
    if sub is None:
        return None
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, NOTIFY_ICON_SETTINGS + "\\" + sub) as k:
            return bool(winreg.QueryValueEx(k, "IsPromoted")[0])
    except OSError:
        return False  # Windows hasn't stored a choice yet: the icon starts in the overflow menu


def set_tray_icon_promoted(on):
    """The user's choice in Settings → Show icon on the taskbar. It is the same switch as Windows Settings →
    Personalization → Taskbar → Other system tray icons. Returns False if Windows has no entry for this exe yet."""
    sub = _tray_icon_entry()
    if sub is None:
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, NOTIFY_ICON_SETTINGS + "\\" + sub, 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, "IsPromoted", 0, winreg.REG_DWORD, 1 if on else 0)
        return True
    except OSError:
        log.exception("tray icon setting")
        return False


# ---------- single instance ----------

_mutex = None


def single_instance(name="Local\\GlowtraySingleInstance"):
    global _mutex
    _mutex = kernel32.CreateMutexW(None, False, name)
    return ctypes.get_last_error() != 183  # ERROR_ALREADY_EXISTS


def signal_existing():
    hwnd = user32.FindWindowW("GlowtraySysEvents", None)
    if hwnd:
        user32.PostMessageW(hwnd, 0x8002, 0, 0)
