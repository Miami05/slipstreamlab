// Screen 4: Flat-out speed drop
import {
  bootPage, el, svgEl, withFigures, EmptyError, pageUrl, confidenceWord,
  validTrack, fitPoints, cumulativeDistances, interpolatePath, trackLine, mapLabel,
  positionMapLabels, MAP_WIDTH as MW, MAP_HEIGHT as MH,
} from './common.js';

const EMPTY = 'No flat-out speed drops to show yet. Try again when more lap data is available.';
export const COLORS = ['#939EAE', '#4199EA', '#AEDBFF'];

export function dropBucket(fall, baseline) {
  if (baseline == null || fall < baseline + 6) return 0;
  return fall < baseline + 12 ? 1 : 2;
}

export function dropStart({ fs, fb }, peakX) {
  return fs + peakX * (fb - fs);
}

function median(values) {
  values.sort((a, b) => a - b);
  const mid = Math.floor(values.length / 2);
  return values.length % 2 ? values[mid] : (values[mid - 1] + values[mid]) / 2;
}

// Missing laps and missing passes contribute no observation, even on the stint boundaries.
export function stintRows(laps, [first, last]) {
  const groups = new Map();
  for (let lap = first; lap <= last; lap++) {
    for (const row of laps[lap] || []) {
      if (!groups.has(row[0])) groups.set(row[0], []);
      groups.get(row[0]).push(row);
    }
  }
  return Array.from(groups, ([idx, rows]) =>
    [idx, ...[1, 2, 3].map(col => median(rows.map(row => row[col])))]);
}

function stintPeriod([first, last]) {
  return first === last ? 'Lap ' + first : `Laps ${first}–${last}`;
}

export function readout(lap, name, [, fall, , peak], baseline, stint) {
  const start = stint
    ? `${stintPeriod(stint)} · ${name}: median peak ${peak} km/h, median drop ${fall} km/h`
    : `Lap ${lap} · ${name}: speed peaked at ${peak} km/h, then fell ${fall} km/h before braking`;
  const field = baseline == null ? '' : ` (field usually ${baseline})`;
  return start + field + (peak >= 300 ? ' · near top speed — partly the 290 km/h rule' : '');
}

export function biggestDrop(rows, straights) {
  let best = null;
  for (const [idx, fall] of rows || []) {
    const baseline = straights.find(s => s.idx === idx)?.field_median_fall;
    if (baseline == null) continue;
    const excess = fall - baseline;
    if (!best || excess > best.excess) best = { idx, excess, bucket: dropBucket(fall, baseline) };
  }
  return best;
}

export function nearbyFinding(driver, lap) {
  const distance = f => Math.abs(f.lap - lap);
  return driver.findings.filter(f => distance(f) <= 3).sort((a, b) => distance(a) - distance(b))[0];
}

// Prefer a retained lap with a published finding, then the largest excess on any lap.
function openingLap(drivers, straights) {
  let best = null;
  for (const driver of drivers) {
    for (const [key, rows] of Object.entries(driver.laps)) {
      const lap = Number(key);
      const drop = biggestDrop(rows, straights);
      if (!drop) continue;
      const linked = driver.findings.some(f => f.lap === lap);
      if (!best || (linked && !best.linked) || (linked === best.linked && drop.excess > best.excess)) {
        best = { driver, lap, linked, ...drop };
      }
    }
  }
  return best;
}

// Fractions are distances, not sample indices. Interpolate both ends and retain every bend.
export function trackPath(track) {
  const fit = fitPoints(track, MW, MH, 20);
  const path = track.map(([x, y]) => [0, fit.x(x), fit.y(y)]);
  const distances = cumulativeDistances(path);
  const total = distances.at(-1);
  path.forEach((point, i) => { point[0] = distances[i] / total; });
  return path;
}

export function trackSection(path, start, end) {
  const point = f => {
    const { x, y } = interpolatePath(path, f);
    return [x, y];
  };
  return [point(start), ...path.filter(([f]) => f > start && f < end).map(p => p.slice(1)), point(end)];
}

function drawMap(container, path, straights, rows, selected, driver, selectStraight) {
  if (!path) {
    container.append(el('p', { class: 'hint', text: 'No track outline is available for this race.' }));
    return () => {};
  }
  const track = path.map(p => p.slice(1));
  const svg = svgEl('svg', { class: 'map-svg', viewBox: `0 0 ${MW} ${MH}`, role: 'img' }, trackLine(track));
  const labels = [];
  const summary = [];
  for (const [idx, fall, peakX] of rows) {
    const straight = straights.find(s => s.idx === idx);
    const color = COLORS[dropBucket(fall, straight.field_median_fall)];
    const start = dropStart(straight, peakX);
    const points = trackSection(path, start, straight.fb);
    const [x, y] = points[0];
    const label = mapLabel('S' + (idx + 1), color, fall + ' km/h');
    labels.push({ x, y, label, side: x < MW / 2 ? -1 : 1 });
    const text = `Straight ${idx + 1}: ${fall} km/h`;
    summary.push(text);
    const line = trackLine(points, color, 8);
    const hit = trackLine(points, 'transparent', 24);
    const group = svgEl('g', { class: 'drop-pass', onclick: () => selectStraight(idx) },
      svgEl('title', { text }), line, hit, label);
    if (idx === selected) {
      group.append(svgEl('circle', { cx: x, cy: y, r: 8, fill: color, stroke: '#161B22', 'stroke-width': 3 }));
    }
    svg.append(group);
  }
  svg.setAttribute('aria-label', driver.name + ' · Speed lost. ' + (summary.join('. ') || 'No measurements.'));
  container.append(svg);
  // Recheck bounds after font loading or a change to the compact labels.
  const position = () => positionMapLabels(labels, track);
  const observer = new ResizeObserver(position);
  labels.forEach(({ label }) => observer.observe(label));
  position();
  return () => observer.disconnect();
}

function field(title, control) {
  return el('label', { class: 'field' }, el('span', { class: 'field-label', text: title }), control);
}

function straightName(slug, idx) {
  // The contract carries distance and order, but no turn or straight names.
  return slug === '2026-23-yas-marina' && idx === 1 ? 'back straight' : 'straight ' + (idx + 1);
}

function render(data, ctx) {
  if (!Array.isArray(data?.drivers) || !Array.isArray(data?.straights)) throw new EmptyError(EMPTY);
  const { drivers, straights, track } = data;
  const opening = openingLap(drivers, straights);
  if (!opening) throw new EmptyError(EMPTY);
  const path = validTrack(track) ? trackPath(track) : null;
  const option = d => el('option', { value: d.code, text: d.name });
  const primary = el('select', { class: 'select', id: 'driver-select' }, drivers.map(option));
  const second = el('select', { class: 'select', id: 'second-select' },
    el('option', { value: '', text: 'None' }), drivers.map(option));
  const straight = el('select', { class: 'select', id: 'straight-select' },
    straights.map(s => el('option', { value: s.idx, text: `S${s.idx + 1} · ${s.length_m} m` })));
  primary.value = opening.driver.code;
  straight.value = opening.idx;
  const lapLabel = el('span', { class: 'slider-label' });
  const slider = el('input', { type: 'range', min: 1, step: 1, value: opening.lap, 'aria-label': 'Lap' });
  const toggle = el('button', { type: 'button', class: 'btn', 'aria-pressed': 'false', text: 'Whole stint' });
  const strip = el('div', { class: 'lap-strip', role: 'group' });
  const stripTitle = el('p', { class: 'hint' });
  const maps = el('div', { class: 'drop-maps', 'aria-live': 'polite' });
  const legend = el('div', { class: 'legend drop-key' },
    ['Under +6', '+6 to under +12', '+12 or more', 'No data'].map((text, i) =>
      el('span', null, el('i', { class: 'swatch', style: 'background:' + (COLORS[i] || 'var(--line)') }),
        el('span', null, withFigures(text)))));
  ctx.content.append(
    el('div', { class: 'toolbar' }, el('h1', { text: 'Flat-out speed drop' }),
      el('div', { class: 'pair-picker' }, field('Driver', primary), field('Compare with', second))),
    el('p', { class: 'lede' }, withFigures('Where cars lost speed with the accelerator flat out — usually the battery running out, but slipstream ending and the rule that cuts electric power above 290 km/h look the same.')),
    el('section', { class: 'card', 'aria-label': 'Speed lost before braking' },
      el('div', { class: 'controls drop-controls' }, field('Straight', straight), lapLabel, slider, toggle),
      maps,
      el('div', { class: 'result' }, el('div', { class: 'card-head' }, stripTitle, legend), strip)));

  let whole = false;
  let active = [];
  let cleanups = [];
  function cleanup() {
    cleanups.forEach(fn => fn());
    cleanups = [];
  }

  function paint() {
    const lap = Number(slider.value);
    const selected = straights.find(s => s.idx === Number(straight.value));
    lapLabel.replaceChildren(...withFigures('Lap ' + lap));
    slider.setAttribute('aria-valuetext', 'Lap ' + lap);
    for (const cell of strip.children) {
      const current = Number(cell.value) === lap;
      cell.tabIndex = current ? 0 : -1;
      cell.setAttribute('aria-pressed', String(current));
    }
    cleanup();
    maps.replaceChildren();
    maps.classList.toggle('paired', active.length === 2);
    for (const driver of active) {
      const stint = driver.stints.find(([first, last]) => lap >= first && lap <= last);
      const rows = whole ? (stint ? stintRows(driver.laps, stint) : []) : driver.laps[lap] || [];
      const row = rows.find(([idx]) => idx === selected.idx);
      const name = straightName(ctx.slug, selected.idx);
      const period = whole && stint ? stintPeriod(stint) : 'Lap ' + lap;
      const missing = whole && !stint ? 'No stint recorded'
        : 'No measurement for ' + (rows.length ? name : whole ? 'this stint' : 'this lap');
      const text = row ? readout(lap, name, row, selected.field_median_fall, whole && stint) : period + ' · ' + missing;
      const finding = nearbyFinding(driver, lap);
      const n = driver.dropped_close_laps;
      const map = el('div', { class: 'drop-track' }, el('h2', { text: driver.name, 'aria-hidden': 'true' }));
      const details = el('div', { class: 'map-details' },
        el('h2', { text: driver.name }),
        el('p', { class: 'caption' }, withFigures(text)),
        finding && el('div', { class: 'hint' },
          el('a', {
            href: pageUrl('index.html', {
              race: ctx.slug, data: ctx.data, finding: [ctx.slug, driver.code, finding.kind, finding.lap].join('/'),
            }),
            text: 'See the finding',
          }),
          withFigures(` · Lap ${finding.lap} · ${confidenceWord(finding.confidence)} confidence`)),
        el('p', { class: 'hint' }, withFigures(`${n} ${n === 1 ? 'lap' : 'laps'} with a car less than 1 s ahead ${n === 1 ? 'is' : 'are'} left out (slipstream)`)));
      maps.append(el('div', { class: 'map-layout' }, map, details));
      cleanups.push(drawMap(map, path, straights, rows, selected.idx, driver, idx => {
        straight.value = idx;
        paint();
      }));
    }
  }

  function chooseLap(lap) {
    slider.value = lap;
    paint();
  }

  function setDrivers() {
    if (second.value === primary.value) second.value = '';
    for (const opt of second.options) opt.disabled = opt.value === primary.value;
    active = [primary, second].map(sel => drivers.find(d => d.code === sel.value)).filter(Boolean);
    const driver = active[0];
    const count = Math.max(1, ...active.flatMap(d => [...d.stints.map(s => s[1]), ...Object.keys(d.laps).map(Number)]));
    slider.max = count;
    stripTitle.textContent = driver.name + ' · Biggest drop above the field median by lap (km/h)';
    strip.setAttribute('aria-label', driver.name + ' by lap. Use arrow keys to select a lap.');
    strip.replaceChildren();
    for (let lap = 1; lap <= count; lap++) {
      const drop = biggestDrop(driver.laps[lap], straights);
      const diff = drop && Number(drop.excess.toFixed(1));
      const title = 'Lap ' + lap + (drop ? ` · ${diff > 0 ? '+' : ''}${diff} km/h vs field` : ' · No data');
      strip.append(el('button', { type: 'button', value: lap, title, 'aria-label': title,
        class: drop ? 'measured' : null,
        style: 'background:' + (drop ? COLORS[drop.bucket] : 'var(--line)'),
        onclick: () => chooseLap(lap) }, el('span', { text: lap })));
    }
    paint();
  }

  strip.addEventListener('keydown', e => {
    const lap = Number(slider.value);
    const last = Number(slider.max);
    const columns = getComputedStyle(strip).gridTemplateColumns.split(' ').length;
    const keys = {
      ArrowLeft: lap - 1, ArrowRight: lap + 1,
      ArrowUp: lap > columns ? lap - columns : lap,
      ArrowDown: lap + columns <= last ? lap + columns : lap,
      Home: 1, End: last,
    };
    if (!(e.key in keys)) return;
    e.preventDefault();
    chooseLap(keys[e.key]);
    strip.children[Number(slider.value) - 1].focus();
  });
  primary.addEventListener('change', setDrivers);
  second.addEventListener('change', setDrivers);
  straight.addEventListener('change', paint);
  slider.addEventListener('input', paint);
  toggle.addEventListener('click', () => {
    whole = !whole;
    toggle.setAttribute('aria-pressed', String(whole));
    paint();
  });
  setDrivers();
  return cleanup;
}

if (typeof document !== 'undefined') {
  bootPage({
    page: 'battery',
    emptyTitle: EMPTY,
    async available(race, root) {
      // Older race indexes have no availability flag. Avoid downloading an entire season.
      if (typeof race.has_battery === 'boolean') return race.has_battery;
      const url = root + race.slug + '/battery.json';
      let response = await fetch(url, { method: 'HEAD' });
      if (response.status === 405 || response.status === 501) response = await fetch(url);
      return response.ok && !response.headers.get('content-type')?.includes('text/html');
    },
    async load(ctx) {
      const url = ctx.root + ctx.slug + '/battery.json';
      const response = await fetch(url, { cache: 'no-cache' });
      if (response.status === 404) throw new EmptyError(EMPTY);
      if (!response.ok) throw new Error('HTTP ' + response.status + ' for ' + url);
      const body = await response.text();
      if (!body.trim() || response.headers.get('content-type')?.includes('text/html')) throw new EmptyError(EMPTY);
      return JSON.parse(body);
    },
    render,
  });
}
