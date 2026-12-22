/* ==========================================================================
   light.js　招牌字的光影

   把 <h1 class="sign"> 裡的字變成掛在牆上的立體字：
   白天依太陽角度投影，入夜後改由字的背後透光。
   換字只要改 index.html，這個檔案不用動。想調顏色、厚度、緯度請看 main.js。
   ========================================================================== */
(() => {
  'use strict';

  /* ---------- 顏色：在 OKLab 裡混色，日夜交替時才不會發灰 ---------- */
  const toLinear = v => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
  const toGamma = v => (v <= 0.0031308 ? v * 12.92 : 1.055 * v ** (1 / 2.4) - 0.055);
  const hexToLinear = hex => [1, 3, 5].map(i => toLinear(parseInt(hex.slice(i, i + 2), 16) / 255));
  const linearToCss = rgb => `rgb(${rgb.map(v => Math.round(toGamma(v) * 255)).join(' ')})`;

  const linearToLab = ([r, g, b]) => {
    const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
    const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
    const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
    return [
      0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
      1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
      0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s,
    ];
  };
  const labToLinear = ([L, a, b]) => {
    const l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3;
    const m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3;
    const s = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3;
    return [
      4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
      -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
      -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s,
    ].map(v => Math.min(1, Math.max(0, v)));
  };
  const blend = (a, b, t) => labToLinear(a.map((v, i) => v + (b[i] - v) * t));
  const clamp01 = v => Math.min(1, Math.max(0, v));

  /* ---------- 太陽：以朝南的牆計算，x 向右為東，y 向下，z 朝向觀看者 ---------- */
  function sunAt(hour, latitude, declination) {
    const rad = Math.PI / 180;
    const H = (hour - 12) * 15 * rad, p = latitude * rad, d = declination * rad;
    return {
      x: -Math.cos(d) * Math.sin(H),
      up: Math.cos(p) * Math.cos(d) * Math.cos(H) + Math.sin(p) * Math.sin(d),
      z: Math.max(0.12, Math.sin(p) * Math.cos(d) * Math.cos(H) - Math.cos(p) * Math.sin(d)),
    };
  }

  /* ---------- 著色器 ---------- */
  const VERTEX = `#version 300 es
in vec2 a; void main(){ gl_Position = vec4(a, 0., 1.); }`;

  const FRAGMENT = `#version 300 es
precision highp float; precision highp sampler2D;
const float MARGIN = 40.;     // 距離場外圍至少留這麼寬
uniform sampler2D uField;   // 每一點到字緣的距離，字內為負
uniform sampler2D uSoft;    // 字形的三種模糊，用來算接觸陰影與背光
uniform vec2 uSize, uEye;   // 畫布大小、觀看位置（CSS 像素）
uniform vec4 uBox;          // 距離場涵蓋的範圍：左、上、寬、高
uniform float uDpr, uDepth, uEm, uFar, uSun, uLamp;
uniform vec3 uLight, uWall, uShade, uGlow;
out vec4 color;

float field(vec2 p){
  float out_ = length(p - clamp(p, uBox.xy, uBox.xy + uBox.zw));
  return out_ > 0. ? MARGIN + out_ : texture(uField, (p - uBox.xy) / uBox.zw).r;
}
float hash(vec2 p){ p = fract(p * vec2(.1031, .1030)); p += dot(p, p.yx + 33.33); return fract((p.x + p.y) * p.x); }
float value(vec2 p){
  vec2 i = floor(p), f = fract(p); f = f*f*f*(f*(f*6. - 15.) + 10.);
  return mix(mix(hash(i), hash(i + vec2(1,0)), f.x), mix(hash(i + vec2(0,1)), hash(i + vec2(1,1)), f.x), f.y);
}
// 灰泥牆面的起伏
float plaster(vec2 p){
  return value(p/190.)*9. + value(p*vec2(1.,1.7)/70. + 7.)*3.2 + value(p/23. + 3.)*.7 + value(p/5.)*.16;
}
// 從牆上高度 z0 的一點往太陽走，看途中有沒有被字擋住；離字越遠，影子邊緣越柔。
// 距離場知道離字還有多遠，空曠處可以大步跳過，只在邊緣附近放慢
float umbra(vec2 p, float z0, vec2 k){
  float slope = max(length(k), 1e-3), reach = slope * (uDepth - z0);
  if (field(p) > reach + 8.) return 0.;
  float stride = max(reach / 100., 1.5), t = hash(gl_FragCoord.xy) * stride, s = 0.;
  for (int i = 0; i < 110; i++) {
    if (t > reach || s > .995) break;
    float r = .7 + t / slope * .075, q = field(p + k / slope * t);
    s = max(s, 1. - smoothstep(-r, r, q));
    t += max(stride, q - r - 1.);
  }
  return s;
}

void main(){
  vec2 p = vec2(gl_FragCoord.x, uSize.y * uDpr - gl_FragCoord.y) / uDpr;
  vec2 k = uLight.xy / uLight.z;             // 每深一單位，影子移動多少
  vec2 v = (p - uEye) / uFar;                // 每深一單位，視線移動多少
  float grain = 1. - smoothstep(uSize.y - 170., uSize.y - 6., p.y);  // 畫布底部淡成純牆色，和下一段接起來
  float d0 = field(p), px = 1. / uDpr;
  float face = clamp(.5 - d0 * uDpr, 0., 1.);

  // 沿著視線往牆面走，途中可能先碰到字的側面；cover 是側面遮住這個像素的比例
  float slant = max(length(v), 1e-3), travel = slant * uDepth, hit = travel, cover = 0.;
  vec2 dir = v / slant;
  if (face < 1. && d0 < travel + 2.) {
    float t = min(px, travel), a = 0., low = 1e3; bool inside = false;
    for (int i = 0; i < 36; i++) {
      float q = field(p + dir * t);
      if (q < low) { low = q; if (!inside) hit = t; }
      if (q < 0.) inside = true; else if (!inside) a = t;
      if (low < -.5 * px || t >= travel) break;
      t = min(t + max(abs(q), travel / 32.), travel);
    }
    cover = clamp(.5 - low * uDpr, 0., 1.) * min(travel * uDpr, 1.);
    if (inside) for (int i = 0; i < 5; i++) { float m = (a + hit) * .5; if (field(p + dir * m) < 0.) hit = m; else a = m; }
  }
  vec3 c = vec3(0.);

  if (cover < 1.) {                          // 牆面
    vec2 w = p + v * uDepth;
    vec3 soft = texture(uSoft, w / uSize).rgb;
    float s = uSun > 0. ? umbra(w, 0., k) : 0.;
    float h = plaster(w);
    vec2 g = vec2(plaster(w + vec2(1,0)) - h, plaster(w + vec2(0,1)) - h);
    float rake = dot(g, normalize(k + 1e-5)) * min(length(k), 2.4) * .10;
    float near = clamp(soft.r * .55 + soft.g * .75, 0., 1.);
    vec3 lit = uWall * (1. - max(rake, -.02) * uSun * grain);
    c = mix(lit * (1. - .16 * near * grain), uShade * (1. - .22 * near), s * uSun * grain);
    c += uGlow * (soft.r * .90 + soft.g * .72 + soft.b * .34) * uLamp * (1. - rake * .6) * grain;
  }

  if (cover > 0.) {                          // 字的側面
    vec2 w = p + dir * hit; float up = min(hit / travel, 1.), z = uDepth * (1. - up);   // up：由正面 0 到牆面 1
    vec2 e = vec2(max(2., uEm * .011), 0.);
    vec2 n = vec2(field(w + e.xy) - field(w - e.xy), field(w + e.yx) - field(w - e.yx));
    n /= max(length(n), 1e-4);
    float turn = dot(n, uLight.xy), lit = min(turn * smoothstep(.02, .24, turn) / max(uLight.z, .2), 1.6);
    lit = lit > 0. ? lit * (1. - umbra(w + n * 2.4, z, k)) * uSun : 0.;
    vec3 wallside = uShade * mix(.88, .58, up) * (1. - .45 * min(lit, 1.)) + uWall * (lit * .75 + up * .10 * uSun);
    wallside += uGlow * uLamp * .34 * pow(up, 2.2);
    c = mix(c, wallside, cover);
  }

  if (face > 0.) {
    vec2 q = vec2(field(p + vec2(1,0)) - field(p - vec2(1,0)), field(p + vec2(0,1)) - field(p - vec2(0,1)));
    q /= max(length(q), 1e-4);
    float rim = smoothstep(-max(uEm * .006, 1.), 0., d0);
    float turn = max(dot(normalize(vec3(q * rim * .9, 1.)), uLight), 0.) / max(uLight.z, .2);
    vec3 white = min(uWall * 1.10, vec3(1.));
    vec3 day = mix(uShade * 1.12, white, clamp(turn, 0., 1.) * uSun + (1. - uSun) * .82);
    vec3 f = mix(day * (1. + .03 * (1. - 2. * p.y / uSize.y)), uShade * 1.25, uLamp);
    c = mix(c, f, face);
  }

  vec3 over = max(c - .95, 0.); c = min(c, .95) + over / (1. + over * 6.);   // 燈光過亮處柔和收頂
  vec3 s = mix(c * 12.92, 1.055 * pow(max(c, 0.), vec3(1. / 2.4)) - .055, step(.0031308, c));
  color = vec4(s + (hash(gl_FragCoord.xy + 17.) - .5) / 180. * grain, 1.);
}`;

  /* ---------- 字形 → 距離場（Felzenszwalb 演算法，保留次像素精度） ---------- */
  function distanceField(alpha, w, h, unit) {
    const FAR = 1e20, count = w * h;
    const outer = new Float64Array(count), inner = new Float64Array(count);
    for (let i = 0; i < count; i++) {
      const d = 0.5 - alpha[i];
      outer[i] = alpha[i] === 0 ? FAR : d > 0 ? d * d : 0;
      inner[i] = alpha[i] === 1 ? FAR : d < 0 ? d * d : 0;
    }
    const n = Math.max(w, h), f = new Float64Array(n), z = new Float64Array(n + 1), v = new Uint16Array(n);
    const pass = (grid, start, step, len) => {
      for (let q = 0; q < len; q++) f[q] = grid[start + q * step];
      let k = 0; v[0] = 0; z[0] = -FAR; z[1] = FAR;
      for (let q = 1; q < len; q++) {
        let s;
        do { const r = v[k]; s = (f[q] - f[r] + q * q - r * r) / (q - r) / 2; } while (s <= z[k] && --k > -1);
        k++; v[k] = q; z[k] = s; z[k + 1] = FAR;
      }
      k = 0;
      for (let q = 0; q < len; q++) {
        while (z[k + 1] < q) k++;
        const r = v[k]; grid[start + q * step] = f[r] + (q - r) * (q - r);
      }
    };
    for (const grid of [outer, inner]) {
      for (let x = 0; x < w; x++) pass(grid, x, w, h);
      for (let y = 0; y < h; y++) pass(grid, y * w, 1, w);
    }
    const raw = new Float32Array(count), out = new Float32Array(count);
    for (let i = 0; i < count; i++) raw[i] = (Math.sqrt(outer[i]) - Math.sqrt(inner[i])) * unit;
    // 3×3 平滑，消掉斜線與曲線上不到一個像素的抖動
    for (let y = 0; y < h; y++) {
      const up = Math.max(0, y - 1) * w, mid = y * w, down = Math.min(h - 1, y + 1) * w;
      for (let x = 0; x < w; x++) {
        const l = Math.max(0, x - 1), r = Math.min(w - 1, x + 1);
        out[mid + x] = (raw[up + l] + raw[up + r] + raw[down + l] + raw[down + r]
          + 2 * (raw[up + x] + raw[down + x] + raw[mid + l] + raw[mid + r]) + 4 * raw[mid + x]) / 16;
      }
    }
    return out;
  }

  /* 三次方框模糊，結果接近高斯模糊 */
  function blur(src, w, h, radius) {
    const r = Math.max(1, Math.round(radius)), a = Float32Array.from(src), b = new Float32Array(a.length);
    const pass = (from, to, len, lines, step, stride) => {
      for (let j = 0; j < lines; j++) {
        const o = j * stride; let sum = 0;
        for (let i = -r; i <= r; i++) sum += from[o + Math.min(len - 1, Math.max(0, i)) * step];
        for (let i = 0; i < len; i++) {
          to[o + i * step] = sum / (2 * r + 1);
          sum += from[o + Math.min(len - 1, i + r + 1) * step] - from[o + Math.max(0, i - r) * step];
        }
      }
    };
    for (let n = 0; n < 3; n++) { pass(a, b, w, h, 1, w); pass(b, a, h, w, w, 1); }
    return a;
  }

  /* ==========================================================================
     對外介面：createLight({ canvas, sign, config }) → { start, setTime, sweepTo, sunTimes }
     ========================================================================== */
  function createLight({ canvas, sign, config }) {
    const root = document.documentElement;
    const calm = matchMedia('(prefers-reduced-motion: reduce)');
    const sky = config.sky.map(s => ({
      at: s.at, night: !!s.night,
      wall: linearToLab(hexToLinear(s.wall)), shade: linearToLab(hexToLinear(s.shade)),
    }));
    const glow = hexToLinear(config.glow);
    const themeColor = document.querySelector('meta[name="theme-color"]');

    /* ----- 某個時刻的所有光線參數 ----- */
    function lightAt(hour) {
      let i = sky.findIndex(s => s.at >= hour);
      if (i < 0) i = sky.length - 1;
      if (i === 0) i = 1;
      const a = sky[i - 1], b = sky[i], t = clamp01((hour - a.at) / (b.at - a.at));
      const sun = sunAt(hour, config.latitude, config.season);
      return {
        wall: blend(a.wall, b.wall, t), shade: blend(a.shade, b.shade, t), sun,
        strength: clamp01((sun.up - 0.01) / 0.09),
        lamp: a.night && b.night ? 1 : a.night ? 1 - t : b.night ? t : 0,
        night: t < 0.5 ? a.night : b.night,
      };
    }

    /* ----- 把光線交給整頁的 CSS：牆色、影色、影子方向 ----- */
    function paintPage(L) {
      const wall = linearToCss(L.wall);
      root.style.setProperty('--wall', wall);
      root.style.setProperty('--shade', linearToCss(L.shade));
      root.style.setProperty('--sun', L.strength.toFixed(3));
      root.style.setProperty('--sun-x', (-L.sun.x / L.sun.z).toFixed(3));
      root.style.setProperty('--sun-y', (Math.max(L.sun.up, 0) / L.sun.z).toFixed(3));
      root.dataset.sky = L.night ? 'night' : 'day';
      if (themeColor) themeColor.content = wall;
    }

    /* ----- 招牌排字：兩三個中文字走對角線，其餘排成一行並自動縮放 ----- */
    const text = sign.textContent.trim();
    const parts = text.match(/[\u3400-\u9fff\uf900-\ufaff]|[^\s\u3400-\u9fff\uf900-\ufaff]+/gu) || [text];
    const cjk = parts.every(s => /^[\u3400-\u9fff\uf900-\ufaff]$/.test(s));
    const layout = sign.dataset.layout || (cjk && (parts.length === 2 || parts.length === 3) ? 'diagonal' : 'row');
    const hero = canvas.parentElement;
    sign.setAttribute('aria-label', text);
    hero.dataset.sign = layout;
    hero.style.setProperty('--n', parts.length);
    sign.replaceChildren(...parts.map((s, i) => {
      const el = document.createElement('span');
      el.textContent = s; el.setAttribute('aria-hidden', 'true'); el.style.setProperty('--i', i);
      return el;
    }));
    const glyphs = [...sign.children];

    function fitRow() {
      if (layout !== 'row') return;
      sign.style.setProperty('--fit', '100px');
      const width = glyphs.at(-1).getBoundingClientRect().right - glyphs[0].getBoundingClientRect().left;
      sign.style.setProperty('--fit', `${Math.min(100 * hero.clientWidth * 0.84 / width, sign.clientHeight * 0.92)}px`);
    }

    /* ----- WebGL ----- */
    let gl, program, uniforms, textures = [], size = { w: 0, h: 0 }, field = null, em = 0, quality = 1, ready = false;

    function setup() {
      gl = canvas.getContext('webgl2', { antialias: false, alpha: false, powerPreference: 'low-power' });
      if (!gl) return false;
      textures = [];
      const compile = (type, src) => {
        const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
        if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
        return s;
      };
      program = gl.createProgram();
      gl.attachShader(program, compile(gl.VERTEX_SHADER, VERTEX));
      gl.attachShader(program, compile(gl.FRAGMENT_SHADER, FRAGMENT));
      gl.linkProgram(program); gl.useProgram(program);
      gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
      const a = gl.getAttribLocation(program, 'a');
      gl.enableVertexAttribArray(a); gl.vertexAttribPointer(a, 2, gl.FLOAT, false, 0, 0);
      uniforms = new Proxy({}, { get: (t, n) => (n in t ? t[n] : (t[n] = gl.getUniformLocation(program, n))) });
      return true;
    }

    function texture(unit, internal, format, w, h, data) {
      gl.activeTexture(gl.TEXTURE0 + unit);
      gl.bindTexture(gl.TEXTURE_2D, textures[unit] ??= gl.createTexture());
      gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
      gl.texImage2D(gl.TEXTURE_2D, 0, internal, w, h, 0, format, gl.FLOAT, data);
      for (const [key, val] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR],
        [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, key, val);
    }

    /* 把畫面上的字描到畫布，算出距離場與模糊，交給顯示卡 */
    function trace() {
      fitRow();
      const box = canvas.getBoundingClientRect();
      size = { w: box.width, h: box.height };
      const style = getComputedStyle(sign); em = parseFloat(style.fontSize);

      const places = glyphs.map(el => el.getBoundingClientRect());
      // 把 area 範圍內的字描成透明度
      const stencil = (area, scale) => {
        const w = Math.max(1, Math.round(area.w * scale)), h = Math.max(1, Math.round(area.h * scale));
        const c = document.createElement('canvas'); c.width = w; c.height = h;
        const x = c.getContext('2d', { willReadFrequently: true });
        x.scale(w / area.w, h / area.h); x.translate(-area.x, -area.y);
        x.font = `${style.fontWeight} ${em}px ${style.fontFamily}`;
        x.textAlign = 'center';
        glyphs.forEach((el, i) => {
          const r = places[i], m = x.measureText(el.textContent);
          const up = m.fontBoundingBoxAscent, down = m.fontBoundingBoxDescent;
          x.fillText(el.textContent, r.left - box.left + r.width / 2, r.top - box.top + (r.height - up - down) / 2 + up);
        });
        const px = x.getImageData(0, 0, w, h).data, alpha = new Float32Array(w * h);
        for (let i = 0; i < alpha.length; i++) alpha[i] = px[i * 4 + 3] / 255;
        return { w, h, alpha };
      };

      // 距離場只算招牌周圍，省下來的運算拿去提高解析度
      const pad = 40 + em * 0.12;
      const x0 = Math.min(...places.map(r => r.left)) - box.left - pad, x1 = Math.max(...places.map(r => r.right)) - box.left + pad;
      const y0 = Math.min(...places.map(r => r.top)) - box.top - pad, y1 = Math.max(...places.map(r => r.bottom)) - box.top + pad;
      field = { x: x0, y: y0, w: x1 - x0, h: y1 - y0 };
      const scale = Math.min(2, Math.max(1, devicePixelRatio || 1), Math.sqrt(1.5e6 / (field.w * field.h)));
      const fine = stencil(field, scale);
      texture(0, gl.R16F, gl.RED, fine.w, fine.h, distanceField(fine.alpha, fine.w, fine.h, 1 / scale));

      // 模糊不需要細節，用很小的圖算整片牆
      const low = Math.min(0.3, 420 / Math.max(size.w, size.h));
      const coarse = stencil({ x: 0, y: 0, w: size.w, h: size.h }, low), unit = em * low;
      const layers = [0.022, 0.07, 0.22].map(r => blur(coarse.alpha, coarse.w, coarse.h, unit * r));
      const packed = new Float32Array(coarse.w * coarse.h * 4);
      for (let i = 0; i < coarse.alpha.length; i++) for (let j = 0; j < 3; j++) packed[i * 4 + j] = layers[j][i];
      texture(1, gl.RGBA16F, gl.RGBA, coarse.w, coarse.h, packed);
      gl.uniform1i(uniforms.uField, 0); gl.uniform1i(uniforms.uSoft, 1);
    }

    function draw(L) {
      // 超大螢幕最多畫六百五十萬個像素，再多肉眼看不出差別，只會變慢
      const dpr = Math.min(devicePixelRatio || 1, 2, Math.sqrt(6.5e6 / (size.w * size.h))) * quality;
      const w = Math.round(size.w * dpr), h = Math.round(size.h * dpr);
      if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; gl.viewport(0, 0, w, h); }
      const { sun } = L, up = Math.max(sun.up, 0), len = Math.hypot(sun.x, up, sun.z);
      gl.uniform2f(uniforms.uSize, size.w, size.h);
      gl.uniform2f(uniforms.uEye, size.w / 2 + eye.x, innerHeight / 2 + eye.y);
      gl.uniform1f(uniforms.uDpr, w / size.w);
      gl.uniform1f(uniforms.uEm, em);
      gl.uniform1f(uniforms.uDepth, em * config.depth);
      gl.uniform1f(uniforms.uFar, Math.max(size.w, size.h) * 1.5);
      gl.uniform1f(uniforms.uSun, L.strength);
      gl.uniform1f(uniforms.uLamp, L.lamp);
      gl.uniform4f(uniforms.uBox, field.x, field.y, field.w, field.h);
      gl.uniform3f(uniforms.uLight, sun.x / len, -up / len, sun.z / len);
      gl.uniform3fv(uniforms.uWall, L.wall);
      gl.uniform3fv(uniforms.uShade, L.shade);
      gl.uniform3fv(uniforms.uGlow, glow);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    }

    /* ----- 動畫：時間與視角都緩緩追上目標，停下來就不再重畫 ----- */
    const eye = { x: 0, y: 0, tx: 0, ty: 0 };
    let hour = 12, target = 12, sweep = null, frame = 0, last = 0, pace = 16, onTime = () => {};

    function step(now) {
      frame = 0;
      const dt = Math.min(64, now - last || 16); last = now;
      if (sweep) {
        const t = clamp01((now - sweep.start) / sweep.length), e = 1 - (1 - t) ** 3;
        hour = sweep.from + (sweep.to - sweep.from) * e;
        if (t === 1) sweep = null;
      } else {
        hour += (target - hour) * (calm.matches ? 1 : 1 - Math.exp(-dt / 70));
        if (Math.abs(target - hour) < 0.002) hour = target;
      }
      const ease = calm.matches ? 1 : 1 - Math.exp(-dt / 160);
      eye.x += (eye.tx - eye.x) * ease; eye.y += (eye.ty - eye.y) * ease;
      const moving = sweep || hour !== target || Math.hypot(eye.tx - eye.x, eye.ty - eye.y) > 0.6;

      // 跟不上時先降低解析度，靜止後再補一張清晰的
      pace += (dt - pace) * 0.15;
      if (moving && pace > 30 && quality > 0.5) { quality = Math.max(0.5, quality - 0.25); pace = 16; }
      if (!moving && quality < 1) quality = 1;

      const L = lightAt(hour);
      paintPage(L);
      if (ready) draw(L);
      if (moving) wake();
    }
    function wake() { if (!frame) { if (!last || performance.now() - last > 100) last = performance.now() - 16; frame = requestAnimationFrame(step); } }

    const inView = () => canvas.getBoundingClientRect().bottom > 0;
    addEventListener('scroll', () => { if (ready && inView()) { eye.ty = scrollY * 0.9; wake(); } }, { passive: true });
    addEventListener('pointermove', e => {
      if (e.pointerType !== 'mouse' || calm.matches || !ready || !inView()) return;
      eye.tx = (e.clientX - innerWidth / 2) * 0.55; eye.ty = scrollY * 0.9 + (e.clientY - innerHeight / 2) * 0.45; wake();
    }, { passive: true });

    let resizeTimer, seen = `${innerWidth}`;
    addEventListener('resize', () => {
      // 手機網址列收合只改變高度，不需要重算
      if (`${innerWidth}` === seen && matchMedia('(pointer: coarse)').matches) return;
      seen = `${innerWidth}`; clearTimeout(resizeTimer);
      resizeTimer = setTimeout(() => { if (ready) { trace(); wake(); } }, 120);
    });
    canvas.addEventListener('webglcontextlost', e => { e.preventDefault(); ready = false; root.classList.remove('is-lit'); });
    canvas.addEventListener('webglcontextrestored', () => start());

    async function start() {
      try {
        const style = getComputedStyle(sign);
        await document.fonts.load(`${style.fontWeight} 100px ${style.fontFamily}`, text);
        await document.fonts.ready;
        if (!setup()) return false;
        trace(); ready = true; wake();
        root.classList.add('is-lit');
        return true;
      } catch (err) {
        console.warn('招牌光影無法啟動，改用一般文字顯示：', err);
        return false;
      }
    }

    return {
      start,
      /* 直接看某個時刻；instant 為 true 時不做過場 */
      setTime(h, instant = false) { sweep = null; target = h; if (instant) hour = h; wake(); },
      /* 開場：讓太陽從 from 走到 to */
      sweepTo(to, from, length = 2600) {
        target = to;
        if (calm.matches) { hour = to; wake(); return; }
        hour = from; sweep = { from, to, start: performance.now(), length }; wake();
      },
      sunTimes() {
        const times = [];
        for (let h = 4; h <= 20; h += 1 / 60) {
          const a = sunAt(h, config.latitude, config.season).up, b = sunAt(h + 1 / 60, config.latitude, config.season).up;
          if (a <= 0 && b > 0) times[0] = h; if (a > 0 && b <= 0) times[1] = h;
        }
        return { rise: times[0], set: times[1] };
      },
    };
  }

  window.createLight = createLight;
})();
