#pragma once
// 只供電腦端模擬使用。實際 Arduino 草稿不含此檔案。
struct Adafruit_PWMServoDriver {
    Adafruit_PWMServoDriver(int addr, Bus&) { assert(addr==0x40); }
    bool begin() { return true; }
    void setPWMFreq(int hz) {
        assert(hz==50);
        Wire.regs[0]=32;
        Wire.regs[254]=121;
    }
    int setPWM(int ch,int on,int off) {
        assert((ch==0 || ch==1) && on==0);
        int reg=6+4*ch;
        if(Wire.fail==reg+3 || Wire.fail==reg) return 1;
        if(off!=4096) {
            assert(!held && off>=1400*25/122 && off<=1900*25/122);
            if(!Wire.frames) assert(off==(ch==0 ? 1700 : 1600)*25/122);
            if(ch==1) {
                if(!Wire.frames) Wire.firstPing=readings;
                ++Wire.frames;
            }
        }
        Wire.regs[reg]=Wire.regs[reg+1]=0;
        Wire.regs[reg+2]=off & 255;
        Wire.regs[reg+3]=off >> 8;
        return 0;
    }
};
