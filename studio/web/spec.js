// Lory Studio: an app's design and its flows, read from YAML and checked.
//
// An application's design is a folder: app.yaml (what it is, the group its
// pages make in the navigation, its pages, and for a shell the frame's own
// elements), pages/ID.yaml (a page's tabs and elements) and flows/**.yaml (a
// workflow each). In a definition (`design/`, Lory's design package's) the
// workflows are journeys/**.yaml, and app.yaml says what the app's manifest
// says too (its pages' dashboards, programs, jobs, settings): read and kept,
// not drawn here. An app shown inside another names it as its host, and the
// host's frame is drawn around its pages. The files are a small part of
// YAML: maps, lists, plain and quoted words, true/false, numbers, [a, b] and
// { a: b } on a line, # comments. A definition Build reads (the designer
// trial's) also holds flows/ (`flow:`), data.yaml (`tables:`) and samples/
// (`samples:`, `inputs:`): read, and left to Build's checker.
//
//   LorySpec.parse(text)          the value a file holds (throws with a line)
//   LorySpec.emit(value)          the file's text for a value
//   LorySpec.rewrite(text, value) the file's text for a value, the lines of `text` kept where unchanged
//   LorySpec.build(folders)       the applications of [{at, folder, files}]
//   LorySpec.index(model)         every thing they name, by `app.id`
//   LorySpec.find(ix, app, ref)   what a flow's step names, from an app
//   LorySpec.check(model)         what is wrong, as [{app, file, at, says}]: of a design in the
//                                 older form, and of what is typed and not saved yet (a saved
//                                 definition's faults are the design package's, /flow/describe)
//   LorySpec.types_of(app)        the kinds of element an app's pages may hold
//   LorySpec.part_drawing(app, t) the kit's component that draws a kind (null where none does)
//   LorySpec.SURFACES, KINDS, UNKITTED
//
// What a kind of element is (its label, its role, what it holds or shows,
// its looks and their choices, its sample) is the kit's: each component's
// manifest (lory/packages/kit/manifests/*.yaml), which the helper serves
// beside a design (`kit` in /spec/all) and `build` reads into each app's
// `kit`. Nothing of it is listed here, so a manifest added to the kit is in
// the designer with no change to this file.
(() => {
  const SURFACES = ['web', 'mobile', 'vr', 'ar'];
  // the kinds a page may name that a kit may have no manifest for: words, and a chart (Lory's kit has
  // one, manifests/chart.yaml; a kit without it still takes a chart, which Kite draws)
  const UNKITTED = ['text', 'chart'];
  // how a step is done to a kind: pressed, picked, typed into (no manifest says whether an input is
  // typed or picked); a step that sees, `shows` or `changes`, may name any kind, `shows` a group too
  const ACTS = {
    press: ['button', 'checkbox', 'nav', 'tab'],
    pick: ['datepicker', 'timepicker', 'select', 'list', 'checkbox', 'toggle', 'slider', 'radio', 'tabs', 'pagination', 'table'],
    enter: ['textfield', 'number'],
    shows: 'any kind, or a group',
    changes: 'any kind',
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
      return flow(s, n);
    }
    if (s[0] === '{') return flow(s, n);
    if (s[0] === '&' || s[0] === '*' || s[0] === '|' || s[0] === '>' || s[0] === '!') fail(n, 'this part of YAML is not read here: ' + s);
    if (s === 'true') return true;
    if (s === 'false') return false;
    if (/^-?\d+(\.\d+)?$/.test(s)) return Number(s);
    return s;
  }

  // a flow value on one line: `{ a: b, c: [d, { e: f }] }`, quoted words kept whole
  function flow(text, n) {
    let i = 0;
    const blank = () => { while (i < text.length && text[i] === ' ') i++; };
    function value(stops) {
      blank();
      const c = text[i];
      if (c === '{') {
        i++; const out = {};
        for (;;) {
          blank();
          if (text[i] === '}') { i++; return out; }
          const m = /^([A-Za-z_][\w-]*):(\s|(?=[,}\]]))/.exec(text.slice(i));
          if (!m) fail(n, 'a `key: value` was expected in { }: ' + text);
          i += m[0].length;
          if (m[1] in out) fail(n, '`' + m[1] + '` is given twice');
          out[m[1]] = value(',}');
          blank();
          if (text[i] === ',') i++;
          else if (text[i] !== '}') fail(n, 'a map on one line is not closed: ' + text);
        }
      }
      if (c === '[') {
        i++; const out = [];
        for (;;) {
          blank();
          if (text[i] === ']') { i++; return out; }
          out.push(value(',]'));
          blank();
          if (text[i] === ',') i++;
          else if (text[i] !== ']') fail(n, 'a list on one line is not closed: ' + text);
        }
      }
      if (c === '"' || c === "'") {
        let j = i + 1;
        while (j < text.length && !(text[j] === c && !(c === "'" && text[j + 1] === "'") && !(c === '"' && text[j - 1] === '\\'))) j += text[j] === "'" && c === "'" ? 2 : 1;
        if (j >= text.length) fail(n, 'a quoted word is not closed: ' + text);
        const got = scalar(text.slice(i, j + 1), n);
        i = j + 1;
        return got;
      }
      let j = i;
      while (j < text.length && !stops.includes(text[j])) j++;
      const got = scalar(text.slice(i, j), n);
      i = j;
      return got;
    }
    const got = value('');
    blank();
    if (i < text.length) fail(n, 'this is not read after a value on one line: ' + text.slice(i));
    return got;
  }

  const KEY = /^([A-Za-z_][\w-]*):(?:\s+(.*))?$/;

  // (`keep`, where given, is told where each entry and item stands: keep.lines, the lines read,
  // and keep.spans, for each map and list read, {at: its indent, first, keys or items: [from, to)})
  function parse(text, keep) {
    const lines = [];
    String(text).split(/\r?\n/).forEach((raw, i) => {
      if (/\t/.test(raw.match(/^\s*/)[0])) fail(i + 1, 'a tab indents this line: use spaces');
      const s = uncommented(raw).replace(/\s+$/, '');
      if (s.trim() === '' || s.trim() === '---') return;
      lines.push({ n: i + 1, indent: s.length - s.trimStart().length, s: s.trimStart() });
    });
    let at = 0;
    const spans = keep ? keep.spans : null;
    if (keep) keep.lines = lines;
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
      const out = into || {}, where = { at: indent, first: at, keys: {} };
      while (at < lines.length && lines[at].indent === indent && !(lines[at].s.startsWith('- ') || lines[at].s === '-')) {
        const l = lines[at], m = KEY.exec(l.s), from = at;
        if (!m) fail(l.n, 'a `key: value` was expected, not: ' + l.s);
        if (m[1] in out) fail(l.n, '`' + m[1] + '` is given twice');
        at++;
        out[m[1]] = m[2] === undefined || m[2].trim() === '' ? nested(indent, l.n) : scalar(m[2], l.n);
        where.keys[m[1]] = [from, at];
      }
      if (spans) spans.set(out, where);
      if (at < lines.length && lines[at].indent > indent) fail(lines[at].n, 'this line is indented further than what it follows');
      return out;
    }
    function list(indent) {
      const out = [], where = { at: indent, first: at, items: [] };
      while (at < lines.length && lines[at].indent === indent && (lines[at].s.startsWith('- ') || lines[at].s === '-')) {
        const l = lines[at], rest = l.s === '-' ? '' : l.s.slice(2).trimStart(), from = at;
        const inner = indent + (l.s.length - rest.length);
        if (rest === '') {
          at++;
          out.push(at < lines.length && lines[at].indent > indent ? block(lines[at].indent) : null);
        } else if (KEY.test(rest)) {
          // (an item that is a map: its first key sits on the dash's line)
          lines[at] = { n: l.n, indent: inner, s: rest };
          const item = map(inner);
          if (spans) spans.get(item).dash = indent;
          out.push(item);
        } else {
          at++;
          out.push(scalar(rest, l.n));
        }
        where.items.push([from, at]);
      }
      if (spans) spans.set(out, where);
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
  // (a value on one line, as a file writes a small map or list: `{ pick: exp-runs, rows: [1, 2] }`;
  // a word that holds , [ ] { } is quoted there)
  const flat_word = (x) => { const w = word(x); return typeof x === 'string' && w === x && /[,\[\]{}]/.test(x) ? '"' + x.replace(/\\/g, '\\\\').replace(/"/g, '\\"') + '"' : w; };
  const flat = (v) => (Array.isArray(v) ? '[' + v.map(flat).join(', ') + ']' : v !== null && typeof v === 'object' ? (Object.keys(v).some((k) => v[k] !== undefined) ? '{ ' + Object.keys(v).filter((k) => v[k] !== undefined).map((k) => k + ': ' + flat(v[k])).join(', ') + ' }' : '{}') : flat_word(v));

  // (a value's lines, pushed onto `out`: `put` a map or a list at `pad`, `entry` one key of a map)
  // (`custom`, where given, writes an entry's lines itself: (key, value, pad, lead) => lines)
  function writer(out, custom) {
    function entry(k, v, pad, lead) {
      if (custom) { out.push(...custom(k, v, pad, lead)); return; }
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
    return { entry, put };
  }

  function emit(value, comment) {
    const out = comment ? comment.split('\n').map((c) => '# ' + c) : [];
    writer(out).put(value, '');
    return out.join('\n') + '\n';
  }

  // A file written again over the text it was read from: an entry or an item whose value is
  // unchanged keeps its own lines (its comments, its quotes, a map or a list on one line), a map
  // or a list that changed inside is written again entry by entry (a list's maps found again by
  // their `id`), and only what changed is written as `emit` writes it, in the order `value` has.
  // A file read and given back unchanged is the same text, byte for byte.
  const same = (x, y) => JSON.stringify(x) === JSON.stringify(y);
  function rewrite(text, value, custom) {
    const keep = { spans: new Map(), lines: [] };
    let old;
    try { old = parse(text, keep); } catch (e) { return custom ? null : emit(value); }
    const L = keep.lines, sp = keep.spans, raw = String(text).split('\n');
    if (!old || typeof old !== 'object' || !sp.has(old)) return custom ? null : emit(value);
    const ends = raw[raw.length - 1] === '';
    if (ends) raw.pop();
    const out = [], w = writer(out, custom), pad = (n) => ' '.repeat(n);
    const line = (i) => (i < L.length ? L[i].n - 1 : raw.length);
    const cut = (span) => out.push(...raw.slice(line(span[0]), line(span[1])));
    const block = (v) => v !== null && typeof v === 'object' && !short(v);
    function again(o, v, lead) {
      const at = sp.get(o);
      if (Array.isArray(v)) return again_list(o, v, at);
      const was = Object.keys(at.keys), keys = Object.keys(v).filter((k) => v[k] !== undefined);
      keys.forEach((k, i) => {
        const span = at.keys[k], first = lead !== undefined && i === 0;
        // (a key's own lines are kept only where it stands first in a list's item as it did)
        const fits = span && (lead === undefined || first === (was[0] === k));
        const inner = fits && block(o[k]) && block(v[k]) && Array.isArray(o[k]) === Array.isArray(v[k]) ? sp.get(o[k]) : null;
        if (fits && same(o[k], v[k])) cut(span);
        else if (inner) { out.push(...raw.slice(line(span[0]), line(inner.first))); again(o[k], v[k]); }
        // (a map or a list the file wrote on one line, changed: on one line again, as the file had it)
        else if (fits && v[k] !== null && typeof v[k] === 'object' && new RegExp('^\\s*(- )?' + k.replace(/[-]/g, '\\-') + ':\\s*[\\[{].*[\\]}]\\s*(#.*)?$').test(raw[line(span[0])] || '')) out.push((first ? lead : pad(at.at)) + k + ': ' + flat(v[k]));
        else w.entry(k, v[k], pad(at.at), first ? lead : undefined);
      });
    }
    function again_list(o, v, at) {
      const used = new Set();
      for (const item of v) {
        let j = o.findIndex((x, n) => !used.has(n) && same(x, item));
        if (j >= 0) { used.add(j); cut(at.items[j]); continue; }
        const id = item && typeof item === 'object' && !Array.isArray(item) ? item.id : undefined;
        j = id === undefined ? -1 : o.findIndex((x, n) => !used.has(n) && x && typeof x === 'object' && !Array.isArray(x) && x.id === id);
        const inner = j >= 0 ? sp.get(o[j]) : null;
        if (inner && inner.dash !== undefined) { used.add(j); again(o[j], item, pad(inner.dash) + '-' + pad(inner.at - inner.dash - 1)); }
        else w.put([item], pad(at.at));
      }
    }
    out.push(...raw.slice(0, line(0)));
    again(old, value);
    return out.join('\n') + (ends || !raw.length ? '\n' : '');
  }

  // ---- the kit: its components, each read from its manifest ----

  const words_of = (l) => (Array.isArray(l) ? l.filter((x) => x !== null && x !== undefined).map(String) : []);
  // a component as its manifest says it: what the palette and the property panel show of it. A look
  // is `built` where its manifest gives each choice its line (`page:`), or says Build writes it itself
  // (`built: true`, a weight's class, a group's grid), as the design package says Build writes it;
  // the comment the file starts with says what the component is
  function part(c, about) {
    const looks = (Array.isArray(c.looks) ? c.looks : []).filter((lk) => lk && typeof lk === 'object' && lk.id).map((lk) => ({
      id: String(lk.id), label: String(lk.label || lk.id), default: lk.default === undefined || lk.default === null ? '' : String(lk.default),
      options: words_of(lk.options), needs_icon: words_of(lk['needs-icon']), icons: words_of(lk.icons),
      built: lk.built === true || !!(lk.page && typeof lk.page === 'object' && Object.keys(lk.page).length),
    }));
    const id = String(c.id);
    return {
      id, label: String(c.label || id), draws: String(c.draws || id), role: String(c.role || ''), holds: String(c.holds || ''), shows: String(c.shows || ''),
      writer: String(c.writer || ''), picks_row: c['picks-row'] === true, asks_first: !!c['asks-first'], shuts: !!c.shuts,
      states: words_of(c.states), sample: c.sample && typeof c.sample === 'object' && !Array.isArray(c.sample) ? c.sample : {},
      forms: c.forms && typeof c.forms === 'object' ? c.forms : {}, looks, about,
    };
  }

  // the kit's components from its manifests ({name: text}, as the helper serves them), in the
  // order of their files' names, and what could not be read
  function kit(files) {
    const parts = [], faults = [];
    for (const name of Object.keys(files || {}).sort()) {
      const text = String(files[name] || ''), file = 'manifests/' + name;
      let v;
      try { v = parse(text); } catch (e) { faults.push({ file, says: e.message }); continue; }
      const c = v && v.component;
      if (!c || typeof c !== 'object' || !c.id) { faults.push({ file, says: 'a manifest is a `component:` with an id' }); continue; }
      const lead = text.split('\n'), n = lead.findIndex((l) => !/^\s*#/.test(l));
      const about = lead.slice(0, n < 0 ? lead.length : n).map((l) => l.replace(/^\s*# ?/, '')).join(' ').replace(/\s+/g, ' ').trim();
      parts.push(part(c, about));
    }
    return { parts, faults };
  }

  // an app's components (none where no kit was read beside its design)
  const parts_of = (app) => (app && app.kit ? app.kit.parts : []);
  // the kit's component that draws a kind of element
  const part_drawing = (app, type) => parts_of(app).find((p) => p.draws === type) || null;
  // the kinds of element an app's pages may hold: what the kit's components draw (a section is a
  // page's group, not an element), and the kinds no manifest covers yet
  const types_of = (app) => {
    const out = parts_of(app).filter((p) => p.draws !== 'group').map((p) => p.draws);
    for (const t of UNKITTED) if (!out.includes(t)) out.push(t);
    return out;
  };

  // ---- the applications ----

  // the applications of some folders: [{at, folder, files: {name: text}, kit: {folder, files}}]
  // (an app's `kit` is null where its folder came with none: its kinds and looks are not checked)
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
        at: f.at, folder: f.folder, raw: raw || { application: a }, text: raw ? f.files['app.yaml'] : undefined, id: a.id || 'app' + f.at, name: a.name || a.id || '', type: a.type || 'app',
        lead: lead.slice(0, lead.findIndex((l) => !l.startsWith('#'))).map((l) => l.replace(/^# ?/, '')).join('\n'),
        pages: [], flows: [],
        // (where a new workflow's file goes: journeys/ in a definition, flows/ in a spec/)
        journeys: /(^|\/)design\/?$/.test(f.folder || '') || Object.keys(f.files).some((n) => n.startsWith('journeys/')) ? 'journeys/' : 'flows/',
      };
      if (!raw) model.faults.push({ app: app.id, file: 'app.yaml', at: '', says: 'the folder has no app.yaml' });
      app.kit = null;
      if (f.kit && f.kit.files && Object.keys(f.kit.files).length) {
        const k = kit(f.kit.files);
        app.kit = { folder: f.kit.folder || '', parts: k.parts };
        for (const x of k.faults) model.faults.push({ app: app.id, file: (f.kit.folder ? f.kit.folder + '/' : 'kit/') + x.file, at: '', says: x.says });
      }
      for (const p of a.pages || []) if (p && p.id) app.pages.push({ meta: p, id: p.id, file: 'pages/' + p.id + '.yaml', body: null });
      for (const name of Object.keys(f.files).sort()) {
        if (name === 'app.yaml') continue;
        // (a definition in the new form: its flows (`flow:`), journeys (`journey:`), data.yaml and its
        // samples are read by the helper's one reader, /flow/describe (flow.js), not here; its app.yaml
        // and pages are)
        const text = String(f.files[name] || '');
        if (name === 'data.yaml' || (name.startsWith('flows/') && /^flow:/m.test(text))) { app.newform = true; continue; }
        if (name.startsWith('journeys/') && /^journey:/m.test(text)) continue;
        if (name.startsWith('samples/') && !/^sample:/m.test(text)) continue;
        const v = read(name);
        if (!v) continue;
        if (name.startsWith('pages/') && v.page) {
          const page = app.pages.find((x) => x.id === v.page.id);
          // (and its text as read: written again, what did not change keeps its lines, `rewrite`)
          if (page) { page.body = v.page; page.file = name; page.text = text; }
          else model.faults.push({ app: app.id, file: name, at: v.page.id || '', says: 'app.yaml lists no page `' + v.page.id + '`' });
        } else if (v.workflow) app.flows.push({ file: name, value: v });
        // (Build's definition: its flows, its tables and their samples, what a test enters, and real
        // figures a chart is drawn with: the reader's, /flow/describe, never checked here)
        else if (!(v.flow || v.tables || v.inputs || (name.startsWith('samples/') && (v.samples || (v.sample && v.sample.id))))) model.faults.push({ app: app.id, file: name, at: '', says: 'the file is neither a `page:` in pages/ nor a `workflow:`' });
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

  const DEVICE_TYPES = ['web', 'phone', 'vr', 'ar'];
  const KEYS = {
    application: ['id', 'name', 'type', 'status', 'host', 'services', 'devices', 'navigation', 'pages', 'about', 'serve', 'data', 'programs', 'dashboards', 'jobs', 'settings', 'when-refused'],
    host: ['application', 'shell', 'inherit'],
    listed: ['id', 'label', 'route', 'nav', 'from', 'reach', 'on', 'by-hand', 'hand-note', 'dashboard', 'program', 'about', 'every', 'params', 'tiles', 'may-see'],
    page: ['id', 'groups', 'tabs', 'elements', 'seeds'],
    group: ['id', 'label', 'layer', 'in', 'look', 'while', 'across'],
    tab: ['id', 'label', 'elements', 'on'],
    element: ['id', 'type', 'label', 'group', 'required', 'primary', 'on', 'place', 'chart', 'caption', 'order', 'look', 'tip'],
    chart: ['sample', 'candles', 'lines', 'panes', 'ladder', 'marks', 'controls', 'depth', 'depth-samples'],
    workflow: ['id', 'kind', 'label', 'from', 'after', 'on', 'steps'],
    reach: ['pick', 'rows', 'press'],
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
        if (kind === 'element' && it.look !== undefined) looked(file, at, it);
        // (a group's look, as the kit's group.yaml declares its looks: a grid, its buttons at the end)
        if (kind === 'group' && it.look !== undefined) looked(file, at, Object.assign({}, it, { type: 'group' }));
        return true;
      };
      // (a look picked: a map of a look of the type to its choice, and the icon a choice needs)
      // (as the kit's manifest of its kind declares its looks)
      const looked = (file, at, it) => {
        if (!app.kit) return;
        const part = part_drawing(app, it.type), kinds = part ? part.looks : [];
        if (!kinds.length) return say(file, at, 'a ' + it.type + ' has no look to pick: `look` is for ' + parts_of(app).filter((p) => p.looks.length).map((p) => p.draws).join(', '));
        const lk = it.look;
        if (!lk || typeof lk !== 'object' || Array.isArray(lk)) return say(file, at, '`look` is a map, as { shows: icon, icon: refresh }');
        // (a code editor's keys are the ids of buttons it presses: save, run and whole, no look)
        const icons = kinds.flatMap((k) => k.icons), names = kinds.map((k) => k.id).concat(icons.length ? ['icon'] : []).concat(part.writer === 'code-editor' ? ['save', 'run', 'whole'] : []);
        for (const k of Object.keys(lk)) if (!names.includes(k)) say(file, at, '`' + k + '` is not a look of a ' + it.type + ' (' + names.join(', ') + ')');
        let needs = false;
        for (const kind of kinds) {
          const k = kind.id;
          if (lk[k] === undefined) continue;
          if (!kind.options.includes(String(lk[k]))) say(file, at, 'it ' + k + ' `' + lk[k] + '`: a ' + it.type + ' ' + k + ' one of ' + kind.options.join(', '));
          else if (kind.needs_icon.includes(String(lk[k]))) { needs = true; if (!lk.icon) say(file, at, 'it ' + k + ' ' + lk[k] + ', and its look names no icon: { ' + k + ': ' + lk[k] + ', icon: a name }'); }
        }
        if (lk.icon !== undefined && names.includes('icon')) {
          if (!icons.includes(lk.icon)) say(file, at, '`' + lk.icon + '` is not an icon of Crow\'s set (' + icons.slice(0, 8).join(', ') + ' …)');
          else if (!needs) say(file, at, 'it names the icon ' + lk.icon + ', and shows no icon: shows icon or both');
        }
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
          // (or, for a button, a toolbar of the page: it stands in the toolbar)
          const bar = (list || []).find((t) => t && t.type === 'toolbar' && t.id === e.group);
          if (bar && e.type !== 'button') say(file, at, '`' + e.id + '` is in the toolbar `' + e.group + '`, and only a button stands in a toolbar');
          if (e.group !== undefined && !bar && !(groups || []).some((g) => g && g.id === e.group)) say(file, at, groups ? '`' + e.group + '` is not the id of a group of this page (its `groups:` list each group\'s id and label)' : 'only a page\'s elements are in a group');
          if (!e.id) say(file, where, 'an element has no id');
          if (!e.label) say(file, at, 'the element has no label');
          if (app.kit && !types_of(app).includes(e.type)) say(file, at, '`' + e.type + '` is not a kind the kit draws (' + types_of(app).join(', ') + ')');
          surfaces(file, at, e);
        }
      };
      const a = app.raw.application || {};
      if (!app.kit) say('app.yaml', '', 'no kit\'s manifests were read beside this design: its elements\' kinds and looks are not checked');
      keys('app.yaml', app.id, a, 'application');
      if (!a.id) say('app.yaml', '', 'the application has no id');
      if (a.host) {
        keys('app.yaml', 'host', a.host, 'host');
        const h = app_of(model, a.host.application);
        if (!h) say('app.yaml', 'host', 'its host `' + a.host.application + '` is not one of the designs open');
        else if (h.type !== 'shell') say('app.yaml', 'host', 'its host `' + h.id + '` is not a shell');
        for (const i of a.host.inherit || []) if (!INHERITS.includes(i)) say('app.yaml', 'host', '`' + i + '` is not something a host gives (' + INHERITS.join(', ') + ')');
      } else if (app.type !== 'shell' && a.type !== 'app') say('app.yaml', app.id, 'an app that is not a shell names its `host`, or stands alone (`type: app`)');
      // (the device types it is made for: app.yaml's words, as the design package reads them)
      if (a.devices !== undefined) {
        if (!Array.isArray(a.devices) || !a.devices.length) say('app.yaml', app.id, '`devices` lists the device types the app is made for, as [web, phone, vr, ar]');
        else for (const d of a.devices) if (!DEVICE_TYPES.includes(d)) say('app.yaml', app.id, '`' + d + '` is not a device type (' + DEVICE_TYPES.join(', ') + ')');
      }
      elements('app.yaml', shell_elements(app), 'shell');
      for (const p of app.pages) {
        keys('app.yaml', p.id, p.meta, 'listed');
        if (!p.meta.label) say('app.yaml', p.id, 'the page has no label');
        surfaces('app.yaml', p.id, p.meta);
        // (a page with no address of its own, `route: /runs/:run`, is reached by a link in an element of another page: `from`;
        // in a definition a flow takes the name (`{ address: run }`) and a go hands it, which the design package checks)
        // (or by rows of a table of another page picked and a button pressed, as a reader reaches it: `reach`)
        if (/\/:/.test(p.meta.route || '') && !p.meta.from && !p.meta.reach && !app.newform) say('app.yaml', p.id, 'its route has a part that varies (`:name`), so it names how a reader reaches it: the element whose link does (`from`), or the table whose rows are picked and the button then pressed (`reach: { pick, rows, press }`)');
        if (p.meta.reach !== undefined) {
          const r = p.meta.reach, held = (id) => model.apps.some((x) => x.pages.some((q) => q !== p && page_elements(q).some((e) => e && e.id === id)));
          if (!r || typeof r !== 'object' || Array.isArray(r) || !r.pick) say('app.yaml', p.id, '`reach` names the table of another page whose rows a reader picks (`pick`), the rows (`rows`, 1 the first) and the button then pressed (`press`; none where the row\'s own link opens the page)');
          else {
            keys('app.yaml', p.id, r, 'reach');
            for (const w of ['pick', 'press']) if (r[w] && !held(r[w])) say('app.yaml', p.id, 'its `reach` names `' + r[w] + '` to ' + w + ', which is not an element of another page');
            if (r.rows !== undefined && (!Array.isArray(r.rows) || !r.rows.length || !r.rows.every((n) => Number.isInteger(n) && n > 0))) say('app.yaml', p.id, 'its `reach` lists the rows picked as whole numbers, 1 the first: `rows: [1, 2]`');
          }
        }
        if (p.meta.from && !model.apps.some((x) => x.pages.some((q) => q !== p && page_elements(q).some((e) => e && e.id === p.meta.from)))) say('app.yaml', p.id, 'its `from`, `' + p.meta.from + '`, is not an element of another page');
        if (!p.body) continue;
        keys(p.file, p.id, p.body, 'page');
        const groups = p.body.groups || [];
        for (const g of groups) {
          if (!keys(p.file, (g && g.id) || p.id, g, 'group')) continue;
          if (!g.id || !g.label) say(p.file, g.id || p.id, 'a group needs an id and a label');
          // (a page with no element yet, as a new project's first one, holds its sections empty)
          else if (page_elements(p).length && !page_elements(p).some((e) => e && e.group === g.id)) say(p.file, g.id, 'the group holds no element');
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
          const fits = act === 'shows' ? [...types_of(app), 'group'] : act === 'changes' ? types_of(app) : ACTS[act];
          if (!fits.includes(row.type) && (app.kit || (act !== 'shows' && act !== 'changes'))) return say(file, at, 'a ' + row.type + ' is not something to `' + act + '`');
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

  const api = { parse, emit, rewrite, build, index, find, check, parts_of, part_drawing, types_of, on_of, act_of, app_of, host_of, shell_elements, page_elements, page_groups, group_of, SURFACES, KINDS, UNKITTED };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else window.LorySpec = api;
})();
