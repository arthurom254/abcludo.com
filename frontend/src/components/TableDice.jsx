import { forwardRef, useEffect, useImperativeHandle, useRef } from "react";
import { PALETTE, TRACK_ZONES, YARD } from "../lib/layout";
import { play } from "../lib/sound";
import { DICE_FACES as FACE, DICE_FRAMES as FRAMES } from "./diceAssets";

// The frame (0-based) in which each face is turned to the screen. The sprite never shows 2, 3 or 6,
// so they borrow the frame of their opposite face (2/5, 3/4, 6/1) and crossfade to the flat image.
const LAND = { 1: 21, 2: 18, 3: 3, 4: 3, 5: 18, 6: 21 };
const T = 1.5; // seconds from release to rest
const CURVE = 2.2; // speed = v0 * (1 - t/T) ** CURVE: fast at the start, slow at the end
const MIN = 0.4; // always tumble at least this long before landing
const FPS = 34; // frames per second until the result is known
const speedAt = (v0, t) => v0 * (1 - Math.min(t / T, 1)) ** CURVE;
const mod = (n, m) => ((n % m) + m) % m;

/**
 * The die on the table. Drag and fling it: it slides along the curve, bounces off the table edges and plays the 32
 * sprite frames in order. It keeps tumbling until the server's number is in, then the frames ease out onto the landing
 * frame of that face, which crossfades to the flat face image. Every image is mounted up front, so a swap never loads.
 */
export default forwardRef(function TableDice({ sceneRef, boardRef, value, rolls, seat, canThrow, onThrow, onSettled }, ref) {
  const el = useRef(null);
  const sprites = useRef([]);
  const faces = useRef([]);
  const live = useRef({});
  live.current = { value, rolls, canThrow, onThrow, onSettled };
  const p = useRef({ x: 0, y: 0, dx: 0, dy: 0, v0: 0, t: 0, f: LAND[value || 1], land: null, mode: "rest", awaiting: false, size: 60, samples: [], rolls, running: false, sprite: -1, face: 0, timer: 0 }).current;

  useEffect(() => {
    const scene = sceneRef.current;
    const measure = () => {
      const s = scene.getBoundingClientRect();
      const b = boardRef.current.getBoundingClientRect();
      return { W: s.width, H: s.height, bx: b.left - s.left, by: b.top - s.top, bw: b.width };
    };
    let m = measure();
    const showSprite = (i) => {
      if (i === p.sprite) return;
      if (sprites.current[p.sprite]) sprites.current[p.sprite].style.visibility = "hidden";
      if (sprites.current[i]) sprites.current[i].style.visibility = "visible";
      p.sprite = i;
    };
    const showFace = (n) => {
      if (n === p.face) return;
      faces.current.forEach((img, i) => img.classList.toggle("on", i + 1 === n));
      p.face = n;
    };
    const draw = () => {
      el.current.style.transform = `translate(${p.x - p.size * 0.61}px, ${p.y - p.size * 0.61}px)`;
      if (p.mode === "fly") showSprite(mod(Math.floor(p.f), FRAMES.length));
    };
    const resize = () => {
      p.size = Math.max(38, m.bw * 0.1);
      el.current.style.setProperty("--s", `${p.size * 1.22}px`);
    };
    const place = () => {
      // rest in the biggest margin of the table, or in a yard when the board fills the screen
      const room = [[m.by, m.W / 2, m.by / 2], [m.H - (m.by + m.bw), m.W / 2, (m.H + m.by + m.bw) / 2], [m.bx, m.bx / 2, m.H / 2], [m.W - (m.bx + m.bw), (m.W + m.bx + m.bw) / 2, m.H / 2]]
        .sort((a, b) => b[0] - a[0])[0];
      [p.x, p.y] = room[0] > p.size * 1.3 ? [room[1], room[2]] : [m.bx + (YARD[2][0] / 150) * m.bw, m.by + (YARD[2][1] / 150) * m.bw];
    };
    const inZone = (x, y) => {
      const k = m.bw / 150;
      const r = p.size / 2;
      return TRACK_ZONES.some(([zx, zy, zw, zh]) => x > m.bx + zx * k - r && x < m.bx + (zx + zw) * k + r && y > m.by + zy * k - r && y < m.by + (zy + zh) * k + r);
    };
    // where a throw would come to rest (same curve, same bounces), so it can be nudged off the path before it is thrown
    const endOf = (dx, dy, v0) => {
      let [x, y, r] = [p.x, p.y, p.size / 2];
      for (let i = 0; i < T * 60; i++) {
        const step = speedAt(v0, i / 60) / 60;
        [x, y] = [x + dx * step, y + dy * step];
        if (x < r || x > m.W - r) [x, dx] = [Math.min(m.W - r, Math.max(r, x)), -dx];
        if (y < r || y > m.H - r) [y, dy] = [Math.min(m.H - r, Math.max(r, y)), -dy];
      }
      return [x, y];
    };
    const plan = (vx, vy) => {
      const [v0, a0] = [Math.hypot(vx, vy), Math.atan2(vy, vx)];
      for (const da of [0, 0.3, -0.3, 0.6, -0.6])
        for (const k of [1, 1.2, 0.8, 1.45, 0.65, 1.7, 0.5])
          if (!inZone(...endOf(Math.cos(a0 + da), Math.sin(a0 + da), v0 * k))) return [Math.cos(a0 + da), Math.sin(a0 + da), v0 * k];
      return [Math.cos(a0), Math.sin(a0), v0];
    };

    let last = 0;
    let frame = 0;
    const settle = (face) => {
      p.mode = "rest";
      p.f = LAND[face];
      showSprite(LAND[face]);
      showFace(face); // the flat face fades in over the landing frame...
      p.timer = setTimeout(() => showSprite(-1), 220); // ...then the sprite goes
      live.current.onSettled(live.current.rolls);
    };
    const tick = (now) => {
      const dt = Math.min(0.05, (now - last) / 1000);
      last = now;
      const r = p.size / 2;
      const holding = p.awaiting && p.t >= T * 0.85; // wait here, creeping, for the server's number
      if (!holding) p.t += dt;
      const step = Math.max(speedAt(p.v0, p.t), holding ? 40 : 0) * dt;
      p.x += p.dx * step;
      p.y += p.dy * step;
      if (p.x < r || p.x > m.W - r) [p.x, p.dx] = [Math.min(m.W - r, Math.max(r, p.x)), -p.dx], Math.abs(step) > 4 && play("tick");
      if (p.y < r || p.y > m.H - r) [p.y, p.dy] = [Math.min(m.H - r, Math.max(r, p.y)), -p.dy], Math.abs(step) > 4 && play("tick");
      if (!p.land && !p.awaiting && p.t >= MIN) {
        const f0 = Math.floor(p.f);
        p.land = { f0, F: 12 + mod(LAND[live.current.value] - f0 - 12, 32), t0: p.t, face: live.current.value }; // 12 to 44 more frames, in order
      }
      if (p.land) p.f = p.land.f0 + p.land.F * (1 - (1 - Math.min(1, (p.t - p.land.t0) / Math.max(0.05, T - p.land.t0))) ** 2); // ease-out onto the landing frame
      else p.f += FPS * dt;
      if (p.land && p.t >= T) settle(p.land.face);
      draw();
      if (p.mode === "fly") frame = requestAnimationFrame(tick);
      else p.running = false;
    };
    const fling = (vx, vy) => {
      const [dx, dy, v0] = plan(vx, vy);
      clearTimeout(p.timer);
      Object.assign(p, { mode: "fly", dx, dy, v0, t: 0, land: null });
      showSprite(mod(Math.floor(p.f), FRAMES.length));
      showFace(0);
      if (!p.running) (p.running = true, (last = performance.now()), (frame = requestAnimationFrame(tick)));
    };
    const random = (min, max) => {
      const a = Math.random() * Math.PI * 2;
      const v = min + Math.random() * (max - min);
      return [Math.cos(a) * v, Math.sin(a) * v];
    };

    p.draw = draw;
    p.random = random;
    p.showFace = showFace;
    p.throwNow = (vx, vy) => {
      p.awaiting = true;
      fling(vx, vy);
      play("roll");
      live.current.onThrow();
    };
    p.remote = () => {
      const a = Math.atan2(m.H / 2 - p.y, m.W / 2 - p.x) + (Math.random() - 0.5) * 2;
      const v = 1500 + Math.random() * 500;
      fling(Math.cos(a) * v, Math.sin(a) * v);
      play("roll");
    };
    resize();
    place();
    showFace(live.current.value || 1);
    draw();

    const ro = new ResizeObserver(() => {
      m = measure();
      resize();
      if (p.mode === "rest") (place(), draw());
    });
    ro.observe(scene);
    return () => (cancelAnimationFrame(frame), clearTimeout(p.timer), (p.running = false), ro.disconnect());
  }, [sceneRef, boardRef, p]);

  useEffect(() => {
    // a new roll from the server: if we threw it, the die has been waiting for it; otherwise someone else threw
    if (rolls === p.rolls) return;
    p.rolls = rolls;
    if (p.awaiting) p.awaiting = false;
    else if (rolls > 0) p.remote?.();
  }, [rolls, p]);

  useEffect(() => {
    if (p.mode === "rest") (p.f = LAND[value || 1], p.showFace?.(value || 1));
  }, [value, p]);

  useImperativeHandle(ref, () => ({ throw: () => p.throwNow?.(...p.random(1500, 2000)) }), [p]);

  const down = (e) => {
    if (!live.current.canThrow || p.mode !== "rest") return;
    e.currentTarget.setPointerCapture(e.pointerId);
    Object.assign(p, { mode: "drag", samples: [] });
  };
  const move = (e) => {
    if (p.mode !== "drag") return;
    const s = sceneRef.current.getBoundingClientRect();
    p.x = Math.min(s.width - p.size / 2, Math.max(p.size / 2, e.clientX - s.left));
    p.y = Math.min(s.height - p.size / 2, Math.max(p.size / 2, e.clientY - s.top));
    p.samples = [...p.samples.slice(-6), { x: p.x, y: p.y, t: performance.now() }];
    p.draw();
  };
  const up = () => {
    if (p.mode !== "drag") return;
    const [a, b] = [p.samples[0], p.samples[p.samples.length - 1]];
    let [vx, vy] = a && b && b.t > a.t ? [((b.x - a.x) / (b.t - a.t)) * 1000, ((b.y - a.y) / (b.t - a.t)) * 1000] : [0, 0];
    if (Math.hypot(vx, vy) < 500) [vx, vy] = p.random(1500, 2000); // a tap or a lazy flick still throws properly
    const n = Math.hypot(vx, vy) || 1;
    const v = Math.min(2400, Math.max(1300, n));
    p.throwNow((vx / n) * v, (vy / n) * v);
  };

  return (
    <div ref={el} className={`dice${canThrow ? " ready" : ""}`} style={{ "--c": PALETTE[seat] }}
      onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={up} aria-label="Dice" role="img">
      {FRAMES.map((src, i) => (
        <img key={src} ref={(n) => (sprites.current[i] = n)} className="sprite" src={src} alt="" draggable={false} />
      ))}
      {[1, 2, 3, 4, 5, 6].map((n) => (
        <img key={n} ref={(el2) => (faces.current[n - 1] = el2)} className="face" src={FACE[n]} alt="" draggable={false} />
      ))}
    </div>
  );
});
