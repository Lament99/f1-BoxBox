// The sums behind the page. No DOM here, so they can be tested with `node --test`.

export const BANDS = [[0, 1], [1, 2], [2, 3], [3, 4], [4, 5]];

// Bands include their upper edge: exactly 1 s is in 0–1.
export const inBand = (gap, band) => (gap > band[0] || band[0] === 0) && gap <= band[1];

// The slider looks at attempts within half a second either side of the chosen gap.
export const REACH = 0.5;
export const isNear = (gap, chosen) => Math.abs(gap - chosen) <= REACH + 1e-9;

// 95% Wilson interval for a share. Unlike the textbook formula it holds up for small samples.
export function wilson(wins, n, z = 1.96) {
  if (n === 0) return [0, 1];
  const p = wins / n;
  const scale = 1 + (z * z) / n;
  const centre = (p + (z * z) / (2 * n)) / scale;
  const half = (z * Math.sqrt((p * (1 - p)) / n + (z * z) / (4 * n * n))) / scale;
  return [Math.max(0, centre - half), Math.min(1, centre + half)];
}

export function summarise(attempts) {
  const n = attempts.length;
  const wins = attempts.filter((a) => a.worked).length;
  const [low, high] = wilson(wins, n);
  return { n, wins, rate: n ? wins / n : 0, low, high };
}

export function median(values) {
  const v = [...values].sort((a, b) => a - b);
  const mid = v.length >> 1;
  return v.length % 2 ? v[mid] : (v[mid - 1] + v[mid]) / 2;
}

// Median seconds gained per circuit, best first, leaving out circuits with too few attempts.
export function byCircuit(attempts, minimum) {
  const groups = new Map();
  for (const a of attempts) groups.set(a.circuit, [...(groups.get(a.circuit) ?? []), a]);
  return [...groups]
    .filter(([, list]) => list.length >= minimum)
    .map(([circuit, list]) => ({
      circuit,
      ...summarise(list),
      gained: median(list.map((a) => a.gained)),
    }))
    .sort((a, b) => b.gained - a.gained);
}

// Passes worth showing off: nearest the front first, then the biggest lead afterwards.
// A rival's slow stop or time penalty can hand over a place, so those are left out.
export const MAX_HELP_IN_PITS = 2;
export function bestMoves(attempts, count) {
  return attempts
    .filter((a) => a.worked && a.in_pits <= MAX_HELP_IN_PITS)
    .sort((a, b) => a.position - b.position || b.gained - b.gap - (a.gained - a.gap))
    .slice(0, count);
}
