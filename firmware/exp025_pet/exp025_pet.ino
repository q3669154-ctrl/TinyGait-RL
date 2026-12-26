// EXP025：待機長摸後擺臂，待機單摸出發，雙擊休眠，三擊重新開機後休眠。
#define EXP019_ADAFRUIT 1
#include "sleep_control.h"
#include "pet_behavior.h"
#include "reset_taps.h"
#ifndef MOCK_PET
#include <esp_sleep.h>
#include <driver/rtc_io.h>
#endif
#include <string.h>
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
#define EXP019_STEPS 0
#endif
constexpr int SEGMENT = 25, LIMIT = EXP019_STEPS;
constexpr int MAX_RANGE_CM = 400;
static_assert(SEGMENT == 25 || SEGMENT == 15, "speed");
static_assert(LIMIT == 0 || LIMIT == 8 || LIMIT == 100, "steps");
// 0 只取消步數上限，保留原 100 步版本的總時間保護。
constexpr uint32_t RUN_TIMEOUT_MS = LIMIT == 0 ? 208000UL : 8000UL + LIMIT * 2000UL;
constexpr int REST = SEGMENT == 25 ? 350 + 100 : 250 + 50;
enum Phase { Rest, Idle, Countdown, Preflight, Run, Halted };
Phase phase = Halted;
constexpr int STOP_CM = 25;
constexpr uint32_t PING_MS=150, VERIFY_MS=1000;
constexpr int MISS_LIMIT=5;
// 複測由固定期限控制，避免舊版三筆上限提前結束。
tinygait::Guard gate(STOP_CM, VERIFY_MS, 0);
int misses = 0;

bool bus = false, offOK = false;
TouchSleep touch;
Pet pet;
// 上軸增加脈寬會上抬。0 只測燈號，反方向僅供模擬。
#ifndef LIFT_SIGN
#define LIFT_SIGN 1
#endif
#ifndef MOCK_PET
static_assert(LIFT_SIGN>=0,"negative direction is simulation only");
#endif
static_assert(LIFT_SIGN>=-1 && LIFT_SIGN<=1,"direction");
bool waving=false, waveEligible=false;
unsigned waveIndex=0;
bool eligibleTap=false, petting=false, flashing=false;
uint32_t flashStart=0;
constexpr uint32_t SHORT_MS=300, FLASH_MS=600;
ResetTaps resetTaps;
bool canReset=false, restarting=false;
constexpr int RED=5;
uint32_t quietSince=0;
bool requestSleep=false;
uint32_t started, lastPing, nextFrame, lastLoop;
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
    pet.update(millis(),Pet::Stop);
    requestSleep=false;
    restarting=false;
    offOK = disableBoth();
    bool dbl=!strcmp(reason,"DOUBLE");
    canReset=offOK && (dbl || !strcmp(reason,"NO_RANGE") || !strcmp(reason,"RANGE") ||
                      !strcmp(reason,"HOLD") || !strcmp(reason,"BUTTON") || !strcmp(reason,"TIMEOUT"));
    resetTaps.begin(millis(),dbl);
    gate.stop(offOK);
    bool normal=!strcmp(reason,"IDLE") || !strcmp(reason,"DOUBLE") || !strcmp(reason,"END") || !strcmp(reason,"NEAR");
    if (normal && offOK) {
        requestSleep=true;
        quietSince=millis();
        digitalWrite(RED,LOW);
    }
    Serial.printf("LOCK %s steps=%d OFF_READBACK=%d elapsed_ms=%lu\n",
                  reason,steps,int(offOK),(unsigned long)(millis()-started));
}
// 無回波與超量程另計。保留原複測起始時間，避免間歇失效無限延長等待。
bool checkRange(uint32_t now, double cm) {
    gate.echo(now, cm);
    if (gate.mode == tinygait::Locked || gate.mode == tinygait::OffFault) {
        haltWalk(cm>0 && cm<=STOP_CM ? "NEAR" : "RANGE");
        return false;
    }
    if (!(cm > 0 && cm <= MAX_RANGE_CM)) {
        if (++misses >= MISS_LIMIT) {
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
void finishWave() {
    if (!disableBoth()) { haltWalk("OFF_FAULT"); return; }
    offOK=true;
    waving=false;
    phase=Idle;
    pet.state=Pet::Idle;
    pet.since=millis();
    gate=tinygait::Guard(STOP_CM,VERIFY_MS,0);
    misses=stable=0;
    eligibleTap=petting=flashing=false;
    digitalWrite(RED,LOW);
    Serial.println("EXP025 WAVE OFF_READBACK=1");
}

// 下軸保持 HOME。上軸抬起後做兩次 1650～1800 μs 擺動，再回 HOME。
void waveFrame(uint32_t now) {
    static const int offsets[]={0,25,50,75,100,125,150,175,200,175,150,125,100,75,50,75,100,125,150,175,200,175,150,125,100,75,50,75,100,125,150,175,200,175,150,125,100,75,50,25,0};
    if (stoppedByUser()) { haltWalk("MANUAL"); return; }
    if (digitalRead(4)==HIGH) { finishWave(); return; }
    if (waveIndex>=sizeof(offsets)/sizeof(offsets[0])) { finishWave(); return; }
    int offset=offsets[waveIndex++];
    if (!LIFT_SIGN || !sendFrame(1600+offset*LIFT_SIGN,1600)) { haltWalk("I2C"); return; }
    nextFrame=millis()+((offset==0 || offset==200 || (offset==50 && (waveIndex==15 || waveIndex==27))) ? 200 : 50);
}
void setup() {
    Serial.begin(115200);
    Serial.println("EXP025 TRIPLE_RESET");
    pinMode(RED,OUTPUT);
    digitalWrite(RED,LOW);
    pinMode(KEY,INPUT_PULLUP);
    pinMode(TRIG,OUTPUT);
    digitalWrite(TRIG,LOW);
    pinMode(ECHO,INPUT);
    bus=Wire.begin(8,9);
    if (bus) Wire.setTimeOut(15);
    if (!bus || !initDriver()) { haltWalk("I2C_INIT"); return; }
    offOK=true;
    if (verify19::run()!=0) { haltWalk("SELF"); return; }
    if (rtc_gpio_deinit(GPIO_NUM_4)!=ESP_OK) { haltWalk("RTC"); return; }
    pinMode(4,INPUT_PULLDOWN);
    bool woke=esp_reset_reason()==ESP_RST_DEEPSLEEP &&
              esp_sleep_get_wakeup_cause()==ESP_SLEEP_WAKEUP_EXT0;
    touch=TouchSleep(woke);
    touch.changed=quietSince=lastLoop=millis();
    phase=woke ? Idle : Rest;
    requestSleep=!woke;
    digitalWrite(RED,LOW);
    Serial.println(woke ? "EXP025 EXT0" : "EXP025 BOOT");
#ifdef EXP019_ADAFRUIT
    Serial.println("DRIVER ADAFRUIT");
#endif
    Serial.printf("RANGE RETRY=%d PING_MS=%lu VERIFY_MS=%lu\n",MISS_LIMIT,
                  (unsigned long)PING_MS,(unsigned long)VERIFY_MS);
    Serial.println("RANGE PREFLIGHT=3");
    Serial.printf("RANGE STOP_CM=%d\n", STOP_CM);
    Serial.printf("RANGE MAX_CM=%d MODE=INDOOR\n", MAX_RANGE_CM);
    Serial.printf("EXP025 SELF=0 OFF_READBACK=1 segment=%d limit=%d\n",SEGMENT,LIMIT);
}
void loop() {
    delay(1);
    uint32_t now=millis();
    bool down=digitalRead(KEY)==LOW;
    int cmd=Serial.available() ? Serial.read() : -1;
    if (cmd=='x' && phase!=Halted) { haltWalk("MANUAL"); return; }
    if (cmd=='?') Serial.printf("B phase=%d steps=%d OFF_READBACK=%d\n",int(phase),steps,int(offOK));
    bool high=digitalRead(4)==HIGH;
    if (down && phase!=Halted) { haltWalk("BUTTON"); return; }
    if (phase==Halted && canReset) {
        if (down || cmd=='x') { haltWalk("MANUAL"); return; }
        if (!restarting && resetTaps.update(now,high)) {
            restarting=true;
            requestSleep=false;
            quietSince=now;
            Serial.println("EXP025 TRIPLE");
        }
        if (restarting) {
            if (high) quietSince=now;
            if (now-quietSince<500) return;
            if (!disableBoth()) { haltWalk("OFF_FAULT"); return; }
            Serial.println("EXP025 RESTART OFF_READBACK=1");
            Serial.flush();
            if (digitalRead(4)==LOW && !stoppedByUser()) ESP.restart();
            else haltWalk("CANCEL");
            return;
        }
    }
    if (requestSleep) {
        if (down || high) quietSince=now;
        if (now-quietSince<500) return;
        requestSleep=false;
        if (!disableBoth()) { haltWalk("OFF_FAULT"); return; }
        if (rtc_gpio_pullup_dis(GPIO_NUM_4)!=ESP_OK ||
            rtc_gpio_pulldown_en(GPIO_NUM_4)!=ESP_OK ||
            esp_sleep_enable_ext0_wakeup(GPIO_NUM_4,1)!=ESP_OK) {
            haltWalk("RTC"); return;
        }
        Serial.println("EXP025 SLEEP OFF_READBACK=1");
        Serial.flush();
        if (digitalRead(4)==LOW && !stoppedByUser()) esp_deep_sleep_start();
        else haltWalk("CANCEL");
        return;
    }
    if (phase==Halted) { digitalWrite(RED,(now/150)%2); return; }
    bool newTouch=high && !touch.raw;
    bool pendingBefore=touch.pending;
    touch.tick(now,high);
    if (touch.state==TouchSleep::WAIT_SLEEP) { haltWalk("DOUBLE"); return; }
    if (waving && (high || touch.pressed)) { finishWave(); return; }
    if (phase!=Idle && touch.pressed && now-touch.down>600) { haltWalk("HOLD"); return; }
    if (phase==Idle) {
        lastLoop=now;
        if (touch.state!=TouchSleep::ACTIVE) return;
        if (pet.state==Pet::Sleeping) {
            pet.update(now,Pet::Single);
            Serial.println("EXP025 GREETING");
        }
        // 只有慢閃開始後的新觸碰才可出發。等雙擊視窗結束才接受單摸。
        if (flashing && now-flashStart>=FLASH_MS) flashing=false;
        if (newTouch) waveEligible=eligibleTap=pet.state==Pet::Idle && !flashing && !touch.pressed;
        // 超過短摸時間就取消出發資格。放手時仍保留原雙擊辨識。
        if (touch.pressed && now-touch.down>SHORT_MS) eligibleTap=false;
        if (!touch.pressed && touch.pending && touch.up-touch.down>SHORT_MS) eligibleTap=false;
        if (!touch.pressed && petting && LIFT_SIGN && !high && !touch.pending) {
            petting=eligibleTap=false;
            waving=true;
            waveIndex=0;
            phase=Countdown;
            started=now;
            digitalWrite(RED,!flashing || (now-flashStart)%200<100);
            Serial.println("EXP025 WAVE WAIT 1000");
            return;
        }
        if (!touch.pressed) petting=false;
        if (pet.state==Pet::Idle && waveEligible && touch.pressed && high && !petting &&
            now-touch.down>600 && now-pet.since<30000) {
            petting=flashing=true;
            flashStart=now;
            pet.since=now;
            Serial.println("EXP025 PET");
        }
        bool single=eligibleTap && pendingBefore && !touch.pending && !high && !touch.pressed;
        bool greeting=pet.state==Pet::Greeting;
        auto request=pet.update(now,single ? Pet::Single : Pet::Tick);
        if (greeting && pet.state==Pet::Idle) Serial.println("EXP025 IDLE");
        if (request==Pet::OffSleep) { haltWalk("IDLE"); return; }
        if (request==Pet::Preflight) {
            phase=Countdown; started=now;
            Serial.println("COUNTDOWN 3000");
        }
        digitalWrite(RED,flashing ? (now-flashStart)%200<100 : (phase==Countdown || pet.led(now)));
        return;
    }
    if (now-lastLoop>180 || now-started>=RUN_TIMEOUT_MS) {
        haltWalk("TIMEOUT"); return;
    }
    lastLoop=now;
    if (waving && now-started>=6000) { haltWalk("TIMEOUT"); return; }
    if (phase==Countdown) {
        if (waving && flashing) {
            flashing=now-flashStart<FLASH_MS;
            digitalWrite(RED,!flashing || (now-flashStart)%200<100);
        }
        if (now-started<(waving ? 1000u : 3000u)) return;
        phase=Preflight; gate.arm(now); lastPing=now-PING_MS;
    }
    gate.tick(now);
    if (gate.mode==tinygait::Locked) { haltWalk("TIMEOUT"); return; }
    if (now-lastPing>=PING_MS) {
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
        if (waving && !permit) { haltWalk("RANGE"); return; }
        if (phase==Preflight) {
            if (misses) stable=0;
            else if (!stable || cm<hiCm-4 || cm>loCm+4) { stable=1; loCm=hiCm=cm; }
            else { ++stable; if(cm<loCm) loCm=cm; if(cm>hiCm) hiCm=cm; }
            if (!permit || stable<3) return;
            if (now-started>=RUN_TIMEOUT_MS) { haltWalk("TIMEOUT"); return; }
            if (!waving) pet.update(now,Pet::Passed);
            if (!waving && pet.state!=Pet::Walking) { haltWalk("STATE"); return; }
            phase=Run; nextFrame=now;
        }
    }
    if (phase!=Run || gate.mode!=tinygait::Moving || int32_t(now-nextFrame)<0) return;
    // 手碰到時停止送出新姿態，繼續測距。等待雙擊期間仍保持上一個姿態。
    if (touch.pending || touch.pressed || digitalRead(4)==HIGH) return;
    if (waving) { waveFrame(now); return; }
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
