#include "../../firmware/exp021_sleep/sleep_control.h"
#include <assert.h>
#include <stdio.h>

int main(){
    TouchSleep cold;
    assert(!cold.tick(499,false) && cold.tick(500,false));
    for (uint32_t start : (uint32_t[2]){0u,0xfffff900u}) {
        TouchSleep g(true);
        auto step=[&](unsigned t,bool hi){return g.tick(start+t,hi);};
        auto touch=[&](unsigned t,bool hi){
            assert(!step(t,hi));
            assert(!step(t+35,hi));
        };
        touch(0,true); touch(800,false);
        assert(!step(1299,false) && g.state==TouchSleep::WAIT_RELEASE);
        assert(!step(1300,false) && g.state==TouchSleep::ACTIVE);
        step(1310,true);step(1320,false);
        assert(!g.pending && !g.pressed);
        touch(1400,true);touch(1500,false);
        touch(2001,true);
        assert(g.state==TouchSleep::ACTIVE);
        touch(2800,false);
        assert(!g.pending);
        touch(2900,true);touch(3000,false);touch(3500,true);
        assert(g.state==TouchSleep::WAIT_SLEEP);
        assert(!step(6000,true));
        assert(!step(6100,false) && !step(6599,false) && step(6600,false));
    }
    puts("EXP021 PASS");
}
