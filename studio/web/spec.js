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

  // What is read here is what the design package's own reader reads (lory/packages/design/yaml.co),
  // so a file means the same to the page and to Build.

  // a line without its comment: a `#` at its start or after a space, outside quotes. A quote opens
  // only where a value may begin (`begins`: at the line's start, after an item's dash or a key's
  // colon, and in a value on one line, `depth` brackets in, after a bracket, a comma or a colon): the
  // apostrophes of `Reader's choice # as asked` and `rock 'n roll # as asked` are letters of their
  // words. In "…" a \ takes the character after it along
  const gap = (c) => c === ' ' || c === '\t';
  function uncommented(s) {
    let q = '', prev = ' ', begins = true, depth = 0;
    for (let i = 0; i < s.length; i++) {
      const c = s[i];
      if (q) {
        if (q === '"' && c === '\\') i++;
        else if (c === q) { if (q === "'" && s[i + 1] === "'") i++; else q = ''; }
      } else if (begins && (c === '"' || c === "'")) { q = c; begins = false; }
      else if (c === '#' && gap(prev)) return s.slice(0, i);
      else if (begins && (c === '[' || c === '{')) depth++;
      else if (depth && (c === ']' || c === '}')) { depth--; begins = false; }
      else if (depth && (c === ',' || c === ':')) begins = true;
      else if (!gap(c)) begins = gap(s[i + 1]) && (c === ':' || (c === '-' && begins));
      prev = c;
    }
    return s;
  }

  // the words a plain value is read as nothing, yes or no, or a number by (YAML 1.2's core schema)
  const NOTHING = /^(null|Null|NULL|~)?$/;
  const YES = /^(true|True|TRUE)$/;
  const NO = /^(false|False|FALSE)$/;
  const NUMBER = /^[-+]?(\.\d+|\d+(\.\d*)?)([eE][-+]?\d+)?$/;
  const ESCAPED = { n: '\n', t: '\t', r: '\r' };
  // (a map's own key, whatever its name: `constructor` is a word like another, and `__proto__` a key it holds)
  const has = (m, k) => Object.prototype.hasOwnProperty.call(m, k);
  const give = (m, k, v) => { if (k === '__proto__') Object.defineProperty(m, k, { value: v, enumerable: true, configurable: true, writable: true }); else m[k] = v; };

  // (`kept`, where given, is told how each map and list on one line is written: `flow`)
  function scalar(s, n, kept) {
    s = s.trim();
    if (NOTHING.test(s)) return null;
    if (s[0] === '"' || s[0] === "'") {
      if (s.length < 2 || s[s.length - 1] !== s[0]) fail(n, 'a quoted word is not closed: ' + s);
      const body = s.slice(1, -1);
      return s[0] === '"' ? body.replace(/\\(["\\/ntr])/g, (m, c) => ESCAPED[c] || c) : body.replace(/''/g, "'");
    }
    if (s[0] === '[') {
      if (s[s.length - 1] !== ']') fail(n, 'a list on one line is not closed: ' + s);
      return flow(s, n, kept);
    }
    if (s[0] === '{') return flow(s, n, kept);
    if (s[0] === '&' || s[0] === '*' || s[0] === '|' || s[0] === '>' || s[0] === '!') fail(n, 'this part of YAML is not read here: ' + s);
    if (YES.test(s)) return true;
    if (NO.test(s)) return false;
    if (NUMBER.test(s)) return Number(s);
    return s;
  }

  // a flow value on one line: `{ a: b, c: [d, { e: f }] }`, quoted words kept whole. `kept`, where
  // given, is a Map told how each map and list here is written: {tight: no space inside its
  // brackets, keys: Map of a key to its `key: value`, or items: each one's words}
  function flow(text, n, kept) {
    let i = 0;
    const blank = () => { while (text[i] === ' ' || text[i] === '\t') i++; };
    // (a quoted word, to the quote that closes it: '' is a quote inside '…', a \ takes the
    // character after it along inside "…")
    function quoted() {
      const c = text[i];
      let j = i + 1;
      while (j < text.length) {
        if (c === '"' && text[j] === '\\') j += 2;
        else if (text[j] !== c) j++;
        else if (c === "'" && text[j + 1] === "'") j += 2;
        else break;
      }
      if (j >= text.length) fail(n, 'a quoted word is not closed: ' + text);
      const got = scalar(text.slice(i, j + 1), n);
      i = j + 1;
      return got;
    }
    function value(stops) {
      blank();
      const c = text[i];
      if (c === '{') {
        i++; const out = {}, keys = new Map(), tight = text[i] !== ' ';
        for (;;) {
          blank();
          if (text[i] === '}') { i++; if (kept) kept.set(out, { tight, keys }); return out; }
          const from = i, m = /^[\w-]+/.exec(text.slice(i));
          let k = '';
          if (text[i] === '"' || text[i] === "'") k = String(quoted());
          else if (m) { k = m[0]; i += k.length; }
          blank();
          if ((!m && i === from) || text[i] !== ':') fail(n, 'a `key: value` was expected in { }: ' + text);
          i++;
          if (has(out, k)) fail(n, '`' + k + '` is given twice');
          give(out, k, value(',}'));
          keys.set(k, text.slice(from, i).trim());
          blank();
          if (text[i] === ',') i++;
          else if (text[i] !== '}') fail(n, 'a map on one line is not closed: ' + text);
        }
      }
      if (c === '[') {
        i++; const out = [], items = [], tight = text[i] !== ' ';
        for (;;) {
          blank();
          if (text[i] === ']') { i++; if (kept) kept.set(out, { tight, items }); return out; }
          const from = i;
          out.push(value(',]'));
          items.push(text.slice(from, i).trim());
          blank();
          if (text[i] === ',') i++;
          else if (text[i] !== ']') fail(n, 'a list on one line is not closed: ' + text);
        }
      }
      if (c === '"' || c === "'") return quoted();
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

  const KEY = /^([\w-]+):(?:\s+([^]*))?$/;

  // (`keep`, where given, is told where each entry and item stands: keep.lines, the lines read,
  // keep.spans, for each map and list read in lines, {at: its indent, first, keys: Map, or items:
  // [from, to)}, and keep.flows, for each one on one line, how it is written: `flow`)
  function parse(text, keep) {
    const lines = [];
    // (nor is a byte-order mark, which some editors write before the first line, a part of it)
    String(text).replace(/^\uFEFF/, '').replace(/\r/g, '').split('\n').forEach((raw, i) => {
      if (/\t/.test(raw.match(/^\s*/)[0])) fail(i + 1, 'a tab indents this line: use spaces');
      const s = uncommented(raw).replace(/\s+$/, '');
      if (s.trim() === '' || s.trim() === '---') return;
      lines.push({ n: i + 1, indent: s.length - s.trimStart().length, s: s.trimStart() });
    });
    let at = 0;
    const spans = keep ? keep.spans : null, flows = keep ? keep.flows : null;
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
      const out = into || {}, where = { at: indent, first: at, keys: new Map() };
      while (at < lines.length && lines[at].indent === indent && !(lines[at].s.startsWith('- ') || lines[at].s === '-')) {
        const l = lines[at], m = KEY.exec(l.s), from = at;
        if (!m) fail(l.n, 'a `key: value` was expected, not: ' + l.s);
        if (has(out, m[1])) fail(l.n, '`' + m[1] + '` is given twice');
        at++;
        give(out, m[1], m[2] === undefined || m[2].trim() === '' ? nested(indent, l.n) : scalar(m[2], l.n, flows));
        where.keys.set(m[1], [from, at]);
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
          out.push(scalar(rest, l.n, flows));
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

  // a word plain where it is read back as itself, else in quotes: one a reader would take for
  // something else (nothing, yes or no, a number, a comment, a map's key: `Status:`), or that does
  // not stand on one line
  const quote = (s) => '"' + s.replace(/\\/g, '\\\\').replace(/"/g, '\\"').replace(/\n/g, '\\n').replace(/\r/g, '\\r').replace(/\t/g, '\\t') + '"';
  function word(v) {
    if (v === null || v === undefined) return '';
    if (v === true || v === false || typeof v === 'number') return String(v);
    const s = String(v);
    if (/^[\s\-?:,\[\]{}#&*!|>'"%@`]/.test(s) || /:\s|:$|\s#|\s$|[\n\r]/.test(s) || NOTHING.test(s) || YES.test(s) || NO.test(s) || NUMBER.test(s)) return quote(s);
    return s;
  }
  const plain = (v) => v === null || typeof v !== 'object';
  const short = (v) => Array.isArray(v) && v.every(plain);
  const keys_of = (m) => Object.keys(m).filter((k) => m[k] !== undefined);
  // (a value on one line, as a file writes a small map or list: `{ pick: exp-runs, rows: [1, 2] }`;
  // a word that holds , [ ] { }, or a quote where a value may start, is quoted there)
  const flat_word = (x) => { const w = word(x); return x === null || x === undefined ? 'null' : typeof x === 'string' && w === x && /[,\[\]{}]|\s["']/.test(x) ? quote(x) : w; };
  const flat_key = (k) => (/^[\w-]+$/.test(k) ? k : quote(k));
  const flat = (v) => (Array.isArray(v) ? '[' + v.map(flat).join(', ') + ']' : v !== null && typeof v === 'object' ? (keys_of(v).length ? '{ ' + keys_of(v).map((k) => flat_key(k) + ': ' + flat(v[k])).join(', ') + ' }' : '{}') : flat_word(v));

  // (a value's lines, pushed onto `out`: `put` a map or a list at `pad`, `entry` one key of a map)
  // (`custom`, where given, writes an entry's lines itself: (key, value, pad, lead) => lines)
  function writer(out, custom) {
    function entry(k, v, pad, lead) {
      if (custom) { out.push(...custom(k, v, pad, lead)); return; }
      const head = (lead === undefined ? pad : lead) + k + ':';
      if (plain(v)) out.push(head + (v === null || v === undefined ? '' : ' ' + word(v)));
      else if (short(v) || !keys_of(v).length) out.push(head + ' ' + flat(v));
      else { out.push(head); put(v, pad + '  '); }
    }
    function put(v, pad) {
      if (Array.isArray(v)) {
        for (const item of v) {
          if (plain(item)) out.push(pad + '- ' + word(item));
          else if (!keys_of(item).length) out.push(pad + '- ' + flat(item));
          else if (Array.isArray(item)) { out.push(pad + '-'); put(item, pad + '  '); }
          else keys_of(item).forEach((k, i) => entry(k, item[k], pad + '  ', i ? undefined : pad + '- '));
        }
      } else {
        for (const k of keys_of(v)) entry(k, v[k], pad);
      }
    }
    return { entry, put };
  }

  function emit(value, comment) {
    const out = comment ? comment.split('\n').map((c) => '# ' + c) : [];
    writer(out).put(value, '');
    return out.join('\n') + '\n';
  }

  const same = (x, y) => JSON.stringify(x) === JSON.stringify(y);
  const noted = (l) => /^\s*#/.test(l);
  // (the lines above each entry or item that stays, of `ups` those above each, `at` where one starts;
  // what stood further above one taken out, a heading of the ones after it, goes to the next that
  // stays, or to `left`, under the last)
  function headed(ups, at, stays) {
    const by = [];
    let left = [];
    ups.forEach((up, n) => {
      if (stays(n)) { by[n] = left.length && !left[left.length - 1].trim() && up.length && !up[0].trim() ? left.concat(up.slice(1)) : left.concat(up); left = []; return; }
      let j = up.length;
      while (j && noted(up[j - 1]) && up[j - 1].search(/\S/) <= at(n)) j--;
      if (up.slice(0, j).some(noted)) left = left.concat(up.slice(0, j));
    });
    return { by, left };
  }
  // (which of a list's items each one now was, -1 a new one: those alike at both ends of the list as
  // they stand, then one of the same value, else of the same id, else the one that stood between the
  // same neighbours, where most of it is as it was or no item was added or taken out, else one of
  // which most is as it was, wherever it stood. `one` tells an item that stood on one line)
  function found(o, v, one) {
    const from = v.map(() => -1), used = new Set(), was = o.map((x) => JSON.stringify(x)), now = v.map((x) => JSON.stringify(x));
    const take = (i, j) => { if (j >= 0 && j < o.length && !used.has(j)) { used.add(j); from[i] = j; } };
    const map = (x) => x !== null && typeof x === 'object' && !Array.isArray(x);
    const most = Math.min(o.length, v.length);
    let a = 0, b = 0;
    while (a < most && was[a] === now[a]) { take(a, a); a++; }
    while (b < most - a && was[o.length - 1 - b] === now[v.length - 1 - b]) { take(v.length - 1 - b, o.length - 1 - b); b++; }
    const left = new Map();
    was.forEach((t, n) => { if (!used.has(n)) left.set(t, (left.get(t) || []).concat(n)); });
    v.forEach((x, i) => { if (from[i] < 0 && (left.get(now[i]) || []).length) take(i, left.get(now[i]).shift()); });
    v.forEach((x, i) => { if (from[i] < 0 && map(x) && x.id !== undefined) take(i, o.findIndex((y, n) => !used.has(n) && map(y) && y.id === x.id)); });
    const most_of = (x, y) => map(x) && map(y) && Object.keys(x).filter((k) => same(x[k], y[k])).length * 2 >= Object.keys(x).length;
    const near = (x, y) => (map(x) && map(y) ? most_of(x, y) || (one(x) && x.id === undefined) || (o.length === v.length && same(Object.keys(x), Object.keys(y))) : plain(x) ? plain(y) : Array.isArray(x) && Array.isArray(y));
    const by = (i, j) => { if (from[i] < 0 && j >= 0 && j < o.length && !used.has(j) && near(o[j], v[i])) take(i, j); };
    v.forEach((x, i) => by(i, i ? from[i - 1] + (from[i - 1] < 0 ? -1 : 1) : 0));
    for (let i = v.length - 1; i >= 0; i--) by(i, i < v.length - 1 ? from[i + 1] - 1 : o.length - 1);
    v.forEach((x, i) => { if (from[i] < 0) take(i, o.findIndex((y, n) => !used.has(n) && most_of(y, x))); });
    return from;
  }
  // A file written again over the text it was read from: an entry or an item whose value is
  // unchanged keeps its own lines (its comments, its quotes, a map or a list on one line), a map
  // or a list that changed inside is written again entry by entry (a list's maps found again by
  // their `id`, else by where they stood), and only what changed is written as `emit` writes it, in
  // the order `value` has. One that stood on one line stands on one line again, what did not change
  // in it as it was written. The comments and blank lines above an entry stand with it: they go
  // where it goes, and a comment right above one taken out goes with it; the comment at the end of
  // a line that changed stays there. A key in the place of one taken out, its value as it was, is
  // that one renamed, and keeps its lines. The line ends are the file's own.
  // A file read and given back unchanged is the same text, byte for byte. A text that cannot be
  // read is not written over (it throws, as `parse`; null where the lines are written by `custom`).
  function rewrite(text, value, custom) {
    if (String(text)[0] === '\uFEFF') { const made = rewrite(text.slice(1), value, custom); return made === null ? null : text[0] + made; }
    const keep = { spans: new Map(), flows: new Map(), lines: [] };
    let old;
    try { old = parse(text, keep); } catch (e) { if (custom) return null; throw e; }
    const L = keep.lines, sp = keep.spans, flows = keep.flows;
    // (a file whose every line ends in \r\n is written so, a new line of it too)
    const end = /\r\n/.test(text) && !/(^|[^\r])\n/.test(text) ? '\r\n' : '\n';
    const raw = String(text).split(end), ends = raw[raw.length - 1] === '';
    if (ends) raw.pop();
    const out = [], w = writer(out, custom), pad = (n) => ' '.repeat(n);
    const line = (i) => (i < L.length ? L[i].n - 1 : raw.length);
    // (the lines above one that is read, up to the one read before it: blank ones and comments)
    const above = (i) => raw.slice(i ? L[i - 1].n : 0, line(i));
    const own = (span) => raw.slice(line(span[0]), L[span[1] - 1].n);
    const holds = (v) => v !== null && typeof v === 'object' && keys_of(v).length > 0;
    const alike = (x, y) => holds(x) && holds(y) && Array.isArray(x) === Array.isArray(y);
    // (the first one's stand under what holds it, and are written with that)
    const tops = (spans, stays) => headed(spans.map((span, n) => (n ? above(span[0]) : [])), (n) => raw[line(spans[n][0])].search(/\S/), stays);
    // (a value that changed on line `i`: `head` what its line starts with, up to the value, `made` its
    // lines as the writer writes them, the value after `skip` characters. The comment at the end of
    // the line stays; a word with a quote inside it, after a space or a comma, is quoted before one)
    function changed(i, o, v, head, made, skip) {
      const l = raw[line(i)], rest = l.slice(uncommented(l).trimEnd().length), tail = rest.includes('#') ? rest : /\r$/.test(rest) ? '\r' : '';
      const lead = head.replace(/[:-]$/, '$& ');
      let first = made[0];
      if (alike(o, v) && flows.has(o)) { first = lead + over(o, v); made = [first]; }
      else if (made.length === 1) first = (lead + first.slice(skip).trim()).trimEnd();
      if (tail && typeof v === 'string' && first === lead + v && /[\s,[{]["']/.test(v)) first = lead + quote(v);
      out.push(first + tail, ...made.slice(1));
    }
    // (a map or a list on one line written over the one it was)
    function over(o, v) {
      const t = flows.get(o);
      if (!t || !alike(o, v)) return flat(v);
      const from = t.items ? found(o, v, (x) => flows.has(x)) : null;
      const each = from ? v.map((x, i) => (from[i] < 0 ? flat(x) : same(o[from[i]], x) ? t.items[from[i]] : over(o[from[i]], x)))
        : [...keyed([...t.keys.keys()], o, v)].map(([k, g]) => (g === undefined ? flat_key(k) + ': ' + flat(v[k]) : g !== k ? flat_key(k) + t.keys.get(g).slice(written_key(g, t.keys.get(g))) : same(o[k], v[k]) ? t.keys.get(k) : flat_key(k) + ': ' + over(o[k], v[k])));
      const [open, shut] = from ? ['[', ']'] : ['{', '}'], in_by = t.tight ? '' : ' ';
      return open + in_by + each.join(', ') + in_by + shut;
    }
    // (which key of a map each one now was, undefined for a new one: itself, or the one taken out of the
    // place it stands in, where its value is as it was: that one renamed)
    function keyed(was, o, v) {
      const from = new Map();
      let last = -1;
      for (const k of keys_of(v)) {
        const next = was[last + 1], g = was.includes(k) ? k : last !== null && next !== undefined && v[next] === undefined && same(o[next], v[k]) ? next : undefined;
        from.set(k, g);
        last = g === undefined ? null : was.indexOf(g);
      }
      return from;
    }
    const written_key = (k, text) => (text.startsWith(k) ? k.length : text.indexOf(text[0], 1) + 1); // (its length: plain, or in quotes)
    // (a map or a list that changed, under `lead`, the dash of the item it is, where it is one)
    function again(o, v, lead) {
      const at = sp.get(o);
      if (Array.isArray(v)) return again_list(o, v, at);
      const was = [...at.keys.keys()], from = keyed(was, o, v), kept = [...from.values()], up = tops([...at.keys.values()], (n) => kept.includes(was[n]));
      keys_of(v).forEach((k, i) => {
        const g = from.get(k), span = at.keys.get(g), first = lead !== undefined && i === 0;
        if (!span) return w.entry(k, v[k], pad(at.at), first ? lead : undefined);
        out.push(...up.by[was.indexOf(g)]);
        // (its line, and the one its dash stands on where it is the item's first)
        const dashed = lead !== undefined && span[0] === at.first;
        const start = (l) => (first === dashed ? l.slice(0, at.at) : first ? lead : pad(at.at)) + l.slice(at.at);
        const inner = alike(o[k], v[k]) ? sp.get(o[k]) : undefined;
        if (g !== k) { const ls = own(span); out.push(start(ls[0].slice(0, at.at) + k + ls[0].slice(at.at + g.length)), ...ls.slice(1)); }
        else if (same(o[k], v[k])) { const ls = own(span); out.push(start(ls[0]), ...ls.slice(1)); }
        else if (inner) { out.push(start(raw[line(span[0])]), ...above(inner.first)); again(o[k], v[k]); }
        else {
          const made = [], l = raw[line(span[0])];
          writer(made, custom).entry(k, v[k], pad(at.at), first ? lead : undefined);
          changed(span[0], o[k], v[k], start(l.slice(0, at.at + /^[\w-]+:\s*/.exec(uncommented(l).trimEnd().slice(at.at))[0].length)), made, at.at + k.length + 1);
        }
      });
      out.push(...up.left);
    }
    function again_list(o, v, at) {
      const from = found(o, v, (x) => flows.has(x)), stay = new Set(from), up = tops(at.items, (n) => stay.has(n));
      // (the blank lines between two items stay between the two that stand there now)
      const top = from[0] > 0 && stay.has(0) ? up.by[from[0]] : [];
      let blank = 0;
      while (blank < top.length && !top[blank].trim()) blank++;
      if (blank) { up.by[0] = top.slice(0, blank).concat(up.by[0]); up.by[from[0]] = top.slice(blank); }
      v.forEach((item, i) => {
        const j = from[i];
        if (j < 0) return w.put([item], pad(at.at));
        const span = at.items[j], inner = alike(o[j], item) ? sp.get(o[j]) : undefined;
        out.push(...up.by[j]);
        if (same(o[j], item)) out.push(...own(span));
        else if (inner && inner.dash !== undefined) again(o[j], item, raw[line(span[0])].slice(0, inner.at));
        else if (inner) { out.push(raw[line(span[0])], ...above(inner.first)); again(o[j], item); }
        else {
          const made = [], l = raw[line(span[0])];
          writer(made, custom).put([item], pad(at.at));
          changed(span[0], o[j], item, l.slice(0, at.at + /^-\s*/.exec(uncommented(l).trimEnd().slice(at.at))[0].length), made, at.at + 2);
        }
      });
      out.push(...up.left);
    }
    // (a file that holds nothing yet but comments, or whose whole value is of another sort: what
    // stands above it stays)
    const whole = !alike(old, value) || Array.isArray(old) !== Array.isArray(value);
    out.push(...above(0));
    if (whole) { if (holds(value)) w.put(value, ''); }
    else { again(old, value); out.push(...raw.slice(L[L.length - 1].n)); }
    return out.join(end) + (ends || !raw.length || whole ? end : '');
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
      const had = model.faults.length;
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
      // (an application is known by its id, in this page and in what Save writes. Of two designs open
      // that say the same one, as a copy beside what it was copied from, the first is taken and the
      // other said: were both, the flows of the one would be shown, and written, in the other's place)
      const first = app_of(model, app.id);
      if (first) { model.faults.length = had; model.faults.push({ app: '', file: f.folder, at: '', says: 'it is not shown: its application is `' + app.id + '`, as that of ' + first.folder + ', open already, is; give one of the two another id' }); continue; }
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

  // ---- an id changed: every place of a definition that names it ----

  // (`was` made `now` at one key of a map, or in the list that stands there; true where it was there)
  function swapped(m, k, was, now) {
    if (!m || typeof m !== 'object' || !has(m, k)) return false;
    if (m[k] === was) { m[k] = now; return true; }
    if (!Array.isArray(m[k]) || !m[k].includes(was)) return false;
    m[k] = m[k].map((x) => (x === was ? now : x));
    return true;
  }
  const maps = (xs) => (Array.isArray(xs) ? xs.filter((x) => x && typeof x === 'object' && !Array.isArray(x)) : []);
  // (the names a take gives the flow: an element's, a press's, the tables' whose rows are picked)
  const TAKEN = ['element', 'press', 'row', 'rows', 'one-of'];

  // what a dialog's or a drawer's element holds is numbered after it, what it asks first, then its
  // buttons: the numbered names of an element, where a flow opens it, each with its new one
  function numbered(o, was, now) {
    const d = maps(o.does).find((x) => x.dialog === was || x.drawer === was);
    return d ? maps(d.asks).concat(maps(d.buttons)).map((x, i) => [was + '-' + (i + 1), now + '-' + (i + 1)]) : [];
  }

  // An element's id changed in a flow (`flow:` of its file), wherever the flow names it. True where it did.
  function element_renamed(o, was, now) {
    let hit = false;
    const swap = (m, ...ks) => { for (const k of ks) hit = swapped(m, k, was, now) || hit; };
    const taken = maps(o.takes).some((t) => TAKEN.some((k) => t[k] === was)), picked = maps(o.takes).some((t) => [t.row, t.rows, t['one-of']].includes(was));
    // (a list of what is handed, emptied or set may hold an output's name too: one the flow gives
    // itself, and takes no element of, is that output's)
    const mine = taken || !maps(o.gives).concat(maps(o.asks)).some((x) => x.id === was);
    for (const t of maps(o.takes)) swap(t, ...TAKEN, 'lets-go');
    for (const a of maps(o.asks)) {
      for (const w of maps((a.query || {}).where)) swap(w, 'is');
      for (const p of maps(a.again)) swap(p, 'press');
      if (mine) swap(a, 'with');
    }
    for (const d of maps(o.does)) {
      swap(d.trigger, 'press', 'change');
      swap(d, 'row', 'is', 'dialog', 'drawer');
      if (mine) swap(d, 'with', 'set', 'clears');
      for (const x of maps(d.with)) swap(x, 'input', 'is');
      for (const x of maps(d.fills)) swap(x, 'input');
      for (const x of maps(d.columns)) swap(x, 'is');
    }
    for (const s of maps(o.shows)) {
      swap(s, 'element');
      if (picked) swap(s, 'reads');
      swap(s.while, 'picked', 'unpicked', 'holds');
      swap((s.tiles || {}).drawn, 'bars', 'number', 'table');
      swap(s.cells, 'editor');
      swap((s.cells || {}).drawn, 'status', 'editing', 'source', 'output');
    }
    for (const s of maps(o.steps)) swap(s, act_of(s));
    swap(o.starts, 'while');
    return hit;
  }

  // An output's id changed in a flow that names it: the one that gives it (`gives`), one that takes it
  // from that flow, or one of its page that asks it again.
  function output_renamed(o, was, now, giver) {
    let hit = false;
    const swap = (m, ...ks) => { for (const k of ks) hit = swapped(m, k, was, now) || hit; };
    const picked = maps(o.takes).some((t) => [t.row, t.rows, t['one-of']].includes(was)), element = maps(o.takes).some((t) => t.element === was || t.press === was);
    for (const t of maps(o.takes)) if (t.flow === giver) swap(t, 'output');
    if (o.id === giver) for (const x of maps(o.asks).concat(maps(o.gives))) swap(x, 'id');
    for (const a of maps(o.asks)) {
      swap(a.query, 'output');
      swap(a.combine, 'of');
      for (const x of maps((a.combine || {})['same-name'])) swap(x, 'from');
      if (!element) swap(a, 'with');
    }
    for (const d of maps(o.does)) {
      swap(d, 'gives', 'again');
      swap(d.at, 'reads');
      for (const x of maps(d.with)) swap(x, 'reads');
      if (!element && !picked) swap(d, 'with', 'set', 'clears');
    }
    for (const s of maps(o.shows)) {
      if (!picked) swap(s, 'reads');
      swap(s.while, 'rows', 'no-rows');
      swap(s.ends, 'reads');
      swap(s.chart, 'marks');
      swap(s.tiles, 'bars', 'cells');
    }
    return hit;
  }

  // An element's or an output's id changed on a page (`page:` of its file): a group shown while
  // something holds, one with its columns read from an output, a button of a toolbar, the buttons a
  // code editor's keys press.
  function page_renamed(body, kind, was, now) {
    let hit = false;
    const swap = (m, ...ks) => { for (const k of ks) hit = swapped(m, k, was, now) || hit; };
    for (const g of maps((body || {}).groups)) {
      if (kind === 'element') swap(g.while, 'picked', 'unpicked', 'holds');
      else { swap(g.while, 'rows', 'no-rows'); swap(g.across, 'reads'); }
    }
    if (kind === 'element') for (const e of page_elements({ body: body || {} })) { swap(e, 'group'); if (e && e.type === 'code-editor') swap(e.look, 'save', 'run', 'whole'); }
    return hit;
  }

  // An element's id changed where app.yaml's pages name it: the link a page is reached by, and what
  // is picked and pressed on the way.
  function entry_renamed(meta, was, now) {
    const a = swapped(meta, 'from', was, now), b = swapped((meta || {}).reach, 'pick', was, now), c = swapped((meta || {}).reach, 'press', was, now);
    return a || b || c;
  }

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

  const api = { parse, emit, rewrite, headed, found, build, index, find, check, numbered, element_renamed, output_renamed, page_renamed, entry_renamed, parts_of, part_drawing, types_of, on_of, act_of, app_of, host_of, shell_elements, page_elements, page_groups, group_of, SURFACES, KINDS, UNKITTED };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else window.LorySpec = api;
})();
