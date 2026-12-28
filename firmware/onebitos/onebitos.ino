// Shows what the computer draws on a 128x64 LCD (ST7565 or ST7567) and reports the knob and the keys.
// Arduino Uno. The serial buffer has to be larger than the default:
//   arduino-cli compile -b arduino:avr:uno --build-property "build.extra_flags=-DSERIAL_RX_BUFFER_SIZE=256" firmware/onebitos
//
// The LCD runs at 3.3 V and the Uno at 5 V. There is no level shifter: a line is either pulled to ground or left to the
// internal pull-up, and never driven high. See docs/wiring.md before changing any pin.
//
// Protocol: docs/protocol.md

#if SERIAL_RX_BUFFER_SIZE < 256
#error "Build with -DSERIAL_RX_BUFFER_SIZE=256, see the top of this file"
#endif
#include <util/delay_basic.h>

// ---------- LCD lines ----------

const uint8_t SCL_BIT = 1 << 1, SDA_BIT = 1 << 2, A0_BIT = 1 << 4, RST_BIT = 1 << 5;   // port C: A1, A2, A4, A5
const uint8_t CS_BIT = 1 << 1;                                                           // port B: D9
const uint8_t BIAS = 0, GAIN = 5;

uint8_t screen[1024];
uint8_t contrast = 20;                  // 0 to 63
uint8_t rest = 0;                       // pause after each block, in tens of microseconds
uint8_t slack = 32;                     // how long to wait for a line to rise, in turns of 3 cycles

inline void high(uint8_t bit) { DDRC &= ~bit; PORTC |= bit; }
inline void low(uint8_t bit) { PORTC &= ~bit; DDRC |= bit; }
inline void settle() { _delay_loop_1(slack); }
inline void select() { PORTB &= ~CS_BIT; DDRB |= CS_BIT; settle(); }
inline void deselect() { DDRB &= ~CS_BIT; PORTB |= CS_BIT; settle(); settle(); }

// A line that rises only through the pull-up is slow, and how slow depends on the wires.
// The board times it and waits about 30% more, so short wires get a faster screen.
uint16_t riseTime(uint8_t bit) {
  uint16_t worst = 0;
  for (uint8_t i = 0; i < 8; i++) {
    low(bit);
    delayMicroseconds(10);
    noInterrupts();
    uint16_t start = TCNT1;
    high(bit);
    while (!(PINC & bit) && (uint16_t)(TCNT1 - start) < 400) {}
    uint16_t cycles = TCNT1 - start;
    interrupts();
    worst = max(worst, cycles);
  }
  return worst;
}

void calibrate() {
  TCCR1A = 0;
  TCCR1B = 1;
  deselect();
  uint16_t worst = max(riseTime(SCL_BIT), max(riseTime(SDA_BIT), riseTime(A0_BIT)));
  slack = constrain(worst * 13 / 30 + 1, 6, 60);
}

void shiftByte(uint8_t value) {
  bool isHigh = false;
  for (uint8_t bit = 0x80; bit; bit >>= 1) {
    low(SCL_BIT);
    if (value & bit) {
      if (!isHigh) { high(SDA_BIT); settle(); isHigh = true; }     // only a rising line needs the wait
    } else {
      low(SDA_BIT);
      isHigh = false;
    }
    high(SCL_BIT);
    settle();
  }
}

void command(uint8_t value) {
  low(A0_BIT);
  select();
  shiftByte(value);
  deselect();
}

void configureLcd() {
  command(0xA2 | BIAS); command(0xA0); command(0xC8);              // bias, column and row direction
  command(0xF8); command(0x00);                                    // booster 4x
  command(0x2F);                                                   // power circuits on
  command(0x20 | GAIN); command(0x81); command(contrast);
  command(0x40); command(0xA6); command(0xA4); command(0xAF);      // first line, normal, from memory, display on
}

void startLcd() {
  low(RST_BIT); delay(5); high(RST_BIT); delay(5);
  command(0xE2); delay(5);
  command(0xF8); command(0x00);
  command(0x2C); delay(50); command(0x2E); delay(50); command(0x2F); delay(50);       // power up in steps
  configureLcd();
}

// Lines left floating pick up noise and make the backlight flicker, so they rest at 0 V.
void quiet() { low(SCL_BIT); low(SDA_BIT); low(A0_BIT); select(); }
void pauseLcd() { deselect(); quiet(); for (uint8_t i = rest; i; i--) delayMicroseconds(10); }

// Neighbouring blocks need no new address: the LCD moves to the next column by itself.
void sendBlock(uint8_t index, bool continues = false) {
  if (!continues) {
    uint8_t column = (index & 15) * 8;
    deselect();
    command(0xB0 | (index >> 4)); command(0x10 | (column >> 4)); command(column & 15);
    high(A0_BIT);
    select();
  }
  for (uint8_t i = 0; i < 8; i++) shiftByte(screen[index * 8 + i]);
}

void sendAll() { for (uint8_t i = 0; i < 128; i++) { sendBlock(i); pauseLcd(); } }

// ---------- message shown without a computer ----------

const uint8_t FONT[59][5] PROGMEM = {
  {0,0,0,0,0},{0,0,0x5F,0,0},{0,7,0,7,0},{0x14,0x7F,0x14,0x7F,0x14},{0x24,0x2A,0x7F,0x2A,0x12},
  {0x23,0x13,0x08,0x64,0x62},{0x36,0x49,0x56,0x20,0x50},{0,8,7,3,0},{0,0x1C,0x22,0x41,0},{0,0x41,0x22,0x1C,0},
  {0x2A,0x1C,0x7F,0x1C,0x2A},{8,8,0x3E,8,8},{0,0x80,0x70,0x30,0},{8,8,8,8,8},{0,0,0x60,0x60,0},{0x20,0x10,8,4,2},
  {0x3E,0x51,0x49,0x45,0x3E},{0,0x42,0x7F,0x40,0},{0x72,0x49,0x49,0x49,0x46},{0x21,0x41,0x49,0x4D,0x33},
  {0x18,0x14,0x12,0x7F,0x10},{0x27,0x45,0x45,0x45,0x39},{0x3C,0x4A,0x49,0x49,0x31},{0x41,0x21,0x11,9,7},
  {0x36,0x49,0x49,0x49,0x36},{0x46,0x49,0x49,0x29,0x1E},{0,0,0x14,0,0},{0,0x40,0x34,0,0},{0,8,0x14,0x22,0x41},
  {0x14,0x14,0x14,0x14,0x14},{0,0x41,0x22,0x14,8},{2,1,0x59,9,6},{0x3E,0x41,0x5D,0x59,0x4E},
  {0x7C,0x12,0x11,0x12,0x7C},{0x7F,0x49,0x49,0x49,0x36},{0x3E,0x41,0x41,0x41,0x22},{0x7F,0x41,0x41,0x41,0x3E},
  {0x7F,0x49,0x49,0x49,0x41},{0x7F,9,9,9,1},{0x3E,0x41,0x41,0x51,0x73},{0x7F,8,8,8,0x7F},{0,0x41,0x7F,0x41,0},
  {0x20,0x40,0x41,0x3F,1},{0x7F,8,0x14,0x22,0x41},{0x7F,0x40,0x40,0x40,0x40},{0x7F,2,0x1C,2,0x7F},
  {0x7F,4,8,0x10,0x7F},{0x3E,0x41,0x41,0x41,0x3E},{0x7F,9,9,9,6},{0x3E,0x41,0x51,0x21,0x5E},{0x7F,9,0x19,0x29,0x46},
  {0x26,0x49,0x49,0x49,0x32},{3,1,0x7F,1,3},{0x3F,0x40,0x40,0x40,0x3F},{0x1F,0x20,0x40,0x20,0x1F},
  {0x3F,0x40,0x38,0x40,0x3F},{0x63,0x14,8,0x14,0x63},{3,4,0x78,4,3},{0x61,0x59,0x49,0x4D,0x43}};

void noSignal() {
  static const char message[] PROGMEM = "NO SIGNAL";
  memset(screen, 0, sizeof screen);
  uint8_t x = 37;
  for (const char *p = message; char c = pgm_read_byte(p); p++, x += 6)
    for (uint8_t i = 0; i < 5; i++) screen[3 * 128 + x + i] = pgm_read_byte(&FONT[c - 32][i]);
  sendAll();
}

// ---------- knob ----------

// The converter runs on its own. Each reading is the mean of one mains cycle (1/60 s), which cancels the hum the wire picks up.
const uint8_t SAMPLES = 160;
volatile uint32_t adcSum = 0;
volatile uint16_t adcSwing = 0;
volatile bool adcReady = false;

ISR(ADC_vect) {
  static uint32_t sum = 0;
  static uint16_t lowest = 1023, highest = 0;
  static uint8_t count = 0;
  uint16_t value = ADC;
  sum += value;
  if (value < lowest) lowest = value;
  if (value > highest) highest = value;
  if (++count == SAMPLES) {                                        // the division stays out of here: 40 us would cost a serial byte
    adcSum = sum; adcSwing = highest - lowest; adcReady = true;
    sum = 0; count = 0; lowest = 1023; highest = 0;
  }
}

void readKnob() {
  static int last = -100;
  static uint8_t bad = 0;
  if (!adcReady) return;
  noInterrupts();
  uint32_t sum = adcSum;
  uint16_t swing = adcSwing;
  adcReady = false;
  interrupts();
  if (swing > 220) { if (bad < 12) bad++; } else if (bad) bad--;   // a loose wire swings a lot
  int value = sum * 4 / SAMPLES;
  if (bad || abs(value - last) < 10) return;
  last = value;
  Serial.print(F("P "));
  Serial.println(constrain(map(value, 30, 4050, 0, 1000), 0, 1000));
}

// ---------- keys ----------

uint8_t keyDown() {
  if (!(PINB & 1 << 3)) return 1;                                  // D11
  if (!(PINB & 1 << 4)) return 2;                                  // D12
  if (!(PINC & 1 << 3)) return 3;                                  // A3
  if (!(PINB & 1 << 2)) return 4;                                  // D10
  return 0;
}

void readKeys() {
  static uint8_t seen = 0, key = 0;
  static unsigned long changed = 0, pressed = 0;
  static bool held = false;
  uint8_t now = keyDown();
  if (now != seen) { seen = now; changed = millis(); }
  else if (now != key && millis() - changed >= 12) {
    if (key) { Serial.print(F("S ")); Serial.println(key); }
    key = now; pressed = millis(); held = false;
    if (key) { Serial.print(F("B ")); Serial.println(key); }
  }
  if (key && !held && millis() - pressed >= 600) { held = true; Serial.print(F("H ")); Serial.println(key); }
}

// ---------- packets ----------

bool inverted = false, connected = false;
unsigned long lastPacket = 0;

void run(uint8_t type, uint8_t length, const uint8_t *data) {
  lastPacket = millis();
  if (!connected) { connected = true; memset(screen, 0, sizeof screen); sendAll(); }
  if (type == 1) {
    uint8_t before = 255;
    for (; length >= 9; length -= 9, data += 9) {
      uint8_t index = data[0];
      if (index > 127) continue;
      memcpy(screen + index * 8, data + 1, 8);
      sendBlock(index, !rest && before != 255 && index == before + 1 && (index & 15));
      before = index;
      if (rest) { pauseLcd(); }
    }
    pauseLcd();
  }
  if (type == 2 && length == 1) { inverted = data[0]; deselect(); command(inverted ? 0xA7 : 0xA6); quiet(); }
  if (type == 4 && length == 2) { rest = data[0]; contrast = data[1] & 63; deselect(); command(0x81); command(contrast); quiet(); }
}

void listen() {
  static uint8_t buffer[58], count = 0;                            // start, type, length, up to 54 of data, sum
  static unsigned long last = 0;
  if (count && millis() - last > 60) { count = 0; Serial.println('x'); }
  while (Serial.available()) {
    uint8_t byte = Serial.read();
    last = millis();
    if (!count && byte != 0xA5) continue;
    buffer[count++] = byte;
    if (count == 3 && byte > 54) { count = 0; Serial.println('x'); continue; }
    if (count < 4 || count < buffer[2] + 4) continue;
    uint8_t sum = 0;
    for (uint8_t i = 1; i < count - 1; i++) sum += buffer[i];
    count = 0;
    if (sum == byte) { run(buffer[1], buffer[2], buffer + 3); Serial.println('k'); } else Serial.println('x');
    return;                                                        // one packet per loop, so the knob and the keys stay alive under load
  }
}

// ---------- main ----------

void setup() {
  Serial.begin(500000);
  high(SCL_BIT | SDA_BIT | A0_BIT | RST_BIT);
  deselect();
  pinMode(A0, INPUT);
  pinMode(A3, INPUT_PULLUP); pinMode(10, INPUT_PULLUP); pinMode(11, INPUT_PULLUP); pinMode(12, INPUT_PULLUP);
  calibrate();
  startLcd();
  noSignal();
  ADMUX = 1 << REFS0;
  ADCSRB = 0;
  ADCSRA = 1 << ADEN | 1 << ADSC | 1 << ADATE | 1 << ADIE | 7;     // knob on A0, free running
  Serial.println(F("1BITOS"));
}

void loop() {
  static unsigned long repaired = 0, refreshed = 0;
  static uint8_t block = 0;
  listen();
  readKeys();
  readKnob();
  unsigned long now = millis();
  if (connected && now - lastPacket > 5000) { connected = false; inverted = false; deselect(); command(0xA6); noSignal(); }
  // A bad contact or a dip in power leaves garbage behind. One block at a time, the whole screen is redrawn every five seconds.
  if (now - repaired > 40) { repaired = now; sendBlock(block); pauseLcd(); block = (block + 1) & 127; }
  if (now - refreshed > 2000) { refreshed = now; calibrate(); configureLcd(); if (inverted) command(0xA7); quiet(); }
}
