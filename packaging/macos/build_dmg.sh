#!/bin/sh
# Wraps the PyInstaller output (dist/hangman) in Hangman.app and packs it into a .dmg.
# The app's launcher opens the game in a Terminal window, since it is a terminal game.
set -eu
VERSION="$1"
ARCH="$(uname -m)"
STAGE="build/dmg"
APP="$STAGE/Hangman.app"

rm -rf "$STAGE"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cp -R dist/hangman "$APP/Contents/Resources/hangman"
cp assets/icon.icns "$APP/Contents/Resources/Hangman.icns"

cat > "$APP/Contents/MacOS/Hangman" <<'LAUNCHER'
#!/bin/sh
GAME="$(cd "$(dirname "$0")/../Resources/hangman" && pwd)/hangman"
exec open -a Terminal "$GAME"
LAUNCHER
chmod +x "$APP/Contents/MacOS/Hangman"

cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleName</key><string>Hangman</string>
    <key>CFBundleDisplayName</key><string>Hangman</string>
    <key>CFBundleIdentifier</key><string>io.github.eduardosch.hangman</string>
    <key>CFBundleExecutable</key><string>Hangman</string>
    <key>CFBundleIconFile</key><string>Hangman</string>
    <key>CFBundlePackageType</key><string>APPL</string>
    <key>CFBundleVersion</key><string>$VERSION</string>
    <key>CFBundleShortVersionString</key><string>$VERSION</string>
    <key>LSApplicationCategoryType</key><string>public.app-category.word-games</string>
    <key>LSMinimumSystemVersion</key><string>11.0</string>
</dict>
</plist>
PLIST

# Ad-hoc signature (no Apple account needed); required for Apple Silicon to run the binaries.
codesign --force --deep --sign - "$APP"

ln -s /Applications "$STAGE/Applications"
OUT="dist/Hangman-$VERSION-macOS-$ARCH.dmg"
rm -f "$OUT"
hdiutil create -volname "Hangman" -srcfolder "$STAGE" -ov -format UDZO "$OUT"
echo "==> Done: $OUT"
