"use client";

import { useEffect, useRef } from "react";
import { ArrowRight, CheckCircle2, AlertTriangle, XCircle } from "lucide-react";
import styles from "./HeroScene.module.css";

/**
 * Immersive hero: an overhead koi-pond rendered on a 2D canvas (no extra
 * dependencies). Water caustics, koi, lily pads and cursor ripples are drawn
 * in the Burgundy Luxury palette. Floating glass cards add CSS-3D depth and
 * react to the pointer. Falls back to a static CSS gradient if canvas is
 * unavailable, and renders a single still frame for reduced-motion users.
 */

interface Ripple {
  x: number;
  y: number;
  r: number;
  max: number;
}

interface Fish {
  x: number;
  y: number;
  angle: number;
  speed: number;
  base: number; // body length at scale 1
  palette: number;
  tx: number;
  ty: number;
  phase: number;
  spine: { x: number; y: number }[];
}

interface Pad {
  fx: number;
  fy: number;
  r: number;
  rot: number;
  lotus: boolean;
}

const SEGMENTS = 10;
const PROFILE = [0.42, 0.78, 1, 0.95, 0.8, 0.62, 0.45, 0.32, 0.22, 0.14];
const PALETTES = [
  { body: "#fff1f5", patch: ["#b03a5b", "#c9506f"] },
  { body: "#e9a3b8", patch: ["#fff1f5", "#7f1d3f"] },
  { body: "#8f2a4c", patch: ["#fff1f5", "#e9a3b8"] },
  { body: "#f0c27b", patch: ["#fff1f5", "#e9a3b8"] },
];
const PADS: Pad[] = [
  { fx: 0.14, fy: 0.16, r: 38, rot: 0.6, lotus: false },
  { fx: 0.27, fy: 0.1, r: 30, rot: 2.1, lotus: true },
  { fx: 0.06, fy: 0.74, r: 44, rot: 4.0, lotus: false },
  { fx: 0.15, fy: 0.9, r: 32, rot: 1.2, lotus: true },
  { fx: 0.94, fy: 0.86, r: 30, rot: 3.3, lotus: false },
  { fx: 0.9, fy: 0.12, r: 34, rot: 5.1, lotus: false },
  { fx: 0.52, fy: 0.97, r: 26, rot: 0.2, lotus: false },
];

function smoothPath(ctx: CanvasRenderingContext2D, pts: { x: number; y: number }[]) {
  const n = pts.length;
  ctx.moveTo((pts[0].x + pts[n - 1].x) / 2, (pts[0].y + pts[n - 1].y) / 2);
  for (let i = 0; i < n; i++) {
    const p = pts[i];
    const q = pts[(i + 1) % n];
    ctx.quadraticCurveTo(p.x, p.y, (p.x + q.x) / 2, (p.y + q.y) / 2);
  }
  ctx.closePath();
}

export function HeroScene() {
  const wrapRef = useRef<HTMLElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const wrap = wrapRef.current;
    const canvas = canvasRef.current;
    if (!wrap || !canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return; // CSS gradient fallback stays visible

    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const CAUS_DIV = 5;
    const cc = document.createElement("canvas");
    const cctx = cc.getContext("2d");
    let img: ImageData | null = null;

    let w = 1;
    let h = 1;
    let scale = 1;
    let raf = 0;
    let last = 0;
    let frame = 0;
    let lastIdle = 0;
    let lastRipple = { x: -999, y: -999, t: 0 };
    let pointer = { x: -999, y: -999, t: -99999 };
    const ripples: Ripple[] = [];
    const fishes: Fish[] = [];

    function newTarget(f: Fish) {
      f.tx = -40 + Math.random() * (w + 80);
      f.ty = -40 + Math.random() * (h + 80);
    }

    function initFish() {
      fishes.length = 0;
      const count = w < 700 ? 4 : 6;
      for (let i = 0; i < count; i++) {
        const angle = Math.random() * Math.PI * 2;
        const x = Math.random() * w;
        const y = Math.random() * h;
        const f: Fish = {
          x, y, angle,
          speed: 0.55 + Math.random() * 0.45,
          base: 130 + Math.random() * 70,
          palette: i % PALETTES.length,
          tx: 0, ty: 0,
          phase: Math.random() * 6,
          spine: [],
        };
        const seg = (f.base * scale) / (SEGMENTS - 1);
        for (let k = 0; k < SEGMENTS; k++) {
          f.spine.push({ x: x - Math.cos(angle) * seg * k, y: y - Math.sin(angle) * seg * k });
        }
        newTarget(f);
        fishes.push(f);
      }
    }

    function resize() {
      const r = wrap!.getBoundingClientRect();
      w = Math.max(1, r.width);
      h = Math.max(1, r.height);
      const dpr = Math.min(window.devicePixelRatio || 1, 1.5);
      canvas!.width = Math.round(w * dpr);
      canvas!.height = Math.round(h * dpr);
      ctx!.setTransform(dpr, 0, 0, dpr, 0, 0);
      scale = Math.min(1, Math.max(0.55, w / 1300));
      cc.width = Math.ceil(w / CAUS_DIV);
      cc.height = Math.ceil(h / CAUS_DIV);
      img = cctx ? cctx.createImageData(cc.width, cc.height) : null;
      if (fishes.length === 0) initFish();
      updateCaustics(performance.now() / 1000);
      if (reduce) draw(0);
    }

    function updateCaustics(t: number) {
      if (!img || !cctx) return;
      const d = img.data;
      const W = cc.width;
      const H = cc.height;
      let i = 0;
      for (let y = 0; y < H; y++) {
        for (let x = 0; x < W; x++) {
          const px = x * CAUS_DIV;
          const py = y * CAUS_DIV;
          const a = Math.sin(px * 0.034 + t * 0.55 + Math.sin(py * 0.028 + t * 0.35) * 2.1);
          const b = Math.sin(py * 0.038 - t * 0.45 + Math.sin(px * 0.025 - t * 0.3) * 2.1);
          const ridge = Math.max(0, 1 - Math.abs(a + b) * 2.4);
          const v = ridge * ridge * ridge;
          d[i] = 255;
          d[i + 1] = 214;
          d[i + 2] = 224;
          d[i + 3] = v * 95;
          i += 4;
        }
      }
      cctx.putImageData(img, 0, 0);
    }

    function spawnRipple(x: number, y: number, big = false) {
      ripples.push({ x, y, r: 4, max: (big ? 200 : 130) * Math.max(scale, 0.7) });
      if (ripples.length > 14) ripples.shift();
    }

    function step(dt: number, now: number) {
      const seg = (f: Fish) => (f.base * scale) / (SEGMENTS - 1);
      const pointerActive = now - pointer.t < 1500;
      for (const f of fishes) {
        let desired = Math.atan2(f.ty - f.y, f.tx - f.x);
        let boost = 0;
        if (pointerActive) {
          const dx = f.x - pointer.x;
          const dy = f.y - pointer.y;
          if (Math.hypot(dx, dy) < 170 * scale) {
            desired = Math.atan2(dy, dx);
            boost = 1.1;
          }
        }
        if (Math.hypot(f.tx - f.x, f.ty - f.y) < 70 * scale) newTarget(f);
        let diff = desired - f.angle;
        while (diff > Math.PI) diff -= Math.PI * 2;
        while (diff < -Math.PI) diff += Math.PI * 2;
        const maxTurn = 0.035 * dt;
        f.angle += Math.max(-maxTurn, Math.min(maxTurn, diff));
        const targetSpeed = 0.55 + (f.base % 7) * 0.06 + boost;
        f.speed += (targetSpeed - f.speed) * 0.04 * dt;
        f.x += Math.cos(f.angle) * f.speed * dt * (0.6 + scale * 0.6);
        f.y += Math.sin(f.angle) * f.speed * dt * (0.6 + scale * 0.6);
        f.phase += (0.05 + f.speed * 0.07) * dt;
        if (f.x < -260 || f.x > w + 260 || f.y < -260 || f.y > h + 260) newTarget(f);
        f.spine[0].x = f.x;
        f.spine[0].y = f.y;
        const s = seg(f);
        for (let i = 1; i < SEGMENTS; i++) {
          const p = f.spine[i - 1];
          const q = f.spine[i];
          const dx = q.x - p.x;
          const dy = q.y - p.y;
          const dist = Math.hypot(dx, dy) || 1;
          q.x = p.x + (dx / dist) * s;
          q.y = p.y + (dy / dist) * s;
        }
      }
      for (let i = ripples.length - 1; i >= 0; i--) {
        ripples[i].r += 1.15 * dt;
        if (ripples[i].r > ripples[i].max) ripples.splice(i, 1);
      }
      if (now - lastIdle > 4200) {
        lastIdle = now;
        spawnRipple(w * (0.3 + Math.random() * 0.4), h * (0.2 + Math.random() * 0.35));
      }
    }

    function bodyPoints(f: Fish, t: number) {
      const left: { x: number; y: number }[] = [];
      const right: { x: number; y: number }[] = [];
      const centers: { x: number; y: number; nx: number; ny: number; wd: number }[] = [];
      for (let i = 0; i < SEGMENTS; i++) {
        const a = f.spine[Math.max(0, i - 1)];
        const b = f.spine[Math.min(SEGMENTS - 1, i + 1)];
        let dx = a.x - b.x;
        let dy = a.y - b.y;
        const len = Math.hypot(dx, dy) || 1;
        dx /= len;
        dy /= len;
        const nx = -dy;
        const ny = dx;
        const wiggle = Math.sin(f.phase * 3 - i * 0.7) * (i / SEGMENTS) * 9 * scale;
        const cx = f.spine[i].x + nx * wiggle;
        const cy = f.spine[i].y + ny * wiggle;
        const wd = PROFILE[i] * 17 * scale * (f.base / 120);
        centers.push({ x: cx, y: cy, nx, ny, wd });
        left.push({ x: cx + nx * wd, y: cy + ny * wd });
        right.push({ x: cx - nx * wd, y: cy - ny * wd });
      }
      return { left, right, centers, poly: [...left, ...right.reverse()] };
    }

    function drawFish(f: Fish, t: number) {
      const { centers, poly } = bodyPoints(f, t);
      const pal = PALETTES[f.palette];
      // shadow
      ctx!.save();
      ctx!.translate(14 * scale + 4, 24 * scale + 6);
      ctx!.beginPath();
      smoothPath(ctx!, poly);
      ctx!.fillStyle = "rgba(18,4,10,0.3)";
      ctx!.fill();
      ctx!.restore();

      // tail fin
      const tail = centers[SEGMENTS - 1];
      const pre = centers[SEGMENTS - 3];
      let tdx = tail.x - pre.x;
      let tdy = tail.y - pre.y;
      const tl = Math.hypot(tdx, tdy) || 1;
      tdx /= tl;
      tdy /= tl;
      const finLen = 34 * scale * (f.base / 120);
      const wag = Math.sin(f.phase * 3 - SEGMENTS * 0.7) * 0.5;
      const fx = tail.x + tdx * finLen;
      const fy = tail.y + tdy * finLen;
      const nx = -tdy;
      const ny = tdx;
      ctx!.beginPath();
      ctx!.moveTo(tail.x, tail.y);
      ctx!.quadraticCurveTo(fx + nx * finLen * (0.7 + wag), fy + ny * finLen * (0.7 + wag), fx + tdx * 8, fy + tdy * 8);
      ctx!.quadraticCurveTo(fx - nx * finLen * (0.7 - wag), fy - ny * finLen * (0.7 - wag), tail.x, tail.y);
      ctx!.fillStyle = "rgba(255,241,245,0.55)";
      ctx!.fill();

      // pectoral fins
      const pc = centers[2];
      for (const side of [1, -1]) {
        ctx!.beginPath();
        ctx!.ellipse(pc.x + pc.nx * pc.wd * side * 1.15, pc.y + pc.ny * pc.wd * side * 1.15, 12 * scale, 5 * scale, Math.atan2(pc.ny * side, pc.nx * side) + 0.5 * side, 0, Math.PI * 2);
        ctx!.fillStyle = "rgba(255,241,245,0.5)";
        ctx!.fill();
      }

      // body
      ctx!.save();
      ctx!.beginPath();
      smoothPath(ctx!, poly);
      ctx!.fillStyle = pal.body;
      ctx!.fill();
      ctx!.clip();
      const spots: [number, number, number][] = [[2, 0.2, 1.1], [4, -0.3, 1.4], [6, 0.1, 1.0], [3, -0.5, 0.8]];
      spots.forEach(([idx, off, size], k) => {
        const c = centers[idx];
        ctx!.beginPath();
        ctx!.arc(c.x + c.nx * c.wd * off, c.y + c.ny * c.wd * off, c.wd * size, 0, Math.PI * 2);
        ctx!.fillStyle = pal.patch[k % 2];
        ctx!.globalAlpha = 0.92;
        ctx!.fill();
      });
      ctx!.restore();
      // eyes
      const hd = centers[0];
      ctx!.fillStyle = "#190b12";
      for (const side of [1, -1]) {
        ctx!.beginPath();
        ctx!.arc(hd.x + hd.nx * hd.wd * 0.6 * side, hd.y + hd.ny * hd.wd * 0.6 * side, 1.6 * scale + 0.4, 0, Math.PI * 2);
        ctx!.fill();
      }
    }

    function drawPad(p: Pad, t: number) {
      const x = p.fx * w + Math.sin(t * 0.4 + p.fx * 9) * 3;
      const y = p.fy * h + Math.cos(t * 0.35 + p.fy * 7) * 3;
      const r = p.r * (0.7 + scale * 0.5);
      ctx!.save();
      ctx!.translate(x, y);
      ctx!.beginPath();
      ctx!.arc(10, 16, r, p.rot + 0.25, p.rot + Math.PI * 2 - 0.25);
      ctx!.lineTo(10, 16);
      ctx!.fillStyle = "rgba(18,4,10,0.28)";
      ctx!.fill();
      const g = ctx!.createRadialGradient(-r * 0.3, -r * 0.3, r * 0.1, 0, 0, r);
      g.addColorStop(0, "#8a2a4c");
      g.addColorStop(1, "#3c1226");
      ctx!.beginPath();
      ctx!.moveTo(0, 0);
      ctx!.arc(0, 0, r, p.rot + 0.25, p.rot + Math.PI * 2 - 0.25);
      ctx!.closePath();
      ctx!.fillStyle = g;
      ctx!.fill();
      ctx!.strokeStyle = "rgba(233,163,184,0.4)";
      ctx!.lineWidth = 1.5;
      ctx!.stroke();
      if (p.lotus) {
        for (let k = 0; k < 8; k++) {
          ctx!.save();
          ctx!.rotate((k / 8) * Math.PI * 2 + 0.3);
          ctx!.beginPath();
          ctx!.ellipse(0, -r * 0.42, r * 0.2, r * 0.44, 0, 0, Math.PI * 2);
          ctx!.fillStyle = k % 2 ? "#fff1f5" : "#f5c2d0";
          ctx!.fill();
          ctx!.strokeStyle = "rgba(159,69,98,0.45)";
          ctx!.lineWidth = 1;
          ctx!.stroke();
          ctx!.restore();
        }
        ctx!.beginPath();
        ctx!.arc(0, 0, r * 0.16, 0, Math.PI * 2);
        ctx!.fillStyle = "#f0c27b";
        ctx!.fill();
      }
      ctx!.restore();
    }

    function drawRipples() {
      for (const rp of ripples) {
        const life = 1 - rp.r / rp.max;
        for (let k = 0; k < 3; k++) {
          const rr = rp.r * (1 - k * 0.28);
          if (rr <= 1) continue;
          ctx!.beginPath();
          ctx!.arc(rp.x, rp.y, rr, 0, Math.PI * 2);
          ctx!.strokeStyle = `rgba(255,241,245,${(life * 0.5 * (1 - k * 0.25)).toFixed(3)})`;
          ctx!.lineWidth = 1.6 - k * 0.3;
          ctx!.stroke();
        }
      }
    }

    function draw(t: number) {
      const g = ctx!.createRadialGradient(w * 0.55, h * 0.5, 0, w * 0.55, h * 0.5, Math.max(w, h) * 0.75);
      g.addColorStop(0, "#9a2a50");
      g.addColorStop(0.5, "#5e1731");
      g.addColorStop(1, "#210a15");
      ctx!.fillStyle = g;
      ctx!.fillRect(0, 0, w, h);
      ctx!.save();
      ctx!.globalCompositeOperation = "screen";
      ctx!.imageSmoothingEnabled = true;
      ctx!.drawImage(cc, 0, 0, w, h);
      ctx!.restore();
      for (const f of fishes) drawFish(f, t);
      for (const p of PADS) drawPad(p, t);
      drawRipples();
    }

    function loop(now: number) {
      raf = requestAnimationFrame(loop);
      const dt = Math.max(0.5, Math.min(2.5, (now - last) / 16.67));
      last = now;
      frame++;
      const t = now / 1000;
      if (frame % 3 === 0) updateCaustics(t);
      step(dt, now);
      draw(t);
    }

    function start() {
      if (raf || reduce) return;
      last = performance.now();
      raf = requestAnimationFrame(loop);
    }
    function stop() {
      cancelAnimationFrame(raf);
      raf = 0;
    }

    let visible = true;
    const io = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      if (visible && !document.hidden) start();
      else stop();
    });
    io.observe(wrap);
    const onVis = () => {
      if (document.hidden) stop();
      else if (visible) start();
    };
    document.addEventListener("visibilitychange", onVis);

    let parallaxRaf = 0;
    const onMove = (e: PointerEvent) => {
      const r = wrap.getBoundingClientRect();
      const x = e.clientX - r.left;
      const y = e.clientY - r.top;
      const now = performance.now();
      pointer = { x, y, t: now };
      if (!parallaxRaf) {
        parallaxRaf = requestAnimationFrame(() => {
          parallaxRaf = 0;
          wrap.style.setProperty("--px", (x / r.width - 0.5).toFixed(3));
          wrap.style.setProperty("--py", (y / r.height - 0.5).toFixed(3));
        });
      }
      if (reduce) return;
      if (now - lastRipple.t > 110 && Math.hypot(x - lastRipple.x, y - lastRipple.y) > 24) {
        lastRipple = { x, y, t: now };
        spawnRipple(x, y);
      }
    };
    const onDown = (e: PointerEvent) => {
      if (reduce) return;
      const r = wrap.getBoundingClientRect();
      spawnRipple(e.clientX - r.left, e.clientY - r.top, true);
    };
    const onLeave = () => {
      pointer.t = -99999;
      wrap.style.setProperty("--px", "0");
      wrap.style.setProperty("--py", "0");
    };
    wrap.addEventListener("pointermove", onMove, { passive: true });
    wrap.addEventListener("pointerdown", onDown, { passive: true });
    wrap.addEventListener("pointerleave", onLeave);

    const ro = new ResizeObserver(resize);
    ro.observe(wrap);
    resize();
    if (!reduce) start();

    return () => {
      stop();
      io.disconnect();
      ro.disconnect();
      document.removeEventListener("visibilitychange", onVis);
      wrap.removeEventListener("pointermove", onMove);
      wrap.removeEventListener("pointerdown", onDown);
      wrap.removeEventListener("pointerleave", onLeave);
      cancelAnimationFrame(parallaxRaf);
    };
  }, []);

  return (
    <section ref={wrapRef} id="top" className={styles.hero} aria-labelledby="hero-heading">
      <canvas ref={canvasRef} className={styles.canvas} aria-hidden="true" />
      <div className={styles.shade} aria-hidden="true" />

      <div className={styles.floaters} aria-hidden="true">
        <div className={`${styles.floater} ${styles.f1}`}>
          <div className={styles.glassChip}>
            <span className={`${styles.chipIcon} ${styles.ok}`}><CheckCircle2 size={16} /></span>
            <span><strong>Confirmed</strong><small>Website redesign</small></span>
          </div>
        </div>
        <div className={`${styles.floater} ${styles.f2}`}>
          <div className={styles.glassChip}>
            <span className={`${styles.chipIcon} ${styles.warn}`}><AlertTriangle size={16} /></span>
            <span><strong>Unclear</strong><small>&ldquo;modern&rdquo;, &ldquo;quickly&rdquo;</small></span>
          </div>
        </div>
        <div className={`${styles.floater} ${styles.f3}`}>
          <div className={styles.glassChip}>
            <span className={`${styles.chipIcon} ${styles.miss}`}><XCircle size={16} /></span>
            <span><strong>Missing</strong><small>Pages, deadline, owner</small></span>
          </div>
        </div>
      </div>

      <div className={styles.content}>
        <h1 id="hero-heading" className={styles.heading}>
          Turn Unclear Ideas Into Ready-to-Build Projects.
        </h1>
        <p className={styles.description}>
          Let AI understand your project requirements, identify missing details and
          transform rough ideas into structured project briefs.
        </p>
        <div className={styles.actions}>
          <a href="#analyze" className={styles.primaryBtn}>
            Analyze Your Project <ArrowRight size={17} aria-hidden="true" />
          </a>
          <a href="#features" className={styles.ghostBtn}>Explore Features</a>
        </div>
      </div>
    </section>
  );
}
