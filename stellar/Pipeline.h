#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#import <MetalFX/MetalFX.h>
#include <cmath>
struct Spec {float x,y; bool rz; int ui; bool hist, audit;};
static id<MTLComputePipelineState> pipeline(id<MTLDevice>d, NSString *src,Spec s) {
    NSError* err=nil;
    id<MTLLibrary> lib=[d newLibraryWithSource:src options:nil error:&err];
    if(!lib){fprintf(stderr,"edge library: %s\n",err.localizedDescription.UTF8String);return nil;}
    MTLFunctionConstantValues* c=[MTLFunctionConstantValues new];
    [c setConstantValue:&s.x type:MTLDataTypeFloat atIndex:0];
    [c setConstantValue:&s.y type:MTLDataTypeFloat atIndex:1];
    [c setConstantValue:&s.rz type:MTLDataTypeBool atIndex:2];
    [c setConstantValue:&s.ui type:MTLDataTypeInt atIndex:3];
    [c setConstantValue:&s.hist type:MTLDataTypeBool atIndex:4];
    [c setConstantValue:&s.audit type:MTLDataTypeBool atIndex:5];
    id<MTLFunction> f=[lib newFunctionWithName:@"repair" constantValues:c error:&err];
    if(!f){fprintf(stderr,"edge function: %s\n",err.localizedDescription.UTF8String);return nil;}
    id<MTLComputePipelineState> p=[d newComputePipelineStateWithFunction:f error:&err];
    if(!p)fprintf(stderr,"edge pipeline: %s\n",err.localizedDescription.UTF8String);
    return p;
}
static MTLSize edgeGrid(id<MTLTexture>tex){return MTLSizeMake(tex.width/2,tex.height*3/5,1);}
static MTLSize group(){return MTLSizeMake(16,8,1);}
