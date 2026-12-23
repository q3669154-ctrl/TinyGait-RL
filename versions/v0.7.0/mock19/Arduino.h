#pragma once
#include <stdint.h>
#include <stdio.h>
#include <assert.h>
constexpr int HIGH=1, LOW=0, OUTPUT=1, INPUT=0;
uint32_t clockMs = 0;
unsigned long duration = 6000;
unsigned millis() { return clockMs; }
void delay(unsigned n) { clockMs += n; }
void delayMicroseconds(unsigned) {}
void pinMode(int pin, int dir) { assert((pin==10 && dir==OUTPUT) || (pin==11 && dir==INPUT)); }
void digitalWrite(int pin, int) { assert(pin == 10); }
unsigned long pulseIn(int pin, int, int timeout) {
    assert(pin == 11 && timeout == 25000);
    return duration;
}
struct Monitor {
    int input = 0;
    void begin(int baud) { assert(baud==115200); }
    bool available() { return input != 0; }
    int read() { int c=input; input=0; return c; }
    void printf(const char*, ...) {}
} Serial;
