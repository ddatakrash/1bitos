# Protocol

Serial, 500000 baud, 8N1.

## Computer to board

| Byte | Meaning |
| --- | --- |
| 0 | `0xA5` |
| 1 | Type |
| 2 | Length of the data, up to 54 |
| 3… | Data |
| last | Low byte of type + length + every data byte |

| Type | Data |
| --- | --- |
| 1, draw | One to six blocks of 9 bytes: index (0 to 127), then 8 columns |
| 2, invert | 0 or 1 |
| 3, alive | None. Sent when nothing changed for 1.5 s |
| 4, tune | Pause after each block in tens of microseconds, then contrast (0 to 63) |

Block `n` covers columns `(n % 16) * 8` to `(n % 16) * 8 + 7` of band `n / 16`. A band is 8 pixels high, one byte per column, bit 0 on top.

At most four packets may be waiting for an answer. Four full packets are 232 bytes and the buffer holds 256.

## Board to computer

One message per line.

| Line | Meaning |
| --- | --- |
| `1BITOS` | Started and waiting. The screen is taken as blank |
| `k` | Packet accepted |
| `x` | Packet rejected: wrong sum, wrong length, or 60 ms without the rest of it |
| `P 0` to `P 1000` | Knob position |
| `B 1` to `B 4` | Key pressed |
| `H 1` to `H 4` | Key held for 0.6 s |
| `S 1` to `S 4` | Key released |

After an `x`, or one second without an answer, the computer waits 0.1 s and sends the whole picture. After five seconds without packets, the board shows NO SIGNAL.
