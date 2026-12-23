#pragma once
struct Bus {
    int regs[256]={},pos=0,n=0,buf[10]={},frames=0,fail=-1;
    int firstPing=0;
    bool corrupt=false;
    bool begin(int a,int b){return a==8 && b==9;}
    void setTimeOut(int){}
    void beginTransmission(int addr){assert(addr==0x40);n=0;}
    void write(int x){assert(n<10);buf[n++]=x;}
    int endTransmission(bool=true){
        pos=buf[0];
        if(pos==fail) return 1;
        if(n==9) {
            assert(pos==6 && regs[0]==32 && regs[254]==121 && !held);
            int a=buf[3]+256*buf[4], b=buf[7]+256*buf[8];
            assert(a>=1500*25/122 && a<=1900*25/122);
            assert(b>=1400*25/122 && b<=1800*25/122);
            if(!frames) {
                firstPing=readings;
                assert(a==1700*25/122 && b==1600*25/122);
            }
            ++frames;
        }
        for(int i=1;i<n;++i) regs[pos++]=buf[i];
        return 0;
    }
    size_t requestFrom(int,size_t count,bool){return count;}
    int read(){int i=pos++; return regs[i] ^ (corrupt && i==8);}
} Wire;
