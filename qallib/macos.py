"""macOS, through Carbon, Core Graphics and the Objective-C runtime."""
import ctypes
import ctypes.util
import fcntl
import os
import pathlib
import plistlib
import subprocess
import sys
import time
from ctypes import CFUNCTYPE, POINTER, byref, c_bool, c_char_p, c_double, c_int32, c_long, c_uint16, c_uint32, c_uint64, c_void_p

from . import convert, vscode
from .flow import Desktop, fix_active_window
from .log import log


def framework(name):
    return ctypes.CDLL(f"/System/Library/Frameworks/{name}.framework/{name}")


carbon, cf, cg, appkit = map(framework, ("Carbon", "CoreFoundation", "ApplicationServices", "AppKit"))
objc = ctypes.CDLL("/usr/lib/libobjc.dylib")
objc.objc_getClass.restype = objc.sel_registerName.restype = c_void_p
objc.objc_getClass.argtypes = objc.sel_registerName.argtypes = [c_char_p]
objc.objc_autoreleasePoolPush.restype = c_void_p
objc.objc_autoreleasePoolPop.argtypes = [c_void_p]


def send(target, selector, *args, returns=c_void_p, types=()):
    if isinstance(target, str):
        target = objc.objc_getClass(target.encode())
    function = ctypes.CFUNCTYPE(returns, c_void_p, c_void_p, *types)(("objc_msgSend", objc))
    return function(target, objc.sel_registerName(selector.encode()), *args)


def ns_string(text):
    return send("NSString", "stringWithUTF8String:", text.encode(), types=[c_char_p])


def py_string(value):
    return (send(value, "UTF8String", returns=c_char_p) or b"").decode() if value else ""


cg.CGEventCreateKeyboardEvent.argtypes = [c_void_p, c_uint16, c_bool]
cg.CGEventCreateKeyboardEvent.restype = c_void_p
cg.CGEventSetFlags.argtypes = [c_void_p, c_uint64]
cg.CGEventPost.argtypes = [c_uint32, c_void_p]
cg.CGEventSourceKeyState.argtypes = [c_int32, c_uint16]
cg.CGEventSourceKeyState.restype = c_bool
cf.CFRelease.argtypes = [c_void_p]

# Key codes are positions on the keyboard, whatever the layout.
KEYS = dict(zip("qwertyuiop[]asdfghjkl;'zxcvbnm,./`1234567890-=\\",
                (12, 13, 14, 15, 17, 16, 32, 34, 31, 35, 33, 30, 0, 1, 2, 3, 5, 4, 38, 40, 37, 41, 39, 6, 7, 8, 9, 11,
                 45, 46, 43, 47, 44, 50, 18, 19, 20, 21, 23, 22, 26, 28, 25, 29, 27, 24, 42)))
KEYS |= {"backspace": 51, "left": 123, "up": 126, "right": 124, "f17": 64}
MODIFIERS = {"cmd": (55, 1 << 20), "shift": (56, 1 << 17), "alt": (58, 1 << 19), "ctrl": (59, 1 << 18)}
SHIFTED = dict(zip("[];',./`1234567890-=\\", "{}:\"<>?~!@#$%^&*()_+|"))
TEXT, IMAGE = "public.utf8-plain-text", "public.tiff"


def trusted(ask=False):
    """True if the user lets us press keys (System Settings, Privacy & Security, Accessibility)."""
    cg.AXIsProcessTrustedWithOptions.argtypes = [c_void_p]
    cg.AXIsProcessTrustedWithOptions.restype = c_bool
    yes = send("NSNumber", "numberWithBool:", ask, types=[c_bool])
    options = send("NSDictionary", "dictionaryWithObject:forKey:", yes, ns_string("AXTrustedCheckOptionPrompt"),
                   types=[c_void_p, c_void_p])
    return cg.AXIsProcessTrustedWithOptions(options)


def layout_pairs(every=False):
    """Read the user's Arabic layout: Macs have several, and they place some letters differently."""
    carbon.TISCreateInputSourceList.argtypes = [c_void_p, c_bool]
    carbon.TISCreateInputSourceList.restype = c_void_p
    carbon.TISGetInputSourceProperty.argtypes = [c_void_p, c_void_p]
    carbon.TISGetInputSourceProperty.restype = c_void_p
    cf.CFDataGetBytePtr.argtypes = [c_void_p]
    cf.CFDataGetBytePtr.restype = c_void_p
    carbon.UCKeyTranslate.argtypes = [c_void_p, c_uint16, c_uint16, c_uint32, c_uint32, c_uint32, POINTER(c_uint32),
                                      c_long, POINTER(c_long), POINTER(c_uint16)]
    prop = lambda name: c_void_p.in_dll(carbon, name).value
    sources = carbon.TISCreateInputSourceList(None, every)
    found = {}
    for i in range(send(sources, "count", returns=c_long)):
        source = send(sources, "objectAtIndex:", i, types=[c_long])
        languages = carbon.TISGetInputSourceProperty(source, prop("kTISPropertyInputSourceLanguages"))
        data = carbon.TISGetInputSourceProperty(source, prop("kTISPropertyUnicodeKeyLayoutData"))
        if not data or not languages or not send(languages, "count", returns=c_long) \
                or py_string(send(languages, "objectAtIndex:", 0, types=[c_long])) != "ar":
            continue
        name = py_string(carbon.TISGetInputSourceProperty(source, prop("kTISPropertyInputSourceID")))
        pairs = []
        for key, code in KEYS.items():
            if len(key) != 1:
                continue
            for shift in (0, 2):  # shiftKey >> 8
                dead, length, text = c_uint32(), c_long(), (c_uint16 * 8)()
                carbon.UCKeyTranslate(cf.CFDataGetBytePtr(data), code, 0, shift, carbon.LMGetKbdType(), 1,
                                      byref(dead), 8, byref(length), text)
                arabic = bytes(text)[:length.value * 2].decode("utf-16-le", errors="ignore")
                us = SHIFTED.get(key, key.upper()) if shift else key
                if arabic.strip() and arabic.isprintable() and arabic != us:
                    pairs.append((us, arabic))
        found[name] = pairs
    cf.CFRelease(sources)
    return found


class Mac(Desktop):
    COPY = ("cmd", "c")
    PASTE = TERMINAL_PASTE = ("cmd", "v")
    SELECT_LINE = ("cmd", "shift", "left")
    SELECT_MESSAGE = ("cmd", "shift", "up")
    UNSELECT = ("right",)
    COPY_IN_VSCODE = ("ctrl", "f17")
    COPY_TERMINAL_SELECTION = ("ctrl", "shift", "f17")
    SELECT_IN_VSCODE = ("ctrl", "alt", "f17")

    def __init__(self):
        self.board = send("NSPasteboard", "generalPasteboard")
        layouts = layout_pairs()
        if layouts:
            name, pairs = next(iter(layouts.items()))
            log("layout", name)
            convert.use_layout(pairs)

    def window(self):
        app = send(send("NSWorkspace", "sharedWorkspace"), "frontmostApplication")
        return py_string(send(app, "bundleIdentifier")).lower() if app else ""

    def wait_released(self, timeout=3):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            # Caps Lock (57) stays down while it is on.
            if not any(cg.CGEventSourceKeyState(1, code) for code in range(128) if code != 57):
                return
            time.sleep(0.01)
        raise TimeoutError

    def send(self, keys, times):
        *mods, key = keys
        for _ in range(times):
            flags = 0
            for mod in mods:
                flags |= MODIFIERS[mod][1]
                self._post(MODIFIERS[mod][0], True, flags)
            extra = (1 << 23) | (1 << 21) if key in ("left", "right", "up") else (1 << 23) if key == "f17" else 0
            self._post(KEYS[key], True, flags | extra)
            self._post(KEYS[key], False, flags | extra)
            for mod in reversed(mods):
                flags &= ~MODIFIERS[mod][1]
                self._post(MODIFIERS[mod][0], False, flags)
        time.sleep(0.05)

    @staticmethod
    def _post(code, down, flags):
        event = cg.CGEventCreateKeyboardEvent(None, code, down)
        cg.CGEventSetFlags(event, flags)
        cg.CGEventPost(0, event)
        cf.CFRelease(event)
        time.sleep(0.002)

    def mark(self):
        self.count = send(self.board, "changeCount", returns=c_long)

    def changed(self):
        return send(self.board, "changeCount", returns=c_long) != self.count

    def read(self):
        return py_string(send(self.board, "stringForType:", ns_string(TEXT), types=[c_void_p]))

    def write(self, text):
        self.restore((TEXT, text.encode()))

    def save(self):
        for kind in (TEXT, IMAGE):
            data = send(self.board, "dataForType:", ns_string(kind), types=[c_void_p])
            if data:
                size = send(data, "length", returns=c_long)
                return kind, ctypes.string_at(send(data, "bytes"), size) if size else b""
        return None

    def restore(self, saved):
        send(self.board, "clearContents", returns=c_long)
        if saved:
            kind, content = saved
            data = send("NSData", "dataWithBytes:length:", content, len(content), types=[c_char_p, c_long])
            send(self.board, "setData:forType:", data, ns_string(kind), returns=c_bool, types=[c_void_p, c_void_p])

    def notify(self, message):
        script = f'display notification "{message}" with title "Qallib"'
        subprocess.run(["osascript", "-e", script], check=False)


AGENT = pathlib.Path.home() / "Library/LaunchAgents/io.github.x-dynamite-x.qallib.plist"
LOCK = pathlib.Path.home() / "Library/Caches/qallib.lock"
quiet = bool(os.environ.get("QALLIB_QUIET"))


def say(message):
    log(message)
    print(message)
    if not quiet:
        quoted = message.replace("\\", "\\\\").replace('"', '\\"')
        subprocess.run(["osascript", "-e", f'display dialog "{quoted}" with title "Qallib" buttons {{"OK"}} default button 1'],
                       check=False, stdout=subprocess.DEVNULL)


def prepare_output():
    pass


def parse_shortcut(shortcut):
    values = {"cmd": 0x100, "shift": 0x200, "alt": 0x800, "ctrl": 0x1000}
    *mods, key = shortcut.lower().split("+")
    if len(key) != 1 or key not in KEYS or not mods or any(m not in values for m in mods):
        say(f"Unknown shortcut: {shortcut}. Write it like ctrl+alt+q")
        sys.exit(1)
    return sum(values[m] for m in mods), KEYS[key]


def fix():
    pool = objc.objc_autoreleasePoolPush()
    fix_active_window(Mac())
    objc.objc_autoreleasePoolPop(pool)


class EventType(ctypes.Structure):
    _fields_ = [("eventClass", c_uint32), ("eventKind", c_uint32)]


class HotKeyID(ctypes.Structure):
    _fields_ = [("signature", c_uint32), ("id", c_uint32)]


def listen(shortcut):
    mods, key = parse_shortcut(shortcut)
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    lock = open(LOCK, "a+")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return
    lock.truncate(0)
    lock.write(str(os.getpid()))
    lock.flush()
    log("listening for", shortcut, "allowed to press keys:", trusted(ask=not quiet))

    carbon.GetApplicationEventTarget.restype = c_void_p
    carbon.GetEventTime.argtypes = [c_void_p]
    carbon.GetEventTime.restype = carbon.GetCurrentEventTime.restype = c_double
    finished = 0.0

    @CFUNCTYPE(c_int32, c_void_p, c_void_p, c_void_p)
    def pressed(_, event, __):
        nonlocal finished
        if carbon.GetEventTime(event) < finished:
            log("ignored: already running")
        elif not trusted(ask=True):
            log("not allowed to press keys")
        else:
            try:
                fix()
            except Exception as error:
                log("failed:", type(error).__name__, error)
            finished = carbon.GetCurrentEventTime()
        return 0

    target = carbon.GetApplicationEventTarget()
    wanted = EventType(int.from_bytes(b"keyb", "big"), 5)  # kEventHotKeyPressed
    carbon.InstallEventHandler.argtypes = [c_void_p, c_void_p, c_uint32, c_void_p, c_void_p, c_void_p]
    carbon.InstallEventHandler(target, pressed, 1, byref(wanted), None, None)
    reference = c_void_p()
    carbon.RegisterEventHotKey.argtypes = [c_uint32, c_uint32, HotKeyID, c_void_p, c_uint32, c_void_p]
    if carbon.RegisterEventHotKey(key, mods, HotKeyID(1, 1), target, 0, byref(reference)):
        say(f"Another program already uses {shortcut}.")
        sys.exit(1)
    carbon.RunApplicationEventLoop()


def command():
    if getattr(sys, "frozen", False):
        return [sys.executable]
    return [sys.executable, "-m", "qallib"]


def stop_listener():
    try:
        with open(LOCK, "r+") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:  # held: it runs
                os.kill(int(lock.read()), 15)
                fcntl.flock(lock, fcntl.LOCK_EX)
    except (FileNotFoundError, ValueError):
        pass


def install(shortcut):
    parse_shortcut(shortcut)
    if "/AppTranslocation/" in sys.executable or sys.executable.startswith("/Volumes/"):
        say("Move Qallib to the Applications folder first, then open it from there.")
        sys.exit(1)
    stop_listener()
    AGENT.parent.mkdir(parents=True, exist_ok=True)
    AGENT.write_bytes(plistlib.dumps({
        "Label": AGENT.stem, "ProgramArguments": command() + ["--listen", shortcut], "RunAtLoad": True,
        "ProcessType": "Interactive", "WorkingDirectory": str(pathlib.Path(__file__).parents[1])
        if not getattr(sys, "frozen", False) else "/"}))
    vscode.update()
    names = {"ctrl": "Control", "alt": "Option", "cmd": "Command", "shift": "Shift"}
    pretty = "+".join(names.get(part, part.upper()) for part in shortcut.lower().split("+"))
    say(f"Qallib is running, and will start when you log in. Press {pretty} to fix text typed in the wrong layout. "
        "If macOS asks, allow Qallib under System Settings, Privacy & Security, Accessibility.")
    listen(shortcut)


def saved_shortcut():
    try:
        return plistlib.loads(AGENT.read_bytes())["ProgramArguments"][-1]
    except (FileNotFoundError, KeyError, IndexError):
        return "ctrl+q"


def default():
    install(saved_shortcut())


def remove():
    stop_listener()
    AGENT.unlink(missing_ok=True)
    vscode.update(remove=True)
    say("Qallib was removed. You can now move the app to the Trash.")
