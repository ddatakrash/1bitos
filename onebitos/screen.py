"""The frame buffer, in the same layout the LCD uses, so frames go out without conversion."""
import math

WIDTH, HEIGHT = 128, 64

# 3x5 font. Each digit is one row, read as three bits.
_GLYPHS = """
A=25755 B=65656 C=34443 D=65556 E=74647 F=74644 G=34553 H=55755 I=72227 J=11152 K=55655 L=44447 M=57755 N=65555 O=25552 P=65644
Q=25573 R=65655 S=34216 T=72222 U=55557 V=55552 W=55775 X=55255 Y=55222 Z=71247 0=75557 1=26227 2=61247 3=61216 4=55711 5=74616
6=34757 7=71222 8=75757 9=75716 :=02020 .=00002 ,=00024 -=00700 +=02720 /=11244 %=51245 !=22202 ?=61202 (=12221 )=42224 '=22000
"""
FONT = {entry[0]: [int(digit) for digit in entry[2:]] for entry in _GLYPHS.split()}

# Segments a to g of a seven segment digit, one bit each.
_SEGMENTS = [0x3F, 0x06, 0x5B, 0x4F, 0x66, 0x6D, 0x7D, 0x07, 0x7F, 0x6F]


class Screen:
    """1024 bytes: 8 bands of 128 columns, 8 pixels per byte, bit 0 on top."""

    def __init__(self):
        self.data = bytearray(WIDTH * HEIGHT // 8)

    def pixel(self, x, y, on=True):
        x, y = math.floor(x), math.floor(y)
        if not (0 <= x < WIDTH and 0 <= y < HEIGHT):
            return
        index, bit = (y >> 3) * WIDTH + x, 1 << (y & 7)
        if on:
            self.data[index] |= bit
        else:
            self.data[index] &= ~bit

    def get(self, x, y):
        return bool(self.data[(y >> 3) * WIDTH + x] >> (y & 7) & 1)

    def rect(self, x, y, w, h, on=True):
        for j in range(int(h)):
            for i in range(int(w)):
                self.pixel(x + i, y + j, on)

    def frame(self, x, y, w, h):
        self.rect(x, y, w, 1)
        self.rect(x, y + h - 1, w, 1)
        self.rect(x, y, 1, h)
        self.rect(x + w - 1, y, 1, h)

    def text(self, text, x, y, on=True, scale=1):
        """Capitals only. Characters outside the font leave a blank."""
        for char in str(text).upper():
            for j, row in enumerate(FONT.get(char, ())):
                for i in range(3):
                    if row >> (2 - i) & 1:
                        self.rect(x + i * scale, y + j * scale, scale, scale, on)
            x += 4 * scale

    def big_digit(self, digit, x, y, w=22, h=36, thick=7):
        """Heavy digit with cut corners, readable from across the room."""
        half = (h - thick) // 2
        shapes = [
            (x, y, w, thick), (x + w - thick, y, thick, half + thick), (x + w - thick, y + half, thick, h - half), (x, y + h - thick, w, thick),
            (x, y + half, thick, h - half), (x, y, thick, half + thick), (x, y + half, w, thick),
        ]
        for bit, shape in enumerate(shapes):
            if _SEGMENTS[digit] >> bit & 1:
                self.rect(*shape)
        for i in range(3):
            self.rect(x, y + i, 3 - i, 1, False)
            self.rect(x + w - 1 - i, y + h - 3 + i, i + 1, 1, False)
