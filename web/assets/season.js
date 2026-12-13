// Screen 5: Engine makers, all season
import {
  dataMode, dataRoot, el, FALLBACK_COLOR, fetchOptional, EmptyError, hexToRgb,
  isNum, pageUrl, rgbToHex, withFigures,
} from './common.js';

const isShare = value => isNum(value) && value >= 0 && value <= 1;

export function seasonYear(search, races = []) {
  const params = new URLSearchParams(search);
  const year = params.get('year');
  if (/^[1-9]\d{3}$/.test(year)) return Number(year);
  if (!Array.isArray(races)) return null;
  const requested = params.get('race');
  let newest = null;
  for (const race of races) {
    if (!/^[1-9]\d{3}$/.test(race?.year)) continue;
    if (requested && requested === race.slug) return Number(race.year);
    newest = Math.max(newest, Number(race.year));
  }
  return newest;
}

export function hasSeason(data) {
  return Array.isArray(data?.races) && data.races.length > 0 &&
    Array.isArray(data.makers) && data.makers.every(maker => Array.isArray(maker?.teams)) &&
    data.makers.some(maker => maker.teams.some(team => isShare(team.season?.big_drop_share)));
}

export function formatExcess(value) {
  if (!isNum(value)) return '—';
  const n = Number(value.toFixed(2));
  return (n > 0 ? '+' : n < 0 ? '−' : '') + Math.abs(n);
}

export function formatBigDropShare(value) {
  return isShare(value) ? Math.round(Math.round(value * 1000) / 10) + '\u00a0%' : '—';
}

export function axisScale(rows) {
  const shares = rows.map(row => row?.big_drop_share).filter(isShare);
  const max = 5 * Math.ceil(Math.max(0.05, ...shares) * 1000 / 50);
  const step = 5 * Math.ceil(max / 20);
  const ticks = [0];
  for (let tick = step; tick <= max - step; tick += step) ticks.push(tick / 100);
  ticks.push(max / 100);
  return { ticks, percent: value => 100 * (value / (max / 100)) };
}

function strip(axis, stats, colour) {
  const position = value => 'left:' + axis.percent(value) + '%';
  const plot = el('div', { class: 'strip', 'aria-hidden': 'true' },
    axis.ticks.map(value => stats
      ? el('span', { class: value === 0 ? 'tick zero' : 'tick', style: position(value) })
      : el('span', { class: 'figure', style: position(value), text: formatBigDropShare(value) })));
  if (isShare(stats?.big_drop_share)) {
    const rgb = hexToRgb(colour);
    plot.append(el('span', { class: 'dot', style: position(stats.big_drop_share) +
      ';background:' + (rgb ? rgbToHex(rgb) : FALLBACK_COLOR) }));
  }
  return plot;
}

function teamRow(team, stats, axis, race) {
  const row = el('div', { class: 'team-row' }, el('span', { text: team.team }));
  if (!stats) {
    row.append(el('span', { class: 'hint no-passes', text: 'No passes' }));
    return row;
  }
  const compact = text => el('span', { class: 'compact', text });
  const count = stats.n_passes;
  row.append(strip(axis, stats, team.colour),
    el('span', { class: 'figure big-drop' }, compact('Big drops '), formatBigDropShare(stats.big_drop_share)),
    el('span', { class: 'figure median' }, compact('Median '), formatExcess(stats.median_excess), compact(' km/h')),
    el('span', { class: 'figure spread' }, compact('Middle 50% '), formatExcess(stats.p25) + ' to ' + formatExcess(stats.p75)),
    el('span', { class: 'figure count' }, isNum(count) ? count : '—', compact(count === 1 ? ' pass' : ' passes')));
  if (race) {
    const peak = stats.median_drop_peak_kmh;
    const drop = isNum(peak) ? 'Big drops began at ' + peak + ' km/h (median)' : 'No big drops';
    const share = isShare(stats.share_300) ? ' · ' + Math.round(stats.share_300 * 100) + '% of passes reached 300 km/h' : '';
    row.append(el('p', { class: 'hint' }, withFigures(drop + share)));
  }
  return row;
}

function chart(data, race) {
  const stats = team => race ? team.races?.[race.slug] : team.season;
  const axis = axisScale(data.makers.flatMap(maker => maker.teams.map(stats)));
  const context = race
    ? `R${race.round} · Longest straight ${race.longest_straight_m} m`
    : `${data.year} · ${data.races.length} ${data.races.length === 1 ? 'race' : 'races'}`;
  const explanation = 'The dot shows the share of passes where speed dropped at least 6 km/h more than the field on the same straight.' +
    (race ? '' : ' The median and middle 50% use one median per race.');
  const card = el('section', { class: 'card season-chart', 'aria-label': 'Speed drop by engine maker' },
    el('div', { class: 'chart-key' },
      el('div', { class: 'card-head' },
        el('h2', { text: 'Speed drop vs field' }),
        el('span', { class: 'race-meta', text: context })),
      el('p', { class: 'hint' }, withFigures(explanation))),
    el('div', { class: 'team-row team-axis' },
      el('span', { text: 'Team' }), strip(axis),
      ['Big drops', 'Median (km/h)', 'Middle 50% (km/h)', 'Passes'].map(text => el('span', { class: 'column-title' }, withFigures(text)))));
  for (const maker of data.makers) {
    card.append(el('section', { class: 'maker' }, el('h2', { text: maker.engine }),
      maker.teams.map(team => teamRow(team, stats(team), axis, race)),
      maker.teams.length === 1 && el('p', { class: 'hint', text: 'One team represents this maker in the data.' })));
  }
  return card;
}

function syncLinks(data, race, year) {
  for (const link of document.querySelectorAll('[data-nav], [data-brand]')) {
    const page = link.dataset.nav || 'index';
    const url = pageUrl(page + '.html', { data, race });
    link.href = page === 'season' && year ? url + (url.includes('?') ? '&' : '?') + 'year=' + year : url;
  }
}

async function start() {
  const search = window.location.search;
  const mode = dataMode(search);
  const status = document.getElementById('status');
  const content = document.getElementById('content');
  const select = document.getElementById('race-select');
  document.getElementById('demo-banner').hidden = !mode;
  syncLinks(mode);
  const empty = 'No season data yet';
  status.textContent = 'Loading the season…';
  let data;
  try {
    const root = dataRoot(search);
    let year = seasonYear(search);
    if (!year) {
      const index = await fetchOptional(root + 'index.json', empty);
      year = seasonYear(search, index?.races);
    }
    if (!year) throw new EmptyError(empty);
    data = await fetchOptional(root + 'season-' + year + '.json', empty);
    if (!hasSeason(data)) throw new EmptyError(empty);
  } catch (error) {
    const missing = error instanceof EmptyError || error instanceof SyntaxError;
    status.replaceChildren(el('div', { class: 'state' },
      el('div', { class: 'state-title', text: missing ? empty : 'Couldn’t load the season' }),
      el('div', { class: 'state-detail', text: missing
        ? 'The comparison will appear when a race has usable passes on long straights.'
        : 'Check your connection and try again.' }),
      !missing && el('button', { class: 'btn', text: 'Try again', onclick: start })));
    return;
  }
  // The file follows the calendar. Show circuits with the longest straights first.
  const races = [...data.races].sort((a, b) => b.longest_straight_m - a.longest_straight_m);
  for (const r of races) {
    select.append(el('option', { value: r.slug, text: r.name + ' · ' + r.longest_straight_m + ' m' }));
  }
  if (data.notes) document.getElementById('notes').replaceChildren(...withFigures(data.notes));
  status.hidden = true;
  document.getElementById('picker').hidden = false;
  content.hidden = false;

  function paint() {
    const race = races.find(r => r.slug === select.value);
    syncLinks(mode, race?.slug, data.year);
    content.replaceChildren(chart(data, race),
      el('p', { class: 'hint' }, withFigures('We compare each pass with the field median on the same straight. Positive numbers mean a bigger drop. Only straights of at least 500 m count. We leave out laps with another car less than 1 second ahead at the line.')));
  }
  function restoreSelection() {
    const requested = new URLSearchParams(window.location.search).get('race');
    select.value = races.some(race => race.slug === requested) ? requested : '';
    paint();
  }
  select.addEventListener('change', () => {
    const url = new URL(window.location.href);
    // Clearing an older race deep link must keep its season on reload.
    url.searchParams.set('year', data.year);
    if (select.value) url.searchParams.set('race', select.value);
    else url.searchParams.delete('race');
    window.history.pushState(null, '', url);
    paint();
  });
  window.addEventListener('popstate', restoreSelection);
  restoreSelection();
}

if (typeof document !== 'undefined') start();
