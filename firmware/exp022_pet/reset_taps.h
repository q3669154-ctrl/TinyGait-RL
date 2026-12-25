#pragma once
#include <stdint.h>

// 雙擊已停止，繼續辨識第三下。異常鎖定後則從零開始計數。
struct ResetTaps {
    bool raw=false, pressed=false, armed=false;
    unsigned taps=0;
    uint32_t changed=0, down=0, up=0;
    void begin(uint32_t now, bool afterDouble) {
        raw=pressed=armed=afterDouble;
        taps=afterDouble ? 1 : 0;
        changed=down=up=now;
    }
    bool update(uint32_t now, bool high) {
        if (raw!=high) { raw=high; changed=now; }
        if (!armed) {
            if (!high && now-changed>=500) armed=true;
            return false;
        }
        if (!pressed && now-up>500) taps=0;
        if (pressed==raw || now-changed<35) return false;
        pressed=raw;
        if (pressed) { down=now; return false; }
        up=now;
        if (now-down>600) { taps=0; return false; }
        return ++taps==3;
    }
};
