// EXP019-B。預設慢速八步。板上 BOOT 鍵接 GPIO0、低電位有效。
#include <Arduino.h>
#include <Wire.h>
#include "self_test.h"
#ifdef EXP019_ADAFRUIT
#include <Adafruit_PWMServoDriver.h>
Adafruit_PWMServoDriver pwm(0x40, Wire);
bool driverReady = false;
#endif

constexpr uint8_t KEY = 0, TRIG = 10, ECHO = 11, PCA = 0x40;
#ifndef EXP019_STEPS
#define EXP019_STEPS 8
#endif
constexpr int SEGMENT = 25, LIMIT = EXP019_STEPS;
constexpr int MAX_RANGE_CM = 400;
static_assert(SEGMENT == 25 || SEGMENT == 15, "speed");
static_assert(LIMIT == 0 || LIMIT == 8 || LIMIT == 100, "steps");
// 0 只取消步數上限，保留原 100 步版本的總時間保護。
constexpr uint32_t RUN_TIMEOUT_MS = LIMIT == 0 ? 208000UL : 8000UL + LIMIT * 2000UL;
constexpr int REST = SEGMENT == 25 ? 350 + 100 : 250 + 50;
enum Phase { Idle, Countdown, Preflight, Run, Halted };
Phase phase = Halted;
constexpr int STOP_CM = 25;
tinygait::Guard gate(STOP_CM);
int misses = 0;

bool bus = false, offOK = false, released = false, pressing = false;
uint32_t pressedAt, started, lastPing, nextFrame, lastLoop, stableSince;
int upper = 1600, lower = 1600, targetU = 1600, targetL = 1600;
int steps = 0, stable = 0, action = -1;
bool settling = false;
double loCm = 0, hiCm = 0;

bool writeReg(uint8_t reg, uint8_t value) {
    Wire.beginTransmission(PCA);
    Wire.write(reg);
    Wire.write(value);
    return Wire.endTransmission() == 0;
}
int readReg(uint8_t reg) {
    Wire.beginTransmission(PCA);
    Wire.write(reg);
    if (Wire.endTransmission(false) || Wire.requestFrom(PCA, size_t(1), true) != 1) return -1;
    return Wire.read();
}
bool disableBoth() {
    if (!bus) return false;
#ifdef EXP019_ADAFRUIT
    if (driverReady) {
        bool upperOK = pwm.setPWM(0, 0, 4096) == 0;
        bool lowerOK = pwm.setPWM(1, 0, 4096) == 0;
        int a = readReg(9), b = readReg(13);
        return upperOK && lowerOK && a == 16 && b == 16;
    }
#endif
    bool u = writeReg(9, 16);
    bool l = writeReg(13, 16);
    int a = readReg(9), b = readReg(13);
    return u && l && a == 16 && b == 16;
}
bool initDriver() {
#ifdef EXP019_ADAFRUIT
    if (!disableBoth() || !pwm.begin()) return false;
    driverReady = true;
    pwm.setPWMFreq(50);
    Wire.setTimeOut(15);
    return readReg(0)==0x20 && readReg(0xfe)==121 && disableBoth();
#else
    // 先關兩軸，休眠時設定 25 MHz / (4096 * 122) 約 50 Hz。
    if (!disableBoth() || !writeReg(0,0x30) || readReg(0)!=0x30 ||
        !writeReg(0xfe,121) || !writeReg(0,0x20)) return false;
    delay(2);
    return readReg(0)==0x20 && readReg(0xfe)==121 && disableBoth();
#endif
}
void haltWalk(const char* reason) {
    phase = Halted;
    offOK = disableBoth();
    gate.stop(offOK);
    Serial.printf("LOCK %s steps=%d OFF_READBACK=%d elapsed_ms=%lu\n",
                  reason,steps,int(offOK),(unsigned long)(millis()-started));
}
// 無回波與超量程另計。保留原複測起始時間，避免間歇失效無限延長等待。
bool checkRange(uint32_t now, double cm) {
    gate.echo(now, cm);
    if (gate.mode == tinygait::Locked || gate.mode == tinygait::OffFault) {
        haltWalk("RANGE");
        return false;
    }
    if (!(cm > 0 && cm <= MAX_RANGE_CM)) {
        if (++misses >= 3) {
            haltWalk("NO_RANGE");
            return false;
        }
        if (gate.mode != tinygait::Verify) gate.start = now;
        gate.mode = tinygait::Verify;
        gate.stable = gate.retries = 0;
        gate.last = 0;
        return false;
    }
    misses = 0;
    bool permit = gate.sample(now, cm, 0, MAX_RANGE_CM);
    if (gate.mode == tinygait::Locked) haltWalk("RANGE");
    return permit;
}

bool sendFrame(int u, int l) {
    if (u<1400 || u>1800 || l<1400 || l>1800 ||
        readReg(0)!=0x20 || readReg(0xfe)!=121) return false;
    // 保留兩軸反向校正，使用已核對的預除值。
    const int a = (3300-u)*25/122, b = (3200-l)*25/122;
    const uint8_t values[] = {0,0,uint8_t(a),uint8_t(a>>8),0,0,uint8_t(b),uint8_t(b>>8)};
#ifdef EXP019_ADAFRUIT
    // writeMicroseconds 無錯誤回傳，改用相同計數值逐路寫入並檢查結果。
    if (!driverReady || pwm.setPWM(0, 0, a) != 0 || pwm.setPWM(1, 0, b) != 0) return false;
#else
    Wire.beginTransmission(PCA);
    Wire.write(6);
    for (uint8_t x : values) Wire.write(x);
    if (Wire.endTransmission()) return false;
#endif
    Wire.beginTransmission(PCA);
    Wire.write(6);
    if (Wire.endTransmission(false) || Wire.requestFrom(PCA,size_t(8),true)!=8) return false;
    for (uint8_t x : values) if (Wire.read()!=x) return false;
    offOK=false;
    return true;
}
bool stoppedByUser() {
    return digitalRead(KEY)==LOW || Serial.peek()=='x';
}
int toward(int current, int target) {
    return current==target ? current : current + (target>current ? 25 : -25);
}
void setup() {
    Serial.begin(115200);
    pinMode(KEY,INPUT_PULLUP);
    pinMode(TRIG,OUTPUT);
    digitalWrite(TRIG,LOW);
    pinMode(ECHO,INPUT);
    bus=Wire.begin(8,9);
    if (bus) Wire.setTimeOut(15);
    if (!bus || !initDriver()) { haltWalk("I2C_INIT"); return; }
    offOK=true;
    if (verify19::run()!=0) { haltWalk("SELF"); return; }
    lastLoop=stableSince=millis();
    phase=Idle;
#ifdef EXP019_ADAFRUIT
    Serial.println("DRIVER ADAFRUIT");
#endif
    Serial.println("RANGE RETRY=3");
    Serial.println("RANGE PREFLIGHT=3");
    Serial.printf("RANGE STOP_CM=%d\n", STOP_CM);
    Serial.printf("RANGE MAX_CM=%d MODE=INDOOR\n", MAX_RANGE_CM);
    Serial.printf("EXP019-B IDLE SELF=0 OFF_READBACK=1 segment=%d limit=%d\n",SEGMENT,LIMIT);
}
void loop() {
    delay(1);
    uint32_t now=millis();
    bool down=digitalRead(KEY)==LOW;
    int cmd=Serial.available() ? Serial.read() : -1;
    if (cmd=='x' && phase!=Halted) { haltWalk("MANUAL"); return; }
    if (cmd=='?') Serial.printf("B phase=%d steps=%d OFF_READBACK=%d\n",int(phase),steps,int(offOK));
    if (phase==Halted) return;
    if (phase==Idle) {
        if (!released) {
            if (down) stableSince=now;
            if (!down && now-stableSince>=500) released=true;
        } else if (down && !pressing) {
            pressing=true; pressedAt=now;
        } else if (!down && pressing) {
            pressing=false;
            if (now-pressedAt>=2000 && now-pressedAt<=5000) {
                phase=Countdown; started=now;
                Serial.println("COUNTDOWN 3000");
            }
        }
        lastLoop=now;
        return;
    }
    if (down) { haltWalk("BUTTON"); return; }
    if (now-lastLoop>180 || now-started>=RUN_TIMEOUT_MS) {
        haltWalk("TIMEOUT"); return;
    }
    lastLoop=now;
    if (phase==Countdown) {
        if (now-started<3000) return;
        phase=Preflight; gate.arm(now); lastPing=now-80;
    }
    gate.tick(now);
    if (gate.mode==tinygait::Locked) { haltWalk("TIMEOUT"); return; }
    if (now-lastPing>=80) {
        if (now-lastPing>180) { haltWalk("STALE"); return; }
        lastPing=now;
        digitalWrite(TRIG,LOW); delayMicroseconds(3);
        int echoBefore=digitalRead(ECHO);
        digitalWrite(TRIG,HIGH); delayMicroseconds(10); digitalWrite(TRIG,LOW);
        unsigned long us=pulseIn(ECHO,HIGH,25000);
        int echoAfter=digitalRead(ECHO);
        if (!us) Serial.printf("ECHO timeout before=%d after=%d\n",echoBefore,echoAfter);
        double cm=us*0.0343/2;
        now=millis();
        if (stoppedByUser()) { haltWalk("MANUAL"); return; }
        bool permit=checkRange(now,cm);
        Serial.printf("D %lu us=%lu cm=%.3f mode=%d misses=%d\n",(unsigned long)now,us,cm,int(gate.mode),misses);
        if (phase==Halted) return;
        if (phase==Preflight) {
            if (misses) stable=0;
            else if (!stable || cm<hiCm-4 || cm>loCm+4) { stable=1; loCm=hiCm=cm; }
            else { ++stable; if(cm<loCm) loCm=cm; if(cm>hiCm) hiCm=cm; }
            if (!permit || stable<3) return;
            phase=Run; nextFrame=now;
        }
    }
    if (phase!=Run || gate.mode!=tinygait::Moving || int32_t(now-nextFrame)<0) return;
    if (settling) {
        if (action>=0) {
            ++steps;
            Serial.printf("STEP %d action=%d pose=%d,%d\n",steps,action,upper,lower);
            if (LIMIT > 0 && steps>=LIMIT) { haltWalk("END"); return; }
        }
        auto move=tinygait::selectMove(upper,lower);
        if (move.id<0) { haltWalk("POSE"); return; }
        action=move.id; targetU=move.upper; targetL=move.lower;
        settling=false;
    }
    if (stoppedByUser()) { haltWalk("MANUAL"); return; }
    if (millis()-lastPing>=180) { haltWalk("STALE"); return; }
    upper=toward(upper,targetU); lower=toward(lower,targetL);
    if (!sendFrame(upper,lower)) { haltWalk("I2C"); return; }
    settling=upper==targetU && lower==targetL;
    nextFrame=millis()+SEGMENT+(settling ? REST : 0);
}
