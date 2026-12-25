#include <Arduino.h>
#include "gesture.h"

constexpr int TOUCH_PIN=4, LED_PIN=5;
Gesture gesture;
uint32_t lastStatus=0;

void setup() {
    pinMode(LED_PIN, OUTPUT);
    digitalWrite(LED_PIN, LOW);
    pinMode(TOUCH_PIN, INPUT_PULLDOWN);
    Serial.begin(115200);
    Serial.println("EXP020 LED ONLY / SIMULATED SLEEP");
}

void loop() {
    const uint32_t now=millis();
    const bool touched=digitalRead(TOUCH_PIN)==HIGH;
    const auto event=gesture.update(now,touched);
    if (event!=Gesture::NONE) {
        digitalWrite(LED_PIN,gesture.awake ? HIGH : LOW);
        const char* names[]={"NONE","READY","WAKE","FIRST","SLEEP_SIM","RELEASE"};
        Serial.printf("%lu %s count=%lu\n",(unsigned long)now,names[event],(unsigned long)gesture.count);
        if (event==Gesture::RELEASE)
            Serial.printf("held_ms=%lu\n",(unsigned long)(now-gesture.downAt));
    }
    if (now-lastStatus>=1000) {
        lastStatus=now;
        Serial.printf("raw=%d ready=%d awake=%d\n",touched,gesture.ready,gesture.awake);
    }
    delay(2);
}
