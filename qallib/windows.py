"""Windows 10 and 11, through the Win32 API."""
import ctypes
import os
import pathlib
import shutil
import subprocess
import sys
import time
import winreg
from ctypes import wintypes

from . import vscode
from .flow import Desktop, fix_active_window
from .log import log

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
kernel32.GlobalLock.restype = ctypes.c_void_p
kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
kernel32.GlobalSize.argtypes = [wintypes.HGLOBAL]
kernel32.GlobalSize.restype = ctypes.c_size_t
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
kernel32.CreateMutexW.restype = wintypes.HANDLE
kernel32.OpenMutexW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
kernel32.OpenMutexW.restype = wintypes.HANDLE
kernel32.QueryFullProcessImageNameW.argtypes = [
    wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
user32.OpenClipboard.argtypes = [wintypes.HWND]
user32.GetClipboardData.argtypes = [wintypes.UINT]
user32.GetClipboardData.restype = wintypes.HANDLE
user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
user32.SetClipboardData.restype = wintypes.HANDLE
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetAsyncKeyState.restype = ctypes.c_short
user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
user32.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.MessageBoxW.argtypes = [wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.UINT]

CF_DIB, CF_UNICODETEXT = 8, 13
WM_QUIT, WM_HOTKEY = 0x12, 0x312
KEYS = {"ctrl": 0x11, "shift": 0x10, "alt": 0x12, "insert": 0x2D, "home": 0x24, "end": 0x23, "backspace": 0x08}
EXTENDED = {"insert", "home", "end"}


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class INPUT(ctypes.Structure):
    class _U(ctypes.Union):
        _fields_ = [("ki", KEYBDINPUT), ("size_of_mouse_input", ctypes.c_byte * (32 if ctypes.sizeof(ctypes.c_void_p) == 8 else 24))]
    _anonymous_ = ("u",)
    _fields_ = [("type", wintypes.DWORD), ("u", _U)]


user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]


class Clipboard:
    """Other programs may hold the clipboard for a moment, so keep trying."""

    def __enter__(self):
        for _ in range(50):
            if user32.OpenClipboard(None):
                return self
            time.sleep(0.01)
        raise OSError("the clipboard is busy")

    def __exit__(self, *_):
        user32.CloseClipboard()

    def get(self, kind):
        handle = user32.GetClipboardData(kind)
        pointer = handle and kernel32.GlobalLock(handle)
        if not pointer:
            return None
        try:
            return ctypes.string_at(pointer, kernel32.GlobalSize(handle))
        finally:
            kernel32.GlobalUnlock(handle)

    def set(self, kind, data):
        user32.EmptyClipboard()
        handle = kernel32.GlobalAlloc(2, len(data))  # GMEM_MOVEABLE
        ctypes.memmove(kernel32.GlobalLock(handle), data, len(data))
        kernel32.GlobalUnlock(handle)
        user32.SetClipboardData(kind, handle)


class Windows(Desktop):
    def window(self):
        window = user32.GetForegroundWindow()
        name = ctypes.create_unicode_buffer(260)
        user32.GetClassNameW(window, name, 260)
        pid, size = wintypes.DWORD(), wintypes.DWORD(1024)
        user32.GetWindowThreadProcessId(window, ctypes.byref(pid))
        path = ctypes.create_unicode_buffer(1024)
        process = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if process:
            kernel32.QueryFullProcessImageNameW(process, 0, path, ctypes.byref(size))
            kernel32.CloseHandle(process)
        return f"{name.value} {os.path.basename(path.value)}".lower()

    def wait_released(self, timeout=3):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            # Skip the mouse buttons (below 8) and codes no keyboard key uses.
            if not any(user32.GetAsyncKeyState(vk) & 0x8000 for vk in range(8, 0xE0)):
                return
            time.sleep(0.01)
        raise TimeoutError

    def send(self, keys, times):
        events = []
        for _ in range(times):
            for names, up in ((keys, 0), (tuple(reversed(keys)), 2)):
                for name in names:
                    vk = KEYS.get(name) or ord(name.upper())
                    flags = up | (1 if name in EXTENDED else 0)
                    events.append(INPUT(type=1, ki=KEYBDINPUT(vk, user32.MapVirtualKeyW(vk, 0), flags, 0, 0)))
        sent = user32.SendInput(len(events), (INPUT * len(events))(*events), ctypes.sizeof(INPUT))
        if sent != len(events):
            log("Windows refused the key presses, error", ctypes.get_last_error())
        time.sleep(0.05)

    def mark(self):
        self.sequence = user32.GetClipboardSequenceNumber()

    def changed(self):
        return user32.GetClipboardSequenceNumber() != self.sequence

    def read(self):
        with Clipboard() as clipboard:
            data = clipboard.get(CF_UNICODETEXT) or b""
        return data.decode("utf-16-le", errors="replace").split("\0")[0].replace("\r\n", "\n")

    def write(self, text):
        with Clipboard() as clipboard:
            clipboard.set(CF_UNICODETEXT, (text.replace("\n", "\r\n") + "\0").encode("utf-16-le"))

    def save(self):
        with Clipboard() as clipboard:
            for kind in (CF_UNICODETEXT, CF_DIB):
                data = clipboard.get(kind)
                if data:
                    return kind, data
        return None

    def restore(self, saved):
        with Clipboard() as clipboard:
            if saved:
                clipboard.set(*saved)
            else:
                user32.EmptyClipboard()

    def notify(self, message):
        user32.MessageBeep(0x30)


HOME = pathlib.Path(os.environ.get("LOCALAPPDATA", "")) / "Qallib"
EXE = HOME / "qallib.exe"
RUNNING = HOME / "running"  # holds the thread id of the listener
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
MUTEX = "Qallib-listener"
quiet = bool(os.environ.get("QALLIB_QUIET"))


def say(message, error=False):
    log(message)
    if quiet:
        if sys.stdout:
            print(message)
    else:
        user32.MessageBoxW(None, message, "Qallib", 0x10 if error else 0x40)


def prepare_output():
    """The program has no console of its own: borrow the one it was started from."""
    if sys.stdout is None and kernel32.AttachConsole(-1):
        sys.stdout = sys.stderr = open("CONOUT$", "w", encoding="utf-8")
    elif sys.stdout:
        sys.stdout.reconfigure(encoding="utf-8")
    if sys.stdin:
        sys.stdin.reconfigure(encoding="utf-8")


def parse_shortcut(shortcut):
    values = {"alt": 1, "ctrl": 2, "shift": 4, "win": 8}
    *mods, key = shortcut.lower().split("+")
    if len(key) != 1 or not key.isalnum() or not mods or any(m not in values for m in mods):
        say(f"Unknown shortcut: {shortcut}. Write it like ctrl+alt+q", error=True)
        sys.exit(1)
    return sum(values[m] for m in mods), ord(key.upper())


def fix():
    fix_active_window(Windows())


def listen(shortcut):
    mods, key = parse_shortcut(shortcut)
    mutex = kernel32.CreateMutexW(None, False, MUTEX)
    if ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
        return
    if not user32.RegisterHotKey(None, 1, mods | 0x4000, key):  # MOD_NOREPEAT
        say(f"Another program already uses {shortcut}. Choose another one:\nqallib --install ctrl+alt+q", error=True)
        sys.exit(1)
    HOME.mkdir(parents=True, exist_ok=True)
    RUNNING.write_text(str(kernel32.GetCurrentThreadId()))
    log("listening for", shortcut)
    desk, message = Windows(), wintypes.MSG()
    while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
        if message.message == WM_HOTKEY:
            try:
                fix_active_window(desk)
            except OSError as error:
                log("failed:", error)
            # Forget presses made meanwhile.
            while user32.PeekMessageW(ctypes.byref(message), None, WM_HOTKEY, WM_HOTKEY, 1):
                log("ignored: already running")
    kernel32.CloseHandle(mutex)


def listener_runs():
    handle = kernel32.OpenMutexW(0x100000, False, MUTEX)  # SYNCHRONIZE
    if handle:
        kernel32.CloseHandle(handle)
    return bool(handle)


def stop_listener():
    if listener_runs() and RUNNING.exists():
        user32.PostThreadMessageW(int(RUNNING.read_text()), WM_QUIT, 0, 0)
        for _ in range(100):
            if not listener_runs():
                time.sleep(0.5)  # let the process end and release its file
                break
            time.sleep(0.05)
    RUNNING.unlink(missing_ok=True)


def install(shortcut):
    parse_shortcut(shortcut)
    stop_listener()
    if getattr(sys, "frozen", False):
        HOME.mkdir(parents=True, exist_ok=True)
        if pathlib.Path(sys.executable).resolve() != EXE.resolve():
            shutil.copyfile(sys.executable, EXE)
        command = [str(EXE)]
        folder = str(HOME)
    else:
        command = [sys.executable, "-m", "qallib"]
        folder = str(pathlib.Path(__file__).parents[1])
        if not quiet:
            say("Running from source: Qallib will work until you sign out.")
    command += ["--listen", shortcut]
    if getattr(sys, "frozen", False):
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            winreg.SetValueEx(key, "Qallib", 0, winreg.REG_SZ, subprocess.list2cmdline(command))
    vscode.update()
    # A one-file program must not inherit the state of the one that starts it.
    env = {**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"}
    subprocess.Popen(command, cwd=folder, env=env, creationflags=0x8 | 0x200, close_fds=True)  # DETACHED, NEW_GROUP
    say(f"Qallib is running, and will start with Windows.\n\nSelect text typed in the wrong layout, "
        f"or leave the cursor at its end, and press {shortcut}.\n\nTo uninstall: {EXE} --remove")


def default():
    install("ctrl+q")


def remove():
    stop_listener()
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, "Qallib")
    except FileNotFoundError:
        pass
    vscode.update(remove=True)
    say("Qallib was removed.")
    if HOME.is_dir() and EXE.exists():
        # This program can't delete itself while it runs.
        subprocess.Popen(f'cmd /c ping -n 4 127.0.0.1 >nul & rmdir /s /q "{HOME}"', creationflags=0x8000000)
