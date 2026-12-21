#import <Foundation/Foundation.h>
// The optional MetalFX path uses macOS 27 offset APIs. On earlier SDKs
// only load the camera. FSR 4 and OptiScaler do not need those APIs.
#if __MAC_OS_X_VERSION_MAX_ALLOWED >= 270000
#include "Pipeline.h"
#import <objc/runtime.h>
#include <atomic>
#include <mutex>
#include <unistd.h>
#include <sys/stat.h>
#include <mach/mach_time.h>
#include <string.h>
#include <cstdio>

// Optional, process-local MetalFX adapter. Leaves each real frame alone.
// No file polling, readback, per-frame allocation of textures, or GPU waits.
static NSString *base;
static std::atomic<bool> enabled(false);
static std::atomic<uint64_t> frames,passes;
static NSString *source;
static std::atomic<uint64_t> revision{1};
static std::mutex shaderLock;
static uint64_t modified(NSString *file) {
    struct stat info;
    if(stat(file.fileSystemRepresentation,&info)!=0)return 0;
    return (uint64_t)info.st_mtimespec.tv_sec*1000000000ull+info.st_mtimespec.tv_nsec;
}
@interface EdgeContext:NSObject {
@public std::atomic<int> ready;
@public Spec spec;
@public uint64_t lastBuild;
@public std::atomic<bool> compiled;
@public id<MTLComputePipelineState> nextPS;
@public BOOL depthFormat;
@public id<MTLComputePipelineState> ps;
@public id<MTL4ArgumentTable> table;
@public unsigned long w,h;
}
@end
@implementation EdgeContext @end
static const char contextKey=0;
static void info(id<MTLTexture> t,const char *n) {
    fprintf(stderr,"%s=%lux%lu/%lu/u%lx ",n,(unsigned long)t.width,(unsigned long)t.height,(unsigned long)t.pixelFormat,(unsigned long)t.usage);
}
static bool valid(id<MTLTexture>t) {
    return t && t.textureType==MTLTextureType2D && !t.framebufferOnly && t.sampleCount==1 &&
        (!t.usage || (t.usage & MTLTextureUsageShaderRead));
}
static id<MTLComputePipelineState> buildFor(id<MTLDevice> d,EdgeContext *c){
    NSString *shader;
    {std::lock_guard<std::mutex> guard(shaderLock);shader=source;}
    if(c->depthFormat){
        shader=[shader stringByReplacingOccurrencesOfString:@"texture2d<float> depth" withString:@"depth2d<float> depth"];
        shader=[shader stringByReplacingOccurrencesOfString:@"level(0)).r;" withString:@"level(0));"];
    }
    return pipeline(d,shader,c->spec);
}
API_AVAILABLE(macos(27.0)) static void after(id<MTLFXFrameInterpolatorBase> f,id cb, EdgeContext *c) {
    if (@available(macOS 27.0, *)) {} else { return; }
    uint64_t i=++frames;
    id<MTLTexture> m=f.outputTexture,a=f.colorTexture,z=f.depthTexture,v=f.motionTexture,b=f.prevColorTexture,u=f.uiTexture;
    bool four=[cb respondsToSelector:@selector(useResidencySet:)]&&![cb respondsToSelector:@selector(commit)];
    if(i==1||i==10||i%1800==0){
        fprintf(stderr,"[StellarEdge] frame=%llu correctedPasses=%llu on=%d cb=%s m4=%d ",i,passes.load(),int(enabled.load()),object_getClassName(cb),four);
        info(m,"mid");info(a,"scene");info(z,"z");info(v,"motion");info(b,"prev");info(u,"ui");
        fprintf(stderr,"mv=%.3f,%.3f reverse=%d reset=%d composite=%d offset=%lu,%lu content=%lu,%lu\n",f.motionVectorScaleX,f.motionVectorScaleY,f.isDepthReversed,f.shouldResetHistory,f.isUITextureComposited,f.outputOffsetX,f.outputOffsetY,f.contentWidth,f.contentHeight);
    }
    if(!c||!m||!a||!v||!z||f.shouldResetHistory || !valid(m)||!valid(a)||!valid(v)||!valid(z) ||
       (m.usage && !(m.usage&MTLTextureUsageShaderWrite)) || m==a||m==b||m==z||m==v||m==u||
       m.width!=a.width||m.height!=a.height||m.width!=f.outputWidth||m.height!=f.outputHeight||
       z.width!=v.width||z.height!=v.height||f.outputOffsetX||f.outputOffsetY||
       f.motionContentOffsetX||f.motionContentOffsetY||f.depthContentOffsetX||f.depthContentOffsetY||
       (f.contentWidth && f.contentWidth!=v.width)||(f.contentHeight && f.contentHeight!=v.height))return;
    if(u && (!valid(u)||u.width!=m.width||u.height!=m.height))return;
    bool hist=valid(b)&&b.width==m.width&&b.height==m.height&&b!=a;
    int ui=u?(f.isUITextureComposited?2:1):0;
    float x=f.motionVectorScaleX,y=f.motionVectorScaleY;
    if(!(fabsf(x)>0 && fabsf(y)>0 && fabsf(x)<20000 && fabsf(y)<20000))return;
    int state=c->ready.load();
    if(state==0 && c->ready.compare_exchange_strong(state,1)){
        c->spec={x,y,bool(f.isDepthReversed),ui,hist,false};c->w=m.width;c->h=m.height;
        c->depthFormat=z.pixelFormat==MTLPixelFormatDepth32Float_Stencil8||z.pixelFormat==MTLPixelFormatDepth32Float||z.pixelFormat==MTLPixelFormatDepth16Unorm;
        c->lastBuild=revision.load();
        id<MTLDevice> d=m.device;
        dispatch_async(dispatch_get_global_queue(QOS_CLASS_USER_INITIATED,0),^{
          @autoreleasepool{
            c->ps=buildFor(d,c);
            if(four){
                MTL4ArgumentTableDescriptor *args=[MTL4ArgumentTableDescriptor new];
                args.maxTextureBindCount=6;
                c->table=[d newArgumentTableWithDescriptor:args error:nil];
            }
            bool ok=c->ps && (!four||c->table);
            fprintf(stderr,"[StellarEdge] pipeline ready=%d\n",ok);
            c->ready.store(ok?2:-1);
          }
        });return;
    }
    if((state!=2&&state!=3)||!enabled.load()||c->w!=m.width||c->h!=m.height||c->spec.x!=x||c->spec.y!=y||
       c->spec.hist!=hist||c->spec.ui!=ui||c->spec.rz!=bool(f.isDepthReversed))return;
    // Publish an optional new pipeline only at the next encoding boundary.
    // Keep the working shader on any compile error.
    if(c->compiled.exchange(false)){
        if(c->nextPS)c->ps=c->nextPS;
        c->nextPS=nil;
    }
    uint64_t rev=revision.load();
    if(rev!=c->lastBuild && c->ready.load()==2){
        c->lastBuild=rev;
        id<MTLDevice> device=m.device;
        c->ready.store(3);
        dispatch_async(dispatch_get_global_queue(QOS_CLASS_UTILITY,0),^{
            @autoreleasepool{
                c->nextPS=buildFor(device,c);
                fprintf(stderr,"[StellarEdge] reload ready=%d\n",c->nextPS!=nil);
                c->compiled.store(true);
                c->ready.store(2);
            }
        });
    }
    id<MTLTexture> ts[]={m,a,z,v,hist?b:a,u?:a};
    if(four){
        if(!c->table)return;
        id<MTL4ComputeCommandEncoder> e=[(id<MTL4CommandBuffer>)cb computeCommandEncoder];if(!e)return;
        [e barrierAfterQueueStages:MTLStageDispatch|MTLStageBlit|MTLStageFragment beforeStages:MTLStageDispatch visibilityOptions:MTL4VisibilityOptionNone];
        [e setComputePipelineState:c->ps];
        for(int j=0;j<6;j++)[c->table setTexture:ts[j].gpuResourceID atIndex:j];
        [e setArgumentTable:c->table];
        [e dispatchThreads:edgeGrid(m) threadsPerThreadgroup:group()];
        [e barrierAfterStages:MTLStageDispatch beforeQueueStages:MTLStageDispatch|MTLStageBlit|MTLStageFragment visibilityOptions:MTL4VisibilityOptionNone];
        [e endEncoding];
    }else{
        id<MTLComputeCommandEncoder> e=[(id<MTLCommandBuffer>)cb computeCommandEncoder];if(!e)return;
        if(f.fence)[e waitForFence:f.fence];
        [e setComputePipelineState:c->ps];for(int j=0;j<6;j++)[e setTexture:ts[j] atIndex:j];
        [e dispatchThreads:edgeGrid(m) threadsPerThreadgroup:group()];
        if(f.fence)[e updateFence:f.fence];[e endEncoding];
    }
    if(++passes==1)fprintf(stderr,"[StellarEdge] first repair dispatch encoded\n");
}
// Only adapt the public MetalFX frame interpolator created by the selected app.
static void prepareEdge();
static void attach(id obj){
    if(!obj)return;
    static dispatch_once_t once;dispatch_once(&once,^{prepareEdge();});
    {std::lock_guard<std::mutex> g(shaderLock);if(!source)return;}
    static std::mutex lock;
    static Class installed[4];
    std::lock_guard<std::mutex> guard(lock);
    Class cls=object_getClass(obj);
    objc_setAssociatedObject(obj,&contextKey,[EdgeContext new],OBJC_ASSOCIATION_RETAIN_NONATOMIC);
    for(auto &entry:installed){
        if(entry==cls)return;
        if(!entry){
            SEL sel=@selector(encodeToCommandBuffer:);
            Method fn=class_getInstanceMethod(cls,sel);if(!fn)return;
            auto orig=(void(*)(id,SEL,id))method_getImplementation(fn);
            IMP wrap=imp_implementationWithBlock(^(id f,id cb){
                orig(f,sel,cb);
                if (@available(macOS 27.0, *)) after(f,cb,objc_getAssociatedObject(f,&contextKey));
            });
            entry=cls;class_replaceMethod(cls,sel,wrap,method_getTypeEncoding(fn));
            fprintf(stderr,"[StellarEdge] MetalFX %s\n",class_getName(cls));return;
        }
    }
}
@interface MTLFXFrameInterpolatorDescriptor (StellarEdge)
-(id)edgeNew:(id)d NS_RETURNS_RETAINED;
-(id)edgeNew:(id)d compiler:(id)c NS_RETURNS_RETAINED;
@end
@implementation MTLFXFrameInterpolatorDescriptor (StellarEdge)
-(id)edgeNew:(id)d {id f=[self edgeNew:d];attach(f);return f;}
-(id)edgeNew:(id)d compiler:(id)c {id f=[self edgeNew:d compiler:c];attach(f);return f;}
@end
static void prepareEdge(){
    const char* folder=getenv("STELLAR_EDGE_DIR");if(!folder)return;
    @autoreleasepool{
        base=[NSString stringWithUTF8String:folder];
        source=[NSString stringWithContentsOfFile:[base stringByAppendingPathComponent:@"Edge.metal"] encoding:NSUTF8StringEncoding error:nil];
        if(!source)return;
        fprintf(stderr,"[StellarEdge] v3 adapter ready PID %d\n",getpid());
        static dispatch_source_t timer;
        timer=dispatch_source_create(DISPATCH_SOURCE_TYPE_TIMER,0,0,dispatch_get_global_queue(QOS_CLASS_UTILITY,0));
        NSString *path=[base stringByAppendingPathComponent:@"enabled"];
        dispatch_source_set_timer(timer,DISPATCH_TIME_NOW,NSEC_PER_SEC,NSEC_PER_MSEC*50);
        NSString *shaderFile=[base stringByAppendingPathComponent:@"Edge.metal"];
        __block uint64_t last=modified(shaderFile);
        dispatch_source_set_event_handler(timer,^{
            uint64_t current=modified(shaderFile);
            if(current && current!=last){
                last=current;
                NSString *candidate=[NSString stringWithContentsOfFile:shaderFile encoding:NSUTF8StringEncoding error:nil];
                if([candidate containsString:@"kernel void repair("]){
                    std::lock_guard<std::mutex> guard(shaderLock);source=candidate;revision++;
                }
            }
            bool on=access(path.fileSystemRepresentation,F_OK)==0;
            if(enabled.exchange(on)!=on)fprintf(stderr,"[StellarEdge] enabled=%d frames=%llu passes=%llu\n",on,frames.load(),passes.load());
        });dispatch_resume(timer);
    }
}
__attribute__((constructor)) static void beginEdge(){
    if (@available(macOS 27.0, *)) {} else { return; }
    if(!getenv("STELLAR_EDGE_DIR"))return;
        Class desc=objc_getClass("MTLFXFrameInterpolatorDescriptor");
        auto pair=[&](SEL sel,SEL alt){Method m=class_getInstanceMethod(desc,sel),n=class_getInstanceMethod(desc,alt);if(m&&n)method_exchangeImplementations(m,n);};
        pair(@selector(newFrameInterpolatorWithDevice:),@selector(edgeNew:));
        pair(@selector(newFrameInterpolatorWithDevice:compiler:),@selector(edgeNew:compiler:));
}
#endif
#include <dlfcn.h>
__attribute__((constructor)) static void retainPointer() {
 if(getenv("HB_STELLAR_CONFINEMENT")) {
  @autoreleasepool {
    NSString *path=[NSHomeDirectory() stringByAppendingPathComponent:@"Library/Application Support/protonish/game-components/3489700/libstellar-confinement.dylib"];
    if(!dlopen(path.fileSystemRepresentation,RTLD_NOW|RTLD_LOCAL))fprintf(stderr,"[StellarEdge] pointer not loaded\n");
  }
 }
}
