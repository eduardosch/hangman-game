# 🎮 Hangman Game

A colorful Hangman game with scoring system, high score leaderboard, and sound effects. Play it in
the terminal or in a graphic window: the game asks which one you want every time it starts.

In the graphic window, a wooden gallows starts with only a cap hanging on its hook. Every wrong
guess snaps a new piece of the kid onto it with a pop and a puff of smoke: head, torso, arms, then
legs, and their face gets more worried each time. Miss six times and the kid falls apart onto the
floor. Guess the word and the missing pieces snap on, the kid jumps off the hook and celebrates
under a shower of confetti.

| Menu | Game (three misses) |
|---|---|
| ![Menu screen](docs/screenshots/menu.png) | ![Game screen after three misses](docs/screenshots/game.png) |
| **Five misses** | **Six misses: falling apart** |
| ![Game screen after five misses](docs/screenshots/game-five-misses.png) | ![The kid fallen apart on the floor](docs/screenshots/game-fallen.png) |
| **Won** | **Lost** |
| ![Win result card](docs/screenshots/result-win.png) | ![Lose result card](docs/screenshots/result-lose.png) |
| **High scores** | |
| ![High scores screen](docs/screenshots/highscores.png) | |

## 📥 Download & Install (no Python needed)

Get the installer for your system from the [latest release](https://github.com/eduardosch/hangman-game/releases/latest):

| System | File | Install | Uninstall |
|---|---|---|---|
| **Windows** | `Hangman-x.y.z-Windows-Setup.exe` | Run it and follow the wizard | Settings → Apps → Hangman |
| **macOS** (Apple Silicon) | `Hangman-x.y.z-macOS-arm64.dmg` (not in releases for now, see below) | Open it and drag **Hangman** to **Applications** | Drag Hangman from Applications to the Trash |
| **Linux** (Debian/Ubuntu/Mint) | `hangman-game_x.y.z_amd64.deb` | `sudo apt install ./hangman-game_x.y.z_amd64.deb` | `sudo apt remove hangman-game` |

> 🍎 **macOS needs a contributor:** the automatic macOS build isn't working on GitHub Actions yet, so
> releases only include Windows and Linux installers. The macOS build code is still in the project
> (`build.sh`), and you can build the `.dmg` yourself (see [Building the Installers](#-building-the-installers))
> or run from source. If you're a macOS user, contributions to fix the macOS build are very welcome!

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

The game first asks how you want to play: **1** for the terminal or **2** for the graphic window.
Skip the question with a flag:

```bash
python hangman.py --cli   # terminal
python hangman.py --gui   # graphic window
```

If the graphic window can't open (no display, Tkinter or Pillow missing), the game says so and
starts in the terminal instead.

## 📁 Project Structure

```
hangman-game/
├── hangman.py          # Entry point: asks CLI or GUI, runs the terminal version
├── hangman_gui.py      # Graphic interface (animated Tkinter screens with Pillow sprites)
├── hangman_core.py     # Shared rules: words, scoring, high scores, sounds
├── requirements.txt    # Python dependencies
├── build.ps1           # Builds the Windows installer
├── build.sh            # Builds the macOS .dmg / Linux .deb
├── packaging/          # Installer configuration per system
│   ├── icon/make_icons.py         # Draws the app icon
│   ├── art/make_character.py      # Draws the kid, gallows, icons and the art preview
│   └── sounds/make_sounds.py      # Synthesizes pop, thud and click sounds
├── assets/             # App icon (.ico Windows, .icns macOS, .png Linux and window icon)
│   └── character/      # Clay-style sprites (PNG) and sprites.json (attach points, pivots)
├── docs/
│   ├── art-preview.png # Every sprite and pose on one sheet
│   └── screenshots/    # Screenshots used in this README
├── .github/workflows/  # Builds all installers on GitHub
├── words/              # Word lists by difficulty
│   ├── easy.json
│   ├── medium.json
│   └── hard.json
└── sounds/             # Sound effects
    ├── correct.wav
    ├── wrong.wav
    ├── win.wav
    ├── lose.wav
    ├── pop.wav         # A body part snapping on (graphic interface)
    ├── thud.wav        # Pieces hitting the floor (graphic interface)
    └── click.wav       # Menu buttons (graphic interface)
```

## 🎯 Features

- ✅ 3 difficulty levels (Easy, Medium, Hard)
- ✅ 234 words across various categories
- ✅ Choose terminal (CLI) or graphic interface at start
- ✅ Colorful terminal interface
- ✅ Animated graphic interface in a 3D clay style: the kid is built piece by piece on the gallows,
  their face reacts to every guess, they fall apart when you lose and jump down to celebrate when
  you win, with confetti, puffs of smoke, an on-screen keyboard and a mute button
- ✅ Score system with leaderboard
- ✅ Sound effects support
- ✅ High score tracking
- ✅ Real-time feedback

## 🎨 Dependencies

- **colorama** (0.4.6): Terminal colors
- **Pillow** (13.0.0): scales and rotates the graphic interface's sprites
- **Tkinter**: graphic interface. It ships with Python on Windows and macOS (python.org installers).
  On Linux, install it with your package manager if needed, e.g. `sudo apt install python3-tk`.
  The installers bundle it, so players don't need it.

Sound effects use each system's built-in player (`winsound` on Windows, `afplay` on macOS,
`paplay`/`pw-play`/`aplay` on Linux), so no extra package is needed.

## 📝 Requirements

- Python 3.10 or higher
- pip (Python package manager)

## 🎮 How to Play

1. Choose how to play: terminal (1) or graphic window (2)
2. Choose difficulty level (1-3) or view high scores (4)
3. Guess letters one at a time
4. Complete the word before 6 wrong guesses
5. Higher scores for fewer mistakes!
6. Enter your name to save your score

### Graphic interface screens

| Screen | What's on it | Keyboard |
|---|---|---|
| **Menu** | Bouncing title, the kid waving on a platform, Easy / Medium / Hard cards, High Scores, Quit, mute button | `1` `2` `3` play, `H` high scores |
| **Game** | Difficulty badge, score and mute button; the gallows and the kid; hint card; letter tiles; on-screen keyboard (green = hit, red = miss); misses tray | Type letters, `Esc` back to menu |
| **Result card** | Slides in beside the gallows when the round ends: You won / Oh no, the word, the score counting up, a name field to save a winning score, Play again / Menu / Scores | `Enter` play again, `Esc` menu |
| **High Scores** | Top 10 with medals, name, score, level and date, and the kid cheering | `Esc` back |

Each miss adds a piece in this order: head, torso, right arm, left arm, right leg, left leg. The
face follows your mistakes: happy, uneasy, surprised, worried, sad, then scared, with the hands
opening in panic near the end. The kid also grins at every right letter and winces at every wrong
one. On the sixth miss the pieces fall onto the gallows' base and the kid sees stars.

Sound effects: one for each right letter, a pop for each new piece, thuds and the lose sound when
the kid falls apart, the win sound when you win, and clicks on the buttons. The speaker button
mutes them all. To change the pop, thud or click sounds, edit `packaging/sounds/make_sounds.py`
and run it again.

## 🏆 Scoring System

- **Base Score**: Word length × 10
- **Difficulty Multiplier**: Easy (×1), Medium (×1.5), Hard (×2)
- **Penalty**: -5 points per wrong guess

## 📦 Building the Installers

### Automatically on GitHub (Windows and Linux)

Push a version tag and GitHub Actions builds the Windows and Linux installers and
publishes them in a GitHub Release:

```bash
git tag v1.0.0
git push origin v1.0.0
```

You can also run the **Release** workflow by hand from the Actions tab. It builds the
installers as downloadable artifacts without publishing a release.

> The macOS job is commented out in `.github/workflows/release.yml` because it isn't working on
> GitHub Actions. It needs the contribution of a macOS user to fix it and turn it back on.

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
python packaging/icon/make_icons.py
```

### Changing the Character Art

The kid, the gallows, the platform and the icons are drawn by `packaging/art/make_character.py`.
After editing a color or shape, regenerate `assets/character/` (sprites and `sprites.json`) and the
preview sheet `docs/art-preview.png`, then commit them:

```bash
python packaging/art/make_character.py
```

## 🤝 Contributing

Feel free to add more words to the JSON files or suggest new features!

## 📄 License

MIT License - Feel free to use and modify!

## 👨‍💻 Author

Eduardo Schröder - [https://github.com/eduardosch]

---

**Happy Gaming! 🎉**
