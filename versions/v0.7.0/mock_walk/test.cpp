#include "exp019_walk.ino"
void runFor(unsigned ms){
    unsigned start=millis();
    while(millis()-start<ms) loop();
}
int main(int argc,char** argv){
    assert(argc==2);
    char c=argv[1][0];
    if(c=='i') Wire.fail=9;
    if(c=='h') held=true;
    setup();
    runFor(3000);
    assert(!Wire.frames);
    if(c=='i'){assert(phase==Halted && !offOK && Wire.regs[13]==16);return 0;}
    assert(phase==Idle && offOK);
    if(c=='h'){held=false;runFor(4000);assert(!Wire.frames && phase==Idle);return 0;}
    held=true;runFor(200);held=false;runFor(200);
    assert(phase==Idle);
    held=true;runFor(2400);held=false;loop();
    assert(phase==Countdown);
    if(c=='b') held=true;
    if(c=='p') duration=1457;
    runFor(3140);
    assert(!Wire.frames);
    if(c=='b' || c=='p') {assert(phase==Halted && offOK);return 0;}
    runFor(30);
    assert(Wire.firstPing==3 && phase==Run);
    int frames=Wire.frames;
    switch(c) {
        case 'x': Serial.input='x';break;
        case 'k': held=true;break;
        case 'm': duration=0;break;
        case 'c': duration=1457;break;
        case 't': clockMs+=201;break;
        case 'f': Wire.fail=9;held=true;break;
        case 'r': Wire.corrupt=true;break;
        case 'j':
            duration=5500;
            runFor(120);
            assert(gate.mode==tinygait::Verify && Wire.frames==frames);
            break;
        case 'z': assert(LIMIT==100 || LIMIT==0); break;
        case 'o': case 'w': case 'v': assert(LIMIT==0); break;
        case 'n': break;
        default: return 2;
    }
    int cycle[]={4,6,5,7};
    while(phase!=Halted && millis()<220000) {
        if(c=='z' && steps==80) held=true;
        if(c=='o' && steps>=105) duration=1457;
        if(c=='v' && steps>=105) duration=0;
        if((c=='j'||c=='n') && !LIMIT && steps==110) held=true;
        loop();
        if(action>=0 && (!LIMIT || steps<LIMIT)) assert(action==(steps==0 ? 3 : cycle[(steps-1)%4]));
    }
    assert(phase==Halted);
    if(c=='w') assert(steps>100 && millis()-started>=208000 && millis()-started<208100);
    else if(c=='o'||c=='v') assert(steps==105 && gate.mode==tinygait::Locked);
    else if(!LIMIT && (c=='j'||c=='n')) assert(steps==110);
    else if(c=='j'||c=='n') assert(steps==LIMIT && Wire.frames==5+8*(LIMIT-1) && upper==1600 && lower==1700);
    else if(c=='z') assert(steps==80);
    else assert(steps==0);
    if(c=='f') assert(!offOK && Wire.regs[13]==16);
    else assert(offOK && Wire.regs[9]==16 && Wire.regs[13]==16);
    frames=Wire.frames;
    held=true;runFor(2500);held=false;runFor(5000);
    assert(phase==Halted && Wire.frames==frames);
}
