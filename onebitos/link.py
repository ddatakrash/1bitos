"""Talks to the board.

Only what changed goes out. The screen is split in 128 blocks of 8 bytes, six blocks fit in a packet and up to
four packets travel without an answer, because that is what fits in the 256 byte serial buffer of the board.
"""
import time

BAUD = 500_000
BLOCKS, BLOCK = 128, 8
BLOCKS_PER_PACKET = 6
WINDOW = 4                                    # packets in flight
TIMEOUT = 1.0                                 # seconds without an answer before sending everything again
QUIET = 0.1                                   # silence after an error, so the board drops the half packet it has
KEEPALIVE = 1.5

DRAW, INVERT, ALIVE, TUNE = 1, 2, 3, 4


def packet(kind, payload=b""):
    body = bytes([kind, len(payload)]) + payload
    return b"\xa5" + body + bytes([sum(body) & 0xFF])


def changed(before, after):
    """Blocks that differ. Without a known state, all of them."""
    return [n for n in range(BLOCKS) if before is None or before[n * BLOCK:(n + 1) * BLOCK] != after[n * BLOCK:(n + 1) * BLOCK]]


class Link:
    """`port` needs read(), which does not block, and write(). Call show() for each frame and poll() all the time."""

    def __init__(self, port, clock=time.monotonic):
        self.port, self.clock = port, clock
        self.buffer = b""
        self.ready = False
        self.frame = bytes(BLOCKS * BLOCK)
        self.resets = 0
        self._forget(bytearray(BLOCKS * BLOCK))

    def _forget(self, board):
        """`board` is what we believe the LCD shows. None means we do not know."""
        self.board, self.in_flight, self.last_block = board, 0, -1
        self.sent_at = self.clock()

    def show(self, frame):
        self.frame = bytes(frame)

    @property
    def idle(self):
        """The whole frame is out, so it is time for the next one."""
        return self.ready and self.board is not None and self.board == self.frame

    def poll(self):
        """Moves data both ways and returns what the person did, such as ("knob", 512) or ("press", 2)."""
        events = [event for event in map(self._line, self._lines()) if event]
        now = self.clock()
        if self.ready and self.in_flight and now - self.sent_at > TIMEOUT:
            self._recover(now)
        if self.ready and now >= getattr(self, "quiet_until", 0):
            self._send(now)
        return events

    def _lines(self):
        *lines, self.buffer = (self.buffer + self.port.read()).split(b"\n")
        self.buffer = self.buffer[-256:]
        return [line.decode("ascii", "replace").strip() for line in lines]

    def _line(self, line):
        if line.endswith("1BITOS"):           # the board says hello every time it starts, sometimes after line noise
            self.ready = True
            self._forget(bytearray(BLOCKS * BLOCK))
        elif line == "k":
            self.in_flight = max(0, self.in_flight - 1)
        elif line == "x":
            self._recover(self.clock())
        else:
            name, _, value = line.partition(" ")
            event = {"P": "knob", "B": "press", "H": "hold", "S": "release"}.get(name)
            if event and value.isdigit():
                return event, int(value)
        return None

    def _recover(self, now):
        self.resets += 1
        self._forget(None)
        self.quiet_until = now + QUIET

    def _send(self, now):
        while self.in_flight < WINDOW:
            # carry on after the last block sent, so a busy area never starves the rest of the screen
            pending = sorted(changed(self.board, self.frame), key=lambda n: (n - self.last_block - 1) % BLOCKS)[:BLOCKS_PER_PACKET]
            if pending:
                if self.board is None:
                    self.board = bytearray(byte ^ 0xFF for byte in self.frame)
                data = packet(DRAW, b"".join(bytes([n]) + self.frame[n * BLOCK:(n + 1) * BLOCK] for n in pending))
                for n in pending:
                    self.board[n * BLOCK:(n + 1) * BLOCK] = self.frame[n * BLOCK:(n + 1) * BLOCK]
                self.last_block = pending[-1]
            elif now - self.sent_at > KEEPALIVE:
                data = packet(ALIVE)
            else:
                return
            self.port.write(data)
            self.in_flight += 1
            self.sent_at = now


class SerialPort:
    """A thin layer over pyserial. Opening the port restarts the board, which then says hello."""

    def __init__(self, name=None):
        import serial
        from serial.tools import list_ports
        if name is None:
            found = [p.device for p in list_ports.comports() if (p.vid, p.pid) in ((0x1A86, 0x7523), (0x2341, 0x0043))]     # CH340 clones and the Uno R3
            if len(found) != 1:
                raise SystemExit("Board not found. Pass --port." if not found else "More than one board: pass --port with one of " + ", ".join(found))
            name = found[0]
        self.serial = serial.Serial(name, BAUD, timeout=0, exclusive=True)

    def read(self):
        return self.serial.read(512)

    def write(self, data):
        self.serial.write(data)
