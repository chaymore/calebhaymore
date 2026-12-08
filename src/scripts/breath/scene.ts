// WebGL view for /breath: painted plates with depth parallax, drifting mist,
// and the lights the player makes. Coordinates: y runs from -1 (bottom) to 1 (top),
// x from -aspect to aspect.

import * as THREE from 'three';

export interface Plate {
  id: string;
  label: string;
  /** Mist colour, linear-ish RGB 0–1. */
  mist: [number, number, number];
  /** Light colour for the motes in this plate. */
  glow: [number, number, number];
  /** How much the plate darkens behind the lights (0–1). */
  dusk: number;
}

export const PLATES: Plate[] = [
  { id: 'fog', label: 'Dawn', mist: [0.86, 0.84, 0.79], glow: [1.0, 0.8, 0.52], dusk: 0.3 },
  { id: 'salt', label: 'Salt', mist: [0.84, 0.83, 0.81], glow: [1.0, 0.8, 0.54], dusk: 0.32 },
  { id: 'dunes', label: 'Dusk', mist: [0.5, 0.47, 0.47], glow: [1.0, 0.76, 0.48], dusk: 0.4 },
  { id: 'night', label: 'Night', mist: [0.3, 0.27, 0.23], glow: [1.0, 0.8, 0.52], dusk: 0.45 },
];

const PLATE_VERT = /* glsl */ `
varying vec2 vScreen;
void main() {
  vScreen = position.xy;
  gl_Position = vec4(position.xy, 0.0, 1.0);
}`;

const PLATE_FRAG = /* glsl */ `
precision highp float;
varying vec2 vScreen;
uniform sampler2D uPlateA, uDepthA, uPlateB, uDepthB;
uniform float uMix, uAspect, uImgAspect, uTime, uPushA, uPushB, uDuskA, uDuskB, uFlash;
uniform vec3 uMistA, uMistB, uGlow;
uniform vec2 uLook;
uniform vec4 uLights[8];

float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float noise(vec2 p) {
  vec2 i = floor(p), f = fract(p);
  vec2 u = f * f * (3.0 - 2.0 * f);
  return mix(mix(hash(i), hash(i + vec2(1, 0)), u.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), u.x), u.y);
}
float fbm(vec2 p) {
  float v = 0.0, a = 0.5;
  for (int i = 0; i < 5; i++) { v += a * noise(p); p = p * 2.03 + 11.7; a *= 0.5; }
  return v;
}

// Screen point -> plate UV, with "cover" fit, a depth-aware dolly and parallax.
vec2 plateUV(vec2 s, sampler2D depthTex, float push) {
  vec2 uv = vec2(s.x * uAspect, s.y);
  float scale = max(uAspect / uImgAspect, 1.0);
  uv /= scale;
  uv = vec2(uv.x / uImgAspect, uv.y) * 0.5 + 0.5;
  vec2 focus = vec2(0.5, 0.5);
  float d = texture2D(depthTex, uv).r;
  float z = 1.0 + push * (0.05 + 0.14 * d);
  uv = focus + (uv - focus) / z;
  d = texture2D(depthTex, uv).r;
  uv += uLook * (d - 0.25) * 0.018;
  return clamp(uv, 0.001, 0.999);
}

vec3 shade(sampler2D plate, sampler2D depthTex, float push, float dusk, vec3 mist, out float depth) {
  vec2 uv = plateUV(vScreen, depthTex, push);
  depth = texture2D(depthTex, uv).r;
  vec3 col = texture2D(plate, uv).rgb;

  // Mist: two drifting layers, thickest near the horizon and far away.
  vec2 mp = vec2(uv.x * 3.0 + uTime * 0.012, uv.y * 7.0 - uTime * 0.004);
  float m = fbm(mp) * 0.65 + fbm(mp * 1.7 + vec2(-uTime * 0.02, 3.1)) * 0.35;
  float band = smoothstep(0.85, 0.0, abs(uv.y - 0.55) * 2.2);
  float amount = smoothstep(0.35, 0.9, m) * band * (1.0 - depth * 0.85) * 0.42;
  col = mix(col, mist, amount);

  // Light the ground around each mote. Near ground takes more light.
  vec3 lit = vec3(0.0);
  for (int i = 0; i < 8; i++) {
    vec4 L = uLights[i];
    if (L.z <= 0.0) continue;
    vec2 dv = vec2((vScreen.x - L.x / uAspect) * uAspect, vScreen.y - L.y);
    float f = exp(-dot(dv, dv) / (L.w * L.w));
    lit += uGlow * L.z * f;
  }
  lit = 1.0 - exp(-lit * 0.8);
  // Ground takes the light; the sky only gets a faint haze.
  float ground = smoothstep(0.05, 0.5, depth);
  col *= 1.0 - dusk * 0.4;
  col += col * lit * ground * (0.5 + dusk * 1.2) + lit * (ground * 0.05 + 0.025);
  return col;
}

void main() {
  float dA, dB;
  vec3 a = shade(uPlateA, uDepthA, uPushA, uDuskA, uMistA, dA);
  vec3 col = a;
  if (uMix > 0.001) {
    vec3 b = shade(uPlateB, uDepthB, uPushB, uDuskB, uMistB, dB);
    // A bank of mist rolls in, and the new place forms inside it: the far land first,
    // then the near ground, along a soft, broken edge. No double exposure.
    float n = fbm(vScreen * vec2(2.2, 3.4) + vec2(uTime * 0.03, 0.0));
    float key = 0.5 * mix(dA, dB, 0.5) + 0.5 * n;
    float front = uMix * 1.5 - 0.25;
    float reveal = smoothstep(key - 0.18, key + 0.18, front);
    col = mix(a, b, reveal);
    float veil = smoothstep(0.0, 0.5, uMix) * smoothstep(1.0, 0.5, uMix);
    vec3 mist = mix(uMistA, uMistB, uMix) * mix(1.0 - uDuskA * 0.4, 1.0 - uDuskB * 0.4, uMix);
    float body = 0.55 + 0.45 * fbm(vScreen * 1.6 + vec2(-uTime * 0.05, uTime * 0.01));
    col = mix(col, mist, veil * body * 0.82);
  }
  col += uGlow * uFlash * 0.05;

  // Vignette and fine grain, so flat areas never band.
  vec2 v = vScreen * vec2(0.9, 1.0);
  col *= mix(1.0, smoothstep(1.55, 0.35, length(v)), 0.55);
  float g = hash(vScreen * 917.0 + fract(uTime * 7.13)) - 0.5;
  col += g * 0.035;
  gl_FragColor = vec4(col, 1.0);
}`;

const POINT_VERT = /* glsl */ `
attribute float aSize;
attribute float aAlpha;
attribute vec3 aColor;
uniform float uAspect, uScale;
varying float vAlpha;
varying vec3 vColor;
void main() {
  vAlpha = aAlpha;
  vColor = aColor;
  gl_Position = vec4(position.x / uAspect, position.y, 0.0, 1.0);
  gl_PointSize = aSize * uScale;
}`;

const POINT_FRAG = /* glsl */ `
precision highp float;
varying float vAlpha;
varying vec3 vColor;
void main() {
  vec2 p = gl_PointCoord * 2.0 - 1.0;
  float r2 = dot(p, p);
  if (r2 > 1.0) discard;
  float halo = exp(-r2 * 5.0);
  float core = exp(-r2 * 38.0);
  vec3 c = vColor * halo * 0.7 + vec3(1.0, 0.97, 0.9) * core * 1.2;
  gl_FragColor = vec4(c * vAlpha, 1.0);
}`;

type Kind = 'dust' | 'mote' | 'star' | 'spark' | 'carrier';

interface Particle {
  kind: Kind;
  x: number;
  y: number;
  vx: number;
  vy: number;
  tx: number; // target
  ty: number;
  size: number;
  alpha: number;
  targetAlpha: number;
  age: number;
  life: number; // seconds; Infinity for persistent
  phase: number;
  state: 'rise' | 'hover' | 'gather' | 'fall' | 'fly' | 'rest';
  /** For stars: position as a share of the half-width, so resizing keeps them in view. */
  fx?: number;
  /** For carriers: where the climb starts. */
  ox?: number;
  oy?: number;
  /** For motes: the age at which the light lets go of its place and fades. */
  fadeAt?: number;
}

const MAX_POINTS = 900;

export class BreathScene {
  readonly canvas: HTMLCanvasElement;
  private renderer: THREE.WebGLRenderer;
  private camera = new THREE.Camera();
  private scene = new THREE.Scene();
  private plateMat: THREE.ShaderMaterial;
  private pointMat: THREE.ShaderMaterial;
  private pointGeo: THREE.BufferGeometry;
  private textures = new Map<string, { plate: THREE.Texture; depth: THREE.Texture }>();
  private particles: Particle[] = [];
  private aspect = 1;
  private time = 0;
  private last = performance.now();
  private raf = 0;
  private running = false;
  private current = 0;
  private next = -1;
  private mix = 0;
  private mixSpeed = 0;
  private pushA = 0;
  private pushB = 0;
  private flash = 0;
  private look = new THREE.Vector2();
  private lookTarget = new THREE.Vector2();
  private reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  /** Push-in speed per second (plate zooms over a few minutes). */
  pushRate = 1 / 150;

  constructor(canvas: HTMLCanvasElement) {
    this.canvas = canvas;
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: false, alpha: false, powerPreference: 'high-performance' });
    this.renderer.setClearColor(0x000000, 1);

    const lights = Array.from({ length: 8 }, () => new THREE.Vector4(0, 0, 0, 0.3));
    this.plateMat = new THREE.ShaderMaterial({
      vertexShader: PLATE_VERT,
      fragmentShader: PLATE_FRAG,
      depthTest: false,
      depthWrite: false,
      uniforms: {
        uPlateA: { value: null }, uDepthA: { value: null },
        uPlateB: { value: null }, uDepthB: { value: null },
        uMix: { value: 0 }, uAspect: { value: 1 }, uImgAspect: { value: 2752 / 1536 },
        uTime: { value: 0 }, uPushA: { value: 0 }, uPushB: { value: 0 },
        uDuskA: { value: 0 }, uDuskB: { value: 0 }, uFlash: { value: 0 },
        uMistA: { value: new THREE.Color() }, uMistB: { value: new THREE.Color() },
        uGlow: { value: new THREE.Color(1, 0.84, 0.6) },
        uLook: { value: this.look },
        uLights: { value: lights },
      },
    });
    const quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), this.plateMat);
    quad.frustumCulled = false;
    this.scene.add(quad);

    this.pointGeo = new THREE.BufferGeometry();
    this.pointGeo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(MAX_POINTS * 3), 3));
    this.pointGeo.setAttribute('aSize', new THREE.BufferAttribute(new Float32Array(MAX_POINTS), 1));
    this.pointGeo.setAttribute('aAlpha', new THREE.BufferAttribute(new Float32Array(MAX_POINTS), 1));
    this.pointGeo.setAttribute('aColor', new THREE.BufferAttribute(new Float32Array(MAX_POINTS * 3), 3));
    this.pointMat = new THREE.ShaderMaterial({
      vertexShader: POINT_VERT,
      fragmentShader: POINT_FRAG,
      transparent: true,
      depthTest: false,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
      uniforms: { uAspect: { value: 1 }, uScale: { value: 1 } },
    });
    const points = new THREE.Points(this.pointGeo, this.pointMat);
    points.frustumCulled = false;
    this.scene.add(points);

    this.seedDust();
    this.resize();
    window.addEventListener('resize', () => this.resize());
    window.addEventListener('pointermove', (e) => {
      this.lookTarget.set((e.clientX / window.innerWidth - 0.5) * 2, -(e.clientY / window.innerHeight - 0.5) * 2);
    });
  }

  async load(onProgress?: (share: number) => void): Promise<void> {
    const small = Math.max(window.innerWidth, window.innerHeight) * Math.min(window.devicePixelRatio, 2) < 1700;
    const loader = new THREE.TextureLoader();
    const get = (url: string) => loader.loadAsync(url);
    let done = 0;
    const total = PLATES.length * 2;
    const tick = () => onProgress?.(++done / total);
    await Promise.all(
      PLATES.map(async (plate) => {
        const [p, d] = await Promise.all([
          get(`/breath/img/${plate.id}${small ? '-sm' : ''}.webp`).then((t) => (tick(), t)),
          get(`/breath/img/${plate.id}-depth.webp`).then((t) => (tick(), t)),
        ]);
        p.colorSpace = THREE.NoColorSpace;
        for (const t of [p, d]) {
          t.minFilter = THREE.LinearFilter;
          t.generateMipmaps = false;
          t.wrapS = t.wrapT = THREE.ClampToEdgeWrapping;
        }
        this.textures.set(plate.id, { plate: p, depth: d });
      }),
    );
    this.setPlate(0);
  }

  setPlate(index: number): void {
    this.current = index;
    this.next = -1;
    this.mix = 0;
    this.pushA = 0;
    this.applyPlateUniforms();
  }

  /** Crossfade to another plate over `seconds`. */
  fadeTo(index: number, seconds = 10): void {
    if (index === this.current || index === this.next) return;
    this.next = index;
    this.mix = 0;
    this.pushB = 0;
    this.mixSpeed = 1 / seconds;
    this.applyPlateUniforms();
  }

  get plate(): Plate {
    return PLATES[this.next >= 0 && this.mix > 0.5 ? this.next : this.current];
  }

  private applyPlateUniforms(): void {
    const u = this.plateMat.uniforms;
    const a = PLATES[this.current];
    const ta = this.textures.get(a.id);
    if (ta) {
      u.uPlateA.value = ta.plate;
      u.uDepthA.value = ta.depth;
    }
    u.uMistA.value.setRGB(...a.mist);
    u.uDuskA.value = a.dusk;
    if (this.next >= 0) {
      const b = PLATES[this.next];
      const tb = this.textures.get(b.id);
      if (tb) {
        u.uPlateB.value = tb.plate;
        u.uDepthB.value = tb.depth;
      }
      u.uMistB.value.setRGB(...b.mist);
      u.uDuskB.value = b.dusk;
    }
  }

  start(): void {
    if (this.running) return;
    this.running = true;
    this.last = performance.now();
    const loop = (now: number) => {
      if (!this.running) return;
      const dt = Math.max(0, Math.min((now - this.last) / 1000, 0.1));
      this.last = now;
      this.update(dt);
      this.renderer.render(this.scene, this.camera);
      this.raf = requestAnimationFrame(loop);
    };
    this.raf = requestAnimationFrame(loop);
  }

  stop(): void {
    this.running = false;
    cancelAnimationFrame(this.raf);
  }

  private resize(): void {
    const w = window.innerWidth;
    const h = window.innerHeight;
    const dpr = Math.min(window.devicePixelRatio || 1, 1.75);
    this.renderer.setPixelRatio(dpr);
    this.renderer.setSize(w, h, false);
    this.aspect = w / h;
    this.plateMat.uniforms.uAspect.value = this.aspect;
    this.pointMat.uniforms.uAspect.value = this.aspect;
    // Point sizes are authored for an 800px-tall view.
    this.pointMat.uniforms.uScale.value = (h / 800) * dpr;
    for (const p of this.particles) if (p.kind === 'star' && p.fx !== undefined) p.x = p.fx * this.aspect;
  }

  // ——— lights ———

  private slot(i: number): [number, number] {
    const spread = Math.min(0.15, this.aspect * 0.17);
    const x = (i - 2) * spread;
    const y = -0.42 + Math.cos(((i - 2) / 2) * 0.9) * 0.06;
    return [x, y];
  }

  private motes(): Particle[] {
    return this.particles.filter((p) => p.kind === 'mote' && (p.state === 'rise' || p.state === 'hover'));
  }

  /**
   * How much the view helps keep count.
   * 0: lights stay in a row. 1: same, the HUD marks are gone (the page hides them).
   * 2: each light rises, then fades. 3: only a faint flicker on each breath.
   */
  cue = 0;

  private moteAt(slot: number, from: 'ground' | 'slot'): Particle {
    const [tx, ty] = this.slot(slot);
    const ground = from === 'ground';
    return {
      kind: 'mote', x: ground ? tx * 0.6 + (Math.random() - 0.5) * 0.05 : tx, y: ground ? -0.95 : ty - 0.04,
      vx: 0, vy: ground ? 0.35 : 0, tx, ty, size: 34, alpha: 0, targetAlpha: 1, age: 0, life: Infinity,
      phase: Math.random() * 6.28, state: 'rise',
    };
  }

  /** A breath counted: a light lifts from the ground. With low cues it stays in the row. */
  addMote(count: number): void {
    const mote = this.moteAt(count - 1, 'ground');
    if (this.cue >= 2) {
      mote.fadeAt = this.cue >= 3 ? 0.9 : 2.2;
      if (this.cue >= 3) {
        mote.size = 20;
        mote.targetAlpha = 0.55;
      }
    }
    this.particles.push(mote);
    this.burst(mote.x, -0.9, this.cue >= 3 ? 3 : 6, 0.25);
  }

  /**
   * The fifth breath: the row gathers into one light that climbs into the sky.
   * When the row was hidden, the count shows itself for a moment first.
   */
  completeFive(): void {
    const hidden = this.cue >= 2;
    for (const m of this.particles) {
      if (hidden && m.kind === 'mote' && m.state !== 'fall') this.letGo(m, 0.6);
    }
    if (hidden) for (let i = 0; i < 4; i++) {
      const m = this.moteAt(i, 'slot');
      m.age = -i * 0.08; // a quick left-to-right reveal
      this.particles.push(m);
    }
    this.particles.push(this.moteAt(4, 'ground'));
    const row = this.motes();
    const cx = 0;
    const cy = -0.3;
    setTimeout(() => {
      for (const m of row) {
        m.state = 'gather';
        m.tx = cx;
        m.ty = cy;
      }
    }, hidden ? 900 : 650);
    setTimeout(() => {
      for (const m of row) this.letGo(m, 0.35);
      this.flash = 1;
      this.burst(cx, cy, 34, 0.9);
      const star = this.pickStarSpot();
      this.particles.push({
        kind: 'carrier', x: cx, y: cy, ox: cx, oy: cy, vx: 0, vy: 0, tx: star[0], ty: star[1], size: 46, alpha: 1, targetAlpha: 1,
        age: 0, life: Infinity, phase: 0, state: 'fly',
      });
    }, hidden ? 2000 : 1750);
  }

  /**
   * A lost count: the row dims and settles back to the ground.
   * When the row was hidden, the lost lights show faintly as they fall.
   */
  dropRow(lost: number): void {
    const hidden = this.cue >= 2;
    for (const m of this.particles) {
      if (m.kind === 'mote' && m.state !== 'fall') this.letGo(m, hidden ? 0.4 : 2.4);
    }
    if (!hidden) return;
    for (let i = 0; i < lost; i++) {
      const m = this.moteAt(i, 'slot');
      m.alpha = 0.5;
      this.letGo(m, 2.4);
      this.particles.push(m);
    }
  }

  private letGo(m: Particle, seconds: number): void {
    m.state = 'fall';
    m.vy = 0;
    m.targetAlpha = 0;
    m.life = Math.max(m.age, 0) + seconds;
  }

  /** A small shimmer used when a tap comes too soon. */
  shiver(): void {
    for (const m of this.motes()) m.vx += (Math.random() - 0.5) * 0.4;
  }

  starCount(): number {
    return this.particles.filter((p) => p.kind === 'star').length;
  }

  clearSky(): void {
    this.particles = this.particles.filter((p) => p.kind === 'dust');
  }

  private pickStarSpot(): [number, number] {
    const stars = this.particles.filter((p) => p.kind === 'star' || p.kind === 'carrier');
    let best: [number, number] = [0, 0.7];
    let bestScore = -1;
    for (let i = 0; i < 24; i++) {
      const fx = (Math.random() * 2 - 1) * 0.85;
      const x = fx * this.aspect;
      const y = 0.42 + Math.random() * 0.5;
      let nearest = 9;
      for (const s of stars) nearest = Math.min(nearest, Math.hypot(s.tx - x, s.ty - y));
      if (nearest > bestScore) {
        bestScore = nearest;
        best = [x, y];
      }
    }
    return best;
  }

  private burst(x: number, y: number, n: number, power: number): void {
    for (let i = 0; i < n; i++) {
      const a = Math.random() * Math.PI * 2;
      const s = (0.2 + Math.random()) * power * 0.35;
      this.particles.push({
        kind: 'spark', x, y, vx: Math.cos(a) * s, vy: Math.sin(a) * s * 0.7 + 0.05, tx: 0, ty: 0,
        size: 3 + Math.random() * 5, alpha: 1, targetAlpha: 0, age: 0, life: 0.9 + Math.random() * 1.6,
        phase: Math.random() * 6, state: 'fly',
      });
    }
  }

  private seedDust(): void {
    for (let i = 0; i < 70; i++) {
      this.particles.push({
        kind: 'dust', x: (Math.random() * 2 - 1) * 2, y: Math.random() * 2 - 1, vx: 0.004 + Math.random() * 0.01,
        vy: (Math.random() - 0.5) * 0.004, tx: 0, ty: 0, size: 1.5 + Math.random() * 3, alpha: 0,
        targetAlpha: 0.08 + Math.random() * 0.18, age: Math.random() * 10, life: Infinity, phase: Math.random() * 6.28,
        state: 'rest',
      });
    }
  }

  // ——— frame ———

  private update(dt: number): void {
    this.time += dt;
    const motion = this.reduceMotion ? 0.3 : 1;

    // Plates: slow push-in and crossfade.
    this.pushA = Math.min(this.pushA + dt * this.pushRate * motion, 1);
    if (this.next >= 0) {
      this.pushB = Math.min(this.pushB + dt * this.pushRate * motion, 1);
      this.mix = Math.min(this.mix + dt * this.mixSpeed, 1);
      if (this.mix >= 1) {
        this.current = this.next;
        this.pushA = this.pushB;
        this.next = -1;
        this.mix = 0;
        this.applyPlateUniforms();
      }
    }
    const sway = new THREE.Vector2(Math.sin(this.time * 0.05) * 0.5, Math.sin(this.time * 0.037 + 1) * 0.25);
    this.look.lerp(this.lookTarget.clone().multiplyScalar(0.6).add(sway).multiplyScalar(motion), 1 - Math.exp(-dt * 0.8));
    this.flash *= Math.exp(-dt * 1.4);

    const u = this.plateMat.uniforms;
    u.uTime.value = this.time;
    u.uPushA.value = this.pushA;
    u.uPushB.value = this.pushB;
    u.uMix.value = this.mix;
    u.uFlash.value = this.flash;
    const glow = this.plate.glow;
    u.uGlow.value.setRGB(...glow);

    this.stepParticles(dt);
    this.writeParticles(glow);
  }

  private stepParticles(dt: number): void {
    const keep: Particle[] = [];
    for (const p of this.particles) {
      p.age += dt;
      switch (p.kind) {
        case 'dust': {
          p.x += (p.vx + Math.sin(this.time * 0.2 + p.phase) * 0.004) * dt;
          p.y += (p.vy + Math.cos(this.time * 0.17 + p.phase) * 0.003) * dt;
          if (p.x > this.aspect + 0.1) p.x = -this.aspect - 0.1;
          if (p.y > 1.05) p.y = -1.05;
          if (p.y < -1.05) p.y = 1.05;
          p.alpha += (p.targetAlpha * (0.6 + 0.4 * Math.sin(this.time * 0.6 + p.phase)) - p.alpha) * dt;
          break;
        }
        case 'mote': {
          if (p.fadeAt !== undefined && p.age > p.fadeAt && p.state !== 'fall' && p.state !== 'gather') {
            this.letGo(p, p.targetAlpha < 1 ? 1.2 : 2.0);
            p.vy = 0.03;
          }
          if (p.age < 0) break; // waiting to appear
          if (p.state === 'rise' || p.state === 'hover' || p.state === 'gather') {
            const k = p.state === 'gather' ? 3.2 : 2.2;
            const bob = p.state === 'hover' ? Math.sin(this.time * 0.9 + p.phase) * 0.012 : 0;
            p.vx += ((p.tx - p.x) * k * k - p.vx * 2 * k) * dt;
            p.vy += ((p.ty + bob - p.y) * k * k - p.vy * 2 * k) * dt;
            if (p.state === 'rise' && Math.hypot(p.tx - p.x, p.ty - p.y) < 0.02) p.state = 'hover';
          } else if (p.state === 'fall') {
            p.vy -= 0.05 * dt;
            p.vx *= Math.exp(-dt * 2);
          }
          p.x += p.vx * dt;
          p.y += p.vy * dt;
          p.alpha += (p.targetAlpha - p.alpha) * Math.min(1, dt * (p.state === 'fall' ? 1.6 : 3));
          break;
        }
        case 'carrier': {
          // Climb on a gentle curve, then settle as a star.
          const t = Math.min(p.age / 3.2, 1);
          const e = t * t * (3 - 2 * t);
          const ox = p.ox ?? 0, oy = p.oy ?? 0;
          const mx = (ox + p.tx) / 2 + (p.tx > ox ? -0.25 : 0.25);
          const my = Math.max(oy, p.ty) + 0.05;
          const a = (1 - e) * (1 - e), b = 2 * (1 - e) * e, c = e * e;
          p.x = a * ox + b * mx + c * p.tx;
          p.y = a * oy + b * my + c * p.ty;
          p.size = 46 - 30 * e;
          if (t >= 1) {
            p.kind = 'star';
            p.state = 'rest';
            p.fx = p.tx / this.aspect;
            p.x = p.tx;
            p.y = p.ty;
            p.age = 0;
          }
          break;
        }
        case 'star': {
          const settle = Math.min(p.age / 3, 1);
          p.size = 16 - 4 * settle + Math.sin(this.time * 1.3 + p.phase) * 1.2;
          p.alpha = 0.75 + 0.25 * Math.sin(this.time * 0.8 + p.phase * 2);
          break;
        }
        case 'spark': {
          p.vy -= 0.04 * dt;
          p.vx *= Math.exp(-dt * 1.2);
          p.vy *= Math.exp(-dt * 1.2);
          p.x += p.vx * dt;
          p.y += p.vy * dt;
          p.alpha = Math.max(0, 1 - p.age / p.life);
          break;
        }
      }
      if (p.age < p.life || p.life === Infinity) keep.push(p);
    }
    this.particles = keep.slice(-MAX_POINTS);

    // Up to eight lights shine on the ground.
    const lights = this.plateMat.uniforms.uLights.value as THREE.Vector4[];
    const sources = this.particles.filter((p) => p.kind === 'mote' || p.kind === 'carrier').slice(-8);
    for (let i = 0; i < 8; i++) {
      const s = sources[i];
      if (s) lights[i].set(s.x, s.y, s.alpha * (s.kind === 'carrier' ? 1.6 : 1) * (0.9 + 0.1 * Math.sin(this.time * 2 + s.phase)), s.kind === 'carrier' ? 0.32 : 0.2);
      else lights[i].z = 0;
    }
  }

  private writeParticles(glow: [number, number, number]): void {
    const pos = this.pointGeo.getAttribute('position') as THREE.BufferAttribute;
    const size = this.pointGeo.getAttribute('aSize') as THREE.BufferAttribute;
    const alpha = this.pointGeo.getAttribute('aAlpha') as THREE.BufferAttribute;
    const color = this.pointGeo.getAttribute('aColor') as THREE.BufferAttribute;
    const n = this.particles.length;
    for (let i = 0; i < n; i++) {
      const p = this.particles[i];
      pos.setXYZ(i, p.x, p.y, 0);
      const twinkle = p.kind === 'mote' ? 1 + Math.sin(this.time * 1.7 + p.phase) * 0.06 : 1;
      size.setX(i, p.size * twinkle);
      alpha.setX(i, Math.max(0, p.alpha));
      if (p.kind === 'dust') color.setXYZ(i, 0.9, 0.88, 0.82);
      else color.setXYZ(i, glow[0], glow[1], glow[2]);
    }
    this.pointGeo.setDrawRange(0, n);
    pos.needsUpdate = size.needsUpdate = alpha.needsUpdate = color.needsUpdate = true;
  }
}
