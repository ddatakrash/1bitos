import argparse
import os
import time

from .apps import Checklist, Desk, Focus, Home, Pictures

FPS = 20


def build(folder):
    return Desk([Home(), Focus(), Checklist(os.path.join(folder, "tasks.txt")), Pictures(os.path.join(folder, "pictures"))])


def run(desk, port):
    from .link import Link, SerialPort
    link, due = Link(SerialPort(port)), 0.0
    print("Waiting for the board. Ctrl+C to stop.")
    while True:
        now = time.time()
        for event, value in link.poll():
            desk.handle(event, value, now)
            due = 0.0
        if link.idle and now >= due:          # never queue a frame: when the cable is busy, skip to the newest
            link.show(desk.draw(now))
            due = now + 1 / FPS
        time.sleep(0.002)


def main():
    parser = argparse.ArgumentParser(prog="onebitos", description="A 128x64 desk display drawn by the computer.")
    parser.add_argument("--port", help="serial port of the board (default: find it)")
    parser.add_argument("--folder", default=os.path.expanduser("~/1bitos"), help="where tasks.txt and pictures/ are (default: ~/1bitos)")
    parser.add_argument("--demo", metavar="FILE.gif", help="record a tour of the screens instead of using a board")
    options = parser.parse_args()
    if options.demo:
        from .simulator import record
        record(options.demo, options.folder)
        return
    try:
        run(build(options.folder), options.port)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
