#pragma once
#include <stdint.h>
#include <stdio.h>
#include <assert.h>
constexpr int HIGH=1, LOW=0, OUTPUT=1, INPUT=0, INPUT_PULLUP=2;
uint32_t clockMs=0;
unsigned long duration=4000;
bool held=false;
unsigned millis() { return clockMs; }
void delay(unsigned n) { clockMs+=n; }
void delayMicroseconds(unsigned) {}
void pinMode(int pin,int dir) { assert((pin==0 && dir==2)||(pin==10 && dir==1)||(pin==11 && dir==0)); }
int digitalRead(int pin) { if(pin==11) return LOW; assert(pin==0); return !held; }
void digitalWrite(int pin,int) { assert(pin==10); }
int readings=0;
unsigned long pulseIn(int pin,int,int timeout) {
    assert(pin==11 && timeout==25000);
    ++readings;
    clockMs+=duration ? duration/1000 : 25;
    return duration;
}
struct Monitor {
    int input=-1;
    void begin(int baud){assert(baud==115200);}
    bool available(){return input>=0;}
    int peek(){return input;}
    int read(){int c=input;input=-1;return c;}
    void printf(const char*,...) {}
    void println(const char*) {}
} Serial;
