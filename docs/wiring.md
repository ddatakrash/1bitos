# Wiring

The LCD module runs at **3.3 V**. Power it from the 3.3 V pin and never from 5 V. The firmware keeps its lines safe by never driving them high, so do not change them to normal outputs.

| LCD | Uno |
| --- | --- |
| VDD | 3.3V |
| GND | GND |
| SCL (clock) | A1 |
| SDA (data) | A2 |
| A0, also marked RS or DC | A4 |
| RST | A5 |
| CS | D9 |
| Backlight | See the datasheet of your module. Most need a resistor |

| Controls | Uno |
| --- | --- |
| Knob, middle pin | A0 |
| Knob, outer pins | 5V and GND |
| Key 1 | D11 to GND |
| Key 2 | D12 to GND |
| Key 3 | A3 to GND |
| Key 4 | D10 to GND |

The keys use the internal pull-ups, so they need no resistors.

If the picture is too dark or too light, change `contrast` in the firmware. If it looks washed out at every value, try another `GAIN` (0 to 7). If it is mirrored, swap `0xA0` for `0xA1` or `0xC8` for `0xC0` in `configureLcd`.
