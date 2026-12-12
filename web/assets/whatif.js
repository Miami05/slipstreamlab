// Screen 2: What if?
import {
  bootPage, el, svgEl, clear, fetchJSON, fetchOptional, EmptyError, driverMap, lastName, colorFor,
  finishKind, finishText, pitLabel, trafficText, rangeText, gapLabel, fitPoints,
  makeOutline, ovalTrack, validTrack, isNum,
  MAP_WIDTH as MW, MAP_HEIGHT as MH, mapLabel, positionMapLabels, withFigures,
} from './common.js';

export const SECONDS_TO_FRACTION = 0.045; // 1 second ~ 4.5% of the outline (approximate, on purpose)
const MIN_SEPARATION = 56;

/** Pure-ish: work out where each car sits on the outline (pixel coords). */
export function placeCars(outline, driverCode, nearby) {
  const base = outline.total * 0.3;
  const placed = [{ code: driverCode, gap: 0, me: true, ...outline.at(base) }];
  for (const n of nearby) {
    const g = Number(n.gap_s);
    if (!Number.isFinite(g)) continue;
    const sign = g < 0 ? 1 : -1; // negative gap = ahead = further along the lap
    const dist = Math.max(MIN_SEPARATION, Math.abs(g) * SECONDS_TO_FRACTION * outline.total);
    placed.push({ code: n.code, gap: g, me: false, ...outline.at(base + sign * dist) });
  }
  return placed;
}

function render(data, ctx) {
  const { race, whatif, compare } = data;
  const drivers = driverMap(race.drivers);
  const pit = whatif.drivers || {};
  const codes = Object.keys(pit)
    .filter((c) => drivers.has(c) && pit[c] && Array.isArray(pit[c].options) && pit[c].options.length)
    .sort((a, b) => (pit[a].real_finish || 99) - (pit[b].real_finish || 99));
  if (!codes.length && typeof whatif.unavailable === 'string' && whatif.unavailable) throw new EmptyError(whatif.unavailable);
  if (!codes.length) throw new EmptyError('No driver made a normal pit stop under green flags in this race (stops under a safety car are not moved), so there is nothing to try.');

  const trackPoints = compare && Array.isArray(compare.pairs) && compare.pairs[0] && validTrack(compare.pairs[0].track)
    ? compare.pairs[0].track : ovalTrack();
  const fit = fitPoints(trackPoints, MW, MH, 24);
  const px = trackPoints.map((p) => [fit.x(p[0]), fit.y(p[1])]);
  const track = [...px, px[0]];
  const outline = makeOutline(px, true);

  let code = codes[0];
  let options = [];
  let idx = 0;

  // Controls
  const h1 = el('h1');
  const select = el('select', { id: 'driver-select', class: 'select' },
    codes.map((c) => el('option', { value: c, text: lastName(drivers, c) })));
  const slider = el('input', { id: 'pitlap', type: 'range', min: 0, max: 0, step: 1, value: 0 });
  const sliderLabel = el('label', { class: 'slider-label', for: 'pitlap' });
  const endMid = el('span');
  const finishEl = el('div', { class: 'result-big' });
  const trafficEl = el('div', { class: 'result-line' });
  const rangeEl = el('div', { class: 'result-small' });

  ctx.content.appendChild(el('div', { style: 'display:flex;flex-direction:column;gap:16px' },
    h1,
    el('div', { class: 'controls' },
      el('label', { class: 'field', for: 'driver-select' }, el('span', { class: 'field-label', text: 'Driver' }), select))));

  ctx.content.appendChild(el('section', { class: 'card', style: 'gap:16px' },
    sliderLabel, slider,
    el('div', { class: 'slider-ends' }, el('span', { text: '← earlier' }), endMid, el('span', { text: 'later →' })),
    el('div', { class: 'result', 'aria-live': 'polite', 'aria-atomic': 'true' }, finishEl, trafficEl, rangeEl),
    el('p', { class: 'hint', text: 'We move his first pit stop made under green flags. His other stops stay as they really were.' })));

  // Map card
  const mapTitle = el('h2');
  const svg = svgEl('svg', { class: 'map-svg', viewBox: '0 0 ' + MW + ' ' + MH, role: 'img' });
  const carList = el('ul', { class: 'car-list' });
  ctx.content.appendChild(el('section', { class: 'card' },
    mapTitle, el('div', { class: 'map-layout' }, svg,
      el('div', { class: 'map-details' }, carList,
        el('p', { class: 'hint', text: 'Spacing on the map is approximate. The numbers next to each name are the real gaps.' })))));

  let labels = [];
  const resize = new ResizeObserver(() => positionMapLabels(labels, track));
  function drawMap(opt) {
    resize.disconnect();
    clear(svg);
    clear(carList);
    const me = lastName(drivers, code);
    svg.appendChild(svgEl('polygon', {
      points: px.map((p) => p[0].toFixed(1) + ',' + p[1].toFixed(1)).join(' '),
      fill: 'none', stroke: '#333B47', 'stroke-width': 20, 'stroke-linejoin': 'round',
    }));
    const nearby = Array.isArray(opt.nearby) ? opt.nearby.slice(0, 2) : [];
    const cars = placeCars(outline, code, nearby);
    const meCar = cars[0];
    svg.appendChild(svgEl('circle', { cx: meCar.x.toFixed(1), cy: meCar.y.toFixed(1), r: 18, fill: 'none',
      stroke: opt.traffic ? '#FF8A3D' : '#4EA8FF', 'stroke-width': 2 }));
    // draw other cars first so the driver is on top
    const order = cars.slice(1).concat([meCar]);
    const parts = [];
    labels = [];
    for (const c of order) {
      const color = colorFor(drivers, c.code);
      const name = lastName(drivers, c.code);
      svg.appendChild(svgEl('circle', {
        cx: c.x.toFixed(1), cy: c.y.toFixed(1), r: c.me ? 12 : 9, fill: color,
        stroke: c.me ? '#E6EAF0' : '#0E1116', 'stroke-width': c.me ? 3 : 2,
      }));
      const label = mapLabel(name, c.me ? '#E6EAF0' : color, c.me ? null : gapLabel(c.gap));
      labels.push({ x: c.x, y: c.y, label, side: c.x < MW / 2 ? -1 : 1 });
      if (!c.me) {
        parts.push(name + ' is ' + gapLabel(c.gap) + ' of ' + me);
        carList.appendChild(el('li', null,
          el('span', { class: 'dot', style: 'background:' + color, 'aria-hidden': 'true' }),
          el('span', null, el('strong', { text: name }), ' — ', el('span', { class: 'figure', text: gapLabel(c.gap) }))));
      }
    }
    svg.append(...labels.map((item) => item.label));
    labels.forEach(({ label }) => resize.observe(label));
    positionMapLabels(labels, track);
    if (!nearby.length) carList.appendChild(el('li', null, 'No other cars close by when ' + me + ' rejoins.'));
    svg.setAttribute('aria-label', 'Track map showing where ' + me + ' would rejoin. ' + (parts.length ? parts.join('. ') + '.' : 'No other cars are close.'));
  }

  function update() {
    const d = pit[code];
    const opt = options[idx];
    const lap = opt.pit_lap;
    const label = pitLabel(lap, d.real_pit_lap);
    sliderLabel.replaceChildren(...withFigures(label));
    slider.setAttribute('aria-valuetext', label);
    const kind = finishKind(d.real_finish, opt.finish_estimate);
    finishEl.replaceChildren(...withFigures(finishText(d.real_finish, opt.finish_estimate).replace(/\.$/, '')));
    finishEl.className = 'result-big' + (kind === 'better' ? ' better' : kind === 'worse' ? ' worse' : '');
    trafficEl.replaceChildren(...withFigures(trafficText(!!opt.traffic)));
    rangeEl.replaceChildren(...withFigures(rangeText(opt.low_s, opt.high_s)));
    drawMap(opt);
  }

  function setDriver(c) {
    code = c;
    const d = pit[c];
    options = d.options.filter((o) => o && isNum(o.pit_lap)).slice().sort((a, b) => a.pit_lap - b.pit_lap);
    if (!options.length) options = d.options.slice();
    let best = 0;
    options.forEach((o, i) => {
      if (Math.abs(o.pit_lap - d.real_pit_lap) < Math.abs(options[best].pit_lap - d.real_pit_lap)) best = i;
    });
    idx = best;
    const me = lastName(drivers, c);
    h1.textContent = 'What if ' + me + ' had stopped for new tyres at a different time?';
    mapTitle.textContent = 'Where ' + me + ' comes back onto the track';
    slider.max = String(options.length - 1);
    slider.value = String(idx);
    endMid.replaceChildren(...withFigures('He really stopped on lap ' + d.real_pit_lap));
    update();
  }

  select.addEventListener('change', () => setDriver(select.value));
  slider.addEventListener('input', () => {
    idx = Number(slider.value) || 0;
    update();
  });

  setDriver(code);
  return () => resize.disconnect();
}

if (typeof document !== 'undefined') {
  bootPage({
    page: 'whatif',
    load: async (ctx) => {
      const base = ctx.root + ctx.slug + '/';
      const [race, whatif, compare] = await Promise.all([
        fetchJSON(base + 'race.json'),
        fetchOptional(base + 'whatif.json', 'No “what if?” for this race yet.'),
        fetchJSON(base + 'compare.json').catch(() => null), // only used for the circuit outline
      ]);
      return { race, whatif, compare };
    },
    render,
  });
}
