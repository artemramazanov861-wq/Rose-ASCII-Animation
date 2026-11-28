# -*- coding: utf-8 -*-
"""
Красная роза в консоли — вид сверху, крупным планом.
Бутон -> распускается -> цветёт -> вянет -> оседает -> гниёт.

Запуск:  python rose.py
Тест:    python rose.py --test          (контрольные кадры)
         python rose.py --test --plain  (без ANSI-цветов)
"""
import os
import sys
import math
import time
import random

W, H = 66, 28            # сцена в символах
CXc  = W / 2.0
CYc  = 12.0
RPIX = 10.0              # радиус розы в строках
DUR  = 32.0              # секунд на всю жизнь
ESC  = "\x1b["

RAMP = " .:-=+*#%@"      # яркость -> символ

GRAD = [(0.00, (56, 2, 10)),      # тёмная щель между лепестками
        (0.35, (120, 8, 24)),
        (0.65, (185, 24, 48)),
        (1.00, (255, 100, 110))]  # блики на краях лепестков

BROWN  = (110, 64, 28)
ROTCOL = (58, 46, 32)

# ---------------------------------------------------------------- утилиты

def ss(a, b, x):
    if b <= a:
        return 1.0
    t = (x - a) / (b - a)
    return max(0.0, min(1.0, t))


def lerp(a, b, k):
    return a + (b - a) * k


def mix(c1, c2, k):
    return tuple(int(round(lerp(c1[i], c2[i], k))) for i in range(3))


def grad_color(b):
    for (b0, c0), (b1, c1) in zip(GRAD, GRAD[1:]):
        if b <= b1:
            k = 0.0 if b1 <= b0 else (b - b0) / (b1 - b0)
            return mix(c0, c1, k)
    return GRAD[-1][1]


# ---------------------------------------------------------------- роза

# слои лепестков: 0 — внешний, 6 — сердцевина
LAYERS = []
for i in range(7):
    LAYERS.append({
        "R":   (1.0 - 0.135 * i) ** 0.85,   # радиус слоя
        "k":   6 + i,                        # число лепестков в слое
        "amp": 0.16 - 0.012 * i,             # волнистость края
        "ph":  2.399 * i,                    # сдвиг слоя (спираль)
    })
NL = len(LAYERS)

# мусор вокруг: опавшие лепестки (угол, радиус, символ, цвет)
DEBRIS = []
_rnd = random.Random(11)
for _ in range(34):
    ang = _rnd.random() * 6.28318
    rad = 1.08 + _rnd.random() * 0.50
    col = mix((190, 50, 60), BROWN, _rnd.random())
    DEBRIS.append((ang, rad, _rnd.choice(".,*%o'"),
                   col, 0.1 + _rnd.random() * 0.8))

# статическая геометрия экрана — считается один раз
STAT = []
for y in range(H):
    for x in range(W):
        dx = (x - CXc) / (RPIX * 2.0)    # символы выше, чем шире
        dy = (y - CYc) / RPIX
        rnd = random.Random((x + 1) * 9176 + (y + 1) * 31337)
        STAT.append((x, y, math.hypot(dx, dy), math.atan2(dy, dx),
                     rnd.random(), rnd.random()))


def env(t):
    """Фазы жизни: (бутоность, увядание, гниение, вращение, дыхание)."""
    bloom  = ss(2, 9, t)
    wilt   = ss(15, 22, t)
    rot    = ss(23, 31, t)
    spin   = 0.35 * t * (1 - ss(15, 18, t))
    breath = 1.0 + 0.02 * math.sin(t * 0.9) * (1 - wilt)
    return bloom, wilt, rot, spin, breath


def build_frame(t):
    bloom, wilt, rot, spin, breath = env(t)
    rscale = breath * (1 - 0.30 * rot)          # роза ссыхается
    sink   = 2.0 * ss(18, 27, t)                # оседает вниз, когда умирает
    grid = {}

    # опавшие лепестки вокруг
    for ang, rad, ch, col, th0 in DEBRIS:
        if rot <= th0:
            continue
        x = int(round(CXc + math.cos(ang) * rad * RPIX * 2.0))
        y = int(round(CYc + sink + math.sin(ang) * rad * RPIX))
        if 0 <= x < W and 0 <= y < H:
            grid[(x, y)] = (ch, mix(col, ROTCOL, rot * 0.6))

    for (x, y, r, th, rc1, rc2) in STAT:
        rr = r / rscale
        if rr > 1.35:
            continue

        # ищем самый глубокий слой, которому принадлежит точка
        hit = None
        inner_edge = None
        for i in range(NL - 1, -1, -1):
            L = LAYERS[i]
            o = ss(i * 0.11, i * 0.11 + 0.30, bloom)     # слой раскрывается
            re = L["R"] * (0.22 + 0.78 * o)
            edge = re * (1 + L["amp"] * math.sin(L["k"] * th + L["ph"] + spin))
            if rr <= edge:
                hit = (i, edge)
                break
            inner_edge = edge
        if hit is None:
            continue
        i, edge = hit

        if inner_edge is None:
            # сердцевина — тугая спираль
            u = 1.0
            sv = 0.5 + 0.5 * math.sin(3 * th + rr * 34.0 + spin * 1.7)
            b = 0.22 + 0.60 * sv
        else:
            u = (edge - rr) / max(edge - inner_edge, 0.02)
            band = math.exp(-((u - 0.16) / 0.18) ** 2)              # блик на лепестке
            rim = math.exp(-(u / 0.06) ** 2)                        # светлый край
            b = 0.15 + 0.80 * band * (0.70 + 0.30 * math.cos(L["k"] * th + L["ph"] + spin))
            b = b + 0.30 * rim
            b *= (1.0 - 0.09 * i)                                   # глубже — темнее
            # увядание: край крошится
            if wilt > 0 and u < 0.14 and rc1 < wilt * 0.45:
                continue

        b *= (1 - 0.30 * (1 - bloom))       # бутон темнее
        if wilt > 0:
            b *= (1 - 0.40 * wilt)          # тускнеет
        b = max(0.0, min(1.0, b))

        col = grad_color(b)
        if wilt > 0:
            col = mix(col, BROWN, wilt * 0.7)

        ch = RAMP[int(b * (len(RAMP) - 1) + 0.5)]

        if rot > 0 and rc2 < rot * 0.75:    # гниль съедает клетку
            ch = "#%&=~+"[int(rc2 * 997) % 6]
            col = mix(col, ROTCOL, 0.85)

        yy = y + int(round(sink))
        if 0 <= x < W and 0 <= yy < H:
            grid[(x, yy)] = (ch, col)

    return grid


def render(grid, color=True, clear=False):
    rows = []
    for y in range(H):
        line = []
        for x in range(W):
            ch, col = grid.get((x, y), (" ", None))
            if color and col:
                line.append("%s38;2;%d;%d;%dm%s" % (ESC, col[0], col[1], col[2], ch))
            else:
                line.append(ch)
        rows.append("".join(line) + (ESC + "0m" if color else ""))
    head = ESC + "2J" + ESC + "H" if clear else ""
    return head + "\n".join(rows)


# ---------------------------------------------------------------- запуск

def play(color=True):
    sys.stdout.write(ESC + "?25l")            # спрятать курсор
    try:
        t = 0.0
        while t <= DUR:
            sys.stdout.write(render(build_frame(t), color=color, clear=True))
            sys.stdout.flush()
            time.sleep(0.1)
            t += 0.1
        sys.stdout.write(render(build_frame(DUR), color=color, clear=True))
        sys.stdout.write("\n" + ESC + "0m")
        sys.stdout.write(ESC + "90m      ~ здесь лежала роза ~" + ESC + "0m\n")
        sys.stdout.write(ESC + "90m        расцвела - и отцвела" + ESC + "0m\n")
    finally:
        sys.stdout.write(ESC + "?25h")
        sys.stdout.flush()


def main():
    if os.name == "nt":
        os.system("")     # включает ANSI-коды в cmd.exe / PowerShell (Windows 10+)
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    args = sys.argv[1:]
    color = "--plain" not in args

    if "--test" in args:
        for t in (0.5, 4, 8, 12, 18, 25, 28, 31.8):
            print("--- t=%s ---" % t)
            print(render(build_frame(t), color=color))
        return

    while True:
        play(color=color)
        try:
            input("\n[Enter] - посмотреть ещё раз, [Ctrl+C] - выход > ")
        except (EOFError, KeyboardInterrupt):
            print()
            break


if __name__ == "__main__":
    main()
