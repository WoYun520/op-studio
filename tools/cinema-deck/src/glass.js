// Convex optical solid in local millimetres scaled to design pixels.
// Clip a ray against the slanted sides, two end faces and sixteen bevel planes.
const glassLib = `
uniform vec2 center, radii, shear;
uniform float tilt, height, bevel, reveal;
vec3 Nnear,Nfar;float nearT,farT;
void facet(vec3 p,vec3 d,vec3 n,float b){
 float den=dot(n,d),k=b-dot(n,p);
 if(abs(den)<.00001){if(k<0.)nearT=1e6;return;}
 float u=k/den;
 if(den<0.&&u>nearT){nearT=u;Nnear=n;}
 if(den>0.&&u<farT){farT=u;Nfar=n;}
}
void clipGlass(vec3 p,vec3 d){
 nearT=-1e5;farT=1e5;Nnear=vec3(0,0,1);Nfar=-Nnear;
 // q.xy is evaluated relative to the optical axis at half depth
 vec3 axis=vec3(.034,-.026,1.);
 facet(p,d,axis,height*.5);facet(p,d,-axis,height*.5);
 for(int i=0;i<4;i++){
  float a= (i==0||i==2)?1.:-1.;
  vec2 side=i<2?vec2(a,0):vec2(0,a);
  float r=dot(abs(side),radii);
  vec3 n=vec3(side,-dot(side,shear));
  facet(p,d,n,r);
  facet(p,d,n+axis*.94,r+height*.47-bevel);
  facet(p,d,n-axis*.86,r+height*.43-bevel*.51);
  vec2 diag=vec2(a,i<2?1.:-1.);
  facet(p,d,vec3(diag,-dot(diag,shear)),radii.x+radii.y-bevel*.48);
 }
 Nnear=normalize(Nnear);Nfar=normalize(Nfar);
}
vec3 sky(vec3 d,vec3 hit){
 vec2 z=hit.xy/max(30.,radii.y)+d.xy*2.7;
 float x=dot(z,vec2(.84,.28))+T*.17;
 float blinds=beam(x-.7,.11)+beam(x-.95,.04)+beam(x+1.54,.33);
 float dark=.64*beam(x-1.26,.14)+.57*beam(x+1.89,.032)+.43*beam(x+.25,.23);
 float w=clamp(.77+.21*d.y+.64*blinds-dark,.07,1.08);
 return vec3(w)*vec3(.97,.99,1.03);
}
vec3 optics(vec2 pos,vec3 background){
 float cs=cos(tilt),sn=sin(tilt);
 mat2 M=mat2(cs,sn,-sn,cs);
 vec2 local=transpose(M)*(pos-center);
 vec2 foot=local+shear*height*.50;
 float edge=box(foot,radii,bevel*.8);
 float sh=box(foot-transpose(M)*vec2(.65,.96)*height,radii,bevel*1.8);
 float ax=dot(local,vec2(.9,.18))/radii.x;
 float shadow=.094*beam(max(sh,0.),42.)+.11*beam(edge-5.,14.)+.06*beam(sh,19.);
 shadow*=.39+.61*smoothstep(-55.,34.,edge);
 vec3 c=background*(1.-shadow*vec3(1.,.88,.73));
 float f=box(foot-transpose(M)*vec2(.44,.68)*height,radii,bevel*2.5)+11.*sin(ax*5.+T*.6);
 float focus=beam(f+2.,4.)*.68+beam(f+8.,13.)*.35+beam(f-28.,2.)*.31;
 c=mix(c,vec3(1),focus*smoothstep(-14.,10.,edge)*(.53+.47*sin(local.y*.022+T)));
 if(max(abs(local.x)-radii.x,abs(local.y)-radii.y)>height*.89+80.)return c;
 vec3 p=vec3(local,height+160.),v=vec3(0,0,-1);
 clipGlass(p,v);
 float gap=farT-nearT;
 if(gap<=0.)return c;
 vec3 hit=p+v*nearT,n=Nnear;
 const float IOR=1.46;
 vec3 bounce=reflect(v,n),ray=refract(v,n,1./IOR);
 vec3 at=hit,outRay=vec3(0);
 float transit=0.,internal=0.;
 for(int j=0;j<3;j++){
  clipGlass(at,ray);
  transit+=farT;
  at+=ray*farT;
  outRay=refract(ray,-Nfar,IOR);
  if(dot(outRay,outRay)>.001)break;
  ray=reflect(ray,Nfar);internal+=1.;
 }
 float face=1.-smoothstep(.96,.999,abs(n.z));
 float back=1.-smoothstep(.91,.997,abs(Nfar.z));
 float side=max(face,back);
 vec2 plane=at.xy+outRay.xy*clamp((at.z+height*.52+10.)/max(.28,-outRay.z),0.,height*.53);
 vec2 dp=(plane-local);
 vec2 uvGlass=(center+M*plane)/screen;
 vec2 spread=clamp(M*dp*.009,vec2(-1.17),vec2(1.17))/screen;
 vec3 t=dispersion(tA,uvGlass,spread);
 if(reveal>.5)t=dispersion(tB,uvGlass,spread);
 if(outRay.z>-.001)t=mix(t,sky(outRay,at),.76);
 float reflectance=.035+.965*pow(max(0.,1.+dot(n,v)),5.);
 float line=dot(local,normalize(vec2(1.,.32)))/radii.x+.21*sin(T*.88);
 float band=.111*beam(line+.35,.15)+.067*beam(line+.52,.022)+.14*beam(line-.77,.052);
 float edgeLine=box(local-shear*hit.z,radii-vec2(bevel),bevel*.23);
 float dback=box(at.xy-shear*at.z,radii-vec2(bevel*.51),1.);
 float seam=beam(edgeLine,1.86)+beam(dback,1.3)+beam(gap,5.);
 vec3 env=sky(bounce,hit);
 vec3 density=exp(-transit*vec3(.00032,.00021,.000139));
 vec3 glass=mix(t*density,env,clamp(reflectance+.19*side+.18*internal,0.,.88));
 glass*=1.-(.09+.13*abs(n.x)+.16*beam(line-.37,.2))*side*(.88+.12*sin(line*31.));
 glass+=vec3(.92,.96,1.)*(band+side*(.08+.30*beam(line+.63,.23)+.34*beam(line-.65,.05)));
 glass=mix(glass,vec3(.285,.35,.41),clamp(.57*seam,0.,.94));
 glass+=.63*beam(edgeLine+2.4,1.3)+.54*beam(dback-2.,1.3)+.62*beam(gap-5.,3.);
 return mix(c,glass,smoothstep(0.,2.,gap));
}
`;
const crystal = program(glassLib + `void main(){frag=vec4(optics(uv*screen,color(tA,uv)),1.);}`);
function slab(dest, a, b, x, y, w, h, angle, depth, bevel, skew, t) {
  bind(dest);
  draw(
    crystal,
    {
      center: [x, y],
      radii: [w * 0.5, h * 0.5],
      tilt: angle,
      height: depth,
      bevel,
      shear: skew,
      T: t,
      reveal: b ? 1 : 0,
    },
    a,
    b || a,
  );
}
