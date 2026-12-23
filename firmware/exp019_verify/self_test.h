#pragma once
#include "offline_policy.h"

namespace verify19 {
struct Expected { int u, l, legal, action, nextU, nextL; };
struct Event { char op; uint32_t ms; double cm; uint32_t age; int mode, retries, action, u, l; };
#include "vectors.h"
static_assert(sizeof(poses) / sizeof(*poses) == 25, "pose count");
static_assert(sizeof(events) / sizeof(*events) == 216, "trace count");

// 0 表示通過，正數為姿態序號，負數為事件序號，兩者由 1 開始。
inline int run() {
    using namespace tinygait;
    int n = 0;
    for (const Expected& e : poses) {
        ++n;
        auto p = lookup(e.u, e.l);
        Move m = selectMove(e.u, e.l);
        if (!p || p->legal != e.legal || p->greedy != (1 << e.action) ||
            m.id != e.action || m.upper != e.nextU || m.lower != e.nextL) return n;
    }
    Guard g;
    int u = 1600, l = 1600;
    n = 0;
    for (const Event& e : events) {
        --n;
        int sent = -1;
        g.tick(e.ms);
        switch (e.op) {
            case 'B': g = Guard{}; u = l = 1600; break;
            case 'A': g.arm(e.ms); break;
            case 'E': g.echo(e.ms, e.cm); break;
            case 'X': g.stop(); break;
            case 'F': g.stop(false); break;
            case 'T': break;
            case 'D':
                if (g.sample(e.ms, e.cm, e.age)) {
                    Move m = selectMove(u, l);
                    sent = m.id;
                    u = m.upper;
                    l = m.lower;
                }
                break;
            default: return n;
        }
        if (sent != e.action || u != e.u || l != e.l ||
            g.mode != e.mode || g.retries != e.retries) return n;
    }
    return 0;
}
} // namespace verify19
