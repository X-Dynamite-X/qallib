"""What the shortcut does, the same on every system. Each system module provides a Desktop."""
import re
import time

from .convert import convert
from .log import log

TERMINALS = re.compile(r"terminal|konsole|xterm|kitty|alacritty|tilix|terminator|wezterm|ghostty"
                       r"|iterm|consolewindowclass|cascadia|mintty")
# One window for editor, chat panels and terminal. vscode.py adds the key bindings used below.
VSCODE_LIKE = re.compile(r"\b(vs)?(code|codium|codeinsiders)\b|antigravity|cursor|windsurf|230313mzl4w4u92")
# Here a text box is usually one message, so without a selection all of it is converted.
MESSAGE_APPS = re.compile(r"chrom|firefox|brave|vivaldi|opera|edge|safari|claude|telegram|discord|slack"
                          r"|whatsapp|signal|teams")
SELECT_FIRST = "حدّد النص أولًا ثم اضغط الاختصار"


class Desktop:
    """Base class. Key names are lower case: ctrl, shift, alt, cmd, insert, home, v, ..."""

    COPY = ("ctrl", "insert")  # unlike Ctrl+C, it can never stop a program in a terminal
    PASTE = ("ctrl", "v")
    TERMINAL_PASTE = ("shift", "insert")
    SELECT_LINE = ("shift", "home")
    SELECT_MESSAGE = ("ctrl", "shift", "home")
    UNSELECT = ("shift", "end")
    # Bound in VS Code and its relatives only:
    COPY_IN_VSCODE = ("ctrl", "insert")
    COPY_TERMINAL_SELECTION = ("ctrl", "shift", "insert")
    SELECT_IN_VSCODE = ("ctrl", "alt", "insert")

    def window(self):
        """Lower-case name of the active application."""
        raise NotImplementedError

    def wait_released(self):
        """Wait until the user lets go of the keyboard. Raise TimeoutError if they don't."""
        raise NotImplementedError

    def send(self, keys, times):
        raise NotImplementedError

    def mark(self):
        """Start watching the clipboard."""
        raise NotImplementedError

    def changed(self):
        """True if the clipboard got new content since mark()."""
        raise NotImplementedError

    def read(self):
        raise NotImplementedError

    def write(self, text):
        raise NotImplementedError

    def save(self):
        raise NotImplementedError

    def restore(self, saved):
        raise NotImplementedError

    def notify(self, message):
        raise NotImplementedError

    def is_selected(self, text):
        """False if the text is known not to be selected, None if there is no way to tell."""
        return None

    def terminal_selection(self):
        return self.copy(self.COPY)

    def write_for_terminal(self, text):
        self.write(text)

    def press(self, keys, times=1):
        # While the shortcut is held (even pressed again by an impatient user) the system
        # would swallow our keys or mix them with the user's.
        self.wait_released()
        self.send(keys, times)

    def copy(self, keys, timeout=0.5):
        """Press the copy keys; return the copied text, or "" if the app copied nothing."""
        self.wait_released()
        self.mark()
        self.press(keys)
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if self.changed():
                time.sleep(0.03)
                text = self.read()
                log("copy", "+".join(keys), "->", len(text), "chars")
                return text
            time.sleep(0.01)
        log("copy", "+".join(keys), "-> no answer")
        return ""


def replace_in_terminal(desk, selected):
    """Terminals can't replace a selection: erase the typed text, then paste the new one.

    The selected text must be what was just typed, with the cursor at its end.
    """
    # Programs like Claude Code wrap long input themselves; undo that and drop the prompt mark.
    text = re.sub(r"\s*\n\s*", " ", selected.replace("\r", "").strip())
    text = re.sub(r"^[>❯$%#]\s+", "", text)
    if not text:
        return
    desk.press(("backspace",), times=len(text))
    time.sleep(0.1)
    desk.write_for_terminal(convert(text))
    desk.press(desk.TERMINAL_PASTE)
    log("pasted in terminal")


def is_line_copy(desk, text):
    """Some editors copy the whole line when nothing is selected."""
    if not text.endswith("\n"):
        return False
    selected = desk.is_selected(text)
    return text.count("\n") == 1 if selected is None else not selected


def select_unselected(desk, name):
    """Nothing is selected: select what was just typed. Return the copied text."""
    copy = desk.COPY
    keys = desk.SELECT_MESSAGE if MESSAGE_APPS.search(name) else desk.SELECT_LINE
    if VSCODE_LIKE.search(name):
        # Selects the line in a code editor, or everything in a chat box. It also copies, which
        # tells us it is done however slow the window is.
        if desk.copy(desk.SELECT_IN_VSCODE, timeout=1.5):
            return desk.copy(desk.COPY_IN_VSCODE)
        keys = desk.SELECT_LINE
    text = ""
    for timeout in (0.7, 1.5):  # some Macs lose the first selection key after a pause
        desk.press(keys)
        text = desk.copy(copy, timeout=timeout)
        if text:
            break
    if not text or is_line_copy(desk, text):
        desk.press(desk.UNSELECT)  # a VS Code terminal scrolled up instead: scroll back
        desk.notify(SELECT_FIRST)
        return ""
    return text


def replace_in_field(desk, name):
    copy = desk.COPY_IN_VSCODE if VSCODE_LIKE.search(name) else desk.COPY
    text = desk.copy(copy, timeout=0.3)
    if not text or is_line_copy(desk, text):
        text = select_unselected(desk, name)
    result = convert(text)
    if result != text:
        desk.write(result)
        desk.press(desk.PASTE)
        log("pasted", len(result), "chars")


def replace(desk, name):
    selected = ""
    if TERMINALS.search(name):
        selected = desk.terminal_selection()
        if not selected:
            desk.notify(SELECT_FIRST)
            return
    elif VSCODE_LIKE.search(name):
        # Only answers inside a terminal of VS Code.
        selected = desk.copy(desk.COPY_TERMINAL_SELECTION, timeout=0.25)
    if selected:
        replace_in_terminal(desk, selected)
    else:
        replace_in_field(desk, name)


def fix_active_window(desk):
    try:
        desk.wait_released()
        name = desk.window()
        log("start", name)
        saved = desk.save()
        try:
            replace(desk, name)
        finally:
            # A busy window may read the clipboard late; restoring too early would paste the old
            # content. Until this returns a second press is ignored, so impatience doesn't flip
            # the text back.
            time.sleep(1.5)
            desk.restore(saved)
    except TimeoutError:
        log("a key is still held down, gave up")
        return
    log("done")
