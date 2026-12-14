// AI Maintenance Engineer · web front end (no build step). Talks to the JSON API in server/api.py.
import { logo, mascot } from './brand.js';
import { LANGS, tr } from './i18n.js';

// ------------------------------------------------------------------ state & helpers
const state = {
  lang: localStorage.getItem('lang') || 'en',
  ts: null,            // plant clock time (null = demo time)
  fleet: null,
  meta: null,
  chat: [],            // [{q, mno, a?, err?, loading?}]
  replyLang: null,
  rows: null,
  preset: 1,
  auto: true,
  result: null,
  selectedWO: null,
};
const $ = (sel, el = document) => el.querySelector(sel);
const $$ = (sel, el = document) => [...el.querySelectorAll(sel)];
const T = (k, v) => tr(k, state.lang, v);
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const pct = (x) => (x == null ? '–' : `${Math.round(x * 100)}%`);
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
function fmtTime(s, withDate = true) {
  if (!s) return '';
  const [d, t = '00:00'] = String(s).split(/[ T]/);
  const [y, m, dd] = d.split('-').map(Number);
  const hm = t.slice(0, 5);
  // the invisible marks keep "30 Dec 2015, 21:00" in order inside right-to-left Urdu text
  return '⁦' + (withDate ? `${dd} ${MONTHS[m - 1]} ${y}, ${hm}` : hm) + '⁩';
}
const ICON = {
  floor: '<path d="M3 21V9l6 4V9l6 4V5l6 4v12z"/>',
  ask: '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
  new: '<path d="M3 12h4l3-8 4 16 3-8h4"/>',
  wo: '<path d="M14.7 6.3a4 4 0 0 0-5.4 5.4L3 18l3 3 6.3-6.3a4 4 0 0 0 5.4-5.4l-2.5 2.5-2.5-2.5z"/>',
  alerts: '<path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9M13.7 21a2 2 0 0 1-3.4 0"/>',
  get: '<rect x="6" y="2" width="12" height="20" rx="3"/><path d="M10 18h4M12 7v5M9.5 9.5 12 12l2.5-2.5"/>',
  acc: '<path d="M4 20V10M10 20V4M16 20v-6M22 20H2"/>',
};
const svgI = (p, size = 20, stroke = 'currentColor', w = 2) => `<svg aria-hidden="true" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="${stroke}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round">${p}</svg>`;
const ARROW = svgI('<path d="M5 12h14M13 6l6 6-6 6"/>', 15, '#002B2B', 3);
const CHECK = svgI('<path d="M20 6 9 17l-5-5"/>', 14, '#34DCC7', 3);
const WARN = svgI('<path d="M12 9v4M12 17h.01M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/>', 18, '#FF8A7A', 2.2);
const INFO = svgI('<circle cx="12" cy="12" r="9"/><path d="M12 8v5M12 16h.01"/>', 18, '#007E7A', 2.2);

async function api(path, opts = {}) {
  const init = { ...opts, headers: { ...(opts.body && !(opts.body instanceof Blob) ? { 'Content-Type': 'application/json' } : {}), ...(opts.headers || {}) } };
  if (opts.body && !(opts.body instanceof Blob) && typeof opts.body !== 'string') init.body = JSON.stringify(opts.body);
  let res;
  try {
    res = await fetch(path, init);
  } catch (e) {
    toast(T('waking'), true);
    throw e;
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
  return data;
}

function toast(msg, bad = false) {
  let wrap = $('.toast-wrap');
  if (!wrap) { wrap = document.createElement('div'); wrap.className = 'toast-wrap'; wrap.setAttribute('role', 'status'); document.body.append(wrap); }
  const el = document.createElement('div');
  el.className = 'toast' + (bad ? ' bad' : '');
  el.innerHTML = bad ? esc(msg) : `${CHECK}<span>${msg}</span>`;
  wrap.append(el);
  setTimeout(() => el.remove(), 5200);
}

async function loadMeta() {
  state.meta = await api(`api/meta?lang=${state.lang}`);
}
async function loadFleet(ts = state.ts) {
  const q = new URLSearchParams({ lang: state.lang });
  if (ts) q.set('ts', ts);
  state.fleet = await api(`api/fleet?${q}`);
  return state.fleet;
}

// ------------------------------------------------------------------ sidebar
const NAV = [['floor', 'nav_floor'], ['ask', 'nav_ask'], ['new', 'nav_new'], ['wo', 'nav_wo'], ['alerts', 'nav_alerts'], ['get', 'nav_get'], ['acc', 'nav_acc']];
let buddyLine = 0;
function renderSide(active) {
  const f = state.fleet;
  const openWO = f ? f.workorders_open : 0;
  const line = buddyLine === 0 && f ? T('buddy_checked', { n: f.machines.length, t: fmtTime(f.time, false) })
    : T(['buddy_tap', 'buddy_tap2', 'buddy_tap3'][(buddyLine - 1) % 3] || 'buddy_tap');
  $('#side').innerHTML = `
    <a class="brand" href="#/floor">${logo(42)}<b>${T('app1')}<br><span>${T('app2')}</span></b></a>
    ${NAV.map(([k, label]) => `<a class="nav ${active === k ? 'on' : ''}" href="#/${k}" ${active === k ? 'aria-current="page"' : ''}>${svgI(ICON[k])}${T(label)}${k === 'wo' && openWO ? `<span class="badge">${openWO}</span>` : ''}</a>`).join('')}
    <div class="side-spacer"></div>
    <button class="side-buddy" id="buddy" style="background:none;border:0;padding:0;text-align:left" aria-label="Ustad">
      <span style="flex-shrink:0;animation:floaty 4s ease-in-out infinite">${mascot('hello', 72)}</span>
      <span class="bubble">${esc(line)}</span>
    </button>
    <div class="lang"><small>${T('language')}</small><div role="group" aria-label="Language">
      ${Object.entries(LANGS).map(([k, v]) => `<button data-lang="${k}" class="${state.lang === k ? 'on' : ''}" aria-pressed="${state.lang === k}">${v}</button>`).join('')}
    </div></div>`;
  $('#side').scrollTop = 0;
  $$('#side [data-lang]').forEach((b) => b.onclick = () => setLang(b.dataset.lang));
  $('#buddy').onclick = (e) => {
    buddyLine += 1;
    renderSide(active);
    const m = $('#buddy span');
    m.classList.remove('mascot-hop'); void m.offsetWidth; m.classList.add('mascot-hop');
  };
}

async function setLang(l) {
  state.lang = l;
  localStorage.setItem('lang', l);
  document.documentElement.lang = l === 'ur' ? 'ur' : 'en';
  document.documentElement.dir = l === 'ur' ? 'rtl' : 'ltr';
  state.meta = null;
  route();
}

// ------------------------------------------------------------------ router
const PAGES = { floor: pageFloor, machine: pageMachine, ask: pageAsk, new: pageNew, wo: pageOrders, alerts: pageAlerts, get: pageGet, acc: pageAccuracy };
let routeToken = 0;
async function route() {
  const token = ++routeToken;
  const [, name = 'floor', arg] = location.hash.replace(/^#/, '').split(/[/?]/);
  const params = new URLSearchParams(location.hash.split('?')[1] || '');
  const page = PAGES[name] ? name : 'floor';
  const view = $('#view');
  renderSide(page === 'machine' ? 'floor' : page);
  view.innerHTML = `<div class="skel" style="height:90px"></div><div class="skel" style="height:420px"></div>`;
  try {
    if (!state.meta) await loadMeta();
    if (!state.fleet || state.fleet._lang !== state.lang) { await loadFleet(); state.fleet._lang = state.lang; }
    if (token !== routeToken) return;
    renderSide(page === 'machine' ? 'floor' : page);
    await PAGES[page](view, arg, params, token);
    if (token === routeToken) { window.scrollTo({ top: 0 }); lastRendered = token; if (ride >= 0) drawRide(); }
  } catch (e) {
    if (token !== routeToken) return;
    view.innerHTML = `<div class="card empty">${mascot('sleepy', 120)}<b>${esc(T('error', { e: e.message }))}</b><span>${T('waking')}</span><button class="btn" onclick="location.reload()">↻</button></div>`;
  }
}
window.addEventListener('hashchange', route);

// ------------------------------------------------------------------ "Ride along with Ustad": a 60-second guided walk
let lastRendered = 0, ride = -1;
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const RIDE = [
  { go: '#/floor', el: '.map', k: 'r1' },
  { go: '#/machine/15', el: '#view .dark', k: 'r2' },
  { go: '#/new', el: '#check', k: 'r3', try: async () => { $('[data-pre="1"]')?.click(); await wait(250); $('#check')?.click(); } },
  { go: '#/ask', el: '.composer', k: 'r4', try: async () => { $('#askQ').value = T('r4_q'); $('#askForm').requestSubmit(); } },
  { go: '#/wo', el: '#view .dark', k: 'r5' },
  { go: '#/acc', el: '#savings', k: 'r6' },
];
document.addEventListener('click', (e) => { if (e.target.closest('[data-ride]')) rideTo(0); });
async function rideTo(i) {
  ride = i;
  $$('.ride-hl').forEach((e) => e.classList.remove('ride-hl'));
  document.body.classList.toggle('riding', i >= 0 && i < RIDE.length);
  if (i < 0 || i >= RIDE.length) { $('#ride')?.remove(); ride = -1; return; }
  const s = RIDE[i];
  drawRide();
  if (location.hash !== s.go) { location.hash = s.go; await wait(60); }
  for (let n = 0; n < 80 && lastRendered !== routeToken; n++) await wait(100);   // wait for the page to finish drawing
  if (ride !== i) return;
  const el = $(s.el);
  if (el) { el.classList.add('ride-hl'); const y = el.getBoundingClientRect().top + window.scrollY - 24; window.scrollTo({ top: Math.max(0, y), behavior: 'smooth' }); }
}
function drawRide() {
  const s = RIDE[ride];
  let box = $('#ride');
  if (!box) { box = document.createElement('div'); box.id = 'ride'; box.setAttribute('role', 'dialog'); box.setAttribute('aria-label', T('ride_start')); document.body.appendChild(box); }
  const last = ride === RIDE.length - 1;
  box.innerHTML = `<div class="ride-m">${mascot(last ? 'happy' : 'hello', 70)}</div>
    <div class="ride-b"><div class="ride-n">${T('ride_start').toUpperCase()} · ${ride + 1} / ${RIDE.length}</div><b>${T(s.k + 't')}</b><p>${T(s.k)}</p>
      <div class="ride-a"><button class="btn ghost-d" data-r="x">${T('ride_end')}</button>${ride ? `<button class="btn ghost-d" data-r="-1">${T('ride_back')}</button>` : ''}${s.try ? `<button class="btn aqua" data-r="try">▶ ${T('ride_try')}</button>` : ''}<button class="btn main" data-r="1">${last ? T('ride_done') : T('ride_next')}<span class="go">${ARROW}</span></button></div></div>`;
  box.querySelectorAll('[data-r]').forEach((b) => b.onclick = async () => {
    const r = b.dataset.r;
    if (r === 'x') return rideTo(-1);
    if (r === 'try') { b.disabled = true; await s.try(); return; }
    const next = ride + Number(r);
    rideTo(next >= RIDE.length ? -1 : next);
  });
}

// ------------------------------------------------------------------ factory floor
function floorSVG(machines) {
  const S = 17, byId = Object.fromEntries(machines.map((m) => [m.id, m]));
  const pt = (gx, gy, z = 0) => [(gx - gy) * S * 0.866, (gx + gy) * S * 0.5 - z * S];
  const poly = (ps) => 'M' + ps.map(([x, y]) => `${x.toFixed(1)} ${y.toFixed(1)}`).join(' L') + 'Z';
  const COL = {
    green: ['#00B3A6', '#007E7A', '#34DCC7', '#34DCC7', '#00B3A6', '#A6F4EA'],
    yellow: ['#CFFAF4', '#8FE3D8', '#E8FFFB', '#E8FFFB', '#A6F4EA', '#FFFFFF'],
    red: ['#E5483A', '#B3342A', '#FF8A7A', '#FF7A6A', '#E5483A', '#FFD9D3'],
  };
  const box = (x0, y0, x1, y1, z0, z1, c) =>
    `<path d="${poly([pt(x0, y1, z1), pt(x1, y1, z1), pt(x1, y1, z0), pt(x0, y1, z0)])}" fill="${c[0]}"/>` +
    `<path d="${poly([pt(x1, y0, z1), pt(x1, y1, z1), pt(x1, y1, z0), pt(x1, y0, z0)])}" fill="${c[1]}"/>` +
    `<path d="${poly([pt(x0, y0, z1), pt(x1, y0, z1), pt(x1, y1, z1), pt(x0, y1, z1)])}" fill="${c[2]}"/>`;
  const gyOf = (r) => r * 2.2 + Math.floor(r / 2) * 1.4;
  let minX = 1e9, maxX = -1e9, minY = 1e9, maxY = -1e9;
  const grow = ([x, y]) => { minX = Math.min(minX, x); maxX = Math.max(maxX, x); minY = Math.min(minY, y); maxY = Math.max(maxY, y); };
  let shadows = '', mach = '', poolR = '', poolY = '', beams = '', slabs = '', belts = '', beltLines = '', aisles = '';
  const spots = [], bays = [];
  for (let r = 0; r < 10; r++) for (let c = 0; c < 10; c++) {
    const id = r * 10 + c + 1, gx = c * 2, gy = gyOf(r), m = byId[id] || { status: 'green', risk: 0 };
    const col = COL[m.status] || COL.green;
    const parts = box(gx, gy, gx + 1.1, gy + 1, 0, 0.42, col) + box(gx + 0.18, gy + 0.2, gx + 0.72, gy + 0.72, 0.42, 0.82, col.slice(3));
    const detail = m.status === 'green' ? `<path d="${poly([pt(gx + 0.8, gy + 0.3, 0.42), pt(gx + 1, gy + 0.3, 0.42), pt(gx + 1, gy + 0.5, 0.42), pt(gx + 0.8, gy + 0.5, 0.42)])}" fill="#004D4D" opacity=".55"/>` : '';
    mach += `<g class="m" data-m="${id}" tabindex="0" role="link" aria-label="${T('machine')} ${id} ${pct(m.risk)}" style="animation:lift .6s ${(0.25 + r * 0.04).toFixed(2)}s var(--ease) both${m.status === 'red' ? ',alarm 1.8s 1.4s ease-in-out infinite' : ''}"><title>${T('machine')} ${id} · ${pct(m.risk)}${m.part ? ' · ' + esc(m.part) : ''}</title>${parts}${detail}</g>`;
    shadows += poly([pt(gx + 0.3, gy + 0.3), pt(gx + 1.5, gy + 0.3), pt(gx + 1.5, gy + 1.45), pt(gx + 0.3, gy + 1.45)]);
    [pt(gx, gy, 0.82), pt(gx + 1.1, gy + 1), pt(gx, gy + 1), pt(gx + 1.1, gy)].forEach(grow);
    if (m.status !== 'green') {
      const [cx, cy] = pt(gx + 0.55, gy + 0.5);
      const e = `M${(cx - 30).toFixed(1)} ${cy.toFixed(1)} a30 17 0 1 0 60 0 a30 17 0 1 0 -60 0Z`;
      if (m.status === 'red') {
        poolR += e;
        const a = pt(gx + 0.3, gy + 0.46, 0.82), b = pt(gx + 0.6, gy + 0.46, 0.82);
        beams += `M${a[0].toFixed(1)} ${a[1].toFixed(1)} L${b[0].toFixed(1)} ${b[1].toFixed(1)} L${(b[0] + 2).toFixed(1)} ${(b[1] - 2.6 * S).toFixed(1)} L${(a[0] - 2).toFixed(1)} ${(a[1] - 2.6 * S).toFixed(1)}Z`;
      } else poolY += e;
      spots.push({ m, at: pt(gx + 0.45, gy + 0.46, m.status === 'red' ? 3.2 : 1.3) });
    }
  }
  for (let b = 0; b < 5; b++) {
    const g0 = gyOf(b * 2) - 0.5, g1 = gyOf(b * 2 + 1) + 1.5;
    const sl = [pt(-0.6, g0), pt(19.7, g0), pt(19.7, g1), pt(-0.6, g1)];
    slabs += poly(sl); sl.forEach(grow);
    const bg = gyOf(b * 2) + 1.35;
    belts += poly([pt(-0.3, bg, 0.12), pt(19.4, bg, 0.12), pt(19.4, bg + 0.5, 0.12), pt(-0.3, bg + 0.5, 0.12)]);
    const l1 = pt(-0.3, bg + 0.25, 0.12), l2 = pt(19.4, bg + 0.25, 0.12);
    beltLines += `M${l1.join(' ')} L${l2.join(' ')}`;
    bays.push({ at: pt(-0.6, (g0 + g1) / 2), label: `${T('bay')} ${b + 1} · M${b * 20 + 1}–${b * 20 + 20}` });
    if (b < 4) { const ay = (g1 + gyOf(b * 2 + 2) - 0.5) / 2; const a1 = pt(-0.6, ay), a2 = pt(19.7, ay); aisles += `M${a1.join(' ')} L${a2.join(' ')}`; }
  }
  const VBX = minX - 96, VBY = minY - 30, VBW = maxX - minX + 106, VBH = maxY - minY + 40;
  const P = ([x, y]) => `left:${((x - VBX) / VBW * 100).toFixed(2)}%;top:${((y - VBY) / VBH * 100).toFixed(2)}%`;
  const svg = `<svg role="img" aria-label="${T('live_floor')}" viewBox="${VBX.toFixed(1)} ${VBY.toFixed(1)} ${VBW.toFixed(1)} ${VBH.toFixed(1)}" preserveAspectRatio="xMidYMid meet">
    <path d="${slabs}" fill="rgba(0,46,46,.55)" stroke="rgba(166,244,234,.28)" stroke-width="1.2" style="animation:rise .6s .15s both"/>
    <path d="${aisles}" fill="none" stroke="#34DCC7" stroke-opacity=".55" stroke-width="2" stroke-dasharray="6 14" stroke-linecap="round" style="animation:flow 1.6s linear infinite"/>
    <path d="${belts}" fill="#00393A" stroke="rgba(166,244,234,.25)" stroke-width="1"/>
    <path d="${beltLines}" fill="none" stroke="#A6F4EA" stroke-opacity=".6" stroke-width="1.6" stroke-dasharray="3 9" style="animation:flow 1s linear infinite"/>
    <path d="${poolR}" fill="#FF5B4A" opacity=".55" style="filter:blur(7px)"/><path d="${poolY}" fill="#A6F4EA" opacity=".45" style="filter:blur(7px)"/>
    <path d="${shadows}" fill="rgba(0,20,20,.5)"/>
    ${mach}
    <defs><linearGradient id="beamg" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="#FF8A7A" stop-opacity=".85"/><stop offset="1" stop-color="#FF5B4A" stop-opacity="0"/></linearGradient></defs>
    <path d="${beams}" fill="url(#beamg)" pointer-events="none" style="animation:rise .6s 1.2s both"/>
  </svg>`;
  const top = spots.sort((a, b) => b.m.risk - a.m.risk).slice(0, 6);
  const over = bays.map((b) => `<div class="bay" style="${P(b.at)}">${b.label}</div>`).join('') +
    top.map((s, i) => {
      const red = s.m.status === 'red';
      return `<a class="beacon" href="#/machine/${s.m.id}" style="${P(s.at)};animation-delay:${(1 + i * 0.12).toFixed(2)}s"><span class="l" style="background:${red ? '#FFD9D3' : '#E8FFFB'}">M${s.m.id} · ${red ? pct(s.m.risk) : T('watch').toLowerCase()}</span><span class="dot"><i style="background:${red ? '#FF5B4A' : '#A6F4EA'}"></i><i style="background:${red ? '#FF5B4A' : '#A6F4EA'}"></i></span></a>`;
    }).join('');
  return { svg, over, ratio: VBW / VBH };
}

async function pageFloor(view, _a, params) {
  const [f, acc] = await Promise.all([state.fleet, api(`api/accuracy?lang=${state.lang}`)]);
  const c = f.counts, n = f.machines.length;
  const risky = f.machines.filter((m) => m.status !== 'green').sort((a, b) => b.risk - a.risk);
  const reds = risky.filter((m) => m.status === 'red');
  const fl = floorSVG(f.machines);
  const healthPct = Math.round(c.green / n * 100);
  const start = new Date(f.start.replace(' ', 'T')), end = new Date(f.end.replace(' ', 'T')), cur = new Date(f.time.replace(' ', 'T'));
  const hours = Math.round((end - start) / 36e5), at = Math.round((cur - start) / 36e5);
  const title = reds.length === 0 ? T('all_good') : reds.length === 1 ? T('need_one') : T('need_tonight', { n: reds.length });
  view.innerHTML = `
  <header class="head">
    <div class="grow"><div class="eyebrow">${T('plant')} · ${fmtTime(f.time)}</div><h1>${title}</h1></div>
    <button class="btn ride-btn" data-ride>${mascot('hello', 30)}${T('ride_start')}</button>
    <form id="find" class="btn" style="padding:0 18px;min-width:230px" role="search">${svgI('<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>', 17, '#4D7471')}<input aria-label="${T('find')}" placeholder="${T('find')}" inputmode="numeric" style="border:0;outline:0;background:transparent;font:600 14px var(--body);color:var(--ink);flex:1;min-width:0"></form>
    ${reds.length ? `<button class="btn main" id="sendAll">${reds.length === 1 ? T('send_wo1') : T('send_wo', { n: reds.length })}<span class="go">${ARROW}</span></button>` : ''}
  </header>
  <section class="dark floor">
    <div class="sweep" style="left:0"></div>
    <div class="top"><div><div class="title">${T('live_floor')}</div><div class="sub">${T('floor_sub')}</div></div>
      <div class="legend"><span><i style="background:#34DCC7"></i>${T('healthy')}</span><span><i style="background:#E8FFFB"></i>${T('watch')}</span><span><i style="background:#FF5B4A"></i>${T('at_risk')}</span></div></div>
    <div class="map"><div class="mapin" style="position:absolute">${fl.svg}${fl.over}</div></div>
    <div class="clock"><div class="lbl"><span>${T('clock')}</span><span style="display:flex;gap:6px"><button data-step="-1" aria-label="-1h">−1h</button><button data-step="1" aria-label="+1h">+1h</button><button data-demo>${T('demo_time')}</button></span></div>
      <input type="range" min="0" max="${hours}" value="${at}" aria-label="${T('clock')}" id="clockR"><div class="lbl"><span id="clockT">${fmtTime(f.time)}</span><span>${fmtTime(f.start)} → ${fmtTime(f.end)}</span></div></div>
    <div class="health">
      <div class="glass-d g"><div style="align-self:flex-start;font-size:12px;font-weight:800;letter-spacing:.12em;color:var(--light)">${T('plant_health')}</div>
        <svg role="img" aria-label="${healthPct}%" viewBox="0 0 220 128" style="width:230px;max-width:100%">
          <defs><linearGradient id="qg" x1="0" x2="1"><stop offset="0" stop-color="#00B3A6"/><stop offset="1" stop-color="#A6F4EA"/></linearGradient></defs>
          <path d="M20 115 A90 90 0 0 1 200 115" fill="none" stroke="rgba(166,244,234,.14)" stroke-width="16" stroke-linecap="round"/>
          <path d="M20 115 A90 90 0 0 1 200 115" fill="none" stroke="url(#qg)" stroke-width="16" stroke-linecap="round" stroke-dasharray="283" stroke-dashoffset="${(283 * (1 - healthPct / 100)).toFixed(1)}" style="animation:arc 1.4s .4s var(--ease) both"/>
          <text x="110" y="100" text-anchor="middle" font-family="Bricolage Grotesque" font-size="46" font-weight="700" fill="#E8FFFB">${healthPct}%</text></svg>
        <div style="font-size:13px;color:var(--light);text-align:center">${T('health_line', { g: c.green, y: c.yellow, r: c.red })}</div></div>
      <div class="tiles"><div style="background:${c.red ? '#FF5B4A' : 'rgba(232,255,251,.1)'};color:#fff"><div class="num" style="font-size:34px;line-height:1">${c.red}</div><div style="font-size:13px;font-weight:700;margin-top:4px">${T('risk24')}</div></div>
        <div style="background:#34DCC7;color:#002B2B"><div class="num" style="font-size:34px;line-height:1">${acc.warning_hours}h</div><div style="font-size:13px;font-weight:700;margin-top:4px">${T('early')}</div></div></div>
    </div>
  </section>
  <section class="row wrap-md" style="flex:1">
    <div class="card" style="flex:1;min-width:0;padding:20px 22px;display:flex;flex-direction:column;gap:14px;animation-delay:.2s">
      <div style="display:flex;justify-content:space-between;align-items:baseline"><h2>${T('needs_now')}</h2><a href="#/wo" style="font-size:13px;font-weight:800">${T('all_wo')}</a></div>
      ${risky.length ? `<div class="grid4" style="grid-template-columns:repeat(${Math.min(5, risky.length)},minmax(0,1fr));flex:1">${risky.slice(0, 5).map((m, i) => {
        const red = m.status === 'red';
        return `<a class="alert-tile" href="#/machine/${m.id}" style="background:${red ? '#FFF1EE' : '#EFFFFC'};animation:rise .4s ${(0.3 + i * 0.06).toFixed(2)}s both">
          <div style="display:flex;justify-content:space-between;align-items:center"><span class="num" style="font-size:24px">M${m.id}</span><span style="font-size:12px;font-weight:800;color:${red ? '#C2362B' : '#007E7A'}">${pct(m.risk)}</span></div>
          <div class="bar" style="background:rgba(0,43,43,.08)"><i style="width:${Math.max(4, m.risk * 100)}%;background:${red ? '#FF5B4A' : '#34DCC7'}"></i></div>
          <div style="font-size:13px;font-weight:700;line-height:1.3">${esc(m.part)}</div>
          <div style="font-size:12px;color:var(--ink2);margin-top:auto">${red ? T('at_risk') : T('on_watch')}</div></a>`;
      }).join('')}</div>` : `<div class="empty">${mascot('sleepy', 90)}<b>${T('nothing_now')}</b><span>${T('nothing_now2')}</span></div>`}
    </div>
    <div class="card" style="width:330px;flex-shrink:0;padding:20px 22px;display:flex;flex-direction:column;gap:12px;animation-delay:.28s">
      <h2>${T('proven')}</h2>
      <div style="display:flex;align-items:baseline;gap:8px;flex-wrap:wrap"><span class="num" style="font-size:44px;color:var(--teal);line-height:1">${acc.caught}/${acc.events}</span><span style="font-size:13px;color:var(--ink2);font-weight:600">${T('caught')}</span></div>
      ${[['precision', acc.precision], ['recall', acc.recall], ['f1', acc.f1]].map(([k, v]) => `<div style="display:flex;align-items:center;gap:10px"><span style="width:72px;font-size:13px;font-weight:700;color:var(--ink2)">${T(k)}</span><div class="bar" style="flex:1"><i style="width:${v * 100}%;background:linear-gradient(90deg,#00B3A6,#34DCC7)"></i></div><span style="width:50px;text-align:right;font-size:13px;font-weight:800">${(v * 100).toFixed(1)}%</span></div>`).join('')}
      <a href="#/acc" style="font-size:13px;font-weight:800;margin-top:auto">${T('nav_acc')} →</a>
    </div>
  </section>`;
  const fitMap = () => {
    const box = $('.map'), inn = $('.mapin');
    if (!box || !inn) return;
    const W = box.clientWidth, H = box.clientHeight;
    const w = Math.min(W, H * fl.ratio), h = w / fl.ratio;
    Object.assign(inn.style, { width: `${w}px`, height: `${h}px`, left: `${(W - w) / 2}px`, top: `${(H - h) / 2}px` });
  };
  fitMap();
  new ResizeObserver(fitMap).observe($('.map'));
  $('.map svg').addEventListener('click', (e) => { const g = e.target.closest('g.m'); if (g) location.hash = `#/machine/${g.dataset.m}`; });
  $('.map svg').addEventListener('keydown', (e) => { const g = e.target.closest('g.m'); if (g && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); location.hash = `#/machine/${g.dataset.m}`; } });
  $('#find').onsubmit = (e) => { e.preventDefault(); const v = parseInt($('#find input').value, 10); if (v) location.hash = `#/machine/${v}`; };
  const setTs = async (h) => {
    const d = new Date(start.getTime() + h * 36e5);
    const p = (x) => String(x).padStart(2, '0');
    state.ts = `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:00`;
    await loadFleet(); state.fleet._lang = state.lang;
    route();
  };
  const r = $('#clockR');
  r.oninput = () => { const d = new Date(start.getTime() + r.value * 36e5); $('#clockT').textContent = fmtTime(`${d.getFullYear()}-${d.getMonth() + 1}-${d.getDate()} ${String(d.getHours()).padStart(2, '0')}:00`); };
  r.onchange = () => setTs(+r.value);
  $$('[data-step]').forEach((b) => b.onclick = () => setTs(Math.min(hours, Math.max(0, at + +b.dataset.step))));
  $('[data-demo]').onclick = async () => { state.ts = null; await loadFleet(); state.fleet._lang = state.lang; route(); };
  const send = $('#sendAll');
  if (send) send.onclick = async () => {
    send.disabled = true; send.firstChild.textContent = T('sending');
    try {
      const res = await api('api/automate', { method: 'POST', body: { ts: f.time, lang: state.lang } });
      toast(T('sent_n', { n: res.results.length }));
      state.selectedWO = res.results[0]?.work_order?.id;
      await loadFleet(); state.fleet._lang = state.lang;
      location.hash = '#/wo';
    } catch (e) { toast(T('error', { e: e.message }), true); send.disabled = false; }
  };
}

// ------------------------------------------------------------------ machine
function machineDrawing(comp, status) {
  const hot = status === 'red', watch = status === 'yellow';
  const hi = (c) => comp === c && (hot || watch);
  const hc = hot ? '#FF5B4A' : '#E8FFFB', hs = hot ? '#FFD9D3' : '#34DCC7';
  const label = { comp1: [125, 66], comp2: [218, 104], comp3: [360, 62], comp4: [258, 100] }[comp] || [258, 100];
  return `<svg role="img" aria-label="${T('motor')} + ${T('pump')}" viewBox="0 0 470 270" style="width:100%;flex:1;margin-top:6px">
  <defs><linearGradient id="mt" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#34DCC7"/><stop offset="1" stop-color="#007E7A"/></linearGradient>
  <linearGradient id="pp" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#A6F4EA"/><stop offset="1" stop-color="#00B3A6"/></linearGradient>
  <radialGradient id="hot"><stop offset="0" stop-color="${hot ? '#FF5B4A' : '#A6F4EA'}" stop-opacity=".9"/><stop offset="1" stop-color="${hot ? '#FF5B4A' : '#A6F4EA'}" stop-opacity="0"/></radialGradient></defs>
  <ellipse cx="235" cy="236" rx="215" ry="14" fill="rgba(0,0,0,.28)"/>
  <rect x="22" y="206" width="426" height="22" rx="6" fill="#003B3B" stroke="rgba(166,244,234,.3)"/>
  <rect x="52" y="186" width="150" height="20" rx="4" fill="#004D4D"/><rect x="300" y="186" width="120" height="20" rx="4" fill="#004D4D"/>
  ${hot || watch ? `<circle cx="${label[0]}" cy="${comp === 'comp3' ? 128 : 133}" r="${comp === 'comp1' || comp === 'comp3' ? 90 : 62}" fill="url(#hot)" style="animation:alarm 1.6s ease-in-out infinite"/>` : ''}
  <g style="animation:rise .6s .3s both">
    <rect x="40" y="78" width="170" height="110" rx="22" fill="${hi('comp1') ? hc : 'url(#mt)'}" ${hi('comp1') ? `stroke="${hs}" stroke-width="2"` : ''}/>
    <g stroke="#004D4D" stroke-opacity=".45" stroke-width="3" stroke-linecap="round">${[66, 84, 102, 120, 138, 156, 174].map((x) => `<line x1="${x}" y1="90" x2="${x}" y2="176"/>`).join('')}</g>
    <rect x="92" y="56" width="62" height="26" rx="6" fill="#00B3A6"/><rect x="102" y="62" width="42" height="6" rx="3" fill="#004D4D" opacity=".5"/>
    <rect x="200" y="114" width="36" height="38" rx="6" fill="${hi('comp2') ? hc : '#007E7A'}" ${hi('comp2') ? `stroke="${hs}" stroke-width="2"` : ''}/>
    <text x="125" y="140" text-anchor="middle" font-family="Bricolage Grotesque" font-size="15" font-weight="700" fill="#002B2B">${T('motor')}</text></g>
  <g style="animation:rise .6s .5s both"><rect x="236" y="104" width="44" height="58" rx="10" fill="${hi('comp4') ? hc : '#00B3A6'}" stroke="${hi('comp4') ? hs : '#007E7A'}" stroke-width="2"/>
    <g stroke="${hi('comp4') ? hs : '#004D4D'}" stroke-width="2" opacity=".8"><line x1="250" y1="108" x2="250" y2="158"/><line x1="266" y1="108" x2="266" y2="158"/></g></g>
  <g style="animation:rise .6s .4s both"><rect x="280" y="120" width="26" height="26" rx="5" fill="#007E7A"/>
    <circle cx="360" cy="128" r="64" fill="${hi('comp3') ? hc : 'url(#pp)'}" ${hi('comp3') ? `stroke="${hs}" stroke-width="2"` : ''}/>
    <circle cx="360" cy="128" r="30" fill="${hi('comp3') ? '#FF8A7A' : '#00B3A6'}" stroke="#004D4D" stroke-opacity=".35" stroke-width="3"/>
    <g style="transform-origin:360px 128px;animation:spin 6s linear infinite"><path d="M360 104v48M336 128h48M343 111l34 34M377 111l-34 34" stroke="#004D4D" stroke-width="4" stroke-linecap="round" opacity=".55"/></g>
    <rect x="392" y="52" width="34" height="40" rx="6" fill="#34DCC7"/><rect x="386" y="44" width="46" height="12" rx="4" fill="#A6F4EA"/>
    <text x="360" y="212" text-anchor="middle" font-family="Bricolage Grotesque" font-size="15" font-weight="700" fill="#A6F4EA">${T('pump')}</text></g>
  </svg>`;
}

function spark(series, color) {
  const v = series.filter((x) => x != null);
  if (v.length < 2) return '';
  const lo = Math.min(...v), hi = Math.max(...v), span = hi - lo || 1;
  const pts = v.map((y, i) => `${(i / (v.length - 1) * 200).toFixed(1)},${(36 - (y - lo) / span * 32).toFixed(1)}`).join(' ');
  return `<svg aria-hidden="true" viewBox="0 0 200 40" preserveAspectRatio="none" style="width:100%;height:38px"><polyline points="${pts}" fill="none" stroke="${color}" stroke-width="2" stroke-linejoin="round" vector-effect="non-scaling-stroke" stroke-dasharray="1200" style="animation:draw 1.4s .3s var(--ease) both"/></svg>`;
}

async function pageMachine(view, arg) {
  const mid = parseInt(arg, 10);
  const q = new URLSearchParams({ lang: state.lang });
  if (state.fleet?.time) q.set('ts', state.fleet.time);
  let m;
  try { m = await api(`api/machine/${mid}?${q}`); } catch (e) {
    view.innerHTML = `<div class="card empty">${mascot('thinking', 120)}<b>${T('not_found', { m: esc(arg) })}</b><a class="btn" href="#/floor">${T('back')}</a></div>`; return;
  }
  const red = m.status === 'red', yel = m.status === 'yellow';
  const bay = `${T('bay')} ${Math.ceil(m.id / 20)}`;
  const chip = red ? `<span class="chip red">${T('fail_likely')}</span>` : yel ? `<span class="chip watch">${T('watch_chip')}</span>` : `<span class="chip ok">${T('healthy_chip')}</span>`;
  const sev = (c) => Math.abs(c) >= 0.15 ? 'red' : Math.abs(c) >= 0.05 ? 'watch' : 'ok';
  const evColor = { failure: ['#FF5B4A', '#FFD9D3'], replacement: ['#00B3A6', '#CFF3EC'], error: ['#A6F4EA', '#E8FFFB'] };
  view.innerHTML = `
  <header class="head">
    <a href="#/floor" aria-label="${T('back')}" class="btn" style="width:48px;padding:0;min-height:48px">${svgI('<path d="M19 12H5M11 6l-6 6 6 6"/>', 20, '#004D4D', 2.4)}</a>
    <div class="grow"><div class="eyebrow">${T('model_age', { bay, model: esc(String(m.model || '').toUpperCase()), age: m.age_years ?? '?' })}</div><h1>${T('machine')} ${m.id}</h1></div>
    <a class="btn" href="#/ask?m=${m.id}&part=${encodeURIComponent(m.part)}">${T('ask_fix')}</a>
    <button class="btn main" id="sendOne">${T('send_one')}<span class="go">${ARROW}</span></button>
  </header>
  <section class="dark row wrap-md" style="min-height:430px;flex-shrink:0;gap:0">
    <div style="width:500px;flex-shrink:0;padding:24px 10px 20px 26px;display:flex;flex-direction:column">
      <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">${chip}<span style="font-size:13px;color:var(--light)">${T('checked', { t: fmtTime(m.time) })}</span></div>
      ${machineDrawing(m.component, m.status)}
      <div style="display:flex;align-items:center;gap:10px"><span class="chip ${red ? 'redsoft' : 'watch'}" style="font-size:13px">${esc(m.part)} · ${pct(m.risk)}</span></div>
      ${red ? outlookHTML(m.risk) : ''}
    </div>
    <div style="flex:1;min-width:0;padding:24px 26px 24px 10px;display:flex;flex-direction:column;gap:12px">
      <div style="display:flex;align-items:center;gap:10px"><span style="width:44px;flex-shrink:0">${mascot(red ? 'focused' : 'happy', 44)}</span><h2>${T('why')}</h2></div>
      ${m.reasons.map((r, i) => `<div class="reason" style="animation-delay:${(0.2 + i * 0.06).toFixed(2)}s"><span class="n" style="background:${i < 2 && red ? '#FF8A7A' : '#A6F4EA'}">${i + 1}</span><span>${esc(r)}</span></div>`).join('')}
      <div style="margin-top:auto;display:flex;align-items:center;gap:12px;background:var(--mist);color:var(--ink);border-radius:18px;padding:12px 16px">
        <span style="width:40px;height:40px;border-radius:50%;background:var(--deep);color:var(--aqua);display:flex;align-items:center;justify-content:center;font-weight:800;font-size:14px;flex-shrink:0">${esc(m.assign.name.split(' ').map((w) => w[0]).join('').slice(0, 2))}</span>
        <span style="flex:1;font-size:14px;line-height:1.4">${T('goes_to', { who: esc(m.assign.name), trade: esc(m.assign.trade), prio: esc(m.assign.priority.split(' - ')[0]), sla: esc(m.assign.sla.toLowerCase()) })}</span></div>
    </div>
  </section>
  <section class="grid4">${m.sensors.map((s, i) => {
    const k = sev(s.change), color = k === 'red' ? '#FF5B4A' : k === 'watch' ? '#34DCC7' : '#00B3A6';
    const mx = Math.max(s.now || 0, s.normal || 0) || 1;
    const chg = s.change == null ? '' : k === 'ok' ? T('normal') : `${s.change > 0 ? '+' : ''}${Math.round(s.change * 100)}%`;
    return `<div class="card lift" style="padding:16px 18px;display:flex;flex-direction:column;gap:8px;animation-delay:${(0.18 + i * 0.06).toFixed(2)}s">
      <div style="display:flex;justify-content:space-between;align-items:center"><span style="font-size:14px;font-weight:700;color:var(--ink2)">${T('s_' + s.key)}</span><span class="chip ${k === 'red' ? 'redsoft' : k === 'watch' ? 'watch' : 'ok'}">${chg}</span></div>
      <div class="num" style="font-size:28px">${s.now ?? '–'} <span style="font-size:15px">${s.unit}</span></div>
      ${spark(s.series, color)}
      <div style="display:flex;align-items:center;gap:8px"><span style="width:46px;font-size:11px;font-weight:700;color:var(--ink3)">${T('last24')}</span><div class="bar" style="flex:1"><i style="width:${(s.now || 0) / mx * 100}%;background:${color}"></i></div></div>
      <div style="display:flex;align-items:center;gap:8px"><span style="width:46px;font-size:11px;font-weight:700;color:var(--ink3)">${T('normal')}</span><div class="bar" style="flex:1"><i style="width:${(s.normal || 0) / mx * 100}%;background:#A6F4EA"></i></div></div>
      <div style="font-size:12px;color:var(--ink3)">${T('normal_for', { v: `${s.normal ?? '–'} ${s.unit}` })}</div></div>`;
  }).join('')}</section>
  <section class="card" style="padding:20px 24px;display:flex;flex-direction:column;gap:14px;animation-delay:.3s">
    <div style="display:flex;justify-content:space-between;align-items:baseline;flex-wrap:wrap;gap:8px"><h2>${T('hist')}</h2><span style="font-size:13px;font-weight:700;color:var(--ink3)">${T('hist_count', { n: m.total_failures })}</span></div>
    ${m.events.length ? `<div class="tl">${m.events.map((e, i) => `<div class="ev" style="animation-delay:${(0.35 + i * 0.05).toFixed(2)}s">
      <i style="background:${evColor[e.kind][0]};box-shadow:0 0 0 4px #fff,0 0 0 6px ${evColor[e.kind][1]}"></i>
      <span style="font-size:11px;font-weight:800;letter-spacing:.08em;color:var(--ink3);margin-top:8px">${fmtTime(e.date).split(',')[0].toUpperCase()}</span>
      <span style="font-size:15px;font-weight:800">${esc(e.kind === 'error' ? T('ev_error', { e: e.error }) : T(e.kind === 'failure' ? 'ev_failure' : 'ev_repl', { p: e.part }))}</span></div>`).join('')}</div>` : `<div class="muted">${T('no_hist')}</div>`}
    ${m.summary.length ? `<div class="note">${INFO}<span>${m.summary.slice(0, 2).map(esc).join('<br>')}</span></div>` : ''}
    <details style="font-size:13px;color:var(--ink2)"><summary style="cursor:pointer;font-weight:800;color:var(--teal)">${T('truth')}</summary>
      <p>${m.label && m.label !== 'none' ? T('truth_yes', { p: esc(state.meta.parts[m.label] || m.label) }) : T('truth_no')}</p></details>
  </section>`;
  $('#sendOne').onclick = async (e) => {
    const b = e.currentTarget; b.disabled = true;
    try {
      const res = await api('api/automate', { method: 'POST', body: { ts: m.time, machine_id: m.id, lang: state.lang, alert: red } });
      const wo = res.results[0]?.work_order;
      if (wo) { toast(T('wo_made', { id: wo.id, who: esc(wo.assigned_to) })); state.selectedWO = wo.id; }
      await loadFleet(); state.fleet._lang = state.lang;
      location.hash = '#/wo';
    } catch (err) { toast(T('error', { e: err.message }), true); b.disabled = false; }
  };
}

// ------------------------------------------------------------------ ask
const MANUAL_FILES = [['ABB', 'abb_lv_motor_manual.pdf'], ['Grundfos', 'grundfos_cr_pump_manual.pdf']];
const manualFile = (title) => (MANUAL_FILES.find(([k]) => String(title).includes(k)) || [])[1];
const LANG_KEY = { english: 'lang_en', roman_urdu: 'lang_roman_urdu', urdu: 'lang_urdu' };

function answerHTML(turn, idx) {
  if (turn.loading) return `<div style="display:flex;align-items:center;gap:14px;animation:rise .3s both"><span style="width:64px">${mascot('thinking', 64)}</span><span style="color:var(--light);font-weight:700">${T('reading')}</span></div>`;
  if (turn.err) return `<div class="safety">${WARN}${esc(T('error', { e: turn.err }))}</div>`;
  const a = turn.a, rtl = a.language === 'urdu' ? ' rtl' : '';
  const cites = a.citations || [];
  if (a.small_talk) return `
  <div style="display:flex;align-items:flex-end;gap:12px;animation:rise .3s both">
    <span style="width:54px;flex-shrink:0">${mascot('hello', 54)}</span>
    <div class="glass-d ans" style="max-width:560px;gap:10px"><div class="lead${rtl}" style="font-size:17px">${esc(a.answer)}</div>
      <div><button class="btn ghost-d" data-say="${idx}">🔊 ${T('listen')}</button></div></div>
  </div>`;
  return `
  <div class="trace"><span>${CHECK}${T('searched')}</span><span>${CHECK}${T('matched', { n: cites.length || a.sources.length })}</span><span>${CHECK}${T('answered_in', { l: T(LANG_KEY[a.language] || 'lang_en') })}</span></div>
  <div class="glass-d ans">
    ${a.offline ? `<div class="note" style="background:rgba(166,244,234,.12);color:var(--mist)">${T('offline')}</div>` : ''}
    <div class="lead${rtl}">${esc(a.answer)}</div>
    ${a.safety ? `<div class="safety${rtl}">${WARN}<span>${esc(a.safety)}</span></div>` : ''}
    <div class="${rtl}" style="display:flex;flex-direction:column;gap:2px">${a.steps.map((s, i) => { const pf = (a.proofs || [])[i]; const f = pf && manualFile(pf.manual);
      return `<div class="step" style="animation-delay:${(0.1 + i * 0.06).toFixed(2)}s"><b>${i + 1}</b><span>${esc(s)}${pf ? `<a class="proof" dir="ltr" ${f ? `href="manuals/${f}#page=${pf.page}" target="_blank" rel="noopener"` : ''} title="${esc(T('proof_tip'))}">“${esc(pf.quote)}” <em>${esc(String(pf.manual).split(' ')[0])} p.${esc(pf.page)}</em></a>` : ''}</span></div>`; }).join('')}</div>
    ${cites.length ? `<div style="display:flex;gap:6px;flex-wrap:wrap">${cites.map((c) => `<span class="chip" style="background:var(--light);color:var(--ink)">${esc(String(c.manual).split(' ')[0])} p.${esc(c.page)}</span>`).join('')}</div>` : ''}
    ${a.history_note || (a.history_lines || []).length ? `<details><summary style="cursor:pointer;font-size:13px;font-weight:800;color:var(--light)">${T('history_used')}</summary><div class="${rtl}" style="font-size:14px;line-height:1.6;margin-top:6px">${a.history_note ? esc(a.history_note) + '<br>' : ''}${(a.history_lines || []).map((l) => '• ' + esc(l)).join('<br>')}</div></details>` : ''}
    <div style="display:flex;gap:10px;flex-wrap:wrap;padding-top:4px">
      <button class="btn aqua" data-wo="${idx}">${T('make_wo')}</button>
      <button class="btn ghost-d" data-say="${idx}">🔊 ${T('listen')}</button>
      ${cites[0] && manualFile(cites[0].manual) ? `<a class="btn ghost-d" target="_blank" rel="noopener" href="manuals/${manualFile(cites[0].manual)}#page=${cites[0].page}">${T('open_page', { p: cites[0].page })}</a>` : ''}
    </div>
  </div>`;
}

// Read an answer aloud (Urdu answers in an Urdu voice). A second click stops it.
let voice = null;
const listenLabel = () => '🔊 ' + T('listen');
async function sayAnswer(a, btn) {
  const wasPlaying = btn.dataset.playing;
  if (voice) { voice.pause(); voice = null; }
  $$('[data-say]').forEach((b) => { b.innerHTML = listenLabel(); delete b.dataset.playing; });
  if (wasPlaying) return;
  const noRef = (s) => String(s || '').replace(/\([^)]*p\.\s*\d+[^)]*\)/g, '').trim();
  const text = [noRef(a.answer), noRef(a.safety), ...a.steps.map((s, i) => `${i + 1}. ${noRef(s)}`)].filter(Boolean).join('\n');
  btn.innerHTML = '⏳ ' + T('listen_wait');
  try {
    const r = await fetch('api/speak', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ text, language: a.language }) });
    if (!r.ok) throw new Error('speech');
    voice = new Audio(URL.createObjectURL(await r.blob()));
    btn.dataset.playing = '1';
    btn.innerHTML = '⏹ ' + T('listen_stop');
    voice.onended = () => { voice = null; delete btn.dataset.playing; btn.innerHTML = listenLabel(); };
    await voice.play();
  } catch (e) {
    voice = null; delete btn.dataset.playing; btn.innerHTML = listenLabel();
    toast(T('listen_fail'), true);
  }
}

async function pageAsk(view, _a, params) {
  const mno = params.get('m') || '';
  const preset = params.get('part') ? ({ en: `Machine ${mno}: ${params.get('part')} risk is high. What should I check?`, ru: `Machine ${mno} ka ${params.get('part')} kharab hone wala hai. Kya check karun?`, ur: `مشین ${mno} کا ${params.get('part')} خراب ہونے والا ہے۔ کیا چیک کروں؟` })[state.lang] : '';
  const last = [...state.chat].reverse().find((c) => c.a);
  const draw = () => {
    const thread = state.chat.length ? state.chat.map((c, i) => `
      <div class="q-bub"><div class="${/[؀-ۿ]/.test(c.q) ? 'rtl' : ''}">${esc(c.q)}</div>${c.mno ? `<span style="font-size:12px;color:var(--light)">${T('machine')} ${esc(c.mno)}</span>` : ''}</div>
      ${answerHTML(c, i)}`).join('') :
      `<div class="empty" style="color:var(--light);flex:1">${mascot('hello', 150)}<b style="color:var(--mist)">${T('ask_hello')}</b><span>${T('ask_hello2')}</span></div>`;
    $('#thread').innerHTML = thread;
    $('#thread').scrollTop = 1e9;
    $$('#thread [data-wo]').forEach((b) => b.onclick = () => makeWO(+b.dataset.wo, b));
    $$('#thread [data-say]').forEach((b) => b.onclick = () => sayAnswer(state.chat[+b.dataset.say].a, b));
    const la = [...state.chat].reverse().find((c) => c.a)?.a;
    $('#srcs').innerHTML = la ? (la.citations.length ? la.citations : la.sources.slice(0, 2)).map((c, i) => {
      const src = la.sources.find((s) => s.page === c.page && String(s.manual) === String(c.manual)) || {};
      const f = manualFile(c.manual);
      return `<a ${f ? `href="manuals/${f}#page=${c.page}" target="_blank" rel="noopener"` : ''} style="display:flex;gap:12px;align-items:center;color:var(--mist)">
        <svg aria-hidden="true" width="46" height="58" viewBox="0 0 46 58" style="flex-shrink:0"><rect x=".5" y=".5" width="45" height="57" rx="7" fill="#E8FFFB"/><rect x="7" y="8" width="20" height="4" rx="2" fill="#007E7A"/><rect x="7" y="17" width="32" height="3" rx="1.5" fill="#A6F4EA"/><rect x="5" y="${22 + (i % 2) * 14}" width="36" height="8" rx="3" fill="#34DCC7" opacity=".55"/><rect x="7" y="24" width="28" height="3" rx="1.5" fill="#A6F4EA"/><rect x="7" y="31" width="32" height="3" rx="1.5" fill="#A6F4EA"/><rect x="7" y="38" width="24" height="3" rx="1.5" fill="#A6F4EA"/><rect x="7" y="45" width="30" height="3" rx="1.5" fill="#A6F4EA"/><text x="38" y="53" text-anchor="end" font-family="Manrope" font-size="7" font-weight="800" fill="#004D4D">${esc(c.page)}</text></svg>
        <div style="min-width:0"><div style="font-size:14px;font-weight:800">${esc(c.manual)} · p.${esc(c.page)}</div><div style="font-size:12px;color:var(--light);line-height:1.4;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden">${esc((src.text || '').slice(0, 140))}</div></div></a>`;
    }).join('') : `<div style="font-size:13px;color:var(--light)">${T('no_sources')}</div>`;
  };
  view.innerHTML = `
  <section class="dark ask">
    <div style="position:absolute;width:520px;height:520px;left:180px;top:-300px;border-radius:50%;background:radial-gradient(circle,rgba(52,220,199,.45),transparent 65%);filter:blur(10px);pointer-events:none"></div>
    <div class="chat">
      <header style="display:flex;align-items:center;gap:16px;flex-wrap:wrap">
        <div style="flex-shrink:0;width:70px;margin:-8px 0 -6px;filter:drop-shadow(0 0 18px rgba(52,220,199,.45));animation:floaty 4s ease-in-out infinite">${mascot('hello', 70)}</div>
        <div style="flex:1;min-width:200px"><h1 style="font-size:28px;margin:0">${T('ask_title')}</h1><div style="font-size:14px;color:var(--light);margin-top:2px">${T('ask_sub')}</div></div>
        <div class="seg dk" role="group" aria-label="Answer language">${[[null, 'same_lang'], ['english', 'lang_en'], ['roman_urdu', 'lang_roman_urdu'], ['urdu', 'lang_urdu']].map(([v, k]) => `<button data-rl="${v ?? ''}" class="${state.replyLang === v ? 'on' : ''}">${T(k)}</button>`).join('')}</div>
      </header>
      <div class="thread" id="thread" aria-live="polite"></div>
      <form id="askForm" style="display:flex;flex-direction:column;gap:8px">
        <div class="composer">
          <label for="askQ" class="sr">${T('placeholder')}</label>
          <textarea id="askQ" rows="1" dir="auto" autocomplete="off" placeholder="${T('placeholder')}">${esc(preset)}</textarea>
          <label class="mno-pill" title="${T('mno')}"><span>${T('machine')}</span><input id="askM" inputmode="numeric" maxlength="4" placeholder="—" aria-label="${T('mno')}" value="${esc(mno)}"></label>
          <button type="button" class="icon-btn" id="mic" aria-label="${T('speak')}" style="background:#CFF3EC">${svgI('<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/>', 20, '#004D4D')}</button>
          <button class="icon-btn" aria-label="${T('send')}" style="background:var(--deep)">${svgI('<path d="M5 12h14M13 6l6 6-6 6"/>', 20, '#34DCC7', 2.6)}</button>
        </div>
        <div id="askHint" class="ask-hint">${T('thinking_line')}</div>
      </form>
    </div>
    <aside class="side-col">
      <div class="glass-d" style="padding:18px;display:flex;flex-direction:column;gap:12px"><div style="font-size:12px;font-weight:800;letter-spacing:.12em;color:var(--light)">${T('sources')}</div><div id="srcs" style="display:flex;flex-direction:column;gap:12px"></div>
        <div style="font-size:12px;color:var(--light);line-height:1.45;border-top:1px solid rgba(166,244,234,.14);padding-top:10px">${T('sources_note')}</div></div>
      <div class="glass-d" style="padding:18px;display:flex;flex-direction:column;gap:9px"><div style="font-size:12px;font-weight:800;letter-spacing:.12em;color:var(--light)">${T('try_asking')}</div>
        ${state.meta.examples.slice(0, 5).map((q) => `<button class="k-chip${/[؀-ۿ]/.test(q) ? ' rtl' : ''}" data-q="${esc(q)}">${esc(q)}</button>`).join('')}</div>
      <div class="glass-d" style="padding:16px 18px;display:flex;align-items:center;gap:14px">
        <div style="display:flex;align-items:flex-end;gap:3px;height:30px">${[10, 18, 26, 14, 22, 30, 16, 24, 12].map((h) => `<span style="width:4px;height:${h}px;border-radius:99px;background:var(--aqua)"></span>`).join('')}</div>
        <div style="font-size:13px;line-height:1.4">${T('voice_card')}</div></div>
    </aside>
  </section>`;
  draw();
  $$('[data-rl]').forEach((b) => b.onclick = () => { state.replyLang = b.dataset.rl || null; $$('[data-rl]').forEach((x) => x.classList.toggle('on', x === b)); });
  const q$ = $('#askQ');
  const growQ = () => { q$.style.height = 'auto'; q$.style.height = Math.min(q$.scrollHeight, 132) + 'px'; };
  q$.oninput = growQ;
  q$.onkeydown = (e) => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); $('#askForm').requestSubmit(); } };
  $$('[data-q]').forEach((b) => b.onclick = () => { q$.value = b.dataset.q; growQ(); q$.focus(); });
  $('#askForm').onsubmit = async (e) => {
    e.preventDefault();
    const q = $('#askQ').value.trim(), m = $('#askM').value.trim();
    if (!q) return;
    const turn = { q, mno: m, loading: true };
    state.chat.push(turn); q$.value = ''; growQ(); draw();
    try {
      turn.a = await api('api/ask', { method: 'POST', body: { question: q, machine_id: m || null, reply_language: state.replyLang } });
    } catch (err) { turn.err = err.message; }
    turn.loading = false; draw();
  };
  async function makeWO(i, btn) {
    const turn = state.chat[i], a = turn.a;
    const mid = a.machine_id || turn.mno || $('#askM').value.trim();
    if (!mid) { toast(T('wo_need_mno'), true); $('#askM').focus(); return; }
    btn.disabled = true;
    try {
      const wo = await api('api/workorders', { method: 'POST', body: { machine_id: mid, problem: a.english, component: a.likely_component, priority: a.priority, steps: a.steps, references: a.citations, language: a.language } });
      toast(T('wo_made', { id: wo.id, who: esc(wo.assigned_to) }));
      state.selectedWO = wo.id; await loadFleet(); state.fleet._lang = state.lang; renderSide('ask');
    } catch (err) { toast(T('error', { e: err.message }), true); btn.disabled = false; }
  }
  // voice
  let rec = null, chunks = [];
  $('#mic').onclick = async () => {
    const mic = $('#mic');
    if (rec) { rec.stop(); return; }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      rec = new MediaRecorder(stream); chunks = [];
      rec.ondataavailable = (ev) => chunks.push(ev.data);
      rec.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        mic.classList.remove('rec'); rec = null;
        $('#askHint').textContent = T('transcribing');
        try {
          const blob = new Blob(chunks, { type: chunks[0]?.type || 'audio/webm' });
          const ext = blob.type.includes('mp4') ? 'mp4' : blob.type.includes('ogg') ? 'ogg' : 'webm';
          const r = await api(`api/transcribe?name=voice.${ext}&lang=${state.lang}`, { method: 'POST', body: blob, headers: { 'Content-Type': blob.type || 'application/octet-stream' } });
          q$.value = r.text; growQ(); q$.focus();
        } catch (err) { toast(err.message, true); }
        $('#askHint').textContent = T('thinking_line');
      };
      rec.start(); mic.classList.add('rec'); $('#askHint').textContent = T('listening');
    } catch { toast(T('mic_denied'), true); }
  };
  growQ();
  if (preset) q$.focus();
}

// ------------------------------------------------------------------ test new readings
const PRESETS = [
  { machineID: [40, 40, 40], volt: [171, 169, 172], rotate: [452, 449, 455], pressure: [101, 99, 100], vibration: [40, 41, 39] },
  { machineID: [24, 24, 24, 24], volt: [170, 170, 170, 170], rotate: [450, 450, 450, 450], pressure: [100, 100, 100, 100], vibration: [58, 63, 68, 72] },
  { machineID: [36, 36, 36], volt: [228, 236, 241], rotate: [445, 445, 445], pressure: [101, 101, 101], vibration: [41, 41, 41] },
  { machineID: [30, 30, 30], volt: [170, 170, 170], rotate: [450, 450, 450], pressure: [162, 170, 178], vibration: [40, 40, 40] },
];
const COLS = ['machineID', 'volt', 'rotate', 'pressure', 'vibration'];
const toRows = (p) => p.machineID.map((_, i) => Object.fromEntries(COLS.map((c) => [c, p[c][i]])));
const ALIASES = { machineid: 'machineID', machine_id: 'machineID', machine: 'machineID', volt: 'volt', voltage: 'volt', rotate: 'rotate', rotation: 'rotate', rpm: 'rotate', pressure: 'pressure', vibration: 'vibration', vib: 'vibration', datetime: 'datetime', time: 'datetime', timestamp: 'datetime' };

function resultChart(r) {
  const hist = r.history.filter((v) => v != null), neu = r.new.filter((v) => v != null);
  const all = [...hist, ...neu];
  if (!all.length) return '';
  const lim = r.limit || {}, mean = all.reduce((a, b) => a + b, 0) / all.length;
  const high = neu.length && Math.max(...neu) > (lim.yellow_high ?? Infinity) * 0.9 || mean > ((lim.yellow_high ?? 0) + (lim.yellow_low ?? 0)) / 2;
  const line = high ? lim.red_high : lim.red_low;
  const vals = line != null ? [...all, line] : all;
  const lo = Math.min(...vals) * 0.97, hi = Math.max(...vals) * 1.03, W = 420, H = 150;
  const n = all.length, x = (i) => i / (n - 1 || 1) * W, y = (v) => H - (v - lo) / (hi - lo || 1) * H;
  const pts = all.map((v, i) => `${x(i).toFixed(1)} ${y(v).toFixed(1)}`);
  const xNew = x(hist.length - (hist.length ? 0.5 : 0));
  return `<svg role="img" aria-label="${T('chart_new', { s: T('s_' + r.sensor) })}" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" style="width:100%;flex:1;min-height:120px">
    <defs><linearGradient id="fillg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#34DCC7" stop-opacity=".35"/><stop offset="1" stop-color="#34DCC7" stop-opacity="0"/></linearGradient></defs>
    ${neu.length ? `<rect x="${xNew.toFixed(1)}" y="0" width="${(W - xNew).toFixed(1)}" height="${H}" rx="10" fill="rgba(255,91,74,.14)"/>` : ''}
    ${line != null ? `<line x1="0" y1="${y(line).toFixed(1)}" x2="${W}" y2="${y(line).toFixed(1)}" stroke="#FF8A7A" stroke-dasharray="5 5" vector-effect="non-scaling-stroke"/>` : ''}
    <path d="M${pts.join(' L')} L${W} ${H} L0 ${H}Z" fill="url(#fillg)"/>
    <path d="M${pts.join(' L')}" fill="none" stroke="#34DCC7" stroke-width="3" stroke-linejoin="round" vector-effect="non-scaling-stroke" stroke-dasharray="1200" style="animation:draw 1.4s .3s var(--ease) both"/>
  </svg>
  <div style="display:flex;justify-content:space-between;font-size:11px;font-weight:700;color:var(--light)"><span>${line != null ? T('danger_line', { v: line }) : ''}</span><span style="color:#FFD9D3">${neu.length ? T('your_rows') : ''}</span></div>`;
}

async function pageNew(view) {
  if (!state.rows) state.rows = toRows(PRESETS[state.preset]);
  const limitsFor = state.result?.results?.[0];
  const cellCls = (c, v) => {
    if (!limitsFor || c !== limitsFor.sensor || !limitsFor.limit) return '';
    const L = limitsFor.limit;
    return v >= L.red_high || v <= L.red_low ? 'hot' : v >= L.yellow_high || v <= L.yellow_low ? 'warm' : '';
  };
  const res = state.result;
  const resultHTML = () => {
    if (!res) return `<div class="empty" style="flex:1;color:var(--light)">${mascot('hello', 140)}<b style="color:var(--mist)">${T('new_empty')}</b></div>`;
    return res.results.map((r) => {
      const red = r.status === 'red', yel = r.status === 'yellow';
      const col = red ? '#FF5B4A' : yel ? '#A6F4EA' : '#34DCC7';
      return `<div style="font-size:12px;font-weight:800;letter-spacing:.12em;color:var(--light)">${T('result_for', { m: r.id })}</div>
      ${r.unknown_machine ? `<div class="note" style="background:rgba(166,244,234,.12);color:var(--mist)">${INFO}<span>${T('unknown_m', { m: r.id })}</span></div>` : ''}
      <div style="display:flex;gap:20px;align-items:center;flex-wrap:wrap">
        <svg role="img" aria-label="${pct(r.risk)}" width="128" height="128" viewBox="0 0 128 128" style="flex-shrink:0"><circle cx="64" cy="64" r="52" fill="none" stroke="rgba(166,244,234,.14)" stroke-width="13"/><circle cx="64" cy="64" r="52" fill="none" stroke="${col}" stroke-width="13" stroke-linecap="round" stroke-dasharray="327" stroke-dashoffset="${(327 * (1 - r.risk)).toFixed(1)}" transform="rotate(-90 64 64)" style="animation:ring 1s .3s var(--ease) both;filter:drop-shadow(0 0 8px ${col}99)"/><text x="64" y="72" text-anchor="middle" font-family="Bricolage Grotesque" font-size="30" font-weight="700" fill="#E8FFFB">${pct(r.risk)}</text></svg>
        <div style="display:flex;flex-direction:column;gap:6px;min-width:0;flex:1"><span class="chip ${red ? 'red' : yel ? 'watch' : 'ok'}" style="align-self:flex-start">${red ? T('at_risk').toUpperCase() : yel ? T('watch').toUpperCase() : T('healthy').toUpperCase()}</span>
          <div class="num" style="font-size:24px">${esc(r.part)}</div>
          <div style="font-size:13px;color:var(--light);line-height:1.45">${r.rule_triggered && (r.model_risk ?? 0) < 0.69 ? T('rule_note') : T('model_note', { m: Math.round((r.model_risk || 0) * 100), r: r.rule_triggered ? '⚠' : T('ok') })}</div></div>
      </div>
      ${red ? outlookHTML(r.risk) : ''}
      <div style="display:flex;flex-direction:column;gap:8px">${r.reasons.slice(0, 3).map((t, i) => `<div class="reason" style="animation-delay:${(0.3 + i * 0.06).toFixed(2)}s"><span style="width:9px;height:9px;border-radius:50%;background:${i === 0 && red ? '#FF5B4A' : '#A6F4EA'};margin-top:7px;flex-shrink:0;box-shadow:0 0 8px currentColor"></span><span>${esc(t)}</span></div>`).join('')}</div>
      <div style="flex:1;min-height:150px;display:flex;flex-direction:column;gap:6px;background:rgba(0,0,0,.2);border-radius:20px;padding:14px 16px">
        <div style="display:flex;justify-content:space-between;font-size:12px;font-weight:700;color:var(--light)"><span>${T('chart_new', { s: T('s_' + r.sensor) })}</span><span>${r.unit}</span></div>${resultChart(r)}</div>
      ${r.work_order ? `<a href="#/wo" style="display:flex;gap:12px;align-items:center;background:var(--mist);color:var(--deep);border-radius:16px;padding:12px 14px;font-size:14px;font-weight:800">${CHECK}${T('wo_for_team', { id: r.work_order.id, who: esc(r.work_order.assigned_to), trade: esc(r.work_order.trade) })}</a>` : ''}
      ${r.alert ? (r.alert.delivered
        ? `<a href="#/get" style="display:flex;gap:12px;align-items:center;background:#25D366;color:#fff;border-radius:16px;padding:12px 14px;font-size:14px;font-weight:800">${CHECK}${T('alert_sent_group')}</a>`
        : `<a href="#/alerts" style="display:flex;gap:12px;align-items:center;background:rgba(166,244,234,.12);color:var(--mist);border-radius:16px;padding:12px 14px;font-size:13px;font-weight:700">${WARN}${T('alert_not_sent', { why: esc(r.alert.info || '') })}</a>`) : ''}`;
    }).join('<hr style="border:0;border-top:1px solid rgba(166,244,234,.2);width:100%">');
  };
  view.innerHTML = `
  <header class="head"><div class="grow"><div class="eyebrow">${T('new_eyebrow')}</div><h1>${T('new_title')}</h1></div></header>
  <section class="row wrap-md" style="flex:1">
    <div class="card" style="flex:1;min-width:0;padding:22px 24px;display:flex;flex-direction:column;gap:14px;animation-delay:.06s">
      <div style="font-size:12px;font-weight:800;letter-spacing:.12em;color:var(--ink3)">${T('examples')}</div>
      <div style="display:flex;flex-wrap:wrap;gap:8px">${[0, 1, 2, 3].map((i) => `<button class="p-chip ${state.preset === i ? 'on' : ''}" data-pre="${i}">${T('pre' + i)}</button>`).join('')}</div>
      <div class="rgrid rhead" style="padding-top:4px"><span>${T('col_m')}</span>${['volt', 'rotate', 'pressure', 'vibration'].map((s) => `<span>${T('s_' + s).toUpperCase()}<small>${{ volt: 'V', rotate: 'rpm', pressure: 'psi', vibration: 'mm/s' }[s]}</small></span>`).join('')}<span></span></div>
      <div id="rows" style="display:flex;flex-direction:column;gap:10px">${state.rows.map((r, i) => `<div class="rgrid" style="animation:rise .35s ${(0.1 + i * 0.05).toFixed(2)}s both">${COLS.map((c) => `<input class="n-cell ${cellCls(c, +r[c])}" data-r="${i}" data-c="${c}" inputmode="decimal" aria-label="${c} ${i + 1}" value="${esc(r[c])}">`).join('')}<button class="icon-btn" data-del="${i}" aria-label="Delete row" style="width:36px;height:36px;background:transparent;color:var(--ink3);font-size:20px">×</button></div>`).join('')}</div>
      <button id="addRow" style="min-height:46px;border-radius:14px;border:1.5px dashed var(--light);background:transparent;color:var(--teal);font-weight:800;font-size:14px">${T('add_hour')}</button>
      <label class="drop" id="drop"><span style="width:48px;height:48px;border-radius:14px;background:var(--line);display:flex;align-items:center;justify-content:center;flex-shrink:0">${svgI('<path d="M12 16V4M6 10l6-6 6 6M4 20h16"/>', 22, '#007E7A', 2.2)}</span>
        <span style="flex:1"><span style="display:block;font-size:15px;font-weight:800">${T('drop')}</span><span style="display:block;font-size:13px;color:var(--ink3)">${T('drop_sub')}</span></span>
        <input type="file" accept=".csv,text/csv" class="sr" id="csv"></label>
      <div style="flex:1"></div>
      <div style="display:flex;align-items:center;gap:14px;flex-wrap:wrap">
        <label class="toggle" style="flex:1"><input type="checkbox" id="auto" ${state.auto ? 'checked' : ''}>${T('auto_label')}</label>
        <button class="btn main" id="check">${T('check')}<span class="go">${ARROW}</span></button>
      </div>
    </div>
    <div class="dark" style="width:500px;flex-shrink:0;padding:24px;display:flex;flex-direction:column;gap:16px;animation-delay:.14s" aria-live="polite">${resultHTML()}</div>
  </section>`;
  $$('[data-pre]').forEach((b) => b.onclick = () => { state.preset = +b.dataset.pre; state.rows = toRows(PRESETS[state.preset]); state.result = null; pageNew(view); });
  $$('#rows input').forEach((inp) => inp.oninput = () => { state.rows[+inp.dataset.r][inp.dataset.c] = inp.value; });
  $$('[data-del]').forEach((b) => b.onclick = () => { if (state.rows.length > 1) { state.rows.splice(+b.dataset.del, 1); pageNew(view); } });
  $('#addRow').onclick = () => { state.rows.push({ ...state.rows[state.rows.length - 1] }); pageNew(view); };
  $('#auto').onchange = (e) => { state.auto = e.target.checked; };
  const readCSV = (text) => {
    const lines = text.trim().split(/\r?\n/).filter(Boolean);
    const head = lines.shift().split(',').map((h) => ALIASES[h.trim().toLowerCase()] || h.trim());
    state.rows = lines.map((l) => Object.fromEntries(l.split(',').map((v, i) => [head[i], v.trim()])));
    state.preset = -1; state.result = null; pageNew(view);
  };
  $('#csv').onchange = (e) => { const f = e.target.files[0]; if (f) f.text().then(readCSV); };
  const drop = $('#drop');
  drop.ondragover = (e) => { e.preventDefault(); drop.classList.add('over'); };
  drop.ondragleave = () => drop.classList.remove('over');
  drop.ondrop = (e) => { e.preventDefault(); drop.classList.remove('over'); const f = e.dataTransfer.files[0]; if (f) f.text().then(readCSV); };
  $('#check').onclick = async (e) => {
    const b = e.currentTarget; b.disabled = true; b.firstChild.textContent = T('checking');
    try {
      state.result = await api('api/predict', { method: 'POST', body: { rows: state.rows, auto: state.auto, lang: state.lang } });
      await loadFleet(); state.fleet._lang = state.lang; renderSide('new');
    } catch (err) { toast(T('bad_rows', { e: err.message }), true); }
    pageNew(view);
  };
}

// ------------------------------------------------------------------ work orders
async function pageOrders(view) {
  const { orders } = await api('api/workorders');
  const cnt = (s) => orders.filter((o) => o.status === s).length;
  const tiles = [['Open', 't_open', '#FF5B4A', '#fff', '#FFE9E5'], ['In progress', 't_prog', null, '#002B2B', '#4D7471'], ['Closed', cnt('Closed') ? 't_closed' : 't_closed0', '#34DCC7', '#002B2B', '#004D4D']];
  const head = `<header class="head no-print"><div class="grow"><div class="eyebrow">${T('wo_eyebrow')}</div><h1>${T('nav_wo')}</h1></div>${orders.length ? `<button class="btn" id="csvDl">${T('download')}</button>` : ''}</header>
  <section class="grid3 no-print">${tiles.map(([s, sub, bg, ink, subInk], i) => `<div class="card" style="padding:12px 20px;display:flex;align-items:center;gap:16px;${bg ? `background:${bg};border-color:${bg};` : ''}color:${ink};animation-delay:${0.05 * (i + 1)}s">
    <span class="num" style="font-size:42px;line-height:1;width:48px">${cnt(s)}</span><span style="flex:1;min-width:0"><span style="display:block;font-size:16px;font-weight:800">${T('st_' + s)}</span><span style="display:block;font-size:13px;color:${subInk}">${T(sub)}</span></span>
    ${s === 'Closed' && !cnt('Closed') ? `<span style="width:52px;flex-shrink:0">${mascot('sleepy', 52)}</span>` : ''}</div>`).join('')}</section>`;
  if (!orders.length) {
    view.innerHTML = head + `<section class="card empty" style="flex:1">${mascot('sleepy', 140)}<b>${T('wo_none')}</b><span>${T('wo_none2')}</span><a class="btn main" href="#/floor">${T('nav_floor')}<span class="go">${ARROW}</span></a></section>`;
    return;
  }
  const sel = orders.find((o) => o.id === state.selectedWO) || orders.find((o) => o.status !== 'Closed') || orders[0];
  state.selectedWO = sel.id;
  const doneKey = `wo-steps-${sel.id}`, done = JSON.parse(localStorage.getItem(doneKey) || '[]');
  const ref = (sel.references || [])[0];
  const p1 = String(sel.priority).startsWith('P1');
  view.innerHTML = head + `
  <section class="row wrap-md" style="flex:1;min-height:0">
    <div class="card no-print" style="width:380px;flex-shrink:0;padding:18px;display:flex;flex-direction:column;gap:10px;animation-delay:.15s">
      <div style="display:flex;justify-content:space-between;align-items:baseline;padding:2px 6px 4px"><h2 style="font-size:20px">${T('orders')}</h2><span style="font-size:12px;font-weight:700;color:var(--ink3)">${T('newest')}</span></div>
      <div style="display:flex;flex-direction:column;gap:8px;overflow:auto;max-height:560px">${orders.map((o, i) => `<button class="w-row ${o.id === sel.id ? 'on' : ''}" data-id="${esc(o.id)}" style="animation-delay:${Math.min(0.5, 0.2 + i * 0.05).toFixed(2)}s">
        <span class="mb"><span style="font-size:10px;font-weight:700;color:var(--light)">M</span><span class="num" style="font-size:19px">${o.machine_id}</span></span>
        <span style="flex:1;min-width:0"><span style="display:block;font-weight:800;font-size:15px">${esc(o.part || o.problem)}</span><span style="display:block;font-size:13px;color:var(--ink3)">${esc(o.assigned_to)} · ${esc(o.trade)}</span></span>
        <span class="chip ${o.status === 'Closed' ? 'ok' : String(o.priority).startsWith('P1') ? 'red' : 'watch'}">${o.status === 'Closed' ? '✓' : esc(String(o.priority).split(' ')[0])}</span></button>`).join('')}</div>
      <div class="note" style="margin-top:auto">${svgI('<path d="M22 2 11 13M22 2l-7 20-4-9-9-4z"/>', 18, '#007E7A', 2.2)}${T('tg_note')}</div>
    </div>
    <div style="flex:1;min-width:0;display:flex;flex-direction:column;animation:rise .5s .22s both">
      <div class="ticket-top">
        <div style="display:flex;align-items:flex-start;gap:16px">
          <div style="flex:1;min-width:0"><div style="font-size:12px;font-weight:800;letter-spacing:.1em;color:var(--light)">${T('made', { id: esc(sel.id), t: esc(fmtTime(sel.created_at)) })}</div>
            <div class="num" style="font-size:28px;margin-top:4px">${T('machine')} ${sel.machine_id} · ${esc(sel.part || sel.problem)}</div></div>
          ${sel.status === 'Closed' ? `<span style="width:70px">${mascot('happy', 70)}</span>` : `<div class="stamp ${p1 ? '' : 'p2'}"><div class="num" style="font-size:22px">${esc(String(sel.priority).split(' ')[0])}</div><div style="font-size:10px;font-weight:800;letter-spacing:.1em">${esc(String(sel.priority).split(' - ')[1] || '').toUpperCase()}</div></div>`}
        </div>
        <div class="grid4" style="margin-top:16px;gap:10px">${[['fix_within', String(sel.sla).replace(/^Fix within /i, '')], ['assigned', sel.assigned_to], ['team', sel.trade], [sel.risk != null ? 'ai_risk' : 'source', sel.risk != null ? pct(sel.risk) : T('src_' + sel.source)]].map(([k, v]) => `<div class="fact"><small>${T(k)}</small><b>${esc(v)}</b></div>`).join('')}</div>
      </div>
      <div class="perf"></div>
      <div class="ticket-body">
        ${sel.status === 'Closed' ? `<div class="note" style="margin-top:8px">${CHECK}${T('closed_happy')}</div>` : ''}
        <div style="display:flex;align-items:center;gap:14px;flex-wrap:wrap"><h2 style="flex:1;font-size:19px">${T('steps')}</h2>
          <div class="seg no-print" role="group" aria-label="Status">${['Open', 'In progress', 'Closed'].map((s) => `<button data-st="${s}" class="${sel.status === s ? 'on' : ''}">${T('st_' + s)}</button>`).join('')}</div></div>
        <div style="display:flex;flex-direction:column;gap:2px">${(sel.steps || []).map((s, i) => `<label class="wstep ${done.includes(i) ? 'done' : ''}"><input type="checkbox" data-step="${i}" ${done.includes(i) ? 'checked' : ''}><span style="font-size:15px;line-height:1.45;color:var(--ink2)">${esc(s)}</span></label>`).join('')}</div>
        ${(sel.reasons || []).length ? `<div class="note">${INFO}<span>${sel.reasons.slice(0, 2).map(esc).join('<br>')}</span></div>` : ''}
        <div style="margin-top:auto;display:flex;align-items:center;gap:12px;flex-wrap:wrap">
          <span style="flex:1;font-size:13px;color:var(--ink3);min-width:200px">${ref ? T('steps_from', { m: esc(ref.manual), p: esc(ref.page) }) : ''}</span>
          <button class="btn no-print" onclick="window.print()">${T('print')}</button>
          ${sel.status === 'Open' ? `<button class="btn main no-print" data-st="In progress">${T('start_work')}<span class="go">${ARROW}</span></button>` : sel.status === 'In progress' ? `<button class="btn main no-print" data-st="Closed">${T('close_wo')}<span class="go">${ARROW}</span></button>` : `<button class="btn no-print" data-st="Open">${T('reopen')}</button>`}
        </div>
      </div>
    </div>
  </section>`;
  $$('[data-id]').forEach((b) => b.onclick = () => { state.selectedWO = b.dataset.id; pageOrders(view); });
  $$('[data-st]').forEach((b) => b.onclick = async () => {
    try {
      await api(`api/workorders/${encodeURIComponent(sel.id)}`, { method: 'PATCH', body: { status: b.dataset.st } });
      await loadFleet(); state.fleet._lang = state.lang; renderSide('wo');
      pageOrders(view);
    } catch (err) { toast(T('error', { e: err.message }), true); }
  });
  $$('[data-step]').forEach((c) => c.onchange = () => {
    const d = $$('[data-step]').filter((x) => x.checked).map((x) => +x.dataset.step);
    localStorage.setItem(doneKey, JSON.stringify(d));
    c.closest('.wstep').classList.toggle('done', c.checked);
  });
  const dl = $('#csvDl');
  if (dl) dl.onclick = () => {
    const cols = ['id', 'created_at', 'machine_id', 'part', 'priority', 'sla', 'assigned_to', 'trade', 'status', 'source', 'problem'];
    const csv = [cols.join(',')].concat(orders.map((o) => cols.map((c) => `"${String(o[c] ?? '').replaceAll('"', '""')}"`).join(','))).join('\n');
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv' })); a.download = 'work_orders.csv'; a.click();
  };
}

// ------------------------------------------------------------------ alerts
async function pageAlerts(view) {
  const d = await api('api/alerts');
  view.innerHTML = `
  <header class="head"><div class="grow"><div class="eyebrow">${T('al_eyebrow')}</div><h1>${T('al_title')}</h1></div></header>
  <section class="row wrap-md">
    <div class="dark" style="width:420px;flex-shrink:0;align-self:flex-start;padding:26px;display:flex;flex-direction:column;gap:14px;align-items:flex-start">
      <div style="display:flex;align-items:center;gap:14px"><span style="width:84px">${mascot(d.ready ? 'happy' : 'thinking', 84)}</span>
        <div><div style="display:flex;flex-wrap:wrap;gap:6px">${d.channels.map((c) => `<span class="chip ${c.ready ? 'ok' : 'watch'}">${c.ready ? '●' : '○'} ${esc(c.name)}</span>`).join('')}</div><div class="num" style="font-size:22px;margin-top:6px">${T(d.ready ? 'al_ready' : 'al_not')}</div></div></div>
      <p style="margin:0;font-size:14px;line-height:1.6;color:var(--light)">${d.ready ? (d.telegram_ready && !d.chat_ready ? T('al_chat_no') : '') : T('al_not2')}</p>
      ${d.ready ? `<button class="btn aqua" id="tg">${T('al_test')}</button>` : ''}
    </div>
    <div class="card" style="flex:1;min-width:0;padding:20px 22px;display:flex;flex-direction:column;gap:12px">
      <h2>${T('al_log')}</h2>
      ${d.log.length ? `<div style="display:flex;flex-direction:column;gap:8px">${d.log.map((a, i) => `<details class="w-row" style="display:block;animation-delay:${Math.min(0.5, i * 0.04).toFixed(2)}s"><summary style="display:flex;align-items:center;gap:14px;cursor:pointer;list-style:none">
        <span class="mb" style="width:50px;height:50px;border-radius:16px;background:var(--deep);color:var(--mist);display:flex;flex-direction:column;align-items:center;justify-content:center;line-height:1"><span style="font-size:10px;color:var(--light)">M</span><span class="num" style="font-size:19px">${a.machine_id}</span></span>
        <span style="flex:1;min-width:0"><b style="display:block">${T('ai_risk')} ${pct(a.risk)}</b><span style="font-size:13px;color:var(--ink3)">${esc(fmtTime(a.time))}</span></span>
        <span class="chip ${a.delivered ? 'ok' : 'watch'}">${T(a.delivered ? 'delivered' : 'saved')}</span></summary>
        <pre style="white-space:pre-wrap;font:500 13px/1.5 var(--body);margin:10px 0 0;color:var(--ink2)">${esc(a.text || a.info || '')}</pre></details>`).join('')}</div>`
      : `<div class="empty">${mascot('sleepy', 110)}<b>${T('al_none')}</b><span>${T('al_none2')}</span></div>`}
    </div>
  </section>`;
  const tg = $('#tg');
  if (tg) tg.onclick = async () => { tg.disabled = true; const r = await api('api/alerts/test', { method: 'POST' }); toast(r.info, !r.delivered); tg.disabled = false; };
}

// ------------------------------------------------------------------ get alerts (join the WhatsApp group)
async function pageGet(view) {
  const g = await api('api/alerts/group');
  const steps = ['ga_s1', 'ga_s2', 'ga_s3', 'ga_s4'].map((k, i) => `<div class="ga-step" style="animation-delay:${(0.1 + i * 0.06).toFixed(2)}s"><span class="n">${i + 1}</span><span>${T(k)}</span></div>`).join('');
  let left;
  if (g.ready && g.invite_link) {
    left = `<div class="ga-qr">${g.qr_svg || ''}</div>
      <a class="btn main" href="${esc(g.invite_link)}" target="_blank" rel="noopener">${T('ga_join')}<span class="go">${ARROW}</span></a>
      <div class="ga-count"><b class="num">${g.members}</b><span>${T('ga_members')}</span></div>`;
  } else if (g.whatsapp_ready && !g.ready && !g.error) {
    left = `<span style="width:96px">${mascot('thinking', 96)}</span><b class="ga-big">${T('ga_nogroup')}</b><p class="ga-p">${T('ga_nogroup2')}</p>
      <input id="gaCode" class="ga-code" type="password" autocomplete="off" placeholder="${T('ga_code')}" aria-label="${T('ga_code')}">
      <button class="btn aqua" id="gaMake">${T('ga_make')}</button>`;
  } else {
    left = `<span style="width:96px">${mascot('sleepy', 96)}</span><b class="ga-big">${T(g.error ? 'ga_err' : 'ga_off')}</b><p class="ga-p">${g.error ? esc(g.error) : T('al_not2')}</p>`;
  }
  view.innerHTML = `
  <header class="head"><div class="grow"><div class="eyebrow">${T('ga_eyebrow')}</div><h1>${T('ga_title')}</h1><div class="muted" style="margin-top:6px;font-size:14px">${T('ga_intro')}</div></div></header>
  <section class="row wrap-md">
    <div class="dark ga-left">${left}</div>
    <div class="card ga-right">
      <h2>${T('ga_how')}</h2>
      ${steps}
      ${g.ready ? `<button class="btn aqua" id="gaTest" style="align-self:flex-start">${T('al_test')}</button>` : ''}
      ${g.group_id_to_save ? `<div class="note">${INFO}<span>${T('ga_save', { id: esc(g.group_id_to_save) })}</span></div>` : ''}
      <div class="note">${INFO}<span>${T('ga_note')}</span></div>
    </div>
  </section>`;
  const test = $('#gaTest');
  if (test) test.onclick = async () => { test.disabled = true; try { const r = await api('api/alerts/test', { method: 'POST' }); toast(r.delivered ? T('ga_sent') : r.info, !r.delivered); } catch (e) { toast(e.message, true); } test.disabled = false; };
  const make = $('#gaMake');
  if (make) make.onclick = async () => {
    make.disabled = true;
    try { await api('api/alerts/group/create', { method: 'POST', body: { code: $('#gaCode').value } }); pageGet(view); }
    catch (e) { toast(e.message, true); make.disabled = false; }
  };
}

// ------------------------------------------------------------------ accuracy
async function pageAccuracy(view) {
  const a = await api(`api/accuracy?lang=${state.lang}`);
  const cm = a.confusion, s = state.meta.spend;
  const cell = (v, label, strong) => `<div style="border-radius:20px;padding:18px;background:${strong ? 'var(--deep)' : 'rgba(255,255,255,.55)'};color:${strong ? 'var(--mist)' : 'var(--ink)'};border:1px solid var(--glass-line)"><div class="num" style="font-size:34px">${v.toLocaleString()}</div><div style="font-size:13px;font-weight:700;opacity:.8">${label}</div></div>`;
  view.innerHTML = `
  <header class="head"><div class="grow"><div class="eyebrow">${T('acc_eyebrow')}</div><h1>${T('acc_title')}</h1><div class="muted" style="margin-top:6px;font-size:14px">${T('acc_intro', { tr: esc(a.train), va: esc(a.valid), te: esc(a.test), n: a.rows_test.toLocaleString() })}</div></div></header>
  <section class="grid4">${[[`${a.caught}/${a.events}`, T('caught'), ''], [`${(a.recall * 100).toFixed(1)}%`, T('recall'), T('r_help')], [`${(a.precision * 100).toFixed(1)}%`, T('precision'), T('p_help')], [`${a.warning_hours}h`, T('lead'), '']].map(([v, l, h], i) => `
    <div class="card lift" style="padding:18px 20px;animation-delay:${0.05 * i}s;${i === 0 ? 'background:var(--deep);color:var(--mist);border-color:var(--deep)' : ''}"><div class="num" style="font-size:40px;line-height:1;${i === 0 ? 'color:var(--aqua)' : 'color:var(--teal)'}">${v}</div><div style="font-weight:800;margin-top:6px">${l}</div>${h ? `<div style="font-size:12px;color:var(--ink3);margin-top:2px">${h}</div>` : ''}</div>`).join('')}</section>
  <section class="row wrap-md">
    <div class="card" style="flex:1;padding:22px;display:flex;flex-direction:column;gap:14px">
      <h2>${T('cm')}</h2>
      <div style="display:grid;grid-template-columns:110px 1fr 1fr;gap:10px;align-items:center">
        <span></span><b style="font-size:13px;color:var(--ink3)">${T('pred_ok')}</b><b style="font-size:13px;color:var(--ink3)">${T('pred_red')}</b>
        <b style="font-size:13px;color:var(--ink3)">${T('act_ok')}</b>${cell(cm[0][0], '✓', false)}${cell(cm[0][1], '✗', false)}
        <b style="font-size:13px;color:var(--ink3)">${T('act_fail')}</b>${cell(cm[1][0], '✗', false)}${cell(cm[1][1], '✓', true)}
      </div>
      <div class="note">${INFO}<span>${T('thresholds', { r: a.thresholds.red, y: a.thresholds.yellow })}</span></div>
    </div>
    <div class="card" style="width:440px;flex-shrink:0;padding:22px;display:flex;flex-direction:column;gap:14px">
      <h2>${T('per_part')}</h2>
      ${a.per_component.map((p, i) => `<div style="display:flex;flex-direction:column;gap:6px"><div style="display:flex;justify-content:space-between;font-size:14px;font-weight:700"><span>${esc(p.part)}</span><span>F1 ${(p.f1 * 100).toFixed(1)}%</span></div>
        <div class="bar"><i style="width:${p.f1 * 100}%;background:linear-gradient(90deg,#00B3A6,#34DCC7);animation-delay:${0.1 * i}s"></i></div><div style="font-size:12px;color:var(--ink3)">${T('precision')} ${(p.precision * 100).toFixed(1)}% · ${T('recall')} ${(p.recall * 100).toFixed(1)}% · ${T('cases', { n: p.cases })}</div></div>`).join('')}
      <div style="font-size:13px;color:var(--ink2);margin-top:auto">${T('part_ok', { p: (a.component_accuracy * 100).toFixed(1) })} · ROC-AUC ${a.roc_auc} · PR-AUC ${a.pr_auc}</div>
    </div>
  </section>
  <section class="card savings" id="savings"></section>
  <div class="muted" style="font-size:12px;padding:0 6px">${T('spend', { u: s.gemini_usd, b: s.budget, g: s.gemini_calls, q: s.groq_calls })}</div>`;
  drawSavings(a);
}

// "How soon, how sure" for a red machine, from what really happened in the 3-month test period.
function outlookHTML(risk) {
  const e = state.meta?.eta;
  if (!e) return '';
  const band = e.bands.find((b) => risk >= b.from && risk < b.to + 0.001) || e.bands[e.bands.length - 1];
  const tens = Math.round(band.real_share * 10);
  const sure = band.real_share >= 0.9 ? 'sure_hi' : band.real_share >= 0.6 ? 'sure_mid' : 'sure_lo';
  const h = e.hours_left;
  return `<div class="outlook"><div><small>${T('eta_l')}</small><b>${T('eta_v', { a: Math.round(h.p25), b: Math.round(h.p75), m: Math.round(h.median) })}</b></div>
    <div><small>${T('sure_l')}</small><b>${T(sure)}</b><span>${T('sure_v', { n: tens })}</span></div></div>`;
}

// Rupee savings: every caught failure turns a surprise stop into a short planned repair.
const SAVE_DEFAULTS = { rate: 50000, stop: 6, plan: 2, check: 2000 };
function fmtRs(n) {
  const v = Math.max(0, n);
  if (v >= 1e7) return `Rs ${(v / 1e7).toFixed(v >= 1e8 ? 0 : 1)} ${T('crore')}`;
  if (v >= 1e5) return `Rs ${(v / 1e5).toFixed(1)} ${T('lakh')}`;
  return `Rs ${Math.round(v).toLocaleString('en-IN')}`;
}
function drawSavings(a) {
  const box = $('#savings');
  if (!box) return;
  const v = { ...SAVE_DEFAULTS, ...JSON.parse(localStorage.getItem('savings') || '{}') };
  const d = String(a.test).match(/\d{4}-\d{2}-\d{2}/g) || [];
  const months = d.length >= 2 ? Math.max(1, (new Date(d[1]) - new Date(d[0])) / (30.44 * 864e5)) : 3;
  const falseAlarms = a.confusion[0][1];
  const gross = a.caught * Math.max(v.stop - v.plan, 0) * v.rate;
  const net = gross - falseAlarms * v.check;
  const perYear = net * 12 / months;
  const field = (k, label, step) => `<label class="sv-in"><span>${label}</span><input type="number" min="0" step="${step}" value="${v[k]}" data-k="${k}"></label>`;
  box.innerHTML = `
    <div class="sv-head"><span style="width:56px;flex-shrink:0">${mascot('happy', 56)}</span><div><div class="eyebrow">${T('sv_eyebrow')}</div><h2>${T('sv_title')}</h2></div></div>
    <div class="sv-body">
      <div class="sv-inputs">${field('rate', T('sv_rate'), 10000)}${field('stop', T('sv_stop'), 1)}${field('plan', T('sv_plan'), 1)}${field('check', T('sv_check'), 500)}</div>
      <div class="sv-out">
        <div class="sv-big"><div class="num">${fmtRs(perYear)}</div><b>${T('sv_year')}</b></div>
        <div class="sv-small"><span>${T('sv_machine')}</span><b>${fmtRs(perYear / 100)}</b></div>
        <div class="sv-small"><span>${T('sv_test', { m: months.toFixed(0) })}</span><b>${fmtRs(net)}</b></div>
        <div class="sv-math">${T('sv_math', { c: a.caught, h: Math.max(v.stop - v.plan, 0), r: fmtRs(v.rate), f: falseAlarms, k: fmtRs(v.check) })}</div>
      </div>
    </div>`;
  box.querySelectorAll('input').forEach((inp) => inp.onchange = () => {
    const next = { ...v, [inp.dataset.k]: Math.max(0, Number(inp.value) || 0) };
    localStorage.setItem('savings', JSON.stringify(next));
    drawSavings(a);
  });
}

// ------------------------------------------------------------------ boot
document.documentElement.lang = state.lang === 'ur' ? 'ur' : 'en';
document.documentElement.dir = state.lang === 'ur' ? 'rtl' : 'ltr';
route();
