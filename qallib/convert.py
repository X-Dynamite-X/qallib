"""Swap text between the US English and Arabic layouts. Pure logic, no system calls."""
import re

# The same physical keys in both layouts, in the same order (PC Arabic layout).
US = "qwertyuiop[]asdfghjkl;'zxcvnm,./`" "QWERTYUIOP{}ASDFHJKL:\"ZXCVNM<>?~"
AR = (
    "ضصثقفغعهخحجدشسيبلاتنمكطئءؤرىةوزظذ"
    "ًٌَُﻹإ`÷×؛<>"  # Shift + q..]
    "ٍِ][أـ،/:\""            # Shift + a..' (g is below)
    "~ْ}{آ',.؟ّ"             # Shift + z..` (b is below)
)
PC_LAYOUT = [(us, "لإ" if us == "T" else ar) for us, ar in zip(US, AR)]
PC_LAYOUT += [("b", "لا"), ("G", "لأ"), ("B", "لآ")]
LIGATURES = {"ﻻ": "لا", "ﻷ": "لأ", "ﻹ": "لإ", "ﻵ": "لآ"}

# Number row of the Arabic (AZERTY) layout: digits typed without Shift.
DIGIT_ROW = dict(zip("&é\"'(-è_çà", "1234567890"))
DIGIT_RUN = re.compile(r"""[&é"'(\-_èçà]*[éèçà][&é"'(\-_èçà]*""")

# "لا" is either the b key or g then h. It is b, except in these English spellings, where "_"
# stands for "لا". They get 99% of the words that contain b or gh right.
GH_SPELLINGS = [re.compile(f"(?=({rule}))", re.I) for rule in r"""
    (?:i|au|(?<!d)ou)_(?=t)
    ei_(?!n)
    (?:l|[^a-z_]c|n|sh|[^a-z_]w|v|str)au_(?!r|a|e\b)
    (?<!d)ou_(?![ltoraei])
    (?:c|r|t|en|l|pl)ou_(?=s|e[drnsx]|ing|i|ly|[^a-z_])
    (?:dou|thorou|throu|thou|bou|borou|furlou)_(?![tl]|e?r?l)
    (?:thorou|rou|tou)_(?=ly)
    throu_
    thi_
    (?<![a-z_])(?:super|ultra)?hi_(?!ern|isc|ac)
    (?<![a-z_])si_(?=(?:s|ed|ing)?(?![a-z_]))
    _ur_(?<!su_ur_)(?![ael])
    (?<![a-z_])_(?=ost(?!on)|oul(?![de])|etto(?!r)|astl|erkin|ana(?:ian)?(?![a-z_]))
    (?:spa|af|din|shan|fo)_(?=et|an|y|ies|ai|orn)
    le_(?=orn)
    [a-z]in_(?=am|ouse)
    (?:lon|stron)_(?=a[in]|orn|old)
    (?:pi|wron|e)_(?=ead)
    a_(?=ast(?![a-z_]))
    (?<![a-z_])hu_(?=es(?![a-z_]))
    (?<![a-z_])u_(?![a-z_])
    yo_(?=o?urt)
    do_(?=ouse)
    sor_(?=um)
""".split()]


def resolve_lam_alef(token):
    """Replace each \0 with "b" or "gh"."""
    if "\0" not in token:
        return token
    text = f" {token} ".replace("_", "-").replace("\0", "_")
    gh = {m.end(1) - 1 for rule in GH_SPELLINGS for m in rule.finditer(text)}
    # Work on the original token: a real "_" must survive.
    return "".join(("gh" if i in gh else "b") if c == "\0" else c for i, c in enumerate(token, 1))


def use_layout(pairs):
    """Set the Arabic layout: (US character, what the same key types in Arabic) pairs."""
    global TO_AR, TO_US, PAIRS
    TO_AR, TO_US, PAIRS = {}, {}, {}
    for us, ar in pairs:
        if not us.isdigit():  # a digit typed in the wrong layout is still the digit you want
            TO_AR.setdefault(us, ar)
        if len(ar) == 1:
            TO_US.setdefault(ar, us)
        else:
            PAIRS.setdefault(ar, us)
    if PAIRS.get("لا") == "b":
        PAIRS["لا"] = "\0"
    else:
        PAIRS.pop("لا", None)  # no such key, or a rare one: read it as g then h
    # A lam-alef key types one ligature character in some systems and two letters in others.
    TO_US.update({one: key.replace("\0", "b") for one, two in LIGATURES.items() if (key := PAIRS.get(two))})
    for ascii_quote, curly in ("'’", "`‘"):  # Windows types the curly ones
        if ascii_quote in TO_US:
            TO_US.setdefault(curly, TO_US[ascii_quote])
    TO_US.update({digit: str(i) for i, digit in enumerate("٠١٢٣٤٥٦٧٨٩")})


use_layout(PC_LAYOUT)


def script(ch):
    if ch.isascii() and ch.isalpha():
        return "us"
    if "؀" <= ch <= "ۿ" or "ﹰ" <= ch <= "﻿" or ch in "÷×":
        return "ar"
    return None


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
