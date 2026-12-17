"""Linux with X11, through Xlib."""
import ctypes
import fcntl
import os
import pathlib
import pkgutil
import shutil
import subprocess
import sys
import tempfile
import time
import zipapp

from . import vscode
from .flow import Desktop, fix_active_window
from .log import log

KEYSYMS = {"ctrl": "Control_L", "shift": "Shift_L", "alt": "Alt_L", "insert": "Insert", "home": "Home",
           "end": "End", "backspace": "BackSpace"}


def run(*cmd, **options):
    try:
        return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=2, **options).stdout
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return b""


def notify(message):
    run("notify-send", "-t", "2500", "-i", "qallib", "Qallib", message)


def read_selection(name, target="UTF8_STRING"):
    return run("xclip", "-o", "-selection", name, "-t", target)


def write_selection(data, name="clipboard", target="UTF8_STRING"):
    subprocess.run(["xclip", "-i", "-selection", name, "-t", target], input=data,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2)


class X11(Desktop):
    def __init__(self):
        self.x = ctypes.CDLL("libX11.so.6")
        self.tst = ctypes.CDLL("libXtst.so.6")
        self.fixes = ctypes.CDLL("libXfixes.so.3")
        x, ptr, ulong = self.x, ctypes.c_void_p, ctypes.c_ulong
        x.XOpenDisplay.restype = ptr
        x.XDefaultRootWindow.argtypes = [ptr]
        x.XDefaultRootWindow.restype = ulong
        x.XInternAtom.argtypes = [ptr, ctypes.c_char_p, ctypes.c_int]
        x.XInternAtom.restype = ulong
        x.XStringToKeysym.argtypes = [ctypes.c_char_p]
        x.XStringToKeysym.restype = ulong
        x.XKeysymToKeycode.argtypes = [ptr, ulong]
        x.XKeysymToKeycode.restype = ctypes.c_ubyte
        x.XQueryKeymap.argtypes = [ptr, ctypes.c_char_p]
        x.XSync.argtypes = [ptr, ctypes.c_int]
        x.XPending.argtypes = [ptr]
        x.XNextEvent.argtypes = [ptr, ptr]
        x.XGetSelectionOwner.argtypes = [ptr, ulong]
        x.XGetSelectionOwner.restype = ulong
        x.XkbGetState.argtypes = [ptr, ctypes.c_uint, ptr]
        x.XkbLockGroup.argtypes = [ptr, ctypes.c_uint, ctypes.c_uint]
        self.tst.XTestFakeKeyEvent.argtypes = [ptr, ctypes.c_uint, ctypes.c_int, ulong]
        self.fixes.XFixesQueryExtension.argtypes = [ptr, ptr, ptr]
        self.fixes.XFixesSelectSelectionInput.argtypes = [ptr, ulong, ulong, ulong]

        self.d = x.XOpenDisplay(None)
        if not self.d:
            sys.exit("qallib: cannot open the X display")
        event, error = ctypes.c_int(), ctypes.c_int()
        self.fixes.XFixesQueryExtension(self.d, ctypes.byref(event), ctypes.byref(error))
        self.clipboard_changed = event.value  # event number of XFixesSelectionNotify
        self.fixes.XFixesSelectSelectionInput(
            self.d, x.XDefaultRootWindow(self.d), x.XInternAtom(self.d, b"CLIPBOARD", 0), 1)
        x.XSync(self.d, 0)
        self.window_id = 0

    def window(self):
        window = run("xdotool", "getactivewindow").decode().strip()
        self.window_id = int(window or 0)
        return run("xprop", "-id", window, "WM_CLASS").decode(errors="replace").partition("=")[2].strip().lower()

    def wait_released(self, timeout=3):
        keys = ctypes.create_string_buffer(32)
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            self.x.XQueryKeymap(self.d, keys)
            if not any(keys.raw):
                return
            time.sleep(0.01)
        raise TimeoutError

    def send(self, keys, times):
        # Ctrl+V must reach the app as "v" even while the Arabic layout is active.
        state = (ctypes.c_ubyte * 64)()  # XkbStateRec; first byte is the active group
        self.x.XkbGetState(self.d, 0x100, state)
        self.x.XkbLockGroup(self.d, 0x100, 0)
        codes = [self.x.XKeysymToKeycode(self.d, self.x.XStringToKeysym(KEYSYMS.get(k, k).encode())) for k in keys]
        for _ in range(times):
            for code in codes:
                self.tst.XTestFakeKeyEvent(self.d, code, 1, 0)
            for code in reversed(codes):
                self.tst.XTestFakeKeyEvent(self.d, code, 0, 0)
        self.x.XSync(self.d, 0)
        time.sleep(0.05)
        self.x.XkbLockGroup(self.d, 0x100, state[0])
        self.x.XSync(self.d, 0)

    def mark(self):
        self.x.XSync(self.d, 1)

    def changed(self):
        # The server also sends keyboard-mapping events nobody asked for, e.g. whenever input
        # moves from the real keyboard to our simulated one. Those must not count.
        event = (ctypes.c_long * 24)()  # XEvent
        found = False
        while self.x.XPending(self.d):
            self.x.XNextEvent(self.d, event)
            found |= ctypes.c_int.from_buffer(event).value == self.clipboard_changed
        return found

    def read(self):
        return read_selection("clipboard").decode(errors="replace")

    def write(self, text):
        write_selection(text.encode())

    def write_for_terminal(self, text):
        self.write(text)
        write_selection(text.encode(), "primary")  # Shift+Insert pastes either one, depending on the terminal

    def save(self):
        targets = read_selection("clipboard", "TARGETS").decode(errors="replace").split()
        for target in ("image/png", "UTF8_STRING"):
            if target in targets:
                return read_selection("clipboard", target), target
        return None

    def restore(self, saved):
        if saved:
            write_selection(saved[0], target=saved[1])

    def notify(self, message):
        notify(message)

    def is_selected(self, text):
        return read_selection("primary").decode(errors="replace") == text

    def terminal_selection(self):
        # The mouse selection, if it belongs to the same X client as the window: the high bits
        # of an X id identify the client.
        owner = self.x.XGetSelectionOwner(self.d, 1)  # 1 = XA_PRIMARY
        if owner >> 21 != self.window_id >> 21:
            return ""
        return read_selection("primary").decode(errors="replace")


def prepare_output():
    pass


def fix():
    lock = open(os.path.join(os.environ.get("XDG_RUNTIME_DIR", os.path.expanduser("~")), "qallib.lock"), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        log("ignored: already running")
        return
    if os.environ.get("WAYLAND_DISPLAY"):
        notify(NO_WAYLAND)
        sys.exit(NO_WAYLAND)
    fix_active_window(X11())


default = fix


def listen(shortcut):
    sys.exit("On Linux the desktop runs qallib: bind a shortcut to it in the keyboard settings.")


NO_WAYLAND = "Qallib does not work on Wayland yet. Choose an X11 (Xorg) session on the login screen."
BIN = pathlib.Path.home() / ".local/bin/qallib"


def icon_path():
    data = pathlib.Path(os.environ.get("XDG_DATA_HOME") or pathlib.Path.home() / ".local/share")
    return data / "icons/hicolor/512x512/apps/qallib.png"


def xfconf(*args):
    return run("xfconf-query", "-c", "xfce4-keyboard-shortcuts", *args).decode().strip()


TOOLS = {"xclip": "xclip", "xdotool": "xdotool", "xprop": "x11-utils"}


def install(shortcut):
    if os.environ.get("WAYLAND_DISPLAY"):
        sys.exit(NO_WAYLAND)
    missing = [package for tool, package in TOOLS.items() if not shutil.which(tool)]
    if missing:
        sys.exit("Missing programs. Try: sudo apt install " + " ".join(missing))
    names = {"ctrl": "<Primary>", "alt": "<Alt>", "shift": "<Shift>", "super": "<Super>"}
    *mods, key = shortcut.lower().split("+")
    if not key or any(m not in names for m in mods):
        sys.exit(f"Unknown shortcut: {shortcut}. Write it like ctrl+alt+q")
    prop = "/commands/custom/" + "".join(names[m] for m in mods) + key
    xfce = "xfce" in os.environ.get("XDG_CURRENT_DESKTOP", "").lower() and shutil.which("xfconf-query")
    if xfce:
        old = xfconf("-p", prop)
        if old and old != str(BIN):
            sys.exit(f"{shortcut} is already used by: {old}")

    package = pathlib.Path(__file__).parent
    BIN.parent.mkdir(parents=True, exist_ok=True)
    if package.is_dir():
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copytree(package, pathlib.Path(tmp) / "qallib", ignore=shutil.ignore_patterns("__pycache__"))
            (pathlib.Path(tmp) / "__main__.py").write_text("from qallib.__main__ import main\nmain()\n")
            zipapp.create_archive(tmp, BIN, interpreter="/usr/bin/env python3")
    elif package.parent.resolve() != BIN.resolve():  # running from the released single file
        shutil.copyfile(package.parent, BIN)
    BIN.chmod(0o755)
    icon_path().parent.mkdir(parents=True, exist_ok=True)
    icon_path().write_bytes(pkgutil.get_data("qallib", "icon.png"))
    vscode.update()
    if xfce:
        remove_shortcuts()
        xfconf("-p", prop, "-n", "-t", "string", "-s", str(BIN))
        print(f"Installed: {shortcut} runs {BIN}")
    else:
        print(f"Installed: {BIN}\nNow bind {shortcut} to that command in your desktop's keyboard settings.")


def remove_shortcuts():
    for line in xfconf("-l", "-v").splitlines():
        prop, _, command = line.partition(" ")
        if command.strip() == str(BIN):
            xfconf("-p", prop, "-r")


def remove():
    remove_shortcuts()
    vscode.update(remove=True)
    BIN.unlink(missing_ok=True)
    icon_path().unlink(missing_ok=True)
    print("Removed.")
