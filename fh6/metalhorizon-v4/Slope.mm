#include "Pipeline.h"
#include <vector>
#include <algorithm>
#include <cstdio>
using namespace std;
int main(int argc,char**argv){@autoreleasepool{
    auto d=MTLCreateSystemDefaultDevice();if(!d){puts("no Metal device");return 1;}
    int w=3472,h=2266,n=w*h,r=w/2,l=h/2;
    NSString *source=[NSString stringWithContentsOfFile:@"Edge.metal" encoding:NSUTF8StringEncoding error:nil];
    bool game=argc>1;auto ps=pipeline(d,source,Spec{868,-566.5,true,game?2:1,!game,false});if(!ps)return 2;
    auto q=[d newCommandQueue];
    auto tex=[&](int W,int H,MTLPixelFormat f){
        auto desc=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:f width:W height:H mipmapped:NO];
        desc.storageMode=MTLStorageModeShared;desc.usage=MTLTextureUsageShaderRead|MTLTextureUsageShaderWrite;
        return [d newTextureWithDescriptor:desc];};
    id<MTLTexture> t[]={tex(w,h,MTLPixelFormatRGBA8Unorm),tex(w,h,MTLPixelFormatRGBA8Unorm),
       tex(r,l,MTLPixelFormatR32Float),tex(r,l,MTLPixelFormatRG32Float),tex(w,h,MTLPixelFormatRGBA8Unorm),
       tex(w,h,MTLPixelFormatRGBA8Unorm)};
    auto put=[&](int k,void *ptr,int b){auto a=t[k];[a replaceRegion:MTLRegionMake2D(0,0,a.width,a.height) mipmapLevel:0 withBytes:ptr bytesPerRow:a.width*b];};
    vector<unsigned> scene(n,0xff404040),base(n),hud(n),got(n);
    vector<float>z(r*l,.02f),v(r*l*2);
    int edge=1710;bool darkWake=argc>2;
    for(int y=0;y<h;y++)for(int x=0;x<w;x++){
        int p=y*w+x;int a=(y/2)*r+x/2;
        bool car=x>=1260&&x<2210&&y>=1310&&y<edge;
        z[a]=.0200f+float(y/2-edge/2)*.000015f; if(car){scene[p]=0xff090807;z[a]=.0204f;}
        else v[a*2+1]=40.f/566.5f;
        base[p]=scene[p];
        if(darkWake){
            if(y>=edge)scene[p]=base[p]=0xff2a2726;
            bool pipe=x>=1290&&x<2150&&(x%150<72)&&y>=edge+68&&y<edge+125;
            if(pipe)base[p]=0xff191618;
            // An actual shadow in the source must remain untouched.
            if(y>=edge+68&&y<edge+125&&x>=1160&&x<1280)scene[p]=base[p]=0xff0a0a0a;
        }else if(x>=1260&&x<2210&&y>=edge&&y<edge+40)base[p]=0xff303097;
        if(x>=1430&&x<1560&&y>=edge&&y<edge+(darkWake?125:40))hud[p]=base[p]=0xffffffff;
    }
    vector<unsigned> overlay=scene;for(int i=0;i<n;i++)if(hud[i])overlay[i]=hud[i];
    put(1,scene.data(),4);put(2,z.data(),4);put(3,v.data(),8);put(4,scene.data(),4);put(5,game?overlay.data():hud.data(),4);
    auto task=[&](int count){
        auto cb=[q commandBuffer];
        for(int k=0;k<count;k++){
          auto e=[cb computeCommandEncoder];[e setComputePipelineState:ps];
          for(int i=0;i<6;i++)[e setTexture:t[i] atIndex:i];
          [e dispatchThreads:edgeGrid(t[0]) threadsPerThreadgroup:group()];[e endEncoding];}
        [cb commit];[cb waitUntilCompleted];if(cb.error){NSLog(@"%@",cb.error);exit(3);}
        return (cb.GPUEndTime-cb.GPUStartTime)*1e3/count;
    };
    auto test=[&](bool moving){
        if(!moving){fill(v.begin(),v.end(),0);put(3,v.data(),8);}
        put(0,base.data(),4);task(1);
        [t[0] getBytes:got.data() bytesPerRow:w*4 fromRegion:MTLRegionMake2D(0,0,w,h) mipmapLevel:0];
        int good=0,bad=0,ui=0,count=0;
        for(int i=0;i<n;i++){
            if(base[i]!=scene[i]&&!hud[i]&&moving)count++;
            if(got[i]==base[i])continue;
            if(hud[i])ui++;
            if(moving && base[i]!=scene[i]&&!hud[i]&&got[i]==scene[i])good++;else bad++;
        }
        printf("moving=%d ghost-exact-match=%d/%d unexpected=%d UI-changed=%d\n",moving,good,count,bad,ui);
        return !bad && !ui && (!moving||good==count);
    };
    bool ok=test(true);
    vector<double> times;
    for(int i=0;i<21;i++){@autoreleasepool{put(0,base.data(),4);times.push_back(task(8));}}
    sort(times.begin(),times.end());printf("GPU %s %dx%d batch median=%.4f ms p95=%.4f ms\n",d.name.UTF8String,w,h,times[10],times[19]);
    ok=test(false)&&ok;
    return ok?0:4;
}}
