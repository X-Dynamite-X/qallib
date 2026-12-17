<p align="center"><img src="qallib/icon.png" width="128" alt="Qallib icon"></p>

# Qallib · قلِّب

Typed a whole sentence with the wrong keyboard layout? Press **Ctrl+Q** and Qallib rewrites it in place, English to Arabic or Arabic to English.

| You typed | You get |
|---|---|
| `wfhp hgodv` | صباح الخير |
| `اثممخ صخقمي` | hello world |
| `hkh hsjo]l hg شه` | انا استخدم ال ai |

[العربية](#العربية)

## Install

Download the file for your system from the [latest release](https://github.com/X-Dynamite-X/qallib/releases/latest). Qallib works with the US English layout and the Arabic one.

### Windows 10 and 11

Open `qallib-windows.exe`. It installs itself for your user, starts, and will start with Windows.

The program is not signed, so Windows may say it protected your PC: choose **More info**, then **Run anyway**.

### macOS

1. Unzip the file for your Mac (Apple silicon or Intel), move **Qallib** to **Applications** and open it.
2. The app is not signed, so macOS blocks it the first time. Go to **System Settings > Privacy & Security**, choose **Open Anyway**, and open it again.
3. Allow Qallib under **Privacy & Security > Accessibility**. It needs this to press the copy and paste keys for you.

The shortcut is **Control+Q**, so Command+Q still quits apps. After an update, macOS may ask for the Accessibility permission again.

### Linux (X11)

```sh
sudo apt install python3 xclip xdotool x11-utils libnotify-bin
python3 qallib-linux.pyz --install
```

On XFCE this also sets the shortcut. On other desktops, bind `~/.local/bin/qallib` to a shortcut in your keyboard settings. Wayland is not supported yet: choose an X11 (Xorg) session on the login screen.

### Change the shortcut, or uninstall

On Windows and Linux, Ctrl+Q no longer quits applications while Qallib is installed. Run the same program with `--install` and another shortcut to change it, or with `--remove` to uninstall:

| System | Program |
|---|---|
| Windows | `%LOCALAPPDATA%\Qallib\qallib.exe` |
| macOS | `/Applications/Qallib.app/Contents/MacOS/Qallib` |
| Linux | `~/.local/bin/qallib` |

For example, on Linux: `~/.local/bin/qallib --install ctrl+alt+q`

### What it changes in VS Code

The installer adds a few key bindings to `keybindings.json` in VS Code, VSCodium, Cursor, Windsurf and Antigravity, which Qallib needs to work inside them. An existing file is first saved as `keybindings.json.bak`.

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

You can also convert text from the command line, with `--text`:

```sh
~/.local/bin/qallib --text "wfhp hgodv"
```

## Limits

- Symbols on their own, such as `}]` (`CD` typed in Arabic), stay as they are, because nothing around them shows the language.
- «لا» can mean `b` or `gh`. Qallib decides by English spelling, which is right for about 99.9% of dictionary words but can miss in names such as Hugh.
- On Windows, Qallib can't type into programs that run as administrator.
- On Macs Qallib reads your own Arabic layout, since macOS has several. Windows and Linux use the standard PC layout.

## Troubleshooting

Each run writes its steps to a log: key names, the application and character counts, never your text. Please include it when you open an issue.

- Windows: `%LOCALAPPDATA%\Qallib\qallib.log`
- macOS and Linux: `~/.cache/qallib.log`

## Development

Python 3.9 or newer, no other packages needed.

```sh
git clone https://github.com/X-Dynamite-X/qallib.git
cd qallib
python3 tests/test_convert.py
./install.sh                    # Linux
python -m qallib --install      # Windows, macOS
```

Every push is tested on Windows and macOS desktops, including inside VS Code. Pushing a tag such as `v1.0.1` publishes a release.

## العربية

كتبت جملة كاملة ولغة لوحة المفاتيح خاطئة؟ اضغط **Ctrl+Q** فيعيد «قلِّب» كتابتها في مكانها، من الإنجليزية إلى العربية أو العكس.

**التثبيت:** نزّل الملف المناسب من [آخر إصدار](https://github.com/X-Dynamite-X/qallib/releases/latest).

- **ويندوز:** افتح `qallib-windows.exe`. إذا ظهر تحذير فاختر **More info** ثم **Run anyway**.
- **ماك:** انقل Qallib إلى Applications وافتحه، ثم اسمح به من **System Settings > Privacy & Security** بزر **Open Anyway**، ومن قسم **Accessibility**. الاختصار على ماك هو **Control+Q**.
- **لينكس (X11):** ثبّت المتطلبات ثم الأداة. يُضبط الاختصار تلقائيًا على XFCE، وعلى غيره اربط `~/.local/bin/qallib` باختصار من إعدادات لوحة المفاتيح. جلسات Wayland غير مدعومة بعد.

```sh
sudo apt install python3 xclip xdotool x11-utils libnotify-bin
python3 qallib-linux.pyz --install
```

**الاستخدام:**

- **نص محدّد:** يتحوّل التحديد فقط.
- **بدون تحديد:** يتحوّل السطر الحالي في المحررات، والرسالة في المتصفح وبرامج المحادثة.
- **في الطرفية:** حدّد بالفأرة ما كتبته للتو، والمؤشر في نهايته، ثم اضغط Ctrl+Q.

تُقلب كل الحروف، فإذا كان جزء من النص صحيحًا فحدّد الجزء الخاطئ فقط. وبعد التثبيت لا يعود Ctrl+Q يغلق البرامج على ويندوز ولينكس. لإزالة الأداة شغّلها مع `--remove`.

## License

[MIT](LICENSE)
