// Lory Studio's Design page: an application's design, and the app itself running.
//
// A design is a folder (app.yaml, pages/ID.yaml, flows/**.yaml, data.yaml,
// samples/: see spec.js and the design package's README), read and written
// through the helper (`python3 studio.py serve --spec HOST --spec APP`, or a
// project made or opened here: `--projects FOLDER`). A shell (Myna) owns the
// frame: the top bar, the navigation, the theme and the sign-in; an app shown
// inside it (finchdash) owns its pages alone. An app that stands alone owns
// its frame too.
//
// The page opens on the running app: each page of it as the Studio's preview
// serves it (the app built and run interpreted on its own port), on each
// device type it is made for (Web, Phone, VR and AR; VR and AR drawn by the
// drawn page in the Studio's made-up headset), and the browser checker
// (conform.py) run from here over the page in view, its faults listed on the
// page they name. Its structure, its components and their details are edited
// beside it; its flows in the flow view (flow.js).

const query = new URLSearchParams(location.search);
// (`?helper=` names a helper of this machine, and no other: what the helper answers is shown and
// framed here, so a link that named somebody's server would let it run a script in this page)
function of_this_machine(address) {
  try { const u = new URL(address); return /^https?:$/.test(u.protocol) && ['localhost', '127.0.0.1', '[::1]'].includes(u.hostname); } catch (e) { return false; }
}
const NAMED = of_this_machine(query.get('helper')) ? query.get('helper') : '';
// (a page served by a helper itself (on any port) speaks to that helper; one a site serves, to 3990's)
let HELPER = (NAMED || (location.port === '3990' ? '' : 'http://127.0.0.1:3990')).replace(/\/$/, '');
const S = window.LorySpec;
const $ = (id) => document.getElementById(id);
const NAMES = { web: 'Web', mobile: 'Phone', vr: 'VR', ar: 'AR' };
// (app.yaml's device types, as the design package writes them, and the displays the checkers play on)
const SURFACE_OF = { web: 'web', phone: 'mobile', vr: 'vr', ar: 'ar' };
const KIND_NAMES = { reach: 'Reach a page', task: 'Tasks on a page', journey: 'Journeys' };

const st = {
  model: null, ix: null, dirty: new Set(),
  gone: new Set(),   // 'app::file' of a page removed: its file is taken away at Save
  met: new Map(),    // 'app::file' -> what stands on disk there that this page has not read, once Save has said so: {text, over}
  app: '', page: '', tab: '', sel: '', flow: '', step: -1, asking: '', shut: {},
  project: null,     // the New project screen's form, while it is open: {name, runs, services, workspace, devices, folder, busy, said}
  offered: null,     // what the helper offers a new project (/project/offered)
  checked: {},       // 'app::page' -> what the browser checker found of a page: {faults, checked, seconds, at}
  checking: '',      // 'app::page' being checked
  check_said: '',    // the checker's last words, when it could not check
  picked: '',        // the fault pressed, 'surface|at|n'
};
window.design = st;

// ---- the helper ----

// (the folder each design was read from, by its number: an ask of a design says both, `at` and `of`, as a
// helper started again on other designs while this page stood open gives the number to another of them)
let FOLDERS = [];
async function helper(path, body) {
  const of = FOLDERS[body ? body.at : (/[?&]at=(\d+)/.exec(path) || [])[1]];
  if (of && body) body = { ...body, of };
  else if (of && !/[?&]of=/.test(path)) path += '&of=' + encodeURIComponent(of);
  const r = await fetch(HELPER + path, { method: body === undefined ? 'GET' : 'POST', headers: { 'X-Lory-Studio': '1', 'Content-Type': 'application/json' }, body: body === undefined ? undefined : JSON.stringify(body) });
  if (!r.ok) throw new Error(await r.text());
  return r;
}

async function load(want) {
  let listed;
  // (the helper that served this page answers here when it is one)
  if (HELPER && !NAMED) { try { const r = await fetch('/spec/list', { headers: { 'X-Lory-Studio': '1' } }); if (r.ok && /json/.test(r.headers.get('content-type') || '')) HELPER = ''; } catch (e) { /* a site's own /studio/: the helper is 3990's */ } }
  try {
    listed = await (await helper('/spec/list')).json();
  } catch (e) {
    $('status').textContent = /design folder/.test(e.message) ? e.message : 'the helper is not running: python3 studio.py serve --spec HOST --spec APP (or --projects FOLDER)';
    return;
  }
  try { st.offered = await (await helper('/project/offered')).json(); } catch (e) { st.offered = null; }
  // (a design is read in one answer)
  const folders = await Promise.all(listed.folders.map(async (f, at) => {
    let files = null, kit = null;
    const one = '?at=' + at + '&of=' + encodeURIComponent(f.folder);
    try {
      const all = await (await helper('/spec/all' + one)).json();
      if (all && all.files) { files = all.files; kit = all.kit || null; }
    } catch (e) { /* read a file at a time, below */ }
    // (the kit's manifests beside the design: what the palette and the property panel offer)
    if (!kit) { try { kit = await (await helper('/spec/kit' + one)).json(); } catch (e) { /* a helper with no kit */ } }
    if (!files) {
      files = {};
      const read = await Promise.all(f.files.map(async (name) => (await helper('/spec/read' + one + '&name=' + encodeURIComponent(name))).text()));
      f.files.forEach((name, i) => { files[name] = read[i]; });
    }
    const ordered = {};
    for (const name of f.files) if (name in files) ordered[name] = files[name];
    return { at, folder: f.folder, files: ordered, kit };
  }));
  st.model = S.build(folders);
  FOLDERS = folders.map((f) => f.folder);
  st.texts = {}; // (each design's files as they were read, or written since: the Data page changes data.yaml and samples/ over them)
  for (const f of folders) st.texts[f.at] = f.files;
  st.met.clear();
  LoryData.reset();
  st.ix = S.index(st.model);
  st.dirty.clear(); st.gone.clear();
  await LoryFlow.load(folders); // (flow view) definitions in the new form, described by the helper
  $('folder').textContent = listed.folders.map((f) => f.folder).join('  ·  ');
  // (no design yet: the New project screen)
  if (!st.model.apps.length) { open_project(); return; }
  const wanted = want || (query.get('page') || '').split('.');
  const designed = st.model.apps.filter((a) => a.type !== 'shell').concat(st.model.apps).flatMap((a) => a.pages.filter((p) => p.body).map((p) => [a.id, p.id]))[0];
  const first = wanted.length === 2 && S.app_of(st.model, wanted[0]) ? wanted : designed || (st.model.apps[0] && st.model.apps[0].pages[0] && [st.model.apps[0].id, st.model.apps[0].pages[0].id]);
  if (first) open_page(first[0], first[1]);
  LoryFlow.opened(); // (flow view) ?flow=APP.FLOW opens on it
  // (a preview already running, started before this page was opened, is shown)
  for (const a of st.model.apps) if (LoryFlow.state.apps[a.id]) LoryFlow.state_of(a.id).then(() => draw());
  draw();
}

function text_of(app, file) {
  const data = LoryData.text_of(app, file); // (the Data page) data.yaml and a table's samples, as it changed them
  if (typeof data === 'string') return data;
  const mine = LoryFlow.text_of(app, file); // (flow view) a definition in the new form writes its own files
  if (typeof mine === 'string') return mine;
  // (app.yaml written over the text it was read from: what did not change keeps its lines)
  if (file === 'app.yaml') return typeof app.text === 'string' ? S.rewrite(app.text, app.raw) : S.emit(app.raw, app.lead);
  const page = app.pages.find((p) => p.file === file);
  // (a page written over the text it was read from: a look picked changes its one line)
  if (page) return typeof page.text === 'string' ? S.rewrite(page.text, { page: page.body }) : S.emit({ page: page.body });
  const flow = app.flows.find((f) => f.file === file);
  return flow ? S.emit(flow.value) : null; // (none where nothing of that name is here any more)
}

// What stands on disk where Save is about to write, held to what this page read or wrote there last.
// A file changed since by another hand (another window of the designer, an editor), or one that stood
// where a page or a flow is made here, is not written over unseen: nothing is saved, and the reader is
// told. The next Save writes this page's, and the other is kept in the design's .removed/. One that
// cannot be read holds more than this page shows of it: it is never written over, only left out. Where
// what stands there cannot be told at all, as with a file of the design that is no text, nothing is
// saved until it can.
async function look_at_disk() {
  const told = [];
  for (const at of new Set([...st.dirty].map((key) => S.app_of(st.model, key.split('::')[0]).at))) {
    let there;
    try { there = (await (await helper('/spec/all?at=' + at)).json()).files || {}; } catch (e) {
      if (/the helper has no/.test(e.message)) continue; // (one from before it was asked so)
      throw new Error('what stands on disk is not read, and nothing is written over it unseen: ' + e.message);
    }
    for (const key of st.dirty) {
      const [id, file] = key.split('::'), app = S.app_of(st.model, id), text = there[file];
      if (app.at !== at) continue;
      let bad = '';
      try { S.parse(text || ''); } catch (e) { bad = e.message; }
      if (text === undefined || (!bad && text === text_read(app, file))) { st.met.delete(key); continue; }
      if (st.met.has(key) && st.met.get(key).text === text) continue;
      st.met.set(key, { text, over: !bad });
      told.push(file + (bad ? ' cannot be read (' + bad + ') and is not written over: mend it by hand, then open this page again. Save again saves the rest' : ' was changed on disk since this page read it. Save again to write over it (the one there is kept in .removed/), or open this page again to have it'));
    }
  }
  if (told.length) throw new Error(told.join('. '));
}
const made_here = (app, file) => app.pages.concat((LoryFlow.state.apps[app.id] || {}).flows || []).find((x) => x.file === file);
// (a file as this page read it or last wrote it: none for a page or a flow made here, whatever stands
// in its place, but where that is the one taken away here under the same name)
function text_read(app, file) {
  const key = app.id + '::' + file, made = file === 'app.yaml' ? app : made_here(app, file);
  return made && typeof made.text !== 'string' && !st.gone.has(key) && !LoryFlow.gone(app.id, file) ? undefined : (st.texts[app.at] || {})[file];
}

// One file as Save leaves it: written, or taken away. False where it is still to be saved.
async function save_file(app, file, key) {
  const met = st.met.get(key);
  // (a query typed on while it was being written, and a file that cannot be read; one that another
  // Save has written meanwhile is done)
  if (file.startsWith('queries/') || !st.dirty.has(key) || (met && !met.over)) return false;
  const text = text_of(app, file);
  if (met || st.gone.has(key) || LoryFlow.gone(app.id, file)) {
    // (a flow removed or renamed, a page removed: its old file taken away (one never saved is not there))
    try { await helper('/spec/remove', { at: app.at, name: file }); } catch (e) { if (!/there is no/.test(e.message)) throw e; }
    st.gone.delete(key); st.met.delete(key);
    LoryFlow.went(app.id, file);
    delete st.texts[app.at][file];
  }
  // (one made since under the name of one taken away is written in its place)
  if (typeof text === 'string') await helper('/spec/write', { at: app.at, name: file, text });
  // (what is changed while its file is being written is still to be saved)
  const all = text_of(app, file) === text;
  if (typeof text === 'string') {
    st.texts[app.at][file] = text;
    // (a flow that was read from its file goes on from what it was then: flow.js's `saved` moves it on)
    const made = file === 'app.yaml' ? app : made_here(app, file);
    if (made && (made === app || file.startsWith('pages/') || typeof made.text !== 'string')) made.text = text;
  }
  return all;
}

async function save() {
  const wrote = [];
  await LoryData.save_queries(); // (the Data page) an import's query, beside the design
  for (const key of [...st.dirty]) {
    const [id, file] = key.split('::'), app = S.app_of(st.model, id);
    try {
      if (!wrote.length) await look_at_disk(); // (before the first is written)
      if (!await save_file(app, file, key)) continue;
    } catch (e) {
      // (tried last the next time, so one that cannot be saved does not keep the others from it)
      if (st.dirty.delete(key)) st.dirty.add(key);
      draw();
      throw e;
    }
    st.dirty.delete(key);
    wrote.push(key);
  }
  LoryData.saved(wrote);
  await LoryFlow.saved(wrote); // (flow view) the reader asked again, and held to what was written
  draw();
}

// ---- finding things ----

const app_now = () => S.app_of(st.model, st.app);
const page_now = () => { const a = app_now(); return a && a.pages.find((p) => p.id === st.page); };
const tab_now = () => { const p = page_now(); return p && p.body && (p.body.tabs || []).find((t) => t.id === st.tab); };
// (the app whose frame an app's pages are shown in, itself for a shell: as the reader says it of a
// definition in the new form, describe's host and type; the Studio's own reading of an older one)
function host_said(a) {
  const A = a && LoryFlow.state.apps[a.id], said = A && A.desc && A.desc.app;
  if (!said) return S.host_of(st.model, a);
  return S.app_of(st.model, said.host) || (said.type === 'shell' ? a : null);
}
const host_now = () => host_said(app_now());
// (a page as the reader says it, for a definition in the new form: its route, its displays)
const page_said = (a, p) => { const A = a && p && LoryFlow.state.apps[a.id]; return (A && A.desc && (A.desc.pages || []).find((x) => x.id === p.id)) || null; };
const flow_row = () => (st.flow ? st.ix.by.get(st.flow) : null);
// (the looks a component's manifest declares, as the reader says them for a definition in the new
// form: describe's `components`; the Studio's own reading of the kit for an older one)
function looks_said(a, type) {
  const A = a && LoryFlow.state.apps[a.id], c = A && A.desc && (A.desc.components || []).find((x) => x.draws === type);
  if (c && Array.isArray(c.looks)) return c.looks.map((lk) => ({ id: lk.id, label: lk.label || lk.id, default: lk.default || '', options: (lk.options || []).map(String), needs_icon: (lk.needs_icon || []).map(String), icons: (lk.icons || []).map(String), built: !!lk.built }));
  const pt = S.part_drawing(a, type);
  return pt ? pt.looks : [];
}
const key_of = (row) => row.app.id + '.' + row.id;
const rows_of = (app, list, more) => (list || []).filter((e) => e && e.id).map((e) => st.ix.by.get(app.id + '.' + e.id)).filter((r) => r && (!more || more(r)));
const slug = (words) => words.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
// (the device types an app is made for, as its definition says them: every one where it says none)
function devices_of(a) {
  const A = a && LoryFlow.state.apps[a.id], said = A && A.desc && A.desc.app && A.desc.app.devices;
  const raw = Array.isArray(said) && said.length ? said : (a && a.raw.application && Array.isArray(a.raw.application.devices) && a.raw.application.devices.length ? a.raw.application.devices : Object.keys(SURFACE_OF));
  return ['web', 'mobile', 'vr', 'ar'].filter((s) => raw.some((d) => SURFACE_OF[d] === s || d === s));
}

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

// the steps of a flow in the old form, a journey's flows opened out: [{act, ref, row, of, own}]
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

// ---- drawing: small helpers ----

function h(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text;
  return e;
}
function btn(words, act, cls, k) {
  const b = h('button', cls || '', words);
  b.type = 'button';
  if (k) b.dataset.k = k;
  b.onclick = act;
  return b;
}

// ---- the running app: a page on each device type, the browser checker over it ----

// The app's page as it runs, in a frame for each display: laid out at its own size, then drawn
// smaller to fit. VR and AR are the drawn page entered in the made-up headset the app serves at
// /studio/ (its left eye). The flow view's Run shows its flow's page the same way.
function device_frames(base, route, label, surfaces) {
  const dev = h('div', 'fv-devices');
  dev.setAttribute('aria-label', 'The app, running');
  const url = base + route, drawn = base + '/_drawn' + route;
  const bench = (kind) => base + '/studio/index.html?at=' + encodeURIComponent('/_drawn' + route) + '&enter=' + kind + '&plain=1';
  const frame = (surface, src, w, ht, note) => {
    const name = NAMES[surface], f = h('figure', 'fv-dev ' + (surface === 'mobile' ? 'phone' : surface));
    const cap = h('figcaption');
    const a = h('a', '', src.replace(/^https?:\/\//, ''));
    a.href = src; a.target = '_blank'; a.rel = 'noopener';
    cap.append(h('span', 'fv-devmark'), h('strong', '', name), ' ', a);
    cap.firstChild.setAttribute('aria-live', 'polite');
    const hold = h('div', 'fv-hold'), ifr = h('iframe');
    ifr.src = src; ifr.title = name + ': ' + label; ifr.loading = 'eager';
    ifr.style.width = w + 'px'; ifr.style.height = ht + 'px';
    hold.append(ifr);
    f.dataset.surface = surface;
    const said = h('p', 'fv-devsay');
    said.setAttribute('role', 'status');
    f.append(cap, hold, said);
    if (note) f.append(h('p', 'fv-hint', note));
    const fit = () => { const s = Math.min(1, (hold.clientWidth || w) / w); ifr.style.transform = 'scale(' + s + ')'; hold.style.height = Math.round(ht * s) + 'px'; };
    requestAnimationFrame(fit);
    new ResizeObserver(fit).observe(hold);
    return f;
  };
  if (surfaces.includes('web')) dev.append(frame('web', url, 1280, 800));
  if (surfaces.includes('mobile')) dev.append(frame('mobile', url, 390, 780));
  // (a frame the shape of the headset's eye, 660 by 691, so its picture fills it)
  if (surfaces.includes('vr')) dev.append(frame('vr', bench('vr'), 660, 691, 'The page as the headset draws it (' + drawn.replace(/^https?:\/\//, '') + '), entered in VR in the Studio\'s made-up headset: its left eye.'));
  if (surfaces.includes('ar')) dev.append(frame('ar', bench('ar'), 660, 691, 'The same drawn page entered in AR: the room is seen through behind it.'));
  dev.classList.toggle('fv-few', surfaces.length < 4);
  return dev;
}
window.device_frames = device_frames;

const check_key = () => st.app + '::' + st.page;

// the browser checker run over the page in view, on the app's device types
async function check_page() {
  const a = app_now(), p = page_now(), A = a && LoryFlow.state.apps[a.id];
  if (!A || !p || st.checking) return;
  const key = st.checking = check_key(); // (what it finds is this page's, whichever is in view by then)
  st.check_said = ''; st.picked = '';
  const began = Date.now(), tick = setInterval(() => { st.check_said = 'checking ' + p.meta.label + ' against its design on ' + devices_of(a).map((s) => NAMES[s]).join(', ') + '… ' + Math.round((Date.now() - began) / 1000) + ' s'; draw_page_view(); }, 1000);
  draw();
  try {
    const r = await (await helper('/flow/conform', { at: A.at, page: p.id, surfaces: devices_of(a) })).json();
    st.checked[key] = Object.assign(r, { at: Date.now() });
    st.check_said = r.says ? 'not checked: ' + r.says : '';
  } catch (e) { st.check_said = 'not checked: ' + e.message; }
  clearInterval(tick);
  st.checking = '';
  draw();
}

// a fault pressed: the element or the group's card it names, picked in the structure and its details
function press_fault(f, n) {
  const a = app_now(), row = a && (st.ix.by.get(a.id + '.' + f.at) || (host_now() && st.ix.by.get(host_now().id + '.' + f.at)));
  st.picked = f.surface + '|' + f.at + '|' + n;
  if (row && (row.kind === 'element' || row.kind === 'group')) {
    show(row); st.sel = key_of(row);
    // (the line in the structure brought into view, its group opened)
    if (row.it.group) delete st.shut[row.app.id + '/' + row.page.id + '/' + row.it.group];
  }
  draw();
  const line = document.querySelector('#tree li.on');
  if (line) line.scrollIntoView({ block: 'nearest' });
}

// ---- the page as its design says it, before it runs: a wireframe ----
// Drawn from the definition alone (nothing built, nothing served): the page's groups as cards in
// their order, each element a box of its kind with its label, a tab's elements under its tab. A
// box pressed picks its element, a card's heading its group, as a line of the structure does.
const WIRE_WIDE = new Set(['table', 'chart', 'list', 'tiles', 'spans', 'code-editor', 'code-cells', 'notice', 'tabs', 'toolbar', 'pagination', 'empty', 'slider']);
function wire_box(a, e) {
  const t = e.type || 'text', label = e.label || e.id;
  const b = h('button', 'wf-el wf-' + t.replace(/[^a-z-]/g, '') + (WIRE_WIDE.has(t) ? ' wf-wide' : '') + (st.sel === a.id + '.' + e.id ? ' on' : ''));
  b.type = 'button'; b.dataset.k = 'wire.el.' + e.id; b.title = e.id + ' · ' + t;
  const off = Array.isArray(e.on) && e.on.length && !e.on.includes('web') && !e.on.includes('mobile');
  if (off) b.classList.add('wf-headset');
  const kind = h('small', 'wf-kind', t + (off ? ' · headset only' : ''));
  if (t === 'button') b.append(h('span', 'wf-btn' + (e.primary ? ' wf-primary' : ''), label));
  else if (t === 'checkbox' || t === 'toggle' || t === 'radio') b.append(h('span', 'wf-tick'), h('span', '', label));
  else if (t === 'stat') b.append(h('span', 'wf-cap', label), h('span', 'wf-figure', '—'));
  else if (t === 'table') { b.append(h('span', 'wf-cap', label)); const g = h('span', 'wf-rows'); for (let i = 0; i < 4; i++) g.append(h('i')); b.append(g); }
  else if (t === 'chart') b.append(h('span', 'wf-cap', label), h('span', 'wf-plot'));
  else if (t === 'list') { b.append(h('span', 'wf-cap', label)); const g = h('span', 'wf-chips'); for (let i = 0; i < 3; i++) g.append(h('i')); b.append(g); }
  else if (t === 'text' || t === 'notice' || t === 'empty' || t === 'chip') b.append(h('span', 'wf-words', label));
  else b.append(h('span', 'wf-cap', label), h('span', 'wf-field'));
  b.append(kind);
  b.onclick = () => { st.sel = a.id + '.' + e.id; draw(); };
  return b;
}
function wireframe(a, p) {
  const box = h('div', 'wf'), body = p.body || {};
  box.dataset.k = 'wire';
  const tabs = body.tabs || [], tab = tabs.find((t) => t && t.id === st.tab) || tabs[0];
  const els = (body.elements || []).concat(tab ? (tab.elements || []) : []).filter((e) => e && e.id);
  if (tabs.length) {
    const strip = h('div', 'wf-tabs');
    for (const t of tabs) { const b = h('button', t === tab ? 'on' : '', t.label || t.id); b.type = 'button'; b.onclick = () => { st.tab = t.id; st.sel = ''; draw(); }; strip.append(b); }
    box.append(strip);
  }
  const groups = S.page_groups(p), named = new Set(groups.map((g) => g.id));
  // (a toolbar's buttons stand under the toolbar's group)
  const bars = Object.fromEntries(els.filter((e) => e.type === 'toolbar').map((e) => [e.id, e.group || '']));
  const group_of = (e) => (bars[e.group] !== undefined ? bars[e.group] : (e.group || ''));
  const loose = els.filter((e) => !named.has(group_of(e)));
  // (a group drawn inside another, `in:` naming it: its card inside that one's, after what that one
  // holds, quieter; one in a circle or in a group the page lacks drawn in the page's body)
  const up_of = (g) => (g.in && g.in !== g.id && named.has(g.in) && !nest_circle(p, g.id) ? g.in : '');
  const card = (g, held) => {
    const c = h('section', 'wf-card' + (g && st.sel === a.id + '.' + g.id ? ' on' : '') + (g && g.layer ? ' wf-layer' : '') + (g && up_of(g) ? ' wf-inner' : ''));
    if (g) {
      const head = h('button', 'wf-head', g.label || g.id);
      head.type = 'button'; head.dataset.k = 'wire.group.' + g.id; head.title = g.id;
      const notes = [g.layer ? 'opens as a ' + g.layer : '', g.while ? 'shown only while something holds' : ''].filter(Boolean);
      if (notes.length) head.append(h('small', 'wf-kind', notes.join(' · ')));
      head.onclick = () => { st.sel = a.id + '.' + g.id; draw(); };
      c.append(head);
    }
    const inside = h('div', 'wf-body'), look = (g && g.look) || {};
    if (look.lays === 'grid') { inside.classList.add('wf-grid'); inside.style.gridTemplateColumns = 'repeat(' + (Number(look.columns) || 2) + ', minmax(0, 1fr))'; }
    for (const e of held) inside.append(wire_box(a, e));
    const kids = g ? groups.filter((k) => k !== g && up_of(k) === g.id) : [];
    if (!held.length && !kids.length) inside.append(h('p', 'wf-none', g ? 'Nothing stands under this group yet: pick it, then add a component.' : ''));
    for (const k of kids) inside.append(card(k, els.filter((e) => group_of(e) === k.id)));
    c.append(inside);
    return c;
  };
  if (loose.length) box.append(card(null, loose));
  for (const g of groups) if (!up_of(g)) box.append(card(g, els.filter((e) => group_of(e) === g.id)));
  if (!groups.length && !els.length) box.append(h('p', 'fv-empty', p.meta.label + ' has nothing on it yet: add a group with + group in Structure, then components into it.'));
  return box;
}

function draw_page_view() {
  const stage = $('stage'), a = app_now(), p = page_now();
  const top = $('pv-top'), frames = $('pv-frames'), faults = $('pv-faults');
  top.textContent = ''; faults.textContent = '';
  if (!a || !p) { frames.textContent = ''; frames.dataset.key = ''; top.append(h('p', 'fv-hint', 'Choose a page in Structure to see it running.')); return; }
  const A = LoryFlow.state.apps[a.id], surfaces = devices_of(a);
  const head = h('div', 'row pv-head');
  head.append(h('strong', '', p.meta.label), h('span', 'hint', 'as it runs, on ' + surfaces.map((s) => NAMES[s]).join(', ') + (surfaces.length < 4 ? ' (the device types ' + a.name + ' is made for)' : '')));
  top.append(head);
  if (!A) {
    frames.textContent = ''; frames.dataset.key = '';
    top.append(h('p', 'fv-hint', a.name + '\'s design is not in the form Build reads (no data.yaml, no flow:), so it is not run from here.'));
    frames.append(wireframe(a, p));
    return;
  }
  const r = A.run, running = !!(r && r.running), busy = LoryFlow.state.busy;
  const acts = h('div', 'fv-acts pv-acts');
  acts.append(btn(busy === 'run' ? 'Running…' : running ? 'Run again' : 'Run the app', () => LoryFlow.run(a.id, { play: false, stay: true, tests: false }), 'fv-go', 'page.run'));
  acts.lastChild.disabled = !!busy || !!st.checking;
  acts.lastChild.title = 'Save, build, start ' + a.name + ' in a preview, and show this page on each device type';
  const ck = btn(st.checking === check_key() ? 'Checking…' : 'Check against the design', () => check_page(), '', 'page.check');
  ck.disabled = !running || !!busy || !!st.checking;
  ck.title = running ? 'The browser checker: this page held to its design on ' + surfaces.map((s) => NAMES[s]).join(', ') : 'Run the app first';
  acts.append(ck);
  top.append(acts);
  const said = LoryFlow.said_of(a.id);
  if (said) top.append(h('p', 'fv-said' + (said.bad ? ' bad' : ''), said.text));
  if (!running) {
    frames.textContent = ''; frames.dataset.key = '';
    frames.append(h('p', 'fv-hint wf-say', busy === 'run' ? 'The app is starting in a preview: Build, then the app served interpreted (about 20 s).' : 'The page as its design says it. Run the app to build it and see ' + p.meta.label + ' on ' + surfaces.map((s) => NAMES[s]).join(', ') + '.'));
    frames.append(wireframe(a, p));
    return;
  }
  const route = (page_said(a, p) || {}).route || '/';
  const key = r.url + route + '|' + (r.started || '') + '|' + (r.at || '') + '|' + surfaces.join(',');
  if (frames.dataset.key !== key) {
    frames.textContent = '';
    frames.dataset.key = key;
    frames.append(device_frames(r.url, route, p.meta.label, surfaces));
  }
  // (what the checker found, on the frame of each display and listed under them)
  const got = st.checked[check_key()];
  for (const f of frames.querySelectorAll('.fv-dev')) {
    const s = f.dataset.surface, mine = got ? got.faults.filter((x) => x.surface === s) : [], m = f.querySelector('.fv-devmark'), say = f.querySelector('.fv-devsay');
    const known = got && (got.checked || []).includes(s);
    f.classList.toggle('ok', !!known && !mine.length); f.classList.toggle('no', mine.length > 0);
    m.className = 'fv-devmark ' + (!known ? '' : mine.length ? 'no' : 'ok');
    m.textContent = !known ? '' : mine.length ? '✗ ' + mine.length : '✓';
    m.title = !known ? 'not checked yet' : mine.length ? mine.length + ' fault' + (mine.length === 1 ? '' : 's') + ' on ' + NAMES[s] : 'held to its design on ' + NAMES[s];
    say.textContent = known && mine.length ? mine.length + ' fault' + (mine.length === 1 ? '' : 's') + ': listed below' : '';
    say.className = 'fv-devsay' + (mine.length ? ' bad' : '');
  }
  if (st.check_said) faults.append(h('p', 'fv-said' + (/^not /.test(st.check_said) ? ' bad' : ''), st.check_said));
  if (!got) return;
  const n = got.faults.length;
  faults.append(h('h2', '', n ? n + ' fault' + (n === 1 ? '' : 's') + ' against the design' : 'Held to its design'));
  faults.append(h('p', 'fv-hint', (n ? 'Press one: the element or the card it names is picked in Structure. ' : '') + 'Checked on ' + (got.checked || []).map((s) => NAMES[s]).join(', ') + ' in ' + got.seconds + ' s' + ((got.skipped || []).length ? ' (' + got.skipped.join('; ') + ')' : '') + '.'));
  const list = h('ul', 'pv-list');
  got.faults.forEach((f, i) => {
    const li = h('li'), b = btn('', () => press_fault(f, i), 'pv-fault' + (st.picked === f.surface + '|' + f.at + '|' + i ? ' on' : ''), 'fault.' + i);
    b.append(h('span', 'pv-where', NAMES[f.surface] || f.surface), h('code', '', f.at), h('span', 'pv-kind', f.kind), h('span', 'pv-says', f.says));
    b.setAttribute('aria-label', (NAMES[f.surface] || f.surface) + ': ' + f.at + ' ' + f.says);
    li.append(b);
    list.append(li);
  });
  faults.append(list);
  // (elements of the design no display showed in the page's opening states: not a fault, since a
  // dialog or a later state may hold them, but an element added and not yet built is one of them)
  const hid = got.not_shown || [];
  if (!hid.length) return;
  faults.append(h('p', 'fv-hint', 'Not shown in its opening states on any display (a dialog, a later state, or not built yet):'));
  const more = h('ul', 'pv-list');
  hid.forEach((at, i) => {
    const f = { surface: 'none', at, kind: 'not shown', says: '' }, li = h('li');
    const b = btn('', () => press_fault(f, i), 'pv-fault pv-hid' + (st.picked === 'none|' + at + '|' + i ? ' on' : ''), 'hidden.' + i);
    b.append(h('code', '', at));
    li.append(b);
    more.append(li);
  });
  faults.append(more);
}

// ---- a project: made, or opened ----

function open_project() {
  const o = st.offered || {};
  st.project = { name: '', runs: 'myna', services: false, workspace: '', devices: ['web', 'phone', 'vr', 'ar'], folder: '', busy: '', said: '', bad: false };
  if (!o.myna) st.project.runs = 'none';
  draw();
  setTimeout(() => { const n = $('np-name'); if (n) n.focus(); }, 0);
}

async function make_project() {
  const f = st.project;
  if (!f || f.busy) return;
  if (!f.name.trim()) { f.said = 'Give the project a name.'; f.bad = true; return draw(); }
  if (!f.devices.length) { f.said = 'Pick one device type at least.'; f.bad = true; return draw(); }
  // (the project made is opened by reading every design again, which would drop what is not saved)
  if (st.dirty.size) { f.said = st.dirty.size + ' file' + (st.dirty.size > 1 ? 's are' : ' is') + ' changed and not saved: save first (a project made reads every design again).'; f.bad = true; return draw(); }
  f.busy = 'new'; f.said = 'making ' + f.name.trim() + ' and building it…'; f.bad = false; draw();
  try {
    const r = await (await helper('/project/new', { name: f.name.trim(), runs: f.runs, services: f.runs === 'none' && f.services ? 'myna' : 'none', workspace: f.workspace, devices: f.devices })).json();
    if (!r.ok) { f.busy = ''; f.said = 'not made: ' + r.says; f.bad = true; return draw(); }
    const built = r.built || {};
    const id = slug(f.name.trim());
    st.project = null;
    // (opened on its first page in Page mode, as a page picked in Structure is: not on the flow
    // of the project open before)
    LoryFlow.state.mode = 'page';
    await load([id, 'home']);
    $('status').textContent = 'made ' + r.folder + ' (port ' + r.port + ')' + (built.ok ? ', built in ' + built.seconds + ' s' : ', not built: ' + ((built.faults || []).join('; ') || built.says || ''));
  } catch (e) { f.busy = ''; f.said = 'not made: ' + e.message; f.bad = true; draw(); }
}

async function open_folder(folder) {
  const f = st.project;
  if (!f || f.busy) return;
  if (!String(folder || '').trim()) { f.said = 'Name the project\'s folder.'; f.bad = true; return draw(); }
  f.busy = 'open'; f.said = 'opening ' + folder + '…'; f.bad = false; draw();
  try {
    const r = await (await helper('/project/open', { folder })).json();
    st.project = null;
    await load(['', '']);
    const a = st.model.apps.find((x) => x.at === r.at);
    if (a && a.pages[0]) { open_page(a.id, a.pages[0].id); LoryFlow.state.mode = 'page'; draw(); }
  } catch (e) { f.busy = ''; f.said = 'not opened: ' + e.message; f.bad = true; draw(); }
}

function draw_project() {
  const box = $('project'), f = st.project, o = st.offered || {};
  document.body.classList.toggle('np-open', !!f);
  box.hidden = !f;
  if (!f) { box.textContent = ''; return; }
  // (a field typed into keeps its place: the form is drawn again only around it)
  const at = document.activeElement, k = at && at.dataset && at.dataset.k, pos = at && at.selectionStart;
  box.textContent = '';
  const card = h('section', 'np-card');
  card.setAttribute('aria-labelledby', 'np-h');
  const hd = h('h1', '', 'New project');
  hd.id = 'np-h';
  card.append(hd);
  if (!o.folder) card.append(h('p', 'fv-said bad', 'The Studio was given no folder to make projects in: python3 studio.py serve --projects FOLDER.'));
  else card.append(h('p', 'fv-hint', 'Made in ' + o.folder + ', in a folder of its own, then built.'));
  const name = h('input');
  name.id = 'np-name'; name.type = 'text'; name.value = f.name; name.spellcheck = false; name.autocomplete = 'off'; name.dataset.k = 'np.name';
  name.oninput = () => { f.name = name.value; };
  name.onkeydown = (ev) => { if (ev.key === 'Enter') make_project(); };
  const nl = h('label', 'np-label', 'Name');
  nl.htmlFor = 'np-name';
  const nf = h('div', 'np-field');
  nf.append(nl, name);
  card.append(nf);
  const where = h('fieldset', 'np-where');
  where.append(h('legend', 'np-label', 'Where it runs'));
  for (const [v, title, words] of [['myna', 'In Myna', 'Its pages join Myna\'s sidebar. Sign-in, the workspace and its tables come from Myna.'], ['none', 'Standalone', 'Its own frame and navigation. It runs by itself, with or without Myna\'s services.']]) {
    const l = h('label', 'np-kind' + (f.runs === v ? ' on' : '')), r = h('input'), words_ = h('span', 'np-kindw');
    r.type = 'radio'; r.name = 'np-runs'; r.value = v; r.checked = f.runs === v; r.dataset.k = 'np.runs.' + v;
    r.disabled = v === 'myna' && !o.myna;
    r.onchange = () => { f.runs = v; draw(); };
    words_.append(h('strong', '', title), h('span', '', v === 'myna' && !o.myna ? 'Myna\'s package was not found beside the Studio (serve --myna FOLDER).' : words));
    l.append(r, words_);
    where.append(l);
  }
  card.append(where);
  if (f.runs === 'none') {
    const l = h('label', 'np-tick'), c = h('input');
    c.type = 'checkbox'; c.checked = f.services; c.dataset.k = 'np.services'; c.disabled = !o.myna;
    c.onchange = () => { f.services = c.checked; draw(); };
    l.append(c, h('span', '', 'With Myna\'s services: sign-in, the workspace and its tables, without Myna\'s frame'));
    card.append(l);
  }
  const ws = h('select');
  ws.id = 'np-ws'; ws.dataset.k = 'np.workspace';
  const uses = f.runs === 'myna' || f.services;
  for (const [v, words] of [['', uses ? 'Its own (the project\'s myna_data)' : 'None: it uses no workspace']].concat((o.workspaces || []).map((w) => [w.folder, w.name + '  (' + w.folder + ')']))) { const op = h('option', '', words); op.value = v; op.selected = v === f.workspace; ws.append(op); }
  ws.disabled = !uses;
  ws.onchange = () => { f.workspace = ws.value; };
  const wl = h('label', 'np-label', 'Workspace');
  wl.htmlFor = 'np-ws';
  const wf = h('div', 'np-field');
  wf.append(wl, ws);
  card.append(wf);
  const dv = h('fieldset', 'np-devices');
  dv.append(h('legend', 'np-label', 'Device types'));
  const row = h('div', 'np-row');
  for (const [d, words] of [['web', 'Web'], ['phone', 'Phone'], ['vr', 'VR'], ['ar', 'AR']]) {
    const l = h('label', 'np-tick np-dev'), c = h('input');
    c.type = 'checkbox'; c.checked = f.devices.includes(d); c.dataset.k = 'np.device.' + d;
    c.onchange = () => { f.devices = ['web', 'phone', 'vr', 'ar'].filter((x) => (x === d ? c.checked : f.devices.includes(x))); };
    l.append(c, h('span', '', words));
    row.append(l);
  }
  dv.append(row);
  card.append(dv);
  if (f.said) { const p = h('p', 'fv-said' + (f.bad ? ' bad' : ''), f.said); p.setAttribute('role', 'status'); card.append(p); }
  const acts = h('div', 'np-acts');
  const cancel = btn('Cancel', () => { st.project = null; draw(); }, '', 'np.cancel');
  cancel.disabled = !st.model || !st.model.apps.length || !!f.busy;
  const make = btn(f.busy === 'new' ? 'Creating…' : 'Create project', () => make_project(), 'fv-go', 'np.create');
  make.disabled = !o.folder || !!f.busy;
  acts.append(cancel, make);
  card.append(acts);
  box.append(card);
  // (Open a project: a folder that has design/)
  const open = h('section', 'np-card np-open');
  open.append(h('h2', '', 'Open a project'));
  const found = (o.found || []).filter((x) => !(o.designs || []).includes(x.design));
  if (found.length) {
    const ul = h('ul', 'np-found');
    for (const x of found) { const li = h('li'); li.append(btn(x.name, () => open_folder(x.folder), '', 'np.found.' + x.name)); li.append(h('small', '', x.folder)); ul.append(li); }
    open.append(h('p', 'fv-hint', 'In ' + o.folder + ':'), ul);
  }
  const fi = h('input');
  fi.id = 'np-folder'; fi.type = 'text'; fi.value = f.folder; fi.placeholder = 'a folder with design/ in it'; fi.spellcheck = false; fi.autocomplete = 'off'; fi.dataset.k = 'np.folder';
  fi.oninput = () => { f.folder = fi.value; };
  fi.onkeydown = (ev) => { if (ev.key === 'Enter') open_folder(f.folder); };
  const fl = h('label', 'np-label', 'Its folder');
  fl.htmlFor = 'np-folder';
  const ff = h('div', 'np-field');
  ff.append(fl, fi);
  const ob = btn(f.busy === 'open' ? 'Opening…' : 'Open', () => open_folder(f.folder), '', 'np.open');
  ob.disabled = !!f.busy;
  open.append(ff, h('div', 'np-acts'));
  open.lastChild.append(ob);
  box.append(open);
  if (k) { const again = box.querySelector('[data-k="' + CSS.escape(k) + '"]'); if (again) { again.focus(); if (pos !== undefined && pos !== null && again.setSelectionRange) try { again.setSelectionRange(pos, pos); } catch (e) { /* not a text field */ } } }
}

// ---- drawing: the structure ----

// a line of the tree asking for a name, in place
function asked(into, words, done) {
  const li = h('li', 'ask'), i = h('input');
  i.type = 'text'; i.placeholder = words; i.spellcheck = false;
  i.dataset.k = 'tree.ask'; // (what is typed is kept while the page is drawn again: `keep_typed`)
  // (one it cannot be named is not taken: why is said under it, what was typed staying to be mended)
  const said = h('span', 'fv-said bad');
  said.setAttribute('role', 'status'); said.dataset.k = 'tree.ask.said';
  i.oninput = () => said.remove();
  i.onkeydown = (ev) => {
    if (ev.key === 'Enter') { const v = i.value.trim(), why = v ? not_named(v) : ''; if (why) { said.textContent = why; li.append(said); return; } st.asking = ''; if (v) done(v); else draw(); }
    else if (ev.key === 'Escape') { st.asking = ''; draw(); }
  };
  li.append(i);
  into.append(li);
  // (not from a field written in meanwhile, when the page is drawn again)
  setTimeout(() => { const at = document.activeElement; if (!at || !/^(INPUT|TEXTAREA|SELECT)$/.test(at.tagName) || into.contains(at)) i.focus(); }, 0);
}
// (why the words typed for a new page, group or tab name none: its id is made of them)
function not_named(words) {
  const at = st.asking.indexOf(':'), kind = st.asking.slice(0, at), p = page_now(), id = slug(words);
  if (kind === 'group') return ''; // (a group's new heading, its id staying)
  if (!id) return 'Its id is made of its name, which needs a letter a to z or a digit.';
  const [app, now] = kind === 'page' ? [st.asking.slice(at + 1), id] : [st.app, kind === 'tab' ? p.id + '-' + id : group_id(app_now(), p, words)];
  return now && !st.ix.by.has(app + '.' + now) ? '' : 'Something of ' + app + ' has the id ' + (now || id) + ' already: another name.';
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

function add_element(type) {
  const a = app_now(), p = page_now();
  if (!p) return;
  if (!p.body) p.body = { id: p.id };
  const into = tab_now() || p.body, base = (tab_now() ? tab_now().id : p.id) + '-' + type;
  let n = 1;
  while (st.ix.by.has(a.id + '.' + base + '-' + n)) n++;
  const pt = S.part_drawing(a, type);
  const made = { id: base + '-' + n, type, label: pt ? pt.label : type[0].toUpperCase() + type.slice(1) };
  const like = (into.elements || []).slice(-1)[0];
  // (into the group picked in the structure or the wireframe, or the picked element's; with
  // nothing picked, the group of the page's last element)
  const picked = st.sel && st.ix.by.get(st.sel);
  if (picked && picked.page === p && picked.kind === 'group') made.group = picked.it.id;
  else if (picked && picked.page === p && picked.kind === 'element' && picked.it.group) made.group = picked.it.group;
  else if (like && like.group) made.group = like.group;
  (into.elements || (into.elements = [])).push(made);
  st.sel = a.id + '.' + made.id;
  touched(a, p.file);
}

// ---- the structure as a tree a keyboard walks (the tree view pattern) ----
// One line holds the Tab stop; the arrows move among the lines shown (Up, Down, Home, End), Right
// opens a folded line and Left folds an open one, Enter or Space picks the line as a press does.
// The line in hand is found again after a drawing, by its place.
function tree_focus() {
  const tree = $('tree'), at = document.activeElement;
  if (!tree || !at || !tree.contains(at) || at.tagName === 'INPUT') return -1;
  return [...tree.children].indexOf(at.closest('#tree > li'));
}
function tree_keys(had) {
  const tree = $('tree'), lines = [...tree.children].filter((li) => !li.classList.contains('ask'));
  tree.setAttribute('role', 'tree'); tree.setAttribute('aria-label', 'Structure');
  const stop = had >= 0 ? Math.min(had, tree.children.length - 1) : Math.max(0, [...tree.children].findIndex((li) => li.classList.contains('on')));
  [...tree.children].forEach((li, i) => {
    if (li.classList.contains('ask')) return;
    li.setAttribute('role', 'treeitem'); li.tabIndex = i === stop ? 0 : -1;
    const f = li.querySelector(':scope > .fold');
    if (f) li.setAttribute('aria-expanded', String(!f.textContent.includes('▸')));
    if (li.classList.contains('on')) li.setAttribute('aria-selected', 'true');
  });
  if (had >= 0 && tree.children[stop] && !tree.querySelector('li.ask')) tree.children[stop].focus({ preventScroll: false });
  tree.onkeydown = (ev) => {
    const li = ev.target.closest && ev.target.closest('#tree > li');
    if (!li || ev.target !== li || ev.altKey || ev.ctrlKey || ev.metaKey) return;
    const at = lines.indexOf(li), fold = li.querySelector(':scope > .fold'), shut = fold && fold.textContent.includes('▸');
    const go = (i) => { const to = lines[Math.max(0, Math.min(lines.length - 1, i))]; if (to) { li.tabIndex = -1; to.tabIndex = 0; to.focus(); } };
    if (ev.key === 'ArrowDown') go(at + 1);
    else if (ev.key === 'ArrowUp') go(at - 1);
    else if (ev.key === 'Home') go(0);
    else if (ev.key === 'End') go(lines.length - 1);
    else if (ev.key === 'ArrowRight') { if (shut) fold.click(); else go(at + 1); }
    else if (ev.key === 'ArrowLeft') { if (fold && !shut && li.classList.contains('group') || fold && !shut && fold.dataset.k) fold.click(); else go(at - 1); }
    else if (ev.key === 'Enter' || ev.key === ' ') li.click();
    else return;
    ev.preventDefault();
  };
}

// ---- a group inside a group (`in: GROUP`) ----
// The groups a group is drawn in, itself first, out to one of the page's body (where they come
// round, the first id seen again ends it); a group is drawn three deep at most, its own card
// counted, as the design package's checker holds.
const NEST_MOST = 3;
function nest_chain(p, id) {
  const chain = [id];
  let at = (S.group_of(p, id) || {}).in;
  while (at && chain.length <= S.page_groups(p).length) { chain.push(at); if (chain.indexOf(at) < chain.length - 1) break; at = (S.group_of(p, at) || {}).in; }
  return chain;
}
function nest_circle(p, id) { const c = nest_chain(p, id); return c.indexOf(c[c.length - 1]) < c.length - 1; }
// how deep a group stands (1: in the page's body), and how many deep it and the groups in it go
function nest_depth(p, id) { return nest_circle(p, id) ? NEST_MOST + 1 : nest_chain(p, id).filter((x) => S.group_of(p, x)).length; }
function nest_height(p, id, seen) {
  seen = seen || new Set([id]);
  let most = 0;
  for (const g of S.page_groups(p)) if (g && g.in === id && !seen.has(g.id)) { seen.add(g.id); most = Math.max(most, nest_height(p, g.id, seen)); }
  return 1 + most;
}
// the groups a group may be drawn inside: none of its own, near or far (a circle), and none that
// would stand it, or a group in it, more than three deep
function nest_choices(p, g) {
  const tall = nest_height(p, g.id);
  return S.page_groups(p).filter((x) => x && x.id && x.id !== g.id && !nest_chain(p, x.id).includes(g.id) && nest_depth(p, x.id) + tall <= NEST_MOST);
}
// a line of choices under a line of the structure: buttons, the first focused, Escape shuts it
function offered(into, depth, choices) {
  const li = h('li', 'ask offer');
  li.style.paddingLeft = (6 + depth * 14) + 'px';
  li.append(h('span', 'hint', 'add'));
  for (const [k, words, title, refused, act] of choices) {
    const b = h('button', '', words);
    b.type = 'button'; b.dataset.k = k; b.title = refused || title;
    b.disabled = !!refused;
    b.onclick = (ev) => { ev.stopPropagation(); act(); };
    li.append(b);
  }
  li.onkeydown = (ev) => { if (ev.key === 'Escape') { ev.preventDefault(); st.asking = ''; draw(); } };
  into.append(li);
  setTimeout(() => { const b = li.querySelector('button:not([disabled])'); if (b) b.focus(); }, 0);
}

function draw_tree() {
  const tree = $('tree');
  tree.textContent = '';
  const line = (depth, cls, words, small) => { const li = h('li', cls, words); li.style.paddingLeft = (6 + depth * 14) + 'px'; if (small !== undefined) li.append(h('small', '', small)); tree.append(li); return li; };
  // (every line's own two actions, the same everywhere: + adds what goes under it, − takes it away;
  // the arrow at its start, and nothing else, folds and opens it)
  const minus = (li, title, act) => { const b = h('button', 'plus minus', '−'); b.title = title; b.onclick = (ev) => { ev.stopPropagation(); act(); }; li.append(b); return b; };
  const plus = (li, title, act) => { const b = h('button', 'plus', '+'); b.title = title; b.onclick = (ev) => { ev.stopPropagation(); act(); }; li.append(b); return b; };
  const el_line = (depth, row) => { const li = line(depth, 'leaf' + (st.sel === key_of(row) ? ' on' : ''), row.it.id, row.it.type); li.dataset.k = 'tree.el.' + row.app.id + '.' + row.it.id; li.onclick = () => { show(row); st.sel = key_of(row); draw(); };
    if (!row.frame) { const rm = minus(li, 'Remove ' + row.it.id + ' from the page', () => { const home = home_of(row); home.list.splice(home.list.indexOf(row.it), 1); st.sel = ''; touched(row.app, home.file); }); rm.dataset.k = 'tree.el.remove'; } };
  // the elements of a page or a tab under the groups they are in, as the page shows them:
  // a group's line folds it, and its name is changed in place (every element of it follows)
  const grouped = (depth, a, p, rows) => {
    const groups = [];
    // (a button whose group is a toolbar stands under the toolbar's group)
    const bars = Object.fromEntries(rows.filter((r) => r.it.type === 'toolbar').map((r) => [r.it.id, r.it.group || '']));
    for (const r of rows) { const g = bars[r.it.group] !== undefined ? bars[r.it.group] : (r.it.group || ''); let at = groups.find((x) => x.name === g); if (!at) groups.push(at = { name: g, rows: [] }); at.rows.push(r); }
    // (a group that holds nothing yet is listed too: a new page's first section)
    for (const g of S.page_groups(p)) if (!groups.some((x) => x.name === g.id)) groups.push({ name: g.id, rows: [] });
    if (groups.length === 1 && !groups[0].name) { for (const r of rows) el_line(depth, r); return; }
    // (a group drawn inside another, `in:` naming it, is listed under that one's elements, a step
    // further in, as the page draws it; one in a circle or in a group the page lacks at the top)
    const inner = (g) => { const gr = S.group_of(p, g.name), up = gr && gr.in; return up && up !== g.name && groups.some((x) => x.name === up) && !nest_circle(p, g.name) ? up : ''; };
    const one_group = (g, depth) => {
      const key = a.id + '/' + p.id + '/' + g.name, shut = !!st.shut[key], gr = S.group_of(p, g.name), sel = a.id + '.' + g.name;
      // (a group's line: its heading, then its id; the arrow folds it, the line picks it)
      const gl = line(depth, 'group' + (gr && st.sel === sel ? ' on' : ''), '', String(g.rows.length));
      const fold = h('b', 'fold', shut ? '▸ ' : '▾ ');
      fold.title = 'Fold the group';
      fold.onclick = (ev) => { ev.stopPropagation(); st.shut[key] = !shut; draw(); };
      gl.prepend(fold, document.createTextNode(gr ? gr.label : (g.name || 'no group')), h('code', 'gid', gr ? gr.id : ''));
      gl.title = gr ? 'The group ' + gr.id + ' of ' + p.meta.label : 'Elements of ' + p.meta.label + ' in no group';
      gl.onclick = () => { if (gr) st.sel = sel; else st.shut[key] = !shut; draw(); };
      // (its + offers what may go under it: a component (the group picked, the Components list shown
      // to choose from) or a group inside it (its heading asked in place, as + group asks); the
      // group taken away once nothing stands under it; its heading is changed in its details)
      if (gr) {
        const add = plus(gl, 'Add a component or a group to ' + (gr.label || gr.id), () => { st.asking = st.asking === 'groupadd:' + key ? '' : 'groupadd:' + key; draw(); }); add.dataset.k = 'tree.group.add';
        add.setAttribute('aria-haspopup', 'true'); add.setAttribute('aria-expanded', String(st.asking === 'groupadd:' + key));
        const within = S.page_groups(p).filter((x) => x && x.in === gr.id), full = g.rows.length > 0 || within.length > 0;
        const rm = minus(gl, full ? 'Not removed while ' + (g.rows.length ? g.rows.length + ' element' + (g.rows.length === 1 ? ' stands' : 's stand') + ' under it: remove or move them first' : 'a group is drawn in it') : 'Remove the group ' + (gr.label || gr.id), () => { const gs = p.body.groups; gs.splice(gs.indexOf(gr), 1); st.sel = ''; touched(a, p.file); });
        rm.disabled = full; rm.dataset.k = 'tree.group.remove';
      }
      if (st.asking === 'group:' + key) asked(tree, 'the group\'s new heading', (words) => { gr.label = words; touched(a, p.file); });
      if (gr && st.asking === 'groupadd:' + key) offered(tree, depth + 1, [
        ['tree.group.add.component', 'a component', 'Pick one from Components to stand under ' + (gr.label || gr.id), '', () => { st.asking = ''; st.sel = sel; draw(); $('left-tabs').children[1].click(); }],
        ['tree.group.add.group', 'a group inside it', 'A card of its own inside ' + (gr.label || gr.id) + ', after what it holds', nest_depth(p, gr.id) >= NEST_MOST ? 'Not inside ' + (gr.label || gr.id) + ': it stands ' + NEST_MOST + ' deep already, its own card counted' : '', () => { st.asking = 'ingroup:' + key; draw(); }],
      ]);
      if (gr && st.asking === 'ingroup:' + key) asked(tree, 'the heading of the group inside ' + (gr.label || gr.id), (words) => {
        const id = group_id(a, p, words);
        if (!id) return draw();
        const gs = p.body.groups, made = { id, label: words, in: gr.id };
        // (after the group and the groups already in it, as the page's order draws them)
        let at = gs.indexOf(gr);
        for (let i = at + 1; i < gs.length; i++) if (gs[i] && nest_chain(p, gs[i].id).includes(gr.id)) at = i;
        gs.splice(at + 1, 0, made);
        st.sel = a.id + '.' + id;
        touched(a, p.file);
      });
      if (!shut) {
        for (const r of g.rows) el_line(depth + 1, r);
        for (const k of groups) if (k !== g && inner(k) === g.name) one_group(k, depth + 1);
      }
    };
    for (const g of groups) if (!inner(g)) one_group(g, depth);
  };
  for (const a of st.model.apps) {
    const hst = host_said(a), alone = a.type !== 'shell' && !(a.raw.application || {}).host;
    const top = line(0, 'apph' + (a.type === 'shell' ? '' : ' guest'), a.name, a.type === 'shell' ? 'shell' : alone ? 'stands alone' : hst && hst !== a ? 'in ' + hst.name : 'app');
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
      li.dataset.k = 'tree.page.' + a.id + '.' + p.id;
      li.onclick = () => { open_page(a.id, p.id); st.sel = ''; if (LoryFlow.state.mode !== 'page') LoryFlow.state.mode = 'page'; draw(); };
      if (!here) { const c = h('b', 'fold', '▸ '); c.title = 'Open the page'; c.onclick = (ev) => { ev.stopPropagation(); li.click(); }; li.prepend(c); continue; }
      // (the open page's own arrow folds its groups and elements away, and opens them again)
      const pkey = 'page:' + a.id + '.' + p.id, pshut = !!st.shut[pkey];
      const pfold = h('b', 'fold', pshut ? '▸ ' : '▾ ');
      pfold.title = pshut ? 'Show what is on the page' : 'Fold the page';
      pfold.dataset.k = 'tree.page.fold';
      pfold.onclick = (ev) => { ev.stopPropagation(); st.shut[pkey] = !pshut; draw(); };
      li.prepend(pfold);
      const gb = plus(li, 'Add a group to ' + p.meta.label, () => { st.asking = 'newgroup:' + p.id; draw(); });
      gb.dataset.k = 'tree.page.addgroup';
      // (the page taken out, from its line too, where a person looks for it: its panel asks first)
      const rm = minus(li, 'Remove the page ' + p.meta.label + '… (asks first)', () => { st.sel = ''; st.asking = 'drop-page:' + a.id + '.' + p.id; draw(); });
      rm.dataset.k = 'tree.page.remove';
      if (st.asking === 'newgroup:' + p.id) asked(tree, 'the new group\'s heading', (words) => {
        const id = group_id(a, p, words);
        if (!id) return draw();
        if (!p.body) p.body = { id: p.id };
        (p.body.groups || (p.body.groups = [])).push({ id, label: words });
        st.sel = a.id + '.' + id;
        touched(a, p.file);
      });
      const b = p.body || {};
      if (!pshut) grouped(3, a, p, rows_of(a, b.elements));
      if (st.asking === 'tab:' + p.id) asked(tree, 'the new tab\'s name', (words) => {
        const id = p.id + '-' + slug(words);
        if (st.ix.by.has(a.id + '.' + id)) return draw();
        if (!p.body) p.body = { id: p.id };
        (p.body.tabs || (p.body.tabs = [])).push({ id, label: words });
        st.tab = id;
        touched(a, p.file);
      });
      for (const t of pshut ? [] : (b.tabs || [])) {
        const tl = line(3, 'tab' + (t.id === st.tab ? ' on' : ''), t.label, 'tab');
        tl.onclick = () => { st.tab = t.id; st.sel = ''; draw(); };
        if (t.id === st.tab) grouped(4, a, p, rows_of(a, t.elements));
      }
    }
  }
  draw_palette();
  // (a saved definition's faults are the reader's, describe's, with Build's; what is typed and not
  // saved yet, the Studio's own check, marked so where both can show)
  const bad = LoryFlow.typed_checks().concat(LoryFlow.problems()), pr = $('problems');
  pr.textContent = '';
  if (bad.some((x) => x.typed) && bad.some((x) => !x.typed)) pr.append(h('li', 'hint', 'Marked “typed, not saved”: the Studio’s check of what is typed; the rest: the definition as saved, as the design package reads it.'));
  for (const x of bad) {
    const li = h('li', x.typed ? 'typed' : '', (x.typed ? 'typed, not saved · ' : '') + [x.app, x.file, x.at].filter(Boolean).join(' · ') + ': ' + x.says);
    // (a fault of a flow opens that flow, with the card it names chosen, as the flow view's own
    // problem list does; any other the thing it names in the structure)
    const opens = /^flow [a-z0-9-]+/.test(x.says || '') && !!LoryFlow.press_problem;
    li.onclick = () => { if (opens) { LoryFlow.press_problem(x); return; } const row = st.ix.by.get(x.app + '.' + x.at); if (row) { show(row); st.sel = key_of(row); draw(); } };
    li.tabIndex = 0; li.setAttribute('role', 'button'); li.dataset.k = 'pproblem.' + pr.children.length;
    li.title = opens ? 'Open the flow it names' : 'Show where it is';
    li.onkeydown = (ev) => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); li.onclick(); } };
    pr.append(li);
  }
  if (!bad.length) pr.append(h('li', 'none', 'none'));
  return bad.length;
}

// ---- the palette: the kit's components, as their manifests say them ----

// what a component is for, in words, from its manifest's role, `holds` and `shows`
const HOLDS = { text: 'words', whole: 'a whole number', number: 'a number', 'yes-no': 'a yes or a no', money: 'money' };
const SHOWS = { rows: 'rows', row: 'one row', value: 'a value' };
function part_words(pt) {
  if (pt.role === 'input') return 'an input; it holds ' + (HOLDS[pt.holds] || pt.holds || 'a value');
  if (pt.role === 'press') return 'a press';
  if (pt.role === 'shows') return 'it shows ' + (SHOWS[pt.shows] || pt.shows || 'its label');
  if (pt.role === 'group') return 'it holds other elements';
  return pt.role || 'a component';
}
// (a manifest's first sentence: what the component is)
const first_sentence = (s) => { const m = /^(.*?[.!?])(\s|$)/.exec(String(s || '')); return (m ? m[1] : String(s || '')).trim(); };
// a component's sample, as its manifest gives it: "label Paper · look tone accent"
function sample_words(sample) {
  const out = [];
  for (const [k, v] of Object.entries(sample || {})) {
    if (v && typeof v === 'object' && !Array.isArray(v)) out.push(k + ' ' + Object.entries(v).map(([x, y]) => x + ' ' + y).join(', '));
    else out.push(k + ' ' + (Array.isArray(v) ? v.join(', ') : String(v)));
  }
  return out.join(' · ');
}
const ROLES = [['input', 'Inputs'], ['press', 'Presses'], ['shows', 'What a page shows'], ['group', 'What holds others']];

function draw_palette() {
  const parts = $('parts'), p = page_now(), ap = app_now(), kit = ap ? S.parts_of(ap) : [];
  parts.textContent = '';
  const into = p ? (tab_now() ? tab_now().label : p.meta.label) : '';
  parts.append(h('p', 'hint', !p ? 'Choose a page first.'
    : !kit.length ? 'No kit was read beside this design, so its components are not known: the helper looks for crow_modules/kit beside design/, then a kit/ of the app\'s, then Lory\'s own.'
    : 'The kit\'s ' + kit.length + ' components, each as its manifest says it. Press one to add it to ' + into + '; Run the app to see it.'));
  if (kit.length) parts.firstChild.title = 'read from ' + ap.kit.folder + '/manifests';
  const used_of = (t) => (p ? S.page_elements(p).filter((e) => e && e.type === t).length : 0);
  const put = (type, name, words, about) => {
    const b = h('button', 'part'), used = used_of(type), say = h('span', 'partw');
    say.append(h('strong', '', name), h('small', '', words + (used ? ' · ' + used + ' on this page' : '')));
    b.append(say);
    b.dataset.k = 'part.' + type;
    b.title = about || name;
    b.disabled = !p;
    if (used) b.classList.add('used');
    b.onclick = () => add_element(type);
    parts.append(b);
  };
  const roles = ROLES.concat([...new Set(kit.map((pt) => pt.role))].filter((r) => !ROLES.some(([x]) => x === r)).map((r) => [r, r || 'Others']));
  for (const [role, title] of roles) {
    const of = kit.filter((pt) => pt.role === role && pt.draws !== 'group');
    if (!of.length) continue;
    parts.append(h('h3', 'parth', title));
    for (const pt of of) put(pt.draws, pt.label, part_words(pt) + (pt.sample && Object.keys(pt.sample).length ? ' · its sample: ' + sample_words(pt.sample) : ''), first_sentence(pt.about));
  }
  // (a section is a page's group, not an element: it has its own + in the structure)
  const section = kit.find((pt) => pt.draws === 'group');
  if (section) parts.append(h('p', 'hint', section.label + ': ' + first_sentence(section.about) + ' It is added with + group on the page\'s line in Structure.'));
  // (the kinds no manifest covers yet: one the kit has a manifest for, as it has a chart's, is listed above)
  const unkitted = S.UNKITTED.filter((t) => !kit.some((pt) => pt.draws === t));
  if (kit.length && unkitted.length) parts.append(h('h3', 'parth', 'No manifest in the kit yet'));
  for (const t of unkitted) put(t, t[0].toUpperCase() + t.slice(1), 'no manifest: Build writes none', 'The kit has no manifest for a ' + t + ' yet.');
}

// an element's component, as the kit's manifest says it: what it is, its looks and their
// choices (a choice picked is kept in the element's `look`; its manifest's default is kept as
// nothing), and its sample, which may be taken whole
function component_props(box, row, e, done) {
  const pt = S.part_drawing(row.app, e.type);
  box.append(h('h2', '', 'Its component'));
  if (!pt) { box.append(h('p', 'hint', 'The kit has no manifest for a ' + e.type + ': it has no looks to pick, and no sample.')); return; }
  const what = first_sentence(pt.about), words = part_words(pt);
  box.append(h('p', 'hint', pt.label + ' (the kit\'s ' + pt.id + '): ' + words + '.' + (what.toLowerCase().replace(/\.$/, '') === words.toLowerCase() ? '' : ' ' + what)));
  const looks = looks_said(row.app, e.type);
  looks_card(box, e, looks, pt.label, done, look_in_file(row.page, e.id));
  if (!looks.length) box.append(h('p', 'hint', 'Its manifest declares no look to pick.'));
  const sample = pt.sample || {};
  if (Object.keys(sample).length) {
    const use = h('button', '', 'Use its sample');
    use.type = 'button'; use.dataset.k = 'prop.sample';
    use.title = 'Its label and its look as the manifest\'s sample has them';
    use.onclick = () => {
      if (sample.label) e.label = String(sample.label);
      const sl = sample.look && typeof sample.look === 'object' ? sample.look : null;
      if (sl) e.look = Object.assign({}, sl); else delete e.look;
      done();
    };
    const r = h('div', 'row');
    r.append(h('span', 'hint', 'Its sample: ' + sample_words(sample)), use);
    box.append(r);
  }
}

// a thing's looks (an element's, a group's): each look its manifest declares, its choices a row of
// buttons (the one picked pressed; its manifest's default kept as nothing, and a look with no
// default has a choice of none). The thing's `look` keeps its keys in the order its file had them,
// a choice that is a whole number as a number (as the files write `rows: 8`)
// (the look a thing's page file says, as read: a look the file says stays said, its default too, so
// a choice changed and put back leaves the file as it was, byte for byte; a look it does not say is
// kept as nothing for its default)
function look_in_file(page, id) {
  if (!page || typeof page.text !== 'string') return null;
  try {
    const v = (S.parse(page.text) || {}).page || {};
    for (const x of (v.elements || []).concat(v.groups || []).concat(...(v.tabs || []).map((t) => t.elements || []))) if (x && x.id === id) return x.look && typeof x.look === 'object' ? x.look : null;
  } catch (e) { /* none read */ }
  return null;
}
function looks_card(box, it, looks, label, done, said) {
  const look = it.look && typeof it.look === 'object' && !Array.isArray(it.look) ? it.look : {};
  const keep = () => {
    const kept = {};
    for (const k of Object.keys(look)) if (look[k] !== undefined && look[k] !== '' && (k !== 'icon' || looks.some((lk) => lk.needs_icon.includes(String(look[lk.id] === undefined ? lk.default : look[lk.id]))))) kept[k] = look[k];
    if (Object.keys(kept).length) it.look = kept; else delete it.look;
    done();
  };
  for (const lk of looks) {
    const now = look[lk.id] === undefined ? lk.default : String(look[lk.id]);
    const seg = h('div', 'seg');
    seg.setAttribute('role', 'group'); seg.setAttribute('aria-label', lk.label);
    for (const o of (lk.default === '' ? [''] : []).concat(lk.options)) {
      const b = h('button', '', o === '' ? 'none' : o);
      b.type = 'button'; b.dataset.k = 'prop.look.' + lk.id + '.' + (o === '' ? 'none' : o);
      b.setAttribute('aria-pressed', o === now ? 'true' : 'false');
      if (o === now) b.className = 'on';
      b.onclick = () => { if (o === lk.default && !(said && said[lk.id] !== undefined)) delete look[lk.id]; else look[lk.id] = /^\d+$/.test(o) ? Number(o) : o; keep(); };
      seg.append(b);
    }
    box.append(field(lk.label.toLowerCase(), seg));
    if (!lk.built) box.append(h('p', 'hint', 'Build does not write the ' + lk.label.toLowerCase() + ' of a ' + label.toLowerCase() + ' yet: the manifest gives its choices no line.'));
    if (lk.needs_icon.includes(now)) {
      const icons = h('select');
      icons.dataset.k = 'prop.look.icon';
      const none = h('option', '', 'choose its icon'); none.value = ''; icons.append(none);
      for (const name of lk.icons) { const o = h('option', '', name.replace(/_/g, ' ')); o.value = name; o.selected = name === look.icon; icons.append(o); }
      icons.onchange = () => { if (icons.value) look.icon = icons.value; else delete look.icon; keep(); };
      box.append(field('icon', icons));
    }
  }
}

// A group's two forms (the design package's README, "A group shown while." and "A group's columns
// read from an output."): Shown while, none or one of the conditions a show takes, of what the
// page's flows take, ask or give (`while: { rows: replay }`, `{ holds: I, is: V }`); and, for a group
// laid as a grid, Columns from, an output a flow of the page gives and one of its columns (`across:
// { reads, column }`). Each is offered only from what the page's flows say; a key added stands where
// the files write a group's keys, so the page's file changes in that one line.
const GROUP_KEYS = ['id', 'label', 'layer', 'in', 'look', 'while', 'across'];
function group_put(g, k, v) {
  const vals = Object.assign({}, g), had = k in g;
  if (v === undefined) delete vals[k]; else vals[k] = v;
  const order = Object.keys(g).filter((x) => x in vals);
  if (!had && v !== undefined) {
    const at = order.findIndex((x) => GROUP_KEYS.includes(x) && GROUP_KEYS.indexOf(x) > GROUP_KEYS.indexOf(k));
    order.splice(at < 0 ? order.length : at, 0, k);
  }
  for (const x of Object.keys(g)) delete g[x];
  for (const x of order) g[x] = vals[x];
}
function choose(k, options, value, change, name) {
  const s_ = h('select');
  s_.dataset.k = k; s_.setAttribute('aria-label', name);
  const opts = options.concat(value && !options.some(([v]) => v === value) ? [[value, value]] : []);
  for (const [v, words] of opts) { const op = h('option', '', words); op.value = v; op.selected = v === value; s_.append(op); }
  s_.onchange = () => change(s_.value);
  return s_;
}
const WHILE_OF = ['picked', 'unpicked', 'rows', 'no-rows', 'holds'];
function group_forms(box, g, row, done) {
  const offers = LoryFlow.page_offers && LoryFlow.page_offers(row.app.id, row.page.id);
  if (!offers) return;
  const named = (id) => { const e = S.page_elements(row.page).find((x) => x && x.id === id); return e && e.label ? e.label + '  (' + id + ')' : id; };
  const w = g.while && typeof g.while === 'object' && !Array.isArray(g.while) ? g.while : null;
  const how = w ? WHILE_OF.find((k) => w[k] !== undefined) || '' : '', of = how ? String(w[how]) : '';
  const firsts = { picked: offers.rowed[0], unpicked: offers.rowed[0], rows: (offers.outs[0] || {}).id, 'no-rows': (offers.outs[0] || {}).id, holds: offers.ins[0] };
  const hows = [['', 'Always']].concat(offers.rowed.length ? [['picked', 'While a row is picked'], ['unpicked', 'While no row is picked']] : []).concat(offers.outs.length ? [['rows', 'While an output has rows'], ['no-rows', 'While an output has none']] : []).concat(offers.ins.length ? [['holds', 'While an input holds a value']] : []);
  if (how && !hows.some(([v]) => v === how)) hows.push([how, how]);
  box.append(h('h3', '', 'Shown while'));
  box.append(field('shown', choose('prop.group.while', hows, how, (v) => { group_put(g, 'while', v ? { [v]: firsts[v] || '' } : undefined); done(); }, 'When the group is drawn')));
  if (how) {
    const what = how === 'holds' ? offers.ins.map((x) => [x, named(x)]) : how === 'rows' || how === 'no-rows' ? offers.outs.map((x) => [x.id, x.id + '  (' + x.by + ')']) : offers.rowed.map((x) => [x, named(x)]);
    const put = (k, v) => { const x = Object.assign({}, w); if (v === '' && k === 'is') delete x.is; else x[k] = v; group_put(g, 'while', x); done(); };
    box.append(field(how === 'holds' ? 'input' : how === 'rows' || how === 'no-rows' ? 'output' : 'table', choose('prop.group.while.of', what, of, (v) => put(how, v), 'What the group is shown while')));
    if (how === 'holds') { const is = text_input(w.is === undefined ? '' : String(w.is), (v) => put('is', v)); is.dataset.k = 'prop.group.while.is'; is.setAttribute('aria-label', 'The value it holds'); box.append(field('holds', is)); }
    box.append(h('p', 'hint', how === 'holds' ? 'drawn while the input holds that value' : how === 'rows' ? 'drawn while the output has a row: not as the page opens, where an action gives it' : how === 'no-rows' ? 'drawn while the output has no row' : how === 'picked' ? 'drawn while a row of the table is picked' : 'drawn while no row of the table is picked'));
  } else box.append(h('p', 'hint', 'drawn always'));
  const grid = !!(g.look && g.look.lays === 'grid'), a = g.across && typeof g.across === 'object' && !Array.isArray(g.across) ? g.across : null;
  if (!grid && !a) return;
  const outs = offers.given.filter((x) => x.columns.length), cols = ((outs.find((x) => x.id === (a || {}).reads) || {}).columns) || [];
  box.append(h('h3', '', 'Columns from'));
  box.append(field('columns from', choose('prop.group.across', [['', 'its look\'s columns']].concat(outs.map((x) => [x.id, x.id + '  (' + x.by + ')'])), a ? String(a.reads || '') : '', (v) => {
    const c = ((outs.find((x) => x.id === v) || {}).columns) || [];
    group_put(g, 'across', v ? { reads: v, column: c.includes('across') ? 'across' : c[0] || '' } : undefined); done();
  }, 'The output its columns are read from')));
  if (a) {
    box.append(field('column', choose('prop.group.across.column', cols.map((c) => [c, c]), String(a.column || ''), (v) => { group_put(g, 'across', { reads: a.reads, column: v }); done(); }, 'The column of its first row')));
    box.append(h('p', 'hint', 'a whole number in the first row of ' + a.reads + ': the grid\'s columns, its look\'s where it holds none'));
  }
  if (!grid) { const p = h('p', 'fv-said bad', 'it takes its columns from ' + (a.reads || '') + ', and is not laid as a grid'); p.setAttribute('role', 'status'); box.append(p); }
}

// ---- drawing: the flows in the old form (a journey of steps), read and shortened here ----

const ACT_WORD = { press: 'Press', pick: 'Pick', enter: 'Type into', shows: 'See', changes: 'See change', do: 'Do' };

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
        st.flow = st.flow === key_of(r) ? '' : key_of(r);
        st.step = -1;
        if (st.flow && r.it.from) show(S.find(st.ix, r.app, r.it.from));
        draw();
      };
      fl.append(li);
    }
  }
  if (LoryFlow.owns_chain()) return; // (a flow in the new form draws its own steps)
  const chain = $('chain'), bar = $('chainbar'), row = flow_row();
  chain.textContent = ''; bar.textContent = '';
  if (!row) { chain.append(h('p', 'hint', 'Choose a flow to see its steps.')); return; }
  const w = row.it, own = w.steps || (w.steps = []), steps = plan(row), done = () => touched(row.app, row.flow.file);
  bar.append(h('strong', '', row.label), h('span', 'hint', 'a flow in the old form: its steps are read here, and a step is taken out with ×'));
  chain.append(h('span', 'start', 'Start'));
  steps.forEach((s, i) => {
    const box = h('div', 'step' + (s.row ? '' : ' lost') + (s.act === 'shows' || s.act === 'changes' ? ' check' : ''));
    const words = h('span');
    words.append(h('small', '', (i + 1) + ' · ' + (ACT_WORD[s.act] || s.act)), h('strong', '', s.row ? s.row.label : s.ref + '?'));
    box.append(words);
    if (s.top) { const x = h('b', '', '×'), n = s.own; x.title = 'Take this step out'; x.onclick = (ev) => { ev.stopPropagation(); own.splice(n, 1); done(); }; box.append(x); }
    box.onclick = () => { if (s.row) { show(s.row); if (s.row.kind === 'element') st.sel = key_of(s.row); draw(); } };
    chain.append(h('i', 'arrow', '→'), box);
  });
}

// ---- drawing: the details ----

function field(label, input) {
  const f = h('div', 'field');
  // (a key of its own, so words typed into it are kept through a drawing: keep_typed)
  if (input && /^(INPUT|SELECT|TEXTAREA)$/.test(input.tagName) && !input.dataset.k) input.dataset.k = 'props.' + slug(String(label));
  f.append(h('span', '', label), input);
  return f;
}

function text_input(value, change) {
  const i = h('input');
  i.type = 'text'; i.value = value || ''; i.spellcheck = false;
  i.onchange = () => change(i.value.trim());
  return i;
}

// How a reader reaches a page (app.yaml): by its own address, by a link in an element of another
// page (`from: ELEMENT`), or by rows of a table of another page picked and a button then pressed
// (`reach: { pick: TABLE, rows: [1, 2], press: BUTTON }`, no press where the row's own link opens
// it). A page whose route varies (`/runs/:run`) names one; conform.py reaches it so.
function reached_input(a, p, done) {
  const wrap = h('div', 'reached');
  const others = a.pages.filter((q) => q !== p).flatMap((q) => S.page_elements(q).filter((e) => e && e.id).map((e) => ({ e, q })));
  const how = p.meta.reach !== undefined ? 'reach' : p.meta.from ? 'from' : '';
  const sel = (k, options, value, change, name) => {
    const s_ = h('select');
    s_.dataset.k = k; s_.setAttribute('aria-label', name);
    const opts = options.concat(value && !options.some(([v]) => v === value) ? [[value, value + ' (not an element of another page)']] : []);
    for (const [v, words] of opts) { const op = h('option', '', words); op.value = v; op.selected = v === value; s_.append(op); }
    s_.onchange = () => change(s_.value);
    return s_;
  };
  const varies = /\/:/.test(p.meta.route || '');
  wrap.append(field('reached', sel('props.reached', [['', 'By its own address'], ['from', 'By a link in an element of another page'], ['reach', 'By rows picked and a button pressed']], how, (v) => {
    if (v === 'from') { delete p.meta.reach; p.meta.from = p.meta.from || ((others.find((x) => x.e.type !== 'table') || others[0] || { e: { id: '' } }).e.id); }
    else if (v === 'reach') { delete p.meta.from; const t = others.find((x) => x.e.type === 'table'); p.meta.reach = { pick: t ? t.e.id : '', rows: [1] }; }
    else { delete p.meta.from; delete p.meta.reach; }
    done();
  }, 'How a reader reaches the page')));
  const named = (x) => [x.e.id, (x.e.label || x.e.id) + ' (' + x.e.id + ', ' + (x.q.meta.label || x.q.id) + ')'];
  if (how === 'from') {
    wrap.append(field('from', sel('props.from', others.map(named), p.meta.from || '', (v) => { p.meta.from = v; done(); }, 'The element whose link goes to the page')));
    wrap.append(h('p', 'hint', 'its first link to this page is followed'));
  } else if (how === 'reach') {
    const r = p.meta.reach && typeof p.meta.reach === 'object' ? p.meta.reach : (p.meta.reach = {});
    // (the reach's keys in the file's order: pick, rows, press)
    const put = (k, v) => {
      const next = { pick: r.pick, rows: r.rows, press: r.press, [k]: v };
      for (const x of Object.keys(r)) delete r[x];
      for (const x of ['pick', 'rows', 'press']) if (next[x] !== undefined && next[x] !== '') r[x] = next[x];
      done();
    };
    wrap.append(field('pick', sel('props.reach.pick', others.filter((x) => x.e.type === 'table').map(named), r.pick || '', (v) => put('pick', v), 'The table whose rows a reader picks')));
    const rows = text_input(Array.isArray(r.rows) ? r.rows.join(', ') : r.rows === undefined ? '' : String(r.rows), (v) => {
      const ns = v.split(',').map((x) => x.trim()).filter(Boolean);
      put('rows', ns.every((x) => /^\d+$/.test(x)) ? ns.map(Number) : ns);
    });
    rows.dataset.k = 'props.reach.rows'; rows.setAttribute('aria-label', 'The rows picked, 1 the first');
    wrap.append(field('rows', rows), h('p', 'hint', 'the rows picked, 1 the first: 1, 2'));
    wrap.append(field('press', sel('props.reach.press', [['', 'none: the row\'s own link opens it']].concat(others.filter((x) => x.e.type === 'button').map(named)), r.press || '', (v) => put('press', v), 'The button then pressed')));
  } else if (varies) wrap.append(h('p', 'hint', 'its route has a part that varies: name how a reader reaches it'));
  return wrap;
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

// An element's or an output's id changed (`giver` the flow that gives the output), followed to every
// place that names it: the flows, the pages, app.yaml and the values the tests enter, and the flows
// in the old form of every app (bare in its own app, `app.id` in another). Each file it changes is
// marked to be saved. (A flow kept by hand is left as it is, and the reader says what it names.)
function follow(app, kind, was, now, giver) {
  const A = (LoryFlow.state.apps || {})[app.id], flows = A ? A.flows.filter((fl) => !fl.kept) : [];
  const mark = (file) => st.dirty.add(app.id + '::' + file);
  if (kind === 'output') {
    const gives = (o) => (o.gives || []).concat(o.asks || []).some((x) => x && x.id === was), takes = (o, from) => (o.takes || []).some((t) => t && t.output === was && (!from || t.flow === from));
    const by = flows.find((fl) => fl.o.id === giver);
    // (the flow that gives it, those that take it from there, and those of its page, where no other
    // output of that name is meant)
    const named = flows.filter((fl) => fl === by || takes(fl.o, giver) || (by && fl.o.page === by.o.page && !gives(fl.o) && !takes(fl.o)));
    const others = flows.filter((fl) => !named.includes(fl) && (gives(fl.o) || takes(fl.o)));
    for (const p of app.pages) if (named.some((fl) => fl.o.page === p.id) && !others.some((fl) => fl.o.page === p.id) && S.page_renamed(p.body, 'output', was, now)) mark(p.file);
    for (const fl of named) if (S.output_renamed(fl.o, was, now, giver)) mark(fl.file);
    return;
  }
  // (with it what a dialog or a drawer of it holds, numbered after it)
  for (const [w, n] of [[was, now]].concat(flows.flatMap((fl) => S.numbered(fl.o, was, now)))) {
    for (const fl of flows) if (S.element_renamed(fl.o, w, n)) mark(fl.file);
    for (const p of app.pages) {
      if (S.page_renamed(p.body, 'element', w, n)) mark(p.file);
      if (S.entry_renamed(p.meta, w, n)) mark('app.yaml');
    }
    if (S.page_renamed({ elements: S.shell_elements(app) }, 'element', w, n)) mark('app.yaml');
    if (A && Object.prototype.hasOwnProperty.call(A.inputs || {}, w)) {
      A.inputs = Object.fromEntries(Object.entries(A.inputs).map(([k, v]) => [k === w ? n : k, v]));
      mark('samples/inputs.yaml');
    }
    for (const a of st.model.apps) for (const f of a.flows) {
      let hit = false;
      for (const s of f.value.workflow.steps || []) { const k = S.act_of(s), v = k && s[k]; if ((a === app && v === w) || v === app.id + '.' + w) { s[k] = v === w ? n : app.id + '.' + n; hit = true; } }
      if (hit) st.dirty.add(a.id + '::' + f.file);
    }
  }
}

// An element's or a group's id changed in Details. False where it stays: what is typed is no id, or
// another thing's, which the card then says.
function renamed(row, now) {
  const was = row.id, at = row.app.id + '.' + was;
  st.id_said = null;
  if (!now || now === was) return false;
  const why = !/^[A-Za-z][A-Za-z0-9_-]*$/.test(now) ? 'an id is a letter, then letters, digits, - or _' : st.ix.by.has(row.app.id + '.' + now) ? now + ' is used already in this app' : '';
  if (why) { st.id_said = { at, words: 'Its id stays ' + was + ': ' + why + '.' }; return false; }
  if (row.kind === 'element') follow(row.app, 'element', was, now);
  return true;
}
// (what is wrong with the id just typed for the thing picked, in its card)
function id_said(box) {
  if (!st.id_said || st.id_said.at !== st.sel) return;
  const p = h('p', 'fv-said bad', st.id_said.words);
  p.dataset.k = 'prop.id.said'; p.setAttribute('role', 'status');
  box.append(p);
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
    box.append(field('id', text_input(g.id, (v) => { if (renamed(row, v)) { const was = g.id; g.id = v; for (const x of held) x.group = v; for (const x of S.page_groups(row.page)) if (x && x.in === was) x.in = v; st.sel = row.app.id + '.' + v; } done(); })));
    box.append(field('label', text_input(g.label, (v) => { g.label = v; done(); })));
    box.append(h('p', 'hint', 'The heading ' + held.length + ' element' + (held.length === 1 ? '' : 's') + ' of ' + row.page.meta.label + ' stand under. The app draws the group as one card with this id, so a fault is found by it.'));
    // (drawn over the page as a layer: a dialog in the middle or a drawer at the right, open while any
    // of its parts is shown; or drawn inside another group of the page: in a layer, as Feedback in
    // the Trace's drawer, or in a card of the page, as a card of its own after what that one holds)
    const layer = h('select');
    for (const [v, w] of [['', 'in the page'], ['dialog', 'over the page, a dialog'], ['drawer', 'over the page, a drawer at the right']].concat(g.layer && !['dialog', 'drawer'].includes(g.layer) ? [[g.layer, g.layer]] : [])) { const o = h('option', '', w); o.value = v; o.selected = v === (g.layer || ''); layer.append(o); }
    layer.dataset.k = 'prop.group.layer';
    layer.onchange = () => { if (layer.value) { g.layer = layer.value; delete g.in; } else delete g.layer; done(); };
    box.append(field('drawn', layer));
    // (the groups it may be drawn inside: none that is in it, near or far, nor one that would stand
    // it, or a group in it, more than three deep; the one it names now kept as a choice whatever it is)
    const may = nest_choices(row.page, g), others = S.page_groups(row.page).filter((x) => x && x.id && x.id !== g.id);
    if (!g.layer && (others.length || g.in)) {
      const inside = h('select'), none = h('option', '', 'none: in the page\'s body');
      none.value = ''; inside.append(none);
      for (const x of may) { const o = h('option', '', (x.label || x.id) + (x.layer ? ', a ' + x.layer : '') + '  (' + x.id + ')'); o.value = x.id; o.selected = x.id === g.in; inside.append(o); }
      if (g.in && !may.some((x) => x.id === g.in)) { const o = h('option', '', g.in + ' (as it says now)'); o.value = g.in; o.selected = true; inside.append(o); }
      inside.dataset.k = 'prop.group.in';
      inside.onchange = () => { if (inside.value) g.in = inside.value; else delete g.in; done(); };
      box.append(field('inside', inside));
      // (the groups not offered, and why: each would make a circle or stand a group four deep)
      const held_back = others.filter((x) => !may.includes(x));
      if (held_back.length) { const why = h('p', 'hint', 'Not offered: ' + held_back.map((x) => x.label || x.id).join(', ') + ' (' + (held_back.some((x) => nest_chain(row.page, x.id).includes(g.id)) ? 'drawn in it, a circle; ' : '') + 'groups stand ' + NEST_MOST + ' deep at most).'); why.dataset.k = 'prop.group.in.said'; box.append(why); }
    }
    // (its look: the looks the kit's section declares, a grid of columns, its buttons at its end)
    const glooks = looks_said(row.app, 'group');
    if (glooks.length) { box.append(h('h3', '', 'Its look')); looks_card(box, g, glooks, (S.part_drawing(row.app, 'group') || { label: 'section' }).label, done, look_in_file(row.page, g.id)); }
    // (when it is drawn at all, and a grid's columns read from an output: a layer says neither)
    if (!g.layer) group_forms(box, g, row, done);
    // (the group taken off the page: once nothing stands under it and no group is drawn in it)
    const within = S.page_groups(row.page).filter((x) => x && x.in === g.id);
    const gdrop = h('button', '', 'Remove the group');
    gdrop.dataset.k = 'prop.group.remove'; gdrop.title = 'Take the group off the page';
    gdrop.disabled = held.length > 0 || within.length > 0;
    gdrop.onclick = () => { const gs = row.page.body.groups; gs.splice(gs.indexOf(g), 1); st.sel = ''; done(); };
    const gline = h('div', 'row'); gline.append(gdrop); box.append(gline);
    if (gdrop.disabled) { const why = h('p', 'hint', held.length ? 'Removed once nothing stands under it: move or remove its ' + held.length + ' element' + (held.length === 1 ? '' : 's') + ' first.' : 'Removed once no group is drawn in it: ' + within.map((x) => x.label || x.id).join(', ') + ' ' + (within.length === 1 ? 'is' : 'are') + '.'); why.dataset.k = 'prop.group.remove.said'; box.append(why); }
    const up = g.in && S.group_of(row.page, g.in);
    box.append(h('p', 'hint', g.layer ? 'Drawn over the page, open while any of its parts is shown: each of them shown while something holds (an output an action gives, a row picked), shut by an action that empties it.' : up && up.layer ? 'Drawn in the layer ' + g.in + ', with what it holds.' : g.in ? 'Drawn inside ' + ((up && up.label) || g.in) + '\'s card, a card of its own after what that one holds; hidden with it.' : 'Drawn in the page\'s body, where it stands.'));
    // (what the checker says of the group, at its controls)
    id_said(box);
    const mine = new RegExp('(^|[^A-Za-z0-9_-])' + g.id.replace(/[^A-Za-z0-9_]/g, '\\$&') + '($|[^A-Za-z0-9_-])');
    for (const x of LoryFlow.problems().filter((y) => y.app === row.app.id && mine.test(y.says))) { const p = h('p', 'fv-said bad', x.says); p.dataset.k = 'prop.group.fault'; p.setAttribute('role', 'status'); box.append(p); }
  }
  if (e) {
    const home = home_of(row), done = () => touched(row.app, home.file);
    box.append(h('h2', '', row.frame ? 'Element of ' + row.app.name + '\'s frame' : 'Element'));
    box.append(field('id', text_input(e.id, (v) => { if (renamed(row, v)) { e.id = v; st.sel = row.app.id + '.' + v; } done(); })));
    box.append(field('label', text_input(e.label, (v) => { e.label = v; done(); })));
    // (its kind: one of the kit's components, by the label its manifest gives it)
    const type = h('select'), kinds = S.types_of(row.app);
    if (!kinds.includes(e.type)) kinds.unshift(e.type);
    for (const k of kinds) { const pt = S.part_drawing(row.app, k), o = h('option', '', pt ? pt.label + '  (' + k + ')' : k); o.value = k; o.selected = k === e.type; type.append(o); }
    type.onchange = () => { e.type = type.value; delete e.look; done(); };
    type.dataset.k = 'prop.type';
    box.append(field('type', type));
    if (!row.frame) {
      const gs = h('select'), none = h('option', '', 'no group');
      none.value = ''; gs.append(none);
      for (const g of S.page_groups(row.page)) { const o = h('option', '', g.label + '  (' + g.id + ')'); o.value = g.id; o.selected = g.id === e.group; gs.append(o); }
      // (a button may stand in a toolbar of the page instead)
      if (e.type === 'button') for (const t of S.page_elements(row.page)) if (t && t.type === 'toolbar') { const o = h('option', '', 'in the toolbar ' + (t.label || t.id) + '  (' + t.id + ')'); o.value = t.id; o.selected = t.id === e.group; gs.append(o); }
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
    id_said(box);
    box.append(flags, h('p', 'hint', 'On which surfaces it is:'), surfaces_input(e, done));
    component_props(box, row, e, done);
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
    // (taken off once nothing is on it, as a group is: what is on it would go with it unseen)
    const on = (t.elements || []).length;
    gone.dataset.k = 'prop.tab.remove'; gone.title = 'Take the tab off the page'; gone.disabled = on > 0;
    const r = h('div', 'row');
    r.append(gone);
    box.append(r);
    if (on) { const why = h('p', 'hint', 'Removed once nothing is on it: move or remove its ' + on + ' element' + (on === 1 ? '' : 's') + ' first.'); why.dataset.k = 'prop.tab.remove.said'; box.append(why); }
  }
  if (p) {
    const done = () => touched(a, 'app.yaml');
    box.append(h('h2', '', 'Page'), field('id', h('code', '', p.id)), field('label', text_input(p.meta.label, (v) => { if (v) p.meta.label = v; done(); })), field('route', text_input(p.meta.route, (v) => { p.meta.route = v; done(); })), h('p', 'hint', 'On which surfaces it is:'), surfaces_input(p.meta, done));
    box.append(reached_input(a, p, done));
    { const tb = h('button', '', 'Add a tab'); tb.dataset.k = 'prop.page.addtab'; tb.title = 'A tab of ' + p.meta.label + ': its name is asked for in Structure'; tb.onclick = () => { st.asking = 'tab:' + p.id; draw(); }; const l = h('div', 'row'); l.append(tb); box.append(l); }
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
    // (the page taken out of the app, asked about first: not the app's only page, and not while a
    // flow is on it. Its entry leaves app.yaml and, at Save, its file is taken away; what Build
    // wrote for it is left, unused, and the code a person wrote for it is never touched)
    const drop_key = 'drop-page:' + a.id + '.' + p.id;
    const on_it = (((LoryFlow.state.apps || {})[a.id] || {}).flows || []).filter((f) => f && f.o && f.o.page === p.id);
    if (st.asking !== drop_key) {
      const drop = h('button', '', 'Remove the page…');
      drop.dataset.k = 'prop.page.remove'; drop.title = 'Take the page out of the app';
      drop.onclick = () => { st.asking = drop_key; draw(); };
      const line = h('div', 'row'); line.append(drop); box.append(line);
    } else {
      const n = S.page_elements(p).length, keep = h('button', '', 'Keep it');
      keep.dataset.k = 'prop.page.remove.no';
      keep.onclick = () => { st.asking = ''; draw(); };
      const said = h('p', 'hint'), line = h('div', 'row');
      said.dataset.k = 'prop.page.remove.said'; said.setAttribute('role', 'status');
      if (a.pages.length <= 1) said.textContent = 'Not removed: ' + p.meta.label + ' is the only page of ' + a.name + ', and an app keeps one. Add another page first.';
      else if (on_it.length) said.textContent = 'Not removed: ' + on_it.length + ' flow' + (on_it.length === 1 ? ' is' : 's are') + ' on it (' + on_it.map((f) => { const w = String(f.o.id).replace(/-/g, ' '); return w.charAt(0).toUpperCase() + w.slice(1); }).join(', ') + '). Remove ' + (on_it.length === 1 ? 'it' : 'them') + ' first, or put ' + (on_it.length === 1 ? 'it' : 'them') + ' on another page.';
      else {
        said.textContent = p.meta.label + ' goes' + (n ? ', with its ' + n + ' element' + (n === 1 ? '' : 's') : '') + '. Save takes its file, ' + p.file + ', away; until then nothing is lost.';
        const yes = h('button', '', 'Remove it');
        yes.dataset.k = 'prop.page.remove.yes';
        yes.onclick = () => {
          a.pages.splice(a.pages.indexOf(p), 1);
          a.raw.application.pages = a.pages.map((x) => x.meta);
          st.gone.add(a.id + '::' + p.file); st.dirty.add(a.id + '::' + p.file);
          st.asking = ''; st.sel = '';
          const next = a.pages[Math.min(at, a.pages.length - 1)];
          if (next) open_page(a.id, next.id);
          touched(a, 'app.yaml');
        };
        line.append(yes);
      }
      line.append(keep);
      box.append(said, line);
    }
  }
  if (a) {
    box.append(h('h2', '', 'Application'));
    const raw = a.raw.application || {}, alone = a.type !== 'shell' && !raw.host;
    const card = h('div', 'about' + (a.type === 'shell' ? '' : ' guest'));
    card.append(h('strong', '', a.name), h('span', 'chip', a.type === 'shell' ? 'the shell' : alone ? 'stands alone' : 'an app shown inside ' + (hst ? hst.name : '?')));
    const says = h('ul');
    if (a.type === 'shell') says.append(h('li', '', 'Owns the frame: the top bar, the navigation, the theme, the sign-in'), h('li', '', 'Owns its ' + a.pages.length + ' pages'), h('li', '', 'Shows ' + (st.model.apps.filter((x) => x !== a && host_said(x) === a).map((x) => x.name).join(', ') || 'no app') + ' inside the frame'));
    else if (alone) says.append(h('li', '', 'Owns its frame and navigation, and its ' + a.pages.length + ' page' + (a.pages.length === 1 ? '' : 's')), h('li', '', raw.services === 'myna' ? 'Uses Myna\'s services: sign-in, the workspace and its tables' : 'Uses none of Myna\'s services'));
    else says.append(h('li', '', 'Owns its ' + a.pages.length + ' pages, and nothing of the frame'), h('li', '', 'Its pages are the group “' + ((raw.navigation || {}).group || a.name) + '” of the navigation'), h('li', '', 'Takes from its host: ' + (((raw.host || {}).inherit || []).join(', ') || 'nothing named')));
    says.append(h('li', '', 'Made for ' + devices_of(a).map((s) => NAMES[s]).join(', ')));
    card.append(says);
    box.append(card);
  }
}

// ---- the words in hand, kept through a drawing ----

// (a field is committed when it is left, on `change`; the page drawn again while words are being
// typed into one would build its field afresh from the model and the words would be lost. The
// field in hand is found again by its `data-k`: it gets the words and the caret back, and its
// `change` is sent once when it is left, where the browser sends none of its own)
// (words in hand: typed into the field since it was last committed, which its own `input` says;
// a field that only holds what it was drawn with has none, however stale that is)
document.addEventListener('input', (ev) => { if (ev.target && ev.target.dataset) ev.target._in_hand = true; }, true);
document.addEventListener('change', (ev) => { if (ev.target) ev.target._in_hand = false; }, true);
// (a select in hand, drawn afresh, loses what is typed toward a choice: the browser reads the keys
// of the last second as one choice's words, and a new select starts its words again. The words
// are kept on the select; the new one of the same `data-k` goes on reading them as the browser
// would: the first choice from the one shown whose words begin so)
document.addEventListener('keydown', (ev) => {
  const s = ev.target;
  if (!s || s.tagName !== 'SELECT' || ev.key.length !== 1 || ev.ctrlKey || ev.metaKey || ev.altKey) return;
  const now = Date.now(), going = !!s._ahead && now - s._ahead.at < 1000;
  s._ahead = { words: (going ? s._ahead.words : '') + ev.key, at: now, carried: going && s._ahead.carried };
  if (!s._ahead.carried) return;
  ev.preventDefault();
  const want = s._ahead.words.toLowerCase(), n = s.options.length, from = Math.max(0, s.selectedIndex);
  for (let i = 0; i < n; i++) {
    const j = (from + i) % n;
    if (s.options[j].textContent.trim().toLowerCase().startsWith(want)) {
      if (j !== s.selectedIndex) { s.selectedIndex = j; s.dispatchEvent(new Event('input', { bubbles: true })); s.dispatchEvent(new Event('change', { bubbles: true })); }
      break;
    }
  }
}, true);
function keep_typed(drawing) {
  const at = document.activeElement, k = at && at.dataset && at.dataset.k;
  const choosing = !!k && at.tagName === 'SELECT';
  const text = !!k && (at.tagName === 'TEXTAREA' || (at.tagName === 'INPUT' && ['text', 'number', 'search', ''].includes(at.type)));
  const typing = text && !!at._in_hand;
  const words = typing ? at.value : '';
  const pressed = at && at !== document.body && !text && !choosing ? found_again(at) : null, in_tree = !!at && !!$('tree') && $('tree').contains(at);
  let from = null, to = null;
  if (text) try { from = at.selectionStart; to = at.selectionEnd; } catch (e) { /* a number field has no caret */ }
  // (the browser sends a `change` from a field in hand it sees taken away: held back here, so
  // the words are committed once, by the new field, when it is left)
  const held = (ev) => { if (ev.target === at) ev.stopImmediatePropagation(); };
  if (typing) document.addEventListener('change', held, true);
  try { return drawing(); } finally {
    if (typing) document.removeEventListener('change', held, true);
    if (typing && !at.isConnected) {
      const now = [...document.querySelectorAll('[data-k="' + CSS.escape(k) + '"]')].find((x) => x.offsetParent !== null);
      if (now && now.tagName === at.tagName && now.type === at.type) {
        const drawn = now.value;
        if (document.activeElement !== now) now.focus();
        if (words !== drawn) {
          now.value = words;
          now._in_hand = true;
          sent_on_leaving(now, drawn);
        }
        if (from !== null) try { now.setSelectionRange(from, to); } catch (e) { /* no caret */ }
      }
    }
    // (a field pressed and not yet typed into, drawn afresh: the focus goes to the new one, so
    // what is typed next lands there and not on the page)
    if (text && !typing && !at.isConnected && (document.activeElement === document.body || !document.activeElement)) {
      const now = [...document.querySelectorAll('[data-k="' + CSS.escape(k) + '"]')].find((x) => x.offsetParent !== null);
      if (now && now.tagName === at.tagName && now.type === at.type) {
        now.focus();
        if (from !== null && now.value === at.value) try { now.setSelectionRange(from, to); } catch (e) { /* no caret */ }
      }
    }
    // (a select pressed or being chosen from, drawn afresh: the focus goes to the new one, with the
    // words typed toward its choice; a list the drawing shut stays shut, the browser opens one
    // only from a press)
    if (choosing && !at.isConnected && (document.activeElement === document.body || !document.activeElement)) {
      const now = [...document.querySelectorAll('select[data-k="' + CSS.escape(k) + '"]')].find((x) => x.offsetParent !== null);
      if (now) {
        now.focus();
        if (at._ahead && Date.now() - at._ahead.at < 1000) now._ahead = Object.assign({}, at._ahead, { carried: true });
        if (at._typed) now._typed = at._typed;
      }
    }
    // (a button, a tick or a link in hand, drawn afresh: the focus goes to the new one, so a
    // keyboard goes on from there and not from the top of the page; one shut now, as Earlier at the
    // first place, to the control beside it)
    const on_nothing = () => !document.activeElement || document.activeElement === document.body;
    if (pressed && !at.isConnected && on_nothing()) {
      const now = pressed(), to_ = now && now.disabled ? now.parentElement.querySelector('button:not([disabled])') : now;
      if (to_) to_.focus({ preventScroll: true });
    }
    // (a name asked for in Structure and given, or let go: back to the structure's line in hand)
    if (in_tree && on_nothing()) { const li = document.querySelector('#tree > li[tabindex="0"]'); if (li) li.focus({ preventScroll: true }); }
  }
}
// (how a control is found once the page is drawn again: by its key, else by what it says, at its
// place among those alike)
function found_again(at) {
  const k = at.dataset && at.dataset.k, says = (e) => (e.getAttribute('aria-label') || '') + '|' + e.textContent, words = says(at);
  const alike = () => [...document.querySelectorAll(k ? '[data-k="' + CSS.escape(k) + '"]' : at.tagName.toLowerCase() + ':not([data-k])')].filter((x) => x.offsetParent !== null && (k || says(x) === words));
  const n = alike().indexOf(at);
  return () => { const all = alike(); return all[Math.max(0, n)] || all[0]; };
}
window.keep_typed = keep_typed;

// (the field given words it did not have when it was drawn: its `change` sent when it is left,
// unless the browser sent one, as it does where more was typed into it)
function sent_on_leaving(field, drawn) {
  let sent = false;
  field.addEventListener('change', () => { sent = true; }, { once: true });
  field.addEventListener('blur', () => { if (!sent && field.isConnected && field.value !== drawn) field.dispatchEvent(new Event('change', { bubbles: true })); }, { once: true });
}

function draw() { return keep_typed(drawn_now); }

function drawn_now() {
  draw_project();
  if (!st.model) return;
  const a = app_now(), p = page_now(), t = tab_now();
  $('crumb').textContent = [a && a.name, p && p.meta.label, t && t.label].filter(Boolean).join('  /  ');
  const tree_had = tree_focus();
  const bad = draw_tree();
  tree_keys(tree_had);
  draw_flows();
  draw_details();
  const flow = flow_row();
  $('file').textContent = flow ? '# ' + flow.app.folder + '/' + flow.flow.file + '\n' + S.emit(flow.flow.value) : p && p.body ? '# ' + a.folder + '/' + p.file + '\n' + text_of(a, p.file) : a ? '# ' + a.folder + '/app.yaml\n' + text_of(a, 'app.yaml') : '';
  $('save').disabled = !st.dirty.size;
  $('status').textContent = (st.dirty.size ? st.dirty.size + ' file' + (st.dirty.size > 1 ? 's' : '') + ' changed, not saved · ' : 'saved · ') + (bad ? bad + ' problem' + (bad > 1 ? 's' : '') : 'no problems');
  LoryFlow.draw(); // (the flows of a definition in the new form, the graph, the panel; it hides the page's view while it has the middle)
  if (!$('stage').hidden) draw_page_view();
  LoryData.draw(); // (the Data page, in place of the panes while it is open)
}

for (const tabs of [$('left-tabs'), $('right-tabs')]) for (const b of tabs.children) b.onclick = () => {
  for (const x of tabs.children) { x.classList.toggle('on', x === b); $(x.dataset.show).hidden = x !== b; }
};

// ---- the separators: a pane given more room or less, and kept so for the next visit ----

const LIMITS = { left: [170, 520], right: [200, 620], strip: [90, 620] };
let sizes = {};
try { sizes = JSON.parse(localStorage.getItem('lory-design-sizes') || '{}') || {}; } catch (e) { sizes = {}; }
function sized(pane, size) {
  const el = $(pane), tall = pane === 'strip', [least, most] = LIMITS[pane];
  const room = tall ? $('mid').clientHeight - 160 : document.body.clientWidth - 420;
  const to = Math.round(Math.max(least, Math.min(most, Math.max(least, room), size)));
  el.style[tall ? 'height' : 'width'] = to + 'px';
  return to;
}
for (const pane of Object.keys(LIMITS)) if (sizes[pane]) sized(pane, sizes[pane]);
for (const bar of document.querySelectorAll('.split')) {
  const pane = bar.dataset.pane, way = Number(bar.dataset.way), tall = pane === 'strip';
  bar.onpointerdown = (ev) => {
    ev.preventDefault();
    bar.setPointerCapture(ev.pointerId);
    bar.classList.add('held');
    const from = tall ? ev.clientY : ev.clientX, was = tall ? $(pane).offsetHeight : $(pane).offsetWidth;
    bar.onpointermove = (e2) => { sizes[pane] = sized(pane, was + way * ((tall ? e2.clientY : e2.clientX) - from)); };
    bar.onpointerup = () => {
      bar.onpointermove = bar.onpointerup = null;
      bar.classList.remove('held');
      try { localStorage.setItem('lory-design-sizes', JSON.stringify(sizes)); } catch (e) { /* kept for this visit only */ }
      draw();
    };
  };
  // (a double press puts the pane back to its own size)
  bar.ondblclick = () => { delete sizes[pane]; $(pane).style.width = $(pane).style.height = ''; try { localStorage.setItem('lory-design-sizes', JSON.stringify(sizes)); } catch (e) { /* kept for this visit only */ } draw(); };
}

$('projects').onclick = () => { if (st.project) { if (st.model && st.model.apps.length) { st.project = null; draw(); } } else open_project(); };
$('data').onclick = () => LoryData.open();
$('save').onclick = () => save().catch((e) => { $('status').textContent = 'not saved: ' + e.message; });
window.addEventListener('beforeunload', (ev) => { if (st.dirty.size) ev.preventDefault(); });
load().catch((e) => { $('status').textContent = 'the design is not read: ' + e.message; });
