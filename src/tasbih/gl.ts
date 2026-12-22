/**
 * Qo'lda ushlangan tasbeh: donalar ipda osilib turadi, telefon qiyshaysa tebranadi, tortilgan dona ip bo'ylab
 * sirpanib pastdagilarga «chiq» etib uriladi. Har dona — nur bilan hisoblangan chinakam uch o'lchamli jism.
 */
export type Stone = "yogoch" | "aqiq" | "kahrabo" | "feruza";
export const STONES: { id: Stone; name: string; css: string }[] = [
  { id: "yogoch", name: "Zaytun yog\u02BBochi", css: "radial-gradient(circle at 34% 28%, #e3b77e, #8a5429 48%, #3b1e0c)" },
  { id: "aqiq", name: "Aqiq", css: "radial-gradient(circle at 34% 28%, #ff9a6b, #b3260c 46%, #3f0703)" },
  { id: "kahrabo", name: "Kahrabo", css: "radial-gradient(circle at 34% 28%, #ffe39a, #e08a12 48%, #6d2f02)" },
  { id: "feruza", name: "Feruza", css: "radial-gradient(circle at 34% 28%, #b5f3ea, #1f9c98 48%, #073f43)" },
];

/** 33 dona va bitta «imom» */
const N = 34;
const GAP = 2.5; // bo'sh ip (dona diametrida)
const R = 1.5; // ip aylanib o'tadigan barmoq radiusi

const VB = `attribute vec2 q;attribute vec3 c;attribute vec3 a;attribute vec4 k;attribute float m;
uniform mat4 P;varying vec3 p,vc,va;varying vec4 vk;varying float vm;
void main(){float r=max(k.x,k.y)*1.28;vec3 f=normalize(-c),x=normalize(cross(vec3(0.,1.,0.),f)),y=cross(f,x);
p=c+(x*q.x+y*q.y)*r+f*min(k.x,k.y)*.4;vc=c;va=a;vk=k;vm=m;gl_Position=P*vec4(p,1.);}`;

const FB = `precision highp float;varying vec3 p,vc,va;varying vec4 vk;varying float vm;
uniform sampler2D E;uniform vec3 L;uniform float px,mat,t;uniform vec3 K;uniform vec2 foc;
float h3(vec3 q){q=fract(q*.3183099+.1);q*=17.;return fract(q.x*q.y*q.z*(q.x+q.y+q.z));}
float ns(vec3 x){vec3 i=floor(x),f=fract(x);f=f*f*(3.-2.*f);
return mix(mix(mix(h3(i),h3(i+vec3(1,0,0)),f.x),mix(h3(i+vec3(0,1,0)),h3(i+vec3(1,1,0)),f.x),f.y),mix(mix(h3(i+vec3(0,0,1)),h3(i+vec3(1,0,1)),f.x),mix(h3(i+vec3(0,1,1)),h3(i+vec3(1,1,1)),f.x),f.y),f.z);}
float fb(vec3 x){return ns(x)*.5+ns(x*2.1+3.1)*.27+ns(x*4.3+7.7)*.15+ns(x*8.9+1.3)*.08;}
vec3 env(vec3 r,float b){vec3 c=texture2D(E,vec2(r.x*.42+.5,.5-r.y*.42),b).rgb;return c*c*1.5;}
/** derazadan tushgan nur aksi: to'rt ko'zli panjara */
float win(vec3 r,float s){vec3 x=normalize(cross(L,vec3(.12,1.,.05))),y=cross(x,L);vec2 q=vec2(dot(r,x),dot(r,y))/max(.05,dot(r,L));
if(dot(r,L)<.1)return 0.;vec2 d=abs(q)-vec2(.20,.29);float o=1.-smoothstep(-s,s,max(d.x,d.y));
float bar=smoothstep(.0,.03+s,abs(q.x)-.012)*smoothstep(.0,.03+s,abs(abs(q.y)-.0)-.012);return o*mix(1.,bar,.75);}
void main(){
  vec3 d=normalize(p),A=normalize(va);float h=vk.x,r=vk.y,z=length(vc);
  float bl=abs(z-foc.x)*foc.y;                    // fokusdan chetdagi dona yumshoqroq
  float k=r/h;vec3 o=-vc,o1=o+A*dot(o,A)*(k-1.),d1=d+A*dot(d,A)*(k-1.);
  float dd=dot(d1,d1),b=dot(o1,d1)/dd,mm=sqrt(max(0.,dot(o1,o1)-b*b*dd));
  float w=px*z*(.75+bl*9.)+r*bl*.05;
  float al=1.-smoothstep(r-w,r+w*.6,mm);if(al<.004)discard;
  float s=sqrt(max(0.,r*r-mm*mm)/dd);vec3 q1=(o1+d1*(-b-s))/r;
  vec3 n=normalize(q1+A*dot(q1,A)*(k-1.)+A*1e-4),v=-d;
  float ax=dot(q1,A);
  vec3 B=normalize(cross(A,vec3(.31,.2,.93))),C=cross(A,B);float sp=vk.w,cs=cos(sp),sn=sin(sp);
  vec3 u=vec3(dot(q1,B)*cs+dot(q1,C)*sn,ax,dot(q1,C)*cs-dot(q1,B)*sn),sd=u+vk.z*7.13;
  float nl=dot(n,L),wr=clamp(nl*.78+.22,0.,1.);
  // qo'shni donalar tutashgan joy soyasi va teshik
  float ao=1.-.72*smoothstep(.45,1.,abs(ax))*(vm<.5?1.:.4);
  float hole=vm<.5?1.-smoothstep(.13,.19,length(q1-A*ax)):0.;hole*=step(.5,abs(ax));
  vec3 col;float rough=0.,f0=.045,coat=1.;vec3 r3=reflect(d,n);
  vec3 amb=env(n,5.)*.8+vec3(.016,.019,.026)*(1.2+n.y);
  if(vm>1.5){ // zarhal
    float g=fb(sd*vec3(3.,14.,3.));vec3 g0=vec3(1.,.66,.26);
    col=g0*(env(r3,2.4)*1.7+win(r3,.16)*K*2.6+pow(max(0.,dot(r3,L)),6.)*K*.5+amb*.2)*(.5+.6*g);coat=0.;
  }else if(mat<.5){ // zaytun yog'ochi: yillik halqalar
    float e=fb(sd*vec3(1.2,.9,1.2)),g=fb(sd*vec3(16.,2.2,16.)+e*3.),g2=ns(sd*vec3(46.,5.,46.));
    float rr=length(sd.xz-vec2(1.7,.6)*(.5+fract(vk.z*.37)))+e*.55+sd.y*.12;
    float ring=.5+.5*sin(rr*21.+g*2.6);ring*=ring;
    vec3 a=mix(vec3(.31,.135,.043),vec3(.50,.255,.09),e*1.15);
    a=mix(a,vec3(.085,.030,.0095),ring*.62*smoothstep(.25,.75,fb(sd*1.7+5.)+.12));
    a*=.62+.52*g+.16*g2;
    col=a*(wr*wr*K*1.25+amb*.9);rough=.03;
  }else if(mat<1.5){ // aqiq: qatlam-qatlam, ichidan nur o'tadi
    float e=fb(sd*1.4),bd=.5+.5*sin((sd.y*.9+sd.x*.5+e*2.6)*9.);
    vec3 a=mix(vec3(.20,.008,.003),vec3(.70,.085,.016),smoothstep(.1,.95,bd)*.5+e*.4);
    float bk=pow(clamp(dot(n,-L)*.55+.5,0.,1.),2.2)*(1.-pow(1.-max(0.,dot(n,v)),2.));
    col=a*(wr*wr*K*.62+amb*.8)+vec3(1.,.13,.015)*bk*K*(.20+.42*e*e)*mix(.4,1.,bd);
  }else if(mat<2.5){ // kahrabo: asaldek tiniq
    float e=fb(sd*2.1+1.7),i=smoothstep(.62,.7,ns(sd*5.+e*2.))*.5;
    vec3 a=mix(vec3(.62,.2,.012),vec3(1.,.55,.09),e);
    float bk=pow(clamp(dot(n,-L)*.6+.52,0.,1.),2.6),th=max(0.,dot(n,v));
    col=a*(wr*K*.13+amb*.7)+vec3(1.,.34,.022)*(bk*.95+.05*th)*K*(.55+.7*e)+vec3(1.,.7,.25)*i*bk*K*.35;
    col*=mix(vec3(.5,.24,.1),vec3(1.),smoothstep(.0,.62,th));
  }else{ // feruza: qoramtir tomirli
    float e=fb(sd*1.6),ve=abs(fb(sd*2.7+4.)-.5),vn=smoothstep(.022,.0,ve)*smoothstep(.35,.6,e)+smoothstep(.010,.0,abs(fb(sd*4.3+9.)-.5))*.5;
    vec3 a=mix(vec3(.008,.17,.20),vec3(.045,.42,.40),e);a=mix(a,vec3(.05,.028,.014),clamp(vn,0.,1.)*.86);
    col=a*(wr*wr*K*1.1+amb);rough=.02;
  }
  col*=ao;col=mix(col,vec3(.012,.008,.006),hole*.93);
  if(coat>0.){
    float fr=f0+(1.-f0)*pow(1.-max(0.,dot(n,v)),5.);
    col+=(env(r3,1.2+rough*40.)*1.25+win(r3,.03+rough+bl*.25)*K*7.)*fr*(1.-hole)*mix(1.,ao,.6);
    col+=pow(max(0.,dot(r3,normalize(vec3(-L.x*.8,-.35,.6)))),40.)*fr*K*.8;
  }
  col*=.92;col=col*(2.51*col+.03)/(col*(2.43*col+.59)+.14);col=pow(clamp(col,0.,1.),vec3(1./2.2));
  gl_FragColor=vec4(col*al,al);
}`;

const VT = `attribute vec3 q;attribute vec3 u;uniform mat4 P;varying vec3 w;varying float z;void main(){w=u;z=length(q);gl_Position=P*vec4(q,1.);}`;
/** ip va popuk tolalari: eshilgan ipak */
const FT = `precision highp float;varying vec3 w;varying float z;uniform vec3 K,tc;uniform sampler2D E;
void main(){float x=w.x,n=sqrt(max(0.,1.-x*x));float tw=w.z<.5?.62+.38*sin(w.y*26.+x*2.2):.8+.2*sin(w.y*3.+w.z*40.);
vec3 a=texture2D(E,vec2(.5,.35),6.).rgb;float l=clamp(n*.75-x*.35,0.,1.);
vec3 c=tc*(.55+.6*fract(w.z*7.31))*tw*(l*l*K*1.2+a*a*.9+.03)+K*pow(l,14.)*.10;
float al=smoothstep(1.,.72,abs(x));c=pow(c,vec3(1./2.2));gl_FragColor=vec4(c*al,al);}`;

type V3 = [number, number, number];
const clamp = (x: number, a: number, b: number) => Math.max(a, Math.min(b, x));
const smooth = (x: number) => {
  const q = clamp(x, 0, 1);
  return q * q * (3 - 2 * q);
};

/** Osilib turgan ip chizig'i: barmoq ustidan yoy, ikki tola va pastdagi burilish; masofa bo'yicha teng namunalar */
function makePath(len: number) {
  const build = (H: number) => {
    const pts: [number, number][] = [];
    const wb = 0.62;
    // tepadan (soat yo'nalishida): o'ng yoy, o'ng tola, pastki burilish, chap tola, chap yoy
    for (let i = 0; i <= 40; i++) {
      const a = (i / 40) * Math.PI * 0.5;
      pts.push([Math.sin(a) * R, Math.cos(a) * R]);
    }
    for (let i = 1; i <= 120; i++) {
      const y = (i / 120) * H;
      const f = i / 120;
      pts.push([R + (wb - R) * f ** 2.1, -y]);
    }
    for (let i = 1; i < 40; i++) {
      const a = (i / 40) * Math.PI;
      pts.push([Math.cos(a) * wb, -H - Math.sin(a) * wb]);
    }
    const n = pts.length;
    for (let i = 160; i >= 1; i--) pts.push([-pts[i][0], pts[i][1]]);
    void n;
    return pts;
  };
  const L = (p: [number, number][]) => p.reduce((s, q, i) => s + (i ? Math.hypot(q[0] - p[i - 1][0], q[1] - p[i - 1][1]) : 0), 0) + Math.hypot(p[0][0] - p[p.length - 1][0], p[0][1] - p[p.length - 1][1]);
  let lo = 2;
  let hi = 40;
  for (let i = 0; i < 40; i++) {
    const m = (lo + hi) / 2;
    if (L(build(m)) < len) lo = m;
    else hi = m;
  }
  const p = build(lo);
  p.push(p[0]);
  const M = 720;
  const out = new Float32Array(M * 2);
  let j = 0;
  let acc = 0;
  let seg = Math.hypot(p[1][0] - p[0][0], p[1][1] - p[0][1]);
  for (let i = 0; i < M; i++) {
    const s = (i / M) * len;
    while (acc + seg < s && j < p.length - 2) {
      acc += seg;
      j++;
      seg = Math.hypot(p[j + 1][0] - p[j][0], p[j + 1][1] - p[j][1]);
    }
    const f = seg ? (s - acc) / seg : 0;
    out[i * 2] = p[j][0] + (p[j + 1][0] - p[j][0]) * f;
    out[i * 2 + 1] = p[j][1] + (p[j + 1][1] - p[j][1]) * f;
  }
  return {
    H: lo,
    at(s: number): [number, number] {
      let x = (s / len) * M;
      x = ((x % M) + M) % M;
      const i = Math.floor(x);
      const f = x - i;
      const k = (i + 1) % M;
      return [out[i * 2] * (1 - f) + out[k * 2] * f, out[i * 2 + 1] * (1 - f) + out[k * 2 + 1] * f];
    },
  };
}

const LEN = N + GAP;
const SA = R * 0.62; // navbatdagi dona kutib turadigan joy (yoyning o'ng yelkasi)

export interface Beads {
  /** barmoq bilan tortish: 0..1 */
  drag(q: number): void;
  /** qo'yib yuborish: true — dona o'tdi */
  release(): boolean;
  pull(): void;
  stone(s: Stone): void;
  destroy(): void;
}

export function tasbih(cv: HTMLCanvasElement, o: { stone: Stone; env: string; box: () => { top: number; bottom: number } | null; onClick: (imam: boolean) => void; calm?: boolean }): Beads | null {
  const gl = cv.getContext("webgl", { alpha: true, antialias: true, premultipliedAlpha: true, depth: false, powerPreference: "low-power" });
  if (!gl) return null;
  const prog = (v: string, f: string, at: string[]) => {
    const p = gl.createProgram()!;
    for (const [t, s] of [[gl.VERTEX_SHADER, v], [gl.FRAGMENT_SHADER, f]] as const) {
      const x = gl.createShader(t)!;
      gl.shaderSource(x, s);
      gl.compileShader(x);
      if (!gl.getShaderParameter(x, gl.COMPILE_STATUS)) console.warn("Ihyo tasbeh:", gl.getShaderInfoLog(x));
      gl.attachShader(p, x);
    }
    at.forEach((n, i) => gl.bindAttribLocation(p, i, n));
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error("tasbih");
    const u: Record<string, WebGLUniformLocation | null> = {};
    for (let i = 0; i < gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); i++) {
      const n = gl.getActiveUniform(p, i)!.name;
      u[n] = gl.getUniformLocation(p, n);
    }
    return { p, u };
  };
  let pb: ReturnType<typeof prog>;
  let pt: ReturnType<typeof prog>;
  try {
    pb = prog(VB, FB, ["q", "c", "a", "k", "m"]);
    pt = prog(VT, FT, ["q", "u"]);
  } catch {
    return null;
  }
  const bb = gl.createBuffer();
  const bt = gl.createBuffer();
  gl.enable(gl.BLEND);
  gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);

  // sahna rasmi donalarda aks etadi
  const envT = gl.createTexture();
  const setEnv = (px: TexImageSource | null) => {
    gl.bindTexture(gl.TEXTURE_2D, envT);
    if (px) gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, px);
    else gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, 2, 2, 0, gl.RGB, gl.UNSIGNED_BYTE, new Uint8Array([120, 104, 88, 0, 130, 112, 92, 0, 60, 48, 38, 0, 66, 52, 40, 0].slice(0, 16)));
    gl.generateMipmap(gl.TEXTURE_2D);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
  };
  setEnv(null);
  const im = new Image();
  let key: V3 = [1.4, 1.2, 0.96];
  im.onload = () => {
    if (dead) return;
    const c = document.createElement("canvas");
    c.width = c.height = 128;
    const x = c.getContext("2d", { willReadFrequently: true })!;
    x.drawImage(im, 0, 0, 128, 128);
    setEnv(c);
    // asosiy nur rangi — sahnaning yorug' joylaridan
    try {
      const d = x.getImageData(0, 0, 128, 128).data;
      const s = [0, 0, 0];
      let w = 0;
      for (let i = 0; i < d.length; i += 16) {
        const l = (d[i] + d[i + 1] + d[i + 2]) / 765;
        const q = l ** 5;
        for (let j = 0; j < 3; j++) s[j] += (d[i + j] / 255) ** 2.2 * q;
        w += q;
      }
      const m = Math.max(...s) || 1; // eng yorqin kanal
      if (w) key = s.map((v, i) => 1.32 * (0.45 * [1, 0.93, 0.82][i] + 0.55 * (v / m)) + 0.06) as V3;
    } catch {
      /* rasm boshqa manbadan — odatiy iliq nur qoladi */
    }
  };
  im.src = o.env;

  const path = makePath(LEN);
  const SB = SA + 1 + GAP - 0.02;
  let stone = o.stone;
  let base = 0; // o'tgan donalar
  let phase = -1; // -1: tinch, 0..: harakat vaqti (s)
  let held = 0; // barmoq ushlab turgan ulush
  let from = 0;
  let queue = 0;
  let back = 0;
  let hit = false;
  let kick = 0; // urilish to'lqini
  let dead = false;
  let raf = 0;
  let last = 0;
  // tebranish: yuqori va pastki bo'lak, ikki o'q
  const sw = { x: 0.05, z: 0, vx: 0, vz: 0, x2: 0.08, z2: 0, vx2: 0, vz2: 0 };
  let gx = 0;
  let gz = 0;
  let ex = 0;
  let ez = 0;
  let baseB: number | null = null;
  const tilt = (e: DeviceOrientationEvent) => {
    if (e.gamma == null || e.beta == null) return;
    if (baseB == null) baseB = e.beta;
    baseB += (e.beta - baseB) * 0.006;
    ex = clamp(e.gamma / 90, -0.6, 0.6);
    ez = clamp((e.beta - baseB) / 90, -0.4, 0.4);
  };
  window.addEventListener("deviceorientation", tilt, { passive: true });
  // popuk: arqon kabi tugunlar
  const TN = 7;
  const tas: { p: V3; q: V3 }[] = Array.from({ length: TN }, (_, i) => ({ p: [0, -path.H - 2 - i * 0.42, 0], q: [0, -path.H - 2 - i * 0.42, 0] }));
  const isImam = (i: number) => i === 0;

  const T1 = 0.17; // dona tushishi
  const T2 = 0.24; // qator siljishi
  const total = T1 + T2 * 0.92;
  /** f1 — tortilgan dona, f2 — butun qator */
  const prog12 = (): [number, number] => {
    if (phase < 0) return [held, 0];
    const a = clamp(phase / T1, 0, 1);
    return [from + (1 - from) * (from > 0.02 ? a : a * a), smooth((phase - T1 * 0.94) / T2)];
  };
  const slot = (j: number, f1: number, f2: number) => {
    // j: 0 — kutayotgan dona, 1.. — o'tganlari (pastga), manfiylari — chap tolada
    const k = ((j % N) + N) % N;
    if (k === 0) return SA + (SB - 1 - SA) * f1 + f2;
    // yoy bo'ylab orqadagilar uchidan hisoblanadi
    return k <= N / 2 ? SB + (k - 1) + f2 : SA - (N - k) + f2;
  };

  const begin = (f = 0) => {
    phase = 0;
    from = f;
    hit = false;
  };
  const sway = (x: number, y: number): V3 => {
    // osilgan nuqtadan pastga tebranish ortadi
    const d = clamp((R - y) / (path.H + R), 0, 1.3);
    const a = sw.x * d + (sw.x2 - sw.x) * d * d;
    const b = sw.z * d + (sw.z2 - sw.z) * d * d;
    const len = R - y;
    return [x + a * len, y + (a * a + b * b) * len * 0.42, b * len];
  };

  // kamera: tasbehga qo'lda ushlab qaragandek — tepadan pastga
  const cam = { y: 7.4, z: 13.6, p: 0.74 };
  const view = (p: V3): V3 => {
    const x = p[0];
    const y = p[1] - cam.y;
    const z = p[2] - cam.z;
    const c = Math.cos(cam.p);
    const s = Math.sin(cam.p);
    return [x, y * c - z * s, y * s + z * c];
  };
  const buf = new Float32Array((N + 8) * 6 * 13);
  const tb = new Float32Array(6 * 6 * 600);

  function frame(now: number) {
    raf = requestAnimationFrame(frame);
    if (document.hidden) return;
    const dt = Math.min(0.04, (now - (last || now - 16)) / 1000);
    last = now;
    const t = now / 1000;
    // dona harakati
    if (phase >= 0) {
      phase += dt * (queue > 1 ? 1.7 : 1);
      if (!hit && phase >= T1) {
        hit = true;
        kick = 1;
        sw.vx2 += 0.16 * (Math.random() - 0.35);
        sw.vz2 += 0.1;
        const im_ = isImam((((-base) % N) + N) % N);
        o.onClick(im_);
      }
      if (phase >= total) {
        phase = -1;
        held = 0;
        base++;
        // imom donasi sanalmaydi — o'zi o'tib ketadi
        if (isImam((((-base) % N) + N) % N)) begin();
        else if (queue > 0) {
          queue--;
          begin();
        }
      }
    } else if (back > 0) {
      held = Math.max(0, held - dt * 5);
      if (!held) back = 0;
    }
    kick *= Math.exp(-dt * 16);
    // tebranish prujinalari
    gx += (ex - gx) * Math.min(1, dt * 9);
    gz += (ez - gz) * Math.min(1, dt * 9);
    const idle = o.calm ? 0 : 0.012 * Math.sin(t * 0.8) + 0.007 * Math.sin(t * 1.37 + 1);
    const W1 = 26;
    const W2 = 15;
    sw.vx += ((gx + idle - sw.x) * W1 - sw.vx * 2.6) * dt;
    sw.vz += ((gz - sw.z) * W1 - sw.vz * 2.6) * dt;
    sw.x += sw.vx * dt;
    sw.z += sw.vz * dt;
    sw.vx2 += ((sw.x - sw.x2) * W2 + (gx - sw.x2) * 7 - sw.vx2 * 1.5) * dt;
    sw.vz2 += ((sw.z - sw.z2) * W2 + (gz - sw.z2) * 7 - sw.vz2 * 1.5) * dt;
    sw.x2 += sw.vx2 * dt;
    sw.z2 += sw.vz2 * dt;

    // o'lcham
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    const W = Math.round(cv.clientWidth * dpr);
    const H = Math.round(cv.clientHeight * dpr);
    if (!W || !H) return;
    if (cv.width !== W || cv.height !== H) {
      cv.width = W;
      cv.height = H;
    }
    gl!.viewport(0, 0, W, H);
    gl!.clearColor(0, 0, 0, 0);
    gl!.clear(gl!.COLOR_BUFFER_BIT);
    // matnlar orasidagi bo'sh joyga aniq sig'sin
    const bx = o.box() || { top: 0, bottom: cv.clientHeight };
    const y1 = 1 - (2 * (bx.top + 4)) / cv.clientHeight;
    const y0 = 1 - (2 * (bx.bottom - 4)) / cv.clientHeight;
    const a0 = view([0, R + 0.62, 0]);
    const a1 = view([0, -path.H - 1.1, 0]);
    const t0 = a0[1] / -a0[2];
    const t1 = a1[1] / -a1[2];
    const w0 = (R + 0.75) / -view([R, 0, 0])[2];
    const fy = Math.min((y1 - y0) / (t0 - t1), (0.92 * W) / H / w0);
    const oy = (y1 + y0) / 2 - (fy * (t0 + t1)) / 2;
    const near = 0.5;
    const far = 60;
    const P = new Float32Array([(fy * H) / W, 0, 0, 0, 0, fy, 0, 0, 0, -oy, -(far + near) / (far - near), -1, 0, 0, (-2 * far * near) / (far - near), 0]);
    const [f1, f2] = prog12();
    const wob = kick * 0.05 * Math.sin(kick * 9);
    const pos = (s: number): V3 => sway(...path.at(s));

    type Imp = { c: V3; a: V3; h: number; r: number; s: number; w: number; m: number };
    const list: Imp[] = [];
    let imamS = 0;
    for (let i = 0; i < N; i++) {
      const j = i + base;
      let s = slot(j, f1, f2);
      const k = ((j % N) + N) % N;
      if (k > 0 && k <= 6) s += (wob * (7 - k)) / 6;
      const c = pos(s);
      const e = pos(s + 0.12);
      const ax: V3 = [e[0] - c[0], e[1] - c[1], e[2] - c[2]];
      if (isImam(i)) {
        imamS = s;
        list.push({ c, a: ax, h: 0.3, r: 0.34, s: 40, w: 0, m: 2 });
      } else list.push({ c, a: ax, h: 0.493, r: 0.5 + 0.012 * Math.sin(i * 5.1), s: i, w: i * 2.4 + s * 0.5, m: 0 });
    }
    // imom, zarhal halqalar va popuk
    const jn = pos(imamS);
    const g: V3 = [gx * 0.9, -1, gz * 0.9];
    tas[0].p = jn;
    for (let n = 1; n < TN; n++) {
      const q = tas[n];
      for (let k = 0; k < 3; k++) {
        const v = (q.p[k] - q.q[k]) * 0.94;
        q.q[k] = q.p[k];
        q.p[k] += v + g[k] * 26 * dt * dt;
      }
    }
    for (let it = 0; it < 10; it++)
      for (let n = 1; n < TN; n++) {
        const a = tas[n - 1].p;
        const b = tas[n].p;
        const L = n === 1 ? 1.35 : 0.42;
        const d = Math.hypot(b[0] - a[0], b[1] - a[1], b[2] - a[2]) || 1e-3;
        const f = (d - L) / d;
        const wa = n === 1 ? 0 : 0.5;
        for (let k = 0; k < 3; k++) {
          const m = (b[k] - a[k]) * f;
          a[k] += m * wa;
          b[k] -= m * (1 - wa);
        }
        // popuk donalar qatorini teshib o'tmaydi: ustidan, tashqari tomondan osiladi
        if (jn[1] < 0.4) {
          const h = clamp((jn[1] - b[1]) / 1, 0, 6);
          const st = pos(imamS + (jn[0] > 0 ? h : -h));
          const sd = jn[0] > 0 ? 1 : -1;
          const nd = Math.min(1, h) * 0.8;
          const ox = st[0] + sd * nd * 0.62;
          const oz = st[2] + nd * 0.79;
          const pen = (ox - b[0]) * sd * 0.62 + (oz - b[2]) * 0.79;
          if (pen > 0) {
            b[0] += sd * 0.62 * pen;
            b[2] += 0.79 * pen;
          }
        }
      }
    const td = tas[1].p.map((v, k) => (v - jn[k]) / 1.35) as V3;
    const on = (d: number): V3 => [jn[0] + td[0] * d, jn[1] + td[1] * d, jn[2] + td[2] * d];
    list.push({ c: on(0.36), a: td, h: 0.07, r: 0.24, s: 41, w: 0, m: 2 });
    list.push({ c: on(0.86), a: td, h: 0.52, r: 0.31, s: 42, w: 1, m: 1 });
    list.push({ c: on(1.36), a: td, h: 0.08, r: 0.23, s: 43, w: 0, m: 2 });

    const V = list.map((q) => {
      const c = view(q.c);
      const e = view([q.c[0] + q.a[0], q.c[1] + q.a[1], q.c[2] + q.a[2]]);
      return { ...q, c, a: [e[0] - c[0], e[1] - c[1], e[2] - c[2]] as V3 };
    });
    V.sort((a, b) => a.c[2] - b.c[2]);

    // ip va popuk
    let n = 0;
    const strip = (pts: V3[], w: (f: number) => number, id: number) => {
      const v = pts.map(view);
      for (let i = 0; i < v.length - 1; i++) {
        const A = v[i];
        const B = v[i + 1];
        const dx = B[0] / -B[2] - A[0] / -A[2];
        const dy = B[1] / -B[2] - A[1] / -A[2];
        const l = Math.hypot(dx, dy) || 1;
        const nx = -dy / l;
        const ny = dx / l;
        const wa = w(i / (v.length - 1));
        const wb = w((i + 1) / (v.length - 1));
        const put = (p: V3, s: number, ww: number, u: number) => {
          tb.set([p[0] + nx * s * ww, p[1] + ny * s * ww, p[2], s, u, id], n);
          n += 6;
        };
        if (n + 36 > tb.length) return;
        put(A, -1, wa, i);
        put(A, 1, wa, i);
        put(B, -1, wb, i + 1);
        put(B, -1, wb, i + 1);
        put(A, 1, wa, i);
        put(B, 1, wb, i + 1);
      }
    };
    const thr: V3[] = [];
    for (let i = 0; i <= 26; i++) thr.push(pos(SA - 1.2 + ((SB + 1.6 - SA) * i) / 26));
    strip(thr, () => 0.052, 0);
    const nT = n; // bundan keyingisi — popuk: donalardan keyin chiziladi
    const TT = tas.slice(1).map((q) => q.p);
    for (let i = 0; i < 44; i++) {
      const a = i * 2.399;
      const rr = 0.17 * Math.sqrt((i + 0.5) / 44);
      const ln = 0.86 + 0.14 * Math.sin(i * 7.7);
      const pts = TT.map((q, k): V3 => {
        const f = k / (TT.length - 1);
        const sp = rr * (0.62 + 0.9 * f) + (k ? 0.015 * Math.sin(i * 3.1 + k) : 0);
        const y = k ? q[1] + (1 - ln) * f * 0.8 : q[1];
        return [q[0] + Math.cos(a) * sp, y, q[2] + Math.sin(a) * sp];
      });
      strip(pts, (f) => 0.021 * (1 - 0.35 * f), 1 + i / 44);
    }
    const lx = -0.62 + gx * 0.55;
    const l0 = Math.hypot(lx, 0.72, 0.5);
    const Lv: V3 = [lx / l0, 0.72 / l0, 0.5 / l0];
    const c1 = stone === "feruza" ? [0.62, 0.42, 0.14] : stone === "kahrabo" ? [0.2, 0.055, 0.02] : stone === "aqiq" ? [0.05, 0.05, 0.06] : [0.035, 0.17, 0.11];

    gl!.activeTexture(gl!.TEXTURE0);
    gl!.bindTexture(gl!.TEXTURE_2D, envT);
    const drawT = (a: number, b: number) => {
      gl!.useProgram(pt.p);
      gl!.uniformMatrix4fv(pt.u.P, false, P);
      gl!.uniform3fv(pt.u.K, key);
      gl!.uniform3fv(pt.u.tc, c1);
      gl!.uniform1i(pt.u.E, 0);
      gl!.bindBuffer(gl!.ARRAY_BUFFER, bt);
      gl!.bufferData(gl!.ARRAY_BUFFER, tb.subarray(0, n), gl!.DYNAMIC_DRAW);
      for (let i = 0; i < 5; i++) if (i < 2) gl!.enableVertexAttribArray(i); else gl!.disableVertexAttribArray(i);
      gl!.vertexAttribPointer(0, 3, gl!.FLOAT, false, 24, 0);
      gl!.vertexAttribPointer(1, 3, gl!.FLOAT, false, 24, 12);
      gl!.drawArrays(gl!.TRIANGLES, a / 6, (b - a) / 6);
    };
    drawT(0, nT);
    let m = 0;
    for (const q of V)
      for (const [x, y] of [[-1, -1], [1, -1], [-1, 1], [-1, 1], [1, -1], [1, 1]]) {
        buf.set([x, y, ...q.c, ...q.a, q.h, q.r, q.s, q.w, q.m], m);
        m += 13;
      }
    gl!.useProgram(pb.p);
    gl!.uniformMatrix4fv(pb.u.P, false, P);
    gl!.uniform3fv(pb.u.K, key);
    gl!.uniform3fv(pb.u.L, Lv);
    gl!.uniform1i(pb.u.E, 0);
    gl!.uniform1f(pb.u.mat, STONES.findIndex((x) => x.id === stone));
    gl!.uniform1f(pb.u.px, 2 / (fy * H));
    const z0 = Math.hypot(...view([R, -0.6, 0]));
    gl!.uniform2f(pb.u.foc, z0, 0.009);
    gl!.bindBuffer(gl!.ARRAY_BUFFER, bb);
    gl!.bufferData(gl!.ARRAY_BUFFER, buf.subarray(0, m), gl!.DYNAMIC_DRAW);
    for (let i = 0; i < 5; i++) gl!.enableVertexAttribArray(i);
    gl!.vertexAttribPointer(0, 2, gl!.FLOAT, false, 52, 0);
    gl!.vertexAttribPointer(1, 3, gl!.FLOAT, false, 52, 8);
    gl!.vertexAttribPointer(2, 3, gl!.FLOAT, false, 52, 20);
    gl!.vertexAttribPointer(3, 4, gl!.FLOAT, false, 52, 32);
    gl!.vertexAttribPointer(4, 1, gl!.FLOAT, false, 52, 48);
    gl!.drawArrays(gl!.TRIANGLES, 0, m / 13);
    drawT(nT, n);
  }
  // birinchi navbatdagi dona imom bo'lmasin
  base = 1;
  raf = requestAnimationFrame(frame);

  return {
    drag(q) {
      if (phase >= 0) return;
      back = 0;
      held = clamp(q, 0, 0.96);
    },
    release() {
      if (phase >= 0) return false;
      if (held > 0.34) {
        begin(held);
        return true;
      }
      back = 1;
      return false;
    },
    pull() {
      if (phase >= 0) queue = Math.min(4, queue + 1);
      else {
        back = 0;
        begin(held);
      }
    },
    stone(s) {
      stone = s;
    },
    destroy() {
      dead = true;
      cancelAnimationFrame(raf);
      window.removeEventListener("deviceorientation", tilt);
      gl.getExtension("WEBGL_lose_context")?.loseContext();
    },
  };
}
