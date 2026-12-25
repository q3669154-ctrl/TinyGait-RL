#pragma once
#include <stdint.h>

struct TouchSleep {
    enum State { WAIT_SLEEP, WAIT_RELEASE, ACTIVE };
    State state;
    bool raw=false, pressed=false, pending=false;
    uint32_t changed=0, down=0, up=0;
    explicit TouchSleep(bool woke=false) : state(woke ? WAIT_RELEASE : WAIT_SLEEP) {}
    bool tick(uint32_t now, bool high) {
        if (raw!=high) { raw=high; changed=now; }
        if (state!=ACTIVE) {
            if (high || now-changed<500) return false;
            if (state==WAIT_SLEEP) return true;
            state=ACTIVE;
            pressed=pending=false;
            return false;
        }
        if (pending && now-up>500) pending=false;
        if (pressed==high || now-changed<35) return false;
        pressed=high;
        if (pressed) {
            if (pending) state=WAIT_SLEEP;
            pending=false;
            down=now;
        } else {
            up=now;
            pending=now-down<=600;
        }
        return false;
    }
};
