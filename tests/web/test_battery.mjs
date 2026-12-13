import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { CARD_BG, contrastRatio } from '../../web/assets/common.js';
import {
  biggestDrop, COLORS, dropBucket, dropStart, nearbyFinding, readout, stintRows,
  trackPath, trackSection,
} from '../../web/assets/battery.js';

test('stint medians include both endpoints and skip missing laps and passes', () => {
  const laps = {
    9: [[0, 100, 0, 330]],
    10: [[0, 12, 0.5, 314], [2, 0, 0.8, 290]],
    12: [[0, 1, 0.7, 302]],
    13: [[0, 7, 0.6, 316], [2, 5, 0.7, 301]],
    14: [[2, 20, 0, 250]],
  };
  assert.deepEqual(stintRows(laps, [10, 13, 'HARD']), [[0, 7, 0.6, 314], [2, 2.5, 0.75, 295.5]]);
  assert.deepEqual(stintRows(laps, [11, 11]), []);
  assert.deepEqual(stintRows(laps, [10, 10]), laps[10]);
});

test('quiet below median + 6, two blue steps at +6 and +12', () => {
  assert.equal(dropBucket(12, 6.1), 0);
  assert.equal(dropBucket(12, 6), 1);
  assert.equal(dropBucket(17.5, 6), 1);
  assert.equal(dropBucket(18, 6), 2);
  assert.equal(dropBucket(6, 0), 1);
  assert.equal(dropBucket(20, null), 0);
  for (const color of COLORS) assert.ok(contrastRatio(color, CARD_BG) >= 4.5);
});

test('the strip compares excesses on each straight and distinguishes missing data', () => {
  const straights = [{ idx: 1, field_median_fall: 10 }, { idx: 4, field_median_fall: 1 }];
  assert.deepEqual(biggestDrop([[1, 15], [4, 8]], straights), { idx: 4, excess: 7, bucket: 1 });
  assert.deepEqual(biggestDrop([[1, 0]], straights), { idx: 1, excess: -10, bucket: 0 });
  assert.equal(biggestDrop(undefined, straights), null);
});

test('drop starts at the speed peak, interpolated by lap distance', () => {
  const s = { fs: 0.2, fb: 0.8 };
  assert.equal(dropStart(s, 0), s.fs);
  assert.equal(dropStart(s, 1), s.fb);
  assert.equal(dropStart(s, 0.5), 0.5);
  const path = trackPath([[0, 0], [1, 0], [1, 3]]);
  assert.equal(path[1][0], 0.25);
  const section = trackSection(path, 0.125, 0.75);
  assert.equal(section.length, 3);
  assert.deepEqual(section[0], [224, 20]);
  assert.deepEqual(section[1], path[1].slice(1));
  assert.equal(section[2][0], section[1][0]);
  assert.ok(Math.abs(section[2][1] - (20 + 640 / 3)) < 1e-8);
});

test('lap readout hedges at 300 km/h and above, even with no field median', () => {
  const note = ' · near top speed — partly the 290 km/h rule';
  assert.equal(readout(54, 'back straight', [1, 26, 0.52, 331], 6),
    'Lap 54 · back straight: speed peaked at 331 km/h, then fell 26 km/h before braking (field usually 6)' + note);
  assert.ok(readout(1, 'straight 1', [0, 10, 0.4, 300], null).endsWith('before braking' + note));
  assert.ok(readout(1, 'straight 1', [0, 0, 0.9, 299], 0).endsWith('(field usually 0)'));
  assert.equal(readout(4, 'straight 2', [1, 2.5, 0.8, 299], 1, [1, 6, 'SOFT']),
    'Laps 1–6 · straight 2: median peak 299 km/h, median drop 2.5 km/h (field usually 1)');
  assert.equal(readout(4, 'straight 2', [1, 2, 0.8, 299], 1, [4, 4, 'SOFT']),
    'Lap 4 · straight 2: median peak 299 km/h, median drop 2 km/h (field usually 1)');
});

test('nearest finding includes both edges of the three-lap window, even on missing laps', () => {
  const driver = { findings: [{ lap: 20 }, { lap: 24 }], laps: {} };
  assert.equal(nearbyFinding(driver, 17).lap, 20);
  assert.equal(nearbyFinding(driver, 23).lap, 24);
  assert.equal(nearbyFinding(driver, 27).lap, 24);
  assert.equal(nearbyFinding(driver, 28), undefined);
});

test('demo has two comparable drivers and an existing energy finding', () => {
  const load = path => JSON.parse(readFileSync(new URL('../../web/sample-data/' + path, import.meta.url)));
  const entry = load('index.json').races.find(r => r.has_battery);
  const data = load(entry.slug + '/battery.json');
  const race = load(entry.slug + '/race.json');
  assert.equal(data.slug, entry.slug);
  assert.ok(data.drivers.length >= 2);
  const [a, b] = data.drivers;
  const [finding] = a.findings;
  assert.ok(a.laps[finding.lap] && b.laps[finding.lap]);
  assert.ok(race.moments.some(m => m.driver === a.code && m.kind === finding.kind && m.lap === finding.lap));
});
