"""Build the download for this system into dist/. Windows and macOS need: pip install pyinstaller pillow"""
import pathlib
import platform
import plistlib
import shutil
import subprocess
import sys
import tempfile
import zipapp

ROOT = pathlib.Path(__file__).parents[1]
DIST = ROOT / "dist"
sys.path.insert(0, str(ROOT))
from qallib import __version__

DIST.mkdir(exist_ok=True)
ENTRY = "from qallib.__main__ import main\nmain()\n"

if sys.platform in ("win32", "darwin"):
    with tempfile.TemporaryDirectory() as tmp:
        entry = pathlib.Path(tmp) / "entry.py"
        entry.write_text(ENTRY)
        mac = sys.platform == "darwin"
        subprocess.run([
            sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed",
            "--onedir" if mac else "--onefile", "--name", "Qallib" if mac else "qallib-windows",
            "--icon", str(ROOT / "qallib/icon.png"), "--paths", str(ROOT),
            *(["--osx-bundle-identifier", "io.github.x-dynamite-x.qallib"] if mac else []),
            "--distpath", str(DIST), "--workpath", tmp, "--specpath", tmp, str(entry)], check=True)
    if mac:
        app = DIST / "Qallib.app"
        info = app / "Contents/Info.plist"
        data = plistlib.loads(info.read_bytes())
        data.update(LSUIElement=True, CFBundleShortVersionString=__version__)  # no Dock icon
        info.write_bytes(plistlib.dumps(data))
        subprocess.run(["codesign", "--force", "--deep", "--sign", "-", str(app)], check=True)
        arch = "apple-silicon" if platform.machine() == "arm64" else "intel"
        subprocess.run(["ditto", "-c", "-k", "--keepParent", str(app), str(DIST / f"qallib-macos-{arch}.zip")], check=True)
else:
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copytree(ROOT / "qallib", pathlib.Path(tmp) / "qallib", ignore=shutil.ignore_patterns("__pycache__"))
        (pathlib.Path(tmp) / "__main__.py").write_text(ENTRY)
        target = DIST / "qallib-linux.pyz"
        zipapp.create_archive(tmp, target, interpreter="/usr/bin/env python3", compressed=True)
        target.chmod(0o755)
print(*DIST.iterdir(), sep="\n")
