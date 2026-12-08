// The home page: a wide painting of a fjord. The house and the fisherman are the only
// interactive parts. The house zooms into the 3D room; the fisherman turns around and talks.
import { centreOf, clampView, coverScale, coverView, easeInOut, lerpView, panRange, zoomView, type Size, type View } from './geometry.ts';
import { createPaintingRenderer, type PaintingRenderer } from './painting.ts';
import { createFisherman } from './fisherman.ts';
import { initPortraitChat } from '../portrait-chat.ts';

interface Point { x: number; y: number }
interface SceneMeta {
  painting: Size;
  close: Size;
  house: { door: Point };
  fisher: { head: Point };
  face: Point;
}

type State = 'scene' | 'moving' | 'talk';

const load = (src: string) => new Promise<HTMLImageElement>((resolve, reject) => {
  const image = new Image();
  image.decoding = 'async';
  image.onload = () => resolve(image);
  image.onerror = () => reject(new Error(`Could not load ${src}`));
  image.src = src;
});
const wait = (ms: number) => new Promise(resolve => setTimeout(resolve, ms));

export function initScene(root: HTMLElement) {
  const meta = JSON.parse(root.dataset.meta!) as SceneMeta;
  const P = meta.painting;
  const stage = root.querySelector<HTMLElement>('[data-stage]')!;
  const canvas = root.querySelector<HTMLCanvasElement>('[data-canvas]')!;
  const still = root.querySelector<HTMLImageElement>('[data-still]')!;
  const close = root.querySelector<HTMLElement>('[data-close]')!;
  const closeArt = root.querySelector<HTMLElement>('[data-close-art]')!;
  const veil = root.querySelector<HTMLElement>('[data-veil]')!;
  const leave = root.querySelector<HTMLButtonElement>('[data-leave]')!;
  const house = root.querySelector<HTMLButtonElement>('[data-spot="house"]')!;
  const fisher = root.querySelector<HTMLButtonElement>('[data-spot="fisher"]')!;
  const toggle = root.querySelector<HTMLButtonElement>('[data-chat-toggle]')!;
  const panel = root.querySelector<HTMLElement>('[data-chat-panel]')!;
  const chatClose = root.querySelector<HTMLButtonElement>('[data-chat-close]')!;
  const offline = root.querySelector<HTMLElement>('[data-offline]')!;
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const fine = matchMedia('(hover: hover) and (pointer: fine)');
  const roomUrl = root.dataset.room ?? '/room';

  const fisherman = createFisherman(root);
  initPortraitChat(root);

  let viewport: Size = { width: innerWidth, height: innerHeight };
  let state: State = 'scene';
  let focus = .42;          // painting x (0–1) at the viewport centre
  let focusTarget = focus;
  let view: View = coverView(viewport, P, focus);
  let renderer: PaintingRenderer | null = null;
  let frame = 0, started = performance.now();
  let glide: { from: number; to: number; start: number; duration: number } | null = null;
  let animation: { from: View; to: View; start: number; duration: number; done: () => void } | null = null;

  const apply = (next: View) => {
    view = next;
    stage.style.transform = `translate3d(${next.x.toFixed(2)}px, ${next.y.toFixed(2)}px, 0) scale(${next.scale.toFixed(5)})`;
  };
  const restView = () => coverView(viewport, P, focus);
  const clampFocus = (value: number) => {
    const half = viewport.width / 2 / (P.width * coverScale(viewport, P));
    return Math.min(1 - half, Math.max(half, value));
  };

  const animate = (to: View, duration: number) => new Promise<void>(done => {
    if (reduced.matches) { apply(to); done(); return; }
    animation = { from: view, to, start: performance.now(), duration, done };
  });

  // Lay out the close-up so his face sits beside the chat on wide screens and above it on phones.
  const layoutClose = () => {
    const wide = viewport.width >= 760;
    const at = wide ? { x: viewport.width * .7, y: viewport.height * .42 } : { x: viewport.width * .5, y: viewport.height * .3 };
    const v = clampView(zoomView(viewport, meta.close, meta.face.x / meta.close.width, meta.face.y / meta.close.height, 1, at.x, at.y), viewport, meta.close);
    closeArt.style.width = `${meta.close.width}px`;
    closeArt.style.height = `${meta.close.height}px`;
    closeArt.parentElement!.style.transform = `translate3d(${v.x}px, ${v.y}px, 0) scale(${v.scale})`;
  };

  const resize = () => {
    viewport = { width: root.clientWidth || innerWidth, height: root.clientHeight || innerHeight };
    stage.style.width = `${P.width}px`;
    stage.style.height = `${P.height}px`;
    focus = focusTarget = clampFocus(focus);
    if (state === 'scene') apply(restView());
    if (renderer) {
      const width = Math.min(P.width, Math.round(P.width * coverScale(viewport, P) * Math.min(devicePixelRatio, 2) * 1.25));
      renderer.resize(width, Math.round(width * P.height / P.width));
    }
    layoutClose();
    root.dataset.pans = panRange(viewport, P) > 8 ? 'true' : 'false';
  };

  const loop = (now: number) => {
    frame = requestAnimationFrame(loop);
    if (animation) {
      const t = Math.min(1, (now - animation.start) / animation.duration);
      apply(lerpView(animation.from, animation.to, easeInOut(t), viewport));
      if (t >= 1) { const done = animation.done; animation = null; done(); }
    } else if (state === 'scene') {
      if (glide) {
        const t = Math.min(1, (now - glide.start) / glide.duration);
        focus = focusTarget = glide.from + (glide.to - glide.from) * easeInOut(t);
        if (t >= 1) glide = null;
      } else {
        focus += (focusTarget - focus) * .08;
      }
      apply(restView());
    }
    if (renderer && state !== 'talk') renderer.draw(reduced.matches ? 0 : (now - started) / 1000);
    if (reduced.matches && !animation) { cancelAnimationFrame(frame); frame = 0; }
  };
  const run = () => { if (!frame && !document.hidden) frame = requestAnimationFrame(loop); };

  // Panning: drag on touch screens, follow the cursor on desktops, wheel and arrow keys everywhere.
  let drag: { id: number; x: number; focus: number; moved: boolean } | null = null;
  root.addEventListener('pointerdown', event => {
    if (state !== 'scene' || event.button !== 0 || (event.target as HTMLElement).closest('[data-chat-panel], .scene-caption')) return;
    glide = null;
    drag = { id: event.pointerId, x: event.clientX, focus, moved: false };
  });
  root.addEventListener('pointermove', event => {
    if (state !== 'scene') return;
    if (drag && drag.id === event.pointerId) {
      const dx = event.clientX - drag.x;
      if (Math.abs(dx) > 6) drag.moved = true;
      if (drag.moved) focus = focusTarget = clampFocus(drag.focus - dx / (P.width * view.scale));
      run();
    } else if (fine.matches && event.pointerType === 'mouse' && !drag) {
      const range = panRange(viewport, P) / (P.width * coverScale(viewport, P));
      focusTarget = clampFocus(.5 + (event.clientX / viewport.width - .5) * (range + .02));
      run();
    }
  });
  const endDrag = (event: PointerEvent) => { if (drag?.id === event.pointerId) setTimeout(() => { drag = null; }, 0); };
  root.addEventListener('pointerup', endDrag);
  root.addEventListener('pointercancel', endDrag);
  root.addEventListener('click', event => { if (drag?.moved) { event.stopPropagation(); event.preventDefault(); } }, true);
  root.addEventListener('wheel', event => {
    if (state !== 'scene' || panRange(viewport, P) < 8) return;
    const delta = Math.abs(event.deltaX) > Math.abs(event.deltaY) ? event.deltaX : event.deltaY;
    glide = null;
    focusTarget = clampFocus(focusTarget + delta / (P.width * view.scale));
    run();
  }, { passive: true });
  root.addEventListener('keydown', event => {
    if (state === 'talk' && event.key === 'Escape') { void walkAway(); return; }
    if (state !== 'scene' || (event.target as HTMLElement).closest('input')) return;
    const step = event.key === 'ArrowLeft' ? -.08 : event.key === 'ArrowRight' ? .08 : 0;
    if (step) { glide = null; focusTarget = clampFocus(focusTarget + step); run(); }
  });

  // The house: zoom to the door, fade to dark, and open the room.
  const prefetch = () => {
    if (document.querySelector(`link[data-room-prefetch]`)) return;
    const link = Object.assign(document.createElement('link'), { rel: 'prefetch', href: roomUrl });
    link.dataset.roomPrefetch = '';
    document.head.append(link);
  };
  house.addEventListener('pointerenter', prefetch);
  house.addEventListener('focus', prefetch);
  house.addEventListener('click', async () => {
    if (state !== 'scene') return;
    state = 'moving'; glide = null; prefetch();
    root.dataset.state = 'house';
    veil.style.transitionDuration = reduced.matches ? '0s' : '.9s';
    veil.style.transitionDelay = reduced.matches ? '0s' : '.75s';
    veil.classList.add('is-dark');
    run();
    await animate(zoomView(viewport, P, meta.house.door.x / P.width, meta.house.door.y / P.height, 7), 1700);
    location.assign(roomUrl);
  });

  // The fisherman: he turns, the view walks up to him, and the close-up takes over.
  const talk = async (instant = false) => {
    if (state !== 'scene') return;
    state = 'moving'; glide = null;
    root.dataset.state = 'turning';
    run();
    if (!instant) await wait(reduced.matches ? 0 : 750);
    const to = zoomView(viewport, P, meta.fisher.head.x / P.width, meta.fisher.head.y / P.height, 6, viewport.width / 2, viewport.height * .42);
    if (instant) apply(to);
    else {
      setTimeout(() => { root.dataset.state = 'talk'; }, reduced.matches ? 0 : 900);
      await animate(to, 1500);
    }
    root.dataset.state = 'talk';
    close.hidden = false;
    close.setAttribute('aria-hidden', 'false');
    state = 'talk';
    fisherman.setActive(true);
    if (toggle.disabled) offline.hidden = false;
    else if (panel.hidden) toggle.click();
    if (!instant) leave.focus({ preventScroll: true });
    history.replaceState(null, '', '?talk');
  };
  const walkAway = async () => {
    if (state !== 'talk') return;
    state = 'moving';
    if (!panel.hidden) chatClose.click();
    fisherman.disconnectAudio();
    fisherman.setActive(false);
    root.dataset.state = 'turning';
    close.setAttribute('aria-hidden', 'true');
    history.replaceState(null, '', location.pathname);
    run();
    await wait(reduced.matches ? 0 : 350);
    await animate(restView(), 1300);
    state = 'scene';
    fisher.focus({ preventScroll: true });
    setTimeout(() => { if (state === 'scene') { delete root.dataset.state; close.hidden = true; offline.hidden = true; } }, reduced.matches ? 0 : 1400);
  };
  fisher.addEventListener('click', () => void talk());
  leave.addEventListener('click', () => void walkAway());
  chatClose.addEventListener('click', () => { if (state === 'talk') void walkAway(); });

  // Coming back from the room with the back button: undo the zoom and the dark veil.
  addEventListener('pageshow', event => {
    if (!event.persisted) return;
    veil.style.transitionDelay = '0s';
    veil.classList.remove('is-dark');
    delete root.dataset.state;
    state = 'scene'; animation = null;
    apply(restView()); run();
  });
  document.addEventListener('visibilitychange', () => { if (document.hidden) { cancelAnimationFrame(frame); frame = 0; } else run(); });
  new ResizeObserver(() => { resize(); run(); }).observe(root);
  resize();

  // Start between the house and the fisherman. On narrow screens, glide from the house to him.
  const narrow = panRange(viewport, P) > viewport.width * .5;
  const startTalk = new URLSearchParams(location.search).has('talk');
  focus = focusTarget = clampFocus(narrow && !startTalk ? meta.house.door.x / P.width : .45);
  apply(restView());
  if (startTalk) void talk(true);

  const big = P.width * coverScale(viewport, P) * Math.min(devicePixelRatio, 2) > 2000;
  load(root.dataset.masks!).then(async masks => {
    const paint = big ? await load(root.dataset.paint!) : still.complete && still.naturalWidth ? still : await load(still.currentSrc || still.src);
    renderer = createPaintingRenderer(canvas, paint, masks);
    if (!renderer) return;
    resize();
    renderer.draw(0);
    root.dataset.live = 'true';
    started = performance.now();
    run();
  }).catch(() => { /* the still painting stays */ });

  root.dataset.ready = 'true';
  if (narrow && !startTalk && !reduced.matches) {
    setTimeout(() => {
      if (state === 'scene' && !drag) glide = { from: focus, to: clampFocus(meta.fisher.head.x / P.width), start: performance.now(), duration: 7000 };
      run();
    }, 1400);
  }
  run();
}
