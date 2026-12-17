"""Install the built program, use it through its real shortcut, then remove it."""
import os
import pathlib
import platform
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).parents[1]
DIST = ROOT / "dist"
sys.path.insert(0, str(ROOT))
from qallib import log, vscode

user = vscode.config_dir() / "Code/User"
user.mkdir(parents=True, exist_ok=True)
keys = user / "keybindings.json"
original = '// mine\n[\n    { "key": "ctrl+k", "command": "x" }\n]\n'
keys.write_text(original, encoding="utf-8")

if sys.platform == "win32":
    program = [str(DIST / "qallib-windows.exe")]
elif sys.platform == "darwin":
    program = [str(DIST / "Qallib.app/Contents/MacOS/Qallib")]
else:
    program = [str(DIST / "qallib-linux.pyz")]

out = subprocess.run(program + ["--text", "wfhp hgodv"], capture_output=True, encoding="utf-8")
print("text:", ascii(out.stdout), out.stderr[-500:])
assert out.stdout.strip() == "صباح الخير"

code = 0
if sys.platform.startswith("linux"):
    pass  # needs X11 and a desktop
else:
    process = subprocess.Popen(program + ["--install"])  # on macOS it stays and listens
    time.sleep(12)
    assert "// qallib" in keys.read_text(encoding="utf-8")
    code = subprocess.run([sys.executable, str(ROOT / "tests/test_desktop.py"), "--hotkey"]).returncode
    subprocess.run(program + ["--remove"], check=True)
    time.sleep(6)
    assert keys.read_text(encoding="utf-8") == original, keys.read_text(encoding="utf-8")
    if sys.platform == "win32":
        left = pathlib.Path(os.environ["LOCALAPPDATA"], "Qallib")
        print("left over:", list(left.iterdir()) if left.exists() else "nothing")
    else:
        assert process.wait(5) is not None
    if os.path.exists(log.PATH):
        print(open(log.PATH, encoding="utf-8").read()[-1800:])
print("installed:", "ok" if not code else "FAILED", platform.platform())
sys.exit(code)
