#pragma once
#include <stdint.h>

// 只處理已辨識的手勢。整合時由外層負責測距、關閉 PWM、休眠與重啟。
struct Pet {
    enum State { Sleeping, Greeting, Idle, Checking, Walking, Locked };
    enum Event { Tick, Single, Double, Triple, Passed, Stop };
    enum Request { None, Preflight, OffSleep, OffReset, OffLock };
    State state = Sleeping;
    uint32_t since = 0;

    Request update(uint32_t now, Event e, bool fault=false) {
        if (fault || e==Stop) { state=Locked; return OffLock; }
        if (e==Triple) { state=Sleeping; return OffReset; }
        if (e==Double) { state=Sleeping; return OffSleep; }
        switch (state) {
        case Sleeping:
            if (e==Single) { state=Greeting; since=now; }
            break;
        case Greeting:
            if (now-since>=1000) { state=Idle; since=now; }
            break;
        case Idle:
            if (now-since>=30000) { state=Sleeping; return OffSleep; }
            if (e==Single) { state=Checking; since=now; return Preflight; }
            break;
        case Checking:
        case Walking:
            if (now-since>=208000) { state=Locked; return OffLock; }
            if (e==Passed) state=Walking;
            break;
        case Locked: break;
        }
        return None;
    }
    bool led(uint32_t now) const {
        uint32_t t=now-since;
        if (state==Greeting) return t<150 || (t>=300 && t<450);
        if (state==Idle) return t%2000<150;
        return state==Walking;
    }
};
