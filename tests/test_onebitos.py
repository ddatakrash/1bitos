import os

from onebitos import apps, link
from onebitos.screen import Screen


class Board:
    """Follows docs/protocol.md the way the firmware does, one packet per turn."""

    def __init__(self):
        self.lcd, self.inbox, self.out, self.most, self.corrupt = bytearray(1024), [], b"", 0, False

    def boot(self):
        self.lcd, self.inbox = bytearray(1024), []
        self.out += b"\x80junk1BITOS\r\n"

    def read(self):
        data, self.out = self.out, b""
        return data

    def write(self, data):
        if self.corrupt:
            data, self.corrupt = data[:-1] + bytes([data[-1] ^ 1]), False
        self.inbox.append(data)
        self.most = max(self.most, len(self.inbox))
        assert sum(map(len, self.inbox)) < 256, "the serial buffer of the board would overflow"

    def step(self):
        if not self.inbox:
            return
        data = self.inbox.pop(0)
        start, kind, length, payload, check = data[0], data[1], data[2], data[3:-1], data[-1]
        assert start == 0xA5 and length == len(payload) <= 54
        if check != (kind + length + sum(payload)) & 0xFF:
            self.inbox, self.out = [], self.out + b"x\r\n"
            return
        if kind == link.DRAW:
            for i in range(0, length, 9):
                self.lcd[payload[i] * 8:payload[i] * 8 + 8] = payload[i + 1:i + 9]
        self.out += b"k\r\n"


class Clock:
    now = 100.0

    def __call__(self):
        return self.now


def pair():
    board, clock = Board(), Clock()
    return board, clock, link.Link(board, clock)


def turns(board, clock, host, count=60):
    events = []
    for _ in range(count):
        clock.now += 0.005
        events += host.poll()
        board.step()
    return events


def picture():
    return bytes((n * 7 + 1) % 256 for n in range(1024))


def test_nothing_is_sent_before_the_board_says_hello():
    board, clock, host = pair()
    host.show(picture())
    turns(board, clock, host)
    assert board.most == 0


def test_frame_arrives_whole_with_four_packets_in_flight():
    board, clock, host = pair()
    board.boot()
    host.show(picture())
    turns(board, clock, host)
    assert bytes(board.lcd) == picture() and host.idle and board.most == 4


def test_only_changed_blocks_travel():
    before, after = bytes(1024), bytearray(1024)
    after[9] = after[1023] = 1
    assert link.changed(before, after) == [1, 127]
    assert len(link.changed(None, after)) == 128


def test_corrupted_packet_ends_in_a_right_picture():
    board, clock, host = pair()
    board.boot()
    host.show(picture())
    board.corrupt = True
    turns(board, clock, host, 120)
    assert bytes(board.lcd) == picture() and host.resets == 1


def test_lost_answer_is_sent_again():
    board, clock, host = pair()
    board.boot()
    host.show(picture())
    host.poll()
    board.inbox.clear()
    turns(board, clock, host, 300)
    assert bytes(board.lcd) == picture() and host.resets == 1


def test_board_that_restarts_gets_everything_again():
    board, clock, host = pair()
    board.boot()
    host.show(picture())
    turns(board, clock, host)
    board.boot()
    turns(board, clock, host)
    assert bytes(board.lcd) == picture()


def test_events_are_read_even_when_split():
    board, clock, host = pair()
    board.boot()
    host.poll()
    board.out = b"P 51"
    assert host.poll() == []
    board.out = b"2\r\nB 2\r\nZ ?\r\nH 2\r\n"
    assert host.poll() == [("knob", 512), ("press", 2), ("hold", 2)]


def test_pixels_land_on_the_lcd_layout_and_stay_inside():
    screen = Screen()
    screen.pixel(3, 10)
    assert screen.data[128 + 3] == 0b100
    for point in ((-1, 0), (128, 0), (0, 64), (0, -1)):
        screen.pixel(*point)
    assert sum(screen.data) == 0b100


def test_focus_pauses_ends_and_resets():
    focus = apps.Focus()
    focus.knob(0)
    focus.press(2, 0)
    assert focus.remaining(20) == 40
    focus.press(2, 20)
    assert focus.remaining(500) == 40
    focus.press(2, 500)
    assert focus.finished(540)
    focus.press(2, 541)
    assert focus.remaining(541) == 60 and focus.ends is None


def test_checklist_writes_the_file_back(tmp_path):
    path = tmp_path / "tasks.txt"
    path.write_text("one\nx two\n\nthree\n", encoding="utf-8")
    tasks = apps.Checklist(str(path))
    tasks.load()
    tasks.press(2, 0)
    tasks.knob(500)
    tasks.press(2, 0)
    assert path.read_text(encoding="utf-8") == "x one\ntwo\nthree\n"
    assert os.listdir(tmp_path) == ["tasks.txt"]


def test_every_screen_draws_with_and_without_files(tmp_path):
    from onebitos.__main__ import build
    for folder in (str(tmp_path), os.path.join(os.path.dirname(__file__), "..", "example")):
        desk = build(folder)
        for _ in desk.apps:
            for key in (2, 3, 4):
                if folder == str(tmp_path):
                    desk.handle("press", key, 1000.0)
                desk.handle("knob", 1000, 1000.0)
                frames = {desk.draw(1000.0 + t) for t in range(20)}
                assert all(len(frame) == 1024 and any(frame) for frame in frames)
            desk.handle("press", 1, 1000.0)
