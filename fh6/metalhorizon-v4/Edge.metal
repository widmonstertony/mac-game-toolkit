#include <metal_stdlib>
using namespace metal;
// Input motion is current -> previous, in render pixels after scaling.
// None of the original frames or UI surfaces are ever written.
constant float sx [[function_constant(0)]];
constant float sy [[function_constant(1)]];
constant bool reverseZ [[function_constant(2)]];
constant int uiMode [[function_constant(3)]];
constant bool history [[function_constant(4)]];
constant bool audit [[function_constant(5)]];
inline float delta(float3 a, float3 b) {float3 d=abs(a-b);return max(d.r,max(d.g,d.b));}
kernel void repair(texture2d<float,access::read_write> mid [[texture(0)]],
                   texture2d<float> scene [[texture(1)]],
                   texture2d<float> depth [[texture(2)]],
                   texture2d<float> flow [[texture(3)]],
                   texture2d<float> prev [[texture(4)]],
                   texture2d<float> hud [[texture(5)]],
                   uint2 tid [[thread_position_in_grid]]) {
    uint2 sz=uint2(mid.get_width(),mid.get_height());
    // The chase camera is centered. Exclude speedometer and map.
    uint2 p=tid+uint2(sz.x/4,sz.y/2);
    if(any(p>=sz))return;
    float2 uv=(float2(p)+.5f)/float2(sz);
    constexpr sampler pt(coord::normalized,address::clamp_to_edge,filter::nearest);
    constexpr sampler lin(coord::normalized,address::clamp_to_edge,filter::linear);
    float2 grid=float2(flow.get_width(),flow.get_height());
    float2 scale=float2(sx,sy);
    float2 v=flow.sample(pt,uv,level(0)).xy*scale;
    float speed2=dot(v,v);
    // Compare four-pixel image patches before any lanes can diverge.
    // All mids are single-owner. No reading a neighbour after an in-place write.
    float4 measured=mid.read(p);
    float3 nearby=simd_shuffle_xor(measured.rgb,1);
    float3 across=simd_shuffle_xor(measured.rgb,2);
    float3 farPixel=simd_shuffle_xor(measured.rgb,3);
    float2 pixel=1.f/float2(sz);
    float2 mate=float2((tid.x&1u)?-1.f:1.f,0.f)*pixel;
    float2 next=float2((tid.x&2u)?-2.f:2.f,0.f)*pixel;
    if(uv.y>.665f && abs(uv.x-.5f)<.206f && v.y< -2.5f &&
       speed2>8.f && speed2<grid.y*grid.y*.095f){
        const float3 Y=float3(.2126f,.7152f,.0722f);
        float3 at=scene.read(p).rgb;
        float lp=dot(measured.rgb,Y),real=dot(at,Y);
        // Reject fixed overlays, including translucent UI on the composited input.
        bool text=(uiMode==1 && hud.read(p).a>.001f) ||
                  (uiMode==2 && delta(hud.read(p).rgb,at)>.002f);
        float2 halfStep=v*(.5f/grid);
        float2 samplePos=uv-halfStep;
        if(!text && lp+max(.004f,real*.055f)<real && all(samplePos>.002f) && all(samplePos<.998f)){
            float2 background=flow.sample(pt,samplePos,level(0)).xy*scale;
            float3 ground=scene.sample(lin,samplePos,level(0)).rgb;
            float gl=dot(ground,Y);
            if(dot(background-v,background-v)<.22f*speed2 && lp+max(.005f,.064f*gl)<gl){
                float hereZ=depth.sample(pt,uv,level(0)).r;
                float roadZ=depth.sample(pt,samplePos,level(0)).r;
                float signZ=reverseZ?1.f:-1.f;
                float closeness=reverseZ?hereZ:1.f-hereZ;
                float slope=(roadZ-hereZ)*signZ;
                bool cut=false;
                float3 obstacle=float3(0);
                float2 traced=uv;
                // Extrapolate the road's depth plane. Near the asphalt, the
                // diffuser may be farther from the camera than the road at uv.
                for(int i=1;i<=9 && !cut;i++){
                    float dist=.5f*float(i);
                    float2 hit=uv+halfStep*dist;
                    if(hit.y<.515f||abs(hit.x-.5f)>.235f)break;
                    float2 other=flow.sample(pt,hit,level(0)).xy*scale;
                    float2 dv=v-other;
                    if(dot(other,other)>.45f*speed2 || dot(dv,dv)<.35f*speed2)continue;
                    float hitZ=depth.sample(pt,hit,level(0)).r;
                    float residual=(hitZ-hereZ)*signZ+dist*max(0.f,slope);
                    if(residual>max(.000003f,.007f*closeness)){
                        obstacle=scene.sample(lin,hit,level(0)).rgb;
                        traced=hit;cut=true;
                    }
                }
                if(cut && closeness>0.f){
                    float3 g1=scene.sample(lin,samplePos+mate,level(0)).rgb;
                    float3 g2=scene.sample(lin,samplePos+next,level(0)).rgb;
                    float3 g3=scene.sample(lin,samplePos+mate+next,level(0)).rgb;
                    float dl=min(min(gl,dot(g1,Y)),min(dot(g2,Y),dot(g3,Y)));
                    // Local block matching estimates visible motion from image
                    // data. A good image match vetoes repair even if depth jumps.
                    float cost=1.f;
                    for(int j=0;j<4;j++){
                        float2 shift=uv-halfStep*(.375f*float(j));
                        float3 a=scene.sample(lin,shift,level(0)).rgb;
                        float3 b=scene.sample(lin,shift+mate,level(0)).rgb;
                        float3 c=scene.sample(lin,shift+next,level(0)).rgb;
                        float3 d=scene.sample(lin,shift+mate+next,level(0)).rgb;
                        float err=delta(measured.rgb,a)*.46f+delta(nearby,b)*.22f+
                                  delta(across,c)*.18f+delta(farPixel,d)*.14f;
                        cost=min(cost,err);
                    }
                    float3 shadow=scene.sample(lin,uv-halfStep*.5f,level(0)).rgb;
                    float limit=min(min(real,dl),dot(shadow,Y));
                    float threshold=max(.0048f,.058f*limit);
                    bool dark=lp+threshold<limit;
                    bool match=cost<max(.005f,.048f*limit);
                    // Strong real shadow gradients stay on the source side.
                    // Reject a switch of road material or an overlay at the donor.
                    
                    bool stable=delta(at,ground)<.042f+.36f*real && abs(slope)<.34f*closeness;
                    bool hot=(uiMode==2 && delta(hud.sample(lin,samplePos,level(0)).rgb,ground)>.003f)||
                             (uiMode==1 && hud.sample(lin,samplePos,level(0)).a>.001f);
                    float3 carInset=scene.sample(lin,traced+halfStep*.24f,level(0)).rgb;
                    float solid=min(dot(obstacle,Y),dot(carInset,Y));
                    if(dark && !match && stable && !hot && solid<limit-threshold){
                        measured.rgb=audit?float3(0,1,0):ground;
                        mid.write(measured,p);
                        return;
                    }
                }
            }
        }
    }
    // Only repair a moving background, never the slowly moving car itself.

    if(!(speed2>9.f && speed2<grid.y*grid.y*.095f))return;
    float2 step=v*(.5f/grid);
    float2 oldUV=uv+step;
    float2 nowUV=uv-step;
    if(any(oldUV<.002f)||any(oldUV>.998f))return;
    bool border=any(nowUV<.002f)||any(nowUV>.998f);
    if(border)nowUV=uv;
    float2 vOther=flow.sample(pt,oldUV,level(0)).xy*scale;
    float z=depth.sample(pt,uv,level(0)).r;
    float zo=depth.sample(pt,oldUV,level(0)).r;
    float dir=reverseZ?1.f:-1.f;
    float edge=(zo-z)*dir;
    float closeZ=reverseZ?z:1.f-z;
    if(!(closeZ>0 && closeZ<=1))return;
    float edgeMin=max(.00008f,.035f*closeZ);
    bool inner=dot(vOther,vOther)<speed2*.46f && dot(v-vOther,v-vOther)>.25f*speed2 && edge>edgeMin;
    // The exhaust can echo farther than half a frame. Check the actual
    // road before spending any extra samples on a search along its flow.
    if(!inner || (v.y < -6.f && uv.y>.68f)){
        if(v.y < -6.f && uv.y>.68f && abs(uv.x-.5f)<.217f){
            float4 original=mid.read(p);
            float3 local=scene.read(p).rgb;
            const float3 luma=float3(.2126f,.7152f,.0722f);
            float L=dot(local,luma),G=dot(original.rgb,luma);
            if(L>.025f && G<L-max(.011f,.08f*L) &&
               (uiMode!=1 || hud.read(p).a<=.001f) &&
               (uiMode!=2 || delta(hud.read(p).rgb,local)<=.002f)){
                // Check both near and far road predictions. Reject real road markings,
                // bright specular highlights, static shadows and changes of material.
                float2 q=uv-step;
                if(q.y>.998f)q=uv+step*.20f;
                float2 m2=flow.sample(pt,q,level(0)).xy*scale;
                float3 road=scene.sample(lin,q,level(0)).rgb;
                float3 halfRoad=scene.sample(lin,(uv+q)*.5f,level(0)).rgb;
                float refL=dot(road,luma),halfL=dot(halfRoad,luma);
                float dark=min(L,min(refL,halfL));
                float bright=max(L,max(refL,halfL));
                bool darkTrail=G<dark-max(.009f,.075f*dark);
                if(darkTrail && all(q>.001f) && all(q<.999f) &&
                   bright-dark<.020f+.24f*dark && dot(m2-v,m2-v)<speed2*.16f){
                    bool found=inner;
                    // A closer, slowly moving surface in front of this spot is
                    // necessary: do not clean unrelated asphalt shadows.
                    for(int k=3;k<=7 && !found;k++){
                        float2 hit=uv+step*(.5f*float(k));
                        if(hit.y<.47f || hit.x<.25f || hit.x>.75f)break;
                        float zhit=depth.sample(pt,hit,level(0)).r;float dz=(zhit-z)*dir;
                        if(dz>max(edgeMin,.072f*closeZ)){
                            float2 other=flow.sample(pt,hit,level(0)).xy*scale;
                            found=dot(other,other)<speed2*.34f && dot(v-other,v-other)>speed2*.34f;
                        }
                    }
                    if(found){
                        // Constrain the replacement to the road's current shadow envelope.
                        // No blend with the contaminated intermediate pixel.
                        float2 side=normalize(float2(-v.y,v.x))*3.f/float2(sz);
                        float3 left=scene.sample(lin,q-side,level(0)).rgb;
                        float3 right=scene.sample(lin,q+side,level(0)).rgb;
                        float lo=min(dot(left,luma),dot(right,luma));
                        if(lo>G+.006f && delta(road,local)<.04f+.35f*dark){
                            float3 clean=border?local:road;
                            original.rgb=audit?float3(0,1,0):clean;
                            mid.write(original,p);
                            return;
                        }
                    }
                }
            }
        }
        if(!inner)return;
    }
    // Invert half-time flow once, then reject donors that cross a silhouette.
    float2 vNow=flow.sample(pt,nowUV,level(0)).xy*scale;
    if(!(dot(vNow-v,vNow-v)<speed2*.09f))return;
    if(!border)nowUV=uv-vNow*(.5f/grid);
    if(any(nowUV<.002f)||any(nowUV>.998f))return;
    float zn=depth.sample(pt,nowUV,level(0)).r;
    float2 vf=flow.sample(pt,nowUV,level(0)).xy*scale;
    if(!(abs(zn-z)<edge*.65f && dot(vf-vNow,vf-vNow)<max(2.f,speed2*.015f)))return;
    float3 donor=scene.sample(lin,nowUV,level(0)).rgb;
    float3 current=scene.read(p).rgb;
    if(uiMode==1 && hud.read(p).a>.001f)return;
    if(uiMode==2 && delta(hud.read(p).rgb,current)>.002f)return;
    float4 outColor=mid.read(p);
    float3 old=history?prev.sample(lin,oldUV,level(0)).rgb:scene.sample(lin,oldUV,level(0)).rgb;
    float contrast=delta(donor,old);
    if(!(contrast>.035f))return;
    // A double image biases the intermediate color toward the occluder.
    float3 axis=old-donor;
    float t=dot(outColor.rgb-donor,axis)/max(dot(axis,axis),.00001f);
    float err=delta(outColor.rgb,donor+axis*clamp(t,0.f,1.f));
    if(!(t>.14f && t<1.25f && err<.04f+.33f*contrast))return;
    // Independently test the two real exposures. A road-colored candidate
    // must fit local background, and the previous silhouette must explain the error.
    float2 dx=normalize(float2(-v.y,v.x))*2.0f/float2(sz);
    float3 l=scene.sample(lin,nowUV-dx,level(0)).rgb;
    float3 r=scene.sample(lin,nowUV+dx,level(0)).rgb;
    if(min(delta(l,donor),delta(r,donor))>.15f*contrast+.026f)return;
    if(history){
        // Small color search orthogonal to motion compensates subpixel camera jitter.
        float3 track=prev.sample(lin,oldUV,level(0)).rgb;
        float best=delta(track,donor);
        best=min(best,delta(prev.sample(lin,oldUV-dx,level(0)).rgb,donor));
        best=min(best,delta(prev.sample(lin,oldUV+dx,level(0)).rgb,donor));
        if(best<.12f*contrast && delta(current,donor)>.012f)return;
        float3 fixedColor=prev.read(p).rgb;
        // Persistent high-contrast marks or baked-in UI never become donors.
        if(delta(current,fixedColor)<.004f && delta(current,donor)>.35f*contrast
              && delta(outColor.rgb,current)<.01f)return;
    }
    // Avoid flattening an achromatic dark road shadow when the material
    // of the corresponding foreground does not explain the darkness.
    float3 luma=float3(.2126f,.7152f,.0722f);
    float lum=dot(outColor.rgb,luma), roadLum=dot(donor,luma);
    if(roadLum>.02f && lum<roadLum*.91f && lum>roadLum*.12f &&
       delta(outColor.rgb,donor*(lum/roadLum))<.009f &&
       delta(old,donor*(dot(old,luma)/roadLum))>.045f)return;
    // Reject ambiguous blends rather than partially retaining a silhouette.
    if(err>.023f+.22f*contrast || t<.19f)return;
    outColor.rgb=donor;
    if(audit) outColor.rgb=float3(0,1,0);
    mid.write(outColor,p);
}
