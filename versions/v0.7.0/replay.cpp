// 只讀取標準輸入。每個 sample 表示上一步已結束後取得的新回波。
#include <stdio.h>
#include "offline_policy.h"
using namespace tinygait;

int main() {
    Guard g;
    int u = 1600, l = 1600;
    char op;
    unsigned now, age;
    double cm;
    while (scanf(" %c %u %lf %u", &op, &now, &cm, &age) == 4) {
        if (op == 'P') {
            const Policy* p = lookup(now, int(cm));
            Move m = selectMove(now, int(cm), age);
            printf("%d %d %d %d %d\n", p ? p->legal : 0, p ? p->greedy : 0,
                   m.id, m.upper, m.lower);
            continue;
        }
        int sent = -1;
        g.tick(now);
        switch (op) {
        case 'B': g = Guard{}; u = l = 1600; break;
        case 'A': g.arm(now); break;
        case 'T': break;
        case 'E': g.echo(now, cm); break;
        case 'X': g.stop(); break;
        case 'F': g.stop(false); break;
        case 'D':
            if (g.sample(now, cm, age)) {
                Move m = selectMove(u, l);
                if (m.id < 0) g.stop();
                else { sent = m.id; u = m.upper; l = m.lower; }
            }
            break;
        default: return 2;
        }
        printf("%d %d %d %d %d %d\n", int(g.mode), g.retries,
               int(g.mode == Moving), sent, u, l);
    }
    return 0;
}
