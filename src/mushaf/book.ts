/**
 * Ochiq mushaf: qalin varaqlar taxlami, umurtqa tomonga egilgan sahifalar, barmoq bilan ag'dariladigan varaq.
 * Yorug'lik — sahifa tepasida yonib turgan bitta chiroq: nuri pastga qarab susayadi, ko'tarilgan varaq soya tashlaydi,
 * orqasidan nur tushgan qog'oz esa sal shaffof ko'rinadi.
 *
 * O'lchov: sahifa eni 1, bo'yi 1,5; umurtqa x = 0; o'ngda toq, chapda juft sahifa (o'ngdan chapga o'qiladi).
 */
import { calm } from "../live/calm";
import type { Quran } from "./data";
import { PAGES } from "./names";
import { drawCover, drawPage, dropBacking, type Look } from "./page";

const HH = 0.75;
const NX = 44;
const NY = 16;
const THICK = 0.17;
const TILT = 0.25;
const DIST = 5;

const VS = `#version 300 es
layout(location=0)in vec3 p;layout(location=1)in vec3 n;layout(location=2)in vec2 u;
uniform vec4 A,B;uniform vec3 R;uniform float cx;out vec3 w,nn,p0;out vec2 q;
void main(){p0=p;q=u;w=vec3(p.x*R.x-(p.z-R.z)*R.y,p.y,R.z+(p.z-R.z)*R.x+p.x*R.y);nn=vec3(n.x*R.x-n.z*R.y,n.y,n.z*R.x+n.x*R.y);float s=B.x,c=B.y,d=B.z+w.y*s-w.z*c;
gl_Position=vec4(A.x*(w.x-cx)+A.z*d,A.y*(w.y*c+w.z*s)+A.w*d,2.5*d-10.5,d);}`;

const FS = `#version 300 es
precision highp float;in vec3 w,nn,p0;in vec2 q;out vec4 o;
uniform sampler2D T,T2,S;uniform int kind;uniform vec3 L,K,am,eye;uniform vec2 sr,bx;uniform float left,thick,has,has2,ink,dim;
float h2(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}
float ns(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h2(i),h2(i+vec2(1,0)),f.x),mix(h2(i+vec2(0,1)),h2(i+vec2(1,1)),f.x),f.y);}
const vec3 PP=vec3(.930,.862,.722);
vec3 lin(vec3 c){return c*c*(c*.3+.7);}
vec3 tone(vec3 c){c=c*(1.+c*.16)/(1.+c*.52);return sqrt(max(c,0.));}
/** ko'tarilgan varaq soyasi: chiroqdan sahifaga proyeksiya, chetlari yumshoq */
float sh(vec2 p,float r){float s=0.;vec2 e=vec2(1./2.2,1./1.7);float a=h2(gl_FragCoord.xy)*6.28;
for(int i=0;i<10;i++){float f=(float(i)+.5)/10.,g=a+float(i)*2.4;s+=texture(S,(p+vec2(cos(g),sin(g))*sqrt(f)*r)*e+.5).r;}return s*.1;}
void main(){
  vec3 N=normalize(nn);vec3 l=L-w;float d2=dot(l,l);l/=sqrt(d2);
  float fall=1.42/(.62+d2*.74);
  if(kind==3){ // stoldagi soya
    vec2 a=abs(w.xy-vec2(.5*(bx.x+bx.y),-.035))-vec2(.5*(bx.y-bx.x)-.02,.77);float d=length(max(a,0.))+min(max(a.x,a.y),0.);
    float s=(1.-smoothstep(-.02,.2,d))*.62+(1.-smoothstep(-.01,.05,d))*.3;o=vec4(0.,0.,0.,s*dim);return;}
  vec3 c;float a=1.;
  if(kind==2){ // muqova: zarhal naqshli charm
    vec2 b=vec2(1.045,.795),v=abs(p0.xy)-b+.03;float d=length(max(v,0.))-.03;a=1.-smoothstep(-.002,.001,d);
    if(p0.x*bx.x<0.||a<.02)discard;
    bool up=N.z<0.;if(up)N=-N;
    mat2 m2=mat2(.8,.6,-.6,.8);float g=ns(p0.xy*110.)*.42+ns(m2*p0.xy*230.)*.35+ns(m2*m2*p0.xy*470.)*.23;vec3 t=vec3(.028,.115,.082)*(.75+.5*g);
    float ln=smoothstep(.0028,.0012,abs(d+.012));
    if(has>.5&&up){vec3 k=texture(T,vec2(1.-abs(p0.x)/1.045,.5-p0.y/1.59)).rgb;ln=smoothstep(.12,.5,k.r-k.b);t*=.55+k.g*1.1;}
    t=mix(t,vec3(.80,.50,.14)*(.8+.4*g),ln);
    vec3 r=reflect(normalize(w-eye),normalize(N+vec3((g-.5)*.25,(ns(p0.xy*70.+9.)-.5)*.25,0.)));
    c=t*(am+K*fall*max(0.,dot(N,l)))+K*fall*pow(max(0.,dot(r,l)),18.)*(.05+.7*ln);
    if(!up)c*=.35+.65*smoothstep(-.004,-.034,-d-.036);o=vec4(tone(c)*a*dim,a);return;}
  if(kind==1){ // varaqlar qirrasi
    float y=q.y*thick*900.,f=fwidth(y);float st=mix(.5+.5*sin(y*3.1+ns(vec2(q.x*30.,y*.6))*3.),.5,smoothstep(.5,2.,f));
    vec3 t=lin(PP)*(.62+.38*st)*(.9+.15*ns(vec2(q.x*9.,y*.3)));
    float dl=max(0.,dot(N,l))*.8+.2;c=t*(am*1.0+K*fall*dl*.85)*(.42+.58*smoothstep(0.,.8,q.y));o=vec4(tone(c)*dim,1.);return;}
  // sahifa
  bool fr=gl_FrontFacing;vec2 uv=q;bool lf=left>.5;
  if(kind==4){lf=!fr;if(!fr)N=-N;} // varaqning old yuzi — toq (o'ng) sahifa, orqasi — juft (chap)
  float s=q.x;vec2 tu=vec2(lf?1.-s:s,q.y);
  vec3 t=PP,t2=PP;
  if(kind==4){t=lf?(has>.5?texture(T,tu).rgb:PP):(has2>.5?texture(T2,tu).rgb:PP);
    vec2 tm=vec2(1.-tu.x,tu.y);t2=lf?(has2>.5?texture(T2,tm,2.2).rgb:PP):(has>.5?texture(T,tm,2.2).rgb:PP);}
  else t=has>.5?texture(T,tu).rgb:PP;
  float gr=ns(q*vec2(420.,630.))*.5+ns(q*vec2(150.,60.))*.5;
  vec3 al=lin(t)*(.965+.07*gr);
  float nl=dot(N,l),df=max(0.,nl);
  float shd=kind==4?0.:sh(w.xy,sr.x)*sr.y;
  float gut=1.-.62*exp(-s/.035)*(.35+.65*smoothstep(0.,.1,thick));
  float amb=gut*(1.-.32*shd);
  c=al*(am*amb*(.72+.28*N.z)+K*fall*(df*.93+.07)*(1.-.86*shd));
  if(kind==4&&nl<0.){c+=lin(t2)*al*vec3(1.,.78,.5)*K*fall*(-nl)*.42;}
  vec3 r=reflect(normalize(w-eye),N);c+=K*fall*pow(max(0.,dot(r,l)),14.)*.035*(1.-shd);
  o=vec4(tone(c)*dim,1.);
}`;

const SV = `#version 300 es
layout(location=0)in vec3 p_;uniform vec3 L,R;uniform float z0;void main(){vec3 p=vec3(p_.x*R.x-(p_.z-R.z)*R.y,p_.y,R.z+(p_.z-R.z)*R.x+p_.x*R.y);float k=(L.z-z0)/max(.05,L.z-max(p.z,z0));vec2 q=L.xy+(p.xy-L.xy)*k;gl_Position=vec4(q*vec2(2./2.2,2./1.7),0.,1.);}`;
const SF = `#version 300 es
precision mediump float;out vec4 o;void main(){o=vec4(1.);}`;

interface Turn {
  from: number;
  to: number;
  flip: boolean;
  /** 0…1 — bajarilgan ulushi */
  p: number;
  v: number;
  goal: number | null;
  /** barmoq varaqning qayeridan ushlagan: 0 — tepa, 1 — past */
  grab: number;
}

const clamp = (x: number, a: number, b: number) => Math.max(a, Math.min(b, x));
const n1 = (x: number) => {
  const i = Math.floor(x);
  const f = x - i;
  const h = (n: number) => {
    const q = Math.sin(n * 127.1) * 43758.5453;
    return q - Math.floor(q);
  };
  return (h(i) + (h(i + 1) - h(i)) * f * f * (3 - 2 * f)) * 2 - 1;
};
/** juftlik (yoyilma) raqami: 0 — 1 va 2-sahifalar */
const spread = (n: number) => (n - 1) >> 1;
const ease = (x: number) => (x < 0.5 ? 4 * x * x * x : 1 - (-2 * x + 2) ** 3 / 2);

export interface BookOpts {
  page: number;
  calm: boolean;
  /** muqovasi yopiq holda boshlansinmi */
  closed: boolean;
  /** chiroqning o'rni: x — sahifa markazidan, y, z */
  lamp: (two: boolean) => [number, number, number];
  onOpening(): void;
  onOpen(): void;
  /** sahifa uchun bo'sh joy (px) */
  box: () => { l: number; t: number; r: number; b: number };
  onPage(n: number): void;
  onTap(zone: "l" | "r" | "c"): void;
  onTurn(strength: number): void;
  onZoom?(z: number): void;
}

export class Book {
  n: number;
  two = false;
  zoom = 1;
  private pan = { x: 0, y: 0 };
  private gl: WebGL2RenderingContext;
  private pr: { p: WebGLProgram; u: Record<string, WebGLUniformLocation | null> };
  private ps: { p: WebGLProgram; u: Record<string, WebGLUniformLocation | null> };
  private tx = new Map<number, { t: WebGLTexture; at: number; q: number }>();
  private turn: Turn | null = null;
  /** ochilish: 0 — yopiq, 1 — ochiq */
  private op: number;
  private opening = false;
  /** Kadrlar orasidagi o'rtacha vaqt (s): sekin telefonda ham harakat o'z vaqtida tugaydi */
  private pace = 0.016;
  private moving = false;
  /** Bitta kadr chizish qurilmaga necha ms ga tushadi: sham jilvasi qurilmani band qilib qo'ymaydi */
  private cost = 16;
  private beat = 0;
  private drew = false;
  private cover: WebGLTexture | null = null;
  private queue: number[] = [];
  private raf = 0;
  private last = 0;
  private dirty = true;
  private dead = false;
  private vb: WebGLBuffer;
  private ib: WebGLBuffer;
  private ic = 0;
  private data = new Float32Array((NX + 1) * (NY + 1) * 8);
  private stat: WebGLBuffer[] = [];
  private statK = -1;
  private blk: WebGLBuffer;
  private blkN = 0;
  private quad: WebGLBuffer;
  private spine: WebGLBuffer;
  private fb: WebGLFramebuffer;
  private st: WebGLTexture;
  private tmp = document.createElement("canvas");
  private view = { S: 1, X: 0, Y: 0, W: 1, H: 1 };
  private q: number;

  constructor(
    private cv: HTMLCanvasElement,
    private d: Quran,
    private o: BookOpts,
  ) {
    const gl = cv.getContext("webgl2", { alpha: true, antialias: true, premultipliedAlpha: true, powerPreference: "low-power" });
    if (!gl) throw new Error("webgl2");
    this.gl = gl;
    this.n = o.page;
    this.op = o.closed ? 0 : 1;
    this.q = clamp((Math.min(cv.clientWidth, 640) * Math.min(3, devicePixelRatio || 1) * 1.08) / 1240, 0.55, 1);
    const mk = (v: string, f: string) => {
      const p = gl.createProgram()!;
      for (const [t, s] of [[gl.VERTEX_SHADER, v], [gl.FRAGMENT_SHADER, f]] as const) {
        const x = gl.createShader(t)!;
        gl.shaderSource(x, s);
        gl.compileShader(x);
        if (!gl.getShaderParameter(x, gl.COMPILE_STATUS)) console.warn("Ihyo mushaf:", gl.getShaderInfoLog(x));
        gl.attachShader(p, x);
      }
      gl.linkProgram(p);
      if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error("mushaf");
      const u: Record<string, WebGLUniformLocation | null> = {};
      for (let i = 0; i < gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); i++) {
        const k = gl.getActiveUniform(p, i)!.name;
        u[k] = gl.getUniformLocation(p, k);
      }
      return { p, u };
    };
    this.pr = mk(VS, FS);
    this.ps = mk(SV, SF);
    this.vb = gl.createBuffer()!;
    this.blk = gl.createBuffer()!;
    this.quad = gl.createBuffer()!;
    this.spine = gl.createBuffer()!;
    this.stat = [gl.createBuffer()!, gl.createBuffer()!];
    this.ib = gl.createBuffer()!;
    const ix: number[] = [];
    for (let j = 0; j < NY; j++)
      for (let i = 0; i < NX; i++) {
        const a = j * (NX + 1) + i;
        const b = a + NX + 1;
        ix.push(a, b, a + 1, a + 1, b, b + 1);
      }
    this.ic = ix.length;
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, this.ib);
    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint16Array(ix), gl.STATIC_DRAW);
    const w = 1.35;
    const h = 1.1;
    const z = -0.006;
    gl.bindBuffer(gl.ARRAY_BUFFER, this.quad);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-w, -h, z, 0, 0, 1, 0, 0, w, -h, z, 0, 0, 1, 1, 0, -w, h, z, 0, 0, 1, 0, 1, w, h, z, 0, 0, 1, 1, 1]), gl.STATIC_DRAW);
    this.st = gl.createTexture()!;
    gl.bindTexture(gl.TEXTURE_2D, this.st);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 256, 200, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
    for (const [a, b] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, a, b);
    this.fb = gl.createFramebuffer()!;
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.fb);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, this.st, 0);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    if (o.closed) {
      this.cover = gl.createTexture()!;
      drawCover(this.tmp);
      gl.bindTexture(gl.TEXTURE_2D, this.cover);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, this.tmp);
      gl.generateMipmap(gl.TEXTURE_2D);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
    }
    this.listen();
    this.load(this.n);
    this.raf = requestAnimationFrame(this.frame);
  }

  /* ───────── Sahifa tasvirlari ───────── */
  private load(n: number, q = this.q) {
    if (n < 1 || n > PAGES) return;
    const c = this.tx.get(n);
    if (c && c.q >= q) {
      c.at = performance.now();
      return;
    }
    const gl = this.gl;
    drawPage(this.tmp, this.d, n, q, this.look);
    const t = c?.t || gl.createTexture()!;
    gl.bindTexture(gl.TEXTURE_2D, t);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, this.tmp);
    gl.generateMipmap(gl.TEXTURE_2D);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    const an = gl.getExtension("EXT_texture_filter_anisotropic");
    if (an) gl.texParameterf(gl.TEXTURE_2D, an.TEXTURE_MAX_ANISOTROPY_EXT, 4);
    this.tx.set(n, { t, at: performance.now(), q });
    if (this.tx.size > 9) {
      const keep = this.need();
      const old = [...this.tx.entries()].filter(([k]) => !keep.includes(k)).sort((a, b) => a[1].at - b[1].at)[0];
      if (old) {
        gl.deleteTexture(old[1].t);
        this.tx.delete(old[0]);
      }
    }
    this.dirty = true;
  }
  /**
   * Tilovat belgilari: ko'rinib turgan sahifa darhol qayta chiziladi, boshqalari kerak bo'lganda.
   * `pages` berilsa, faqat o'sha sahifalar o'zgargan hisoblanadi.
   */
  mark(look: Look | null, pages?: number[]) {
    this.look = look;
    if (!look) dropBacking();
    const seen = this.two ? [2 * spread(this.n) + 1, 2 * spread(this.n) + 2] : [this.n];
    for (const [n, t] of [...this.tx]) {
      if (pages && !pages.includes(n)) continue;
      const q = t.q;
      if (seen.includes(n)) {
        t.q = 0;
        this.load(n, q);
      } else if (n !== this.turn?.to && n !== this.turn?.from) {
        this.gl.deleteTexture(t.t);
        this.tx.delete(n);
      } else t.q = 0;
    }
  }
  private look: Look | null = null;
  /** Shu zahoti kerak bo'ladigan sahifalar, muhimidan boshlab */
  private need() {
    const n = this.turn && this.turn.goal === 1 ? this.turn.to : this.n;
    const o = 2 * spread(n) + 1;
    if (this.op < 1) return n % 2 ? [n, n + 1] : [n, n - 1];
    const near = n % 2 ? [n, n + 1, n - 1, n - 2, n + 2] : [n, n + 1, n - 1, n + 2, n - 2, n - 3];
    return [...(this.turn ? [this.turn.to, this.turn.to % 2 ? this.turn.to + 1 : this.turn.to - 1] : []), ...near, o + 2, o + 3, o - 1].filter((v, i, a) => v > 0 && v <= PAGES && a.indexOf(v) === i);
  }

  /* ───────── Shakl ───────── */
  private th(k: number): readonly [number, number] {
    const r = THICK * clamp(0.035 + (0.93 * k) / 301, 0, 1);
    return [r, THICK - r];
  }
  /** Sahifa umurtqadan ko'tarilib, so'ng tekis yotadi: qiyalik burchagi */
  private slope(s: number, t: number) {
    return Math.min(1.35, t / 0.082) * Math.exp(-s / 0.085) - 0.05 * (t / THICK) * s;
  }
  /** t: 0 — varaq chapda yotibdi, 1 — o'ngga o'tdi */
  private sheet(k: number, t: number, grab: number, out = this.data) {
    const [tr, tl] = this.th(k);
    const P = out;
    const lam = 0.62;
    const ds = 1 / NX;
    for (let j = 0; j <= NY; j++) {
      const v = j / NY;
      const y = HH - v * 2 * HH;
      let x = 0;
      let z = 0;
      for (let i = 0; i <= NX; i++) {
        const s = i * ds;
        const o = (j * (NX + 1) + i) * 8;
        P[o] = x;
        P[o + 1] = y;
        P[o + 2] = z;
        P[o + 6] = s;
        P[o + 7] = v;
        const m = s + ds / 2;
        const aL = Math.PI - this.slope(m, tl);
        const aR = this.slope(m, tr);
        let a = t <= 0 ? aL : aR;
        if (t > 0 && t < 1) {
          const cr = 1.2 - Math.sqrt((v - grab) ** 2 + 0.04);
          const e = clamp(t * (1 + lam) - lam * (1 - (0.78 * m + 0.22 * cr)), 0, 1);
          const q = e * e * (3 - 2 * e);
          a = aL + (aR - aL) * q;
        }
        x += Math.cos(a) * ds;
        z += Math.sin(a) * ds;
      }
    }
    // normallar
    for (let j = 0; j <= NY; j++)
      for (let i = 0; i <= NX; i++) {
        const o = (j * (NX + 1) + i) * 8;
        const a = (j * (NX + 1) + Math.min(NX, i + 1)) * 8;
        const b = (j * (NX + 1) + Math.max(0, i - 1)) * 8;
        const c = (Math.min(NY, j + 1) * (NX + 1) + i) * 8;
        const e = (Math.max(0, j - 1) * (NX + 1) + i) * 8;
        const ax = P[a] - P[b];
        const ay = P[a + 1] - P[b + 1];
        const az = P[a + 2] - P[b + 2];
        const bx = P[e] - P[c];
        const by = P[e + 1] - P[c + 1];
        const bz = P[e + 2] - P[c + 2];
        let nx = ay * bz - az * by;
        let ny = az * bx - ax * bz;
        let nz = ax * by - ay * bx;
        const l = Math.hypot(nx, ny, nz) || 1;
        nx /= l;
        ny /= l;
        nz /= l;
        P[o + 3] = nx;
        P[o + 4] = ny;
        P[o + 5] = nz;
      }
    return P;
  }
  /** Yotgan sahifalar va varaqlar taxlami */
  private statics(k: number) {
    if (this.statK === k) return;
    this.statK = k;
    const gl = this.gl;
    const [tr, tl] = this.th(k);
    const V: number[] = [];
    [1, 0].forEach((t, i) => {
      const P = this.sheet(k, t, 0.5);
      const c = P.slice();
      if (!t) for (let o = 0; o < c.length; o += 8) for (let q = 3; q < 6; q++) c[o + q] *= -1; // chap sahifa ham yuqoriga qaragan
      gl.bindBuffer(gl.ARRAY_BUFFER, this.stat[i]);
      gl.bufferData(gl.ARRAY_BUFFER, c, gl.STATIC_DRAW);
      const s = t ? 1 : -1;
      type P8 = readonly [number, number, number, number, number, number, number, number];
      const th = t ? tr : tl;
      const fan = 0.012 + th * 0.13;
      const v = (q: P8) => V.push(...q);
      const e = NX * 8;
      // tashqi yon
      const x = P[e];
      const z = P[e + 2];
      const X = x + s * fan;
      const A = [x, HH, z, s * 0.9, 0, 0.43, 0, 1] as const;
      const B = [x, -HH, z, s * 0.9, 0, 0.43, 1, 1] as const;
      const C = [X, HH + 0.006, 0, s * 0.9, 0, 0.43, 0, 0] as const;
      const D = [X, -HH - fan * 0.5, 0, s * 0.9, 0, 0.43, 1, 0] as const;
      for (const q of [A, B, C, C, B, D] as P8[]) v(q);
      // pastki yon
      for (let q = 0; q < NX; q++) {
        const a = q * 8;
        const b = a + 8;
        const fx = (o: number) => P[o] + s * fan * (P[o + 6] ** 3);
        const g = (o: number, up: boolean) => (up ? ([P[o], -HH, P[o + 2], 0, -0.9, 0.43, P[o + 6], 1] as const) : ([fx(o), -HH - fan * 0.5, 0, 0, -0.9, 0.43, P[o + 6], 0] as const));
        for (const w of [g(a, true), g(b, true), g(a, false), g(a, false), g(b, true), g(b, false)] as P8[]) v(w);
      }
    });
    this.blkN = V.length / 8;
    gl.bindBuffer(gl.ARRAY_BUFFER, this.blk);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(V), gl.STATIC_DRAW);
  }

  /* ───────── Chizish ───────── */
  private camX() {
    const c = (n: number) => (this.two ? 0 : n % 2 ? 0.5 : -0.5);
    const t = this.turn;
    if (this.op < 1) {
      const e = ease(this.op);
      return -0.5 + (c(this.n) + 0.5) * e;
    }
    if (!t) return c(this.n);
    const p = clamp(t.p, 0, 1);
    return c(t.from) + (c(t.to) - c(t.from)) * p;
  }
  private fit() {
    const W = this.cv.clientWidth;
    const H = this.cv.clientHeight;
    const b = this.o.box();
    const w = b.r - b.l;
    const h = b.b - b.t;
    this.two = w > h * 1.18;
    const s = Math.sin(TILT);
    const c = Math.cos(TILT);
    const zt = THICK * 0.55;
    const lo = DIST - HH * s - zt * c;
    const hi = DIST + HH * s - zt * c;
    const yt = (HH * c + zt * s) / hi;
    const yb = (-HH * c + zt * s) / lo;
    const S = Math.min((w * lo) / (this.two ? 2.1 : 1), h / (yt - yb));
    this.view = { S, X: (b.l + b.r) / 2, Y: b.t + S * yt + (h - S * (yt - yb)) / 2, W, H };
  }
  private bind(b: WebGLBuffer) {
    const gl = this.gl;
    gl.bindBuffer(gl.ARRAY_BUFFER, b);
    gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 32, 0);
    gl.vertexAttribPointer(1, 3, gl.FLOAT, false, 32, 12);
    gl.vertexAttribPointer(2, 2, gl.FLOAT, false, 32, 24);
  }
  private tex(u: string, has: string, unit: number, n: number) {
    const gl = this.gl;
    const t = this.tx.get(n);
    gl.activeTexture(gl.TEXTURE0 + unit);
    gl.bindTexture(gl.TEXTURE_2D, t ? t.t : null);
    gl.uniform1i(this.pr.u[u], unit);
    gl.uniform1f(this.pr.u[has], t ? 1 : 0);
    if (t) t.at = performance.now();
  }

  private frame = (now: number) => {
    if (this.dead) return;
    this.raf = requestAnimationFrame(this.frame);
    if (document.hidden) return;
    const busy = !!this.turn || this.touch.size > 0 || this.opening;
    if (this.drew) this.cost += (Math.min(2000, now - this.beat) - this.cost) * 0.3;
    this.drew = false;
    this.beat = now;
    const rest = Math.max(calm.level ? 90 : 40, this.cost > 50 ? this.cost * 4 : 0);
    if (!busy && !this.dirty && (this.o.calm || calm.level === 2 || now - this.last < rest)) {
      this.moving = false;
      this.idle();
      return;
    }
    const gap = Math.min(this.moving ? 1 : 0.034, (now - (this.last || now - 16)) / 1000);
    this.moving = busy;
    // bitta kadr tutilib qolsa harakat sakramaydi, qurilma doim sekin bo'lsa haqiqiy vaqtga ergashadi
    if (busy) this.pace += (gap - this.pace) * 0.3;
    let dt = Math.min(gap, Math.max(0.034, this.pace * 1.4));
    this.last = now;
    this.dirty = false;
    for (; dt > 0.0001; dt -= 0.02) this.step(Math.min(dt, 0.02));
    this.draw(now / 1000);
    this.drew = true;
    if (!busy) this.idle();
  };
  /** Bo'sh vaqtda qo'shni sahifalar tayyorlab qo'yiladi */
  private idle() {
    const m = this.need().find((n) => !this.tx.has(n));
    if (m) this.load(m);
  }
  /** Muqovani ochish */
  open() {
    if (this.op >= 1 || this.opening) return;
    if (this.o.calm) {
      this.op = 1;
      this.dirty = true;
      this.o.onOpen();
      return;
    }
    this.opening = true;
    this.o.onOpening();
    this.o.onTurn(0.55);
  }
  get closed() {
    return this.op < 1;
  }
  private step(dt: number) {
    if (this.opening) {
      this.op = Math.min(1, this.op + dt / 1.55);
      if (this.op >= 1) {
        this.opening = false;
        this.dirty = true;
        this.o.onOpen();
      }
    }
    const t = this.turn;
    if (!t || t.goal === null) return;
    const w = t.flip ? 9.5 : 13;
    t.v += (w * w * (t.goal - t.p) - 2 * w * t.v) * dt;
    t.p += t.v * dt;
    if (Math.abs(t.goal - t.p) < 0.0016 && Math.abs(t.v) < 0.03) this.finish();
  }
  private finish() {
    const t = this.turn;
    if (!t) return;
    this.turn = null;
    this.dirty = true;
    if (t.goal === 1) {
      this.n = t.to;
      this.o.onPage(this.n);
      const q = this.queue.shift();
      if (q !== undefined) this.go(q);
    }
  }

  private draw(sec: number) {
    const gl = this.gl;
    this.fit();
    const v = this.view;
    const dpr = Math.min(3, devicePixelRatio || 1);
    const w = Math.round(v.W * dpr);
    const h = Math.round(v.H * dpr);
    if (this.cv.width !== w || this.cv.height !== h) {
      this.cv.width = w;
      this.cv.height = h;
    }
    const t = this.turn;
    const flip = t?.flip ? t : null;
    const fwd = flip ? flip.to > flip.from : true;
    const k0 = spread(this.n);
    const k1 = flip ? spread(flip.to) : k0;
    const [lo, hi] = fwd ? [k0, k1] : [k1, k0];
    const p = flip ? clamp(flip.p, 0, 1) : 0;
    if (flip) {
      // ag'darilayotgan varaq ostida ko'rinadigan sahifalar
      const m = [2 * lo + 2, 2 * hi + 1, 2 * lo + 1, 2 * hi + 2].find((n) => n <= PAGES && !this.tx.has(n));
      if (m) this.load(m);
    }
    // varaq uchi barmoq ortidan yuradi
    const a = Math.acos(1 - 2 * p) / Math.PI;
    const tt = flip ? (fwd ? a : 1 - a) : 0;
    this.statics(lo);
    const right = 2 * lo + 1;
    const left = flip ? 2 * hi + 2 : 2 * lo + 2;

    const fl = this.o.calm ? 0 : 0.026 * n1(sec * 2.1) + 0.02 * n1(sec * 6.3 + 9) + 0.01 * n1(sec * 15 + 3);
    const cx = this.camX();
    const lp = this.o.lamp(this.two);
    const L = [cx + lp[0] + (this.o.calm ? 0 : 0.012 * n1(sec * 5.1)), lp[1], lp[2] + (this.o.calm ? 0 : 0.015 * n1(sec * 4.3 + 7))];
    // yopiq kitobning ustki yarmi (muqova va o'qilgan varaqlar) umurtqa atrofida aylanadi
    const eo = ease(this.op);
    const phi = (1 - eo) * Math.PI;
    const ROT = [Math.cos(phi), Math.sin(phi), THICK / 2];
    const still = [1, 0, 0];
    const lift = flip ? Math.sin(Math.PI * tt) : 0;

    gl.disable(gl.CULL_FACE);
    gl.enableVertexAttribArray(0);
    gl.enableVertexAttribArray(1);
    gl.enableVertexAttribArray(2);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, this.ib);
    const caster = !!flip || (this.op < 1 && this.op > 0);
    if (caster) {
      if (flip) {
        this.sheet(lo, tt, flip.grab);
        for (let i = 0; i < this.data.length; i += 8) this.data[i + 2] += 0.004;
        gl.bindBuffer(gl.ARRAY_BUFFER, this.vb);
        gl.bufferData(gl.ARRAY_BUFFER, this.data, gl.DYNAMIC_DRAW);
      }
      gl.bindFramebuffer(gl.FRAMEBUFFER, this.fb);
      gl.viewport(0, 0, 256, 200);
      gl.disable(gl.DEPTH_TEST);
      gl.disable(gl.BLEND);
      gl.clearColor(0, 0, 0, 0);
      gl.clear(gl.COLOR_BUFFER_BIT);
      gl.useProgram(this.ps.p);
      gl.uniform3fv(this.ps.u.L, L);
      gl.uniform3fv(this.ps.u.R, flip ? still : ROT);
      gl.uniform1f(this.ps.u.z0, THICK * (flip ? 0.5 : 0.9));
      this.bind(flip ? this.vb : this.stat[0]);
      gl.drawElements(gl.TRIANGLES, this.ic, gl.UNSIGNED_SHORT, 0);
      gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    }
    gl.viewport(0, 0, w, h);
    gl.clearColor(0, 0, 0, 0);
    gl.enable(gl.DEPTH_TEST);
    gl.depthFunc(gl.LEQUAL);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    const u = this.pr.u;
    gl.useProgram(this.pr.p);
    const S = v.S * this.zoom * (0.88 + 0.12 * ease(this.op));
    const X = v.X + this.pan.x;
    const Y = v.Y + this.pan.y;
    gl.uniform4f(u.A, (2 * S) / v.W, (2 * S) / v.H, (2 * X) / v.W - 1, 1 - (2 * Y) / v.H);
    gl.uniform4f(u.B, Math.sin(TILT), Math.cos(TILT), DIST, 0);
    gl.uniform1f(u.cx, cx);
    gl.uniform3fv(u.L, L);
    const e = 1 + fl;
    gl.uniform3f(u.K, 1.62 * e, 1.23 * e, 0.8 * e);
    gl.uniform3f(u.am, 0.2, 0.185, 0.19);
    gl.uniform3f(u.eye, cx, -DIST * Math.sin(TILT), DIST * Math.cos(TILT));
    gl.uniform1f(u.dim, 1);
    gl.activeTexture(gl.TEXTURE2);
    gl.bindTexture(gl.TEXTURE_2D, this.st);
    gl.uniform1i(u.S, 2);
    const slab = Math.sin(phi);
    gl.uniform2f(u.sr, flip ? 0.012 + 0.07 * lift : 0.02 + 0.07 * slab, flip ? Math.min(1, lift * 4) : caster ? Math.min(1, slab * 3) : 0);
    gl.uniform3fv(u.R, still);
    // stol soyasi, muqova
    this.bind(this.quad);
    gl.depthMask(false);
    gl.uniform1i(u.kind, 3);
    gl.uniform2f(u.bx, -1.04, Math.max(0.02, 1.04 * Math.cos(phi)));
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    gl.uniform1i(u.kind, 2);
    gl.uniform1f(u.has, 0);
    gl.uniform2f(u.bx, -1, 0);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    gl.uniform2f(u.bx, 1, 0);
    if (this.op >= 1) gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    gl.depthMask(true);
    const [tr, tl] = this.th(lo);
    /** kitobning bir yarmi: varaqlar taxlami va ustidagi sahifa */
    const half = (rt: boolean) => {
      this.bind(this.blk);
      gl.uniform1i(u.kind, 1);
      gl.uniform1f(u.thick, rt ? tr : tl);
      gl.drawArrays(gl.TRIANGLES, rt ? 0 : this.blkN / 2, this.blkN / 2);
      gl.uniform1i(u.kind, 0);
      this.tex("T", "has", 0, rt ? right : left);
      gl.uniform1f(u.left, rt ? 0 : 1);
      this.bind(this.stat[rt ? 0 : 1]);
      gl.drawElements(gl.TRIANGLES, this.ic, gl.UNSIGNED_SHORT, 0);
    };
    half(false);
    if (this.op < 1) {
      gl.uniform3fv(u.R, ROT);
      gl.uniform1i(u.kind, 2);
      gl.activeTexture(gl.TEXTURE0);
      gl.bindTexture(gl.TEXTURE_2D, this.cover);
      gl.uniform1i(u.T, 0);
      gl.uniform1f(u.has, this.cover ? 1 : 0);
      this.bind(this.quad);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
      const k = u.sr;
      gl.uniform2f(k, 0.02, 0);
    }
    if (this.op > 0) half(true);
    gl.uniform3fv(u.R, still);
    if (this.op < 1 && slab > 0.01) {
      // umurtqa charmi: ikki muqovani bog'laydi
      const x1 = 0.091 * slab;
      const z1 = THICK / 2 - 0.091 * Math.cos(phi);
      const h = 0.795;
      gl.bindBuffer(gl.ARRAY_BUFFER, this.spine);
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([0, -h, -0.006, -0.6, 0, 0.8, 0, 0, x1, -h, z1, -0.6, 0, 0.8, 1, 0, 0, h, -0.006, -0.6, 0, 0.8, 0, 1, x1, h, z1, -0.6, 0, 0.8, 1, 1]), gl.DYNAMIC_DRAW);
      this.bind(this.spine);
      gl.uniform1i(u.kind, 2);
      gl.uniform1f(u.has, 0);
      gl.uniform2f(u.bx, 1, 0);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    }
    if (flip) {
      gl.uniform1i(u.kind, 4);
      this.tex("T", "has", 0, 2 * lo + 2);
      this.tex("T2", "has2", 1, 2 * hi + 1);
      this.bind(this.vb);
      gl.drawElements(gl.TRIANGLES, this.ic, gl.UNSIGNED_SHORT, 0);
    }
  }

  /* ───────── Harakat ───────── */
  private start(to: number, grab = 0.8): Turn | null {
    if (to < 1 || to > PAGES || to === this.n) return null;
    const flip = spread(to) !== spread(this.n);
    this.load(to);
    const two = to % 2 ? to + 1 : to - 1;
    if (this.two || !flip) this.load(two);
    return { from: this.n, to, flip, p: 0, v: 0, goal: null, grab };
  }
  private stepTo(dir: 1 | -1) {
    if (!this.two) return this.n + dir;
    const o = 2 * spread(this.n) + 1;
    return o + 2 * dir;
  }
  next = () => this.move(1);
  prev = () => this.move(-1);
  private move(dir: 1 | -1) {
    if (this.op < 1) return this.open();
    if (this.turn) {
      // tez-tez bosilsa navbat bilan varaqlanadi
      const at = this.queue.length ? this.queue[this.queue.length - 1] : this.turn.to;
      if (this.queue.length < 3 && at + dir >= 1 && at + dir <= PAGES) this.queue.push(at + dir * (this.two ? 2 : 1));
      return;
    }
    this.go(this.stepTo(dir));
  }
  go(n: number) {
    if (this.op < 1 && !this.opening) this.open();
    this.reset();
    n = clamp(Math.round(n), 1, PAGES);
    if (this.turn) this.finish();
    const t = this.start(n);
    if (!t) return;
    this.turn = t;
    t.goal = 1;
    t.v = t.flip ? 1.2 : 2;
    if (t.flip) this.o.onTurn(0.8);
  }
  reset() {
    this.zoom = 1;
    this.pan = { x: 0, y: 0 };
    this.dirty = true;
    this.o.onZoom?.(1);
  }
  redraw() {
    this.dirty = true;
  }

  /* ───────── Barmoq ───────── */
  private touch = new Map<number, { x: number; y: number }>();
  private g: { x: number; y: number; t: number; far: number; dir: 0 | 1 | -1; vx: number; lx: number; lt: number; z0: number; d0: number; p0: { x: number; y: number }; m0: { x: number; y: number }; many: boolean } | null = null;
  private tapAt = { t: 0, x: 0, y: 0 };
  private tapT = 0;

  private limit() {
    const v = this.view;
    const mx = Math.max(0, ((this.zoom - 1) * v.W) / 2);
    const my = Math.max(0, ((this.zoom - 1) * v.H) / 2);
    // markazga nisbatan suriladi
    this.pan.x = clamp(this.pan.x, -mx, mx);
    this.pan.y = clamp(this.pan.y, -my * 1.1 + (this.view.H / 2 - this.view.Y) * (this.zoom - 1), my * 1.1 + (this.view.H / 2 - this.view.Y) * (this.zoom - 1));
  }
  private setZoom(z: number, mx: number, my: number) {
    z = clamp(z, 1, 2.6);
    const k = z / this.zoom;
    const v = this.view;
    this.pan.x = mx - v.X - (mx - v.X - this.pan.x) * k;
    this.pan.y = my - v.Y - (my - v.Y - this.pan.y) * k;
    this.zoom = z;
    if (z === 1) this.pan = { x: 0, y: 0 };
    this.limit();
    this.dirty = true;
    this.o.onZoom?.(z);
  }
  private sharp() {
    if (this.zoom > 1.2) this.load(this.n, Math.min(1.7, this.q * 1.7));
  }
  private listen() {
    const c = this.cv;
    c.addEventListener("pointerdown", this.down);
    c.addEventListener("pointermove", this.moveP);
    c.addEventListener("pointerup", this.up);
    c.addEventListener("pointercancel", this.up);
    c.addEventListener("wheel", this.wheel, { passive: false });
  }
  private pos(e: { clientX: number; clientY: number }) {
    const r = this.cv.getBoundingClientRect();
    return { x: e.clientX - r.left, y: e.clientY - r.top };
  }
  private down = (e: PointerEvent) => {
    if (e.button) return;
    const p = this.pos(e);
    if (e.timeStamp - this.tapAt.t < 300) clearTimeout(this.tapT);
    this.touch.set(e.pointerId, p);
    try {
      this.cv.setPointerCapture(e.pointerId);
    } catch {
      /* ko'rsatkich allaqachon qo'yib yuborilgan */
    }
    if (this.touch.size === 1) {
      if (this.turn && this.turn.goal !== null) {
        // harakatdagi varaq o'z joyiga tushadi
        this.queue = [];
        this.finish();
      }
      this.g = { ...p, t: performance.now(), far: 0, dir: 0, vx: 0, lx: p.x, lt: performance.now(), z0: this.zoom, d0: 0, p0: { ...this.pan }, m0: p, many: false };
    } else if (this.touch.size === 2 && this.g) {
      const [a, b] = [...this.touch.values()];
      this.g.many = true;
      this.g.d0 = Math.hypot(a.x - b.x, a.y - b.y);
      this.g.z0 = this.zoom;
      this.g.m0 = { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 };
      if (this.turn) this.turn.goal = 0;
    }
  };
  private moveP = (e: PointerEvent) => {
    if (!this.touch.has(e.pointerId) || !this.g || this.op < 1) return;
    const p = this.pos(e);
    this.touch.set(e.pointerId, p);
    const g = this.g;
    if (g.many) {
      if (this.touch.size < 2) return;
      const [a, b] = [...this.touch.values()];
      const m = { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 };
      this.pan.x += m.x - g.m0.x;
      this.pan.y += m.y - g.m0.y;
      g.m0 = m;
      this.setZoom((g.z0 * Math.hypot(a.x - b.x, a.y - b.y)) / (g.d0 || 1), m.x, m.y);
      return;
    }
    const dx = p.x - g.x;
    const dy = p.y - g.y;
    g.far = Math.max(g.far, Math.hypot(dx, dy));
    if (this.zoom > 1.02) {
      this.pan.x = g.p0.x + dx;
      this.pan.y = g.p0.y + dy;
      this.limit();
      this.dirty = true;
      return;
    }
    const now = performance.now();
    if (now > g.lt) {
      g.vx = g.vx * 0.6 + ((p.x - g.lx) / (now - g.lt)) * 0.4;
      g.lx = p.x;
      g.lt = now;
    }
    const dir = dx > 0 ? 1 : -1; // o'ngga surish — keyingi sahifa
    if (!g.dir && Math.abs(dx) < 9) return;
    if (dir !== g.dir) {
      g.dir = dir;
      this.turn = this.start(this.stepTo(dir), clamp(p.y / this.view.H, 0, 1));
    }
    if (this.turn) {
      const pw = this.pageW() * (this.two ? 1.7 : 1);
      this.turn.p = clamp((Math.abs(dx) - 9) / pw, 0, 1);
    }
    this.dirty = true;
  };
  private pageW() {
    return (this.view.S / DIST) * 0.94;
  }
  private up = (e: PointerEvent) => {
    if (!this.touch.delete(e.pointerId) || !this.g) return;
    const g = this.g;
    if (this.touch.size) return;
    this.g = null;
    this.dirty = true;
    if (this.op < 1) {
      if (e.type === "pointerup") this.open();
      return;
    }
    if (g.many) {
      if (this.zoom < 1.08) this.reset();
      else this.sharp();
      return;
    }
    const t = this.turn;
    if (t && g.dir) {
      const v = (g.vx * 1000 * g.dir) / this.pageW();
      const ok = e.type === "pointerup" && (t.p > 0.42 || v > 0.7) && v > -0.5;
      t.v = clamp(v, -4, 6);
      t.goal = ok ? 1 : 0;
      if (ok && t.flip) this.o.onTurn(clamp(0.45 + v * 0.12, 0.4, 1));
      return;
    }
    if (g.far > 9 || e.type !== "pointerup") {
      if (this.zoom > 1.02) this.sharp();
      return;
    }
    // ikki marta bosish — yaqinlashtirish
    const now = e.timeStamp;
    const p = this.pos(e);
    if (now - this.tapAt.t < 330 && Math.hypot(p.x - this.tapAt.x, p.y - this.tapAt.y) < 30) {
      this.tapAt.t = 0;
      if (this.zoom > 1.05) this.reset();
      else {
        this.setZoom(1.75, p.x, p.y);
        this.sharp();
      }
      return;
    }
    this.tapAt = { t: now, ...p };
    const z = p.x / this.view.W;
    const zone = z < 0.14 ? "l" : z > 0.86 ? "r" : "c";
    clearTimeout(this.tapT);
    this.tapT = window.setTimeout(() => !this.dead && this.o.onTap(this.zoom > 1.02 ? "c" : zone), zone === "c" ? 280 : 0);
  };
  private wheelAt = 0;
  private wheel = (e: WheelEvent) => {
    e.preventDefault();
    if (e.ctrlKey) {
      const p = this.pos(e);
      this.setZoom(this.zoom * Math.exp(-e.deltaY / 300), p.x, p.y);
      return;
    }
    if (this.zoom > 1.02) {
      this.pan.x -= e.deltaX;
      this.pan.y -= e.deltaY;
      this.limit();
      this.dirty = true;
      return;
    }
    const now = performance.now();
    const d = Math.abs(e.deltaX) > Math.abs(e.deltaY) ? -e.deltaX : e.deltaY;
    if (this.op < 1) return this.open();
    if (Math.abs(d) < 12 || now - this.wheelAt < 420) return;
    this.wheelAt = now;
    this.move(d > 0 ? 1 : -1);
  };

  destroy() {
    this.dead = true;
    cancelAnimationFrame(this.raf);
    const c = this.cv;
    c.removeEventListener("pointerdown", this.down);
    c.removeEventListener("pointermove", this.moveP);
    c.removeEventListener("pointerup", this.up);
    c.removeEventListener("pointercancel", this.up);
    c.removeEventListener("wheel", this.wheel);
    this.gl.getExtension("WEBGL_lose_context")?.loseContext();
  }
}
