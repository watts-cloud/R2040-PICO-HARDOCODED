import usb_hid
from adafruit_hid.mouse import Mouse
from adafruit_hid.keyboard import Keyboard
from adafruit_hid.keycode import Keycode
import sys
import select
import time

mouse = Mouse(usb_hid.devices)
keyboard = Keyboard(usb_hid.devices)

# --- HOLD: andar segurando o botao (so navegacao Roomba) -------------------
# Comandos NOVOS. CLICK / CLICK_R / CLICK_TAP / CLICK_TAP_R continuam iguais:
# loot, inventario, NPC e bau dependem do timing deles.
#
# HOLD nao dorme — quem segura e o proximo comando nao chegar. Por isso ele
# carrega um PRAZO: se o host travar, fechar ou a serial cair, o loop solta
# sozinho. Sem isso o botao fica preso e o char anda pra sempre.
HOLD_PADRAO_MS = 300
HOLD_MAX_MS = 2000

_hold_ate_ns = None  # prazo do hold ativo; None = botao livre


def _segurar(botao, ms):
    global _hold_ate_ns
    ms = max(1, min(HOLD_MAX_MS, int(ms)))
    if _hold_ate_ns is None:
        mouse.press(botao)
    _hold_ate_ns = time.monotonic_ns() + ms * 1000000


def _soltar():
    global _hold_ate_ns
    if _hold_ate_ns is not None:
        _hold_ate_ns = None
        mouse.release_all()


_DIGITS = {
    "0": "ZERO", "1": "ONE", "2": "TWO", "3": "THREE", "4": "FOUR",
    "5": "FIVE", "6": "SIX", "7": "SEVEN", "8": "EIGHT", "9": "NINE",
}


def _key(name):
    name = name.upper().strip()
    if name in ("/", "SLASH", "BARRA", "FORWARD_SLASH", "INTERNATIONAL1"):
        name = "KEYPAD_FORWARD_SLASH"
    # teclas 0-9 do skillbar (buff/farm)
    if name in _DIGITS:
        name = _DIGITS[name]
    if hasattr(Keycode, name):
        return getattr(Keycode, name)
    return None


def _tap(codigo, hold=0.03):
    if codigo is None:
        return
    try:
        keyboard.press(codigo)
        time.sleep(hold)
        keyboard.release(codigo)
    except Exception:
        pass


def _char_key(ch):
    if "a" <= ch <= "z" or "A" <= ch <= "Z":
        return _key(ch.upper())
    if ch in _DIGITS:
        return _key(_DIGITS[ch])
    if ch == " ":
        return _key("SPACEBAR")
    if ch == "/":
        return _key("KEYPAD_FORWARD_SLASH")
    if ch == "-":
        return _key("MINUS")
    if ch == ".":
        return _key("PERIOD")
    if ch == ",":
        return _key("COMMA")
    return None


while True:
    # Watchdog do HOLD: solta sozinho quando o prazo vence.
    if _hold_ate_ns is not None and time.monotonic_ns() >= _hold_ate_ns:
        _soltar()

    if select.select([sys.stdin], [], [], 0)[0]:
        comando = sys.stdin.readline().strip()

        if comando == "CLICK":
            _soltar()
            mouse.press(Mouse.LEFT_BUTTON)
            time.sleep(0.22)
            mouse.release_all()

        elif comando == "CLICK_R":
            _soltar()
            mouse.press(Mouse.RIGHT_BUTTON)
            time.sleep(0.22)
            mouse.release_all()

        elif comando == "CLICK_TAP":
            # Clique curto p/ navegacao / spam (Roomba) — nao usar em loot
            _soltar()
            mouse.press(Mouse.LEFT_BUTTON)
            time.sleep(0.035)
            mouse.release_all()

        elif comando == "CLICK_TAP_R":
            _soltar()
            mouse.press(Mouse.RIGHT_BUTTON)
            time.sleep(0.035)
            mouse.release_all()

        elif comando == "HOLD" or comando.startswith("HOLD,"):
            partes = comando.split(",")
            ms = HOLD_PADRAO_MS
            if len(partes) == 2:
                try:
                    ms = int(partes[1])
                except ValueError:
                    ms = HOLD_PADRAO_MS
            _segurar(Mouse.LEFT_BUTTON, ms)

        elif comando == "HOLD_R" or comando.startswith("HOLD_R,"):
            partes = comando.split(",")
            ms = HOLD_PADRAO_MS
            if len(partes) == 2:
                try:
                    ms = int(partes[1])
                except ValueError:
                    ms = HOLD_PADRAO_MS
            _segurar(Mouse.RIGHT_BUTTON, ms)

        elif comando == "RELEASE":
            _soltar()

        elif comando == "PING":
            # Unica resposta do firmware: o host confirma que este code.py
            # esta rodando antes de usar HOLD. Sem isso um firmware velho
            # ignora HOLD em silencio e o char nao anda.
            print("PONG")

        elif comando.startswith("MOVE,"):
            partes = comando.split(",")
            if len(partes) == 3:
                try:
                    mouse.move(x=int(partes[1]), y=int(partes[2]))
                except ValueError:
                    pass

        elif comando.startswith("TYPE,"):
            # Só chat PK — não mexe no timing do mouse
            for ch in comando[5:]:
                _tap(_char_key(ch), hold=0.025)
                time.sleep(0.01)

        elif comando.startswith("KEY,"):
            partes = comando.split(",")
            if len(partes) == 2:
                codigo = _key(partes[1])
                if codigo is not None:
                    try:
                        keyboard.press(codigo)
                        time.sleep(0.15)
                        keyboard.release(codigo)
                    except Exception:
                        pass
    else:
        # 10ms atrasava todo comando e a soltura do HOLD na mesma medida.
        time.sleep(0.002)
