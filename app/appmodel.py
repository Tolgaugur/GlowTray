"""Packaged (Microsoft Store, MSIX) or portable: what differs between the two, decided at run time.

The same code runs as the portable Glowtray.exe (GitHub Releases, WinGet) and inside the MSIX package (Microsoft
Store). Inside a package Windows gives the process a package identity, and a few things work differently:

- The install folder is read-only, and new files written under %APPDATA% or %LOCALAPPDATA% are redirected to a
  private per-package copy. Glowtray therefore keeps its data in the package's own LocalState folder, which Windows
  keeps across updates and deletes when the app is uninstalled.
- Writes under HKEY_CURRENT_USER go to a private per-package copy of the registry, so the Run key and Explorer's
  NotifyIconSettings can't be changed from inside the package. Start with Windows uses the package's StartupTask
  instead, which the user can also turn off in Windows Settings → Apps → Startup or in Task Manager.

Nothing here changes the behavior of the portable exe or of a run from source.
"""
import asyncio
import ctypes
import ctypes.wintypes as wt
import logging
import os
import threading

log = logging.getLogger("glowtray.appmodel")

STARTUP_TASK_ID = "GlowtrayStartup"  # must match the TaskId in packaging/msix/AppxManifest.xml
APPMODEL_ERROR_NO_PACKAGE = 15700
ERROR_INSUFFICIENT_BUFFER = 122

_family = ...  # not looked up yet


def _current_package_family_name():
    try:
        fn = ctypes.WinDLL("kernel32").GetCurrentPackageFamilyName
    except (OSError, AttributeError):
        return None  # not Windows, or Windows 7
    fn.restype = wt.LONG
    fn.argtypes = [ctypes.POINTER(wt.UINT), wt.LPWSTR]
    length = wt.UINT(0)
    rc = fn(ctypes.byref(length), None)
    if rc == APPMODEL_ERROR_NO_PACKAGE:
        return None
    if rc != ERROR_INSUFFICIENT_BUFFER:
        log.warning("GetCurrentPackageFamilyName failed: %s", rc)
        return None
    buf = ctypes.create_unicode_buffer(length.value)
    if fn(ctypes.byref(length), buf) != 0:
        return None
    return buf.value or None


def package_family_name():
    """The package family name, e.g. TolgaUur.Glowtray_h1bnwm8xgyqb8, or None when not running from a package."""
    global _family
    if _family is ...:
        _family = _current_package_family_name()
    return _family


def is_packaged():
    return package_family_name() is not None


def data_dir(env=None, family=...):
    """Folder for config.json, stats.json and the log.

    Portable: %APPDATA%\\Glowtray, as in every earlier version. Packaged: the package's LocalState folder
    (%LOCALAPPDATA%\\Packages\\<family>\\LocalState), which is outside the redirected AppData locations, is kept
    across updates and is removed when the app is uninstalled."""
    env = os.environ if env is None else env
    family = package_family_name() if family is ... else family
    if family:
        local = env.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")
        return os.path.join(local, "Packages", family, "LocalState")
    return os.path.join(env.get("APPDATA") or os.path.expanduser("~"), "Glowtray")


def portable_data_dir(env=None):
    """Where the portable exe keeps its data. A packaged Glowtray copies settings from here on its first start."""
    return data_dir(env, family=None)


# ---------- WinRT calls, only made inside a package ----------

def _run_async(make_coro, timeout=10):
    """Run a WinRT async call to completion from any thread (pywebview calls the API from its own threads)."""
    result, error = [], []

    def worker():
        try:
            result.append(asyncio.run(make_coro()))
        except BaseException as e:  # reported to the caller below
            error.append(e)

    t = threading.Thread(target=worker, name="winrt", daemon=True)
    t.start()
    t.join(timeout)
    if error:
        raise error[0]
    if not result:
        raise TimeoutError("WinRT call timed out")
    return result[0]


async def _startup_task():
    from winrt.windows.applicationmodel import StartupTask
    return await StartupTask.get_async(STARTUP_TASK_ID)


def _state_name(state):
    # StartupTaskState: DISABLED, DISABLED_BY_USER, ENABLED, DISABLED_BY_POLICY, ENABLED_BY_POLICY
    return getattr(state, "name", str(state)).lower()


def startup_task_state():
    """'enabled', 'disabled', 'disabled_by_user', 'disabled_by_policy', 'enabled_by_policy', or None if unknown."""
    if not is_packaged():
        return None
    try:
        return _run_async(_get_state)
    except Exception:
        log.exception("startup task state")
        return None


async def _get_state():
    return _state_name((await _startup_task()).state)


def set_startup_task(enabled):
    """Turn the package's startup task on or off; returns the resulting state (see startup_task_state).

    Windows shows no prompt for a packaged desktop app. If the user turned startup off in Settings or Task Manager
    (disabled_by_user), or a policy controls it, Windows keeps that choice and the state stays as it is."""
    if not is_packaged():
        return None

    async def go():
        task = await _startup_task()
        if enabled:
            return _state_name(await task.request_enable_async())
        task.disable()
        return _state_name(task.state)

    try:
        return _run_async(go)
    except Exception:
        log.exception("startup task")
        return None


def launched_by_startup_task():
    """True if Windows started this packaged process at sign-in through the startup task."""
    if not is_packaged():
        return False
    try:
        from winrt.windows.applicationmodel import AppInstance
        from winrt.windows.applicationmodel.activation import ActivationKind
        args = AppInstance.get_activated_event_args()
        return args is not None and args.kind == ActivationKind.STARTUP_TASK
    except Exception:
        log.exception("activation kind")
        return False
