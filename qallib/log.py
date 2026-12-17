import os
import tempfile
import time

if os.name == "nt":
    _dir = os.path.join(os.environ.get("LOCALAPPDATA", tempfile.gettempdir()), "Qallib")
else:
    _dir = os.path.expanduser("~/.cache")
PATH = os.path.join(_dir, "qallib.log")


def log(*parts):
    """Trace the last runs for troubleshooting. Never pass it any of the user's text."""
    try:
        os.makedirs(_dir, exist_ok=True)
        if os.path.exists(PATH) and os.path.getsize(PATH) > 50_000:
            os.replace(PATH, PATH + ".old")
        with open(PATH, "a", encoding="utf-8") as f:
            print(time.strftime("%Y-%m-%d %H:%M:%S"), "%.2f" % time.monotonic(), *parts, file=f)
    except OSError:
        pass
