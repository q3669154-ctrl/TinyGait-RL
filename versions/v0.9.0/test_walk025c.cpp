#include <Arduino.h>
#define MOCK_PET
#define GPIO_NUM_4 4
#define INPUT_PULLDOWN 3
#define ESP_OK 0
#define ESP_SLEEP_WAKEUP_EXT0 2
bool finger=false, slept=false, wake=true, led=false;
bool restarted=false;
struct MockESP { void restart(){assert(!finger && !held);restarted=true;} } ESP;
#define ESP_RST_DEEPSLEEP 8
int esp_reset_reason(){return wake?8:3;}
int rtc_gpio_deinit(int){return 0;}
int rtc_gpio_pullup_dis(int){return 0;}
int rtc_gpio_pulldown_en(int){return 0;}
int esp_sleep_enable_ext0_wakeup(int pin,int level){assert(pin==4 && level==1);return 0;}
int esp_sleep_get_wakeup_cause(){return wake?2:0;}
void esp_deep_sleep_start(){assert(!finger && !led);slept=true;}
struct PetMonitor: Monitor { void flush(){} } monitor;
#define Serial monitor
#define pinMode(p,d) do { if((p)!=4 && (p)!=5) pinMode(p,d); } while(0)
#define digitalRead(p) ((p)==4 ? int(finger) : digitalRead(p))
#define digitalWrite(p,d) do { if((p)==5) led=(d); else digitalWrite(p,d); } while(0)
#include "exp025c_pet.ino"
void run(unsigned n){
    unsigned t=millis();
    while(millis()-t<n && !slept && !restarted) loop();
}
int main(int argc,char** argv){
    assert(argc==2);
    char c=argv[1][0];
    wake=c!='b';
    finger=true;
    if(c=='i') Wire.fail=9;
    setup();run(900);
    assert(!Wire.frames && !slept);
    if(c=='i'){assert(!offOK && phase==Halted);return 0;}
    finger=false;
    run(550);
    if(c=='b'){assert(slept && offOK);return 0;}
    assert(phase==Idle && led && pet.state==Pet::Greeting && offOK);
    auto tap=[](){finger=true;run(100);finger=false;run(100);};
    if(c=='g'||c=='e'){run(c=='g'?700:940);tap();run(800);assert(phase==Idle && !Wire.frames && !readings);return 0;}
    run(1000);
    assert(pet.state==Pet::Idle && !Wire.frames && !readings);
    if (LIFT_SIGN && (c=='L'||c=='F'||c=='W')){
        if(c=='W') clockMs=0xffffff00u,pet.since=clockMs;
        finger=true;run(1200);assert(!Wire.frames && !readings && petting);
        finger=false;run(5900);assert(phase==Idle && offOK && Wire.frames==51);
        if(c!='F'){run(31000);assert(slept);return 0;}
    }
    if(c=='Y'){
        assert(!sendFrame(1825,1600));
        waving=true;
        assert(!sendFrame(1850,1600) && !sendFrame(1800,1500));
        assert(!sendFrame(1825,1475) && !sendFrame(1825,1725));
        assert(!Wire.frames && offOK);return 0;
    }
    if(c=='T'||c=='U'||c=='V'||c=='X'){
        finger=true;run(1100);finger=false;
        for(int i=0;i<4000 && Wire.frames<14;i++)loop();
        assert(Wire.frames==14 && waving && phase==Run);
        if(c=='T')finger=true;
        if(c=='U')Wire.fail=13;
        if(c=='V')duration=1200;
        if(c=='X')duration=0;
        run(350);
        assert(Wire.frames==14 && !steps && offOK==(c!='U'));
        assert(phase==(c=='T'?Idle:Halted));return 0;
    }
    if(c=='P'){
        finger=true;run(650);finger=false;
        for(int i=1;i<=5;i++){run(100);assert(led==(i%2==0) && !Wire.frames);}
        run(200);assert(waving && led && !Wire.frames && !readings);
        run(5900);assert(phase==Idle && offOK && Wire.frames==51);return 0;
    }
    if(c=='A'||c=='D'||c=='E'||c=='G'||c=='H'||c=='I'||c=='J'||c=='K'||c=='N'||c=='O'){
        finger=true;run(1500);assert(petting && !Wire.frames && !readings);
        finger=false;run(900);assert(!Wire.frames && !readings && waving);
        if(c=='D') {tap();run(1200);assert(!Wire.frames && !waving && phase==Idle && offOK);return 0;}
        if(c=='E') duration=1200;
        if(c=='G') duration=0;
        run(500);
        if(c=='E'||c=='G'){assert(!Wire.frames && offOK && phase==Halted);return 0;}
        assert(Wire.frames==1 && Wire.firstPing==3);
        if(c=='H')finger=true;
        if(c=='I')held=true;
        if(c=='J')Wire.fail=9;
        if(c=='K')duration=1200;
        if(c=='N')duration=0;
        if(c=='O')clockMs+=200;
        if(c!='A'){
            run(400);
            assert(!steps && Wire.frames==1 && offOK==(c!='J'));
            assert(phase==(c=='H'?Idle:Halted));return 0;
        }
        const int targets[][2]={{1825,1600},{1825,1500},{1825,1700},{1825,1500},{1825,1700},{1825,1600},{1600,1600}};
        int u=1600,l=1600,leg=0,seen=0;
        while(waving && phase!=Halted && millis()-started<6000){
            if(Wire.frames!=seen){
                assert(Wire.frames==seen+1 && seen<51 && leg<7);
                assert(Wire.regs[8]+256*Wire.regs[9]==(3300-u)*25/122);
                assert(Wire.regs[12]+256*Wire.regs[13]==(3200-l)*25/122);
                if(u==targets[leg][0] && l==targets[leg][1]) ++leg;
                if(leg<7){
                    if(u!=targets[leg][0])u+=targets[leg][0]>u?25:-25;
                    else l+=targets[leg][1]>l?25:-25;
                }
                ++seen;
            }
            loop();
        }
        assert(leg==7 && seen==51 && !waving && offOK && !steps && phase==Idle);
        run(2000);assert(Wire.frames==51);return 0;
    }
    if(!LIFT_SIGN && (c=='L'||c=='F'||c=='W') || c=='C'){
        if(c=='W') clockMs=0xffffff00u,pet.since=clockMs;
        finger=true;run(650);
        assert(petting && flashing && led && offOK);
        uint32_t start=flashStart;
        for(int i=1;i<=5;i++){run(100);assert(led==(i%2==0));}
        if(c=='C'){run(31000);assert(phase==Halted && offOK && !Wire.frames && !slept);return 0;}
        finger=false;run(800);
        assert(!petting && !flashing && start==flashStart && phase==Idle && !readings && !Wire.frames);
        if(c!='F'){run(30000);assert(slept && offOK && !Wire.frames);return 0;}
    }
    if(c=='M'||c=='B'||c=='R'){
        finger=true;run(c=='M'?301:c=='B'?600:660);finger=false;run(100);
        if(c=='R')tap();
        run(1000);assert(phase==Idle && offOK && !readings && !Wire.frames);return 0;
    }
    if(c=='z'){run(31000);assert(slept && offOK && !Wire.frames && !readings);return 0;}
    if(c=='j'||c=='k'){
        tap();tap();if(c=='k')tap();run(800);
        assert(!Wire.frames && !readings && offOK && slept==(c=='j') && restarted==(c=='k'));return 0;
    }
    int beforeWalk=Wire.frames;
    if(c=='S'){finger=true;run(300);finger=false;run(100);} else tap();
    run(400);
    assert(phase==Idle && Wire.frames==beforeWalk);
    run(40);
    assert(phase==Countdown && led);
    if(c=='p') duration=1200;
    if(c=='d'||c=='a') duration=0;
    run(2850);
    assert(Wire.frames==beforeWalk);
    run(500);
    if(c=='a'){
        run(900);
        assert(phase==Halted && offOK && !slept);
        for(int i=0;i<3;i++){finger=true;run(100);finger=false;run(100);}
        run(600);
        assert(restarted && !Wire.frames && !slept);return 0;
    }
    if(c=='p'||c=='d'){
        run(900);
        assert(!Wire.frames && offOK && slept==(c=='p') && phase==Halted);return 0;
    }
    assert(phase==Run && Wire.firstPing==3);
    int n=Wire.frames;
    if(c=='q'){
        clockMs=lastPing+180;
        loop();
        assert(phase==Halted && offOK && Wire.frames==n);
        return 0;
    }
    if(c=='6'||c=='7'||c=='8'||c=='9'){
        auto ping=[](unsigned us){
            duration=us;
            int before=readings;
            uint32_t previous=lastPing;
            while(readings==before && phase==Run) loop();
            assert(readings==before+1 && lastPing-previous==150);
        };
        for(int i=1;i<=4;++i){
            ping(0);
            assert(phase==Run && misses==i && gate.mode==tinygait::Verify);
        }
        assert(Wire.frames==n);
        if(c=='6'){
            ping(0);
            assert(misses==5 && phase==Halted && offOK && Wire.frames==n);
        } else if(c=='7'){
            ping(4000);ping(4000);
            assert(Wire.frames==n && !misses);
            ping(4000);
            assert(phase==Run && gate.mode==tinygait::Moving);
        } else if(c=='8'){
            assert(!checkRange(millis(),25) && phase==Halted && offOK);
        } else {
            auto first=gate.start;
            for(int i=0;i<3;++i) ping(i%2 ? 5000 : 4000);
            assert(phase==Run && gate.start==first);
            while(millis()-first<999) loop();
            assert(phase==Run);
            loop();
            assert(millis()-first==1000 && phase==Halted && offOK && Wire.frames==n);
        }
        return 0;
    }
    if(c=='3'||c=='4'||c=='5'){
        for(int i=0;i<2;i++){finger=true;run(100);finger=false;run(100);}
        assert(phase==Halted && offOK && !restarted);
        finger=true;run(c=='5'?800:100);
        if(c=='4') Wire.fail=9;
        finger=false;run(800);
        assert(Wire.frames==n && restarted==(c=='3') && slept==(c=='5'));
        if(c=='4') assert(!offOK);
        return 0;
    }
    if(c=='t'||c=='f'){
        finger=true;run(100);finger=false;run(150);
        if(c=='f') Wire.fail=9;
        finger=true;run(700);
        assert(!slept && phase==Halted && Wire.frames==n);
        finger=false;
    }
    if(c=='h') finger=true;
    if(c=='x') held=true;
    if(c=='r') duration=1200;
    if(c=='m') duration=0;
    if(c=='s') {finger=true;run(100);finger=false;}
    run(210000);
    assert(phase==Halted && offOK==(c!='f'));
    assert(slept==(c=='t'||c=='r'));
    if(c=='n'||c=='s') assert(steps>100 && RUN_TIMEOUT_MS==208000 && millis()-started>=208000);
    if(c=='h'||c=='x'||c=='t'||c=='f') assert(Wire.frames==n);
}
