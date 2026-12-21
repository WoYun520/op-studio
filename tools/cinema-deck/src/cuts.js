const transitions = {
  'porcelain-louvre': program(`
 void main(){
  vec2 p=uv*screen;
  float i=floor(p.x/192.),x=mod(p.x,192.)-96.;
  float q=smoothstep(0.,1.,P*1.72-i*.08);
  float a=pi*q,co=abs(cos(a)),si=sin(a);
  float front=96.*co,u=clamp(x/(max(.01,co)),-96.,96.);
  vec2 v=vec2((i*192.+96.+u)/1920.,(uv.y-.5)*(1.+si*u*.00066)+.5);
  vec3 image=q<.5?color(tA,v):color(tB,v);
  image=mix(image,vec3(.974,.981,.991),smoothstep(.06,.37,sin(pi*P)));
  image+=.052*cos(i+uv.y*2.)*sin(pi*P);
  vec3 c=mix(vec3(1.),vec3(.74,.79,.84),(.56+.69*exp(-abs(x-front)/36.))*si);
  float edge=x-front;
  if(edge>0.&&edge<12.*si)c=vec3(.8,.833,.867)+.16*beam(edge-1.,1.8);
  image*=1.-.165*sq(si)*smoothstep(-96.,96.,x);
  image+=.15*si*beam(x+front-1.,3.);
  c=mix(c,image,1.-smoothstep(front-.46,front+.46,abs(x)));
  float z=uv.x+.46*uv.y-.031*si*u*.05;
  c*=1.-sin(P*pi)*(.08*beam(z-.26,.075)+.095*beam(z-1.16,.047)+.064*beam(z-1.31,.061));
  frag=vec4(c,1.);
 }`),
  'aluminum-aperture': program(`
 void main(){
  vec2 p=uv*screen-screen*.5;
  float r=length(p),t=atan(p.y,p.x)+P*.97;
  float aperture=mix(1210.,-12.,sin(P*pi));
  float sector=pi/5.,a=mod(t,sector)-sector*.5;
  float radius=r*cos(a);
  float closed=smoothstep(-1.,1.,radius-aperture);
  vec3 photo=P<.5?color(tA,uv):color(tB,uv);
  float rot=t+.93*sqrt(max(0.,r-aperture)/1100.);
  float blade=floor(rot/sector);
  float ang=(blade+.5)*sector-P*.97;
  float dir=dot(p,vec2(cos(ang),sin(ang)));
  float rad=mod(rot,sector)*r;
  float lin=rad+.5*dir;
  float al=.846+.074*cos(ang+.6)+.067*cos(ang*4.+r*.003)+.028*(hash(vec2(floor(lin),floor(dir/100.)))-.5);
  al+=.070*beam(dir-520.,160.)-.17*exp(-rad/26.)+.19*beam(rad-2.,1.9);
  vec3 metal=vec3(.974,.991,1.014)*al;
  float ring=r-aperture;
  if(ring>62.&&ring<123.){
   float tick=mod(t*90./pi,1.);
   float tickSize=mod(floor(t*90./pi),5.)==0.?28.:12.;
   float a=.8+.1*cos(t+1.)+.106*sin(ring*.16)+.035*(hash(vec2(floor(r*2.),floor(t*9.)))-.5);
   a-=.44*(1.-smoothstep(.5,1.4,abs(tick-.5)*r*.035))*(1.-smoothstep(tickSize,tickSize+1.,ring-67.));
   metal=vec3(.973,.992,1.02)*a;
  }
  metal-=.23*beam(ring-124.,2.)+.13*beam(ring-61.,2.);
  metal+=.26*beam(ring-64.,1.6)+.18*beam(ring-127.,3.);
  frag=vec4(mix(photo*(1.-.11*beam(radius-aperture,30.)),metal,closed),1.);
 }`),
  'monograph-slide': program(`
 void main(){
  float x=1.-P,hump=4.*P*(1.-P),depth=12.*hump;
  vec2 u=uv;
  u.y-=.11*hump*(u.x-.5);
  u.x+=.026*hump*(u.y-.5);
  vec3 c=vec3(.95,.963,.98)+.028*u.y;
  for(int j=0;j<2;j++){
   float k=j==0?x:P;
   float scale=max(k*.99999-.055*hump,.001);
   vec2 local=(u-vec2(j==0?(.5*x):(.5+.5*x),.5))*screen;
   vec2 D=screen*scale*.5;
   float e=box(local-vec2(0.,depth),D,3.);
   float sh=box(local-vec2(19.,50.)*hump,D,8.);
   c*=1.-.186*exp(-abs(sh)/27.)-.22*exp(-abs(e)/8.);
   if(e<0.)c=vec3(.76,.794,.84)+.16*smoothstep(-14.,0.,e);
   if(box(local,D,3.)<0.){
    vec2 v=local*vec2(1./scale)/screen+.5;
    c=j==0?color(tA,v):color(tB,v);
    c*=1.-.084*hump*smoothstep(.85,1.,v.x);
   }
  }
  frag=vec4(c,1.);
 }`),
  'daylight-focus': program(`
 void main(){
  float t=sin(P*pi),m=smoothstep(.31,.48,P);
  vec2 p=(uv-.5)*(1.-.046*t)+.5;
  float focal=abs(p.y-.45+.025*(p.x-.45));
  float radius=t*t*(.25+min(36.,98.*focal)+26.*beam(P-.37,.056));
  vec3 c=vec3(0);
  float level=max(0.,log2(max(.01,radius)) - 1.35);
  for(int i=0;i<19;i++){
   float a=float(i)*2.3999632;
   vec2 d=vec2(cos(a),sin(a))*sqrt(float(i)/19.)*radius/screen;
   c+=mix(textureLod(tA,p+d,level).rgb,textureLod(tB,p-d,level).rgb,m);
  }
  frag=vec4(c/19.,1.);
 }`),
};
transitions['crystal-prism-wipe'] = program(
  glassLib.replace(
    'vec3 t=dispersion(tA,uvGlass,spread);',
    'vec3 t=mix(dispersion(tB,uvGlass,spread),dispersion(tA,uvGlass,spread),smoothstep(-32.,32.,local.x));',
  ) +
    `
void main(){
 vec2 pos=uv*screen;float d=pos.x-center.x+(pos.y-540.)*tan(tilt);
 vec3 bg=mix(color(tB,uv),color(tA,uv),smoothstep(-2.,2.,d));
 frag=vec4(optics(pos,bg),1.);
}`,
);
