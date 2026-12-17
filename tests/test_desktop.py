"""Drive a real text box on a real desktop: type, trigger Qallib, check the box and the clipboard.

python tests/test_desktop.py            call the conversion directly
python tests/test_desktop.py --hotkey   press Ctrl+Q; the listener must be running
"""
import pathlib
import subprocess
import sys
import threading
import time
import tkinter

ROOT = pathlib.Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))
from qallib import log

if sys.platform == "win32":
    from qallib.windows import Windows as Desk
elif sys.platform == "darwin":
    from qallib.macos import Mac as Desk
else:
    from qallib.linux import X11 as Desk

HOTKEY = "--hotkey" in sys.argv
CASES = [  # text, select all first?, expected
    ("keep\nwfhp hgodv", False, "keep\nصباح الخير"),
    ("wfhp hgodv\nhgsghl ugd;l", True, "صباح الخير\nالسلام عليكم"),
    ("اثممخ صخقمي", False, "hello world"),
    ("شلاخعف لاهل ىهلاف", True, "about big night"),
]
failures = []

root = tkinter.Tk()
root.geometry("500x200+200+200")
root.attributes("-topmost", True)
box = tkinter.Text(root)
box.pack()


def ui(function):
    done, result = threading.Event(), []
    root.after(0, lambda: (result.append(function()), done.set()))
    done.wait(10)
    return result[0]


def prepare(text, select):
    box.delete("1.0", "end")
    box.insert("1.0", text)
    box.mark_set("insert", "end-1c")
    if select:
        box.tag_add("sel", "1.0", "end-1c")
    root.lift()
    box.focus_force()


def check():
    desk = Desk()
    if sys.platform == "darwin":
        subprocess.run(["osascript", "-e", 'tell application "System Events" to set frontmost of the first process '
                        f"whose unix id is {__import__('os').getpid()} to true"])
    time.sleep(2)
    # A user has been typing in the window; ours is new, and on a slow Mac it takes seconds
    # before it reacts to its first keys. Wait until it does.
    for _ in range(15):
        ui(lambda: prepare("ready", False))
        time.sleep(0.5)
        desk.press(desk.SELECT_LINE)
        time.sleep(1)
        if ui(lambda: box.tag_ranges("sel")):
            break
    for text, select, expected in CASES:
        ui(lambda: prepare(text, select))
        time.sleep(0.7)
        desk.write("old clipboard")
        if HOTKEY:
            desk.send(("ctrl", "q"), 1)
            time.sleep(5)
        else:
            subprocess.run([sys.executable, "-m", "qallib", "--fix"], cwd=ROOT)
            time.sleep(0.5)
        got = ui(lambda: box.get("1.0", "end-1c"))
        ok = got == expected and desk.read() == "old clipboard"
        print("ok  " if ok else "FAIL", ascii((text, got, desk.read(), desk.window())), flush=True)
        if not ok:
            failures.append(text)
    root.after(0, root.destroy)


threading.Thread(target=check, daemon=True).start()
root.after(90_000, root.destroy)
root.mainloop()
if failures:
    print(open(log.PATH, encoding="utf-8").read()[-1500:])
sys.exit(1 if failures else 0)
