"""Game rules, files and sounds shared by the terminal and the graphic interface"""
import json
import os
import random
import shutil
import subprocess
import sys
from datetime import datetime

APP_NAME = "Hangman"
IS_FROZEN = getattr(sys, "frozen", False)  # True when running from the packaged app

# Folder holding the bundled words/ and sounds/ (PyInstaller unpacks them to sys._MEIPASS)
BASE_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))

MAX_ERRORS = 6

DIFFICULTIES = {
    "easy": {"label": "Easy", "description": "3-6 letter words", "multiplier": 1},
    "medium": {"label": "Medium", "description": "6-9 letter words", "multiplier": 1.5},
    "hard": {"label": "Hard", "description": "9+ letter words", "multiplier": 2},
}

SOUND_FILES = {
    "correct": "sounds/correct.wav",
    "wrong": "sounds/wrong.wav",
    "win": "sounds/win.wav",
    "lose": "sounds/lose.wav",
    "pop": "sounds/pop.wav",
    "thud": "sounds/thud.wav",
    "click": "sounds/click.wav",
}


def resource_path(relative_path):
    """Returns the absolute path of a file shipped with the game"""
    return os.path.join(BASE_DIR, relative_path)


def user_data_dir():
    """Returns the per-user folder where the game keeps its data (high scores)"""
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
        return os.path.join(base, APP_NAME)
    if sys.platform == "darwin":
        return os.path.expanduser(f"~/Library/Application Support/{APP_NAME}")
    base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return os.path.join(base, APP_NAME.lower())


SCORES_FILE = os.path.join(user_data_dir(), "highscores.json")


def migrate_legacy_highscores():
    """Moves high scores saved by older versions (next to hangman.py) to the user data folder"""
    legacy_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "highscores.json")
    if IS_FROZEN or os.path.exists(SCORES_FILE) or not os.path.exists(legacy_file):
        return
    try:
        os.makedirs(os.path.dirname(SCORES_FILE), exist_ok=True)
        shutil.copy2(legacy_file, SCORES_FILE)
    except OSError:
        pass


def _subprocess_env():
    """Environment for external players, without the libraries PyInstaller injects on Linux"""
    env = os.environ.copy()
    if IS_FROZEN and sys.platform.startswith("linux"):
        original = env.get("LD_LIBRARY_PATH_ORIG")
        if original is not None:
            env["LD_LIBRARY_PATH"] = original
        else:
            env.pop("LD_LIBRARY_PATH", None)
    return env


sound_enabled = True  # The graphic interface's speaker button turns this off


def play_sound(sound_type):
    """Plays a sound effect in the background using the operating system's own player"""
    if not sound_enabled or sound_type not in SOUND_FILES:
        return
    path = resource_path(SOUND_FILES[sound_type])
    if not os.path.exists(path):
        return

    try:
        if sys.platform == "win32":
            import winsound
            winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
            return

        if sys.platform == "darwin":
            command = ["afplay", path]
        else:
            player = next((p for p in ("paplay", "pw-play", "aplay") if shutil.which(p)), None)
            if player is None:
                return  # No audio player available: play silently
            command = [player, "-q", path] if player == "aplay" else [player, path]

        subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, env=_subprocess_env())
    except Exception:
        pass  # Sound is optional; never let it break the game


def words_file(difficulty):
    """Path of the word list for a difficulty"""
    return resource_path(os.path.join("words", f"{difficulty}.json"))


def load_words(difficulty):
    """Loads the word list for a difficulty.

    Raises FileNotFoundError or json.JSONDecodeError; each interface reports them its own way.
    """
    with open(words_file(difficulty), 'r', encoding='utf-8') as file:
        return json.load(file)


def load_highscores():
    """Loads high scores from file"""
    if not os.path.exists(SCORES_FILE):
        return []

    try:
        with open(SCORES_FILE, 'r', encoding='utf-8') as file:
            return json.load(file)
    except (OSError, ValueError):
        return []


def save_highscore(player_name, score, difficulty):
    """Saves a new high score"""
    scores = load_highscores()

    scores.append({
        "name": player_name,
        "score": score,
        "difficulty": difficulty,
        "date": datetime.now().strftime("%Y-%m-%d %H:%M")
    })

    # Keep only top 10 scores
    scores.sort(key=lambda x: x["score"], reverse=True)
    scores = scores[:10]

    os.makedirs(os.path.dirname(SCORES_FILE), exist_ok=True)
    with open(SCORES_FILE, 'w', encoding='utf-8') as file:
        json.dump(scores, file, indent=4)


def calculate_score(word_length, errors, difficulty):
    """Calculates the final score based on performance"""
    base_score = word_length * 10
    penalty = errors * 5

    score = int((base_score * DIFFICULTIES[difficulty]["multiplier"]) - penalty)
    return max(score, 0)


class Round:
    """State of one word being guessed"""

    def __init__(self, difficulty, words=None):
        self.difficulty = difficulty
        item = random.choice(words if words is not None else load_words(difficulty))
        self.word = item['word'].upper()
        self.hint = item['hint']
        self.used_letters = set()
        self.wrong_letters = set()

    @property
    def errors(self):
        return len(self.wrong_letters)

    @property
    def attempts_left(self):
        return MAX_ERRORS - self.errors

    @property
    def hidden_word(self):
        """The word with unguessed letters shown as '_'"""
        return [c if c in self.used_letters else '_' for c in self.word]

    @property
    def won(self):
        return '_' not in self.hidden_word

    @property
    def lost(self):
        return self.errors >= MAX_ERRORS

    @property
    def over(self):
        return self.won or self.lost

    @property
    def score(self):
        return calculate_score(len(self.word), self.errors, self.difficulty)

    def guess(self, letter):
        """Tries a letter. Returns 'correct', 'wrong', 'repeated' or 'invalid'."""
        letter = letter.upper()
        if self.over or len(letter) != 1 or not letter.isalpha():
            return "invalid"
        if letter in self.used_letters:
            return "repeated"
        self.used_letters.add(letter)
        if letter in self.word:
            return "correct"
        self.wrong_letters.add(letter)
        return "wrong"
