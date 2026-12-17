"""Use Qallib inside the real VS Code: in the editor and in a chat-like webview.

python tests/test_vscode.py <VS Code program>
"""
import json
import pathlib
import subprocess
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))
from qallib import log, vscode

if sys.platform == "win32":
    from qallib.windows import Windows as Desk
else:
    from qallib.macos import Mac as Desk

EXTENSION = """
const vscode = require('vscode'), fs = require('fs')
exports.activate = () => {
  const timer = setInterval(() => {
    if (!fs.existsSync(GO)) return
    clearInterval(timer)
    const panel = vscode.window.createWebviewPanel('chat', 'chat', 1, { enableScripts: true })
    panel.webview.onDidReceiveMessage(text => fs.writeFileSync(OUT, text))
    panel.webview.html = `<div id=box contenteditable="plaintext-only" style="white-space:pre-wrap;padding:40px">hgsghl ugd;l\\nwfhp hgodv</div>
      <script>const api = acquireVsCodeApi(), send = () => api.postMessage(box.innerText)
      box.oninput = send; box.focus(); getSelection().selectAllChildren(box); getSelection().collapseToEnd(); send()</script>`
    panel.reveal()
  }, 300)
}
"""

tmp = pathlib.Path(tempfile.mkdtemp())
extension, file, go, out = tmp / "ext", tmp / "a.txt", tmp / "go", tmp / "out.txt"
extension.mkdir()
(extension / "package.json").write_text(json.dumps({
    "name": "chat", "publisher": "t", "version": "0.0.1", "engines": {"vscode": "^1.80.0"}, "main": "./main.js",
    "activationEvents": ["onStartupFinished"]}))
(extension / "main.js").write_text(EXTENSION.replace("GO", json.dumps(str(go))).replace("OUT", json.dumps(str(out))))
file.write_bytes(b"keep me\nwfhp hgodv")

user = vscode.config_dir() / "Code/User"
user.mkdir(parents=True, exist_ok=True)
(user / "settings.json").write_text(json.dumps({
    "files.autoSave": "afterDelay", "files.autoSaveDelay": 200, "security.workspace.trust.enabled": False,
    "workbench.startupEditor": "none", "update.mode": "none", "chat.disableAIFeatures": True,
    "telemetry.telemetryLevel": "off", "workbench.welcomePage.walkthroughs.openOnInstall": False}))
vscode.update()
editor = subprocess.Popen([sys.argv[1], "--new-window", "--skip-welcome", "--skip-release-notes", "--disable-workspace-trust",
                           f"--extensionDevelopmentPath={extension}", "--goto", f"{file}:2:99"],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(40)
desk = Desk()
desk.write("old clipboard")
failed = False


def check(what, read, expected):
    global failed
    for _ in range(2):  # the second press turns the text back
        subprocess.run([sys.executable, "-m", "qallib", "--fix"], cwd=ROOT)
        time.sleep(1.5)
        got, want = read(), expected.pop(0)
        ok = got == want and desk.read() == "old clipboard"
        failed |= not ok
        print("ok  " if ok else "FAIL", what, ascii((got, desk.read(), desk.window())), flush=True)


check("editor", lambda: file.read_bytes().decode(), ["keep me\nصباح الخير", "keep me\nwfhp hgodv"])
go.touch()
time.sleep(5)
check("chat", lambda: out.read_text(encoding="utf-8").strip() if out.exists() else None,
      ["السلام عليكم\nصباح الخير", "hgsbl ugd;l\nwfhp hgodv"])  # b and gh both type "لا"
editor.terminate()
vscode.update(remove=True)
print(open(log.PATH, encoding="utf-8").read()[-1500:])
sys.exit(failed)
