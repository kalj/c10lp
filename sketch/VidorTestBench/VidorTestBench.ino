// SPDX-License-Identifier: GPL-3.0-or-later
// USB-Blaster plus a tiny serial test bench for c10lp/hwtest.py --auto.
//
// The SAMD21 shares the MKR header pins with the FPGA.  This sketch only ever
// drives D1..D4, and only after the host has loaded a test bitstream (in which
// D1..D4 are FPGA inputs) and sent "A".  D5 is never driven: it is read only.
//
// Commands (one per line, 115200 baud, replies end with "\n"):
//   A        arm: D1..D4 become outputs (driven low/high by S)   -> "ok"
//   I        disarm: D1..D4 back to inputs                        -> "ok"
//   S dddd   set D1..D4, e.g. "S 1011" = D1=1 D2=0 D3=1 D4=1     -> "ok" | "err"
//   R        read D5 (and D1..D4 as seen on the pins)             -> "D5=1 D1..4=1011"
//   K 0|1    stop the FPGA's clock (low) | let it run at 48 MHz    -> "ok"
//   C n      n clock pulses by software (1 to 1000000); needs K 0 -> "ok"
//   T hex    test sequence, one digit per clock (bit 0 = D1 .. bit 3 = D4): set D1..D4, one pulse, read D5;
//            needs A and K 0; at most 480 digits                  -> D5 after each pulse, "0110..."
//   F ms     rising edges on D5 in ms milliseconds (1 to 2000), by a hardware counter -> "edges=12345 us=100002"
//   P        D5 read with a weak pull-up, then a weak pull-down: 11 or 00 = driven, 10 = nothing drives it -> "pull=10"
//   ?        identify                                             -> "vidor-testbench 2 clock=run|stop"
//
// The clock pin (PA27) can only get the SAMD21's main clock from its clock unit, so a slower clock is made by software.
// After power-up the clock runs at 48 MHz, as in version 1.  Stop it before loading a bitstream, and the design starts
// from its power-up state.
#include "Blaster.h"
#include "wiring_private.h"                                  // pinPeripheral

extern void enableFpgaClock();

static const int IN_PINS[4] = {1, 2, 3, 4};
static const int OUT_PIN = 5;
static bool armed = false;
static char line[512];
static bool running = true;
static const uint32_t CLK = 1ul << 27;                    // PA27, pin 30: the FPGA's clock input
static int len = 0;

static void disarm() {
  for (int i = 0; i < 4; i++) pinMode(IN_PINS[i], INPUT);
  armed = false;
}

static void clockRun(bool on) {
  if (on) {
    pinPeripheral(30, PIO_AC_CLK);                          // GCLK_IO0: the main clock, 48 MHz
  } else {
    PORT->Group[0].OUTCLR.reg = CLK;                        // the level first, then the pin to the port
    PORT->Group[0].DIRSET.reg = CLK;
    PORT->Group[0].PINCFG[27].bit.PMUXEN = 0;
  }
  running = on;
}

static inline void pulse() {                                // about 0.2 us high, longer low
  PORT->Group[0].OUTSET.reg = CLK;
  for (int i = 0; i < 4; i++) __NOP();
  PORT->Group[0].OUTSET.reg = CLK;
  for (int i = 0; i < 4; i++) __NOP();
  PORT->Group[0].OUTCLR.reg = CLK;
  for (int i = 0; i < 4; i++) __NOP();
  PORT->Group[0].OUTCLR.reg = CLK;
}

static void setPins(int v) {
  for (int i = 0; i < 4; i++) digitalWrite(IN_PINS[i], v >> i & 1 ? HIGH : LOW);
}

static int hexDigit(char ch) {
  return ch >= '0' && ch <= '9' ? ch - '0' : ch >= 'a' && ch <= 'f' ? ch - 'a' + 10 : ch >= 'A' && ch <= 'F' ? ch - 'A' + 10 : -1;
}

// Every wait has a limit: these units stand still when their clock does, and touching a register that is still busy stops the CPU for good.
static bool settled(bool (*busy)()) {
  for (uint32_t t = micros(); busy();) if (micros() - t > 50000) return false;
  return true;
}
static bool gclkOk() { return settled([]() -> bool { return GCLK->STATUS.bit.SYNCBUSY; }); }
static bool tcOk() { return settled([]() -> bool { return TC4->COUNT32.STATUS.bit.SYNCBUSY; }); }

static bool tcClock(uint32_t gen) {                         // the counter's clock: off, then from this generator
  GCLK->CLKCTRL.reg = GCLK_CLKCTRL_ID(GCM_TC4_TC5);
  if (!settled([]() -> bool { *(volatile uint8_t *)&GCLK->CLKCTRL.reg = GCM_TC4_TC5; return GCLK->CLKCTRL.bit.CLKEN; })) return false;
  GCLK->CLKCTRL.reg = GCLK_CLKCTRL_ID(GCM_TC4_TC5) | GCLK_CLKCTRL_GEN(gen) | GCLK_CLKCTRL_CLKEN;
  return gclkOk();
}

static bool tcCount(uint32_t &n) {
  TC4->COUNT32.READREQ.reg = TC_READREQ_RREQ | TC_READREQ_ADDR(0x10);
  if (!tcOk()) return false;
  n = TC4->COUNT32.COUNT.reg;
  return true;
}

// D5 (PB11) is GCLK_IO5: as an input it clocks generator 5, which clocks TC4 + TC5 as a 32-bit counter.  The counter is set up and put away on the
// main clock; it is on D5 only after D5 was seen to change, and only its count is read then.
static const char *countEdges(uint32_t ms, uint32_t &n, uint32_t &us) {
  int changes = 0, last = digitalRead(OUT_PIN);
  for (uint32_t t = micros(); micros() - t < 50000 && changes < 8;) {
    int v = digitalRead(OUT_PIN);
    changes += v != last;
    last = v;
  }
  if (changes < 8) return "none";                           // fewer than 4 pulses in 50 ms: below about 80 Hz, or none
  PM->APBCMASK.reg |= PM_APBCMASK_TC4 | PM_APBCMASK_TC5;
  if (!tcClock(0)) return "err1";
  TC4->COUNT32.CTRLA.reg = TC_CTRLA_SWRST;
  if (!tcOk()) return "err2";
  TC4->COUNT32.CTRLA.reg = TC_CTRLA_MODE_COUNT32 | TC_CTRLA_WAVEGEN_NFRQ;
  if (!tcOk()) return "err3";
  TC4->COUNT32.CTRLA.reg |= TC_CTRLA_ENABLE;
  if (!tcOk()) return "err4";
  pinPeripheral(OUT_PIN, PIO_AC_CLK);
  GCLK->GENDIV.reg = GCLK_GENDIV_ID(5);
  if (!gclkOk()) return "err5";
  GCLK->GENCTRL.reg = GCLK_GENCTRL_ID(5) | GCLK_GENCTRL_SRC_GCLKIN | GCLK_GENCTRL_GENEN;              // OE stays 0: the pin is an input
  if (!gclkOk()) return "err6";
  uint32_t a = 0, t0 = 0;
  bool ok = tcClock(5) && tcCount(a);
  if (ok) {
    t0 = micros();
    while (micros() - t0 < ms * 1000) {}
    ok = tcCount(n);
    us = micros() - t0;
    n -= a;
  }
  bool back = tcClock(0) && tcOk();                         // on the main clock every open request ends
  if (back) {
    TC4->COUNT32.CTRLA.reg = TC_CTRLA_SWRST;
    back = tcOk();
  }
  pinMode(OUT_PIN, INPUT);
  return !back ? "err7" : ok ? nullptr : "stopped";
}

static void handle(const char *c) {
  if (c[0] == '?') {
    Serial.print("vidor-testbench 2 clock=");
    Serial.println(running ? "run" : "stop");
  } else if (c[0] == 'I') {
    disarm();
    Serial.println("ok");
  } else if (c[0] == 'A') {
    // Set the level before switching to output so no unintended glitch is driven.
    for (int i = 0; i < 4; i++) {
      digitalWrite(IN_PINS[i], HIGH);
      pinMode(IN_PINS[i], OUTPUT);
    }
    armed = true;
    Serial.println("ok");
  } else if (c[0] == 'S' && armed && strlen(c) >= 6) {
    for (int i = 0; i < 4; i++) {
      char b = c[2 + i];
      if (b != '0' && b != '1') { Serial.println("err"); return; }
    }
    for (int i = 0; i < 4; i++) digitalWrite(IN_PINS[i], c[2 + i] == '1' ? HIGH : LOW);
    Serial.println("ok");
  } else if (c[0] == 'K' && strlen(c) == 3 && (c[2] == '0' || c[2] == '1')) {
    clockRun(c[2] == '1');
    Serial.println("ok");
  } else if (c[0] == 'C' && !running) {
    long n = atol(c + 1);
    if (n < 1 || n > 1000000) { Serial.println("err"); return; }
    while (n--) pulse();
    Serial.println("ok");
  } else if (c[0] == 'T' && !running && armed && strlen(c) > 2) {
    static char out[sizeof(line)];
    int n = 0;
    for (const char *p = c + 2; *p; p++) {                  // checked as a whole first: nothing is played of a faulty line
      if (hexDigit(*p) < 0 || ++n > 480) { Serial.println("err"); return; }
    }
    if (!n) { Serial.println("err"); return; }
    for (int i = 0; i < n; i++) {
      setPins(hexDigit(c[2 + i]));
      delayMicroseconds(2);
      pulse();
      delayMicroseconds(2);
      out[i] = digitalRead(OUT_PIN) ? '1' : '0';
    }
    out[n] = 0;
    Serial.println(out);
  } else if (c[0] == 'F') {
    long ms = atol(c + 1);
    if (ms < 1 || ms > 2000) { Serial.println("err"); return; }
    uint32_t n = 0, us = 0;
    const char *why = countEdges(ms, n, us);
    Serial.print("edges=");
    if (why) { Serial.println(why); return; }
    Serial.print(n); Serial.print(" us="); Serial.println(us);
  } else if (c[0] == 'P') {
    Serial.print("pull=");
    pinMode(OUT_PIN, INPUT_PULLUP); delay(2); Serial.print(digitalRead(OUT_PIN));
    pinMode(OUT_PIN, INPUT_PULLDOWN); delay(2); Serial.println(digitalRead(OUT_PIN));
    pinMode(OUT_PIN, INPUT);
  } else if (c[0] == 'R') {
    delayMicroseconds(200);
    Serial.print("D5=");
    Serial.print(digitalRead(OUT_PIN));
    Serial.print(" D1..4=");
    for (int i = 0; i < 4; i++) Serial.print(digitalRead(IN_PINS[i]));
    Serial.println();
  } else {
    Serial.println("err");
  }
}

void setup() {
  disarm();
  pinMode(OUT_PIN, INPUT);
  Serial.begin(115200);
  USBBlaster.begin(true);
  // Also start the 48 MHz clock feed for the FPGA, as in the library example.
  enableFpgaClock();
}

void loop() {
  USBBlaster.loop();
  while (Serial.available()) {
    char ch = Serial.read();
    if (ch == '\n' || ch == '\r') {
      if (len) {
        line[len] = 0;
        handle(line);
        len = 0;
      }
    } else if (len < (int)sizeof(line) - 1) {
      line[len++] = ch;
    }
  }
}
