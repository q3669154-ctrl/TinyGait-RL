// EXP019-A：馬達電源必須拔除。沒有啟用 PWM 或連線的程式碼。
#include <Arduino.h>
#include <Wire.h>
#include "self_test.h"

constexpr uint8_t PCA = 0x40, TRIG = 10, ECHO = 11;
constexpr uint8_t FULL_OFF = 0x10;
bool busReady = false, offOK = false, locked = false, scanning = false;
int result = -999;
uint32_t nextSample = 0;
constexpr int MAX_SAMPLES = 126; // 首筆在 0 ms，最後一筆約 10 秒
int samples = 0;
tinygait::Guard guard;

bool disableChannel(uint8_t channel) {
    // LEDn_OFF_H，僅寫入全關閉位元，再獨立讀回。
    const uint8_t reg = 0x09 + 4 * channel;
    Wire.beginTransmission(PCA);
    Wire.write(reg);
    Wire.write(FULL_OFF);
    if (Wire.endTransmission() != 0) return false;
    Wire.beginTransmission(PCA);
    Wire.write(reg);
    if (Wire.endTransmission(false) != 0) return false;
    if (Wire.requestFrom(PCA, size_t(1), true) != 1) return false;
    int value = Wire.read();
    return value == FULL_OFF;
}

bool disableBoth() {
    if (!busReady) return false;
    bool upper = disableChannel(0);
    bool lower = disableChannel(1);
    return upper && lower;
}

void haltTest(const char* reason) {
    scanning = false;
    locked = true;
    offOK = disableBoth();
    guard.stop(offOK);
    Serial.printf("LOCK %s OFF_READBACK=%d\n", reason, int(offOK));
}

void status19() {
    Serial.printf("EXP019-A DRY_ONLY SELF=%d OFF_READBACK=%d LOCK=%d SCAN=%d WINDOW_MS=10000\n",
                  result, int(offOK), int(locked), int(scanning));
}

void setup() {
    Serial.begin(115200);
    busReady = Wire.begin(8, 9);
    if (busReady) Wire.setTimeOut(30);
    offOK = disableBoth();
    pinMode(TRIG, OUTPUT);
    digitalWrite(TRIG, LOW);
    pinMode(ECHO, INPUT);
    result = verify19::run();
    locked = !offOK || result != 0;
    status19();
}

void loop() {
    uint32_t now = millis();
    if (scanning) {
        guard.tick(now);
        if (guard.mode == tinygait::Locked) haltTest("TIMEOUT");
    }
    if (Serial.available()) {
        int c = Serial.read();
        if (c == 'x') haltTest("MANUAL");
        if (c == '?') status19();
        if (c == 'd' && !locked && !scanning) {
            if (!disableBoth()) { haltTest("I2C"); return; }
            scanning = true;
            samples = 0;
            nextSample = now;
            guard.arm(now);
        }
    }
    if (!scanning || int32_t(now - nextSample) < 0) { delay(1); return; }
    nextSample = now + 80;
    digitalWrite(TRIG, HIGH);
    delayMicroseconds(10);
    digitalWrite(TRIG, LOW);
    unsigned long us = pulseIn(ECHO, HIGH, 25000);
    double cm = us * 0.0343 / 2;
    bool permit = guard.sample(millis(), cm);
    ++samples;
    Serial.printf("D %d us=%lu cm=%.3f mode=%d simulated_permit=%d\n",
                  samples, us, cm, int(guard.mode), int(permit));
    if (guard.mode == tinygait::Locked) haltTest("RANGE");
    else if (samples >= MAX_SAMPLES) haltTest("END");
}
