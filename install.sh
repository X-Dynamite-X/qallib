#!/bin/sh
# Usage: ./install.sh [shortcut]     default: '<Primary>q' (Ctrl+Q)
#        ./install.sh --remove [shortcut]
set -e
cd "$(dirname "$0")"
bin="$HOME/.local/bin/qallib"
icon="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/512x512/apps/qallib.png"
remove=; [ "$1" = --remove ] && { remove=1; shift; }
key="${1:-<Primary>q}"
prop="/commands/custom/$key"
shortcut() { xfconf-query -c xfce4-keyboard-shortcuts -p "$prop" "$@"; }
xfce=; command -v xfconf-query >/dev/null && xfce=1

if [ "$remove" ]; then
    if [ "$xfce" ] && [ "$(shortcut 2>/dev/null)" = "$bin" ]; then shortcut -r; fi
    rm -f "$bin" "$icon"
else
    for tool in xclip xdotool xprop; do
        command -v $tool >/dev/null || { echo "Missing $tool. Try: sudo apt install xclip xdotool x11-utils"; exit 1; }
    done
    if [ "$xfce" ]; then
        old=$(shortcut 2>/dev/null || true)
        if [ -n "$old" ] && [ "$old" != "$bin" ]; then
            echo "Shortcut $key is already used by: $old"; exit 1
        fi
    fi
    install -Dm755 qallib.py "$bin"
    install -Dm644 assets/icon.png "$icon"
    if [ "$xfce" ]; then
        shortcut -n -t string -s "$bin"
        echo "Installed: $key -> $bin"
    else
        echo "Installed: $bin"
        echo "Not XFCE: bind a shortcut to that command in your desktop's keyboard settings."
    fi
fi

# Key bindings that let qallib work inside VS Code and its relatives.
/usr/bin/python3 - "$remove" <<'PY'
import pathlib, re, shutil, sys
REMOVE = bool(sys.argv[1])
BINDINGS = """
    // qallib
    { "key": "ctrl+shift+insert", "command": "workbench.action.terminal.copySelection", "when": "terminalFocus && terminalTextSelected" },
    { "key": "ctrl+shift+insert", "command": "workbench.action.terminal.focus", "when": "terminalFocus && !terminalTextSelected" },
    { "key": "ctrl+insert", "command": "workbench.action.terminal.focus", "when": "terminalFocus" },
    { "key": "ctrl+insert", "command": "cancelSelection", "when": "editorTextFocus && !editorHasSelection" },
    { "key": "ctrl+alt+insert", "command": "runCommands", "args": { "commands": ["cursorLineStartSelect", "editor.action.clipboardCopyAction"] }, "when": "editorTextFocus" },
    { "key": "ctrl+alt+insert", "command": "runCommands", "args": { "commands": ["editor.action.selectAll", "editor.action.clipboardCopyAction"] }, "when": "!inputFocus && !terminalFocus" },
    { "key": "ctrl+alt+insert", "command": "workbench.action.terminal.focus", "when": "terminalFocus" }"""
for app in ("Code", "Code - Insiders", "VSCodium", "Antigravity", "Antigravity IDE", "Cursor", "Windsurf"):
    user = pathlib.Path.home() / ".config" / app / "User"
    path = user / "keybindings.json"
    if not user.is_dir():
        continue
    original = path.read_text() if path.exists() else ""
    if BINDINGS in original and not REMOVE:
        continue
    # Drop our bindings (from any version).
    text = re.sub(r',?\n *// qallib\n(?: *\{ "key": "ctrl\+[a-z+]*insert".*\n)+', "\n", original)
    if not REMOVE:
        if not text.strip():
            text = "[]\n"
        # The array's closing bracket is the last one in the file.
        head, bracket, tail = text.rpartition("]")
        if not bracket:
            print("Skipped, unexpected format:", path)
            continue
        code = re.sub(r"^\s*//.*$", "", head, flags=re.M).rstrip()
        comma = "" if code.endswith(("[", ",")) else ","
        text = head.rstrip() + comma + BINDINGS + "\n]" + tail
    if text == original:
        continue
    if original:
        shutil.copy(path, str(path) + ".bak")
    path.write_text(text)
    print("Key bindings", "removed:" if REMOVE else "added:", path)
PY
