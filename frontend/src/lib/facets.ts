// Geometry, light and color for the gem-cut parol, drawn on a 2D canvas
// without a 3D library.
// y points down, z points at the viewer.
export type Vec = [number, number, number];
export type Ramp = keyof typeof RAMP;

const hex = (h: string) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
const RAMP = {
  red: ["#4a0713", "#7f0f21", "#9c1329", "#cd0626", "#e84a5c", "#f18289", "#ffe3e2"].map(hex),
  steel: ["#1e475e", "#4f6b7a", "#8aa5b3", "#b9cad3", "#f4f7f9"].map(hex),
  cream: ["#c79f5a", "#ecd09a", "#fef1d6", "#fff9ec", "#ffffff"].map(hex),
};

export function shade(ramp: Ramp, t: number): string {
  const colors = RAMP[ramp];
  const x = Math.min(0.999, Math.max(0, t)) * (colors.length - 1);
  const i = Math.floor(x);
  return `rgb(${colors[i].map((v, k) => Math.round(v + (colors[i + 1][k] - v) * (x - i))).join()})`;
}

export const sub = (a: Vec, b: Vec): Vec => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
export const dot = (a: Vec, b: Vec) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
export const cross = (a: Vec, b: Vec): Vec => [
  a[1] * b[2] - a[2] * b[1],
  a[2] * b[0] - a[0] * b[2],
  a[0] * b[1] - a[1] * b[0],
];
export const scale = (a: Vec, s: number): Vec => [a[0] * s, a[1] * s, a[2] * s];
export const norm = (a: Vec) => scale(a, 1 / (Math.hypot(...a) || 1));
export const mid = (pts: Vec[]) =>
  scale(
    pts.reduce<Vec>((s, p) => [s[0] + p[0], s[1] + p[1], s[2] + p[2]], [0, 0, 0]),
    1 / pts.length,
  );
export const polar = (deg: number, r: number, z: number): Vec => [
  r * Math.cos((deg * Math.PI) / 180),
  r * Math.sin((deg * Math.PI) / 180),
  z,
];

const LIGHT = norm([-0.45, -0.6, 0.75]);
const HALFWAY = norm([LIGHT[0], LIGHT[1], LIGHT[2] + 1]);

/** How brightly a facet with this normal is lit, before any lift. */
export function toneOf(normal: Vec): number {
  const lit = Math.max(0, dot(normal, LIGHT));
  const shine = Math.pow(Math.max(0, dot(normal, HALFWAY)), 22);
  return 0.16 + 0.5 * lit + 0.42 * shine;
}

/** A soft gradient across each facet reads as polished stone, not flat paper. */
export function drawFacet(
  g: CanvasRenderingContext2D,
  pts: [number, number][],
  ramp: Ramp,
  tone: number,
  edge: number,
) {
  const fill = g.createLinearGradient(
    pts[0][0],
    pts[0][1],
    (pts[1][0] + pts[2][0]) / 2,
    (pts[1][1] + pts[2][1]) / 2,
  );
  fill.addColorStop(0, shade(ramp, tone + 0.07));
  fill.addColorStop(1, shade(ramp, tone - 0.06));
  g.beginPath();
  pts.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y)));
  g.closePath();
  g.fillStyle = fill;
  g.strokeStyle = fill;
  g.lineWidth = edge;
  g.fill();
  g.stroke();
}
