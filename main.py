from pathlib import Path
import subprocess
import sys
import time


COUNTDOWN = 5

# Пауза между отдельными символами.
DELAY = 0.2

# Пауза между нажатием и отпусканием клавиши.
KEY_EVENT_DELAY = 0.05

# Пауза после переключения раскладки.
LAYOUT_SWITCH_DELAY = 0.35

# Пауза после последнего символа.
FINAL_DELAY = 0.5


# Linux scan codes.
LEFT_CTRL = 29
LEFT_SHIFT = 42
LEFT_ALT = 56
LEFT_META = 125

TAB = 15
ENTER = 28
SPACE = 57


# Раскладка, которая должна быть активна перед началом печати.
# Во время обратного отсчёта включите именно её.
INITIAL_LAYOUT = "en"


# Комбинация переключения раскладки.
# Текущий вариант: Alt+Shift.
LAYOUT_SWITCH_KEYS = (
    LEFT_ALT,
    LEFT_SHIFT,
)

# Для стандартной комбинации GNOME Super+Space
# закомментируйте вариант выше и используйте:
#
# LAYOUT_SWITCH_KEYS = (
#     LEFT_META,
#     SPACE,
# )


ENGLISH_LETTERS = {
    "q": 16,
    "w": 17,
    "e": 18,
    "r": 19,
    "t": 20,
    "y": 21,
    "u": 22,
    "i": 23,
    "o": 24,
    "p": 25,

    "a": 30,
    "s": 31,
    "d": 32,
    "f": 33,
    "g": 34,
    "h": 35,
    "j": 36,
    "k": 37,
    "l": 38,

    "z": 44,
    "x": 45,
    "c": 46,
    "v": 47,
    "b": 48,
    "n": 49,
    "m": 50,
}


RUSSIAN_LETTERS = {
    "й": 16,
    "ц": 17,
    "у": 18,
    "к": 19,
    "е": 20,
    "н": 21,
    "г": 22,
    "ш": 23,
    "щ": 24,
    "з": 25,
    "х": 26,
    "ъ": 27,

    "ф": 30,
    "ы": 31,
    "в": 32,
    "а": 33,
    "п": 34,
    "р": 35,
    "о": 36,
    "л": 37,
    "д": 38,
    "ж": 39,
    "э": 40,
    "ё": 41,

    "я": 44,
    "ч": 45,
    "с": 46,
    "м": 47,
    "и": 48,
    "т": 49,
    "ь": 50,
    "б": 51,
    "ю": 52,
}


DIGITS = {
    "1": 2,
    "2": 3,
    "3": 4,
    "4": 5,
    "5": 6,
    "6": 7,
    "7": 8,
    "8": 9,
    "9": 10,
    "0": 11,
}


# Символы английской раскладки с Shift.
SHIFTED_SYMBOLS = {
    "!": 2,
    "@": 3,
    "#": 4,
    "$": 5,
    "%": 6,
    "^": 7,
    "&": 8,
    "*": 9,
    "(": 10,
    ")": 11,

    "_": 12,
    "+": 13,

    "{": 26,
    "}": 27,

    ":": 39,
    '"': 40,
    "~": 41,
    "|": 43,

    "<": 51,
    ">": 52,
    "?": 53,
}


# Символы английской раскладки без Shift.
PLAIN_SYMBOLS = {
    "-": 12,
    "=": 13,

    "[": 26,
    "]": 27,

    ";": 39,
    "'": 40,
    "`": 41,
    "\\": 43,

    ",": 51,
    ".": 52,
    "/": 53,
}


# Символы русской раскладки с Shift.
RUSSIAN_SHIFTED_SYMBOLS = {
    "№": 4,
}


# Некоторые символы из скопированного текста невозможно
# ввести обычной клавиатурной комбинацией.
# Заменяем их на ближайшие клавиатурные аналоги.
TEXT_REPLACEMENTS = {
    "\u00a0": " ",   # неразрывный пробел
    "«": '"',
    "»": '"',
    "“": '"',
    "”": '"',
    "„": '"',
    "’": "'",
    "‘": "'",
    "–": "-",
    "—": "-",
    "−": "-",
    "…": "...",
}


current_layout = INITIAL_LAYOUT


class UnsupportedCharacterError(ValueError):
    pass


def release_keys(scan_codes):
    import keyboard

    for scan_code in scan_codes:
        try:
            keyboard.release(scan_code)
        except Exception:
            pass


def release_modifiers():
    release_keys(
        (
            LEFT_CTRL,
            LEFT_SHIFT,
            LEFT_ALT,
            LEFT_META,
        )
    )


def press_scan_code(scan_code, shifted=False):
    """
    Печатает одну клавишу по scan code.

    Если shifted=True, сначала зажимает Shift,
    затем нажимает основную клавишу.
    """
    import keyboard

    if shifted:
        keyboard.press(LEFT_SHIFT)
        time.sleep(KEY_EVENT_DELAY)

    try:
        keyboard.press(scan_code)
        time.sleep(KEY_EVENT_DELAY)

        keyboard.release(scan_code)
        time.sleep(KEY_EVENT_DELAY)

    finally:
        if shifted:
            keyboard.release(LEFT_SHIFT)
            time.sleep(KEY_EVENT_DELAY)


def press_hotkey(scan_codes):
    """Нажимает комбинацию клавиш."""
    import keyboard

    pressed_keys = []

    try:
        for scan_code in scan_codes:
            keyboard.press(scan_code)
            pressed_keys.append(scan_code)
            time.sleep(KEY_EVENT_DELAY)

    finally:
        for scan_code in reversed(pressed_keys):
            try:
                keyboard.release(scan_code)
            except Exception:
                pass

            time.sleep(KEY_EVENT_DELAY)


def ensure_layout(target_layout):
    """
    Переключает раскладку, если текущая раскладка
    отличается от требуемой.
    """
    global current_layout

    if target_layout == current_layout:
        return

    press_hotkey(LAYOUT_SWITCH_KEYS)
    time.sleep(LAYOUT_SWITCH_DELAY)

    current_layout = target_layout


def prepare_keyboard():
    """
    Отпускает модификаторы и отправляет несколько
    нейтральных событий перед печатью.
    """
    import keyboard

    release_modifiers()
    time.sleep(0.5)

    # Помогает удалённому окну начать принимать
    # события виртуальной клавиатуры.
    for _ in range(3):
        keyboard.press(LEFT_SHIFT)
        time.sleep(KEY_EVENT_DELAY)

        keyboard.release(LEFT_SHIFT)
        time.sleep(0.25)

    release_modifiers()
    time.sleep(0.5)


def normalize_text(text):
    """
    Нормализует текст, но сохраняет переносы строк.

    Каждый символ переноса \n впоследствии будет
    напечатан настоящей клавишей Enter.
    """
    text = (
        text
        .replace("\r\n", "\n")
        .replace("\r", "\n")
    )

    for source, replacement in TEXT_REPLACEMENTS.items():
        text = text.replace(source, replacement)

    return text


def print_character(character):
    """Печатает один символ."""

    # Перенос строки — настоящее нажатие Enter.
    if character == "\n":
        press_scan_code(ENTER)
        return

    # Табуляция — настоящее нажатие Tab.
    if character == "\t":
        press_scan_code(TAB)
        return

    if character == " ":
        press_scan_code(SPACE)
        return

    lower_character = character.lower()

    # Русская буква.
    if lower_character in RUSSIAN_LETTERS:
        ensure_layout("ru")

        press_scan_code(
            RUSSIAN_LETTERS[lower_character],
            shifted=character.isupper(),
        )
        return

    # Английская буква.
    if lower_character in ENGLISH_LETTERS:
        ensure_layout("en")

        press_scan_code(
            ENGLISH_LETTERS[lower_character],
            shifted=character.isupper(),
        )
        return

    # Цифра.
    if character in DIGITS:
        ensure_layout("en")

        press_scan_code(
            DIGITS[character],
        )
        return

    # Английский символ с Shift.
    if character in SHIFTED_SYMBOLS:
        ensure_layout("en")

        press_scan_code(
            SHIFTED_SYMBOLS[character],
            shifted=True,
        )
        return

    # Английский символ без Shift.
    if character in PLAIN_SYMBOLS:
        ensure_layout("en")

        press_scan_code(
            PLAIN_SYMBOLS[character],
        )
        return

    # Специальный символ русской раскладки.
    if character in RUSSIAN_SHIFTED_SYMBOLS:
        ensure_layout("ru")

        press_scan_code(
            RUSSIAN_SHIFTED_SYMBOLS[character],
            shifted=True,
        )
        return

    raise UnsupportedCharacterError(
        f"символ {character!r} не добавлен в таблицу клавиш"
    )


def print_text():
    """Получает текст через stdin и печатает его."""
    global current_layout

    text = sys.stdin.read()
    text = normalize_text(text)

    if not text:
        print("Текст не введён.")
        return 1

    current_layout = INITIAL_LAYOUT

    print(f"Будет напечатано символов: {len(text)}")
    print(
        "Перед началом включите раскладку "
        f"{INITIAL_LAYOUT.upper()} и переключитесь "
        "в нужное окно."
    )
    print(f"Начало через {COUNTDOWN} секунд.")

    for remaining in range(COUNTDOWN, 0, -1):
        print(
            f"\rНачало через {remaining} секунд...",
            end="",
            flush=True,
        )
        time.sleep(1)

    print("\rПодготовка клавиатуры...       ")

    prepare_keyboard()

    print("Печать начата.")

    try:
        for position, character in enumerate(
            text,
            start=1,
        ):
            try:
                print_character(character)

            except Exception as error:
                print(
                    f"\nНе удалось напечатать "
                    f"символ {position}: "
                    f"{character!r} "
                    f"(U+{ord(character):04X})"
                )
                print(
                    f"Ошибка: "
                    f"{type(error).__name__}: {error}"
                )
                return 1

            time.sleep(DELAY)

        # Даём удалённому окну обработать
        # последний символ.
        time.sleep(FINAL_DELAY)

    finally:
        release_modifiers()

    print("\nПечать завершена.")
    return 0


if "--print" in sys.argv:
    raise SystemExit(print_text())


# Заранее запрашиваем права администратора,
# необходимые библиотеке keyboard.
try:
    subprocess.run(
        [
            "sudo",
            "-v",
        ],
        check=True,
    )

except subprocess.CalledProcessError:
    print("Не удалось получить права администратора.")
    raise SystemExit(1)


# GNOME/GTK-окно для ввода многострочного текста.
try:
    dialog = subprocess.run(
        [
            "zenity",
            "--text-info",
            "--editable",
            "--title=Перепечатывание текста",
            "--width=650",
            "--height=400",
            "--ok-label=Начать",
            "--cancel-label=Отмена",
        ],
        input="",
        text=True,
        capture_output=True,
        check=False,
    )

except FileNotFoundError:
    print(
        "Программа zenity не найдена. "
        "Установите её и повторите запуск."
    )
    raise SystemExit(1)


if dialog.returncode != 0:
    print("Операция отменена.")
    raise SystemExit(0)


text = dialog.stdout

# Zenity обычно добавляет один служебный перенос
# в самом конце. Удаляем только его.
#
# Все внутренние переносы сохраняются и будут
# напечатаны как Enter.
if text.endswith("\n"):
    text = text[:-1]


if not text:
    print("Текст не введён.")
    raise SystemExit(1)


script_path = Path(__file__).resolve()

# Нельзя применять resolve() к sys.executable:
# путь из .venv может превратиться в путь
# к системному Python.
python_path = sys.executable


result = subprocess.run(
    [
        "sudo",
        "-n",
        python_path,
        str(script_path),
        "--print",
    ],
    input=text,
    text=True,
    check=False,
)


raise SystemExit(result.returncode)