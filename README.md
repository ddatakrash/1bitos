# 1bitOS

A small orange display for the desk, with a knob, four keys and a raccoon.

![A tour of the four screens](media/demo.gif)

The computer draws and the board shows. An Arduino Uno has 2 KB of memory and the picture alone takes half of it, so all it does is receive pixels and report the knob and the keys. Changing a screen means editing Python, not flashing the board.

| Screen | What it does | Knob | Keys |
| --- | --- | --- | --- |
| PIPO | The raccoon goes about his night | | Next scene, sleep |
| FOCUS | Countdown readable from across the room | Minutes | Go or stop, reset |
| LIST | Tasks from a plain text file | Choose | Done |
| PICS | A folder of images, dithered to one bit | Scroll | Next |

<img src="media/device.jpg" width="300" alt="The device, with an orange LCD in a green 3D printed frame">

*The device, running an earlier version of the screens.*

## Try it without the hardware

```sh
git clone https://github.com/ddatakrash/1bitos
cd 1bitos
pip install .
onebitos --folder example --demo tour.gif
```

## With the hardware

You need an Arduino Uno or a clone, a 128x64 LCD with an ST7565 or ST7567 controller, a potentiometer and four push buttons. Follow [the wiring](docs/wiring.md), then build and upload the firmware:

```sh
arduino-cli compile -b arduino:avr:uno --build-property "build.extra_flags=-DSERIAL_RX_BUFFER_SIZE=256" firmware/onebitos
arduino-cli upload -b arduino:avr:uno -p <port> firmware/onebitos
onebitos
```

Tasks live in `~/1bitos/tasks.txt`, one per line, and images in `~/1bitos/pictures`. Use `--folder` to keep them elsewhere.

## How it works

**Only changes travel.** The screen is split in 128 blocks of 8 bytes, and each frame sends the blocks that differ from what the board already has. Up to four packets go out before the first answer comes back, which is what fits in the serial buffer. If a packet is corrupted or lost, the board says so or stays quiet, and the computer sends the whole picture again. The details are in [the protocol](docs/protocol.md).

**No level shifter.** The LCD takes 3.3 V and the Uno gives 5 V. The firmware never drives a line high: it pulls it to ground or lets the pull-up raise it. That is slow, and how slow depends on the wires, so the board times its own lines at start and adjusts.

**A screen that heals.** One block is redrawn every 40 ms and the LCD is configured again every two seconds, so a loose contact leaves a glitch and not a dead display.

## Writing a screen

A screen is a class with a `draw` method. Add it to `build()` in `onebitos/__main__.py`.

```python
class Hello(App):
    name, keys = "HELLO", ("WAVE", "", "")

    def draw(self, screen, now):
        screen.text("HELLO", 30, 25, scale=3)
```

## Status

The tests cover the link, including corrupted packets, lost answers and restarts, and every screen. The firmware in this repository was reorganized for release. It has been run in an ATmega328P emulator, together with the Python side, and not yet on the device in the photo.

## License

[MIT](LICENSE)
