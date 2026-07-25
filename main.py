from pathlib import Path
import subprocess
import sys
import time


COUNTDOWN = 5
DELAY = 0.2

LEFT_CTRL = 29
LEFT_SHIFT = 42
LEFT_ALT = 56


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
}


PLAIN_SYMBOLS = {
    "[": 26,
    "]": 27,
}


def press_shifted(scan_code):
    import keyboard

    keyboard.press(LEFT_SHIFT)

    try:
        keyboard.press(scan_code)
        keyboard.release(scan_code)
    finally:
        keyboard.release(LEFT_SHIFT)


def prepare_keyboard():
    import keyboard

    # Отпускаем модификаторы, которые могли остаться после Alt+Tab.
    for key in (LEFT_CTRL, LEFT_SHIFT, LEFT_ALT):
        try:
            keyboard.release(key)
        except Exception:
            pass

    time.sleep(0.5)

    # Нейтральные события для захвата клавиатуры удалённым окном.
    for _ in range(3):
        keyboard.press(LEFT_SHIFT)
        time.sleep(0.05)
        keyboard.release(LEFT_SHIFT)
        time.sleep(0.25)

    time.sleep(0.5)


def print_text():
    import keyboard

    text = sys.stdin.read()

    # Не отправляем Enter и Tab автоматически.
    text = (
        text
        .replace("\u00a0", " ")
        .replace("\r\n", " ")
        .replace("\r", " ")
        .replace("\n", " ")
        .replace("\t", " ")
    )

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

    for position, character in enumerate(text, start=1):
        try:
            if character in SHIFTED_SYMBOLS:
                press_shifted(SHIFTED_SYMBOLS[character])

            elif "A" <= character <= "Z":
                keyboard.press(LEFT_SHIFT)

                try:
                    keyboard.press_and_release(character.lower())
                finally:
                    keyboard.release(LEFT_SHIFT)

            else:
                keyboard.write(character, delay=0)

        except StopIteration:
            print(
                f"\nНе удалось напечатать символ {position}: "
                f"{character!r} (U+{ord(character):04X})"
            )
            return 1

        time.sleep(DELAY)

    print("\nПечать завершена.")
    return 0


if "--print" in sys.argv:
    raise SystemExit(print_text())


# Заранее запрашиваем права для библиотеки keyboard.
subprocess.run(
    ["sudo", "-v"],
    check=True,
)


# GNOME/GTK-окно ввода текста.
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


if dialog.returncode != 0:
    print("Операция отменена.")
    raise SystemExit


text = dialog.stdout.rstrip("\n")

if not text:
    print("Текст не введён.")
    raise SystemExit


script_path = Path(__file__).resolve()

# Нельзя применять resolve() к sys.executable:
# иначе путь .venv может превратиться в системный Python.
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