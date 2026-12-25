#pragma once
#include <stdint.h>

struct Gesture {
    enum Event { NONE, READY, WAKE, FIRST, SLEEP, RELEASE };
    bool awake=false, ready=false, raw=false, pressed=false, pending=false, firstDown=false;
    uint32_t changed=0, downAt=0, upAt=0, count=0;

    Event update(uint32_t now, bool touch) {
        if (raw!=touch) { raw=touch; changed=now; }
        if (!ready) {
            if (raw || now-changed<500) return NONE;
            ready=true;
            return READY;
        }
        if (raw==pressed || now-changed<35) return NONE;
        pressed=raw;
        if (!pressed) {
            pending=firstDown && now-downAt<=600;
            firstDown=false;
            upAt=now;
            return RELEASE;
        }
        downAt=now;
        ++count;
        // 喚醒那次觸摸不列入雙擊，必須先放手。
        if (!awake) { awake=true; return WAKE; }
        if (pending && now-upAt<=500) {
            pending=false;
            awake=false;
            return SLEEP;
        }
        pending=false;
        firstDown=true;
        return FIRST;
    }
};
