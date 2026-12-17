"""Key bindings that let Qallib tell apart the editor, chat boxes and terminal of VS Code."""
import os
import pathlib
import re
import shutil
import sys

APPS = ("Code", "Code - Insiders", "VSCodium", "Antigravity", "Antigravity IDE", "Cursor", "Windsurf")
EDITOR, TERMINAL, CHAT = "editorTextFocus", "terminalFocus", "!inputFocus && !terminalFocus"


def bindings():
    # Macs have no Insert key.
    key = "f17" if sys.platform == "darwin" else "insert"
    nothing = '"command": "workbench.action.terminal.focus"'
    run = '"command": "runCommands", "args": { "commands": ["%s", "editor.action.clipboardCopyAction"] }'
    rows = [
        ("ctrl+shift", '"command": "workbench.action.terminal.copySelection"', f"{TERMINAL} && terminalTextSelected"),
        ("ctrl+shift", nothing, f"{TERMINAL} && !terminalTextSelected"),
        ("ctrl", nothing, TERMINAL),
        ("ctrl", '"command": "cancelSelection"', f"{EDITOR} && !editorHasSelection"),
        ("ctrl+alt", run % "cursorLineStartSelect", EDITOR),
        ("ctrl+alt", run % "editor.action.selectAll", CHAT),
        ("ctrl+alt", nothing, TERMINAL),
    ]
    if key != "insert":  # Ctrl+Insert already copies everywhere; another key must be told to
        copy = '"command": "editor.action.clipboardCopyAction"'
        rows += [("ctrl", copy, f"{EDITOR} && editorHasSelection"), ("ctrl", copy, CHAT)]
    return "\n    // qallib\n" + ",\n".join(
        f'    {{ "key": "{mods}+{key}", {command}, "when": "{when}" }}' for mods, command, when in rows)


def config_dir():
    if os.name == "nt":
        return pathlib.Path(os.environ["APPDATA"])
    if sys.platform == "darwin":
        return pathlib.Path.home() / "Library/Application Support"
    return pathlib.Path(os.environ.get("XDG_CONFIG_HOME") or pathlib.Path.home() / ".config")


def update(remove=False):
    ours = bindings()
    for app in APPS:
        user = config_dir() / app / "User"
        path = user / "keybindings.json"
        if not user.is_dir():
            continue
        original = path.read_text(encoding="utf-8") if path.exists() else ""
        if ours in original and not remove:
            continue
        # Drop our bindings (from any version).
        text = re.sub(r',?\n *// qallib\n(?: *\{ "key": "ctrl\+[a-z+]*(?:insert|f17)".*\n)+', "\n", original)
        if not remove:
            if not text.strip():
                text = "[]\n"
            # The array's closing bracket is the last one in the file.
            head, bracket, tail = text.rpartition("]")
            if not bracket:
                print("Skipped, unexpected format:", path)
                continue
            code = re.sub(r"^\s*//.*$", "", head, flags=re.M).rstrip()
            text = head.rstrip() + ("" if code.endswith(("[", ",")) else ",") + ours + "\n]" + tail
        if text == original:
            continue
        if original:
            shutil.copy(path, str(path) + ".bak")
        path.write_text(text, encoding="utf-8")
        print("Key bindings", "removed:" if remove else "added:", path)
