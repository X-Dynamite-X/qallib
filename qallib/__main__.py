"""Qallib: fix text typed with the wrong keyboard layout (US English <-> Arabic).

qallib                        Linux: convert the text in the active window (bind this to a shortcut)
                              Windows, macOS: install, then wait for the shortcut
qallib --install [shortcut]   install, with Ctrl+Q or another shortcut such as ctrl+alt+q
qallib --remove               uninstall
qallib --text "wfhp hgodv"    print the converted text
qallib --version
"""
import sys


def main():
    if sys.platform == "win32":
        from qallib import windows as system
    elif sys.platform == "darwin":
        from qallib import macos as system
    else:
        from qallib import linux as system
    option, args = (sys.argv[1], sys.argv[2:]) if len(sys.argv) > 1 else ("", [])
    if option == "--text":
        from qallib.convert import convert
        system.prepare_output()
        print(convert(" ".join(args) or sys.stdin.read()))
    elif option == "--version":
        from qallib import __version__
        system.prepare_output()
        print("qallib", __version__)
    elif option == "--install":
        system.install(args[0] if args else "ctrl+q")
    elif option == "--remove":
        system.remove()
    elif option == "--listen":
        system.listen(args[0] if args else "ctrl+q")
    elif option == "--fix":
        system.fix()
    elif not option:
        system.default()
    else:
        system.prepare_output()
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
