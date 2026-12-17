from qallib import convert

CASES = {
    "wfhp hgodv": "صباح الخير",
    "hkh hsjo]lشه fd;g ;fdv td hulhgd hgd,ld": "انا استخدمai بيكل كبير في اعمالي اليومي",
    "اثممخ صخقمي": "hello world",
    "ﻻعف": "but",
    "ىهلاف": "night",
    "لاعف": "but",
    "شلاخعف": "about",
    "يثلاعل": "debug",
    "لاقهلاف": "bright",
    "لأخخي لإاث لآخء": "Good The Box",
    "}] حمشغثق": "CD player",
    "hgsghl ugd;l ;dt hgphg?": "السلام عليكم كيف الحال؟",
    "éàé-": "2026",
    "2026 - 12": "2026 - 12",
    "": "",
}
for source, expected in CASES.items():
    assert convert(source) == expected, (source, convert(source), expected)

# Every key survives a round trip.
from qallib import US
for ch in US + "TGB":
    assert convert(convert("a" + ch)) == "a" + ch, ch
for word in "The quick brown fox jumps over the lazy dog; about Debugging the highest number, maybe?".split():
    assert convert(convert(word)) == word, (word, convert(convert(word)))
print("ok")
