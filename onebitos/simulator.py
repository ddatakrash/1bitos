"""Draws the frames as the orange LCD would show them, to work without the board."""
import time

from PIL import Image

from .screen import HEIGHT, WIDTH

LIT, DARK = (247, 148, 29), (74, 34, 8)
FPS = 12.5


def picture(frame, scale=4):
    image = Image.new("P", (WIDTH, HEIGHT))
    image.putpalette([*LIT, *DARK])
    image.putdata([frame[(y >> 3) * WIDTH + x] >> (y & 7) & 1 for y in range(HEIGHT) for x in range(WIDTH)])
    return image.resize((WIDTH * scale, HEIGHT * scale), Image.Resampling.NEAREST)


def record(path, folder):
    """A tour of the four screens. Events are (second, event, value)."""
    from .__main__ import build
    desk = build(folder)
    script = [(11, "press", 1), (12, "knob", 120), (12.4, "knob", 180), (12.8, "knob", 270), (13.6, "press", 2), (17, "press", 1), (18, "knob", 260),
              (19, "press", 2), (20, "knob", 520), (21, "knob", 800), (22, "press", 1), (23, "knob", 0), (28, "end", 0)]
    start = time.mktime((2026, 1, 1, 9, 41, 0, 0, 0, -1))       # a fixed clock keeps the recording the same every time
    frames, t = [], 0.0
    while script:
        while script and script[0][0] <= t:
            _, event, value = script.pop(0)
            desk.handle(event, value, start + t)
        frames.append(picture(desk.draw(start + t)))
        t += 1 / FPS
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=int(1000 / FPS), loop=0)
