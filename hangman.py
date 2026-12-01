import random
import os
import sys
import json
import shutil
import subprocess
from datetime import datetime

# Emojis need UTF-8; some terminals and redirected output default to a narrower encoding
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

# Try to import colorama for colors
try:
    from colorama import Fore, Back, Style, init
    init(autoreset=True)
    COLORS_AVAILABLE = True
except ImportError:
    COLORS_AVAILABLE = False
    print("Colorama not installed. Run: pip install colorama")

APP_NAME = "Hangman"
IS_FROZEN = getattr(sys, "frozen", False)  # True when running from the packaged app

# Folder holding the bundled words/ and sounds/ (PyInstaller unpacks them to sys._MEIPASS)
BASE_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))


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

# ASCII hangman drawings
HANGMAN_PICS = [
    """
       ______
       |    |
       |
       |
       |
       |
    ___|___
    """,
    """
       ______
       |    |
       |    O
       |
       |
       |
    ___|___
    """,
    """
       ______
       |    |
       |    O
       |    |
       |
       |
    ___|___
    """,
    """
       ______
       |    |
       |    O
       |   /|
       |
       |
    ___|___
    """,
    """
       ______
       |    |
       |    O
       |   /|\\
       |
       |
    ___|___
    """,
    """
       ______
       |    |
       |    O
       |   /|\\
       |   /
       |
    ___|___
    """,
    """
       ______
       |    |
       |    O
       |   /|\\
       |   / \\
       |
    ___|___
    """
]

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

def color_text(text, color="white"):
    """Returns colored text if colorama is available"""
    if not COLORS_AVAILABLE:
        return text
    
    colors = {
        "red": Fore.RED,
        "green": Fore.GREEN,
        "yellow": Fore.YELLOW,
        "blue": Fore.BLUE,
        "magenta": Fore.MAGENTA,
        "cyan": Fore.CYAN,
        "white": Fore.WHITE,
        "bright_green": Fore.GREEN + Style.BRIGHT,
        "bright_red": Fore.RED + Style.BRIGHT,
        "bright_yellow": Fore.YELLOW + Style.BRIGHT
    }
    return colors.get(color, "") + text + Style.RESET_ALL

SOUND_FILES = {
    "correct": "sounds/correct.wav",
    "wrong": "sounds/wrong.wav",
    "win": "sounds/win.wav",
    "lose": "sounds/lose.wav"
}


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


def play_sound(sound_type):
    """Plays a sound effect in the background using the operating system's own player"""
    if sound_type not in SOUND_FILES:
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

def load_words(difficulty):
    """Loads words from JSON file based on difficulty"""
    filename = resource_path(os.path.join("words", f"{difficulty}.json"))
    
    try:
        with open(filename, 'r', encoding='utf-8') as file:
            words = json.load(file)
            return words
    except FileNotFoundError:
        print(color_text(f"\n❌ Error: '{filename}' not found!", "red"))
        print(f"Make sure you have {filename} in the correct folder.")
        input("\nPress Enter to exit...")
        sys.exit(1)
    except json.JSONDecodeError:
        print(color_text(f"\n❌ Error: '{filename}' is not a valid JSON file!", "red"))
        input("\nPress Enter to exit...")
        sys.exit(1)

def load_highscores():
    """Loads high scores from file"""
    if not os.path.exists(SCORES_FILE):
        return []
    
    try:
        with open(SCORES_FILE, 'r', encoding='utf-8') as file:
            return json.load(file)
    except:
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

def show_highscores():
    """Displays the high scores leaderboard"""
    scores = load_highscores()
    
    if not scores:
        print(color_text("\n📊 No high scores yet! Be the first!", "yellow"))
        return
    
    print(color_text("\n" + "=" * 60, "cyan"))
    print(color_text("                    🏆 HIGH SCORES 🏆", "bright_yellow"))
    print(color_text("=" * 60, "cyan"))
    print(f"{'Rank':<6} {'Name':<15} {'Score':<10} {'Difficulty':<12} {'Date':<15}")
    print(color_text("-" * 60, "cyan"))
    
    for i, score in enumerate(scores, 1):
        rank_color = "bright_yellow" if i == 1 else "yellow" if i <= 3 else "white"
        print(f"{color_text(f'{i}.', rank_color):<12} {score['name']:<15} {color_text(str(score['score']), 'green'):<18} {score['difficulty']:<12} {score['date']:<15}")
    
    print(color_text("=" * 60 + "\n", "cyan"))

def calculate_score(word_length, errors, difficulty):
    """Calculates the final score based on performance"""
    base_score = word_length * 10
    difficulty_multiplier = {"easy": 1, "medium": 1.5, "hard": 2}
    penalty = errors * 5
    
    score = int((base_score * difficulty_multiplier[difficulty]) - penalty)
    return max(score, 0)

def clear_screen():
    """Clears the terminal screen"""
    os.system('cls' if os.name == 'nt' else 'clear')

def choose_difficulty():
    """Allows the player to choose difficulty level"""
    print(color_text("=" * 50, "cyan"))
    print(color_text("         WELCOME TO HANGMAN GAME!", "bright_yellow"))
    print(color_text("=" * 50, "cyan"))
    print("\nChoose difficulty level:")
    print(f"{color_text('1', 'green')} - Easy (3-6 letter words)")
    print(f"{color_text('2', 'yellow')} - Medium (6-9 letter words)")
    print(f"{color_text('3', 'red')} - Hard (9+ letter words)")
    print(f"{color_text('4', 'cyan')} - View High Scores")
    
    while True:
        choice = input(f"\n{color_text('Enter 1, 2, 3, or 4:', 'magenta')} ").strip()
        if choice == '1':
            return 'easy'
        elif choice == '2':
            return 'medium'
        elif choice == '3':
            return 'hard'
        elif choice == '4':
            show_highscores()
            input(color_text("\nPress Enter to continue...", "cyan"))
            clear_screen()
            return choose_difficulty()
        else:
            print(color_text("Invalid option! Try again.", "red"))

def display_game(hidden_word, errors, wrong_letters, hint, score, last_guess=None, was_correct=None):
    """Displays the current game state"""
    clear_screen()
    print(color_text("=" * 50, "cyan"))
    print(color_text("                HANGMAN GAME", "bright_yellow"))
    print(color_text("=" * 50, "cyan"))
    
    # Hangman drawing with color
    hangman_color = "red" if errors >= 4 else "yellow" if errors >= 2 else "white"
    print(color_text(HANGMAN_PICS[errors], hangman_color))
    
    print(f"\n{color_text('Hint:', 'cyan')} {hint}")
    print(f"\n{color_text('Word:', 'bright_yellow')} {' '.join(hidden_word)}")
    
    # Show feedback for last guess
    if last_guess:
        if was_correct:
            print(f"\n{color_text('✓ Correct!', 'bright_green')} Letter '{last_guess}' is in the word!")
        else:
            print(f"\n{color_text('✗ Wrong!', 'bright_red')} Letter '{last_guess}' is not in the word.")
    
    print(f"\n{color_text('Wrong letters:', 'red')} {', '.join(sorted(wrong_letters)) if wrong_letters else 'None'}")
    print(f"{color_text('Attempts remaining:', 'green')} {color_text(str(6 - errors), 'bright_green')}")
    print(f"{color_text('Current Score:', 'magenta')} {color_text(str(score), 'bright_yellow')}")
    print(color_text("=" * 50, "cyan"))

def play():
    """Main game function"""
    difficulty = choose_difficulty()
    words = load_words(difficulty)
    item = random.choice(words)
    word = item['word'].upper()
    hint = item['hint']
    
    hidden_word = ['_'] * len(word)
    used_letters = set()
    wrong_letters = set()
    errors = 0
    max_errors = 6
    last_guess = None
    was_correct = None
    
    while errors < max_errors and '_' in hidden_word:
        current_score = calculate_score(len(word), errors, difficulty)
        display_game(hidden_word, errors, wrong_letters, hint, current_score, last_guess, was_correct)
        
        # Get letter from player
        letter = input(f"\n{color_text('Enter a letter:', 'cyan')} ").upper().strip()
        
        # Validations
        if len(letter) != 1:
            last_guess = letter
            was_correct = None
            continue
        
        if not letter.isalpha():
            last_guess = None
            was_correct = None
            continue
        
        if letter in used_letters:
            last_guess = None
            was_correct = None
            continue
        
        used_letters.add(letter)
        last_guess = letter
        
        # Check if letter is in the word
        if letter in word:
            play_sound("correct")
            was_correct = True
            for i, char in enumerate(word):
                if char == letter:
                    hidden_word[i] = letter
        else:
            play_sound("wrong")
            was_correct = False
            wrong_letters.add(letter)
            errors += 1
    
    # End of game
    final_score = calculate_score(len(word), errors, difficulty)
    display_game(hidden_word, errors, wrong_letters, hint, final_score)
    
    if '_' not in hidden_word:
        print(color_text("\n🎉 CONGRATULATIONS! You won! 🎉", "bright_green"))
        print(color_text(f"Final Score: {final_score}", "bright_yellow"))
        play_sound("win")
        
        # Save high score
        player_name = input(color_text("\nEnter your name for the leaderboard: ", "cyan")).strip()
        if player_name:
            save_highscore(player_name, final_score, difficulty)
            print(color_text("Score saved!", "green"))
    else:
        print(color_text(f"\n💀 GAME OVER! The word was: {word}", "bright_red"))
        print(color_text(f"Final Score: {final_score}", "yellow"))
        play_sound("lose")
    
    print(color_text("\n" + "=" * 50, "cyan"))

def main():
    """Main function with restart loop"""
    migrate_legacy_highscores()
    while True:
        play()
        
        answer = input(f"\n{color_text('Do you want to play again? (y/n):', 'cyan')} ").lower().strip()
        if answer != 'y':
            clear_screen()
            show_highscores()
            print(color_text("=" * 50, "cyan"))
            print(color_text("     Thanks for playing! See you next time! 👋", "bright_yellow"))
            print(color_text("=" * 50 + "\n", "cyan"))
            break

if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print()
        sys.exit(0)

    # When launched from a shortcut, keep the window open so the final screen can be read
    if IS_FROZEN:
        input("Press Enter to exit...")