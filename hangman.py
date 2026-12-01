"""Hangman: asks whether to play in the terminal or in the graphic interface, then starts it.

Skip the question with `--cli` or `--gui`.
"""
import json
import os
import sys

from hangman_core import (DIFFICULTIES, IS_FROZEN, MAX_ERRORS, Round, load_highscores,
                          load_words, migrate_legacy_highscores, play_sound, save_highscore,
                          words_file)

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


def cli_load_words(difficulty):
    """Loads a word list, or explains the problem and exits"""
    filename = words_file(difficulty)
    try:
        return load_words(difficulty)
    except FileNotFoundError:
        print(color_text(f"\n❌ Error: '{filename}' not found!", "red"))
        print(f"Make sure you have {filename} in the correct folder.")
    except json.JSONDecodeError:
        print(color_text(f"\n❌ Error: '{filename}' is not a valid JSON file!", "red"))
    input("\nPress Enter to exit...")
    sys.exit(1)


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


def clear_screen():
    """Clears the terminal screen"""
    os.system('cls' if os.name == 'nt' else 'clear')


def choose_difficulty():
    """Allows the player to choose difficulty level"""
    while True:
        print(color_text("=" * 50, "cyan"))
        print(color_text("         WELCOME TO HANGMAN GAME!", "bright_yellow"))
        print(color_text("=" * 50, "cyan"))
        print("\nChoose difficulty level:")
        for number, (key, color) in enumerate((("easy", "green"), ("medium", "yellow"), ("hard", "red")), 1):
            level = DIFFICULTIES[key]
            print(f"{color_text(str(number), color)} - {level['label']} ({level['description']})")
        print(f"{color_text('4', 'cyan')} - View High Scores")

        while True:
            choice = input(f"\n{color_text('Enter 1, 2, 3, or 4:', 'magenta')} ").strip()
            if choice in ('1', '2', '3'):
                return ('easy', 'medium', 'hard')[int(choice) - 1]
            if choice == '4':
                show_highscores()
                input(color_text("\nPress Enter to continue...", "cyan"))
                clear_screen()
                break
            print(color_text("Invalid option! Try again.", "red"))


def display_game(game, last_guess=None, was_correct=None):
    """Displays the current game state"""
    clear_screen()
    print(color_text("=" * 50, "cyan"))
    print(color_text("                HANGMAN GAME", "bright_yellow"))
    print(color_text("=" * 50, "cyan"))

    # Hangman drawing with color
    errors = game.errors
    hangman_color = "red" if errors >= 4 else "yellow" if errors >= 2 else "white"
    print(color_text(HANGMAN_PICS[errors], hangman_color))

    print(f"\n{color_text('Hint:', 'cyan')} {game.hint}")
    print(f"\n{color_text('Word:', 'bright_yellow')} {' '.join(game.hidden_word)}")

    # Show feedback for last guess
    if last_guess:
        if was_correct:
            print(f"\n{color_text('✓ Correct!', 'bright_green')} Letter '{last_guess}' is in the word!")
        else:
            print(f"\n{color_text('✗ Wrong!', 'bright_red')} Letter '{last_guess}' is not in the word.")

    wrong = ', '.join(sorted(game.wrong_letters)) if game.wrong_letters else 'None'
    print(f"\n{color_text('Wrong letters:', 'red')} {wrong}")
    print(f"{color_text('Attempts remaining:', 'green')} {color_text(str(game.attempts_left), 'bright_green')}")
    print(f"{color_text('Current Score:', 'magenta')} {color_text(str(game.score), 'bright_yellow')}")
    print(color_text("=" * 50, "cyan"))


def play():
    """Plays one word in the terminal"""
    difficulty = choose_difficulty()
    game = Round(difficulty, cli_load_words(difficulty))
    last_guess = None
    was_correct = None

    while not game.over:
        display_game(game, last_guess, was_correct)

        letter = input(f"\n{color_text('Enter a letter:', 'cyan')} ").upper().strip()
        result = game.guess(letter)
        if result in ("invalid", "repeated"):
            last_guess = None
            was_correct = None
            continue

        last_guess = letter
        was_correct = result == "correct"
        play_sound(result)

    # End of game
    final_score = game.score
    display_game(game)

    if game.won:
        print(color_text("\n🎉 CONGRATULATIONS! You won! 🎉", "bright_green"))
        print(color_text(f"Final Score: {final_score}", "bright_yellow"))
        play_sound("win")

        # Save high score
        player_name = input(color_text("\nEnter your name for the leaderboard: ", "cyan")).strip()
        if player_name:
            save_highscore(player_name, final_score, difficulty)
            print(color_text("Score saved!", "green"))
    else:
        print(color_text(f"\n💀 GAME OVER! The word was: {game.word}", "bright_red"))
        print(color_text(f"Final Score: {final_score}", "yellow"))
        play_sound("lose")

    print(color_text("\n" + "=" * 50, "cyan"))


def run_cli():
    """Terminal game with restart loop"""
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


def choose_interface(args):
    """Returns 'cli' or 'gui', from the command line or by asking the player"""
    if "--cli" in args:
        return "cli"
    if "--gui" in args:
        return "gui"

    clear_screen()
    print(color_text("=" * 50, "cyan"))
    print(color_text("              🎮 HANGMAN GAME 🎮", "bright_yellow"))
    print(color_text("=" * 50, "cyan"))
    print("\nHow do you want to play?")
    print(f"{color_text('1', 'green')} - Terminal (CLI)")
    print(f"{color_text('2', 'cyan')} - Graphic interface (window)")

    while True:
        choice = input(f"\n{color_text('Enter 1 or 2:', 'magenta')} ").strip()
        if choice == '1':
            return "cli"
        if choice == '2':
            return "gui"
        print(color_text("Invalid option! Try again.", "red"))


def main():
    """Asks for the interface and starts it. Returns the interface that ran."""
    migrate_legacy_highscores()
    mode = choose_interface(sys.argv[1:])

    if mode == "gui":
        try:
            import hangman_gui
            app = hangman_gui.create_app()
        except Exception as error:  # No Tk installed, no display available, ...
            print(color_text(f"\n⚠ The graphic interface could not start ({error}).", "yellow"))
            print("Starting the terminal version instead.\n")
            input(color_text("Press Enter to continue...", "cyan"))
        else:
            app.mainloop()
            return "gui"

    clear_screen()
    run_cli()
    return "cli"


if __name__ == "__main__":
    try:
        mode = main()
    except (KeyboardInterrupt, EOFError):
        print()
        sys.exit(0)

    # When launched from a shortcut, keep the terminal open so the final screen can be read
    if IS_FROZEN and mode == "cli":
        input("Press Enter to exit...")
