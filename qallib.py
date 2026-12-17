#!/usr/bin/python3
"""Qallib: fix text typed with the wrong keyboard layout (US English <-> Arabic).

qallib.py                 convert the selection in the active window; without one,
                          the line up to the cursor, or the whole message in chats and browsers
                          (in a terminal: select the text you just typed with the mouse first)
qallib.py --text "wfhp"   print the converted text
"""
import ctypes
import fcntl
import functools
import itertools
import os
import re
import subprocess
import sys
import time

# The same physical keys in both layouts, in the same order.
US = "qwertyuiop[]asdfghjkl;'zxcvnm,./`" "QWERTYUIOP{}ASDFHJKL:\"ZXCVNM<>?~"
AR = (
    "ضصثقفغعهخحجدشسيبلاتنمكطئءؤرىةوزظذ"
    "ًٌَُﻹإ`÷×؛<>"  # Shift + q..]
    "ٍِ][أـ،/:\""            # Shift + a..' (g is below)
    "~ْ}{آ',.؟ّ"             # Shift + z..` (b is below)
)
assert len(US) == len(AR)

TO_AR = dict(zip(US, AR)) | {"T": "لإ", "G": "لأ", "B": "لآ", "b": "لا"}
# Apps get a lam-alef key either as one ligature character or as two letters. Two-letter forms
# with a hamza can only be that key; plain "لا" is b or g,h (see resolve_lam_alef).
PAIRS = {"لإ": "T", "لأ": "G", "لآ": "B", "لا": "\0"}
TO_US = dict(zip(AR, US)) | {"ﻹ": "T", "ﻷ": "G", "ﻵ": "B", "ﻻ": "b"}

# Number row of the Arabic (AZERTY) layout: digits typed without Shift.
DIGIT_ROW = dict(zip("&é\"'(-è_çà", "1234567890"))
DIGIT_RUN = re.compile(r"""[&é"'(\-_èçà]*[éèçà][&é"'(\-_èçà]*""")

TERMINALS = ("terminal", "konsole", "xterm", "kitty", "alacritty", "tilix", "terminator", "wezterm", "ghostty")
# Same window for editor, chat panels and terminal. install.sh adds the key bindings used below.
VSCODE_LIKE = ("code", "codium", "antigravity", "cursor", "windsurf")
# Here a text box is usually one message, so without a selection all of it is converted.
MESSAGE_APPS = ("chrom", "firefox", "brave", "vivaldi", "opera", "edge", "claude", "telegram", "discord",
                "slack", "whatsapp", "signal", "teams")


LOG = os.path.expanduser("~/.cache/qallib.log")


def log(*parts):
    """Trace the last runs for troubleshooting. Never pass it any of the user's text."""
    try:
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        if os.path.exists(LOG) and os.path.getsize(LOG) > 50_000:
            os.replace(LOG, LOG + ".old")
        with open(LOG, "a") as f:
            print(time.strftime("%F %T"), "%.2f" % time.monotonic(), *parts, file=f)
    except OSError:
        pass


def script(ch):
    if ch.isascii() and ch.isalpha():
        return "us"
    if "؀" <= ch <= "ۿ" or "ﹰ" <= ch <= "﻿" or ch in "÷×":
        return "ar"
    return None


@functools.cache
def english_words():
    try:
        with open("/usr/share/dict/words", encoding="utf-8") as f:
            return {line.strip().lower() for line in f}
    except OSError:
        return set()


def resolve_lam_alef(token):
    """Replace each \\0 with "b" or "gh", whichever makes an English word."""
    def resolve(match):
        parts = match[0].split("\0")
        if len(parts) <= 6:
            for choice in itertools.product(("b", "gh"), repeat=len(parts) - 1):
                word = "".join(a + b for a, b in zip(parts, choice + ("",)))
                if word.lower() in english_words():
                    return word
        return re.sub("\0", "b", re.sub("\0(?=t)", "gh", match[0]))
    return re.sub(r"[A-Za-z\0]*\0[A-Za-z\0]*", resolve, token)


def convert(text):
    """Swap every character to the one the same key gives in the other layout.

    Punctuation exists in both layouts, so it follows the nearest letter: the one
    before it in the word, else the one after it, else the previous word's,
    else the first letter of the text.
    """
    out, last = [], next(filter(None, map(script, text)), None)
    for token in re.split(r"(\s+)", text):
        current = next(filter(None, map(script, token)), last)
        pos, start = 0, len(out)
        while pos < len(token):
            run = DIGIT_RUN.match(token, pos)
            if run:
                out += [DIGIT_ROW[c] for c in run[0]]
                pos = run.end()
                continue
            if token[pos:pos + 2] in PAIRS:
                current = "ar"
                out.append(PAIRS[token[pos:pos + 2]])
                pos += 2
                continue
            ch = token[pos]
            current = script(ch) or current
            table = {"us": TO_AR, "ar": TO_US}.get(current, {})
            out.append(table.get(ch, ch))
            pos += 1
        out[start:] = [resolve_lam_alef("".join(out[start:]))]
        last = current
    return "".join(out)


class Keyboard:
    """Sends real key presses and watches the clipboard, through Xlib."""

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
        a, b = ctypes.c_int(), ctypes.c_int()
        self.fixes.XFixesQueryExtension(self.d, ctypes.byref(a), ctypes.byref(b))
        self.clipboard_changed = a.value  # event number of XFixesSelectionNotify
        self.fixes.XFixesSelectSelectionInput(
            self.d, x.XDefaultRootWindow(self.d), x.XInternAtom(self.d, b"CLIPBOARD", 0), 1)
        x.XSync(self.d, 0)

    def wait_released(self, timeout=3):
        """Wait until the shortcut's own keys are up, so they don't mix with ours."""
        keys = ctypes.create_string_buffer(32)
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            self.x.XQueryKeymap(self.d, keys)
            if not any(keys.raw):
                return True
            time.sleep(0.01)
        return False

    def owns_primary(self, window):
        """True if the mouse selection belongs to the same X client as the window."""
        owner = self.x.XGetSelectionOwner(self.d, 1)  # 1 = XA_PRIMARY
        return owner >> 21 == window >> 21  # the high bits of an X id identify the client

    def press(self, *names, times=1):
        # While the shortcut is held (even pressed again by an impatient user) the desktop
        # grabs the keyboard and would swallow our keys.
        if not self.wait_released():
            log("a key is still held down, gave up")
            sys.exit(1)
        # Ctrl+V must reach the app as "v" even while the Arabic layout is active.
        state = (ctypes.c_ubyte * 64)()  # XkbStateRec; first byte is the active group
        self.x.XkbGetState(self.d, 0x100, state)
        self.x.XkbLockGroup(self.d, 0x100, 0)
        codes = [self.x.XKeysymToKeycode(self.d, self.x.XStringToKeysym(n.encode())) for n in names]
        for _ in range(times):
            for code in codes:
                self.tst.XTestFakeKeyEvent(self.d, code, 1, 0)
            for code in reversed(codes):
                self.tst.XTestFakeKeyEvent(self.d, code, 0, 0)
        self.x.XSync(self.d, 0)
        time.sleep(0.05)
        self.x.XkbLockGroup(self.d, 0x100, state[0])
        self.x.XSync(self.d, 0)

    def clipboard_event(self):
        """True if the clipboard got new content since the last call.

        The server also sends keyboard-mapping events nobody asked for, e.g. whenever input
        moves from the real keyboard to our simulated one. Those must not count.
        """
        event = (ctypes.c_long * 24)()  # XEvent
        found = False
        while self.x.XPending(self.d):
            self.x.XNextEvent(self.d, event)
            found |= ctypes.c_int.from_buffer(event).value == self.clipboard_changed
        return found

    def copy(self, *keys, timeout=0.5):
        """Press the copy keys; return the copied text, or "" if the app copied nothing."""
        self.x.XSync(self.d, 1)  # drop old events
        self.press(*keys)
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if self.clipboard_event():
                time.sleep(0.03)
                text = read_selection("clipboard").decode(errors="replace")
                log("copy", *keys, "->", len(text), "chars")
                return text
            time.sleep(0.01)
        log("copy", *keys, "-> no answer")
        return ""


def read_selection(name, target="UTF8_STRING"):
    try:
        return subprocess.run(["xclip", "-o", "-selection", name, "-t", target],
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=2).stdout
    except subprocess.TimeoutExpired:
        return b""


def write_clipboard(data, target="UTF8_STRING", name="clipboard"):
    subprocess.run(["xclip", "-i", "-selection", name, "-t", target], input=data,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2)


def save_clipboard():
    targets = read_selection("clipboard", "TARGETS").decode(errors="replace").split()
    for target in ("image/png", "UTF8_STRING"):
        if target in targets:
            return read_selection("clipboard", target), target
    return None


def notify(message):
    subprocess.run(["notify-send", "-t", "2500", "-i", "qallib", "Qallib", message], check=False)


def active_window():
    """Return (window id, lower-case WM_CLASS)."""
    run = lambda *cmd: subprocess.run(cmd, capture_output=True, text=True).stdout.strip()
    window = run("xdotool", "getactivewindow")
    if not window:
        return 0, ""
    return int(window), run("xprop", "-id", window, "WM_CLASS").partition("=")[2].lower()


def replace_in_terminal(kb, selected):
    """Terminals can't replace a selection: erase the typed text, then paste the new one.

    The selected text must be what was just typed, with the cursor at its end.
    """
    # Programs like Claude Code wrap long input themselves; undo that and drop the prompt mark.
    text = re.sub(r"\s*\n\s*", " ", selected.strip())
    text = re.sub(r"^[>❯$%#]\s+", "", text)
    if not text:
        return
    kb.press("BackSpace", times=len(text))
    time.sleep(0.1)
    result = convert(text).encode()
    write_clipboard(result)
    write_clipboard(result, name="primary")  # Shift+Insert pastes either one, depending on the terminal
    kb.press("Shift_L", "Insert")
    log("pasted in terminal")


def select_unselected(kb, name):
    """Nothing is selected: select what was just typed. Return the copied text."""
    if any(v in name for v in VSCODE_LIKE):
        # Bound by install.sh: selects the line in a code editor, or everything in a chat box.
        # It also copies, which tells us it is done however slow the window is.
        if kb.copy("Control_L", "Alt_L", "Insert", timeout=1.5):
            return kb.copy("Control_L", "Insert")
        whole = False
    else:
        whole = any(m in name for m in MESSAGE_APPS)
    kb.press(*(["Control_L"] if whole else []), "Shift_L", "Home")
    text = kb.copy("Control_L", "Insert")
    if not text:
        kb.press("Shift_L", "End")  # a VS Code terminal scrolled up instead: scroll back
        notify("حدّد النص أولًا ثم اضغط الاختصار")
    return text


def replace_in_field(kb, name):
    # Ctrl+Insert is the other standard copy key; unlike Ctrl+C it can never stop a program.
    text = kb.copy("Control_L", "Insert", timeout=0.3)
    # Some editors copy the whole line when nothing is selected.
    line_copy = text.endswith("\n") and read_selection("primary").decode(errors="replace") != text
    if not text or line_copy:
        text = select_unselected(kb, name)
    result = convert(text)
    if result != text:
        write_clipboard(result.encode())
        kb.press("Control_L", "v")
        log("pasted", len(result), "chars")


def fix_active_window():
    kb = Keyboard()
    kb.wait_released()
    window, name = active_window()
    log("start", name)
    saved = save_clipboard()
    if any(t in name for t in TERMINALS):
        if kb.owns_primary(window):
            replace_in_terminal(kb, read_selection("primary").decode(errors="replace"))
        else:
            notify("حدّد النص بالفأرة أولًا ثم اضغط الاختصار")
    else:
        # Bound by install.sh to "copy terminal selection", so it only answers inside a terminal.
        selected = kb.copy("Control_L", "Shift_L", "Insert", timeout=0.25) \
            if any(v in name for v in VSCODE_LIKE) else ""
        if selected:
            replace_in_terminal(kb, selected)
        else:
            replace_in_field(kb, name)
    # A busy window may read the clipboard late; restoring too early would paste the old content.
    # The lock is held meanwhile, so an impatient second press doesn't flip the text back.
    time.sleep(1.5)
    if saved:
        write_clipboard(*saved)
    log("done")


def main():
    if len(sys.argv) > 1:
        if sys.argv[1] != "--text":
            sys.exit(__doc__)
        print(convert(" ".join(sys.argv[2:]) or sys.stdin.read()))
        return
    lock = open(os.path.join(os.environ.get("XDG_RUNTIME_DIR", os.path.expanduser("~")), "qallib.lock"), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        log("ignored: already running")
        return  # key auto-repeat
    fix_active_window()


if __name__ == "__main__":
    main()
