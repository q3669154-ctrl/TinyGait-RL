#include <Arduino.h>
#include <esp_sleep.h>
#include <driver/rtc_io.h>
#include "sleep_control.h"

constexpr gpio_num_t SENSOR=GPIO_NUM_4;
constexpr int RED_LED=5;
RTC_DATA_ATTR unsigned wakes=0;
TouchSleep ctl;
bool fault=false;

void setup() {
    Serial.begin(115200);
    pinMode(RED_LED,OUTPUT);
    digitalWrite(RED_LED,LOW);
    bool woke=esp_sleep_get_wakeup_cause()==ESP_SLEEP_WAKEUP_EXT0;
    if (woke) ++wakes; else wakes=0;
    if (rtc_gpio_deinit(SENSOR)!=ESP_OK) {
        Serial.println("EXP021 ERROR GPIO"); fault=true; return;
    }
    pinMode(SENSOR,INPUT_PULLDOWN);
    ctl=TouchSleep(woke);
    ctl.changed=millis();
    digitalWrite(RED_LED,woke ? HIGH : LOW);
    Serial.printf("EXP021 %s wakes=%u\n",woke?"EXT0":"BOOT",wakes);
}

void loop() {
    if (fault) { delay(100); return; }
    auto prev=ctl.state;
    bool pressed=ctl.pressed;
    bool sleepNow=ctl.tick(millis(),digitalRead(SENSOR)==HIGH);
    if (prev!=ctl.state) {
        digitalWrite(RED_LED,ctl.state==TouchSleep::ACTIVE ? HIGH : LOW);
        Serial.println(ctl.state==TouchSleep::ACTIVE ? "EXP021 READY" : "EXP021 DOUBLE");
    } else if (!pressed && ctl.pressed) Serial.println("EXP021 FIRST");
    if (sleepNow) {
        if (rtc_gpio_pullup_dis(SENSOR)!=ESP_OK || rtc_gpio_pulldown_en(SENSOR)!=ESP_OK ||
            esp_sleep_enable_ext0_wakeup(SENSOR,1)!=ESP_OK) {
            Serial.println("EXP021 ERROR EXT0"); fault=true; return;
        }
        Serial.println("EXP021 SLEEP");
        Serial.flush();
        if (digitalRead(SENSOR)==LOW) esp_deep_sleep_start();
        ctl.changed=millis();
        Serial.println("EXP021 WAIT_RELEASE");
    }
    delay(2);
}
