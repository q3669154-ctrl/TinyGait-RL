#pragma once
struct Bus {
    int reg = 0, bytes = 0, writes[2] = {}, fail = 0;
    bool begin(int sda, int scl) { assert(sda==8 && scl==9); return true; }
    void setTimeOut(int ms) { assert(ms==30); }
    void beginTransmission(int addr) { assert(addr==0x40); bytes=0; }
    void write(int v) {
        if (bytes++ == 0) { assert(v==9 || v==13); reg=v; }
        else { assert(bytes==2 && v==16); ++writes[reg==13]; }
    }
    int endTransmission(bool stop=true) {
        assert(bytes==(stop ? 2 : 1));
        return reg==fail;
    }
    int requestFrom(int addr, size_t n, bool stop) {
        assert(addr==0x40 && n==1 && stop);
        return 1;
    }
    int read() { return fail==-1 ? 0 : 16; }
} Wire;
