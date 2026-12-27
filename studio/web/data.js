// Lory Studio's Data page (agreed screen 11): an app's tables, what fills each and who reads it,
// its sources (a database, read only) and its imports.
//
// What the app has comes from the design package's reader (`/flow/describe`, flow.js keeps it
// per app): every table, its columns, what fills it (`fills`), the flows that read it (`read_by`)
// and write it (`written_by`), the sources and the imports. The page reads none of that itself.
// What is changed here is written into the design's own files on Save, over the text they were
// read from (spec.js's `rewrite`, so what did not change keeps its lines and comments):
// data.yaml (a table, its columns and key, what fills it; a source; an import), samples/TABLE.yaml
// (a table's sample rows) and queries/NAME.sql (an import's query, beside the design). A source's
// address and password are never in the design: the source names the environment variable that
// holds its address on the machine.
//
// page.js calls `LoryData.draw()` as it draws, asks `LoryData.text_of(app, file)` for the files
// this page changed, `LoryData.save_queries()` before it writes the rest and `LoryData.saved()`
// after. Drawn with page.js's helpers (h, btn, field, helper, keep_typed).

(function () {
  const S = window.LorySpec;
  const KINDS = [['text', 'Text'], ['whole', 'Whole number'], ['number', 'Number'], ['money', 'Money'], ['yes-no', 'Yes or no']];
  const ENGINES = [['postgres', 'Postgres'], ['clickhouse', 'ClickHouse'], ['sqlite', 'SQLite']];
  const DAYS = [['', 'By hand'], ['each', 'Day'], ['weekdays', 'Weekday'], ['market', 'Market day']];
  const D = {
    open: false,
    app: '',        // the app whose data is shown
    pick: null,     // {kind: 'table' | 'source', id}
    asking: '',     // 'table' | 'source' while a new one's name is asked
    edits: {},      // app id -> {text, value}: data.yaml as changed here
    wrote: {},      // app id -> what the reader last said as data.yaml was saved: older than the file, until it answers again
    samples: {},    // 'app::samples/x.yaml' -> {text, value}
    queries: {},    // app id -> {'queries/x.sql': text}, as the helper read them
    qtext: {},      // 'app::queries/x.sql' -> the text written on Save
    sampling: false,  // the samples' rows open for editing
    reading: false,   // the import's query open
    said: '',
    dropping: '',     // a table whose removal is asked
    naming: '',       // a table whose new name is asked
    refused: '',      // why a table is not removed or renamed: what reads it
  };

  // ---- the app and what the reader says of it ----

  const apps = () => (st.model ? st.model.apps : []);
  const desc_of = (a) => { const A = a && LoryFlow.state.apps[a.id]; return (A && A.desc) || null; };
  function app_shown() {
    let a = S.app_of(st.model, D.app);
    if (a && desc_of(a)) return a;
    // (the app open in the Design page where it has a definition; else the first that has one)
    a = app_now();
    if (a && desc_of(a) && a.type !== 'shell') return a;
    return apps().find((x) => x.type !== 'shell' && desc_of(x)) || apps().find((x) => desc_of(x)) || null;
  }
  const files_of = (a) => (st.texts && st.texts[a.at]) || {};

  // data.yaml as this page holds it: read from its text the first time it is changed
  function edit(a) {
    if (!D.edits[a.id]) {
      const text = files_of(a)['data.yaml'] || '';
      let value = {};
      try { value = (text.trim() ? S.parse(text) : {}) || {}; } catch (e) { value = {}; D.said = 'data.yaml could not be read: ' + e.message; }
      for (const k of ['tables', 'sources', 'imports']) if (!Array.isArray(value[k])) value[k] = value[k] ? [].concat(value[k]) : [];
      D.edits[a.id] = { text, value };
    }
    return D.edits[a.id];
  }
  const unsaved = (a) => st.dirty.has(a.id + '::data.yaml');
  // (saved, it is still shown as this page holds it until the reader has read it: a column taken out
  // would stand there again, and what is then done to one, by its place, be done to the next)
  const changed_here = (a) => unsaved(a) || (!!D.wrote[a.id] && D.wrote[a.id] === desc_of(a));
  function changed(a, file) { st.dirty.add(a.id + '::' + (file || 'data.yaml')); draw(); }

  // the tables: the reader's, and those made here and not saved yet
  function tables_of(a) {
    const d = desc_of(a), out = ((d && d.tables) || []).map((t) => ({ ...t, said: true }));
    if (changed_here(a)) {
      const E = edit(a), mine = E.value.tables;
      for (const t of mine) if (t && t.id && !out.some((x) => x.id === t.id)) out.push({ id: t.id, read_by: [], written_by: [], said: false });
      // (what fills each, as the file now says it)
      for (const t of out) {
        const m = mine.find((x) => x && x.id === t.id);
        if (!m) continue;
        t.key = m.key || []; t.columns = (m.columns || []).map((c) => ({ id: c.id, kind: c.kind, needed: !!c.needed }));
        t.fills = fills_said(E.value, m);
      }
      return out.filter((t) => !t.said || mine.some((x) => x && x.id === t.id));
    }
    return out;
  }
  // (what fills a table, read from its entry: an import's id, a samples file, a notebook, a program, or its flows)
  function fills_said(v, m) {
    const by = String(m['filled-by'] || '');
    if (by && (v.imports || []).some((x) => x && x.id === by)) return { how: 'import', by };
    if (by.startsWith('samples/')) return { how: 'samples', by };
    if (by.startsWith('notebooks/')) return { how: 'notebook', by };
    if (by) return { how: 'program', by };
    const im = (v.imports || []).find((x) => x && x.into === m.id);
    if (im) return { how: 'import', by: im.id };
    return m.writes ? { how: 'flow', by: '' } : { how: 'none', by: '' };
  }
  function sources_of(a) {
    if (changed_here(a)) return edit(a).value.sources.filter((s) => s && s.id).map((s) => ({ id: s.id, kind: s.kind || '', access: s.access || '', env: s.env || '' }));
    const d = desc_of(a);
    return (d && d.sources) || [];
  }
  function imports_of(a) {
    const d = desc_of(a), said = (d && d.imports) || [];
    if (!changed_here(a)) return said;
    // (as the file now holds them; Build's program name is the reader's, for those it said)
    return edit(a).value.imports.filter((m) => m && m.id).map((m) => ({ id: m.id, label: m.label || '', source: m.source || '', query: m.query || '', custom: m.custom || '', into: m.into || '', with: m.with || [], schedule: m.schedule || 'by-hand', program: ((said.find((x) => x.id === m.id) || {}).program) || '' }));
  }
  // a table's definition as the file now holds it (this page's, once changed; else the reader's)
  function table_def(a, id) {
    if (changed_here(a)) return edit(a).value.tables.find((t) => t && t.id === id) || null;
    const t = tables_of(a).find((x) => x.id === id);
    return t ? { id: t.id, key: t.key || [], columns: (t.columns || []).map((c) => ({ id: c.id, kind: c.kind, needed: !!c.needed })), 'filled-by': t.filled_by || undefined } : null;
  }
  // the same, to change: data.yaml's own entry
  const table_mine = (a, id) => edit(a).value.tables.find((t) => t && t.id === id);
  const import_mine = (a, table) => edit(a).value.imports.find((m) => m && m.into === table);
  const source_mine = (a, id) => edit(a).value.sources.find((s) => s && s.id === id);

  // what reads or writes a table: the flows (the reader's, and as the Design page now holds them), the
  // imports that fill it, the pages that name it; a table any of them names is neither removed nor
  // renamed (a flow's custom code, a notebook and a query name it by its words, which no page here
  // rewrites)
  function readers_of(a, id) {
    const t = tables_of(a).find((x) => x.id === id) || {};
    const name = (x) => x.flow;
    const read = (t.read_by || []).map(name), written = (t.written_by || []).map(name).filter((x) => !read.includes(x));
    const A = LoryFlow.state.apps[a.id];
    const names = (v) => { if (Array.isArray(v)) return v.some(names); if (v && typeof v === 'object') return Object.entries(v).some(([k, x]) => (TABLE_KEYS.has(k) && x === id) || (typeof x === 'object' && names(x))); return false; };
    const named = ((A && A.flows) || []).filter((fl) => names(fl.o.asks) || names(fl.o.does) || names(fl.o.starts)).map((fl) => fl.o.id).filter((x) => !read.includes(x) && !written.includes(x));
    const ims = edit_or_said_imports(a).filter((m) => m.into === id).map((m) => m.id);
    const pages = (a.pages || []).filter((p) => Object.entries(p.meta || {}).some(([k, v]) => !['id', 'label', 'route', 'nav', 'hand-note', 'about'].includes(k) && (v === id || (Array.isArray(v) && v.includes(id))))).map((p) => p.meta.label || p.id);
    const out = [];
    const list = (xs) => (xs.length > 1 ? xs.slice(0, -1).join(', ') + ' and ' + xs[xs.length - 1] : xs[0]);
    if (read.length) out.push('read by ' + (read.length > 1 ? 'the flows ' : 'the flow ') + list(read));
    if (written.length) out.push('written by ' + (written.length > 1 ? 'the flows ' : 'the flow ') + list(written));
    if (named.length) out.push('named by ' + (named.length > 1 ? 'the flows ' : 'the flow ') + list(named));
    if (ims.length) out.push('filled by ' + (ims.length > 1 ? 'the imports ' : 'the import ') + list(ims));
    if (pages.length) out.push('named by ' + (pages.length > 1 ? 'the pages ' : 'the page ') + list(pages));
    return out;
  }
  const TABLE_KEYS = new Set(['table', 'write', 'change', 'remove', 'keeps', 'writes']);
  const edit_or_said_imports = (a) => (changed_here(a) ? edit(a).value.imports.filter((m) => m && m.id) : imports_of(a));
  // a table taken out of data.yaml, or named anew, where nothing reads it; else why not, said
  function drop_table(a, id) {
    const who = readers_of(a, id);
    if (who.length) { D.refused = 'Not removed: ' + id + ' is ' + who.join('; ') + '. Take it out of each first.'; D.dropping = ''; return draw(); }
    const E = edit(a), m = table_mine(a, id);
    if (m) E.value.tables.splice(E.value.tables.indexOf(m), 1);
    const sf = sample_file(a, id);
    // (its rows changed here and not saved go with it)
    if (D.samples[a.id + '::' + sf]) { delete D.samples[a.id + '::' + sf]; st.dirty.delete(a.id + '::' + sf); }
    D.dropping = ''; D.pick = null;
    D.refused = files_of(a)[sf] ? 'Removed ' + id + '. Its sample rows stay in ' + sf + ', which nothing reads now: take the file out by hand.' : '';
    changed(a);
  }
  function rename_table(a, id, now) {
    const to = String(now || '').trim();
    if (!to || to === id) { D.naming = ''; return draw(); }
    if (!/^[a-z][a-z0-9_-]*$/.test(to)) { D.refused = 'Not renamed: a table\'s name is lower-case letters, digits, - and _, a letter first.'; return draw(); }
    if (tables_of(a).some((t) => t.id === to)) { D.refused = 'Not renamed: the app has a table ' + to + ' already.'; return draw(); }
    const who = readers_of(a, id);
    if (who.length) { D.refused = 'Not renamed: ' + id + ' is ' + who.join('; ') + '. A flow\'s custom code, a notebook or a query may name it too, by words no page here rewrites: rename it where each says it, then here.'; D.naming = ''; return draw(); }
    const m = table_mine(a, id);
    if (!m) return;
    // (its sample rows go with it: the samples file names its table)
    const sf = sample_file(a, id);
    if (files_of(a)[sf] || D.samples[a.id + '::' + sf]) { const sm = sample_mine(a, id); sm.value.samples.table = to; st.dirty.add(a.id + '::' + sm.file); }
    m.id = to;
    D.naming = ''; D.refused = ''; D.pick = { kind: 'table', id: to };
    changed(a);
  }

  function group_of(t) {
    const how = (t.fills && t.fills.how) || 'none';
    if (how === 'import' || how === 'program') return 'copied';
    if ((t.written_by || []).length || how === 'flow') return 'flows';
    return 'other';
  }
  const GROUPS = [['copied', 'Tables copied in'], ['flows', 'Tables written by flows'], ['other', 'Other tables']];
  const FILL_WORDS = { import: 'an import', program: 'a program', samples: 'its samples', notebook: 'a notebook', flow: 'a flow', none: 'nothing yet' };

  // ---- the queries beside the design ----

  async function queries_read(a) {
    if (D.queries[a.id]) return;
    D.queries[a.id] = {};
    try { D.queries[a.id] = (await (await helper('/spec/queries?at=' + a.at)).json()).files || {}; } catch (e) { D.said = 'the queries could not be read: ' + e.message; }
    draw();
  }
  // (a query's file, as the helper writes it: of the app's queries/ folder itself)
  const QUERY_FILE = /^queries\/[^./][^/]*\.sql$/;
  const query_text = (a, name) => { const k = a.id + '::' + name; return k in D.qtext ? D.qtext[k] : ((D.queries[a.id] || {})[name] || ''); };

  // ---- the files Save writes ----

  function text_of(a, file) {
    if (file === 'data.yaml' && D.edits[a.id]) { const E = D.edits[a.id]; return E.text.trim() ? S.rewrite(E.text, tidy(E.value)) : S.emit(tidy(E.value)); }
    const sm = D.samples[a.id + '::' + file];
    if (sm) return sm.text.trim() ? S.rewrite(sm.text, sm.value) : S.emit(sm.value, 'Sample rows of ' + sm.value.samples.table + ', for previews and tests.');
    return null;
  }
  // (an empty list of sources or imports is left out of the file)
  function tidy(v) {
    const out = {};
    for (const k of Object.keys(v)) if (!(Array.isArray(v[k]) && !v[k].length && (k === 'sources' || k === 'imports'))) out[k] = v[k];
    return out;
  }
  async function save_queries() {
    for (const key of [...st.dirty]) {
      const [id, file] = key.split('::');
      if (!file.startsWith('queries/')) continue;
      const a = S.app_of(st.model, id), read = D.queries[a.id] || (D.queries[a.id] = {});
      // (one changed on disk since it was read here is not written over unseen, as page.js holds a design's files)
      const there = ((await (await helper('/spec/queries?at=' + a.at)).json()).files || {})[file];
      if (there !== undefined && there !== read[file]) {
        read[file] = there;
        draw();
        throw new Error(file + ' was changed on disk since this page read it. Save again to write over it, or open this page again to have it');
      }
      const text = query_text(a, file);
      await helper('/spec/query', { at: a.at, name: file, text });
      read[file] = text;
      // (typed on while it was being written: what came since is still to be saved)
      if (query_text(a, file) !== text) continue;
      delete D.qtext[key];
      st.dirty.delete(key);
    }
  }
  // (after Save: what was written is the text the next change is written over, page.js keeping it in
  // st.texts; a file changed again since goes on from here)
  function saved(wrote) {
    for (const key of wrote || []) {
      if (st.dirty.has(key)) continue;
      const [id, file] = key.split('::');
      if (file === 'data.yaml') { delete D.edits[id]; D.wrote[id] = desc_of(S.app_of(st.model, id)); }
      else delete D.samples[key];
    }
  }

  // ---- drawing ----

  function open_data() {
    D.open = !D.open;
    st.project = null;
    if (D.open) { const a = app_shown(); if (a) queries_read(a); }
    draw();
  }

  function draw_data() {
    const box = $('datapage');
    if (!box) return;
    document.body.classList.toggle('dp-open', D.open && !st.project);
    const b = $('data');
    if (b) { b.classList.toggle('on', D.open); b.setAttribute('aria-pressed', D.open ? 'true' : 'false'); }
    box.hidden = !D.open || !!st.project;
    if (box.hidden) { box.textContent = ''; return; }
    box.textContent = '';
    const a = app_shown();
    if (!a) { box.append(h('p', 'fv-hint', st.model ? 'No app open here has a definition (design/data.yaml) the reader describes.' : 'reading the design…')); return; }
    D.app = a.id;
    queries_read(a);
    const tables = tables_of(a), sources = sources_of(a);
    if (!D.pick || (D.pick.kind === 'table' && !tables.some((t) => t.id === D.pick.id)) || (D.pick.kind === 'source' && !sources.some((s) => s.id === D.pick.id))) D.pick = tables[0] ? { kind: 'table', id: (GROUPS.map((g) => tables.find((t) => group_of(t) === g[0])).find(Boolean) || tables[0]).id } : sources[0] ? { kind: 'source', id: sources[0].id } : null;
    const list = h('nav', 'dp-list'), mid = h('section', 'dp-mid'), side = h('section', 'dp-side');
    list.setAttribute('aria-label', 'The app\'s tables and sources');
    // (the apps that have data, where more than one is open)
    const with_data = apps().filter((x) => desc_of(x) && ((desc_of(x).tables || []).length || x.id === a.id));
    if (with_data.length > 1) {
      const sel = h('select');
      sel.dataset.k = 'dp.app';
      sel.setAttribute('aria-label', 'The app');
      for (const x of with_data) { const o = h('option', '', x.name || x.id); o.value = x.id; o.selected = x.id === a.id; sel.append(o); }
      sel.onchange = () => { D.app = sel.value; D.pick = null; D.sampling = D.reading = false; draw(); };
      list.append(sel);
    }
    for (const [g, words] of GROUPS) {
      const mine = tables.filter((t) => group_of(t) === g);
      if (!mine.length) continue;
      list.append(h('h2', '', words));
      const ul = h('ul', 'dp-items');
      for (const t of mine) ul.append(item(t.id, (FILL_WORDS[(t.fills || {}).how] || '') + (t.said ? '' : ' · not saved'), D.pick && D.pick.kind === 'table' && D.pick.id === t.id, () => pick('table', t.id), 'dp.table.' + t.id));
      list.append(ul);
    }
    list.append(h('h2', '', 'Sources'));
    const su = h('ul', 'dp-items');
    for (const s of sources) su.append(item(s.id, (ENGINES.find((e) => e[0] === s.kind) || [0, s.kind])[1] + ', read only', D.pick && D.pick.kind === 'source' && D.pick.id === s.id, () => pick('source', s.id), 'dp.source.' + s.id));
    if (!sources.length) su.append(h('li', 'fv-hint', 'No source: an import reads one.'));
    list.append(su);
    const acts = h('div', 'dp-acts');
    acts.append(btn('New table', () => { D.asking = 'table'; draw(); focus_soon('dp.new-name'); }, '', 'dp.new-table'), btn('New source', () => { D.asking = 'source'; draw(); focus_soon('dp.new-name'); }, '', 'dp.new-source'));
    list.append(acts);
    // (Build, as the Design page's: Save, then the pages, the import programs and the tests written)
    const F = LoryFlow.state, busy = F.busy === 'build';
    const bb = h('div', 'dp-acts dp-build');
    bb.append(btn(busy ? 'Building…' : 'Build', () => LoryFlow.build(a.id), 'fv-go', 'dp.build'));
    if (busy) bb.lastChild.disabled = true;
    bb.lastChild.title = 'Save, then write the app from its definition';
    list.append(bb);
    const said = LoryFlow.said_of(a.id);
    if (said && (F.said_kind === 'build' || F.said_kind === 'built')) {
      const p = h('p', said.bad ? 'fv-said bad' : 'dp-said', said.text);
      p.setAttribute('role', 'status'); p.dataset.k = 'dp.built';
      list.append(p);
      const A = F.apps[a.id], bad = (A && A.built_faults) || [];
      if (bad.length && F.said_kind === 'build') { const ul = h('ul', 'dp-built-faults'); for (const f of bad) ul.append(h('li', '', f)); list.append(ul); }
    }
    if (D.asking) list.append(asking_row(a));
    if (D.said) { const p = h('p', 'fv-said bad', D.said); p.setAttribute('role', 'status'); list.append(p); }
    if (D.pick && D.pick.kind === 'table') { draw_links(mid, a, tables.find((t) => t.id === D.pick.id)); draw_table(side, a, tables.find((t) => t.id === D.pick.id)); }
    else if (D.pick && D.pick.kind === 'source') { draw_source_links(mid, a, D.pick.id); draw_source(side, a, sources.find((s) => s.id === D.pick.id)); }
    else mid.append(h('p', 'fv-hint', 'The app declares no table yet: New table.'));
    const faults = ((desc_of(a) || {}).faults || []).filter((f) => /^(source|import|table|the table|a table|data)/i.test(f) || /import|source/.test(f));
    if (faults.length) {
      const fb = h('div', 'dp-faults');
      fb.append(h('h2', '', 'What the checker says'));
      const ul = h('ul');
      for (const f of faults) ul.append(h('li', '', f));
      fb.append(ul);
      mid.append(fb);
    }
    box.append(list, mid, side);
  }

  function item(words, small, on, act, k) {
    const li = h('li');
    const b = btn('', act, on ? 'on' : '', k);
    b.append(h('span', 'dp-name', words), h('small', '', small));
    b.setAttribute('aria-label', words + ', ' + small);
    if (on) b.setAttribute('aria-current', 'true');
    li.append(b);
    return li;
  }
  function pick(kind, id) { D.pick = { kind, id }; D.sampling = D.reading = false; D.said = ''; D.refused = ''; D.dropping = ''; D.naming = ''; draw(); }
  // (a field just made, in hand: what it holds is chosen, so what is typed takes its place)
  function focus_soon(k) { setTimeout(() => { const e = document.querySelector('[data-k="' + k + '"]'); if (e) { e.focus(); if (e.select) e.select(); } }, 0); }

  // a new table's or source's name, asked in place
  function asking_row(a) {
    const row = h('div', 'dp-ask'), i = h('input');
    i.type = 'text'; i.spellcheck = false; i.autocomplete = 'off'; i.dataset.k = 'dp.new-name';
    i.placeholder = D.asking === 'table' ? 'the table\'s id, as stock' : 'the source\'s id, as shop-db';
    i.setAttribute('aria-label', D.asking === 'table' ? 'The new table\'s id' : 'The new source\'s id');
    const made = () => {
      const id = i.value.trim().toLowerCase().replace(/[^a-z0-9_-]+/g, '-').replace(/^-+|-+$/g, '');
      if (!id) { D.asking = ''; return draw(); }
      if (!/^[a-z]/.test(id)) { D.said = 'An id starts with a letter: ' + id + ' does not.'; return draw(); }
      const E = edit(a);
      if (D.asking === 'table') {
        if (tables_of(a).some((t) => t.id === id)) { D.said = 'The app has a table ' + id + ' already.'; return draw(); }
        E.value.tables.push({ id, key: [], columns: [] });
        D.pick = { kind: 'table', id };
      } else {
        if (sources_of(a).some((s) => s.id === id)) { D.said = 'The app has a source ' + id + ' already.'; return draw(); }
        E.value.sources.push({ id, kind: 'postgres', access: 'read-only', env: id.toUpperCase().replace(/[^A-Z0-9]+/g, '_') });
        D.pick = { kind: 'source', id };
      }
      D.asking = ''; D.said = '';
      changed(a);
    };
    i.onkeydown = (ev) => { if (ev.key === 'Enter') made(); else if (ev.key === 'Escape') { D.asking = ''; draw(); } };
    row.append(i, btn(D.asking === 'table' ? 'Make the table' : 'Make the source', made, 'fv-go', 'dp.new-ok'), btn('Cancel', () => { D.asking = ''; draw(); }, '', 'dp.new-cancel'));
    return row;
  }

  // ---- the middle: what fills the table, and who reads it ----

  function node(title, small, cls, act, k) {
    const n = act ? btn('', act, 'dp-node ' + (cls || ''), k) : h('div', 'dp-node ' + (cls || ''));
    n.append(h('strong', '', title), h('small', '', small));
    return n;
  }
  function draw_links(mid, a, t) {
    if (!t) return;
    mid.append(h('h1', '', 'Links of the table ' + t.id));
    mid.append(h('p', 'fv-hint', 'What fills it, and who reads it'));
    const g = h('div', 'dp-graph'), left = h('div', 'dp-col'), right = h('div', 'dp-col');
    const im = imports_of(a).find((m) => m.into === t.id);
    const how = (t.fills || {}).how || 'none';
    if (im) left.append(node(im.id, 'import, ' + every_words(im.schedule), 'dp-import'));
    for (const w of t.written_by || []) left.append(node(w.label || w.flow, 'flow on ' + page_label(a, w.page), 'dp-flow', () => to_flow(a, w.flow), 'dp.link.flow.' + w.flow));
    if (!im && !(t.written_by || []).length) left.append(node(how === 'none' ? 'Nothing yet' : (t.fills || {}).by, how === 'none' ? 'no import, no flow' : FILL_WORDS[how], 'dp-none'));
    for (const r of t.read_by || []) right.append(node(r.label || r.flow, 'flow on ' + page_label(a, r.page), 'dp-flow', () => to_flow(a, r.flow), 'dp.link.read.' + r.flow));
    if (!(t.read_by || []).length) right.append(node('No flow reads it', 'yet', 'dp-none'));
    const centre = h('div', 'dp-col dp-centre');
    centre.append(node(t.id, 'the table picked', 'dp-table'));
    const arrow = (words) => { const e = h('div', 'dp-arrow', words); e.setAttribute('aria-hidden', 'true'); return e; };
    g.append(left, arrow('fills'), centre, arrow('read by'), right);
    mid.append(g);
    const said = [];
    said.push(im ? 'Filled by ' + im.id + '.' : (t.written_by || []).length ? 'Written by ' + t.written_by.map((w) => w.label || w.flow).join(', ') + '.' : how !== 'none' ? 'Filled by ' + FILL_WORDS[how] + ' (' + t.fills.by + ').' : 'Nothing fills it yet.');
    said.push((t.read_by || []).length ? 'Read by ' + t.read_by.map((r) => r.label || r.flow).join(', ') + '.' : 'No flow reads it.');
    mid.append(h('p', 'dp-said', said.join(' ')));
  }
  function draw_source_links(mid, a, id) {
    mid.append(h('h1', '', 'The source ' + id));
    mid.append(h('p', 'fv-hint', 'The imports that read it, and the tables they fill'));
    const g = h('div', 'dp-graph'), left = h('div', 'dp-col'), right = h('div', 'dp-col');
    const mine = imports_of(a).filter((m) => m.source === id);
    left.append(node(id, 'a database, read only', 'dp-source'));
    for (const m of mine) right.append(node(m.into, m.id + ', ' + every_words(m.schedule), 'dp-table', () => pick('table', m.into), 'dp.link.table.' + m.into));
    if (!mine.length) right.append(node('No import reads it', 'yet', 'dp-none'));
    const arrow = h('div', 'dp-arrow', 'copied into');
    arrow.setAttribute('aria-hidden', 'true');
    g.append(left, arrow, right);
    mid.append(g);
  }
  const page_label = (a, id) => { const p = a.pages.find((x) => x.id === id); return (p && p.meta.label) || id || ''; };
  function every_words(s) {
    if (!s || s === 'by-hand') return 'by hand';
    const d = (DAYS.find((x) => x[0] === s.days) || [0, s.days])[1];
    return 'every ' + String(d).toLowerCase() + (s.at ? ' at ' + s.at : '');
  }
  // (that app's flow, by the words a fault of it starts with: another app open here may have one of the same id)
  function to_flow(a, id) { D.open = false; draw(); LoryFlow.press_problem({ app: a.id, says: 'flow ' + id }); }

  // ---- the details: the table's columns, what fills it, its samples ----

  function labelled(words, input, k) {
    const f = h('div', 'dp-field'), l = h('label', '', words);
    const id = 'dp-' + k.replace(/[^a-z0-9]+/gi, '-');
    input.id = id; l.htmlFor = id; input.dataset.k = k;
    f.append(l, input);
    return f;
  }
  function text(value, done, k, words) {
    const i = h('input');
    i.type = 'text'; i.value = value == null ? '' : String(value); i.spellcheck = false; i.autocomplete = 'off';
    i.onchange = () => done(i.value);
    return words ? labelled(words, i, k) : (i.dataset.k = k, i);
  }
  function choice(options, value, done, k, words) {
    const s = h('select');
    for (const [v, w] of options) { const o = h('option', '', w); o.value = v; o.selected = v === value; s.append(o); }
    if (!options.some((o) => o[0] === value) && value) { const o = h('option', '', value); o.value = value; o.selected = true; s.append(o); }
    s.onchange = () => done(s.value);
    return words ? labelled(words, s, k) : (s.dataset.k = k, s);
  }
  function tick(on, done, k, words) {
    const c = h('input');
    c.type = 'checkbox'; c.checked = !!on; c.dataset.k = k;
    c.onchange = () => done(c.checked);
    if (words) c.setAttribute('aria-label', words);
    return c;
  }

  function draw_table(side, a, t) {
    if (!t) return;
    const def = table_def(a, t.id) || { columns: [], key: [] };
    const im_said = imports_of(a).find((m) => m.into === t.id);
    side.append(h('h1', '', t.id));
    const tacts = h('div', 'dp-acts dp-tacts');
    if (D.naming === t.id) {
      const i = h('input');
      i.type = 'text'; i.value = t.id; i.spellcheck = false; i.autocomplete = 'off'; i.dataset.k = 'dp.rename.name';
      i.setAttribute('aria-label', 'The table\'s new name');
      i.onkeydown = (ev) => { if (ev.key === 'Enter') rename_table(a, t.id, i.value); else if (ev.key === 'Escape') { D.naming = ''; draw(); } };
      tacts.append(i, btn('Rename', () => rename_table(a, t.id, i.value), 'fv-go', 'dp.rename.ok'), btn('Cancel', () => { D.naming = ''; draw(); }, '', 'dp.rename.cancel'));
    } else if (D.dropping === t.id) {
      tacts.append(h('span', 'dp-said', 'Remove the table ' + t.id + ' from data.yaml?'), btn('Remove', () => drop_table(a, t.id), 'fv-danger', 'dp.remove.yes'), btn('Keep it', () => { D.dropping = ''; draw(); }, '', 'dp.remove.no'));
    } else tacts.append(btn('Rename…', () => { D.naming = t.id; D.dropping = ''; D.refused = ''; draw(); focus_soon('dp.rename.name'); }, '', 'dp.rename'), btn('Remove the table…', () => { D.dropping = t.id; D.naming = ''; D.refused = ''; draw(); }, '', 'dp.remove'));
    side.append(tacts);
    if (D.refused) { const p = h('p', 'fv-said bad', D.refused); p.setAttribute('role', 'status'); p.dataset.k = 'dp.refused'; side.append(p); }
    side.append(h('p', 'fv-hint', 'Table, ' + ({ copied: 'copied in', flows: 'written by flows', other: 'filled by ' + (FILL_WORDS[(t.fills || {}).how] || 'nothing yet') })[group_of(t)] + (unsaved(a) ? ' · changed, not saved' : '')));
    // (its columns: name, kind, key, needed)
    const grid = h('table', 'dp-cols');
    const hd = h('tr');
    for (const w of ['Column', 'Kind', 'Key', 'Needed', '']) hd.append(h('th', '', w));
    grid.append(h('thead'));
    grid.firstChild.append(hd);
    const body = h('tbody');
    const cols = def.columns || [], key = def.key || [];
    cols.forEach((c, i) => {
      const tr = h('tr');
      const at = (f) => { const m = table_mine(a, t.id); if (m) { f(m); changed(a); } };
      const td = (x) => { const e = h('td'); e.append(x); return e; };
      tr.append(td(text(c.id, (v) => at((m) => {
        const now = v.trim(), was = m.columns[i].id;
        if (!now) return;
        m.columns[i].id = now;
        if (Array.isArray(m.key)) m.key = m.key.map((k) => (k === was ? now : k));
      }), 'dp.col.' + i + '.id')));
      tr.lastChild.firstChild.setAttribute('aria-label', 'Column ' + (i + 1) + '\'s name');
      tr.append(td(choice(KINDS, c.kind || 'text', (v) => at((m) => { m.columns[i].kind = v; }), 'dp.col.' + i + '.kind')));
      tr.lastChild.firstChild.setAttribute('aria-label', 'Column ' + (i + 1) + '\'s kind');
      tr.append(td(tick(key.includes(c.id), (on) => at((m) => { const k = (m.key || []).filter((x) => x !== c.id); if (on) k.push(c.id); m.key = cols.map((x) => x.id).filter((x) => k.includes(x)); const im = import_mine(a, t.id); if (im && im.key) im.key = m.key.slice(); }), 'dp.col.' + i + '.key', 'Column ' + (i + 1) + ' is in the key')));
      tr.append(td(tick(c.needed, (on) => at((m) => { if (on) m.columns[i].needed = true; else delete m.columns[i].needed; }), 'dp.col.' + i + '.needed', 'Column ' + (i + 1) + ' is needed')));
      tr.append(td(btn('Remove', () => at((m) => { const gone = m.columns[i].id; m.columns.splice(i, 1); m.key = (m.key || []).filter((x) => x !== gone); const im = import_mine(a, t.id); if (im && im.key) im.key = m.key.slice(); }), 'dp-small', 'dp.col.' + i + '.remove')));
      body.append(tr);
    });
    grid.append(body);
    const wrap = h('div', 'dp-grid');
    wrap.append(grid);
    side.append(wrap);
    side.append(btn('Add a column', () => { const m = table_mine(a, t.id); if (!m) return; m.columns = m.columns || []; let n = m.columns.length + 1; while (m.columns.some((c) => c.id === 'column' + n)) n++; m.columns.push({ id: 'column' + n, kind: 'text' }); changed(a); focus_soon('dp.col.' + (m.columns.length - 1) + '.id'); }, '', 'dp.add-column'));
    // (what fills it: an import, or a flow)
    side.append(h('h2', '', 'Filled by'));
    const mine_im = changed_here(a) ? import_mine(a, t.id) : null;
    const is_import = changed_here(a) ? !!mine_im : !!im_said;
    const seg = h('div', 'dp-seg');
    seg.setAttribute('role', 'radiogroup');
    seg.setAttribute('aria-label', 'What fills the table');
    for (const [v, words] of [['import', 'An import'], ['flow', 'A flow']]) {
      const on = v === 'import' ? is_import : !is_import;
      const b = btn(words, () => fill_with(a, t, v), on ? 'on' : '', 'dp.fill.' + v);
      b.setAttribute('role', 'radio'); b.setAttribute('aria-checked', on ? 'true' : 'false');
      seg.append(b);
    }
    side.append(seg);
    if (is_import) draw_import(side, a, t, changed_here(a) ? mine_im : null, im_said);
    else {
      const w = t.written_by || [];
      side.append(h('p', 'fv-hint', w.length ? 'Written by ' + w.map((x) => x.label || x.flow).join(', ') + ': a flow\'s action writes it (the flow view says how).' : 'No flow writes it yet: an action of a flow writes, changes or removes its rows (the flow view).'));
    }
    // (its samples)
    side.append(h('h2', '', 'Samples'));
    const sf = sample_file(a, t.id), sm = sample_value(a, t.id);
    side.append(h('p', 'fv-hint', 'Rows kept for previews and tests' + (sm ? ': ' + (sm.samples.rows || []).length + ' in ' + sf : ': none yet') + (st.dirty.has(a.id + '::' + sf) ? ' (changed, not saved)' : '')));
    side.append(btn(D.sampling ? 'Done with the samples' : 'Edit the samples', () => { D.sampling = !D.sampling; draw(); }, '', 'dp.samples.edit'));
    if (D.sampling) draw_samples(side, a, t, def);
  }

  function fill_with(a, t, how) {
    const E = edit(a), m = table_mine(a, t.id);
    if (!m) return;
    if (how === 'import') {
      if (import_mine(a, t.id)) return;
      const src = E.value.sources.find((s) => s && s.id);
      let id = 'import-' + t.id;
      while (E.value.imports.some((x) => x && x.id === id)) id += '-2';
      const query = 'queries/' + t.id.replace(/_/g, '-') + '.sql';
      E.value.imports.push({ id, label: 'The rows of ' + t.id + ' are copied in', source: src ? src.id : '', query, into: t.id, key: (m.key || []).slice(), schedule: 'by-hand' });
      m['filled-by'] = id;
      delete m.writes;
      if (!query_text(a, query)) { D.qtext[a.id + '::' + query] = 'SELECT ' + ((m.columns || []).map((c) => c.id).join(', ') || '*') + '\nFROM ' + t.id + '\n'; st.dirty.add(a.id + '::' + query); }
    } else {
      const im = import_mine(a, t.id);
      if (!im) return;
      E.value.imports.splice(E.value.imports.indexOf(im), 1);
      if (m['filled-by'] === im.id) delete m['filled-by'];
      m.writes = true;
    }
    changed(a);
  }

  function draw_import(side, a, t, im, said) {
    // (the import as the reader says it, until it is changed here; then the file's own)
    const show = im || (said && { id: said.id, label: said.label, source: said.source, query: said.query, custom: said.custom, with: (said.with || []).map((w) => ({ arg: w.arg, default: w.default })), schedule: said.schedule });
    if (!show) return;
    const at = (f) => { const m = import_mine(a, t.id); if (m) { f(m); changed(a); } };
    const box = h('div', 'dp-import-box');
    box.append(text(show.id, (v) => at((m) => { const now = v.trim(); if (!now) return; const tm = table_mine(a, t.id); if (tm && tm['filled-by'] === m.id) tm['filled-by'] = now; m.id = now; }), 'dp.im.id', 'Its id'));
    box.append(text(show.label || '', (v) => at((m) => { m.label = v.trim(); }), 'dp.im.label', 'What it does'));
    const srcs = sources_of(a);
    box.append(choice([['', 'pick a source']].concat(srcs.map((s) => [s.id, s.id + ', read only'])), show.source || '', (v) => at((m) => { m.source = v; }), 'dp.im.source', 'Source'));
    if (show.custom) box.append(h('p', 'fv-hint', 'Its rows are custom code\'s: ' + show.custom + ' (custom/).'));
    else {
      const q = h('div', 'dp-row');
      q.append(text(show.query || '', (v) => at((m) => { const now = v.trim(); m.query = now; if (QUERY_FILE.test(now) && !query_text(a, now)) { D.qtext[a.id + '::' + now] = 'SELECT *\nFROM ' + t.id + '\n'; st.dirty.add(a.id + '::' + now); } }), 'dp.im.query', 'Query'));
      q.append(btn(D.reading ? 'Shut' : 'Open', () => { D.reading = !D.reading; draw(); }, '', 'dp.im.open'));
      box.append(q);
      if (show.query && !QUERY_FILE.test(show.query)) box.append(h('p', 'fv-said bad', 'A query is a file queries/NAME.sql of the app.'));
      else if (D.reading && show.query) {
        const ta = h('textarea', 'dp-sql');
        ta.value = query_text(a, show.query); ta.spellcheck = false; ta.rows = 6;
        ta.onchange = () => { D.qtext[a.id + '::' + show.query] = ta.value; st.dirty.add(a.id + '::' + show.query); draw(); };
        box.append(labelled('The query (one SELECT, read only; ? for each argument)', ta, 'dp.im.sql'));
      }
    }
    // (the arguments its program takes, each handed to a `?` of the query in order)
    const args = show.with || [];
    const ab = h('div', 'dp-args');
    ab.append(h('h3', '', 'Its arguments'));
    args.forEach((w, i) => {
      const r = h('div', 'dp-row');
      r.append(text(w.arg, (v) => at((m) => { m.with[i].arg = v.trim(); }), 'dp.im.arg.' + i + '.name', 'Name'), text(w.default == null ? '' : w.default, (v) => at((m) => { m.with[i].default = v; }), 'dp.im.arg.' + i + '.default', 'Unless given'), btn('Remove', () => at((m) => { m.with.splice(i, 1); if (!m.with.length) delete m.with; }), 'dp-small', 'dp.im.arg.' + i + '.remove'));
      ab.append(r);
    });
    ab.append(btn('Add an argument', () => at((m) => { m.with = m.with || []; m.with.push({ arg: 'arg' + (m.with.length + 1), default: '' }); }), 'dp-small', 'dp.im.add-arg'));
    box.append(ab);
    // (how often: as a flow's schedule is written, or by hand)
    const s = show.schedule && show.schedule !== 'by-hand' ? show.schedule : null;
    const er = h('div', 'dp-row');
    er.append(choice(DAYS, s ? s.days : '', (v) => at((m) => { if (!v) m.schedule = 'by-hand'; else m.schedule = { days: v, at: (s && s.at) || '07:00', zone: (s && s.zone) || 'America/New_York' }; }), 'dp.im.days', 'Every'));
    if (s) {
      er.append(text(s.at || '', (v) => at((m) => { m.schedule.at = v.trim(); }), 'dp.im.at', 'At (HH:MM)'));
      er.append(text(s.zone || '', (v) => at((m) => { m.schedule.zone = v.trim(); }), 'dp.im.zone', 'In'));
    }
    box.append(er);
    if (said && said.program) box.append(h('p', 'fv-hint', 'Build writes it as ' + said.program + '.'));
    side.append(box);
  }

  // ---- the samples: a table's rows for previews and tests ----

  function sample_file(a, id) {
    const def = table_def(a, id), by = def && def['filled-by'];
    if (by && String(by).startsWith('samples/')) return by;
    const t = tables_of(a).find((x) => x.id === id), f = t && t.fills && t.fills.how === 'samples' ? t.fills.by : '';
    if (f) return f;
    // (a samples file under another name holds its rows where it names the table, as a renamed one's does)
    for (const [k, sm] of Object.entries(D.samples)) if (k.startsWith(a.id + '::') && sm.value && sm.value.samples && sm.value.samples.table === id) return k.slice(a.id.length + 2);
    return 'samples/' + id + '.yaml';
  }
  function sample_value(a, id) {
    const file = sample_file(a, id), key = a.id + '::' + file;
    if (D.samples[key]) return D.samples[key].value;
    const text = files_of(a)[file];
    if (!text) return null;
    try { const v = S.parse(text); return v && v.samples ? v : null; } catch (e) { return null; }
  }
  function sample_mine(a, id) {
    const file = sample_file(a, id), key = a.id + '::' + file;
    if (!D.samples[key]) {
      const text = files_of(a)[file] || '';
      let v = null;
      try { v = text ? S.parse(text) : null; } catch (e) { v = null; }
      if (!v || !v.samples) v = { samples: { table: id, rows: [] } };
      if (!Array.isArray(v.samples.rows)) v.samples.rows = [];
      D.samples[key] = { text, value: v };
    }
    return { file, value: D.samples[key].value };
  }
  function cell(kind, words) {
    const t = String(words).trim();
    if (t === '') return '';
    if (kind === 'whole' && /^-?\d+$/.test(t)) return Number(t);
    if ((kind === 'number' || kind === 'money') && /^-?\d+(\.\d+)?$/.test(t)) return Number(t);
    if (kind === 'yes-no' && /^(true|false|yes|no)$/i.test(t)) return /^(true|yes)$/i.test(t);
    return t;
  }
  function draw_samples(side, a, t, def) {
    const cols = def.columns || [];
    if (!cols.length) { side.append(h('p', 'fv-hint', 'Add a column first: a sample row gives each column a value.')); return; }
    const v = sample_value(a, t.id), rows = (v && v.samples.rows) || [];
    const grid = h('table', 'dp-cols dp-rows');
    const hd = h('tr');
    for (const c of cols) hd.append(h('th', '', c.id));
    hd.append(h('th', '', ''));
    grid.append(h('thead'));
    grid.firstChild.append(hd);
    const body = h('tbody');
    const at = (f) => {
      const m = sample_mine(a, t.id);
      f(m.value.samples.rows);
      // (a table nothing else fills: its samples are its rows)
      const tm = table_mine(a, t.id);
      if (tm && !tm['filled-by'] && !import_mine(a, t.id) && !tm.writes) { tm['filled-by'] = m.file; st.dirty.add(a.id + '::data.yaml'); }
      changed(a, m.file);
    };
    rows.forEach((r, i) => {
      const tr = h('tr');
      for (const c of cols) {
        const td = h('td'), i_ = text(r[c.id] == null ? '' : r[c.id], (words) => at((rs) => { const x = cell(c.kind, words); if (x === '') delete rs[i][c.id]; else rs[i][c.id] = x; }), 'dp.s.' + i + '.' + c.id);
        i_.setAttribute('aria-label', 'Row ' + (i + 1) + ', ' + c.id);
        td.append(i_);
        tr.append(td);
      }
      const td = h('td');
      td.append(btn('Remove', () => at((rs) => { rs.splice(i, 1); }), 'dp-small', 'dp.s.' + i + '.remove'));
      tr.append(td);
      body.append(tr);
    });
    grid.append(body);
    const wrap = h('div', 'dp-grid');
    wrap.append(grid);
    side.append(wrap);
    side.append(btn('Add a row', () => { at((rs) => { rs.push({}); }); focus_soon('dp.s.' + rows.length + '.' + cols[0].id); }, '', 'dp.s.add'));
    const by = def['filled-by'];
    if (!by && !import_mine(a, t.id) && !(t.written_by || []).length) side.append(h('p', 'fv-hint', 'Nothing else fills it: its samples are its rows (filled-by: ' + sample_file(a, t.id) + ').'));
  }

  // ---- the details of a source ----

  function draw_source(side, a, s) {
    if (!s) return;
    const at = (f) => { const m = source_mine(a, s.id); if (m) { f(m); changed(a); } };
    side.append(h('h1', '', s.id));
    side.append(h('p', 'fv-hint', 'A database the app copies from, read only' + (unsaved(a) ? ' · changed, not saved' : '')));
    side.append(choice(ENGINES, s.kind, (v) => at((m) => { m.kind = v; }), 'dp.src.kind', 'Kind'));
    side.append(text(s.env, (v) => at((m) => { m.env = v.trim(); }), 'dp.src.env', 'Its address, from the variable'));
    side.append(h('p', 'fv-hint', 'Where it is and its password are this machine\'s settings: the variable holds its address (as postgres://…, clickhouse://… or sqlite://…), never the design.'));
    const used = imports_of(a).filter((m) => m.source === s.id);
    side.append(h('p', 'fv-hint', used.length ? 'Read by ' + used.map((m) => m.id).join(', ') + '.' : 'No import reads it yet.'));
    if (!used.length) side.append(btn('Remove the source', () => { const E = edit(a), m = source_mine(a, s.id); if (m) { E.value.sources.splice(E.value.sources.indexOf(m), 1); D.pick = null; changed(a); } }, 'dp-small', 'dp.src.remove'));
  }

  // (a design read again: nothing of this page's is kept)
  function reset() { D.edits = {}; D.samples = {}; D.queries = {}; D.qtext = {}; D.said = ''; D.asking = ''; }

  window.LoryData = { reset, draw: draw_data, text_of, save_queries, saved, open: open_data, state: D };
})();
