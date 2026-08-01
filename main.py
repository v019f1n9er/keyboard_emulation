from pathlib import Path
import subprocess
import sys
import time


COUNTDOWN = 5

# Пауза между печатью отдельных символов.
DELAY = 0.2

# Пауза между нажатием и отпусканием одной клавиши.
# Она особенно важна при работе через удалённое окно.
KEY_EVENT_DELAY = 0.05

# Пауза после последнего символа.
FINAL_DELAY = 0.5


# Linux scan codes.
LEFT_CTRL = 29
LEFT_SHIFT = 42
LEFT_ALT = 56


# Символы, которые вводятся с зажатым Shift.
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


# Символы, которые вводятся без Shift.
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


def release_modifiers():
    """Отпускает клавиши-модификаторы."""
    import keyboard

    for key in (LEFT_CTRL, LEFT_SHIFT, LEFT_ALT):
        try:
            keyboard.release(key)
        except Exception:
            pass


def press_scan_code(scan_code, shifted=False):
    """Нажимает клавишу по scan code."""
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


def press_uppercase(character):
    """Печатает заглавную английскую букву."""
    import keyboard

    lowercase_character = character.lower()

    keyboard.press(LEFT_SHIFT)
    time.sleep(KEY_EVENT_DELAY)

    try:
        keyboard.press(lowercase_character)
        time.sleep(KEY_EVENT_DELAY)

        keyboard.release(lowercase_character)
        time.sleep(KEY_EVENT_DELAY)

    finally:
        keyboard.release(LEFT_SHIFT)
        time.sleep(KEY_EVENT_DELAY)


def prepare_keyboard():
    """Подготавливает клавиатуру перед началом печати."""
    import keyboard

    # Отпускаем модификаторы, которые могли остаться
    # зажатыми после Alt+Tab.
    release_modifiers()

    time.sleep(0.5)

    # Нейтральные события, чтобы удалённое окно
    # начало принимать ввод с клавиатуры.
    for _ in range(3):
        keyboard.press(LEFT_SHIFT)
        time.sleep(KEY_EVENT_DELAY)

        keyboard.release(LEFT_SHIFT)
        time.sleep(0.25)

    time.sleep(0.5)


def normalize_text(text):
    """Заменяет переносы строк и табуляцию пробелами."""
    return (
        text
        .replace("\u00a0", " ")
        .replace("\r\n", " ")
        .replace("\r", " ")
        .replace("\n", " ")
        .replace("\t", " ")
    )


def print_character(character):
    """Печатает один символ."""
    import keyboard

    if character in SHIFTED_SYMBOLS:
        press_scan_code(
            SHIFTED_SYMBOLS[character],
            shifted=True,
        )
        return

    if character in PLAIN_SYMBOLS:
        press_scan_code(
            PLAIN_SYMBOLS[character],
            shifted=False,
        )
        return

    if "A" <= character <= "Z":
        press_uppercase(character)
        return

    keyboard.write(
        character,
        delay=0,
    )


def print_text():
    """Получает текст через stdin и печатает его."""
    text = sys.stdin.read()
    text = normalize_text(text)

    if not text:
        print("Текст не введён.")
        return 1

    print(f"Будет напечатано символов: {len(text)}")
    print(
        f"Переключитесь в нужное окно. "
        f"Начало через {COUNTDOWN} секунд."
    )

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
        for position, character in enumerate(text, start=1):
            try:
                print_character(character)

            except Exception as error:
                print(
                    f"\nНе удалось напечатать символ {position}: "
                    f"{character!r} "
                    f"(U+{ord(character):04X})"
                )
                print(
                    f"Ошибка: "
                    f"{type(error).__name__}: {error}"
                )
                return 1

            time.sleep(DELAY)

        # Даём удалённому окну обработать последний символ.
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
        ["sudo", "-v"],
        check=True,
    )
except subprocess.CalledProcessError:
    print("Не удалось получить права администратора.")
    raise SystemExit(1)


# GNOME/GTK-окно для ввода текста.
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


text = dialog.stdout.rstrip("\n")

if not text:
    print("Текст не введён.")
    raise SystemExit(1)


script_path = Path(__file__).resolve()

# Не применяем resolve() к sys.executable:
# иначе путь из .venv может превратиться
# в путь к системному Python.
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