import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import { BANDS, bestMoves, byCircuit, inBand, isNear, median, summarise, wilson } from "../site/stats.js";

const close = (actual, expected) => assert.ok(Math.abs(actual - expected) < 1e-4, `${actual}`);

test("wilson matches published values", () => {
  // Newcombe (1998), Table I: 81 of 263 and 0 of 20.
  const [low, high] = wilson(81, 263);
  close(low, 0.2553);
  close(high, 0.3662);
  close(wilson(0, 20)[0], 0);
  close(wilson(0, 20)[1], 0.1611);
});

test("every gap falls in exactly one band", () => {
  for (const gap of [0, 0.5, 1, 1.01, 2, 4.99, 5]) {
    assert.equal(BANDS.filter((b) => inBand(gap, b)).length, 1, `${gap}`);
  }
});

test("the slider reaches half a second either way, edges included", () => {
  assert.ok(isNear(0.3, 0.8) && isNear(1.3, 0.8));
  assert.ok(!isNear(1.31, 0.8));
});

test("median of odd and even lists", () => {
  assert.equal(median([3, 1, 2]), 2);
  assert.equal(median([4, 1, 2, 3]), 2.5);
});

test("circuits with too few attempts are left out, best first", () => {
  const list = [["A", 1], ["A", 3], ["B", 5], ["B", 5], ["C", 9]];
  const out = byCircuit(list.map(([circuit, gained]) => ({ circuit, gained, worked: true })), 2);
  assert.deepEqual(out.map((c) => [c.circuit, c.gained]), [["B", 5], ["A", 2]]);
});

test("best moves: front of the field first, and no gifts from slow stops", () => {
  const move = (name, position, gained, in_pits = 0, worked = true) => ({ name, position, gap: 1, gained, in_pits, worked });
  const list = [move("fifth", 5, 9), move("small", 2, 2), move("big", 2, 4), move("gift", 2, 6, 4.6), move("failed", 2, 0, 0, false)];
  assert.deepEqual(bestMoves(list, 3).map((m) => m.name), ["big", "small", "fifth"]);
});

test("published data: gaining more than the gap is what makes an attempt work", () => {
  const { attempts } = JSON.parse(readFileSync(new URL("../site/data.json", import.meta.url)));
  assert.ok(attempts.length > 0);
  const wrong = attempts.filter((a) => a.gained > a.gap !== a.worked);
  assert.deepEqual(wrong, []);
  assert.equal(summarise(attempts).n, attempts.length);
});
