#!/bin/sh
# Builds the macOS (.dmg) or Linux (.deb) package, depending on the current system.
# Requirements: Python and `pip install -r requirements.txt pyinstaller`.
# Usage: ./build.sh [version]
set -eu
cd "$(dirname "$0")"
VERSION="${1:-0.0.0}"
VERSION="${VERSION#v}"  # accept tags like v1.2.3

echo "==> Building app with PyInstaller"
python3 -m PyInstaller --noconfirm --clean --onedir --console --name hangman \
    --add-data "words:words" --add-data "sounds:sounds" --add-data "assets/icon.png:assets" --add-data "assets/character:assets/character" hangman.py

case "$(uname -s)" in
    Darwin) sh packaging/macos/build_dmg.sh "$VERSION" ;;
    Linux)  sh packaging/linux/build_deb.sh "$VERSION" ;;
    *) echo "Unsupported system: use build.ps1 on Windows" >&2; exit 1 ;;
esac
