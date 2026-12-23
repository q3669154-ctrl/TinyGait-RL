#include "exp019_walk.ino"
void ping(unsigned long us) {
    duration=us;
    int prev=readings;
    for(int n=0;n<100 && readings==prev && phase!=Halted;++n) loop();
    assert(readings==prev+1);
}
int main(int argc,char** argv){
    assert(argc==2);
    char c=argv[1][0];
    setup();
    phase=Preflight;
    started=lastLoop=millis();
    gate.arm(started);
    lastPing=started-80;
    if(c=='l'||c=='m'){
        for(int i=0;i<3;++i) ping(c=='l'?1458:2000);
        assert(phase==Run && Wire.frames==1);
        ping(1457);
        assert(phase==Halted && offOK && Wire.frames==1);
        return 0;
    }
    if(c=='h'||c=='i'){
        for(int i=0;i<3;++i) ping(c=='h'?16000:23323);
        assert(phase==Run && Wire.frames==1 && !misses);
        ping(1457);
        assert(phase==Halted && offOK);
        return 0;
    }
    if(c=='j'){
        assert(checkRange(millis(),400));
        assert(!checkRange(millis(),25) && phase==Halted && offOK);
        return 0;
    }
    if(c=='k'){
        for(int i=0;i<3;++i) ping(23324);
        assert(misses==3 && phase==Halted && !Wire.frames && offOK);
        return 0;
    }
    if(c=='a'||c=='b'){
        ping(0);
        if(c=='b') ping(0);
        assert(!Wire.frames && phase==Preflight);
        for(int i=0;i<2;++i) ping(4000);
        assert(!Wire.frames);
        ping(4000);
        assert(Wire.frames==1 && phase==Run && !misses);
    } else {
        for(int i=0;i<3;++i) ping(4000);
        assert(Wire.frames==1);
        ping(0);
        int frames=Wire.frames; const uint32_t firstMiss=millis();
        assert(misses==1 && gate.mode==tinygait::Verify);
        if(c=='c'){
            ping(1457);
            assert(phase==Halted && offOK);
        } else if(c=='d'){
            ping(24000);
            assert(misses==2 && phase==Run);
            ping(0);
            assert(misses==3 && phase==Halted && offOK);
        } else if(c=='e'){
            ping(0);ping(4000);ping(4000);
            assert(!misses && gate.mode==tinygait::Verify);
            ping(4000);
            assert(gate.mode==tinygait::Moving);
        } else if(c=='f'){
            ping(0);ping(4000);ping(0);
            assert(misses==1 && phase==Run);
            ping(4000);ping(0);ping(4000);
            assert(millis()-firstMiss<499); while(millis()-firstMiss<499) loop(); assert(phase==Run); loop(); assert(millis()-firstMiss==500);
            assert(phase==Halted && offOK);
        } else if(c=='g'){
            held=true; loop();
            assert(phase==Halted && offOK);
        } else return 2;
        assert(Wire.frames==frames);
    }
    return 0;
}
