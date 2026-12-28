"""The four screens. Each one draws itself and reacts to the knob (0 to 1000) and to keys 2 to 4. Key 1 changes screens."""
import os
import time

from .pipo import city, pipo
from .screen import HEIGHT, WIDTH, Screen


class App:
    name, keys = "", ("", "", "")

    def draw(self, screen, now):
        raise NotImplementedError

    def knob(self, value):
        pass

    def press(self, key, now):
        pass


class Home(App):
    """Pipo walks in, does something for a while and leaves."""
    name, keys = "PIPO", ("NEXT", "", "SLEEP")
    ACTS = ("coffee", "typing", None, "cheer")

    def __init__(self):
        self.act, self.started, self.asleep = 0, None, False

    def draw(self, screen, now):
        if self.started is None:
            self.started = now
        t = now - self.started
        if t > 17 and not self.asleep:
            self.act, self.started, t = (self.act + 1) % len(self.ACTS), now, 0
        city(screen, now)
        if self.asleep:
            pipo(screen, 62, now, asleep=True)
        elif t < 4:
            pipo(screen, -18 + 20 * t, t, holding="case", walking=True)
        elif t < 13:
            pipo(screen, 62, t, holding=self.ACTS[self.act])
        else:
            pipo(screen, 62 + 21 * (t - 13), t, holding="case", walking=True)

    def press(self, key, now):
        if key == 2:
            self.act, self.started, self.asleep = (self.act + 1) % len(self.ACTS), now, False
        elif key == 4:
            self.asleep, self.started = not self.asleep, now


class Focus(App):
    """Countdown. The knob sets the minutes while it is stopped."""
    name = "FOCUS"

    def __init__(self, minutes=25):
        self.length = self.left = minutes * 60
        self.ends = None

    @property
    def keys(self):
        return ("STOP" if self.ends else "GO", "RESET", "")

    def remaining(self, now):
        return max(0, self.ends - now) if self.ends else self.left

    def finished(self, now):
        return self.ends is not None and now >= self.ends

    def knob(self, value):
        if self.ends is None:
            self.length = self.left = (1 + round(value * 89 / 1000)) * 60

    def press(self, key, now):
        if key == 3 or self.finished(now):
            self.left, self.ends = self.length, None
        elif key == 2:
            if self.ends:
                self.left, self.ends = self.remaining(now), None
            else:
                self.ends = now + self.left

    def draw(self, screen, now):
        if self.finished(now):
            pipo(screen, 28, now, holding="cheer")
            screen.text("DONE!", 60, 20, scale=3)
            screen.text("%d MINUTES" % (self.length // 60), 66, 42)
            return
        seconds = int(self.remaining(now) + 0.999)
        for x, digit in zip((6, 32, 68, 94), "%02d%02d" % divmod(seconds, 60)):
            screen.big_digit(int(digit), x, 13, 22, 34)
        if self.ends is None or now % 1 < 0.6:
            screen.rect(59, 21, 4, 4)
            screen.rect(59, 35, 4, 4)
        screen.rect(6, 50, 110 * (1 - self.remaining(now) / self.length), 2)


class Checklist(App):
    """A text file, one task per line. A finished one starts with "x ". Edit it anywhere, the display follows."""
    name, keys = "LIST", ("DONE", "", "")
    ROWS = 4

    def __init__(self, path):
        self.path, self.stamp, self.items, self.at, self.top = path, None, [], 0, 0

    def load(self):
        try:
            stamp = os.stat(self.path).st_mtime_ns
        except OSError:
            self.items, self.stamp = [], None
            return
        if stamp != self.stamp:
            with open(self.path, encoding="utf-8") as file:
                self.items = [line.rstrip("\n") for line in file if line.strip()]
            self.stamp = stamp
        self.at = min(self.at, max(0, len(self.items) - 1))

    def knob(self, value):
        if self.items:
            self.at = min(len(self.items) - 1, value * len(self.items) // 1000)

    def press(self, key, now):
        self.load()
        if key != 2 or not self.items:
            return
        item = self.items[self.at]
        self.items[self.at] = item[2:] if item.startswith("x ") else "x " + item
        temporary = self.path + ".tmp"        # written aside and swapped, so a crash never leaves half a list
        with open(temporary, "w", encoding="utf-8") as file:
            file.write("\n".join(self.items) + "\n")
        os.replace(temporary, self.path)
        self.stamp = os.stat(self.path).st_mtime_ns

    def draw(self, screen, now):
        self.load()
        if not self.items or all(item.startswith("x ") for item in self.items):
            pipo(screen, 28, now, holding="cheer" if self.items else "coffee")
            screen.text("ALL DONE" if self.items else "NO TASKS", 62, 28, scale=2 if self.items else 1)
            if self.items:
                return
        self.top = min(max(self.top, self.at - self.ROWS + 1), self.at)
        for row, item in enumerate(self.items[self.top:self.top + self.ROWS]):
            y, chosen, done = 12 + row * 10, self.top + row == self.at, item.startswith("x ")
            if chosen:
                screen.rect(0, y, 121, 9)
            screen.rect(3, y + 2, 5, 5, not chosen)
            if not done:
                screen.rect(4, y + 3, 3, 3, chosen)
            screen.text((item[2:] if done else item)[:27], 12, y + 2, not chosen)
        if len(self.items) > self.ROWS:
            height = max(6, 38 * self.ROWS // len(self.items))
            screen.rect(125, 12 + (38 - height) * self.at // (len(self.items) - 1), 2, height)


def dither(image, width=WIDTH):
    """Atkinson dithering, as on the first Macs. Returns the rows, True where the pixel is dark."""
    from PIL import Image, ImageOps
    gray = ImageOps.autocontrast(image.convert("L"), cutoff=1)
    gray = gray.resize((width, max(1, round(gray.height * width / gray.width))), Image.Resampling.LANCZOS)
    w, h = gray.size
    values = [float(v) for v in gray.tobytes()]
    rows = []
    for y in range(h):
        row = []
        for x in range(w):
            old = values[y * w + x]
            light = old > 127
            row.append(not light)
            error = (old - 255 * light) / 8   # an eighth to six neighbours. The missing quarter is what keeps whites clean
            for dx, dy in ((1, 0), (2, 0), (-1, 1), (0, 1), (1, 1), (0, 2)):
                if 0 <= x + dx < w and y + dy < h:
                    values[(y + dy) * w + x + dx] += error
        rows.append(row)
    return rows


class Pictures(App):
    """Shows a folder of images in one bit. The knob moves over the ones taller than the screen."""
    name, keys = "PICS", ("NEXT", "", "")
    TOP, BOTTOM = 10, 53

    def __init__(self, folder):
        self.folder, self.at, self.scroll, self.loaded, self.rows = folder, 0, 0.0, None, []

    def files(self):
        try:
            return sorted(f for f in os.listdir(self.folder) if f.lower().endswith((".png", ".jpg", ".jpeg", ".gif", ".webp")))
        except OSError:
            return []

    def knob(self, value):
        self.scroll = value / 1000

    def press(self, key, now):
        if key == 2:
            self.at += 1

    def draw(self, screen, now):
        files = self.files()
        if not files:
            pipo(screen, 28, now)
            screen.text("NO PICTURES", 60, 28)
            return
        name = files[self.at % len(files)]
        if name != self.loaded:
            self.loaded = name
            try:
                from PIL import Image
                with Image.open(os.path.join(self.folder, name)) as image:
                    self.rows = dither(image)
            except (ImportError, OSError):
                self.rows = []
        if not self.rows:
            screen.text("CANNOT OPEN " + name[:18], 4, 28)
            return
        first = round(self.scroll * max(0, len(self.rows) - (self.BOTTOM - self.TOP)))
        for y, row in enumerate(self.rows[first:first + self.BOTTOM - self.TOP]):
            for x, dark in enumerate(row):
                if dark:
                    screen.pixel(x, self.TOP + y)


class Desk:
    """Holds the apps, the tab bar and the footer."""

    def __init__(self, apps):
        self.apps, self.current = apps, 0
        self.pressed = (0, 0.0)

    @property
    def app(self):
        return self.apps[self.current]

    def handle(self, event, value, now):
        if event == "knob":
            self.app.knob(value)
        elif event == "press":
            self.pressed = (value, now)
            if value == 1:
                self.current = (self.current + 1) % len(self.apps)
            else:
                self.app.press(value, now)

    def draw(self, now):
        screen = Screen()
        self.app.draw(screen, now)
        screen.rect(0, 0, WIDTH, 9, False)
        screen.rect(0, 9, WIDTH, 1)
        for i, app in enumerate(self.apps):
            x = 2 + i * 32
            if app is self.app:
                screen.rect(x - 2, 0, 4 * len(app.name) + 3, 9)
            screen.text(app.name, x, 2, app is not self.app)
        screen.rect(0, 53, WIDTH, HEIGHT - 53, False)
        screen.rect(0, 53, WIDTH, 1)
        screen.text(time.strftime("%H:%M", time.localtime(now)), 2, 57)
        for i, label in enumerate(self.app.keys):
            if label:
                x, lit = 28 + i * 34, self.pressed[0] == i + 2 and now - self.pressed[1] < 0.25
                screen.rect(x, 56, 7 + 4 * len(label) if lit else 5, 7)
                screen.text(i + 2, x + 1, 57, False)
                screen.text(label, x + 7, 57, not lit)
        return bytes(screen.data)
