import { useEffect, useRef } from "react";
import { cross, dot, drawFacet, mid, norm, polar, scale, shade, sub, toneOf, type Ramp, type Vec } from "../lib/facets";

// A gem-cut parol (Filipino Christmas star lantern) drawn as real 3D geometry
// on a 2D canvas, so no 3D library is needed.
// Units: star radius 80, y points down, z points at the viewer.
interface Face {
  pts: Vec[];
  ramp: Ramp;
  normal: Vec;
  lift: number;
}

function buildFaces(): Face[] {
  const faces: Face[] = [];

  // `inside` is any point inside the solid, used to turn the normal outward.
  const face = (pts: Vec[], ramp: Ramp, inside: Vec, lift = 0) => {
    let normal = norm(cross(sub(pts[1], pts[0]), sub(pts[2], pts[0])));
    if (dot(normal, sub(mid(pts), inside)) < 0) normal = scale(normal, -1);
    faces.push({ pts, ramp, normal, lift });
  };

  const square = (c: Vec, r: number): Vec[] => [
    [c[0] + r, c[1], c[2]],
    [c[0], c[1], c[2] + r],
    [c[0] - r, c[1], c[2]],
    [c[0], c[1], c[2] - r],
  ];

  const gem = (c: Vec, rx: number, ry: number, ramp: Ramp) => {
    const edge = square(c, rx);
    for (const s of [-1, 1]) {
      edge.forEach((p, i) => face([p, edge[(i + 1) % 4], [c[0], c[1] + s * ry, c[2]]], ramp, c));
    }
  };

  // Star, front and back, with a small cream stone at the center
  for (const s of [1, -1]) {
    for (let i = 0; i < 5; i++) {
      const a = -90 + 72 * i;
      const tip = polar(a, 80, 0);
      const ridge = polar(a, 41, s * 20);
      const center: Vec = [0, 0, s * 27];
      const origin: Vec = [0, 0, 0];
      for (const d of [-36, 36]) {
        const valley = polar(a + d, 33, 0);
        const inner = polar(a + d, 17, s * 19);
        face([tip, valley, ridge], "red", origin);
        face([ridge, valley, inner], "red", origin, 0.1);
        face([ridge, inner, center], "red", origin, 0.05);
      }
      const p = [polar(a, 14, s * 25), polar(a + 72, 14, s * 25)];
      const q = [polar(a, 7, s * 35), polar(a + 72, 7, s * 35)];
      face([p[0], p[1], q[1], q[0]], "cream", [0, 0, s * 20]);
      face([q[0], q[1], [0, 0, s * 36.5]], "cream", [0, 0, s * 20]);
    }
  }

  // Hoop with five stones
  const SEGMENTS = 60;
  const SIDES = 6;
  const THICKNESS = 1.5;
  const hoop = (i: number, k: number) => {
    const v = (k / SIDES) * Math.PI * 2;
    return polar((i / SEGMENTS) * 360, 80 + THICKNESS * Math.cos(v), THICKNESS * Math.sin(v));
  };
  for (let i = 0; i < SEGMENTS; i++) {
    for (let k = 0; k < SIDES; k++) {
      face(
        [hoop(i, k), hoop(i + 1, k), hoop(i + 1, k + 1), hoop(i, k + 1)],
        "steel",
        polar(((i + 0.5) / SEGMENTS) * 360, 80, 0),
      );
    }
  }
  for (let i = 0; i < 5; i++) gem(polar(-54 + 72 * i, 80, 0), 5, 7.5, "steel");

  // Two tassels
  for (const a of [54, 126]) {
    const knot = polar(a, 74, 0);
    gem(knot, 4, 6, "cream");
    for (let i = 0; i < 6; i++) {
      const t = (i / 6) * Math.PI * 2;
      const dx = Math.cos(t);
      const dz = Math.sin(t);
      const end: Vec = [knot[0] + dx * 12, knot[1] + (i % 2 ? 62 : 72), dz * 12];
      const edge = square(end, 2.9);
      const inside = mid([knot, end]);
      edge.forEach((q, j) => {
        const next = edge[(j + 1) % 4];
        face([knot, q, next], "steel", inside);
        face([q, next, [end[0] + dx, end[1] + 8, end[2] + dz]], "cream", end);
      });
    }
  }
  return faces;
}

const FACES = buildFaces();
const CAMERA = 520;
const PITCH = -0.1;
const REST_YAW = -0.42;

function draw(canvas: HTMLCanvasElement, yaw: number) {
  const ratio = Math.min(3, window.devicePixelRatio || 1);
  const w = Math.round(canvas.clientWidth * ratio);
  const h = Math.round(canvas.clientHeight * ratio);
  const g = canvas.getContext("2d");
  if (!w || !h || !g) return; // hidden at this screen size
  if (canvas.width !== w || canvas.height !== h) {
    canvas.width = w;
    canvas.height = h;
  }
  const unit = h / 262;
  g.clearRect(0, 0, w, h);
  g.lineJoin = "round";

  const cy = Math.cos(yaw);
  const sy = Math.sin(yaw);
  const cp = Math.cos(PITCH);
  const sp = Math.sin(PITCH);
  const rotate = ([x, y, z]: Vec): Vec => {
    const depth = z * cy - x * sy;
    return [x * cy + z * sy, y * cp - depth * sp, y * sp + depth * cp];
  };
  const project = ([x, y, z]: Vec): [number, number] => {
    const f = CAMERA / (CAMERA - z);
    return [w / 2 + x * f * unit, (92 + y * f) * unit];
  };

  const visible: { z: number; pts: [number, number][]; ramp: Ramp; tone: number }[] = [];
  for (const f of FACES) {
    const normal = rotate(f.normal);
    const pts = f.pts.map(rotate);
    const center = mid(pts);
    if (dot(normal, sub([0, 0, CAMERA], center)) <= 0) continue;
    visible.push({
      z: center[2],
      pts: pts.map(project),
      ramp: f.ramp,
      tone: toneOf(normal) + f.lift,
    });
  }
  visible.sort((a, b) => a.z - b.z);

  for (const { pts, ramp, tone } of visible) drawFacet(g, pts, ramp, tone, 0.5 * ratio);

  // Loop the string ties onto
  g.beginPath();
  g.arc(w / 2, 7 * unit, 3.6 * unit, 0, Math.PI * 2);
  g.strokeStyle = shade("steel", 0.6);
  g.lineWidth = 1.5 * unit;
  g.stroke();
}

/** Turns slowly and leans toward the pointer; holds still under reduced motion. */
export function Parol({ className = "" }: { className?: string }) {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;

    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      const redraw = () => draw(canvas, REST_YAW);
      redraw();
      window.addEventListener("resize", redraw);
      return () => window.removeEventListener("resize", redraw);
    }

    let raf = 0;
    let start: number | null = null;
    let aim = 0;
    let lean = 0;
    const onPointerMove = (e: PointerEvent) => {
      aim = (e.clientX / window.innerWidth - 0.5) * 0.7;
    };
    const frame = (now: number) => {
      start ??= now;
      lean += (aim - lean) * 0.04;
      draw(canvas, REST_YAW * Math.cos(((now - start) / 1000) * 0.55) * 1.35 + lean);
      raf = requestAnimationFrame(frame);
    };
    raf = requestAnimationFrame(frame);
    window.addEventListener("pointermove", onPointerMove);
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("pointermove", onPointerMove);
    };
  }, []);

  return <canvas ref={ref} aria-hidden="true" className={`block shrink-0 aspect-[190/262] ${className}`} />;
}

// Fixed positions (percent x, percent y, radius, opacity) so the snow never
// jumps around between renders.
const SNOW: [number, number, number, number][] = [
  [32.7, 16.5, 1, 0.18],
  [81.5, 11.0, 1, 0.4],
  [22.0, 10.3, 2, 0.18],
  [24.6, 54.9, 1, 0.4],
  [13.1, 23.4, 1, 0.4],
  [58.4, 6.8, 1, 0.18],
  [55.6, 14.8, 2, 0.18],
  [54.0, 56.8, 1, 0.18],
  [58.0, 63.3, 1.4, 0.18],
  [54.7, 8.0, 1, 0.4],
  [21.2, 67.3, 2, 0.28],
  [46.6, 90.7, 1.4, 0.28],
  [25.3, 19.3, 1, 0.18],
  [57.3, 52.4, 1.4, 0.4],
  [45.0, 60.5, 1, 0.18],
  [51.2, 17.8, 1.4, 0.18],
  [92.5, 42.5, 1, 0.4],
  [57.2, 86.0, 1.4, 0.28],
  [69.1, 59.1, 2, 0.18],
  [83.3, 92.7, 2, 0.4],
  [66.1, 7.8, 1.4, 0.4],
  [57.6, 67.4, 2, 0.28],
  [71.2, 87.2, 1.4, 0.18],
  [93.2, 36.1, 1, 0.28],
  [6.8, 75.8, 1, 0.4],
  [25.3, 39.5, 2, 0.18],
  [17.3, 40.6, 1.4, 0.18],
  [81.3, 84.9, 1.4, 0.4],
  [41.7, 36.4, 2, 0.18],
  [15.8, 18.9, 1, 0.4],
  [23.9, 48.6, 1, 0.28],
  [28.6, 16.0, 1.4, 0.4],
  [56.5, 93.5, 1, 0.28],
  [89.2, 76.9, 2, 0.28],
  [40.1, 11.9, 2, 0.18],
  [19.7, 96.5, 2, 0.18],
  [11.8, 59.7, 1, 0.18],
  [56.5, 53.5, 1.4, 0.4],
  [3.5, 85.9, 2, 0.18],
  [63.2, 93.7, 1.4, 0.28],
  [13.0, 83.5, 2, 0.28],
  [48.4, 10.2, 1, 0.4],
  [34.6, 27.4, 1, 0.4],
  [3.3, 93.3, 1.4, 0.18],
  [68.6, 89.8, 1.4, 0.4],
  [85.6, 68.8, 1.4, 0.4],
];

export function SnowSpecks() {
  return (
    <svg aria-hidden="true" className="absolute inset-0 w-full h-full fill-white pointer-events-none">
      {SNOW.map(([x, y, r, opacity]) => (
        <circle key={`${x}-${y}`} cx={`${x}%`} cy={`${y}%`} r={r} opacity={opacity} />
      ))}
    </svg>
  );
}
