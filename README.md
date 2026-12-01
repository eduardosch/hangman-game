# 🎮 Hangman Game

A colorful terminal-based Hangman game with scoring system, high score leaderboard, and sound effects!

## 📥 Download & Install (no Python needed)

Get the installer for your system from the [latest release](https://github.com/eduardosch/hangman-game/releases/latest):

| System | File | Install | Uninstall |
|---|---|---|---|
| **Windows** | `Hangman-x.y.z-Windows-Setup.exe` | Run it and follow the wizard | Settings → Apps → Hangman |
| **macOS** (Apple Silicon) | `Hangman-x.y.z-macOS-arm64.dmg` | Open it and drag **Hangman** to **Applications** | Drag Hangman from Applications to the Trash |
| **Linux** (Debian/Ubuntu/Mint) | `hangman-game_x.y.z_amd64.deb` | `sudo apt install ./hangman-game_x.y.z_amd64.deb` | `sudo apt remove hangman-game` |

After installing, launch **Hangman** from the Start Menu, Launchpad or app menu, or type `hangman` in a Linux terminal.

> **Security warnings:** the installers aren't code-signed, so your system may warn you the first time.
> - **Windows:** "Windows protected your PC" → **More info** → **Run anyway**
> - **macOS:** right-click Hangman.app → **Open** → **Open**. If macOS still blocks it, run
>   `xattr -dr com.apple.quarantine /Applications/Hangman.app` in Terminal.

### Where are my high scores?

High scores are kept in your user folder, so they survive updates and reinstalls:

- **Windows:** `%APPDATA%\Hangman\highscores.json` (the uninstaller asks whether to delete them)
- **macOS:** `~/Library/Application Support/Hangman/highscores.json`
- **Linux:** `~/.local/share/hangman/highscores.json`

## 🚀 Run from Source

### 1. Clone or Download

```bash
git clone git@github.com:eduardosch/hangman-game.git
cd hangman-game
```

### 2. Create Virtual Environment

```bash
python -m venv venv
```

### 3. Activate Virtual Environment

**Windows (Git Bash/WSL):**

```bash
source venv/Scripts/activate
```

**Windows (CMD):**

```cmd
venv\Scripts\activate
```

**macOS/Linux:**

```bash
source venv/bin/activate
```

### 4. Install Dependencies

```bash
pip install -r requirements.txt
```

### 5. Run the Game!

```bash
python hangman.py
```

## 📁 Project Structure

```
hangman-game/
├── hangman.py          # Main game file
├── requirements.txt    # Python dependencies
├── build.ps1           # Builds the Windows installer
├── build.sh            # Builds the macOS .dmg / Linux .deb
├── packaging/          # Installer configuration per system
│   └── icon/make_icons.py  # Draws the app icon
├── assets/             # App icon (.ico Windows, .icns macOS, .png Linux)
├── .github/workflows/  # Builds all installers on GitHub
├── words/              # Word lists by difficulty
│   ├── easy.json
│   ├── medium.json
│   └── hard.json
└── sounds/             # Sound effects
    ├── correct.wav
    ├── wrong.wav
    ├── win.wav
    └── lose.wav
```

## 🎯 Features

- ✅ 3 difficulty levels (Easy, Medium, Hard)
- ✅ 234 words across various categories
- ✅ Colorful terminal interface
- ✅ Score system with leaderboard
- ✅ Sound effects support
- ✅ High score tracking
- ✅ Real-time feedback

## 🎨 Dependencies

- **colorama** (0.4.6): Terminal colors

Sound effects use each system's built-in player (`winsound` on Windows, `afplay` on macOS,
`paplay`/`pw-play`/`aplay` on Linux), so no extra package is needed.

## 📝 Requirements

- Python 3.7 or higher
- pip (Python package manager)

## 🎮 How to Play

1. Choose difficulty level (1-3) or view high scores (4)
2. Guess letters one at a time
3. Complete the word before 6 wrong guesses
4. Higher scores for fewer mistakes!
5. Enter your name to save your score

## 🏆 Scoring System

- **Base Score**: Word length × 10
- **Difficulty Multiplier**: Easy (×1), Medium (×1.5), Hard (×2)
- **Penalty**: -5 points per wrong guess

## 📦 Building the Installers

### Automatically on GitHub (all 3 systems)

Push a version tag and GitHub Actions builds the Windows, macOS and Linux installers and
publishes them in a GitHub Release:

```bash
git tag v1.0.0
git push origin v1.0.0
```

You can also run the **Release** workflow by hand from the Actions tab. It builds the
installers as downloadable artifacts without publishing a release.

### Locally

Each system can only build its own installer.

**Windows** (requires [Inno Setup](https://jrsoftware.org/isinfo.php): `winget install JRSoftware.InnoSetup`):

```powershell
pip install -r requirements.txt pyinstaller
.\build.ps1 -Version 1.0.0
```

**macOS / Linux:**

```bash
pip install -r requirements.txt pyinstaller
./build.sh 1.0.0
```

The installers are written to `dist/`.

### Changing the App Icon

The icon is drawn by `packaging/icon/make_icons.py`. After editing its colors or shapes, regenerate
the files in `assets/` and commit them:

```bash
pip install pillow
python packaging/icon/make_icons.py
```

## 🤝 Contributing

Feel free to add more words to the JSON files or suggest new features!

## 📄 License

MIT License - Feel free to use and modify!

## 👨‍💻 Author

Eduardo Schröder - [https://github.com/eduardosch]

---

**Happy Gaming! 🎉**
