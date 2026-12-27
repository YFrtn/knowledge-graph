"use strict";
/* Вид «Мозг»: те же заметки и связи, но на поверхности анатомической модели мозга.
   Каждый тип занимает свой участок коры, связанные заметки лежат рядом, связи идут внутри, как проводящие пути.
   Рисует WebGL2 под прозрачным #stage; подсветка, путь и противоречия рисуются поверх на #stage,
   а подписи лежат в #labels обычным текстом страницы: на холсте WebKit рисует буквы с размытыми краями.
   Приём: каждый кадр n.x / n.y = проекция узла, поэтому поиск, камера и клики основной страницы работают без изменений. */
/** @type {Brain} */
const BRAIN = {
  ready: false, yaw: -0.95, pitch: 0.12, tYaw: null, tPitch: null, lastTouch: 0, userView: false, place: new Map(), regs: [], dim: 1, t0: performance.now(),
  F: 5200, MIDY: 170,
  on(){ return this.ready && opt.shape === "brain"; },

  /* ---------- модель и WebGL ---------- */
  init(){
    if (!window.BRAIN_DATA) return;
    const D = window.BRAIN_DATA, raw = b => Uint8Array.from(atob(b), c => c.charCodeAt(0)).buffer;
    const q = new Int16Array(raw(D.pos)), P = new Float32Array(q.length); for (let i = 0; i < q.length; i++) P[i] = q[i] / D.scale;
    this.M = {P, N: new Int8Array(raw(D.nor)), ao: new Uint8Array(raw(D.ao)), reg: new Uint8Array(raw(D.reg)), idx: new Uint16Array(raw(D.idx)), slots: new Uint16Array(raw(D.slots)), names: D.names};
    this.cv = document.createElement("canvas"); this.cv.id = "brain"; canvas.before(this.cv);
    this.box = document.createElement("div"); this.box.id = "labels"; canvas.after(this.box); this.tags = new Map();
    this.cv.addEventListener("webglcontextlost", e => { e.preventDefault(); this.lost = true; });
    this.cv.addEventListener("webglcontextrestored", () => { this.lost = false; this.setupGL(); this.data(); changedFrame(); });
    this.ready = this.setupGL();
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) this.still = true;
    window.addEventListener("focus", () => changedFrame());
  },
  setupGL(){
    const gl = this.gl = this.cv.getContext("webgl2", {alpha: true, antialias: true, premultipliedAlpha: true, powerPreference: "low-power"});
    if (!gl) return false;
    const PROJ = `
      uniform mat3 uR; uniform vec4 uV; uniform vec2 uW; uniform float uF;
      vec3 rot(vec3 p){ return uR * p; }
      vec4 proj(vec3 r){ float k = uF / (uF - r.z); vec2 s = vec2(r.x, -r.y) * k * uV.z + uV.xy; return vec4(s.x / uW.x * 2. - 1., 1. - s.y / uW.y * 2., -r.z / 3000., 1.); }`;
    const prog = (vs, fs) => {
      const p = gl.createProgram();
      for (const [t, s] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]) {
        const sh = gl.createShader(t); gl.shaderSource(sh, "#version 300 es\nprecision highp float;\n" + s); gl.compileShader(sh);
        if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(sh)); gl.attachShader(p, sh);
      }
      gl.linkProgram(p); if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
      const u = {}; for (let i = 0; i < gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); i++) { const n = gl.getActiveUniform(p, i).name; u[n] = gl.getUniformLocation(p, n); }
      return {p, u};
    };
    // ткань: свет сверху-спереди, темные борозды, влажный блик, холодный контур по краю
    this.pShell = prog(PROJ + `
      layout(location=0) in vec3 aP; layout(location=1) in vec3 aN; layout(location=2) in float aO; layout(location=3) in float aG;
      out vec3 vN; out vec3 vP; out float vO; flat out float vG;
      void main(){ vec3 r = rot(aP); vN = uR * aN; vP = aP; vO = aO; vG = aG; gl_Position = proj(r); }`, `
      in vec3 vN; in vec3 vP; in float vO; flat in float vG; uniform float uSolid, uDim, uLight; out vec4 o;
      float h(vec3 p){ p = fract(p * .3183099 + .1); p *= 17.; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
      float ns(vec3 x){ vec3 i = floor(x), f = fract(x); f = f * f * (3. - 2. * f);
        return mix(mix(mix(h(i), h(i + vec3(1,0,0)), f.x), mix(h(i + vec3(0,1,0)), h(i + vec3(1,1,0)), f.x), f.y),
                   mix(mix(h(i + vec3(0,0,1)), h(i + vec3(1,0,1)), f.x), mix(h(i + vec3(0,1,1)), h(i + vec3(1,1,1)), f.x), f.y), f.z); }
      void main(){
        vec3 n = normalize(vN); if (n.z < 0.) n = -n;
        float ao = smoothstep(.20, .92, vO), fold = 1.;
        if (vG > .5 && vG < 1.5) { float w = sin((vP.y * .9 + vP.z * .35 + ns(vP * .012) * 26.) * .17); fold = .62 + .38 * smoothstep(-.75, .35, w); }
        ao *= fold;
        float t = ns(vP * .02) * .6 + ns(vP * .07) * .4;
        vec3 deep = vec3(.20, .055, .085), flesh = mix(vec3(.88, .62, .62), vec3(.97, .83, .79), t);
        vec3 L = normalize(vec3(-.45, .75, .6)), H = normalize(L + vec3(0, 0, 1));
        float d = max(dot(n, L), 0.) * .98 + max(dot(n, vec3(.7, -.1, .5)), 0.) * .30 + .13;
        vec3 c = mix(deep, flesh, ao) * d * mix(.55, 1., ao);
        c += vec3(1., .93, .9) * pow(max(dot(n, H), 0.), 42.) * .34 * ao;
        float rim = pow(1. - n.z, 2.6);
        vec3 holo = vec3(.52, .66, 1.) * (rim * (.35 + .65 * ao) * .95 + ao * .035);
        float a = clamp(mix(.10, .97, uSolid) + rim * .25 * (1. - uSolid), 0., 1.);
        c = c * mix(.06, .96, uSolid) + holo * mix(1., .42, uSolid);
        if (uLight > .5) { // светлый фон: свечение не видно, поэтому стекло с чернильным контуром и тенью в бороздах
          float ga = clamp(rim * (.40 + .5 * ao) + (1. - ao) * .20 + .05, 0., .9);
          vec3 ts = mix(vec3(.50, .24, .27), flesh, ao) * (.50 + d * .52) + vec3(1., .96, .94) * pow(max(dot(n, H), 0.), 42.) * .22 * ao;
          o = mix(vec4(vec3(.20, .29, .56) * ga, ga), vec4(ts * .98, .98), uSolid) * mix(.6, 1., uDim); return; }
        o = vec4(c * mix(.62, 1., uDim), a); }`);
    // «пыль» по вершинам модели: рисует извилины точками, как в ролике
    this.pDust = prog(PROJ + `
      layout(location=0) in vec3 aP; layout(location=1) in vec3 aN; layout(location=2) in float aO;
      uniform float uDpr, uSolid, uDim; out float vA;
      void main(){ vec3 r = rot(aP * 1.002); vec3 n = uR * aN; gl_Position = proj(r); float rim = pow(1. - abs(n.z), 1.5);
        vA = smoothstep(.35, 1., aO) * (.20 + .8 * rim) * mix(.85, .16, uSolid) * step(-.1, n.z) * mix(.45, 1., uDim);
        gl_PointSize = uDpr * clamp(1.15 * sqrt(uV.z / .38), 1., 2.6); }`, `
      in float vA; uniform float uLight; out vec4 o; void main(){ float d = length(gl_PointCoord - .5); float a = vA * smoothstep(.5, .2, d); o = uLight > .5 ? vec4(vec3(.20, .30, .60), 1.) * a * .7 : vec4(vec3(.72, .82, 1.) * a, 0.); }`);
    // связи: дуги через глубину мозга; импульс бежит по части из них
    this.pLink = prog(PROJ + `
      layout(location=0) in float aT; layout(location=1) in vec3 aA; layout(location=2) in vec3 aB; layout(location=3) in vec4 aC; layout(location=4) in float aH;
      uniform float uTime, uGain, uPulse, uLight; out vec4 vC;
      void main(){ vec3 m = (aA + aB) * .5; float d = distance(aA, aB); vec3 c = m * (1. - .85 * smoothstep(60., 1300., d));
        float t = aT, s = 1. - t; vec3 p = aA * s * s + c * 2. * s * t + aB * t * t; vec3 r = rot(p); gl_Position = proj(r);
        float near = .55 + .45 * smoothstep(-900., 900., r.z);
        float ph = fract(uTime * (.05 + .09 * fract(aH * 7.3)) + aH), x = ph * 1.5 - .25 - t;
        float pulse = uPulse * step(aH, .22) * (x > 0. ? exp(-x * 11.) : exp(x * 60.));
        vec3 col = uLight > .5 ? aC.rgb * .85 : aC.rgb * (.8 + pulse * 1.2) + vec3(pulse * .5);
        float al = aC.a * near * uGain * (1. + pulse * 9.); vC = vec4(col, 1.) * (uLight > .5 ? min(1., al * 1.5) : al); }`, `
      in vec4 vC; uniform float uLight; out vec4 o; void main(){ o = vec4(vC.rgb, vC.a * uLight); }`);
    // заметки
    this.pNode = prog(PROJ + `
      layout(location=0) in vec3 aP; layout(location=1) in vec3 aC; layout(location=2) in vec2 aS; layout(location=3) in vec3 aN;
      uniform float uDpr, uBack; out vec4 vC; out float vR;
      void main(){ vec3 r = rot(aP); gl_Position = proj(r); gl_Position.z -= .012; float f = (uR * aN).z;
        float a = aS.y * (uBack > .5 ? uBack * .16 : smoothstep(-.12, .25, f));
        float halo = 2.7; vR = 1. / halo; gl_PointSize = max(2. * aS.x * uDpr * halo, 3.); vC = vec4(aC, a); }`, `
      in vec4 vC; in float vR; uniform float uLight; out vec4 o;
      void main(){ float d = length(gl_PointCoord - .5) * 2.; if (d > 1. || vC.a < .004) discard;
        float w = fwidth(d), core = 1. - smoothstep(vR - w, vR + w, d), glow = pow(1. - d, 2.6) * .42;
        vec3 c = mix(vC.rgb, vec3(1.), core * .28 * (1. - d / vR)); float a = max(core, 0.); if (uLight > .5) { a += glow * .7 * (1. - core); o = vec4(vC.rgb, 1.) * a * vC.a; return; }
        o = vec4((c * core + vC.rgb * glow * (1. - core)) * vC.a, a * vC.a); }`);
    const buf = (data, target = gl.ARRAY_BUFFER) => { const b = gl.createBuffer(); gl.bindBuffer(target, b); if (data) gl.bufferData(target, data, gl.STATIC_DRAW); return b; };
    const at = (loc, b, n, type, norm, stride, off, div) => { gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, n, type, norm, stride || 0, off || 0); if (div) gl.vertexAttribDivisor(loc, div); };
    const M = this.M, G = new Uint8Array(M.reg.length), stem = M.names.length - 1;
    for (let i = 0; i < G.length; i++) G[i] = M.reg[i] === stem ? 2 : M.reg[i] === stem - 1 ? 1 : 0;
    this.vShell = gl.createVertexArray(); gl.bindVertexArray(this.vShell);
    at(0, buf(M.P), 3, gl.FLOAT, false); at(1, buf(M.N), 3, gl.BYTE, true); at(2, buf(M.ao), 1, gl.UNSIGNED_BYTE, true); at(3, buf(G), 1, gl.UNSIGNED_BYTE, false);
    buf(M.idx, gl.ELEMENT_ARRAY_BUFFER);
    const seg = 12; this.seg = seg; this.bLink = buf(null); this.vLink = gl.createVertexArray(); gl.bindVertexArray(this.vLink);
    at(0, buf(Float32Array.from({length: seg + 1}, (_, i) => i / seg)), 1, gl.FLOAT, false);
    at(1, this.bLink, 3, gl.FLOAT, false, 44, 0, 1); at(2, this.bLink, 3, gl.FLOAT, false, 44, 12, 1); at(3, this.bLink, 4, gl.FLOAT, false, 44, 24, 1); at(4, this.bLink, 1, gl.FLOAT, false, 44, 40, 1);
    this.bNode = buf(null); this.bFade = buf(null); this.vNode = gl.createVertexArray(); gl.bindVertexArray(this.vNode);
    at(0, this.bNode, 3, gl.FLOAT, false, 36, 0); at(1, this.bNode, 3, gl.FLOAT, false, 36, 12); at(3, this.bNode, 3, gl.FLOAT, false, 36, 24); at(2, this.bFade, 2, gl.FLOAT, false);
    gl.bindVertexArray(null);
    return true;
  },

  /* ---------- где какая заметка лежит ---------- */
  hash(s){ let h = 2166136261; for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); } h ^= h >>> 15; h = Math.imul(h, 2246822507); h ^= h >>> 13; return (h >>> 0) / 4294967296; },
  slotPos(k){ const i = this.M.slots[k] * 3, P = this.M.P; return [P[i], P[i + 1], P[i + 2]]; },
  layout(fresh){
    if (!this.ready || !RAW) return;
    if (fresh || !this.used) { this.place.clear(); this.used = null; this.terr = null; }
    const files = RAW.files.map(f => f.path).filter(isMd), K = this.M.slots.length, res = RAW.resolvedLinks || {};
    const nb = new Map(), link = (a, b) => { let l = nb.get(a); if (!l) nb.set(a, l = []); l.push(b); };
    for (const a in res) for (const b in res[a]) if (a !== b) { link(a, b); link(b, a); }
    const deg = id => (nb.get(id) || []).length, key = typeKey;
    const live = new Set(files); for (const [id, p] of this.place) if (!live.has(id)) { this.used[p.slot]--; this.place.delete(id); }
    if (!this.pos) { this.pos = new Float32Array(K * 3); for (let k = 0; k < K; k++) this.pos.set(this.slotPos(k), k * 3); this.reg = Uint8Array.from(this.M.slots, i => this.M.reg[i]); }
    const S = this.pos, cb = this.M.names.length - 2;
    const D = (a, b) => { const d = Math.hypot(S[a*3] - S[b*3], S[a*3+1] - S[b*3+1], S[a*3+2] - S[b*3+2]); return d + (S[a*3] * S[b*3] < 0 ? 420 : 0) + ((this.reg[a] === cb) !== (this.reg[b] === cb) ? 380 : 0); };
    if (!this.used) {
      // участки типов: площадь растёт медленнее числа заметок, чтобы один большой тип не занял весь мозг
      this.used = new Uint8Array(K);
      const cnt = {}; for (const p of files) cnt[key(p)] = (cnt[key(p)] || 0) + 1;
      const types = Object.keys(cnt).sort((a, b) => cnt[b] - cnt[a] || (a < b ? -1 : 1)), sum = types.reduce((s, t) => s + Math.pow(cnt[t], .6), 0) || 1;
      const quota = types.map(t => Math.max(Math.ceil(cnt[t] * 1.12) + 1, K * Math.pow(cnt[t], .6) / sum)), root = quota.map(Math.sqrt), seeds = [];
      types.forEach((t, i) => {
        let best = 0, bv = -1;
        if (!i) { let v = Infinity; for (let k = 0; k < K; k++) { const d = Math.hypot(S[k*3] + 520, S[k*3+1] - 380, S[k*3+2] + 330); if (d < v) { v = d; best = k; } } }
        else for (let k = 0; k < K; k++) { let v = Infinity; for (let j = 0; j < i && v > bv; j++) v = Math.min(v, D(k, seeds[j]) / (root[j] + root[i])); if (v > bv) { bv = v; best = k; } }
        seeds.push(best);
      });
      const n = types.length, cost = new Float32Array(K * n); let top = 0;
      for (let k = 0; k < K; k++) for (let i = 0; i < n; i++) { const c = D(k, seeds[i]) / root[i]; cost[k * n + i] = c; if (c > top) top = c; }
      const B = 8192, head = new Int32Array(B + 1).fill(-1), next = new Int32Array(K * n);
      for (let e = K * n - 1; e >= 0; e--) { const b = Math.floor(cost[e] / (top || 1) * B); next[e] = head[b]; head[b] = e; }
      const own = new Int16Array(K).fill(-1), left = quota.map(Math.ceil);
      for (let b = 0; b <= B; b++) for (let e = head[b]; e >= 0; e = next[e]) { const k = Math.floor(e / n), i = e % n; if (own[k] < 0 && left[i] > 0) { own[k] = i; left[i]--; } }
      this.terr = {}; types.forEach((t, i) => this.terr[t] = {seed: seeds[i], slots: [], n: cnt[t]});
      for (let k = 0; k < K; k++) if (own[k] >= 0) this.terr[types[own[k]]].slots.push(k);
      for (const t of types) { // ровно прореживаем участок под число заметок, ближние к центру вперёд
        const T = this.terr[t], need = Math.min(T.slots.length, Math.ceil(T.n * 1.08) + 1), all = T.slots.length, pickd = [];
        const mix = T.slots.slice().sort((a, b) => D(a, T.seed) - D(b, T.seed));
        for (let j = 0; j < need; j++) pickd.push(mix[Math.floor(j * all / need)]);
        T.free = pickd; T.rest = mix;
      }
    }
    const put = (id, k) => { this.used[k]++; const i = this.M.slots[k], j = this.used[k] - 1, lift = 1.006 - .03 * j, h = j ? 9 : 0;
      this.place.set(id, {slot: k, p: [S[k*3] * lift + (this.hash(id) - .5) * h, S[k*3+1] * lift + (this.hash(id + "y") - .5) * h, S[k*3+2] * lift + (this.hash(id + "z") - .5) * h], n: [this.M.N[i*3] / 127, this.M.N[i*3+1] / 127, this.M.N[i*3+2] / 127], reg: this.reg[k]}); };
    const todo = files.filter(p => !this.place.has(p)).sort((a, b) => deg(b) - deg(a) || (a < b ? -1 : 1));
    for (const id of todo) {
      const T = this.terr[key(id)]; let list = T ? T.free : null;
      if (!list || !list.length) list = T ? T.rest : null;
      if (!list || !list.length) { list = []; for (let k = 0; k < K; k += 7) list.push(k); }
      let x = 0, y = 0, z = 0, w = 0;
      for (const m of nb.get(id) || []) { const q = this.place.get(m); if (!q || key(m) !== key(id)) continue; const g = 1 / Math.sqrt(deg(m)); x += q.p[0] * g; y += q.p[1] * g; z += q.p[2] * g; w += g; }
      let bi = 0;
      if (w) { x /= w; y /= w; z /= w; let bd = Infinity; for (let i = 0; i < list.length; i++) { const k = list[i] * 3, d = (S[k]-x)**2 + (S[k+1]-y)**2 + (S[k+2]-z)**2 + this.used[list[i]] * 4e3; if (d < bd) { bd = d; bi = i; } } }
      else if (deg(id) > 8 && T && T.free.length > 12) bi = Math.floor(this.hash(id) * list.length * .7);
      put(id, list[bi]); if (T && list === T.free) list.splice(bi, 1);
    }
    // подписи участков
    const c = {}; for (const [id, p] of this.place) { const t = key(id), a = c[t] || (c[t] = [0, 0, 0, 0]); a[0] += p.p[0]; a[1] += p.p[1]; a[2] += p.p[2]; a[3]++; }
    const old = new Map(this.regs.map(r => [r.t, r]));
    for (const r of this.regs) if (!c[r.t] && r.el) r.el.remove();
    this.regs = Object.keys(c).sort((a, b) => c[b][3] - c[a][3]).slice(0, 22).map(t => { const a = c[t], m = [a[0] / a[3], a[1] / a[3], a[2] / a[3]];
      /** @type {any} */ let k = 0; let bd = Infinity;
      for (const [id, p] of this.place) if (key(id) === t) { const d = (p.p[0]-m[0])**2 + (p.p[1]-m[1])**2 + (p.p[2]-m[2])**2; if (d < bd) { bd = d; k = p; } }
      const mine = [...this.place].filter(([id]) => key(id) === t).map(e => e[1]), step = Math.max(1, Math.floor(mine.length / 24)), pts = [k].concat(mine.filter((_, i) => i % step === 0));
      return Object.assign(old.get(t) || {a: 0, lx: null, ly: null}, {t, n: a[3], p: k.p, nn: k.n, pts}); });
  },
  // узлы без своего файла (нет такой заметки, теги, вложения) лежат в глубине, рядом с теми, кто на них ссылается
  placeOf(n){
    const q = this.place.get(n.id); if (q) return q;
    let x = 0, y = 0, z = 0, w = 0; for (const id of Object.keys(n.reverse).concat(Object.keys(n.forward))) { const m = this.place.get(id); if (m) { x += m.p[0]; y += m.p[1]; z += m.p[2]; w++; } }
    const j = s => this.hash(n.id + s) - .5, k = w ? .84 / w : 0;
    return {p: [x * k + j("a") * (w ? 90 : 700), y * k + j("b") * (w ? 90 : 500), z * k + j("c") * (w ? 90 : 1100)], n: null, reg: -1};
  },
  rgb(c){ let m = this._rgb || (this._rgb = new Map()), v = m.get(c); if (v) return v; const x = this._cx || (this._cx = document.createElement("canvas").getContext("2d", {willReadFrequently: true}));
    x.fillStyle = "#888"; x.fillStyle = c; x.clearRect(0, 0, 1, 1); x.fillRect(0, 0, 1, 1); const d = x.getImageData(0, 0, 1, 1).data; v = [d[0] / 255, d[1] / 255, d[2] / 255];
    const lum = v[0] * .3 + v[1] * .59 + v[2] * .11; if (this.light) { if (lum > .46) v = v.map(a => a * .46 / lum); } // на светлом фоне наоборот: светлые цвета темнее
    else if (lum < .5) v = v.map(a => a + (1 - a) * (.5 - lum) * 1.15); // темные цвета типов не должны теряться на темном фоне
    m.set(c, v); return v; },
  css(c){ return "rgb(" + this.rgb(c).map(a => Math.round(a * 255)).join(",") + ")"; },
  colorOf(n){ if (n.color) return this.rgb(n.color); if (n.type === "" ) { const h = this.hash(n.id); return this.light ? [.30 + .10 * h, .38 + .08 * h, .66] : [.70 + .16 * h, .80 + .08 * h, 1]; } return this.rgb(fillColor(n)); },

  /* ---------- данные -> буферы ---------- */
  data(){
    if (!this.on() || !this.place.size || this.lost) return;
    const gl = this.gl, ns = R.nodes, A = new Float32Array(ns.length * 9);
    ns.forEach((n, i) => { const q = n.b = this.placeOf(n), c = this.colorOf(n), N = q.n || [0, 0, 0]; A.set(q.p, i * 9); A.set(c, i * 9 + 3); A.set(N, i * 9 + 6); n.c = c; });
    gl.bindBuffer(gl.ARRAY_BUFFER, this.bNode); gl.bufferData(gl.ARRAY_BUFFER, A, gl.DYNAMIC_DRAW);
    const ls = R.links.filter(l => !(l.source.reverse[l.target.id] && l.source.id < l.target.id)), L = new Float32Array(ls.length * 11);
    ls.forEach((l, i) => { const a = l.source, b = l.target, m = Math.max(a.weight, b.weight), al = Math.min(.55, 1.5 / Math.pow(m + 1, .42)), o = i * 11;
      L.set(a.b.p, o); L.set(b.b.p, o + 3); for (let j = 0; j < 3; j++) L[o + 6 + j] = .5 * (a.c[j] + b.c[j]); L[o + 9] = al; L[o + 10] = this.hash(a.id + b.id); });
    gl.bindBuffer(gl.ARRAY_BUFFER, this.bLink); gl.bufferData(gl.ARRAY_BUFFER, L, gl.DYNAMIC_DRAW); this.nLinks = ls.length;
    this.fades = new Float32Array(ns.length * 2); this.big = ns.slice().sort((a, b) => b.weight - a.weight);
    this.project();
  },

  /* ---------- камера ---------- */
  matrix(){ const a = Math.cos(this.yaw), b = Math.sin(this.yaw), c = Math.cos(this.pitch), d = Math.sin(this.pitch); return [a, 0, b, d * b, c, -d * a, -c * b, d, c * a]; }, // по строкам
  spin(p){ const m = this.m; return [m[0]*p[0] + m[1]*p[1] + m[2]*p[2], m[3]*p[0] + m[4]*p[1] + m[5]*p[2], m[6]*p[0] + m[7]*p[1] + m[8]*p[2]]; },
  flat(p){ const r = this.spin(p), k = this.F / (this.F - r[2]); return {x: r[0] * k, y: -r[1] * k, z: r[2]}; },
  project(){ this.m = this.matrix(); const m = this.m;
    for (const n of R.nodes) { if (!n.b) n.b = this.placeOf(n); const w = this.flat(n.b.p), q = n.b.n; n.x = w.x; n.y = w.y; n.front = q ? m[6]*q[0] + m[7]*q[1] + m[8]*q[2] : 0; } },
  touch(){ this.lastTouch = performance.now(); },
  face(p){ // повернуть мозг так, чтобы точка смотрела на нас
    const r = Math.hypot(...p) || 1; this.tPitch = Math.max(-1.25, Math.min(1.25, Math.asin(p[1] / r) * .85));
    const want = -Math.atan2(p[0], p[2]); let d = (want - this.yaw) % (2 * Math.PI); if (d > Math.PI) d -= 2 * Math.PI; if (d < -Math.PI) d += 2 * Math.PI; this.tYaw = this.yaw + d; this.touch(); },
  fitScale(){ return .84 * Math.min(freeArea().w / 2350, R.h / 1990); },
  fit(){ const f = freeArea(); this.userView = false; R.focusTo = null; R.autoFit = false; R.targetScale = this.fitScale(); if (!this.intro) { this.intro = true; R.scale = R.targetScale * .72; }
    R.zoomX = f.cx; R.zoomY = R.h / 2; R.panX = f.cx; R.panY = R.h / 2 - this.MIDY * R.scale; changedFrame(); },
  show(ns){ // показать группу найденных
    let x = 0, y = 0, z = 0; for (const n of ns) { const r = Math.hypot(...n.b.p) || 1; x += n.b.p[0] / r; y += n.b.p[1] / r; z += n.b.p[2] / r; }
    if (Math.hypot(x, y, z) / ns.length > .25) this.face([x, y, z]);
    this.fit(); },
  drag(d, dx, dy, e){
    this.touch(); this.tYaw = this.tPitch = null;
    if (e.shiftKey) { this.userView = true; R.focusTo = null; R.panX += dx - (d.lx || 0); R.panY += dy - (d.ly || 0); }
    else { const k = .0052 * Math.min(1, .45 / R.scale + .12); this.yaw += (dx - (d.lx || 0)) * k; this.pitch = Math.max(-1.45, Math.min(1.45, this.pitch + (dy - (d.ly || 0)) * k)); }
    d.lx = dx; d.ly = dy; },
  idleSpin(now){ return opt.brainSpin && !this.still && !down && this.tYaw === null && now - this.lastTouch > 2600 && !SEM.open && !R.hits && !R.confSel && now > TRAIL.beaconUntil && !this.userView && document.hasFocus(); },
  step(){
    const now = performance.now(), dt = Math.min(50, now - (this.last || now)); this.last = now;
    if (R.focusTo && R.focusTo !== this._f && R.focusTo.b) this.face(R.focusTo.b.p); this._f = R.focusTo;
    if (this.tYaw !== null) { const a = this.tYaw - this.yaw, b = this.tPitch - this.pitch; this.yaw += a * .11; this.pitch += b * .11; R.idle = 0; if (Math.abs(a) + Math.abs(b) < .002) this.tYaw = this.tPitch = null; }
    else if (this.idleSpin(now)) { this.yaw += dt * .00013; this.pitch += (.12 - this.pitch) * .01; if (R.hover) { R.hover = null; canvas.style.cursor = ""; showInfo(null); } }
    if (document.hasFocus() && !this.still && (opt.brainSpin || opt.brainPulse)) R.idle = 0;
    // спокойное вращение рисуем через кадр (30 в секунду), чтобы не греть Mac
    this.skip = now - this.lastTouch > 2600 && this.tYaw === null && !R.focusTo && !(this.skip);
    this.project(); },

  nodePx(n){ return opt.nodeSizeMultiplier * (1.25 + Math.min(6.5, .40 * Math.sqrt(n.weight))) * Math.pow(Math.max(R.scale, .05) / .38, .62); },
  pick(sx, sy){
    /** @type {GraphNode | null} */ let best = null; let bd = Infinity;
    for (const n of R.nodes) { if (n.b && n.b.n && n.front < .02) continue; const dx = n.x * R.scale + R.panX - sx, dy = n.y * R.scale + R.panY - sy, r = this.nodePx(n), d = Math.hypot(dx, dy) - r; if (d < 3.5 && d + (n.b && n.b.n ? 0 : 3) < bd) { bd = d + (n.b && n.b.n ? 0 : 3); best = n; } }
    return best; },

  /* ---------- кадр ---------- */
  draw(){
    if (this.skip && this.cv.width === canvas.width && this.cv.height === canvas.height) return;
    const gl = this.gl, s = R.scale, hl = highlightNode(), hits = R.hits; let animating = false;
    if (this.cv.width !== canvas.width || this.cv.height !== canvas.height) { this.cv.width = canvas.width; this.cv.height = canvas.height; }
    const focus = hl || hits; this.dim = smooth(this.dim, focus ? 0 : 1); if (Math.abs(this.dim - (focus ? 0 : 1)) > .01) animating = true;
    R.nodes.forEach((n, i) => {
      const near = hl ? (n === hl || n.forward[hl.id] || n.reverse[hl.id]) : (hits ? hits.has(n.id) : true), was = n.fade;
      n.fade = smooth(n.fade, near ? 1 : (hits ? .10 : .30)); if (Math.abs(was - n.fade) > .002) animating = true;
      this.fades[i * 2] = this.nodePx(n) * (focus && near && n.weight < 30 ? 1.5 : 1); this.fades[i * 2 + 1] = n.fade; });
    if (!this.lost && this.fades) {
      const m = this.m, M9 = [m[0], m[3], m[6], m[1], m[4], m[7], m[2], m[5], m[8]], time = (performance.now() - this.t0) / 1000, solid = opt.brainSolid;
      const use = p => { gl.useProgram(p.p); gl.uniformMatrix3fv(p.u.uR, false, M9); gl.uniform4f(p.u.uV, R.panX, R.panY, s, 0); gl.uniform2f(p.u.uW, R.w, R.h); gl.uniform1f(p.u.uF, this.F);
        for (const [k, v] of [["uSolid", solid], ["uDim", this.dim], ["uDpr", R.dpr], ["uTime", time], ["uLight", this.light ? 1 : 0]]) if (p.u[k]) gl.uniform1f(p.u[k], v); return p.u; };
      gl.viewport(0, 0, this.cv.width, this.cv.height); gl.clearColor(0, 0, 0, 0); gl.depthMask(true); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
      const links = gain => { const u = use(this.pLink); gl.uniform1f(u.uGain, gain * Math.min(1, Math.sqrt(1500 / (this.nLinks + 1))) * opt.lineSizeMultiplier * (.18 + .82 * this.dim)); gl.uniform1f(u.uPulse, opt.brainPulse && !this.still ? 1 : 0); gl.bindVertexArray(this.vLink); gl.drawArraysInstanced(gl.LINE_STRIP, 0, this.seg + 1, this.nLinks); };
      gl.bindBuffer(gl.ARRAY_BUFFER, this.bFade); gl.bufferData(gl.ARRAY_BUFFER, this.fades, gl.DYNAMIC_DRAW);
      const nodes = back => { const u = use(this.pNode); gl.uniform1f(u.uBack, back); gl.bindVertexArray(this.vNode); gl.drawArrays(gl.POINTS, 0, R.nodes.length); };
      gl.disable(gl.DEPTH_TEST); links(.62); nodes(1);
      gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.LEQUAL); use(this.pShell); gl.bindVertexArray(this.vShell);
      gl.colorMask(false, false, false, false); gl.drawElements(gl.TRIANGLES, this.M.idx.length, gl.UNSIGNED_SHORT, 0);
      gl.colorMask(true, true, true, true); gl.drawElements(gl.TRIANGLES, this.M.idx.length, gl.UNSIGNED_SHORT, 0);
      gl.depthMask(false); use(this.pDust); gl.drawArrays(gl.POINTS, 0, this.M.ao.length);
      gl.disable(gl.DEPTH_TEST); links(.20 * (.35 + .65 * solid)); gl.enable(gl.DEPTH_TEST); nodes(0); gl.bindVertexArray(null);
    }
    this.overlay(hl, hits) && (animating = true);
    if (animating) R.idle = 0;
  },
  // подпись заметки: элемент живет, пока подпись нужна; координаты на целых пикселях экрана, иначе буквы мылятся
  px(v){ return Math.round(v * R.dpr) / R.dpr; },
  tag(id, text, x, y, size, bold, a){
    let e = this.tags.get(id); if (!e) { e = document.createElement("div"); e.className = "nl"; this.box.append(e); this.tags.set(id, e); }
    const k = text + size + bold; if (e._k !== k) { e._k = k; e.textContent = text; e.style.font = `${bold ? 600 : 500} ${size}px/1.25 ${this.FONT}`; }
    e._f = this.frame; e.style.transform = `translate(${this.px(x)}px,${this.px(y)}px)`; e.style.opacity = a.toFixed(2); },
  textW(text, font){ const m = this._tw || (this._tw = new Map()), k = font + text; let w = m.get(k); if (w === undefined) { ctx.font = font; w = ctx.measureText(text).width; if (m.size > 4000) m.clear(); m.set(k, w); } return w; },
  FONT: "ui-sans-serif,-apple-system,BlinkMacSystemFont,system-ui,sans-serif",
  overlay(hl, hits){
    this.frame = (this.frame || 0) + 1;
    const s = R.scale, X = p => p.x * s + R.panX, Y = p => p.y * s + R.panY, FONT = this.FONT, now = performance.now(); let anim = false;
    ctx.setTransform(R.dpr, 0, 0, R.dpr, 0, 0); ctx.clearRect(0, 0, R.w, R.h);
    const see = n => !n.b.n || n.front > .02 ? 1 : .28;
    const arc = (a, b) => { const p = a.b.p, q = b.b.p, d = Math.hypot(p[0]-q[0], p[1]-q[1], p[2]-q[2]), t = Math.min(1, Math.max(0, (d - 60) / 1240)), k = (1 - .85 * t * t * (3 - 2 * t)) / 2, c = this.flat([(p[0]+q[0])*k, (p[1]+q[1])*k, (p[2]+q[2])*k]); ctx.moveTo(X(a), Y(a)); ctx.quadraticCurveTo(X(c), Y(c), X(b), Y(b)); };
    const ring = (n, add, w, col, a) => { ctx.globalAlpha = a; ctx.strokeStyle = col; ctx.lineWidth = w; ctx.beginPath(); ctx.arc(X(n), Y(n), this.nodePx(n) + add, 0, 7); ctx.stroke(); };
    const boxes = [], say = (n, a, size, force) => { let t = displayName(n.id); if (t.length > 46) t = t.slice(0, 45) + "…"; const w = this.textW(t, `${force ? 600 : 500} ${size}px ${FONT}`), x = X(n), y = Y(n) + this.nodePx(n) + 5, b = [x - w / 2 - 5, y - 2, x + w / 2 + 5, y + size * 1.25 + 2];
      if (!force && (b[2] < 0 || b[0] > R.w || b[3] < 0 || b[1] > R.h || boxes.some(o => o[0] < b[2] && o[2] > b[0] && o[1] < b[3] && o[3] > b[1]))) return false;
      boxes.push(b); this.tag(n.id, t, b[0], b[1], size, !!force, a); return true; };
    // связи выбранной заметки
    if (hl) { ctx.strokeStyle = R.colors.highlight; ctx.lineWidth = 1.2 * Math.min(2, opt.lineSizeMultiplier); const ids = new Set(Object.keys(hl.forward).concat(Object.keys(hl.reverse))); ctx.globalAlpha = ids.size > 150 ? .22 : ids.size > 40 ? .42 : .85; for (const id of ids) { const m = R.lookup[id]; if (m) { ctx.beginPath(); arc(hl, m); ctx.stroke(); } } }
    else if (hits && hits.size < 200) { ctx.strokeStyle = R.colors.highlight; ctx.lineWidth = 1; ctx.globalAlpha = .4; ctx.beginPath(); for (const id of hits) { const n = R.lookup[id]; if (n) for (const t in n.forward) if (hits.has(t)) arc(n, R.lookup[t]); } ctx.stroke(); }
    // противоречия
    if (opt.showConflicts) for (const c of CONFLICTS) { const open = confOpen(c), sel = R.confSel === c.note; if (!open && !opt.showResolvedConflicts) continue; const ns = [...new Set(c.between)].map(id => R.lookup[id]).filter(Boolean);
      ctx.save(); ctx.strokeStyle = open ? "#ef4444" : "#9ca3af"; ctx.lineWidth = sel ? 3 : 1.8; ctx.setLineDash([8, 6]); ctx.globalAlpha = sel ? 1 : focusAlpha(hl, ns); for (let i = 0; i < ns.length; i++) for (let j = i + 1; j < ns.length; j++) { ctx.beginPath(); arc(ns[i], ns[j]); ctx.stroke(); } ctx.restore();
      if (open) for (const n of ns) { const a = see(n), x = X(n) + this.nodePx(n) + 3, y = Y(n) - this.nodePx(n) - 3; ring(n, 2.5, 1.8, "#ef4444", a); ctx.fillStyle = "#ef4444"; ctx.beginPath(); ctx.arc(x, y, 6, 0, 7); ctx.fill(); ctx.fillStyle = "#fff"; ctx.font = `700 9px ${FONT}`; ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.fillText("!", x, y + .5); } }
    // путь
    const pts = TRAIL.ids.map(id => R.lookup[id]).filter(Boolean), beacon = now < TRAIL.beaconUntil;
    if (pts.length) { ctx.save(); ctx.globalAlpha = .55; ctx.strokeStyle = R.colors.highlight; ctx.lineWidth = 1.6; ctx.setLineDash([7, 6]); if (beacon) ctx.lineDashOffset = -now / 50; ctx.beginPath(); for (let i = 1; i < pts.length; i++) arc(pts[i - 1], pts[i]); ctx.stroke(); ctx.restore();
      pts.forEach((p, i) => ring(p, i === pts.length - 1 ? 5 : 3.5, i === pts.length - 1 ? 2.4 : 1.4, R.colors.highlight, (i === pts.length - 1 ? 1 : .6) * see(p)));
      if (beacon) { for (const o of [0, .5]) { const t = (now / 1300 + o) % 1; ring(pts[pts.length - 1], 8 + 60 * t, 2.5, R.colors.highlight, .8 * (1 - t)); } anim = true; } }
    if (R.semSel && SEM.open) { const t = (now % 1600) / 1600; ring(R.semSel, 6 + 26 * t, 2.4, R.colors.highlight, .9 * (1 - t)); ring(R.semSel, 4, 2.6, R.colors.highlight, 1); anim = true; }
    if (hits) for (const id of hits) { const n = R.lookup[id]; if (n && n !== R.semSel) ring(n, 3, 1.4, R.colors.highlight, .9 * see(n)); }
    // подписи заметок
    if (hl) { ring(hl, 3, 2, R.colors.circle, 1); say(hl, 1, 14, true); }
    if (R.semSel && R.semSel !== hl) say(R.semSel, 1, 14, true);
    if (TRAIL.last && R.lookup[TRAIL.last] && !hl && !hits && see(R.lookup[TRAIL.last]) === 1) say(R.lookup[TRAIL.last], .95, 13);
    if (hl && hl.weight <= 40) for (const id of new Set(Object.keys(hl.forward).concat(Object.keys(hl.reverse)))) { const n = R.lookup[id]; if (n) say(n, .9 * Math.max(.6, see(n)), 12.5); }
    else if (hits && !hl) { let k = 0; for (const id of hits) { const n = R.lookup[id]; if (n && k < 24 && see(n) === 1 && say(n, .92, 12.5)) k++; } }
    const ta = Math.min(1, Math.max(0, (Math.log2(s) + .55 - opt.textFadeMultiplier) * 1.4));
    if (ta > 0 && !hl && !hits) { let k = 0; const lim = Math.min(70, 16 + 40 * s); for (const n of this.big) { if (k >= lim) break; if (n.front < .15) continue; const x = X(n), y = Y(n); if (x < 0 || x > R.w || y < 0 || y > R.h) continue; if (say(n, ta * n.fade, 13)) k++; } }
    // названия участков по бокам, с выносками
    const fa = freeArea(), L = fa.cx - fa.w / 2 + 14, Rr = fa.cx + fa.w / 2 - 14, zoomed = s > this.fitScale() * 1.6, show = opt.brainLabels && !hl && !hits && !zoomed && fa.w > 560;
    const cols = {l: [], r: []}, edge = 925 * s;
    for (const r of this.regs) { let n = this.spin(r.nn);
      if (n[2] < .08) {
      /** @type {any} */ let b = null; let bz = .3; for (const q of r.pts) { const z = this.spin(q.n)[2]; if (z > bz) { bz = z; b = q; } } if (b) { r.p = b.p; r.nn = b.n; n = this.spin(b.n); } } // участок большой: переносим выноску на видимую часть
      const w = this.flat(r.p); r.sx = X(w); r.sy = Y(w); r.vis = show && n[2] > (r.vis ? .08 : .2) && !(opt.hiddenTypes || []).includes(r.t); if (r.vis) { const mid = R.panX; if (!r.side || (r.side === "l" ? r.sx > mid + 60 : r.sx < mid - 60)) r.side = r.sx < mid ? "l" : "r"; if (cols[r.side].length < 8) cols[r.side].push(r); else r.vis = false; } }
    for (const side of ["l", "r"]) { const c = cols[side].sort((a, b) => a.sy - b.sy), H = 44, y0 = R.panY - 640 * s; let y = -Infinity; c.forEach((r, i) => { r.ty = Math.max(r.sy - 10, y + H, y0); y = r.ty; }); const over = y - (R.panY + 900 * s); if (over > 0) { let b = Infinity; for (let i = c.length - 1; i >= 0; i--) { c[i].ty = Math.min(c[i].ty - (i === c.length - 1 ? over : 0), b - H); b = c[i].ty; } }
      for (const r of c) r.nw = Math.ceil(Math.max(this.textW(r.t, `600 13.5px ${FONT}`), this.textW(noteWord(r.n), `500 12px ${FONT}`))) + 14;
      const need = Math.min(185, Math.max(0, ...c.map(r => r.nw))) + 8; // колонка не шире своих подписей, чтобы не заходить на мозг
      for (const r of c) r.tx = side === "l" ? Math.max(L + need, R.panX - edge * 1.18) : Math.min(Rr - need, R.panX + edge * 1.18); }
    for (const r of this.regs) { r.a = smooth(r.a, r.vis ? 1 : 0, .88); if (r.a > .01 && r.a < .99) anim = true; if (r.a < .02) { r.lx = null; if (r.el) r.el.hidden = true; continue; }
      if (r.lx === null) { r.lx = r.tx; r.ly = r.ty; } r.lx = smooth(r.lx, r.tx, .86); r.ly = smooth(r.ly, r.ty, .86);
      const left = r.side === "l", c = this.css(opt.colorByType && typeColor(r.t) || (this.light ? "#4a63b5" : "#b9cbff"));
      ctx.globalAlpha = r.a * .5; ctx.strokeStyle = c; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(r.lx, r.ly + 8); ctx.lineTo(r.lx + (left ? 22 : -22), r.ly + 8); ctx.lineTo(r.sx, r.sy); ctx.stroke();
      ctx.globalAlpha = r.a; ctx.beginPath(); ctx.arc(r.sx, r.sy, 3.4, 0, 7); ctx.stroke();
      if (!r.el) { r.el = document.createElement("div"); r.el.append(document.createElement("b"), document.createElement("span")); this.box.append(r.el); }
      const e = r.el, k = r.t + r.n + c + r.side, room = Math.min(r.nw || 999, Math.floor(left ? r.lx - L : Rr - r.lx)), over = left ? r.lx > R.panX - edge : r.lx < R.panX + edge; e.hidden = false;
      if (e._k !== k) { e._k = k; e.className = "rl " + r.side; e.firstChild.textContent = r.t; e.lastChild.textContent = noteWord(r.n); e.lastChild.style.color = `color-mix(in srgb, ${c} 78%, ${this.light ? "black" : "white"})`; }
      if (Math.abs((e._w || 0) - room) > 1) { e._w = room; e.style.width = room + "px"; }
      if (e._o !== over) { e._o = over; e.style.background = over ? "color-mix(in srgb, var(--bg) 82%, transparent)" : ""; } // мозг приближен и заходит под подпись: подложка в цвет фона
      e.style.transform = `translate(${this.px(left ? r.lx - e._w : r.lx)}px,${this.px(r.ly - 1)}px)`; e.style.opacity = r.a > .985 ? 1 : r.a.toFixed(2); }
    for (const [id, e] of this.tags) if (e._f !== this.frame) { e.remove(); this.tags.delete(id); }
    ctx.globalAlpha = 1; return anim;
  },

  /* ---------- переключение ---------- */
  apply(){
    const on = this.on(); document.body.classList.toggle("brain", on); $("shape").disabled = !this.ready;
    this.theme(); $("brainBox").hidden = !on; $("forcesBox").hidden = on; if (this.cv) { this.cv.hidden = !on; this.box.hidden = !on; }
    if (on) { sim.alpha = 0; if (!this.place.size) this.layout(true); this.data(); }
    else { for (const n of R.nodes) { n.b = null; n.vx = n.vy = 0; } }
  },
  // тема: "auto" (как в системе), "light", "dark"; рамку окна под нее меняет приложение
  theme(){
    const light = this.light = opt.theme === "light" || (opt.theme !== "dark" && !matchMedia("(prefers-color-scheme: dark)").matches);
    document.documentElement.dataset.theme = light ? "light" : "dark"; readColors(); this._rgb = null; },
  setTheme(v, quiet){
    opt.theme = v; $("theme").value = v;
    if (!quiet) { saveOptions(); this.tellTheme(); }
    this.theme(); this.data(); changedFrame(); },
  tellTheme(){ native()?.postMessage({action: "theme", theme: opt.theme}); },
  toggle(v){ opt.shape = v || (opt.shape === "brain" ? "flat" : "brain"); saveOptions(); this.apply(); syncUI(); if (this.on()) this.fit(); else { sim.kick(1); fitView(true); R.autoFit = true; } changedFrame(); },
};
const focusAlpha = (hl, ns) => hl ? (ns.includes(hl) ? 1 : .2) : (R.confSel ? .25 : .9);
const noteWord = n => { const a = n % 10, b = n % 100; return n.toLocaleString("ru") + " " + (a === 1 && b !== 11 ? "заметка" : a >= 2 && a <= 4 && (b < 12 || b > 14) ? "заметки" : "заметок"); };
