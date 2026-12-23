// 只編譯於電腦，不放進 Arduino 草稿。
#include "exp019_verify.ino"

void advance(int ms, int cmd = 0) {
    clockMs += ms;
    Serial.input = cmd;
    loop();
}

int main(int argc, char** argv) {
    assert(argc==2);
    const char test = argv[1][0];
    if (test=='u') Wire.fail = 9;
    if (test=='l') Wire.fail = 13;
    if (test=='r') Wire.fail = -1;
    setup();
    assert(result==0 && !scanning && Wire.writes[0]==1 && Wire.writes[1]==1);
    if (Wire.fail) {
        advance(0,'d');
        assert(!offOK && locked && !scanning && samples==0);
        return 0;
    }
    assert(offOK && !locked);
    advance(10,'?');
    assert(!scanning && samples==0);
    advance(0,'d');
    assert(scanning && samples==1);
    switch (test) {
        case 'n':
            for (int i=1; i<126; ++i) advance(80);
            assert(samples==126);
            break;
        case 'd':
            for (int i=1; i<75; ++i) advance(80);
            assert(scanning && samples==75);
            duration=1800;
            advance(80);
            assert(samples==76);
            break;
        case 'x': advance(1,'x'); break;
        case 'c': duration=900; advance(80); break;
        case 't': advance(2000); break;
        case 'f': Wire.fail=9; advance(0,'x'); assert(!offOK && Wire.writes[1]==3); break;
        case 'm':
            duration=0;
            for (int i=0;i<4;++i) advance(80);
            assert(samples==5);
            break;
        case 'j':
            duration=8000;
            advance(80);
            assert(guard.mode==tinygait::Verify);
            advance(80);
            advance(80);
            assert(guard.mode==tinygait::Moving);
            advance(0,'x');
            break;
        default: return 2;
    }
    assert(locked && !scanning && (offOK == (test!='f')));
    advance(0,'d');
    assert(locked && !scanning);
    return 0;
}
