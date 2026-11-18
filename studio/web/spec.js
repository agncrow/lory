// Lory Studio: an app's design and its flows, read from YAML and checked.
//
// An application's design is a folder: app.yaml (what it is, the group its
// pages make in the navigation, its pages, and for a shell the frame's own
// elements), pages/ID.yaml (a page's tabs and elements) and flows/**.yaml (a
// workflow each). An app shown inside another names it as its host, and the
// host's frame is drawn around its pages. The files are a small part of
// YAML: maps, lists, plain and quoted words, true/false, numbers, [a, b] on
// a line, # comments.
//
//   LorySpec.parse(text)          the value a file holds (throws with a line)
//   LorySpec.emit(value)          the file's text for a value
//   LorySpec.build(folders)       the applications of [{at, folder, files}]
//   LorySpec.index(model)         every thing they name, by `app.id`
//   LorySpec.find(ix, app, ref)   what a flow's step names, from an app
//   LorySpec.check(model)         what is wrong, as [{app, file, at, says}]
//   LorySpec.TYPES, SURFACES, ACTS, KINDS, INHERITS
(() => {
  const TYPES = ['text', 'stat', 'button', 'textfield', 'number', 'datepicker', 'timepicker', 'select', 'checkbox', 'slider', 'table', 'chart', 'list'];
  const SURFACES = ['web', 'mobile', 'vr', 'ar'];
  // what a step may do, and to which types
  const ACTS = {
    press: ['button', 'checkbox', 'nav', 'tab'],
    pick: ['datepicker', 'timepicker', 'select', 'list', 'checkbox', 'slider', 'table'],
    enter: ['textfield', 'number'],
    shows: [...TYPES, 'group'],
    changes: TYPES,
    do: ['flow'],
  };
  // a flow's kinds: to a page from the frame, a thing done on a page, several in a row
  const KINDS = ['reach', 'task', 'journey'];
  const INHERITS = ['theme', 'authentication', 'workspace', 'permissions'];

  // ---- reading ----

  function fail(n, says) {
    const e = new Error('line ' + n + ': ' + says);
    e.line = n;
    throw e;
  }

  function uncommented(s) {
    let q = '';
    for (let i = 0; i < s.length; i++) {
      const c = s[i];
      if (q) { if (c === q) q = ''; }
      else if (c === '"' || c === "'") q = c;
      else if (c === '#' && (i === 0 || s[i - 1] === ' ')) return s.slice(0, i);
    }
    return s;
  }

  function scalar(s, n) {
    s = s.trim();
    if (s === '' || s === '~' || s === 'null') return null;
    if (s[0] === '"' || s[0] === "'") {
      if (s.length < 2 || s[s.length - 1] !== s[0]) fail(n, 'a quoted word is not closed: ' + s);
      const body = s.slice(1, -1);
      return s[0] === '"' ? body.replace(/\\(["\\n])/g, (m, c) => (c === 'n' ? '\n' : c)) : body.replace(/''/g, "'");
    }
    if (s[0] === '[') {
      if (s[s.length - 1] !== ']') fail(n, 'a list on one line is not closed: ' + s);
      const inner = s.slice(1, -1).trim();
      return inner === '' ? [] : inner.split(',').map((x) => scalar(x, n));
    }
    if (s[0] === '{' || s[0] === '&' || s[0] === '*' || s[0] === '|' || s[0] === '>' || s[0] === '!') fail(n, 'this part of YAML is not read here: ' + s);
    if (s === 'true') return true;
    if (s === 'false') return false;
    if (/^-?\d+(\.\d+)?$/.test(s)) return Number(s);
    return s;
  }

  const KEY = /^([A-Za-z_][\w-]*):(?:\s+(.*))?$/;

  function parse(text) {
    const lines = [];
    String(text).split(/\r?\n/).forEach((raw, i) => {
      if (/\t/.test(raw.match(/^\s*/)[0])) fail(i + 1, 'a tab indents this line: use spaces');
      const s = uncommented(raw).replace(/\s+$/, '');
      if (s.trim() === '' || s.trim() === '---') return;
      lines.push({ n: i + 1, indent: s.length - s.trimStart().length, s: s.trimStart() });
    });
    let at = 0;
    function block(indent) {
      const first = lines[at];
      if (first.s.startsWith('- ') || first.s === '-') return list(indent);
      return map(indent);
    }
    function nested(parent, n) {
      const next = lines[at];
      if (!next) return null;
      if (next.indent > parent) return block(next.indent);
      if (next.indent === parent && (next.s.startsWith('- ') || next.s === '-')) return list(parent);
      return null;
    }
    function map(indent, into) {
      const out = into || {};
      while (at < lines.length && lines[at].indent === indent && !(lines[at].s.startsWith('- ') || lines[at].s === '-')) {
        const l = lines[at], m = KEY.exec(l.s);
        if (!m) fail(l.n, 'a `key: value` was expected, not: ' + l.s);
        if (m[1] in out) fail(l.n, '`' + m[1] + '` is given twice');
        at++;
        out[m[1]] = m[2] === undefined || m[2].trim() === '' ? nested(indent, l.n) : scalar(m[2], l.n);
      }
      if (at < lines.length && lines[at].indent > indent) fail(lines[at].n, 'this line is indented further than what it follows');
      return out;
    }
    function list(indent) {
      const out = [];
      while (at < lines.length && lines[at].indent === indent && (lines[at].s.startsWith('- ') || lines[at].s === '-')) {
        const l = lines[at], rest = l.s === '-' ? '' : l.s.slice(2).trimStart();
        const inner = indent + (l.s.length - rest.length);
        if (rest === '') {
          at++;
          out.push(at < lines.length && lines[at].indent > indent ? block(lines[at].indent) : null);
        } else if (KEY.test(rest)) {
          // (an item that is a map: its first key sits on the dash's line)
          lines[at] = { n: l.n, indent: inner, s: rest };
          out.push(map(inner));
        } else {
          at++;
          out.push(scalar(rest, l.n));
        }
      }
      return out;
    }
    if (!lines.length) return null;
    const got = block(lines[0].indent);
    if (at < lines.length) fail(lines[at].n, 'this line does not belong to what is above it');
    return got;
  }

  // ---- writing ----

  function word(v) {
    if (v === null || v === undefined) return '';
    if (v === true || v === false || typeof v === 'number') return String(v);
    const s = String(v);
    if (s === '' || /^[\s\-?:,\[\]{}#&*!|>'"%@`]/.test(s) || /:\s|\s#|\s$/.test(s) || /^(true|false|null|~|-?\d+(\.\d+)?)$/.test(s)) return '"' + s.replace(/\\/g, '\\\\').replace(/"/g, '\\"').replace(/\n/g, '\\n') + '"';
    return s;
  }
  const plain = (v) => v === null || typeof v !== 'object';
  const short = (v) => Array.isArray(v) && v.every(plain);

  function emit(value, comment) {
    const out = comment ? comment.split('\n').map((c) => '# ' + c) : [];
    function entry(k, v, pad, lead) {
      const head = (lead === undefined ? pad : lead) + k + ':';
      if (plain(v)) out.push(head + (v === null || v === undefined ? '' : ' ' + word(v)));
      else if (short(v)) out.push(head + ' [' + v.map(word).join(', ') + ']');
      else { out.push(head); put(v, pad + '  '); }
    }
    function put(v, pad) {
      if (Array.isArray(v)) {
        for (const item of v) {
          if (plain(item)) out.push(pad + '- ' + word(item));
          else if (Array.isArray(item)) { out.push(pad + '-'); put(item, pad + '  '); }
          else {
            const keys = Object.keys(item).filter((k) => item[k] !== undefined);
            if (!keys.length) { out.push(pad + '- {}'); continue; }
            keys.forEach((k, i) => entry(k, item[k], pad + '  ', i ? undefined : pad + '- '));
          }
        }
      } else {
        for (const k of Object.keys(v)) if (v[k] !== undefined) entry(k, v[k], pad);
      }
    }
    put(value, '');
    return out.join('\n') + '\n';
  }

  // ---- the applications ----

  // the applications of some folders: [{at, folder, files: {name: text}}]
  function build(folders) {
    const model = { apps: [], faults: [] };
    for (const f of folders) {
      const read = (name) => {
        try { return parse(f.files[name]); } catch (e) { model.faults.push({ app: '', file: name, at: '', says: e.message }); return null; }
      };
      const raw = 'app.yaml' in f.files ? read('app.yaml') : null;
      const a = (raw && raw.application) || {};
      const lead = (f.files['app.yaml'] || '').split('\n');
      const app = {
        at: f.at, folder: f.folder, raw: raw || { application: a }, id: a.id || 'app' + f.at, name: a.name || a.id || '', type: a.type || 'app',
        lead: lead.slice(0, lead.findIndex((l) => !l.startsWith('#'))).map((l) => l.replace(/^# ?/, '')).join('\n'),
        pages: [], flows: [], samples: {},
      };
      if (!raw) model.faults.push({ app: app.id, file: 'app.yaml', at: '', says: 'the folder has no app.yaml' });
      for (const p of a.pages || []) if (p && p.id) app.pages.push({ meta: p, id: p.id, file: 'pages/' + p.id + '.yaml', body: null });
      for (const name of Object.keys(f.files).sort()) {
        if (name === 'app.yaml') continue;
        const v = read(name);
        if (!v) continue;
        if (name.startsWith('pages/') && v.page) {
          const page = app.pages.find((x) => x.id === v.page.id);
          if (page) { page.body = v.page; page.file = name; }
          else model.faults.push({ app: app.id, file: name, at: v.page.id || '', says: 'app.yaml lists no page `' + v.page.id + '`' });
        } else if (v.workflow) app.flows.push({ file: name, value: v });
        // (real figures a chart of the design is drawn with: read, never checked as design)
        else if (name.startsWith('samples/') && v.sample && v.sample.id) app.samples[v.sample.id] = v.sample;
        else model.faults.push({ app: app.id, file: name, at: '', says: 'the file is neither a `page:` in pages/ nor a `workflow:`' });
      }
      model.apps.push(app);
    }
    return model;
  }

  const app_of = (model, id) => model.apps.find((a) => a.id === id);
  // the application whose frame an app's pages are shown in (itself, for a shell)
  const host_of = (model, app) => {
    const h = app && app.raw.application && app.raw.application.host;
    return (h && app_of(model, h.application)) || (app && app.type === 'shell' ? app : null);
  };
  const shell_elements = (app) => (app && app.raw.shell && app.raw.shell.elements) || [];
  // a page's groups: each an id and the heading its elements stand under
  const page_groups = (page) => (page && page.body && page.body.groups) || [];
  const group_of = (page, id) => page_groups(page).find((g) => g && g.id === id);
  const page_elements = (page) => [...((page.body && page.body.elements) || []), ...((page.body && page.body.tabs) || []).flatMap((t) => (t && t.elements) || [])];

  // every thing the applications name, by `app.id`: {kind, type, it, app, page, tab, label}
  function index(model) {
    const by = new Map(), twice = [];
    for (const app of model.apps) {
      const add = (id, row) => {
        const key = app.id + '.' + id;
        row.app = app; row.id = id;
        if (by.has(key)) twice.push({ app: app.id, id }); else by.set(key, row);
      };
      for (const e of shell_elements(app)) if (e && e.id) add(e.id, { kind: 'element', type: e.type, it: e, label: e.label, frame: true });
      for (const p of app.pages) {
        add(p.id, { kind: 'page', type: 'page', it: p.meta, page: p, label: p.meta.label });
        if (p.meta.nav !== false) add('nav-' + p.id, { kind: 'nav', type: 'nav', it: p.meta, page: p, label: p.meta.label });
        const b = p.body || {};
        for (const g of b.groups || []) if (g && g.id) add(g.id, { kind: 'group', type: 'group', it: g, page: p, label: g.label });
        for (const e of b.elements || []) if (e && e.id) add(e.id, { kind: 'element', type: e.type, it: e, page: p, label: e.label });
        for (const t of b.tabs || []) {
          if (!t || !t.id) continue;
          add(t.id, { kind: 'tab', type: 'tab', it: t, page: p, tab: t, label: t.label });
          for (const e of t.elements || []) if (e && e.id) add(e.id, { kind: 'element', type: e.type, it: e, page: p, tab: t, label: e.label });
        }
      }
      for (const f of app.flows) { const w = f.value.workflow; if (w && w.id) add(w.id, { kind: 'flow', type: 'flow', it: w, flow: f, label: w.label || w.id }); }
    }
    return { by, twice };
  }

  // what a name means from inside an app: its own thing, or `owner.thing`
  function find(ix, app, ref) {
    const s = String(ref);
    return ix.by.get(app.id + '.' + s) || (s.includes('.') ? ix.by.get(s) : undefined);
  }

  // the surfaces a thing is on: its own `on`, or every one
  const on_of = (it) => (it && Array.isArray(it.on) && it.on.length ? it.on : SURFACES);
  const act_of = (step) => (step && typeof step === 'object' ? Object.keys(step).find((k) => k !== 'value') : undefined);

  // ---- checking ----

  const KEYS = {
    application: ['id', 'name', 'type', 'status', 'host', 'navigation', 'pages'],
    host: ['application', 'shell', 'inherit'],
    listed: ['id', 'label', 'route', 'nav', 'from', 'on'],
    page: ['id', 'groups', 'tabs', 'elements'],
    group: ['id', 'label'],
    tab: ['id', 'label', 'elements', 'on'],
    element: ['id', 'type', 'label', 'group', 'required', 'primary', 'on', 'place', 'chart', 'caption', 'order'],
    chart: ['sample', 'candles', 'lines', 'panes', 'ladder', 'marks', 'controls', 'depth', 'depth-samples'],
    workflow: ['id', 'kind', 'label', 'from', 'after', 'on', 'steps'],
  };

  function check(model) {
    const bad = model.faults.slice(), ix = index(model);
    for (const t of ix.twice) bad.push({ app: t.app, file: '', at: t.id, says: 'the id `' + t.id + '` is used more than once in ' + t.app });
    for (const app of model.apps) {
      const say = (file, at, says) => bad.push({ app: app.id, file, at, says });
      const keys = (file, at, it, kind) => {
        if (!it || typeof it !== 'object' || Array.isArray(it)) { say(file, at, 'a ' + kind + ' is a set of `key: value` lines'); return false; }
        for (const k of Object.keys(it)) if (!KEYS[kind].includes(k)) say(file, at, '`' + k + '` is not a key of a ' + kind + ' (' + KEYS[kind].join(', ') + ')');
        // (what a chart draws: said only of a chart, in the words a chart has)
        if (kind === 'element' && it.chart !== undefined) {
          if (it.type !== 'chart') say(file, at, '`chart:` says what a chart draws, and this is a ' + it.type);
          else if (!it.chart || typeof it.chart !== 'object' || Array.isArray(it.chart)) say(file, at, '`chart:` is a map (' + KEYS.chart.join(', ') + ')');
          else for (const k of Object.keys(it.chart)) if (!KEYS.chart.includes(k)) say(file, at, '`' + k + '` is not a key of a chart (' + KEYS.chart.join(', ') + ')');
        }
        return true;
      };
      const surfaces = (file, at, it) => {
        if (it.on === undefined) return;
        if (!Array.isArray(it.on)) return say(file, at, '`on` is a list, as [vr, ar]');
        for (const s of it.on) if (!SURFACES.includes(s)) say(file, at, '`' + s + '` is not a surface (' + SURFACES.join(', ') + ')');
      };
      const elements = (file, list, where, groups) => {
        for (const e of list || []) {
          const at = (e && e.id) || where;
          if (!keys(file, at, e, 'element')) continue;
          // (a group is named by its id: the page lists its groups, each an id and a label)
          if (e.group !== undefined && !(groups || []).some((g) => g && g.id === e.group)) say(file, at, groups ? '`' + e.group + '` is not the id of a group of this page (its `groups:` list each group\'s id and label)' : 'only a page\'s elements are in a group');
          if (!e.id) say(file, where, 'an element has no id');
          if (!e.label) say(file, at, 'the element has no label');
          if (!TYPES.includes(e.type)) say(file, at, '`' + e.type + '` is not a type (' + TYPES.join(', ') + ')');
          surfaces(file, at, e);
        }
      };
      const a = app.raw.application || {};
      keys('app.yaml', app.id, a, 'application');
      if (!a.id) say('app.yaml', '', 'the application has no id');
      if (a.host) {
        keys('app.yaml', 'host', a.host, 'host');
        const h = app_of(model, a.host.application);
        if (!h) say('app.yaml', 'host', 'its host `' + a.host.application + '` is not one of the designs open');
        else if (h.type !== 'shell') say('app.yaml', 'host', 'its host `' + h.id + '` is not a shell');
        for (const i of a.host.inherit || []) if (!INHERITS.includes(i)) say('app.yaml', 'host', '`' + i + '` is not something a host gives (' + INHERITS.join(', ') + ')');
      } else if (app.type !== 'shell') say('app.yaml', app.id, 'an app that is not a shell names its `host`');
      elements('app.yaml', shell_elements(app), 'shell');
      for (const p of app.pages) {
        keys('app.yaml', p.id, p.meta, 'listed');
        if (!p.meta.label) say('app.yaml', p.id, 'the page has no label');
        surfaces('app.yaml', p.id, p.meta);
        // (a page with no address of its own, `route: /runs/:run`, is reached by a link in an element of another page: `from`)
        if (/\/:/.test(p.meta.route || '') && !p.meta.from) say('app.yaml', p.id, 'its route has a part that varies (`:name`), so it names the element whose link reaches it: `from`');
        if (p.meta.from && !model.apps.some((x) => x.pages.some((q) => q !== p && page_elements(q).some((e) => e && e.id === p.meta.from)))) say('app.yaml', p.id, 'its `from`, `' + p.meta.from + '`, is not an element of another page');
        if (!p.body) continue;
        keys(p.file, p.id, p.body, 'page');
        const groups = p.body.groups || [];
        for (const g of groups) {
          if (!keys(p.file, (g && g.id) || p.id, g, 'group')) continue;
          if (!g.id || !g.label) say(p.file, g.id || p.id, 'a group needs an id and a label');
          else if (!page_elements(p).some((e) => e && e.group === g.id)) say(p.file, g.id, 'the group holds no element');
        }
        elements(p.file, p.body.elements, p.id, groups);
        for (const t of p.body.tabs || []) {
          if (!keys(p.file, (t && t.id) || p.id, t, 'tab')) continue;
          if (!t.id || !t.label) say(p.file, t.id || p.id, 'a tab needs an id and a label');
          surfaces(p.file, t.id || p.id, t);
          elements(p.file, t.elements, t.id || p.id, groups);
        }
      }
      for (const f of app.flows) {
        const w = f.value.workflow, file = f.file;
        if (!keys(file, w.id || '', w, 'workflow')) continue;
        if (!w.id) say(file, '', 'the workflow has no id');
        if (!KINDS.includes(w.kind)) say(file, w.id, 'its kind is one of ' + KINDS.join(', '));
        surfaces(file, w.id, w);
        if (w.kind === 'task') {
          const from = find(ix, app, w.from);
          if (!from || from.kind !== 'page') say(file, w.id, 'a task says the page it starts `from`');
        } else if (w.from !== undefined) say(file, w.id, 'only a task starts `from` a page');
        if (w.after !== undefined) { const before = find(ix, app, w.after); if (!before || before.kind !== 'flow') say(file, w.id, 'it comes `after` `' + w.after + '`, which is not a flow'); }
        const steps = Array.isArray(w.steps) ? w.steps : [];
        if (!steps.length) { say(file, w.id, 'the workflow has no steps'); continue; }
        steps.forEach((s, i) => {
          const at = 'step ' + (i + 1), acts = s && typeof s === 'object' ? Object.keys(s).filter((k) => k !== 'value') : [];
          if (acts.length !== 1 || !(acts[0] in ACTS)) return say(file, at, 'a step has one of ' + Object.keys(ACTS).join(', ') + (acts.length ? ', not ' + acts.join(' and ') : ''));
          const act = acts[0], row = find(ix, app, s[act]);
          if ((act === 'do') !== (w.kind === 'journey')) return say(file, at, w.kind === 'journey' ? 'a journey\'s steps are flows, each named with `do`' : '`do` names a flow, and belongs in a journey');
          if (!row) return say(file, at, '`' + s[act] + '` is not in the design' + (String(s[act]).includes('.') ? '' : ' of ' + app.id + ' (another application\'s thing is named with it, as myna.search)'));
          if (!ACTS[act].includes(row.type)) return say(file, at, 'a ' + row.type + ' is not something to `' + act + '`');
          if (row.kind === 'flow' && row.it === w) return say(file, at, 'a flow does not do itself');
          if (row.kind === 'flow') return;
          for (const sf of on_of(w)) if (!on_of(row.it).includes(sf)) say(file, at, '`' + s[act] + '` is not on ' + sf + ', where this flow runs');
        });
        const first = act_of(steps[0]), last = act_of(steps[steps.length - 1]);
        if (w.kind === 'reach') { const r = find(ix, app, steps[0][first]); if (first !== 'press' || !r || r.kind !== 'nav') say(file, w.id, 'a reach starts by pressing an entry of the navigation'); }
        if (w.kind !== 'journey' && last !== 'shows' && last !== 'changes') say(file, w.id, 'it ends with what should be true: a `shows` or a `changes`');
      }
    }
    return bad;
  }

  const api = { parse, emit, build, index, find, check, on_of, act_of, app_of, host_of, shell_elements, page_elements, page_groups, group_of, TYPES, SURFACES, ACTS, KINDS, INHERITS };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else window.LorySpec = api;
})();
