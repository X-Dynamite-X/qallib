<p align="center"><img src="assets/icon.png" width="128" alt="Qallib icon"></p>

# Qallib · قلِّب

Typed a whole sentence with the wrong keyboard layout? Press **Ctrl+Q** and Qallib rewrites it in place, English to Arabic or Arabic to English.

| You typed | You get |
|---|---|
| `wfhp hgodv` | صباح الخير |
| `اثممخ صخقمي` | hello world |
| `hkh hsjo]l hg شه` | انا استخدم ال ai |

[العربية](#العربية)

## Requirements

- Linux with X11 (Wayland is not supported)
- Python 3.9 or newer, `xclip`, `xdotool`, `xprop` and `notify-send`
- US English and Arabic (`ara`) keyboard layouts

On Debian, Ubuntu or Kali: `sudo apt install xclip xdotool x11-utils libnotify-bin`

## Install

```sh
git clone https://github.com/X-Dynamite-X/qallib.git
cd qallib
./install.sh
```

On XFCE this also sets the shortcut. On other desktops, bind `~/.local/bin/qallib` to a shortcut in your keyboard settings.

Ctrl+Q then no longer quits applications. To use another shortcut, for example Ctrl+Alt+Q:

```sh
./install.sh '<Primary><Alt>q'
```

The installer adds a few key bindings to `keybindings.json` in VS Code, VSCodium, Cursor, Windsurf and Antigravity, which Qallib needs to work inside them. An existing file is first saved as `keybindings.json.bak`.

To uninstall, run `./install.sh --remove`, followed by the shortcut if you changed it.

## Use

| Where | What Ctrl+Q converts |
|---|---|
| Anywhere, with text selected | The selection |
| Code and text editors | The current line, up to the cursor |
| Browsers and chat apps | The message, up to the cursor |
| Chat panels inside VS Code | The whole message |
| Terminals | The text you just typed, after you select it with the mouse |

In a terminal, select only what you just typed and leave the cursor at its end: Qallib erases as many characters as you selected, then pastes the result.

Every character is swapped, so select only the wrong part if the rest is already right. Ctrl+Z undoes a conversion in most applications. Your clipboard text or image is restored afterwards.

You can also convert text from the command line:

```sh
qallib --text "wfhp hgodv"
```

## Limits

- Symbols on their own, such as `}]` (`CD` typed in Arabic), stay as they are, because nothing around them shows the language.
- On Arabic layouts «لا» can mean `b` or `gh`. Qallib picks the one that makes an English word, using `/usr/share/dict/words` when it exists.
- The unshifted number row follows the Arabic (AZERTY) variant.

## Troubleshooting

Each run writes its steps to `~/.cache/qallib.log`: key names, window class and character counts, never your text. Please include it when you open an issue.

Run the tests with `python3 test_qallib.py`.

## العربية

كتبت جملة كاملة ولغة لوحة المفاتيح خاطئة؟ اضغط **Ctrl+Q** فيعيد «قلِّب» كتابتها في مكانها، من الإنجليزية إلى العربية أو العكس.

**التثبيت** (لينكس مع X11):

```sh
sudo apt install xclip xdotool x11-utils libnotify-bin
git clone https://github.com/X-Dynamite-X/qallib.git
cd qallib
./install.sh
```

يضبط المثبّت الاختصار تلقائيًا على XFCE. على أسطح المكتب الأخرى، اربط `~/.local/bin/qallib` باختصار من إعدادات لوحة المفاتيح.

**الاستخدام:**

- **نص محدّد:** يتحوّل التحديد فقط.
- **بدون تحديد:** يتحوّل السطر الحالي في المحررات، والرسالة في المتصفح وبرامج المحادثة.
- **في الطرفية:** حدّد بالفأرة ما كتبته للتو، والمؤشر في نهايته، ثم اضغط Ctrl+Q.

تُقلب كل الحروف، فإذا كان جزء من النص صحيحًا فحدّد الجزء الخاطئ فقط. وبعد التثبيت لا يعود Ctrl+Q يغلق البرامج. لإزالة الأداة: `./install.sh --remove`.

## License

[MIT](LICENSE)
