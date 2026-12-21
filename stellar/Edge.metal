#include <metal_stdlib>
using namespace metal;
constant float sx [[function_constant(0)]];
constant float sy [[function_constant(1)]];
constant bool reverseZ [[function_constant(2)]];
constant int uiMode [[function_constant(3)]];
constant bool history [[function_constant(4)]];
constant bool audit [[function_constant(5)]];
inline float diff(float3 x,float3 y){float3 q=abs(x-y);return max(q.x,max(q.y,q.z));}
kernel void repair(texture2d<float,access::read_write> dst [[texture(0)]],
 texture2d<float> src [[texture(1)]],texture2d<float> depth [[texture(2)]],
 texture2d<float> flow [[texture(3)]],texture2d<float> prev [[texture(4)]],
 texture2d<float> ui [[texture(5)]],uint2 t [[thread_position_in_grid]]){
 uint2 size(dst.get_width(),dst.get_height());
 uint2 p=t+uint2(size.x/4,size.y/5);
 if(any(p>=size))return;
 constexpr sampler pt(coord::normalized,address::clamp_to_edge,filter::nearest);
 constexpr sampler ls(coord::normalized,address::clamp_to_edge,filter::linear);
 float2 uv=(float2(p)+.5f)/float2(size);
 float2 scale(sx,sy),grid(flow.get_width(),flow.get_height());
 float2 v=flow.sample(pt,uv).xy*scale;
 float m=dot(v,v);
 if(!(m>6.f && m<grid.y*grid.y*.04f))return;
 float2 a=uv-.5f*v/grid,b=uv+.5f*v/grid;
 if(any(min(a,b)<.004f)||any(max(a,b)>.996f))return;
 float2 dv=flow.sample(pt,b).xy*scale-v;
 if(dot(dv,dv)<max(m*.24f,4.f))return;
 float d=depth.sample(pt,uv,level(0)).r;
 float zb=depth.sample(pt,b,level(0)).r; float dz=(zb-d)*(reverseZ?1.f:-1.f);
 if(dz<max(.00001f,.02f*(reverseZ?d:1.f-d)))return;
 float2 va=flow.sample(pt,a).xy*scale;
 float za=depth.sample(pt,a,level(0)).r; if(distance(va,v)>max(.9f,.06f*sqrt(m)) || abs(za-d)>.25f*dz)return;
 float3 ref=src.read(p).rgb,c=src.sample(ls,a).rgb;
 if(uiMode==1 && (ui.read(p).a>.001f||ui.sample(ls,a).a>.001f))return;
 if(uiMode==2 && (diff(ui.read(p).rgb,ref)>.002f||diff(ui.sample(ls,a).rgb,c)>.003f))return;
 float3 occ=history?prev.sample(ls,b).rgb:src.sample(ls,b).rgb;
 float3 axis=occ-c;
 float contrast=diff(occ,c);
 if(!(contrast>.055f && diff(c,ref)<.13f*contrast+.027f))return;
 float4 g=dst.read(p);
 float w=dot(g.rgb-c,axis)/max(dot(axis,axis),.0001f);
 if(!(w>.18f && w<.93f && diff(g.rgb,c+axis*w)<.02f+.09f*contrast))return;
 float2 side=normalize(float2(-v.y,v.x))*1.75f/float2(size);
 if(max(diff(c,src.sample(ls,a+side).rgb),diff(c,src.sample(ls,a-side).rgb))>.03f+.12f*contrast)return;
 g.rgb=audit?float3(0,1,0):c;
 dst.write(g,p);
}
