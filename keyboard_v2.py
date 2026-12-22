import subprocess
import sys
import time


import gi

gi.require_version("Xdp", "1.0")
from gi.repository import Xdp, GLib


class PortalKeyboard:
    """Временное разрешение GNOME только на ввод клавиатуры."""

    def __init__(self):
        self.portal = Xdp.Portal.new()
        self.session = None
        self.closed = False
        self.held = set()
        self.context = GLib.MainContext.default()

    def _wait(self, begin, finish):
        result = []

        def callback(source, async_result, *_):
            try:
                result.append((True, finish(source, async_result)))
            except Exception as error:
                result.append((False, error))

        begin(callback)
        while not result:
            self.context.iteration(False)
            if self.closed:
                raise RuntimeError("GNOME закрыл сессию ввода")
            time.sleep(0.01)
        ok, value = result[0]
        if not ok:
            raise value
        return value

    def _closed(self, *_):
        self.closed = True

    def __enter__(self):
        try:
            self.session = self._wait(
                lambda cb: self.portal.create_remote_desktop_session(
                    Xdp.DeviceType.KEYBOARD, Xdp.OutputType(0),
                    Xdp.RemoteDesktopFlags(0), Xdp.CursorMode.HIDDEN,
                    None, cb, None),
                lambda p, r: p.create_remote_desktop_session_finish(r))
            self.session.connect("closed", self._closed)
            print("Подтвердите разрешение на ввод в окне GNOME.")
            started = self._wait(
                lambda cb: self.session.start(None, None, cb, None),
                lambda s, r: s.start_finish(r))
            if not started or not (self.session.get_devices() & Xdp.DeviceType.KEYBOARD):
                raise RuntimeError("Разрешение на клавиатуру не получено")
            return self
        except BaseException:
            self.__exit__(None, None, None)
            raise

    def _send(self, code, pressed):
        while self.context.pending():
            self.context.iteration(False)
        if self.closed:
            raise RuntimeError("GNOME закрыл сессию ввода")
        state = Xdp.KeyState.PRESSED if pressed else Xdp.KeyState.RELEASED
        self.session.keyboard_key(False, code, state)
        if pressed:
            self.held.add(code)
        else:
            self.held.discard(code)

    def press(self, code):
        self._send(code, True)

    def release(self, code):
        self._send(code, False)

    def __exit__(self, *_):
        if self.session is not None and not self.closed:
            try:
                for code in tuple(self.held):
                    self.release(code)
            finally:
                if not self.closed:
                    self.session.close()
        self.closed = True


COUNTDOWN = 5

# Пауза между отдельными символами.
DELAY = 0.1

# Пауза между нажатием и отпусканием клавиши.
KEY_EVENT_DELAY = 0.05

# Пауза после переключения раскладки.
LAYOUT_SWITCH_DELAY = 0.35

# Пауза после Enter, чтобы редактор успел добавить автоотступ.
ENTER_SETTLE_DELAY = 0.25

# Пауза после последнего символа.
FINAL_DELAY = 0.5

# Преобразовывать Tab в пробелы.
# Так отступы одинаково выглядят в разных редакторах.
EXPAND_TABS = True
TAB_WIDTH = 4

# После Enter удалять автоотступ редактора,
# после чего печатать отступ из исходного текста.
RESET_AUTO_INDENT = True


# Linux scan codes.
LEFT_CTRL = 29
LEFT_SHIFT = 42
LEFT_ALT = 56
LEFT_META = 125

BACKSPACE = 14
TAB = 15
ENTER = 28
SPACE = 57
HOME = 102
END = 107

# Физическая клавиша X.
# Используется как временный маркер при очистке автоотступа.
AUTO_INDENT_MARKER = 45


# Перед началом печати должна быть включена эта раскладка.
INITIAL_LAYOUT = "en"


# Комбинация переключения раскладки: Alt+Shift.
LAYOUT_SWITCH_KEYS = (
    LEFT_ALT,
    LEFT_SHIFT,
)

# Для GNOME Super+Space используйте вместо варианта выше:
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


# Специальные символы русской раскладки с Shift.
RUSSIAN_SHIFTED_SYMBOLS = {
    "№": 4,
}


# Замены типографских символов.
TEXT_REPLACEMENTS = {
    "\u00a0": " ",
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

    for scan_code in scan_codes:
        try:
            keyboard.release(scan_code)
        except Exception:
            pass


def release_modifiers():
    """Отпускает клавиши-модификаторы."""
    release_keys(
        (
            LEFT_CTRL,
            LEFT_SHIFT,
            LEFT_ALT,
            LEFT_META,
        )
    )


def press_scan_code(scan_code, shifted=False):
    """Нажимает одну физическую клавишу по scan code."""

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
    """Нажимает комбинацию физических клавиш."""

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
    """Переключает раскладку только при необходимости."""
    global current_layout

    if target_layout == current_layout:
        return

    release_modifiers()

    press_hotkey(LAYOUT_SWITCH_KEYS)

    time.sleep(LAYOUT_SWITCH_DELAY)

    current_layout = target_layout


def prepare_keyboard():
    """Подготавливает удалённое окно к приёму клавиш."""

    release_modifiers()

    time.sleep(0.5)

    # Нейтральные события для захвата клавиатуры
    # удалённым окном.
    for _ in range(3):
        keyboard.press(LEFT_SHIFT)
        time.sleep(KEY_EVENT_DELAY)

        keyboard.release(LEFT_SHIFT)
        time.sleep(0.25)

    release_modifiers()

    time.sleep(0.5)


def reset_editor_auto_indent():
    """
    Очищает текущую строку после Enter.

    Редактор мог автоматически добавить пробелы или Tab.
    Скрипт печатает временный символ, выделяет содержимое
    текущей строки через Shift+End и удаляет его.

    После этого курсор находится в нулевой колонке.
    """
    if not RESET_AUTO_INDENT:
        return

    # Временный непробельный символ.
    # В английской раскладке это X, в русской — Ч.
    # Его вид неважен, поскольку он сразу удаляется.
    press_scan_code(AUTO_INDENT_MARKER)

    time.sleep(KEY_EVENT_DELAY)

    # Два нажатия Home переводят курсор в абсолютное начало
    # текущей строки, включая автоматический отступ.
    press_scan_code(
        HOME,
    )
    press_scan_code(HOME)

    # Выделяем только содержимое текущей строки. End не захватывает
    # следующий перенос строки, поэтому Enter не может быть удалён.
    press_scan_code(
        END,
        shifted=True,
    )

    # Удаляем временный символ вместе с автоотступом.
    press_scan_code(BACKSPACE)

    time.sleep(KEY_EVENT_DELAY)


def normalize_text(text):
    """
    Нормализует текст, сохраняя настоящие переносы строк.
    """
    text = (
        text
        .replace("\r\n", "\n")
        .replace("\r", "\n")
    )

    for source, replacement in TEXT_REPLACEMENTS.items():
        text = text.replace(
            source,
            replacement,
        )

    # Python учитывает текущую позицию в строке,
    # поэтому Tab преобразуется в правильное число пробелов.
    if EXPAND_TABS:
        text = text.expandtabs(TAB_WIDTH)

    return text


def print_character(character):
    """Печатает один символ."""

    # Настоящий перенос строки.
    if character == "\n":
        press_scan_code(ENTER)

        # Ждём, пока редактор создаст автоотступ.
        time.sleep(ENTER_SETTLE_DELAY)

        # Удаляем автоотступ редактора.
        reset_editor_auto_indent()

        return

    # Этот вариант используется, только когда
    # EXPAND_TABS установлен в False.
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


def print_text(text):
    """Получает текст через stdin и печатает его."""
    global current_layout

    text = normalize_text(text)

    if not text:
        print("Текст не введён.")
        return 1

    current_layout = INITIAL_LAYOUT

    print(f"Будет напечатано символов: {len(text)}")

    print(
        f"Включите раскладку {INITIAL_LAYOUT.upper()} "
        "и переключитесь в нужное окно."
    )

    print(
        f"Начало через {COUNTDOWN} секунд."
    )

    for remaining in range(COUNTDOWN, 0, -1):
        print(
            f"\rНачало через {remaining} секунд...",
            end="",
            flush=True,
        )

        time.sleep(1)

    print(
        "\rПодготовка клавиатуры...       "
    )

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
                    f"\nНе удалось напечатать символ "
                    f"{position}: {character!r} "
                    f"(U+{ord(character):04X})"
                )

                print(
                    f"Ошибка: "
                    f"{type(error).__name__}: {error}"
                )

                return 1

            time.sleep(DELAY)

        # Даём редактору обработать последний символ.
        time.sleep(FINAL_DELAY)

    finally:
        release_modifiers()

    print("\nПечать завершена.")

    return 0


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
# строки в самом конце.
#
# Удаляется только один последний перенос.
# Все внутренние переносы сохраняются.
if text.endswith("\n"):
    text = text[:-1]


if not text:
    print("Текст не введён.")
    raise SystemExit(1)


try:
    with PortalKeyboard() as keyboard:
        raise SystemExit(print_text(text))
except KeyboardInterrupt:
    print("\nОперация остановлена.")
    raise SystemExit(130)
except Exception as error:
    print(f"Ошибка портала: {error}", file=sys.stderr)
    raise SystemExit(1)