import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { axisScale, formatBigDropShare, formatExcess, hasSeason } from '../../web/assets/season.js';

test('one axis rounds the maximum share up to 5 percentage points and positions all dots', () => {
  const scale = axisScale([{ big_drop_share: 0.05, p75: 70 }, undefined, { big_drop_share: 0.149 }]);
  assert.deepEqual(scale.ticks, [0, 0.05, 0.1, 0.15]);
  assert.equal(scale.percent(0), 0);
  assert.ok(Math.abs(scale.percent(0.05) - 100 / 3) < 1e-10);
  assert.equal(scale.percent(0.15), 100);
  assert.equal(axisScale([{ big_drop_share: 0.35 }]).ticks.at(-1), 0.35);
  assert.equal(axisScale([{ big_drop_share: 1 }]).ticks.at(-1), 1);
});

test('zero or unusable shares keep a 0 to 5 percent axis', () => {
  const rows = [0, 3, -6, null, NaN, Infinity].map(big_drop_share => ({ big_drop_share }));
  assert.deepEqual(axisScale(rows).ticks, [0, 0.05]);
  assert.deepEqual(axisScale([]).ticks, [0, 0.05]);
});

test('big drop percentages round to whole numbers and distinguish missing from zero', () => {
  assert.equal(formatBigDropShare(0.14), '14\u00a0%');
  assert.equal(formatBigDropShare(0.145), '15\u00a0%');
  assert.equal(formatBigDropShare(0), '0\u00a0%');
  assert.equal(formatBigDropShare(1), '100\u00a0%');
  for (const value of [null, NaN, Infinity, -1, 1.01, '0.14']) assert.equal(formatBigDropShare(value), '—');
});

test('excess uses signs, suppresses negative zero and distinguishes absent values', () => {
  assert.equal(formatExcess(3), '+3');
  assert.equal(formatExcess(-0.25), '−0.25');
  assert.equal(formatExcess(-0.001), '0');
  assert.equal(formatExcess(0), '0');
  assert.equal(formatExcess(null), '—');
  assert.equal(formatExcess(NaN), '—');
});

test('empty season needs both races and at least one measured team, including zero', () => {
  const makers = [{ teams: [{ season: { big_drop_share: 0 } }] }];
  for (const data of [null, {}, { races: [], makers }, { races: [{}], makers: [] },
    { races: [{}], makers: [{ teams: [{}] }] }, { races: [{}], makers: [null, ...makers] }]) {
    assert.equal(hasSeason(data), false);
  }
  assert.equal(hasSeason({ races: [{}], makers }), true);
});

test('demo offers both season and per-race distributions under multiple makers', () => {
  const data = JSON.parse(readFileSync(new URL('../../web/sample-data/season-2026.json', import.meta.url)));
  assert.ok(hasSeason(data));
  assert.ok(data.races.length > 1);
  assert.ok(data.makers.some(m => m.teams.length === 1));
  assert.ok(data.makers.some(m => m.teams.length > 1));
  for (const { teams } of data.makers) {
    for (const team of teams) {
      assert.equal(team.season.n_races, Object.keys(team.races).length);
      let nPasses = 0;
      let nDrops = 0;
      for (const race of data.races) {
        const stats = team.races[race.slug];
        assert.ok(stats.p25 <= stats.median_excess && stats.median_excess <= stats.p75);
        assert.ok(stats.big_drop_share >= 0 && stats.big_drop_share <= 1);
        nPasses += stats.n_passes;
        nDrops += Math.round(stats.n_passes * stats.big_drop_share);
      }
      assert.equal(team.season.n_passes, nPasses);
      assert.equal(team.season.big_drop_share, Number((nDrops / nPasses).toFixed(3)));
    }
  }
});
