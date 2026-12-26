
#include "pet_behavior.h"
#include <assert.h>
int main(){
    using P=Pet;
    P p;
    assert(p.state==P::Sleeping && !p.led(0));
    const uint32_t bases[]={0u, 0xffffff00u}; for(uint32_t base : bases) {
        p=P();
        assert(p.update(base,P::Single)==P::None);
        assert(p.led(base) && !p.led(base+150) && p.led(base+300) && !p.led(base+450));
        p.update(base+900,P::Single);
        assert(p.state==P::Greeting);
        p.update(base+1000,P::Tick);
        assert(p.state==P::Idle && p.led(base+1000) && !p.led(base+1200));
        P idle=p;
        assert(idle.update(base+31000,P::Single)==P::OffSleep);
        p.update(base+1100,P::Passed);
        assert(p.state==P::Idle);
        assert(p.update(base+2000,P::Single)==P::Preflight && p.state==P::Checking);
        p.update(base+2500,P::Passed);
        assert(p.state==P::Walking);
        assert(p.update(base+210000,P::Tick)==P::OffLock);
        p.update(base+210001,P::Single);
        assert(p.state==P::Locked);
    }
    const P::State states[]={P::Sleeping,P::Greeting,P::Idle,P::Checking,P::Walking,P::Locked}; for(auto s : states){
        p.state=s;
        assert(p.update(1,P::Double)==P::OffSleep && p.state==P::Sleeping);
        p.state=s;
        assert(p.update(1,P::Triple)==P::OffReset && p.state==P::Sleeping);
        p.state=s;
        assert(p.update(1,P::Single,true)==P::OffLock && p.state==P::Locked);
    }
}
