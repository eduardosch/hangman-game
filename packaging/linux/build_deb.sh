#!/bin/sh
# Packs the PyInstaller output (dist/hangman) into a .deb:
#   /opt/hangman/            the game
#   /usr/bin/hangman         command to start it
#   menu entry + icon        opens it in a terminal
set -eu
VERSION="$1"
ARCH="$(dpkg --print-architecture)"
PKG="build/deb/hangman-game"
ICON_DIR="$PKG/usr/share/icons/hicolor/512x512/apps"

rm -rf "$PKG"
mkdir -p "$PKG/DEBIAN" "$PKG/opt" "$PKG/usr/bin" "$PKG/usr/share/applications" "$ICON_DIR"
cp -R dist/hangman "$PKG/opt/hangman"
install -m 644 packaging/linux/hangman.desktop "$PKG/usr/share/applications/hangman.desktop"
install -m 644 assets/icon.png "$ICON_DIR/hangman.png"

cat > "$PKG/usr/bin/hangman" <<'WRAPPER'
#!/bin/sh
exec /opt/hangman/hangman "$@"
WRAPPER
chmod 755 "$PKG/usr/bin/hangman"

cat > "$PKG/DEBIAN/control" <<CONTROL
Package: hangman-game
Version: $VERSION
Section: games
Priority: optional
Architecture: $ARCH
Maintainer: Eduardo Schröder <eduardosch@users.noreply.github.com>
Homepage: https://github.com/eduardosch/hangman-game
Suggests: pulseaudio-utils | pipewire-bin | alsa-utils
Description: Colorful terminal Hangman game
 Guess the word letter by letter across three difficulty levels,
 with scoring, a high score leaderboard and sound effects.
CONTROL

OUT="dist/hangman-game_${VERSION}_${ARCH}.deb"
dpkg-deb --root-owner-group --build "$PKG" "$OUT"
echo "==> Done: $OUT"
