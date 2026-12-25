#include "../../firmware/exp020_touch/gesture.h"
#include <assert.h>
#include <stdio.h>

int main() {
    using G=Gesture;
    G g;
    auto edge=[&](uint32_t t,bool level) {
        assert(g.update(t,level)==G::NONE);
        return g.update(t+35,level);
    };
    assert(edge(5,true)==G::NONE && g.update(800,true)==G::NONE);
    assert(edge(900,false)==G::NONE && g.update(1400,false)==G::READY);
    g.update(1410,true);
    g.update(1430,false);
    assert(!g.awake && !g.count);
    assert(edge(1500,true)==G::WAKE);
    assert(g.update(4500,true)==G::NONE && g.count==1);
    assert(edge(4600,false)==G::RELEASE);
    assert(edge(4700,true)==G::FIRST && g.awake);
    edge(4800,false);
    assert(edge(5301,true)==G::FIRST && g.awake);
    edge(5400,false);
    assert(edge(5900,true)==G::SLEEP && !g.awake);
    assert(g.update(8000,true)==G::NONE && !g.awake);
    edge(8100,false);
    assert(edge(8200,true)==G::WAKE);
    edge(8300,false);
    assert(edge(8400,true)==G::FIRST && g.awake);
    edge(9100,false);
    assert(edge(9200,true)==G::FIRST && g.awake);
    edge(9300,false);
    assert(edge(9500,true)==G::SLEEP && !g.awake);
    puts("EXP020 PASS");
}
