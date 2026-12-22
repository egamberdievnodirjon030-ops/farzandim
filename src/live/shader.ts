/**
 * Jonli sahna shaderi.
 * Render qilingan yorug'lik qatlamlarini chiziqli fazoda qo'shadi (chiroq haqiqatan yonadi), chuqurlik xaritasi bilan
 * kamerani siljitadi, suv/shamol/alanga/bulut/yulduz/yomg'irni hisoblaydi va kino ton egri chizig'idan o'tkazadi.
 */
export const VERT = `attribute vec2 p;varying vec2 v;void main(){v=p*.5+.5;v.y=1.-v.y;gl_Position=vec4(p,0.,1.);}`;

/** Takrorlanuvchi shovqin teksturasi (bir marta hisoblanadi) */
export const NOISE = `precision highp float;varying vec2 v;
float h(vec2 p,float s){p=mod(p,s);p=fract(p*vec2(.1031,.1030)+vec2(.071,.113)*s);p+=dot(p,p.yx+33.33);return fract((p.x+p.y)*p.x*37.);}
float n(vec2 p,float s){vec2 i=floor(p),f=fract(p);f=f*f*f*(f*(f*6.-15.)+10.);
return mix(mix(h(i,s),h(i+vec2(1,0),s),f.x),mix(h(i+vec2(0,1),s),h(i+vec2(1,1),s),f.x),f.y);}
float fbm(vec2 p,float s){float a=.5,r=0.;for(int i=0;i<6;i++){r+=a*n(p*s,s);s*=2.;a*=.5;}return r;}
void main(){gl_FragColor=vec4(fbm(v,4.),fbm(v+.37,8.),n(v*32.,32.),fbm(v+.71,16.));}`;

export const FRAG = `
#ifdef GL_FRAGMENT_PRECISION_HIGH
precision highp float;
#else
precision mediump float;
#endif
varying vec2 v;
uniform sampler2D A,D,N;
uniform vec4 crop;        // ko'rinadigan qism: x,y,w,h (0..1)
uniform vec2 px;          // chiqish o'lchami
uniform float asp;        // rasm nisbati (w/h)
uniform float t;
uniform vec3 off;         // kamera siljishi x,y va fokus chuqurligi
uniform float zoom;
uniform float rows,drows; // qatlamlar soni
uniform float gam,hr;     // kodlash darajasi; mono yorug'liklarning rang xaritasi turgan qator
uniform vec3 sc;          // qatlam masshtablari
uniform vec2 li;          // rangli qatlamlar kuchi
uniform vec4 m0[6];       // mono qatlam: rang*kuch, w=kanal (0 -> yo'q)
uniform int mn;
uniform vec4 fl[4];       // alanga: x,y,balandlik,faza
uniform int fn;
uniform vec4 st[3];       // bug': x,y,o'lcham,kuch
uniform vec4 stc[3];
uniform int sn;
uniform vec4 ray;         // nur: x,y,kuch,uzunlik
uniform vec3 rayc;
uniform vec4 cloud;       // bulut: miqdor, tezlik, masshtab, yulduz
uniform vec3 cloudc,cloudd;
uniform float hor;        // ufq balandligi
uniform vec4 fx;          // suv, shamol, yomg'ir, jazirama
uniform vec3 mist;        // tuman: kuch, y, balandlik
uniform vec3 mistc;
uniform vec4 ring;        // to'lqin: x,y,kuch,davr
uniform vec3 ringc;
uniform float vig,expo;
uniform vec3 gr;          // kun vaqtining umumiy tusi
uniform vec4 ho[6];       // olingan buyumlar: (markaz, radius) va o'rniga olinadigan joy (markaz, masshtab, ulush)
uniform vec3 tap;         // suv tekisligida tegilgan nuqta va o'tgan vaqt (manfiy — yo'q)
uniform vec4 hv;          // asosiy kadr: yarim burchak tangenslari va linza siljishi
uniform vec2 pit;         // asosiy kamera egilishi: cos, sin
#ifdef PANO
uniform sampler2D P,Q;    // atrof: rang va ma'lumot (ekvidistant)
uniform vec4 pa;          // rang masshtabi, kodlash darajasi, qatorlar soni, burilish ulushi
uniform mat3 rot;         // ekran nuri -> dunyo yo'nalishi
uniform vec4 scr;         // ekran: markaz x,y va yarim o'lchamlar
uniform vec3 pl0;uniform vec2 pl1; // atrofdagi chiroqlar darajasi
uniform float qb;         // chiroqsiz yorug'lik ulushi va tusi turgan qator (0 — yo'q)
uniform vec3 sh;          // yomg'ir siljishi x,y; ufq tuzatmasi
vec4 dq(vec2 u,float r){return texture2D(Q,vec2(clamp(fract(u.x),.0006,.9994),(clamp(u.y,.003,.997)+r)/pa.z));}
#endif

vec4 nz(vec2 p){return texture2D(N,p);}
vec3 dec(vec3 c){return pow(c,vec3(gam));}
vec4 dat(vec2 u,float r){u=clamp(u,vec2(.002,.004),vec2(.998,.996));return texture2D(D,vec2(u.x,(u.y+r)/drows));}
vec3 lay(vec2 u,float r,float bias){u=clamp(u,vec2(.0015,.002),vec2(.9985,.998));return dec(texture2D(A,vec2(u.x,(u.y+r)/rows),bias).rgb);}
float chan(vec2 u,float c){float r=floor(c/3.);vec4 q=dat(u,1.+r);float k=c-r*3.;return k<.5?q.r:k<1.5?q.g:q.b;}

vec3 agx(vec3 x){
  mat3 a=mat3(.842479062253094,.0423282422610123,.0423756549057051,.0784335999999992,.878468636469772,.0784336,.0792237451477643,.0791661274605434,.879142973793104);
  mat3 b=mat3(1.19687900512017,-.0528968517574562,-.0529716355144438,-.0980208811401368,1.15190312990417,-.0980434501171241,-.0990297440797205,-.0989611768448433,1.15107367264116);
  vec3 c=max(a*x,vec3(1e-10));
  c=clamp((log2(c)+12.47393)/16.5,0.,1.);
  vec3 c2=c*c,c4=c2*c2;
  c=15.5*c4*c2-40.14*c4*c+31.96*c4-6.868*c2*c+.4298*c2+.1191*c-.00232;
  c=pow(max(c,vec3(0.)),vec3(1.18));
  float l=dot(c,vec3(.2126,.7152,.0722));
  c=l+(c-l)*1.22;
  return clamp(b*c,0.,1.);
}

float star(vec2 p,float s){
  vec2 g=floor(p*s),f=fract(p*s)-.5;
  vec4 r=texture2D(N,(g+.5)/256.*7.31);
  vec4 r2=texture2D(N,(g+.5)/256.*3.17+.31);
  float k=fract(r.r*91.7+r2.b*13.3);
  vec2 o=(vec2(fract(r2.r*57.3),fract(r2.g*77.1))-.5)*.7;
  float d=length(f-o);
  float tw=.65+.35*sin(t*(1.2+k*3.)+k*40.);
  return step(.72,k)*pow(k,6.)*tw*smoothstep(.13*k,.0,d)*2.2;
}

/**
 * Suv yuzasi: d — nurning dunyo yo'nalishi, k — aksning siljishi (radian), qaytargani — yaltirash.
 * To'lqinlar gorizontal tekislikda hisoblanadi: ufqqa yaqinlashgan sari maydalashib, cho'ziladi va tinchiydi.
 */
float water(vec3 d,out vec2 k){
  float dl=max(1e-3,length(d.xz)),e=max(.003,-d.y/dl),az=atan(d.x,d.z)*.15915494;
  vec2 p=vec2(az,log(e)*.5);
  vec4 a=nz(p*vec2(9.,1.3)+vec2(t*.017,t*.013)),b=nz(p*vec2(21.,2.9)-vec2(t*.026,t*.017));
  k=(vec2(a.r+b.g,a.g+b.r)-1.)*vec2(.007,.015)*(.1+.9*smoothstep(0.,.24,e));
  // quyosh yoki oy yo'lidagi mayda, yotiq yaltirashlar
  float s=nz(p*vec2(29.,5.7)+vec2(t*.012,-t*.017)+k*3.).b*nz(p*vec2(37.,7.3)-vec2(t*.011,t*.021)).b;
  float g=pow(smoothstep(.3,.85,s),1.6)*smoothstep(.36,.62,a.a*.6+b.r*.4)*smoothstep(.002,.02,e)*(fx.z>0.?.3:2.6);
  vec2 P=d.xz/(e*dl);
  // yomg'ir tomchilarining halqalari
  if(fx.z>0.){
    float nr=smoothstep(.07,.3,e);
    for(int i=0;i<3;i++){
      vec2 q=P*(5.+1.7*float(i))+float(i)*7.31,c=floor(q);
      float h=fract(sin(dot(c,vec2(12.9898,78.233))+float(i))*43758.5453),tt=t*(.75+.5*h)+h*9.,ph=fract(tt);
      float h2=fract(sin(dot(c+floor(tt)*1.7,vec2(39.346,11.135)))*24634.6345);
      if(h2>.3+.5*fx.z)continue;
      vec2 f=q-c-.5-(vec2(fract(h2*57.3),fract(h2*131.7))-.5)*.36;
      float r=length(f)+1e-4,x=r-ph*.3,w=sin(x*78.)*exp(-abs(x)*24.)*(1.-ph)*(1.-ph)*smoothstep(0.,.08,ph)*nr;
      k+=f/r*vec2(1.,-1.)*w*.012;g+=max(0.,w)*1.5;
    }
  }
  // barmoq tekkan joydan tarqaladigan halqalar
  if(tap.z>=0.){
    vec2 f=(P-tap.xy)/max(.6,length(tap.xy)*.32);
    float r=length(f)+1e-4,x=r-tap.z*.42,w=sin(x*30.)*exp(-abs(x)*(x>0.?9.:3.4))*exp(-tap.z*.85)*smoothstep(0.,.15,tap.z);
    k+=f/r*vec2(1.,-1.)*w*.03;g+=max(0.,w)*2.2;
  }
  return g;
}

/** Asosiy lavha: u — lavha nuqtasi, ez — chetga yaqinlashganda siljishlarni so'ndirish */
vec3 hero(vec2 u,float ez,out vec2 w,out vec4 q){
  float gl=0.;
  u=(u-.5)/mix(1.,zoom,ez)+.5;
  for(int i=0;i<3;i++){vec4 a=ho[i*2],b=ho[i*2+1];if(b.w<=0.)continue;
    vec2 d=u-a.xy;u=mix(u,b.xy+d*b.z,smoothstep(b.w,b.w*.93,length(d/a.zw)));}
  // jazirama
  if(fx.w>0.){vec4 q=nz(vec2(u.x*3.,u.y*5.-t*.12));float g=exp(-pow((u.y-hor-.02)/.07,2.));u+=vec2(q.r-.5,q.g-.5)*.006*fx.w*g;}
  // chuqurlik bo'yicha siljish (parallaks)
  w=u;
  for(int i=0;i<4;i++){float d=dat(w,0.).r;w=u-off.xy*(d-off.z)*ez;}
  q=dat(w,0.);
  // shamol: barg va matolar
  if(fx.y>0.&&q.g>.01){
    vec4 a=nz(w*vec2(1.7,1.2)+vec2(t*.035,t*.021)),b=nz(w*vec2(5.,3.7)+vec2(-t*.08,t*.06));
    vec2 s=vec2(sin(t*1.1+a.r*9.)*.6+a.g-.5,(b.r-.5)*.7)*.0075*fx.y*q.g+vec2(b.g-.5,b.r-.5)*.003*fx.y*q.g;
    w+=s*vec2(1.,asp*.6);
  }
  float wm=drows>1.5?chan(w,0.):0.;
  if(fx.x>0.&&wm>.02){
    vec2 h=vec2(w.x-.5,.5-w.y)*2.*hv.xy+hv.zw,k;
    gl=water(vec3(h.x,pit.x*h.y+pit.y,pit.x-pit.y*h.y),k)*wm;
    k*=wm*min(1.6,.4+.6*fx.x)/(2.*hv.xy);
    // aks suv chegarasidan chiqib ketmasin: ufq va qirg'oq tekis qoladi
    w+=k*smoothstep(.2,.9,chan(w+k*1.5,0.));
  }
  // alanga tebranishi
  for(int i=0;i<4;i++){if(i>=fn)break;vec4 f=fl[i];
    float hh=f.z*2.4;vec2 d=(w-f.xy)*vec2(asp,1.);
    float up=clamp((-d.y+f.z*.45)/hh,0.,1.);
    float in_=smoothstep(hh*.75,0.,abs(d.x))*smoothstep(hh*1.35,hh*.6,abs(d.y+f.z*.2));
    float s=nz(vec2(t*.23+f.w,up*.21-t*.31)).r-.5;
    w.x+=s*up*up*in_*f.z*1.1/asp;
    w.y+=(nz(vec2(f.w,t*.41)).g-.5)*up*in_*f.z*.5;}

  vec3 c=lay(w,0.,0.)*sc.x;
  if(rows>1.5)c+=lay(w,1.,0.)*sc.y*li.x;
  if(rows>2.5)c+=lay(w,2.,0.)*sc.z*li.y;
  if(mn>0){
    vec3 ch=dat(w,hr).rgb,m=vec3(0.);ch*=ch*3.;
    for(int i=0;i<6;i++){if(i>=mn)break;m+=pow(chan(w,m0[i].w),gam)*m0[i].rgb;}
    c+=m*ch;
  }
  return c*(1.+gl*min(1.4,fx.x)*1.5);
}

float field(vec2 sp){return star(sp,46.)+star(sp+3.7,24.)*1.5+star(sp+9.1,90.)*.5;}

#ifdef PANO
/** Atrof: yo'nalish bo'yicha panorama, chiroq tebranishi, shamol va suv bilan */
vec3 around(vec3 r,out vec4 q){
  vec2 m=vec2(atan(r.x,r.z)*.15915494+.5,.5-asin(clamp(r.y,-1.,1.))*.31830989);
  float gl=0.;
  q=dq(m,0.);
  vec2 w=m*vec2(5.,3.);
  if(fx.y>0.&&q.g>.01){
    vec4 a=nz(w*vec2(1.6,1.2)+vec2(t*.035,t*.021)),b=nz(w*vec2(5.,4.)+vec2(-t*.08,t*.06));
    m+=(vec2(sin(t*1.1+a.r*9.)*.6+a.g-.5,(b.r-.5)*.7)*.0011+vec2(b.g-.5,b.r-.5)*.0005)*fx.y*q.g*vec2(1.,1.6);
  }
  vec3 c=vec3(1.),kk=vec3(0.);vec2 kz=vec2(0.);
  if(pa.z>1.5){
    vec4 k=dq(m,1.);
    if(fx.x>0.&&k.r>.02){
      vec2 s;
      gl=water(r,s)*k.r*min(1.4,fx.x)*1.5;
      s*=k.r*min(1.6,.4+.6*fx.x)*vec2(.15915494,.31830989);
      m+=s*smoothstep(.2,.9,dq(m+s*1.5,1.).r);
    }
    kk.xy=k.gb;
    float l=dot(kk.xy,pl0.xy);
    if(qb>2.5){vec4 k2=dq(m,2.);l+=dot(k2.rgb,vec3(pl0.z,pl1));kk.z=k2.r;kz=k2.gb;}
    vec3 p=pow(texture2D(P,vec2(m.x,clamp(m.y,.0004,.9996))).rgb,vec3(pa.y))*pa.x;
    if(qb>.5){
      // chiroq so'nsa qolgan yorug'lik o'z tusiga (oy, osmon) qaytadi
      float ks=kk.x+kk.y+kk.z+kz.x+kz.y;vec3 b=dq(m,qb).rgb,W=vec3(.3,.5,.2);
      float r=max(b.r,max(b.g,b.b));
      b*=r*r*r*dot(p,W)/max(.004,dot(b,W));
      return max(b+(p-b)*max(0.,1.+l/max(ks,.004)),0.)*(1.+gl);
    }
    return p*max(1.+l,.02)*(1.+gl);
  }
  return c*pow(texture2D(P,vec2(m.x,clamp(m.y,.0004,.9996))).rgb,vec3(pa.y))*pa.x;
}
#endif

void main(){
  vec4 q;vec3 c;vec2 w,u;
#ifdef PANO
  vec3 d3=rot*normalize(vec3(scr.xy+vec2(v.x*2.-1.,1.-v.y*2.)*scr.zw,1.));
  vec3 h=vec3(d3.x,pit.x*d3.y-pit.y*d3.z,pit.y*d3.y+pit.x*d3.z);
  u=h.z>.05?vec2(.5+.5*(h.x/h.z-hv.z)/hv.x,.5-.5*(h.y/h.z-hv.w)/hv.y):vec2(sign(h.x)*30.,.5);
  vec2 ed=min(u,1.-u)*vec2(asp,1.);
  float ins=min(ed.x,ed.y),hm=smoothstep(.004,.075,ins),ez=smoothstep(.02,.3,ins);
  float front=smoothstep(.12,.5,h.z);
  c=vec3(0.);w=u;q=vec4(0.);
  if(hm<1.)c=around(d3,q);
  if(hm>0.){
    vec4 q2;vec2 w2;
    vec3 c2=hero(u,ez,w2,q2);
    c=mix(c,c2,hm);q=mix(q,q2,hm);w=mix(w,w2,hm);
  }
  float el=d3.y/max(.12,length(d3.xz))/(2.*hv.y)+sh.z;
#else
  u=crop.xy+v*crop.zw;
  c=hero(u,1.,w,q);
#endif
  // osmon: bulut va yulduz
  float sk=q.b;
  if(sk>.02&&cloud.x+cloud.w>0.){
#ifdef PANO
    float e=max(.03,el),up=max(.02,d3.y);
    vec2 p=vec2(d3.x/(up+.7*hv.y),2.*hv.y*d3.z/(up+.56*hv.y))*cloud.z;
#else
    float e=max(.03,hor-w.y);
    vec2 p=vec2((w.x-.5)*asp/(e+.35),1./(e+.28))*cloud.z;
#endif
    if(cloud.w>0.){
      vec2 sp=vec2(w.x*asp,w.y);
#ifdef PANO
      vec2 sd=d3.xz/(1.+max(0.,d3.y))/(2.*hv.y)+4.;
      float s=0.;
      if(ez>0.)s=field(sp)*ez;
      if(ez<1.)s+=field(sd)*(1.-ez);
      sp=mix(sd,sp,ez);
#else
      float s=field(sp);
#endif
      float mw=pow(nz(vec2(sp.x*.35+sp.y*.5,sp.y*.3-sp.x*.2)*1.).r,3.)*exp(-pow((sp.x*.62+sp.y-.72)*2.6,2.));
      c+=(vec3(.85,.93,1.)*s*.5+vec3(.45,.5,.72)*mw*.11)*cloud.w*sk*smoothstep(0.,.22,e);
    }
    if(cloud.x>0.){
      vec2 mv=vec2(t*.0032*cloud.y,t*.0009*cloud.y);
      vec2 wp=nz(p*.09+mv*.5).rg-.5;
      float d=nz(p*.115+mv+wp*.16).r*.68+nz(p*.31+mv*1.6+wp*.1).a*.36;
      float d2=nz(p*.115+mv+wp*.16+vec2(.012,-.02)).r*.68+nz(p*.31+mv*1.6+vec2(.012,-.02)).a*.36;
      float dn=smoothstep(1.02-cloud.x*.62,1.34-cloud.x*.5,d*1.55)*smoothstep(0.,.16,e);
      vec3 cc=mix(cloudd,cloudc,clamp(.5+(d-d2)*7.,0.,1.));
      c=mix(c,cc,dn*.86*sk);
    }
  }
  // nur ustunlari
#ifdef PANO
  float inn=front;
  vec2 mw_=mix(vec2(.5+atan(d3.x,d3.z)*1.59154943,hor-el),w,ez);
#else
  float inn=1.;
  vec2 mw_=w;
#endif
  if(ray.z*inn>0.){
    vec2 d=(w-ray.xy)*vec2(asp,1.);
    float a=atan(d.y,d.x),r=length(d);
    // burchak bo'yicha uzluksiz (3 va 7 marta takrorlanadi)
    float s=nz(vec2(a*.4774648+t*.004,t*.006)).a*nz(vec2(a*1.1140846-t*.005,.3)).r*3.2;
    // manbasi kadrdan tashqarida bo'lsa, nur faqat kadr tomonga tushadi va manba nuqtasi ko'rinmaydi
    vec2 rb=min(ray.xy,1.-ray.xy);
    float ro=smoothstep(.07,0.,min(rb.x,rb.y));
    inn*=mix(1.,smoothstep(-.05,.6,dot(d/max(r,1e-3),normalize((vec2(.5,.56)-ray.xy)*vec2(asp,1.))))*smoothstep(.02,.42,r),ro);
    float g=nz(w*vec2(1.3,1.)+vec2(t*.006,-t*.004)).r;
    c+=inn*rayc*ray.z*pow(clamp(s,0.,1.6),2.2)*exp(-r*ray.w)*(.45+g)*(1.-.55*q.r);
  }
  // tuman
  if(mist.x>0.){
    float g=nz(vec2(mw_.x*.7+t*.008,mw_.y*1.3)).r*.6+nz(vec2(mw_.x*1.9-t*.013,mw_.y*2.6+t*.004)).a*.5;
    float b=exp(-pow((mw_.y-mist.y)/mist.z,2.));
    c=mix(c,mistc,clamp(b*mist.x*smoothstep(.28,.85,g)*(1.-q.r*.8),0.,.92));
  }
  // bug' / tutun
  for(int i=0;i<3;i++){if(i>=sn)break;vec4 f=st[i];
    vec2 d=(w-f.xy)*vec2(asp,1.);float up=-d.y/f.z;
    if(up>-.05&&up<1.25){
      float sw=(nz(vec2(up*.22-t*.045,.17+float(i)*.3)).r-.5)*.62*up;
      float wd=.075+.2*up;
      float x=d.x/f.z-sw;
      float n1=nz(vec2(x*.9+float(i)*.4,up*.55-t*.075)).r,n2=nz(vec2(x*2.1,up*1.2-t*.14)).a;
      float a=smoothstep(wd,wd*.1,abs(x))*smoothstep(-.02,.12,up)*smoothstep(1.2,.25,up);
      a*=smoothstep(.36,.72,n1*.62+n2*.45);
      c=mix(c,stc[i].rgb,clamp(a*f.w,0.,.95));
    }}
  // tovush/nur halqalari
  if(ring.z>0.){
    vec2 d=(w-ring.xy)*vec2(asp,1.7);float r=length(d);
    float p=fract(r*2.6-t/ring.w);
    c+=ringc*ring.z*pow(max(0.,1.-abs(p-.5)*4.4),3.)*exp(-r*3.6)*smoothstep(.02,.09,r)*(1.-.4*q.r);
  }
  // yomg'ir
  if(fx.z>0.){
#ifdef PANO
    u=crop.xy+v*crop.zw+sh.xy;
#endif
    for(int i=0;i<3;i++){float k=1.+float(i)*.9;
      vec2 p=vec2(u.x*asp*(9.+7.*float(i))+u.y*1.1,u.y*(1.5+.5*float(i))+t*(2.5-.35*float(i)));
      float id=floor(p.x);float r=fract(sin(id*91.7+float(i)*17.)*4375.5);
      float y=fract(p.y+r*9.);
      float s=smoothstep(.5,.0,abs(fract(p.x)-.5)/.09/k)*smoothstep(0.,.05,y)*smoothstep(.2+.12*r,.05,y);
      c+=vec3(.75,.85,.92)*s*(.16/k)*fx.z*(.35+r);}
  }
  c=agx(c*expo*gr);
  // vinyet va plyonka donasi
  vec2 vv=v-.5;
  c*=1.-vig*dot(vv,vv)*1.25;
  c+=(fract(sin(dot(gl_FragCoord.xy+fract(t)*61.,vec2(12.9898,78.233)))*43758.5453)-.5)*.018;
  gl_FragColor=vec4(c,1.);
}`;
