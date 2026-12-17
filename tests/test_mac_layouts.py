"""Print every Arabic layout macOS has, and check that each can be turned back into English."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))
from qallib import convert
from qallib.macos import layout_pairs

layouts = layout_pairs(every=True)
assert layouts
for name, pairs in layouts.items():
    convert.use_layout(pairs)
    to_ar = dict(pairs)
    typed = "".join(to_ar.get(c, c) for c in "hello world about 2026")
    print(name, ascii(typed), "->", convert.convert(typed), "|", ascii(convert.convert("wfhp hgodv")),
          "|", ascii("".join(to_ar.get(c, "?") for c in "qwertyuiop[]asdfghjkl;'zxcvbnm,./`")))
