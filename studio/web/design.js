// Lory Studio's Design page: applications' designs drawn as wireframes, one
// a surface, and edited there.
//
// A design is a folder (app.yaml, pages/ID.yaml, flows/**.yaml: see
// spec.js), read and written through the helper (`python3 studio.py serve
// --spec HOST --spec APP`). A shell (Myna) owns the frame: the top bar, the
// navigation, the theme and the sign-in. An app shown inside it (finchdash)
// owns its pages alone; its pages make a group of their own in the shell's
// navigation and are drawn inside the shell's frame.
//
// A wireframe says what a surface holds and in what order, not where a
// thing sits to the dot: each surface lays the same design out by its own
// rules (a web page's sidebar and cards, a phone's one column, a headset's
// panels in the room, a panel over the room seen through).

const query = new URLSearchParams(location.search);
const HELPER = (query.get('helper') || (location.port === '3990' ? '' : 'http://127.0.0.1:3990')).replace(/\/$/, '');
const S = window.LorySpec;
const $ = (id) => document.getElementById(id);
const NAMES = { web: 'Web', mobile: 'Phone', vr: 'VR', ar: 'AR' };
const RULES = {
  web: 'the shell\'s top bar and sidebar, the app\'s page in cards',
  mobile: 'one column, the navigation behind the menu button',
  vr: 'the navigation and the page on panels of their own in the room · 48 dp targets',
  ar: 'the page on a panel over the room seen through, the navigation on a panel beside it, as in VR',
};
const KIND_NAMES = { reach: 'Reach a page', task: 'Tasks on a page', journey: 'Journeys' };

const st = {
  model: null, ix: null, dirty: new Set(),
  app: '', page: '', tab: '', sel: '', flow: '', step: -1, picking: '',
  main: 'web', menu: {}, folded: {}, place: {}, head: {}, asking: '', shut: {},
};
window.design = st;

// ---- the helper ----

async function helper(path, body) {
  const r = await fetch(HELPER + path, { method: body === undefined ? 'GET' : 'POST', headers: { 'X-Lory-Studio': '1', 'Content-Type': 'application/json' }, body: body === undefined ? undefined : JSON.stringify(body) });
  if (!r.ok) throw new Error(await r.text());
  return r;
}

async function load() {
  let listed;
  try {
    listed = await (await helper('/spec/list')).json();
  } catch (e) {
    $('status').textContent = /design folder/.test(e.message) ? e.message : 'the helper is not running: python3 studio.py serve --spec HOST --spec APP';
    return;
  }
  const folders = [];
  for (const [at, f] of listed.folders.entries()) {
    const files = {};
    for (const name of f.files) files[name] = await (await helper('/spec/read?at=' + at + '&name=' + encodeURIComponent(name))).text();
    folders.push({ at, folder: f.folder, files });
  }
  st.model = S.build(folders);
  st.ix = S.index(st.model);
  $('folder').textContent = listed.folders.map((f) => f.folder).join('  ·  ');
  const wanted = (query.get('page') || '').split('.');
  const designed = st.model.apps.filter((a) => a.type !== 'shell').concat(st.model.apps).flatMap((a) => a.pages.filter((p) => p.body).map((p) => [a.id, p.id]))[0];
  const first = wanted.length === 2 ? wanted : designed || (st.model.apps[0] && st.model.apps[0].pages[0] && [st.model.apps[0].id, st.model.apps[0].pages[0].id]);
  if (first) open_page(first[0], first[1]);
  draw();
}

function text_of(app, file) {
  if (file === 'app.yaml') return S.emit(app.raw, app.lead);
  const page = app.pages.find((p) => p.file === file);
  if (page) return S.emit({ page: page.body });
  return S.emit(app.flows.find((f) => f.file === file).value);
}

async function save() {
  for (const key of [...st.dirty]) {
    const [id, file] = key.split('::'), app = S.app_of(st.model, id);
    await helper('/spec/write', { at: app.at, name: file, text: text_of(app, file) });
    st.dirty.delete(key);
  }
  draw();
}

// ---- finding things ----

const app_now = () => S.app_of(st.model, st.app);
const page_now = () => { const a = app_now(); return a && a.pages.find((p) => p.id === st.page); };
const tab_now = () => { const p = page_now(); return p && p.body && (p.body.tabs || []).find((t) => t.id === st.tab); };
const host_now = () => S.host_of(st.model, app_now());
const flow_row = () => (st.flow ? st.ix.by.get(st.flow) : null);
const key_of = (row) => row.app.id + '.' + row.id;
// the applications whose pages the frame's navigation holds: the host, then what it hosts
const housed = () => { const h = host_now(); return h ? [h, ...st.model.apps.filter((a) => a !== h && S.host_of(st.model, a) === h)] : [app_now()].filter(Boolean); };

function open_page(app, page, tab) {
  const a = S.app_of(st.model, app), p = a && a.pages.find((x) => x.id === page);
  if (!p) return;
  st.app = app; st.page = page;
  st.tab = tab || (((p.body && p.body.tabs) || [])[0] || {}).id || '';
}

// (a thing brought into view: its page, its tab)
function show(row) {
  if (!row) return;
  if (row.page) open_page(row.app.id, row.page.id, row.tab && row.tab.id);
}

function touched(app, file) {
  st.dirty.add(app.id + '::' + file);
  st.ix = S.index(st.model);
  draw();
}

// where an element is kept, and the file that holds it
function home_of(row) {
  if (row.frame) return { list: row.app.raw.shell.elements, file: 'app.yaml' };
  return { list: (row.tab || row.page.body).elements, file: row.page.file };
}

// the steps a flow comes to, a journey's flows opened out: [{act, ref, row, of, own}]
function plan(row, seen) {
  const out = [], w = row.it;
  seen = seen || new Set();
  if (seen.has(w)) return out;
  seen.add(w);
  (w.steps || []).forEach((s, i) => {
    const act = S.act_of(s), to = act && S.find(st.ix, row.app, s[act]);
    if (act === 'do' && to && to.kind === 'flow') for (const x of plan(to, seen)) out.push({ ...x, own: i, top: false });
    else out.push({ act, ref: s[act], row: to, of: row, own: i, top: seen.size === 1 });
  });
  return out;
}
const plan_now = () => { const r = flow_row(); return r ? plan(r) : []; };

// ---- drawing: small helpers ----

function h(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text;
  return e;
}

function badge(el, row) {
  if (!row) return;
  const steps = plan_now(), ns = steps.map((s, i) => (s.row === row ? i : -1)).filter((i) => i >= 0);
  if (!ns.length) return;
  const b = h('span', 'badge');
  for (const n of ns) b.append(h('b', n === st.step ? 'cur' : '', String(n + 1)));
  el.append(b);
  if (ns.includes(st.step)) el.classList.add('now');
}

// ---- drawing: what opens ----

function calendar() {
  const c = h('div', 'cal');
  for (let i = 0; i < 35; i++) c.append(h('span', i === 17 ? 'pick' : ''));
  return c;
}

function keyboard(numbers) {
  const k = h('div', 'keys');
  const rows = numbers ? ['7 8 9', '4 5 6', '1 2 3', '- 0 .', '⌫ ⏎'] : ['1 2 3 4 5 6 7 8 9 0', 'q w e r t y u i o p', 'a s d f g h j k l', 'z x c v b n m', '- . , / : @ _ space ⌫ ⏎'];
  for (const r of rows) {
    const d = h('div');
    for (const key of r.split(' ')) d.append(h('span', '', key));
    k.append(d);
  }
  return k;
}

// what a step opens beside its element, on a surface
function opened(e, act, surface) {
  const worn = surface === 'vr' || surface === 'ar';
  const p = h('div', 'pop');
  if (act === 'pick' && e.type === 'datepicker') p.append(h('strong', '', worn ? 'Lory\'s date picker, on a panel in front' : surface === 'mobile' ? 'the phone\'s date picker' : 'a calendar under the field'), calendar());
  else if (act === 'pick' && e.type === 'timepicker') p.append(h('strong', '', worn ? 'Lory\'s time picker, on a panel in front' : 'hours and minutes under the field'), h('span', '', '09 : 30   ▴ ▾'));
  else if (act === 'pick' && (e.type === 'select' || e.type === 'list')) p.append(h('strong', '', worn ? 'Lory\'s menu, on a panel in front' : 'the choices under the field'), h('span', '', 'one · two · three'));
  else if (act === 'enter') {
    if (worn) p.append(h('strong', '', 'Lory\'s keyboard, under the window'), keyboard(e.type === 'number'));
    else p.append(h('strong', '', surface === 'mobile' ? 'the phone\'s keyboard' : 'typed from the keyboard'));
  } else return null;
  return p;
}

// ---- drawing: an element ----

function control(e, row, surface) {
  const t = e.type;
  const box = (hint, mark) => { const b = h('div', 'box'); b.append(h('span', '', hint), h('i', '', mark || '')); return b; };
  if (t === 'button') return h('div', 'btn' + (e.primary ? ' primary' : ''), e.label);
  if (t === 'datepicker') return box('mm / dd / yyyy', '▦');
  if (t === 'timepicker') return box('hh : mm', '◷');
  if (t === 'select') return box(e.place ? e.label : 'choose', '▾');
  if (t === 'textfield') return box(e.place ? e.label : 'text', e.place ? '⌕' : '');
  if (t === 'number') return box('0', '▴▾');
  if (t === 'checkbox') { const c = h('div', 'tick'); c.append(h('b'), h('span', '', e.label)); return c; }
  if (t === 'slider') return h('div', 'slide');
  if (t === 'text') return h('div', 'words', '— — —');
  if (t === 'stat') { const s = h('div', 'stat'); s.append(h('span', '', e.label), h('strong', '', '0.00')); return s; }
  if (t === 'table') return h('div', 'grid');
  if (t === 'chart') {
    // (a chart the design describes is drawn from its real figures; any other is a blank)
    if (e.chart && row && window.LoryChart) return LoryChart.flat(row.app.samples[e.chart.sample], e.chart, surface === 'mobile');
    const c = h('div', 'plot');
    c.innerHTML = '<svg viewBox="0 0 100 40" preserveAspectRatio="none"><polygon fill="currentColor" opacity=".18" points="0,40 0,30 12,26 22,29 34,18 46,22 58,12 70,16 82,8 100,11 100,40"/><polyline fill="none" stroke="currentColor" stroke-width="1.2" points="0,30 12,26 22,29 34,18 46,22 58,12 70,16 82,8 100,11"/></svg>';
    return c;
  }
  if (t === 'list') { const l = h('div', 'rows'); for (const n of ['one', 'two', 'three']) l.append(h('div', '', n)); return l; }
  return box(String(t), '?');
}

function element(row, surface) {
  const e = row.it, bare = ['button', 'checkbox', 'stat'].includes(e.type) || e.place;
  const el = h('div', 'el t-' + e.type + (['table', 'chart', 'list'].includes(e.type) ? ' wide' : '') + (e.required ? ' need' : '') + (st.sel === key_of(row) ? ' sel' : ''));
  el.title = key_of(row) + ' · ' + e.type;
  if (!bare) el.append(h('label', '', e.label));
  el.append(control(e, row, surface));
  badge(el, row);
  const s = plan_now()[st.step];
  if (s && s.row === row) { const o = opened(e, s.act, surface); if (o) el.append(o); }
  el.onclick = (ev) => { ev.stopPropagation(); pressed(row); };
  return el;
}

const rows_of = (app, list, more) => (list || []).filter((e) => e && e.id).map((e) => st.ix.by.get(app.id + '.' + e.id)).filter((r) => r && (!more || more(r)));

// the page's content on a surface: its own elements, its tabs, the tab's elements, by group
function content(surface) {
  const a = app_now(), p = page_now(), out = document.createDocumentFragment();
  if (!p) { out.append(h('div', 'empty', 'no page is chosen')); return out; }
  const b = p.body || {};
  const cards = (list) => {
    const groups = [];
    for (const r of rows_of(a, list, (r) => S.on_of(r.it).includes(surface))) {
      const g = r.it.group || '';
      let at = groups.find((x) => x.name === g);
      if (!at) groups.push(at = { name: g, rows: [] });
      at.rows.push(r);
    }
    for (const g of groups) {
      const card = h('div', 'card'), gr = S.group_of(p, g.name);
      if (g.name) { card.dataset.group = g.name; card.title = 'group ' + g.name; card.append(h('h4', '', gr ? gr.label : g.name)); if (st.sel === a.id + '.' + g.name) card.classList.add('picked'); }
      const els = h('div', 'els');
      for (const r of g.rows) els.append(element(r, surface));
      card.append(els);
      out.append(card);
    }
    return groups.length;
  };
  let n = cards(b.elements);
  if ((b.tabs || []).length) {
    const bar = h('div', 'w-tabs');
    for (const t of b.tabs) {
      if (!S.on_of(t).includes(surface)) continue;
      const row = st.ix.by.get(a.id + '.' + t.id), s = h('span', t.id === st.tab ? 'at' : '', t.label);
      s.onclick = (ev) => { ev.stopPropagation(); if (st.picking) return pressed(row); st.tab = t.id; st.sel = ''; draw(); };
      badge(s, row);
      bar.append(s);
    }
    out.append(bar);
    const t = tab_now();
    const m = t ? cards(t.elements) : 0;
    if (t && !m) out.append(h('div', 'empty', 'nothing is designed on ' + t.label + ' yet'));
    n += m + 1;
  }
  if (!n) out.append(h('div', 'empty', 'nothing is designed on ' + p.meta.label + ' yet'));
  return out;
}

// the frame's navigation: a group an application, the host's first
function navigation(into, surface, fold) {
  for (const a of housed()) {
    const nav = (a.raw.application.navigation) || {}, name = nav.group || a.name;
    const g = h('div', 'navg' + (a.type === 'shell' ? '' : ' guest'));
    const here = a.id === st.app, folded = fold && (st.folded[surface + a.id] === undefined ? !here : st.folded[surface + a.id]);
    const head = h('div', 'navh', name);
    head.prepend(h('i', 'mark'));
    if (fold) { head.append(h('small', '', folded ? a.pages.length + ' ▸' : '▾')); head.onclick = (ev) => { ev.stopPropagation(); st.folded[surface + a.id] = !folded; draw(); }; }
    g.append(head);
    const wanted = plan_now()[st.step];
    for (const p of a.pages) {
      if (p.meta.nav === false || !S.on_of(p.meta).includes(surface)) continue;
      const row = st.ix.by.get(a.id + '.nav-' + p.id);
      if (folded && !(wanted && wanted.row === row)) continue;
      const i = h('div', 'navi' + (here && p.id === st.page ? ' at' : ''), p.meta.label);
      i.onclick = (ev) => { ev.stopPropagation(); if (st.picking) return pressed(row); open_page(a.id, p.id); st.sel = ''; draw(); };
      badge(i, row);
      g.append(i);
    }
    into.append(g);
  }
}

const frame_elements = (place, surface) => { const hst = host_now(); return hst ? rows_of(hst, S.shell_elements(hst), (r) => (r.it.place || 'top') === place && S.on_of(r.it).includes(surface)) : []; };

// the bar an app shown inside a shell heads its pages with
function app_bar() {
  const a = app_now(), hst = host_now();
  if (!a || !hst || a === hst) return null;
  const bar = h('div', 'appbar');
  bar.append(h('i', 'mark'), h('strong', '', a.name), h('span', 'chip', 'App (in ' + (hst.raw.application.navigation || {}).group + ')'));
  if (a.raw.application.status) bar.append(h('span', 'status', a.raw.application.status));
  return bar;
}

// (the navigation behind a menu button is drawn open while a step presses an entry of it)
const menu_open = (surface) => { const s = plan_now()[st.step]; return !!st.menu[surface] || !!(s && s.row && (s.row.kind === 'nav' || (s.row.frame && s.row.it.place === 'side'))); };

// ---- a headset's room: panels that are moved as they are in one ----

// (a room's scale: dots a metre at the 1.2 m a window stands at, and the eye's distance in dots)
const K = 440, EYE = 900, REST = 1.2;
const PLACED = { vr: { window: [0.12, 0, 1.2], navigation: [-0.95, 0, 1.2] }, ar: { window: [0.12, 0, 1.2], navigation: [-0.95, 0, 1.2] } };
// (a chart standing out of its page, on a panel of its own in front of the window)
for (const k of ['vr', 'ar']) PLACED[k].chart = [0.1, 0.07, 1.08]; // AR stands as VR does unless the design says otherwise

// where a panel stands on a surface, [right, up, away] in metres: the design's, or the usual
// the theme a surface is drawn in: the shell's own word for it (the shell owns the theme), or the usual
const THEMES = ['light', 'dark'], USUAL_THEME = { web: 'light', mobile: 'light', vr: 'dark', ar: 'dark' };
function theme_of(surface) {
  const hst = host_now(), kept = hst && hst.raw.shell && hst.raw.shell.themes && hst.raw.shell.themes[surface];
  return THEMES.includes(kept) ? kept : USUAL_THEME[surface];
}
function keep_theme(surface, theme) {
  const hst = host_now();
  if (!hst) return;
  const sh = hst.raw.shell || (hst.raw.shell = {}), all = sh.themes || (sh.themes = {});
  all[surface] = theme;
  touched(hst, 'app.yaml');
}

function place_of(surface, pane) {
  const hst = host_now(), kept = hst && hst.raw.shell && hst.raw.shell.placement && hst.raw.shell.placement[surface];
  const at = (kept && kept[pane]) || PLACED[surface][pane];
  return (st.place[surface + pane] = st.place[surface + pane] || at.slice());
}

function keep_place(surface, pane) {
  const hst = host_now();
  if (!hst) return;
  const sh = hst.raw.shell || (hst.raw.shell = {}), all = sh.placement || (sh.placement = {}), mine = all[surface] || (all[surface] = {});
  mine[pane] = st.place[surface + pane].map((v) => Math.round(v * 100) / 100);
  touched(hst, 'app.yaml');
}

const pane_transform = (at) => 'translate(-50%, -50%) translate3d(' + (at[0] * K) + 'px, ' + (-at[1] * K) + 'px, ' + (EYE * (1 - at[2] / REST)) + 'px) rotateY(' + (Math.atan2(-at[0], at[2]) * 180 / Math.PI) + 'deg)';
const world_transform = (head, fit) => 'scale(' + fit + ') translateZ(' + EYE + 'px) rotateX(' + head[1] + 'deg) rotateY(' + (-head[0]) + 'deg) translateZ(' + (-EYE) + 'px)';

// a room with its panels: a panel's bar drags it, Nearer and Farther (and the wheel
// over its bar) set how far it stands, the room's own ground turns the head
function room(surface, panes, live) {
  const r = h('div', 'room' + (surface === 'ar' ? ' through' : '') + (theme_of(surface) === 'light' ? ' t-light' : '')), world = h('div', 'world');
  const head = (st.head[surface] = st.head[surface] || [0, 0]);
  // (the room drawn smaller where the page has less room than both panels take)
  // (and no taller than the page has room for, so a room is seen whole)
  const tall = live ? Math.max(340, Math.min(640, $('main-frame').clientHeight - 44)) : 640;
  if (live) r.style.height = tall + 'px';
  const fit = live ? Math.max(0.45, Math.min(1, ($('main-frame').clientWidth - 4) / 1080, tall / 640)) : 0.8;
  world.style.transform = world_transform(head, fit);
  const told = h('div', 'rule');
  const tell = (pane) => { const at = pane && place_of(surface, pane); told.textContent = at ? pane + ': ' + at[2].toFixed(2) + ' m away, ' + Math.abs(at[0]).toFixed(2) + ' m to the ' + (at[0] < 0 ? 'left' : 'right') + ', ' + Math.abs(at[1]).toFixed(2) + ' m ' + (at[1] < 0 ? 'down' : 'up') : surface === 'vr' ? 'drag a panel by its bar · Nearer and Farther, or the wheel over the bar, for depth · drag the room to turn your head' : 'the room is seen through · the panels are moved as in VR'; };
  tell('');
  for (const [pane, el] of panes) {
    const at = place_of(surface, pane);
    el.style.transform = pane_transform(at);
    if (!live) continue;
    const bar = el.querySelector('.bar');
    if (!bar) { world.append(el); continue; }
    const depth = (by_) => { at[2] = Math.min(4, Math.max(0.45, at[2] + by_)); el.style.transform = pane_transform(at); tell(pane); };
    bar.onpointerdown = (ev) => {
      if (ev.target.closest('[data-act]')) return;
      ev.preventDefault(); ev.stopPropagation();
      bar.setPointerCapture(ev.pointerId);
      let x = ev.clientX, y = ev.clientY, moved = false;
      bar.onpointermove = (e2) => {
        const scale = fit * K * REST / at[2];
        at[0] += (e2.clientX - x) / scale; at[1] -= (e2.clientY - y) / scale;
        x = e2.clientX; y = e2.clientY; moved = true;
        el.style.transform = pane_transform(at); tell(pane);
      };
      bar.onpointerup = () => { bar.onpointermove = bar.onpointerup = null; if (moved) keep_place(surface, pane); };
    };
    bar.onwheel = (ev) => { ev.preventDefault(); depth(ev.deltaY > 0 ? 0.05 : -0.05); clearTimeout(bar.kept); bar.kept = setTimeout(() => keep_place(surface, pane), 400); };
    for (const b of bar.querySelectorAll('[data-act=near], [data-act=far]')) b.onclick = (ev) => { ev.stopPropagation(); depth(b.dataset.act === 'near' ? -0.15 : 0.15); keep_place(surface, pane); };
    world.append(el);
  }
  if (!live) for (const [, el] of panes) world.append(el);
  r.onpointerdown = (ev) => {
    if (!live || ev.target.closest('.pane')) return;
    r.setPointerCapture(ev.pointerId);
    let x = ev.clientX, y = ev.clientY;
    r.onpointermove = (e2) => {
      head[0] = Math.max(-70, Math.min(70, head[0] + (e2.clientX - x) * 0.12)); head[1] = Math.max(-30, Math.min(30, head[1] + (e2.clientY - y) * 0.12));
      x = e2.clientX; y = e2.clientY;
      world.style.transform = world_transform(head, fit);
    };
    r.onpointerup = () => { r.onpointermove = r.onpointerup = null; };
  };
  r.append(world, told);
  return r;
}

// ---- drawing: a surface ----

function frame(surface, live) {
  const f = h('div', 'frame s-' + surface), p = page_now(), flow = flow_row(), hst = host_now();
  const head = h('h3', '', NAMES[surface]);
  head.append(h('small', '', RULES[surface]));
  f.append(head);
  const off = (flow && !S.on_of(flow.it).includes(surface)) ? 'this flow is not for ' + NAMES[surface] : (p && !S.on_of(p.meta).includes(surface)) ? 'this page is not on ' + NAMES[surface] : '';
  if (off) { f.classList.add('off'); head.append(h('small', '', '· ' + off)); }
  const sheet = h('div', 'sheet' + (theme_of(surface) === 'dark' ? ' t-dark' : '')), title = p ? p.meta.label : '';
  const main = h('div', 'w-main'), bar = app_bar();
  if (bar) main.append(bar);
  main.append(h('div', 'w-title', title), content(surface));
  const side_tools = () => { const t = h('div', 'tools'); for (const r of frame_elements('side', surface)) t.append(element(r, surface)); return t; };
  const menu_button = () => { const m = h('span', 'menu', '☰ Menu'); m.dataset.act = 'menu'; m.onclick = (ev) => { ev.stopPropagation(); st.menu[surface] = !st.menu[surface]; draw(); }; return m; };
  if (surface === 'web') {
    const top = h('div', 'w-top'), shell = h('div', 'w-shell'), side = h('div', 'w-side');
    top.append(h('i', 'mark'), h('strong', '', hst ? hst.name : ''));
    for (const r of frame_elements('top', surface)) top.append(element(r, surface));
    navigation(side, surface, false);
    side.append(side_tools());
    shell.append(side, main);
    sheet.append(top, shell);
  } else if (surface === 'mobile') {
    const ph = h('div', 'phone'), top = h('div', 'w-top');
    top.append(menu_button(), h('strong', '', hst ? hst.name : title));
    ph.append(top);
    if (menu_open(surface)) { const drawer = h('div', 'drawer'); for (const r of frame_elements('top', surface)) drawer.append(element(r, surface)); navigation(drawer, surface, false); drawer.append(side_tools()); ph.append(drawer); }
    ph.append(main);
    sheet.append(ph);
  } else {
    const win = h('div', 'pane win'), wbar = h('div', 'bar'), side = h('div', 'pane side'), sbar = h('div', 'bar');
    const button = (words, act) => { const b = h('span', '', words); b.dataset.act = act; return b; };
    // (the navigation stands beside the window and moves with it: it has no bar of its own)
    const inner = h('div', 'inside');
    for (const r of frame_elements('top', surface)) inner.append(element(r, surface));
    navigation(inner, surface, true);
    inner.append(side_tools());
    side.append(inner);
    // (the headset's bar, under the window: the frame's elements placed `bar`, the page's title
    // after the first two — Move and Back — as the drawn page has it; Nearer and Farther move
    // the window, as they do there)
    const bars = frame_elements('bar', surface);
    bars.forEach((r, i) => {
      if (i === 2) wbar.append(h('strong', '', title));
      const b = element(r, surface);
      if (/nearer$/.test(r.it.id)) b.dataset.act = 'near';
      if (/farther$/.test(r.it.id)) b.dataset.act = 'far';
      wbar.append(b);
    });
    if (bars.length < 3) wbar.append(h('strong', '', title));
    const body = h('div', 'inside');
    body.append(main);
    win.append(body, wbar);
    const panes = [['window', win]];
    panes.unshift(['navigation', side]);
    // (the chart in hand stands out on a panel of its own, with its third dimension)
    const picked = st.sel && st.ix.by.get(st.sel), pc = picked && picked.kind === 'element' && picked.it.type === 'chart' && picked.it.chart ? picked : null;
    if (pc && window.LoryChart) {
      const cp = h('div', 'pane deep'), cbar = h('div', 'bar');
      cbar.append(h('strong', '', pc.it.label), h('span', '', 'Move'));
      st.turn = st.turn || [-30, 12];
      cp.append(cbar, LoryChart.deep(pc.app.samples[pc.it.chart.sample], pc.it.chart, pc.app.samples, st.turn));
      cp.onclick = (ev) => ev.stopPropagation();
      panes.push(['chart', cp]);
    }
    sheet.append(room(surface, panes, live));
  }
  sheet.onclick = () => { if (st.sel) { st.sel = ''; draw(); } };
  f.append(sheet);
  return f;
}

// ---- drawing: the structure ----

// a line of the tree asking for a name, in place
function asked(into, words, done) {
  const li = h('li', 'ask'), i = h('input');
  i.type = 'text'; i.placeholder = words; i.spellcheck = false;
  i.onkeydown = (ev) => { if (ev.key === 'Enter') { const v = i.value.trim(); st.asking = ''; if (v) done(v); else draw(); } else if (ev.key === 'Escape') { st.asking = ''; draw(); } };
  li.append(i);
  into.append(li);
  setTimeout(() => i.focus(), 0);
}
// a new group's id on a page: the prefix its elements' ids share (sim- of sim-date), then
// the heading's words, `-group` after it where an element has that id already
function group_id(a, p, words) {
  const ids = S.page_elements(p).map((e) => e && e.id).filter(Boolean), counts = {};
  for (const id of ids) { const k = String(id).split('-')[0]; counts[k] = (counts[k] || 0) + 1; }
  const prefix = Object.keys(counts).sort((x, y) => counts[y] - counts[x])[0] || p.id;
  let id = prefix + '-' + slug(words);
  if (!slug(words)) return '';
  if (st.ix.by.has(a.id + '.' + id)) id += '-group';
  return st.ix.by.has(a.id + '.' + id) ? '' : id;
}

const slug = (words) => words.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');

function add_element(type) {
  const a = app_now(), p = page_now();
  if (!p) return;
  if (!p.body) p.body = { id: p.id };
  const into = tab_now() || p.body, base = (tab_now() ? tab_now().id : p.id) + '-' + type;
  let n = 1;
  while (st.ix.by.has(a.id + '.' + base + '-' + n)) n++;
  const made = { id: base + '-' + n, type, label: type[0].toUpperCase() + type.slice(1) };
  const like = (into.elements || []).slice(-1)[0];
  if (like && like.group) made.group = like.group;
  (into.elements || (into.elements = [])).push(made);
  st.sel = a.id + '.' + made.id;
  touched(a, p.file);
}

function draw_tree() {
  const tree = $('tree');
  tree.textContent = '';
  const line = (depth, cls, words, small) => { const li = h('li', cls, words); li.style.paddingLeft = (6 + depth * 14) + 'px'; if (small !== undefined) li.append(h('small', '', small)); tree.append(li); return li; };
  const plus = (li, title, act) => { const b = h('button', 'plus', '+'); b.title = title; b.onclick = (ev) => { ev.stopPropagation(); act(); }; li.append(b); return b; };
  const el_line = (depth, row) => { const li = line(depth, 'leaf' + (st.sel === key_of(row) ? ' on' : ''), row.it.id, row.it.type); li.onclick = () => { show(row); st.sel = key_of(row); draw(); }; };
  // the elements of a page or a tab under the groups they are in, as the page shows them:
  // a group's line folds it, and its name is changed in place (every element of it follows)
  const grouped = (depth, a, p, rows) => {
    const groups = [];
    for (const r of rows) { const g = r.it.group || ''; let at = groups.find((x) => x.name === g); if (!at) groups.push(at = { name: g, rows: [] }); at.rows.push(r); }
    if (groups.length === 1 && !groups[0].name) { for (const r of rows) el_line(depth, r); return; }
    for (const g of groups) {
      const key = a.id + '/' + p.id + '/' + g.name, shut = !!st.shut[key], gr = S.group_of(p, g.name), sel = a.id + '.' + g.name;
      // (a group's line: its heading, then its id; the arrow folds it, the line picks it)
      const gl = line(depth, 'group' + (gr && st.sel === sel ? ' on' : ''), '', String(g.rows.length));
      const fold = h('b', 'fold', shut ? '▸ ' : '▾ ');
      fold.title = 'Fold the group';
      fold.onclick = (ev) => { ev.stopPropagation(); st.shut[key] = !shut; draw(); };
      gl.prepend(fold, document.createTextNode(gr ? gr.label : (g.name || 'no group')), h('code', 'gid', gr ? gr.id : ''));
      gl.title = gr ? 'The group ' + gr.id + ' of ' + p.meta.label : 'Elements of ' + p.meta.label + ' in no group';
      gl.onclick = () => { if (gr) st.sel = sel; else st.shut[key] = !shut; draw(); };
      if (gr) { const pen = h('button', 'plus', '✎'); pen.title = 'Rename the group\'s heading'; pen.onclick = (ev) => { ev.stopPropagation(); st.asking = 'group:' + key; draw(); }; gl.append(pen); }
      if (st.asking === 'group:' + key) asked(tree, 'the group\'s new heading', (words) => { gr.label = words; touched(a, p.file); });
      if (!shut) for (const r of g.rows) el_line(depth + 1, r);
    }
  };
  for (const a of st.model.apps) {
    const hst = S.host_of(st.model, a), top = line(0, 'apph' + (a.type === 'shell' ? '' : ' guest'), a.name, a.type === 'shell' ? 'shell' : hst && hst !== a ? 'in ' + hst.name : 'app');
    top.prepend(h('i', 'mark'));
    if (a.type === 'shell') { line(1, 'branch', 'frame'); for (const r of rows_of(a, S.shell_elements(a))) el_line(2, r); }
    const ph = line(1, 'branch', 'pages', String(a.pages.length));
    plus(ph, 'Add a page to ' + a.name, () => { st.asking = 'page:' + a.id; draw(); });
    if (st.asking === 'page:' + a.id) asked(tree, 'the new page\'s name', (words) => {
      const id = slug(words);
      if (!id || st.ix.by.has(a.id + '.' + id)) return draw();
      const meta = { id, label: words, route: '/' + id };
      (a.raw.application.pages || (a.raw.application.pages = [])).push(meta);
      a.pages.push({ meta, id, file: 'pages/' + id + '.yaml', body: null });
      st.ix = S.index(st.model);
      open_page(a.id, id);
      touched(a, 'app.yaml');
    });
    for (const p of a.pages) {
      const here = a.id === st.app && p.id === st.page, n = S.page_elements(p).length;
      const li = line(2, 'page' + (here ? ' on' : '') + (n || (p.body && (p.body.tabs || []).length) ? '' : ' bare'), p.meta.label, n ? String(n) : '—');
      li.onclick = () => { open_page(a.id, p.id); st.sel = ''; draw(); };
      if (!here) continue;
      plus(li, 'Add a tab to ' + p.meta.label, () => { st.asking = 'tab:' + p.id; draw(); });
      const gb = plus(li, 'Add a group to ' + p.meta.label, () => { st.asking = 'newgroup:' + p.id; draw(); });
      gb.textContent = '+ group';
      if (st.asking === 'newgroup:' + p.id) asked(tree, 'the new group\'s heading', (words) => {
        const id = group_id(a, p, words);
        if (!id) return draw();
        if (!p.body) p.body = { id: p.id };
        (p.body.groups || (p.body.groups = [])).push({ id, label: words });
        st.sel = a.id + '.' + id;
        touched(a, p.file);
      });
      const b = p.body || {};
      grouped(3, a, p, rows_of(a, b.elements));
      if (st.asking === 'tab:' + p.id) asked(tree, 'the new tab\'s name', (words) => {
        const id = p.id + '-' + slug(words);
        if (st.ix.by.has(a.id + '.' + id)) return draw();
        if (!p.body) p.body = { id: p.id };
        (p.body.tabs || (p.body.tabs = [])).push({ id, label: words });
        st.tab = id;
        touched(a, p.file);
      });
      for (const t of b.tabs || []) {
        const tl = line(3, 'tab' + (t.id === st.tab ? ' on' : ''), t.label, 'tab');
        tl.onclick = () => { st.tab = t.id; st.sel = ''; draw(); };
        if (t.id === st.tab) grouped(4, a, p, rows_of(a, t.elements));
      }
    }
  }
  const parts = $('parts'), p = page_now();
  parts.textContent = '';
  parts.append(h('p', 'hint', p ? 'Every kind of component Lory has (' + S.TYPES.length + '), whether this page uses it or not. Press one to add it to ' + (tab_now() ? tab_now().label : p.meta.label) + '.' : 'Choose a page first.'));
  for (const t of S.TYPES) {
    const b = h('button', 'part');
    const used = p ? S.page_elements(p).filter((e) => e && e.type === t).length : 0;
    b.append(control({ type: t, label: t }), h('span', '', t + (used ? ' · ' + used + ' on this page' : '')));
    if (used) b.classList.add('used');
    b.onclick = () => add_element(t);
    parts.append(b);
  }
  const bad = S.check(st.model), pr = $('problems');
  pr.textContent = '';
  for (const x of bad) {
    const li = h('li', '', [x.app, x.file, x.at].filter(Boolean).join(' · ') + ': ' + x.says);
    li.onclick = () => { const row = st.ix.by.get(x.app + '.' + x.at); if (row) { show(row); st.sel = key_of(row); draw(); } };
    pr.append(li);
  }
  if (!bad.length) pr.append(h('li', 'none', 'none'));
  return bad.length;
}

// ---- drawing: the flows ----

const ACT_MARK = { press: '◉', pick: '▾', enter: 'T', shows: '✓', changes: 'Δ' };
const ACT_WORD = { press: 'Press', pick: 'Pick', enter: 'Type into', shows: 'See', changes: 'See change' };

function draw_flows() {
  const fl = $('flows');
  fl.textContent = '';
  for (const kind of S.KINDS) {
    const rows = st.model.apps.flatMap((a) => a.flows.map((f) => st.ix.by.get(a.id + '.' + f.value.workflow.id))).filter((r) => r && r.it.kind === kind);
    if (!rows.length) continue;
    fl.append(h('li', 'kindh', KIND_NAMES[kind]));
    for (const r of rows) {
      const li = h('li', key_of(r) === st.flow ? 'on' : '', r.label);
      li.append(h('small', '', (r.it.on || []).join(' ')));
      li.onclick = () => {
        if (st.picking === 'do') return pressed(r);
        st.flow = st.flow === key_of(r) ? '' : key_of(r);
        st.step = -1; st.picking = '';
        if (st.flow && r.it.from) show(S.find(st.ix, r.app, r.it.from));
        draw();
      };
      fl.append(li);
    }
  }
  const chain = $('chain'), bar = $('chainbar'), row = flow_row();
  chain.textContent = ''; bar.textContent = '';
  if (!row) { chain.append(h('p', 'hint', 'Choose a flow on the left to see its steps, or add one.')); return; }
  const w = row.it, own = w.steps || (w.steps = []), steps = plan(row), done = () => touched(row.app, row.flow.file);
  const from = w.kind === 'task' && S.find(st.ix, row.app, w.from);
  bar.append(h('strong', '', row.label), h('span', 'hint', { reach: 'reach', task: 'task on ' + (from ? from.label : '?') + (w.after ? ', after “' + ((S.find(st.ix, row.app, w.after) || {}).label || w.after) + '”' : ''), journey: 'journey' }[w.kind] || ''));
  const back = h('button', '', '◂'), on = h('button', '', '▸'), act = h('select'), add = h('button', '', st.picking ? 'Cancel' : '+ Step');
  const go = (i) => { if (i < 0 || i >= steps.length) return; st.step = i; st.picking = ''; show(steps[i].row); draw(); };
  back.title = 'Step back'; on.title = 'Step on';
  back.onclick = () => go(st.step - 1); on.onclick = () => go(st.step + 1);
  back.disabled = st.step <= 0; on.disabled = st.step >= steps.length - 1;
  for (const k of w.kind === 'journey' ? ['do'] : Object.keys(S.ACTS).filter((x) => x !== 'do')) { const o = h('option', '', k); o.selected = k === (st.picking || 'press'); act.append(o); }
  add.onclick = () => { st.picking = st.picking ? '' : act.value; draw(); };
  act.onchange = () => { if (st.picking) { st.picking = act.value; draw(); } };
  const tools = h('span', 'pushed');
  tools.append(back, on, act, add);
  bar.append(tools);
  if (st.picking) bar.append(h('span', 'hint picking', st.picking === 'do' ? 'now press the flow to do, in the list' : 'now press what to `' + st.picking + '` in the wireframe: an element, a tab, an entry of the navigation'));
  chain.append(h('span', 'start', 'Start'));
  let part = null;
  steps.forEach((s, i) => {
    if (w.kind === 'journey' && s.of !== part) {
      part = s.of;
      const tag = h('span', 'part', s.of.label), x = h('b', '', '×'), n = s.own;
      x.title = 'Take this flow out of the journey';
      x.onclick = (ev) => { ev.stopPropagation(); own.splice(n, 1); st.step = -1; done(); };
      tag.append(x);
      chain.append(h('i', 'arrow', '→'), tag);
    }
    const box = h('div', 'step' + (i === st.step ? ' on' : '') + (s.row ? '' : ' lost') + (s.act === 'shows' || s.act === 'changes' ? ' check' : ''));
    const words = h('span');
    words.append(h('small', '', (i + 1) + ' · ' + (ACT_WORD[s.act] || s.act)), h('strong', '', s.row ? s.row.label : s.ref + '?'));
    box.append(h('i', 'ico', ACT_MARK[s.act] || '?'), words);
    if (s.top) { const x = h('b', '', '×'), n = s.own; x.title = 'Take this step out'; x.onclick = (ev) => { ev.stopPropagation(); own.splice(n, 1); st.step = -1; done(); }; box.append(x); }
    box.onclick = () => go(i);
    chain.append(h('i', 'arrow', '→'), box);
  });
}

// ---- drawing: the details ----

function field(label, input) {
  const f = h('div', 'field');
  f.append(h('span', '', label), input);
  return f;
}

function text_input(value, change) {
  const i = h('input');
  i.type = 'text'; i.value = value || ''; i.spellcheck = false;
  i.onchange = () => change(i.value.trim());
  return i;
}

function surfaces_input(it, done) {
  const row = h('div', 'row');
  for (const s of S.SURFACES) {
    const l = h('label'), c = h('input');
    c.type = 'checkbox'; c.checked = S.on_of(it).includes(s);
    c.onchange = () => {
      const now = S.SURFACES.filter((x) => (x === s ? c.checked : S.on_of(it).includes(x)));
      if (now.length === S.SURFACES.length || !now.length) delete it.on; else it.on = now;
      done();
    };
    l.append(c, document.createTextNode(NAMES[s]));
    row.append(l);
  }
  return row;
}

// (an id renamed wherever a flow speaks of it: bare in its own app, `app.id` in another)
function renamed(row, now) {
  const was = row.id;
  if (!now || now === was || st.ix.by.has(row.app.id + '.' + now)) return false;
  for (const a of st.model.apps) for (const f of a.flows) {
    const w = f.value.workflow, mine = a === row.app;
    const swap = (v) => (mine && v === was ? now : v === row.app.id + '.' + was ? row.app.id + '.' + now : v);
    let hit = false;
    for (const s of w.steps || []) { const k = S.act_of(s); if (k && swap(s[k]) !== s[k]) { s[k] = swap(s[k]); hit = true; } }
    if (hit) st.dirty.add(a.id + '::' + f.file);
  }
  return true;
}

function draw_details() {
  const fbox = $('flow'), box = $('props'), a = app_now(), p = page_now(), t = tab_now(), hst = host_now(), flow = flow_row();
  fbox.textContent = ''; box.textContent = '';
  if (flow) {
    const w = flow.it, done = () => touched(flow.app, flow.flow.file);
    fbox.append(h('h2', '', { reach: 'Reach', task: 'Task', journey: 'Journey' }[w.kind] || 'Flow'));
    fbox.append(field('label', text_input(w.label, (v) => { w.label = v; done(); })));
    fbox.append(h('p', 'hint', 'On which surfaces it runs:'), surfaces_input(w, done));
  }
  const row = st.sel && st.ix.by.get(st.sel), e = row && row.kind === 'element' ? row.it : null;
  if (row && row.kind === 'group') {
    const g = row.it, done = () => touched(row.app, row.page.file), held = S.page_elements(row.page).filter((x) => x && x.group === g.id);
    box.append(h('h2', '', 'Group'));
    box.append(field('id', text_input(g.id, (v) => { const was = g.id; if (renamed(row, v)) { g.id = v; for (const x of held) x.group = v; st.sel = row.app.id + '.' + v; } done(); })));
    box.append(field('label', text_input(g.label, (v) => { g.label = v; done(); })));
    box.append(h('p', 'hint', 'The heading ' + held.length + ' element' + (held.length === 1 ? '' : 's') + ' of ' + row.page.meta.label + ' stand under. The app draws the group as one card with this id, so a fault is found by it.'));
  }
  if (e) {
    const home = home_of(row), done = () => touched(row.app, home.file);
    box.append(h('h2', '', row.frame ? 'Element of ' + row.app.name + '\'s frame' : 'Element'));
    box.append(field('id', text_input(e.id, (v) => { if (renamed(row, v)) { e.id = v; st.sel = row.app.id + '.' + v; } done(); })));
    box.append(field('label', text_input(e.label, (v) => { e.label = v; done(); })));
    const type = h('select');
    for (const k of S.TYPES) { const o = h('option', '', k); o.selected = k === e.type; type.append(o); }
    type.onchange = () => { e.type = type.value; done(); };
    box.append(field('type', type));
    if (!row.frame) {
      const gs = h('select'), none = h('option', '', 'no group');
      none.value = ''; gs.append(none);
      for (const g of S.page_groups(row.page)) { const o = h('option', '', g.label + '  (' + g.id + ')'); o.value = g.id; o.selected = g.id === e.group; gs.append(o); }
      gs.onchange = () => { if (gs.value) e.group = gs.value; else delete e.group; done(); };
      box.append(field('group', gs));
    }
    const flags = h('div', 'row');
    for (const [k, words] of [['required', 'required'], ['primary', 'the main action']]) {
      const l = h('label'), c = h('input');
      c.type = 'checkbox'; c.checked = !!e[k];
      c.onchange = () => { if (c.checked) e[k] = true; else delete e[k]; done(); };
      l.append(c, document.createTextNode(words));
      flags.append(l);
    }
    box.append(flags, h('p', 'hint', 'On which surfaces it is:'), surfaces_input(e, done));
    if (e.type === 'chart' && e.chart && window.LoryChart) {
      box.append(h('h2', '', 'Chart'));
      box.append(field('sample', text_input(e.chart.sample, (v) => { e.chart.sample = v; done(); })));
      const deep = h('select');
      for (const k of Object.keys(LoryChart.DEPTHS)) { const o = h('option', '', k); o.selected = k === (e.chart.depth || 'flat'); deep.append(o); }
      deep.onchange = () => { e.chart.depth = deep.value; done(); };
      box.append(field('depth', deep), h('p', 'hint', LoryChart.DEPTHS[e.chart.depth] || LoryChart.DEPTHS.flat), h('p', 'hint', 'The depth shows in VR and AR, where the chart stands out on its own panel while it is picked. Drag the chart to see it from the side.'));
    }
    const acts = h('div', 'row');
    const move = (by_) => { const i = home.list.indexOf(e), j = i + by_; if (j < 0 || j >= home.list.length) return; home.list.splice(i, 1); home.list.splice(j, 0, e); done(); };
    const up = h('button', '', 'Earlier'), down = h('button', '', 'Later'), gone = h('button', '', 'Remove');
    up.onclick = () => move(-1); down.onclick = () => move(1);
    gone.onclick = () => { home.list.splice(home.list.indexOf(e), 1); st.sel = ''; done(); };
    acts.append(up, down, gone);
    box.append(acts);
    return;
  }
  if (t) {
    const done = () => touched(a, p.file);
    box.append(h('h2', '', 'Tab'), field('id', h('code', '', t.id)), field('label', text_input(t.label, (v) => { if (v) t.label = v; done(); })), h('p', 'hint', 'On which surfaces it is:'), surfaces_input(t, done));
    const gone = h('button', '', 'Remove the tab');
    gone.onclick = () => { p.body.tabs.splice(p.body.tabs.indexOf(t), 1); st.tab = ((p.body.tabs || [])[0] || {}).id || ''; done(); };
    const r = h('div', 'row');
    r.append(gone);
    box.append(r);
  }
  if (p) {
    const done = () => touched(a, 'app.yaml');
    box.append(h('h2', '', 'Page'), field('id', h('code', '', p.id)), field('label', text_input(p.meta.label, (v) => { if (v) p.meta.label = v; done(); })), field('route', text_input(p.meta.route, (v) => { p.meta.route = v; done(); })), h('p', 'hint', 'On which surfaces it is:'), surfaces_input(p.meta, done));
    // (a page's place among its application's pages: the order of the navigation)
    const order = h('div', 'row'), at = a.pages.indexOf(p);
    const move = (by_) => {
      const j = at + by_;
      if (j < 0 || j >= a.pages.length) return;
      a.pages.splice(at, 1); a.pages.splice(j, 0, p);
      a.raw.application.pages = a.pages.map((x) => x.meta);
      done();
    };
    const up = h('button', '', 'Earlier'), down = h('button', '', 'Later');
    up.disabled = at <= 0; down.disabled = at >= a.pages.length - 1;
    up.onclick = () => move(-1); down.onclick = () => move(1);
    order.append(h('span', 'hint', 'Place ' + (at + 1) + ' of ' + a.pages.length + ' in the navigation'), up, down);
    box.append(order);
  }
  if (a) {
    box.append(h('h2', '', 'Application'));
    const card = h('div', 'about' + (a.type === 'shell' ? '' : ' guest'));
    card.append(h('strong', '', a.name), h('span', 'chip', a.type === 'shell' ? 'the shell' : 'an app shown inside ' + (hst ? hst.name : '?')));
    const says = h('ul');
    if (a.type === 'shell') says.append(h('li', '', 'Owns the frame: the top bar, the navigation, the theme, the sign-in'), h('li', '', 'Owns its ' + a.pages.length + ' pages'), h('li', '', 'Shows ' + (housed().slice(1).map((x) => x.name).join(', ') || 'no app') + ' inside the frame'));
    else says.append(h('li', '', 'Owns its ' + a.pages.length + ' pages, and nothing of the frame'), h('li', '', 'Its pages are the group “' + ((a.raw.application.navigation || {}).group || a.name) + '” of the navigation'), h('li', '', 'Takes from its host: ' + (((a.raw.application.host || {}).inherit || []).join(', ') || 'nothing named')));
    card.append(says);
    box.append(card);
  }
}

// a thing pressed in a wireframe (or a flow in the list, for a journey)
function pressed(row) {
  const flow = flow_row();
  if (st.picking && flow) {
    flow.it.steps.push({ [st.picking]: row.app === flow.app ? row.id : key_of(row) });
    st.picking = '';
    touched(flow.app, flow.flow.file);
    st.step = plan(flow).length - 1;
    return draw();
  }
  if (row.kind !== 'element') return;
  st.sel = st.sel === key_of(row) ? '' : key_of(row);
  draw();
}

function draw() {
  if (!st.model) return;
  const chips = $('chips');
  chips.textContent = '';
  for (const s of S.SURFACES) {
    const b = h('button', s === st.main ? 'on' : '', NAMES[s]);
    b.onclick = () => { st.main = s; draw(); };
    chips.append(b);
  }
  const a = app_now(), p = page_now(), t = tab_now();
  $('crumb').textContent = [a && a.name, p && p.meta.label, t && t.label].filter(Boolean).join('  /  ');
  $('recentre').hidden = !(st.main === 'vr' || st.main === 'ar');
  // (the theme of the surface in hand: the shell's, kept in its design)
  const themes = $('themes'), hst_ = host_now();
  themes.textContent = '';
  themes.title = hst_ ? 'The theme ' + NAMES[st.main] + ' is drawn in. ' + hst_.name + ' owns it; it is kept in its app.yaml.' : '';
  for (const k of THEMES) {
    const b = h('button', k === theme_of(st.main) ? 'on' : '', k === 'light' ? 'Light' : 'Dark');
    b.disabled = !hst_;
    b.onclick = () => { if (k !== theme_of(st.main)) keep_theme(st.main, k); };
    themes.append(b);
  }
  const scroll = $('main-frame').scrollTop;
  $('main-frame').textContent = '';
  $('main-frame').append(frame(st.main, true));
  $('main-frame').scrollTop = scroll;
  const side = $('side-frames');
  side.textContent = '';
  for (const s of ['web', 'ar', 'vr'].filter((x) => x !== st.main)) {
    const mini = h('div', 'mini'), inner = h('div', 'shrunk');
    inner.append(frame(s, false));
    mini.append(inner);
    mini.title = 'Work on ' + NAMES[s];
    mini.onclick = () => { st.main = s; draw(); };
    side.append(mini);
  }
  const bad = draw_tree();
  draw_flows();
  draw_details();
  const flow = flow_row();
  $('file').textContent = flow ? '# ' + flow.app.folder + '/' + flow.flow.file + '\n' + S.emit(flow.flow.value) : p && p.body ? '# ' + a.folder + '/' + p.file + '\n' + S.emit({ page: p.body }) : a ? '# ' + a.folder + '/app.yaml\n' + S.emit(a.raw, a.lead) : '';
  $('save').disabled = !st.dirty.size;
  $('status').textContent = (st.dirty.size ? st.dirty.size + ' file' + (st.dirty.size > 1 ? 's' : '') + ' changed, not saved · ' : 'saved · ') + (bad ? bad + ' problem' + (bad > 1 ? 's' : '') : 'no problems');
}

for (const tabs of [$('left-tabs'), $('right-tabs')]) for (const b of tabs.children) b.onclick = () => {
  for (const x of tabs.children) { x.classList.toggle('on', x === b); $(x.dataset.show).hidden = x !== b; }
};

$('recentre').onclick = () => { st.head = {}; st.place = {}; draw(); };

// ---- the separators: a pane given more room or less, and kept so for the next visit ----

const LIMITS = { left: [170, 520], right: [200, 620], 'side-frames': [70, 460], strip: [90, 620] };
let sizes = {};
try { sizes = JSON.parse(localStorage.getItem('lory-design-sizes') || '{}') || {}; } catch (e) { sizes = {}; }
// (the small views once stood beside the canvas: a width kept from then is not a height)
if (!sizes.below) { delete sizes['side-frames']; sizes.below = 1; }
function sized(pane, size) {
  const el = $(pane), tall = pane === 'strip' || pane === 'side-frames', [least, most] = LIMITS[pane];
  const room = tall ? $('mid').clientHeight - 160 : document.body.clientWidth - 420;
  const to = Math.round(Math.max(least, Math.min(most, Math.max(least, room), size)));
  el.style[tall ? 'height' : 'width'] = to + 'px';
  // (the small views are drawn to the width they are given)
  if (pane === 'side-frames') el.style.setProperty('--mini', String(Math.max(0.08, (to - 18) / 760)));
  return to;
}
for (const pane of Object.keys(LIMITS)) if (sizes[pane]) sized(pane, sizes[pane]);
for (const bar of document.querySelectorAll('.split')) {
  const pane = bar.dataset.pane, way = Number(bar.dataset.way), tall = pane === 'strip' || pane === 'side-frames';
  bar.onpointerdown = (ev) => {
    ev.preventDefault();
    bar.setPointerCapture(ev.pointerId);
    bar.classList.add('held');
    const from = tall ? ev.clientY : ev.clientX, was = tall ? $(pane).offsetHeight : $(pane).offsetWidth;
    bar.onpointermove = (e2) => { sizes[pane] = sized(pane, was + way * ((tall ? e2.clientY : e2.clientX) - from)); };
    bar.onpointerup = () => {
      bar.onpointermove = bar.onpointerup = null;
      bar.classList.remove('held');
      try { localStorage.setItem('lory-design-sizes', JSON.stringify(sizes)); } catch (e) {}
      draw();
    };
  };
  // (a double press puts the pane back to its own size)
  bar.ondblclick = () => { delete sizes[pane]; $(pane).style.width = $(pane).style.height = ''; $(pane).style.removeProperty('--mini'); try { localStorage.setItem('lory-design-sizes', JSON.stringify(sizes)); } catch (e) {} draw(); };
}

$('newflow').onsubmit = (ev) => {
  ev.preventDefault();
  const a = app_now(), words = $('newflow-id').value.trim(), kind = $('newflow-kind').value;
  const id = slug(words);
  if (!a || !id || st.ix.by.has(a.id + '.' + id)) return;
  const w = { id, kind, label: words, steps: [] };
  if (kind === 'task') w.from = st.page;
  const file = 'flows/' + (kind === 'reach' ? 'reach' : kind === 'journey' ? 'journeys' : st.page) + '/' + id + '.yaml';
  a.flows.push({ file, value: { workflow: w } });
  $('newflow-id').value = '';
  st.flow = a.id + '.' + id; st.step = -1;
  touched(a, file);
};

$('save').onclick = () => save().catch((e) => { $('status').textContent = 'not saved: ' + e.message; });
window.addEventListener('beforeunload', (ev) => { if (st.dirty.size) ev.preventDefault(); });
load();
