// EXP018 離線原型，無硬體輸出。時間單位為毫秒。
#pragma once
#include "../../experiments/v0.7.0/EXP017_policy_export/generated/policy.h"
namespace tinygait {
struct Move { int id, upper, lower; };

inline Move selectMove(int u, int l, int index = 0) {
    const Policy* p = lookup(u, l);
    Move reject = {-1, u, l};
    if (!p || !p->greedy || (p->greedy & ~p->legal)) return reject;
    for (int i = 0; i < 8; ++i) {
        if (!(p->greedy & (1 << i)) || index-- != 0) continue;
        const Action a = kActions[i];
        Move m = {i, u + (a.axis == 0 ? a.delta : 0), l + (a.axis == 1 ? a.delta : 0)};
        return a.axis <= 1 && lookup(m.upper, m.lower) ? m : reject;
    }
    return reject;
}

enum Mode { Disarmed, Ready, Moving, Verify, Locked, OffFault };
struct Guard {
    explicit Guard(int threshold = 45, uint32_t verifyMs = 500, int retryLimit = 3)
        : stopCm(threshold), verifyTimeout(verifyMs), maxRetries(retryLimit) {}
    int stopCm;
    uint32_t verifyTimeout;
    int maxRetries;
    Mode mode = Disarmed;
    double last = 0, low = 0, high = 0;
    uint32_t start = 0;
    int retries = 0, stable = 0;

    void arm(uint32_t now) {
        if (mode == Disarmed) { mode = Ready; start = now; }
    }
    void stop(bool confirmed = true) {
        if (mode != OffFault) mode = confirmed ? Locked : OffFault;
    }
    void tick(uint32_t now) {
        if ((mode == Verify && now - start >= verifyTimeout) ||
            ((mode == Moving || mode == Ready) && now - start >= 2000))
            stop();
    }
    // 每筆回波在彙整前先檢查，不發出動作。
    void echo(uint32_t now, double cm) {
        tick(now);
        if (cm > 0 && cm <= stopCm) stop();
    }
    // 只在動作完成且收到新讀值時允許下一步。
    bool sample(uint32_t now, double cm, uint32_t age = 0, double maxCm = 250) {
        echo(now, cm);
        if (mode != Ready && mode != Moving && mode != Verify) return false;
        bool valid = age < 200 && cm > stopCm && cm <= maxCm;
        bool closeToLast = last > 0 && cm >= last - 4 && cm <= last + 4;
        if (mode != Verify && (!valid || (last > 0 && !closeToLast))) {
            mode = Verify;
            start = now;
            retries = 0;
            stable = valid ? 1 : 0;
            low = high = cm;
            last = valid ? cm : 0;
            return false;
        }
        if (mode == Verify) {
            ++retries;
            if (!valid) stable = 0;
            else if (!stable || cm < high - 4 || cm > low + 4) {
                low = high = cm;
                stable = 1;
            } else {
                if (cm < low) low = cm;
                if (cm > high) high = cm;
                ++stable;
            }
            last = valid ? cm : 0;
            if (stable < 3) {
                if (maxRetries > 0 && retries >= maxRetries) stop();
                return false;
            }
        }
        last = cm;
        mode = Moving;
        start = now;
        return true;
    }
};
} // namespace tinygait
