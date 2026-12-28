"""Pipo, the raccoon detective who lives on the display when nothing else is going on."""
import math

FLOOR = 53
SOLID, CLEAR, HALF = 1, 0, 2                  # HALF is a checkerboard, the only gray a 1-bit screen has


class Sprite:
    """Rectangles measured from the feet. When drawn, it gets an outline and a clear margin that lifts it off the scenery."""

    def __init__(self, x, facing=1, lift=0):
        self.x, self.facing, self.lift, self.dots = x, facing, lift, {}

    def box(self, x, y, w, h, tone=SOLID):
        for i in range(round(x), round(x) + w):
            for j in range(round(y), round(y) + h):
                self.dots[i, j - self.lift] = (i + j) & 1 if tone == HALF else tone

    def draw(self, screen):
        def around(points):
            return {(i + a, j + b) for i, j in points for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))} - points

        def put(point, on):
            if FLOOR + point[1] < FLOOR:
                screen.pixel(self.x + self.facing * point[0], FLOOR + point[1], on)

        body = set(self.dots)
        outline = around(body)
        margin = around(body | outline)
        for point in margin | around(body | outline | margin):
            put(point, False)
        for point in outline:
            put(point, True)
        for point, tone in self.dots.items():
            put(point, tone)


def _sleeve(box, x, y, w, h):
    box(x, y, w, h, CLEAR)
    box(x - 1, y, 1, h)
    box(x + w, y, 1, h)


def pipo(screen, x, t, facing=1, holding=None, walking=False, asleep=False):
    """holding: None, "case", "coffee", "typing" or "cheer". t is in seconds and drives every movement."""
    phase = t * 8.5 if walking else 0
    stride = math.sin(phase)
    sprite = Sprite(round(x), facing, round(abs(math.cos(phase))) if walking else 0)
    box = sprite.box

    for hip, side in ((-4, -1), (1, 1)):      # legs and shoes
        foot = hip + stride * side * 3
        raised = 1 if walking and math.cos(phase) * side > 0.3 else 0
        box(foot, -6, 4, 5 - raised)
        box(foot, -2 - raised, 5, 2)
    box(-4, -6, 3, 3)
    box(1, -6, 3, 3)

    sway = 0 if walking else round(math.sin(t * 2.3) * 0.6)
    for i, (a, b, w, h) in enumerate(((-9, -12, 3, 5), (-12, -14, 3, 5), (-15, -16, 3, 5), (-17, -17, 2, 4))):     # striped tail
        box(a, b + (sway if i > 1 else 0), w, h, CLEAR if i % 2 else SOLID)

    box(-6, -19, 12, 13, CLEAR)               # trench coat, belt and tie
    box(-7, -12, 14, 6, CLEAR)
    box(-6, -19, 3, 7, HALF)
    box(-7, -12, 3, 6, HALF)
    box(-7, -12, 14, 1)
    box(2, -19, 2, 4)
    box(-5, -20, 11, 1)

    dx, dy = (1, 2) if asleep else (0, 0)     # the head drops when he sleeps

    def head(a, b, w, h, tone=SOLID):
        box(a + dx, b + dy, w, h, tone)

    for ear in (-8, 3):
        head(ear, -32, 5, 5)
        head(ear + 1, -31, 3, 3, CLEAR)
        head(ear + 2, -32, 1, 1)
    head(-8, -29, 16, 9, CLEAR)
    head(-8, -29, 4, 9, HALF)
    head(6, -25, 6, 4, CLEAR)                 # snout, nose and mask
    head(11, -26, 2, 2)
    head(0, -27, 9, 3)
    if not asleep and t % 3.7 > 0.15:         # the eye, which blinks
        head(5, -26, 2, 1, CLEAR)

    if holding == "case":
        a = 3 + stride * 2
        _sleeve(box, a - 1, -18, 3, 7)
        box(a - 5, -10, 13, 8, CLEAR)
        box(a - 1, -11, 4, 2)
        box(a - 4, -9, 11, 6)
        box(a - 3, -8, 9, 1, CLEAR)
        box(a, -6, 3, 1, CLEAR)
    elif holding == "coffee":
        b = -21 if t % 3.4 > 2.5 else -16
        _sleeve(box, 1, -18, 3, 4)
        box(3, b + 1, 6, 2, CLEAR)
        box(3, b + 3, 6, 1)
        box(9, b - 2, 6, 6)
        box(10, b - 1, 4, 4, CLEAR)
        box(15, b - 1, 1, 3)
    elif holding == "typing":
        k = int(t * 9) % 2
        box(2, -17 + k, 9, 2, CLEAR)
        box(2, -15 + k, 9, 1)
        box(10, -17 - k, 2, 2)
        box(2, -18 + k, 9, 1)
    elif holding == "cheer":
        for i, a in enumerate((-11, 9)):
            b = -25 - (int(t * 6) % 2 ^ i)
            _sleeve(box, a, b, 3, 7)
    else:
        _sleeve(box, 1, -18, 3, 8)
        box(1, -11, 3, 2)
    sprite.draw(screen)

    if asleep:                                # three Zs, rising and growing
        for k in range(3):
            u = (t * 0.45 + k / 3) % 1
            a, b, size = round(x + facing * (13 + u * 9)), round(FLOOR - 26 - u * 14), 3 + int(u * 3)
            for i in range(size):
                for i2, j2 in ((i, 0), (i, size - 1), (size - 1 - i, i)):
                    screen.pixel(a + i2, b + j2)


def city(screen, t):
    """Night skyline at half tone. It stays still on purpose: a slow LCD smears anything that scrolls."""
    for i, (x, top) in enumerate(((0, 30), (15, 22), (31, 34), (47, 18), (64, 28), (82, 21), (99, 32), (114, 25))):
        width = 13 + i % 3
        for a in range(x, x + width):
            for b in range(top, FLOOR):
                if (a + b) & 1 and a % 2 == 0:
                    screen.pixel(a, b)
        for n, (a, b) in enumerate((a, b) for b in range(top + 4, FLOOR - 4, 7) for a in range(x + 3, x + width - 3, 5)):
            if (n * 7 + i * 3 + int(t / 5)) % 4 == 0:            # lights go on and off now and then
                screen.rect(a - 1, b - 1, 4, 5, False)
                screen.rect(a, b, 2, 3)
    for k in range(9):
        screen.pixel((k * 37 + 11) % 126, 12 + (k * 5) % 9)
