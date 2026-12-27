// Lory Studio's Design page: the flow view, for a definition in the new form.
//
// A definition in the new form is a design folder with data.yaml and flows
// whose root is `flow:` (what a reader does, end to end: what it takes, what
// it asks of a table or does in custom code, what it gives, where that is
// shown, and its steps). spec.js still reads app.yaml and pages/*.yaml, so
// the structure stays as it is; the flows, the tables
// and the samples are read through the helper's one reader (`/flow/describe`)
// and written back here, in the form the definition's own files use.
//
// The graph of a flow is worked out from the flow each time it is drawn (the
// same way the reader works it out: `cards` and `links`), laid out left to
// right by what feeds what, and never kept. Under it, the card chosen is
// edited in its panel; Build, Try, Run and the steps ask the helper.
//
// Loaded before page.js; it uses that page's own names (st, helper, draw,
// open_page, slug, app_now, show, key_of, device_frames, S, $) only when it
// is called.
(() => {
  const F = {
    apps: {},          // app id -> {at, desc, flows: [{id, file, o, lead}], inputs, lead: {file: text}, build, run, tests, state}
    open: '',          // 'app::flow' of the flow open
    mode: 'page',      // page (the page running), flow (graph and panel), run (graph and the app), new (the new flow form)
    sel: '',           // the card chosen
    adding: '',        // a kind of card being added
    draft: null,       // the form of the card being added, or of the new flow
    edit: null,        // the form of the card in hand: {id, d}
    tried: {},         // 'app::flow::question' -> what Try answered
    code: {},          // 'app::file' -> the custom file's text
    section: {},       // 'app::flow' -> the section a new card goes in
    busy: '',          // what is being waited for
    said: '',          // the last thing Build or Run said, for the head
    confirm: '',       // a card asked about before it is removed
    check: [],         // what the last save's self-check found
    gone: new Set(),   // 'app::file' of a flow removed or renamed: taken away at Save
    bad: new Set(),    // the cards a fault names, marked in the graph
    about: null,       // the flow's name and sentence being changed: {id, label}
    dropping: false,   // the flow is asked about before it is removed
    changed_at: {},    // app -> when its definition last changed (a preview older than that is said so)
  };

  // (the Studio is dark; ?theme=light draws this page light)
  if (new URLSearchParams(location.search).get('theme') === 'light') document.body.dataset.theme = 'light';

  const KINDS_IN = [['Date', 'datepicker'], ['Time', 'timepicker'], ['Text', 'textfield'], ['Number', 'number'], ['Tick', 'checkbox'], ['Yes or no', 'toggle'], ['A password', 'password'], ['A choice', 'select'], ['One of a few', 'radio'], ['Tabs', 'tabs'], ['A slider', 'slider'], ['A code editor', 'code-editor']];
  // (a password: a text field whose look is typed: hidden; the input form calls it a kind of its own)
  const PASSWORD = { typed: 'hidden' };
  // (what a step's verb is done to: Press a button, Type into or Pick an input, See a component)
  // (the kinds that are inputs: the kit's components whose manifest's role is input, filled at
  // load from the kits read beside the designs, as the design package reads them; these until then)
  // (what a name of the address that its route does not name holds, `holds:`)
  const HOLDS = ['text', 'list'];
  const INPUT_TYPES = new Set(['datepicker', 'timepicker', 'textfield', 'number', 'checkbox', 'select', 'slider', 'toggle', 'radio']);
  // (a step Pick is done to an input, or to a table whose row the flow takes)
  const fits_verb = (verb, e, o) => (verb === 'press' ? e.type === 'button' : verb === 'enter' ? INPUT_TYPES.has(e.type) : verb === 'pick' ? INPUT_TYPES.has(e.type) || (e.type === 'table' && !!o && takes_row(o, e.id)) : verb === 'shows' ? e.type !== 'group' : e.type !== 'button' && !INPUT_TYPES.has(e.type));
  // (a step sees an input or a button shown too, as Myna's steps say `shows: set-name`; a change is a component's)
  // (what an action is: the Step buttons of its form, the agreed screen's three first)
  const ACT_KINDS = [['write', 'Write a row'], ['change', 'Change a row'], ['remove', 'Remove a row'], ['custom', 'Custom code'], ['dialog', 'Open a dialog'], ['drawer', 'Open a drawer'], ['set', 'Set a value'], ['again', 'Ask again'], ['go', 'Go to a page'], ['frame', 'The frame\'s handler']];
  const ON_TABLE = new Set(['write', 'change', 'remove']);
  // (an action that opens a dialog or a drawer over the page: the kit's components of those types)
  const LAYERS = new Set(['dialog', 'drawer']);
  // (an action of the file: the first of its keys that says what it is, as the reader reads it)
  const verb_of = (d) => { for (const v of ['custom', 'write', 'change', 'remove', 'set', 'go', 'dialog', 'drawer', 'frame']) if (d[v] !== undefined && d[v] !== '') return v; return d.again !== undefined && (d.again || []).length ? 'again' : ''; };
  // (a table whose row a reader picks the flow takes: one row, `{ row: T }`, or several, `{ rows: T }`)
  const picked_in = (t) => (t.row !== undefined ? t.row : t.rows);
  const takes_row = (o, id) => (o.takes || []).some((t) => picked_in(t) === id);
  const takes_rows = (o, id) => (o.takes || []).some((t) => t.rows === id);
  // (an output the flow takes from another flow: `{ flow, output }`)
  const takes_output = (o, id) => (o.takes || []).some((t) => 'output' in t && t.output === id);
  // (custom code: a Crow function, `custom: file.function`, unless `as: notebook`, `custom: NAME`)
  const code_as = (d) => (verb_of(d) !== 'custom' ? '' : d.as === 'notebook' ? 'notebook' : d.as && d.as !== 'function' ? String(d.as) : 'function');
  // (the table an action writes, or the one a notebook keeps its answer as)
  const acted_table = (d) => { const k = verb_of(d); return ON_TABLE.has(k) ? d[k] : code_as(d) === 'notebook' ? d.keeps || '' : ''; };
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const VERBS = ['enter', 'pick', 'press', 'shows', 'changes', 'waits', 'stays'];
  const VERB_WORDS = { enter: 'Type into', pick: 'Pick', press: 'Press', shows: 'See', changes: 'See change', waits: 'Wait', stays: 'See stay' };
  const SHAPES = [['rows', 'rows'], ['row', 'one row'], ['value', 'one value']];
  const REACHES = [['flow', 'to its flow'], ['page', 'to the page'], ['app', 'to the app']];

  // ---- the YAML the definition's files are written in ----

  // a scalar as the trial's files write it: plain where it can be, quoted where it must (and one of
  // several lines on one line, in "…", its line ends as \n)
  function q(v, inflow) {
    if (v === true || v === false) return String(v);
    if (typeof v === 'number') return String(v);
    const s = v === null || v === undefined ? '' : String(v);
    if (/[\n\r]/.test(s)) return '"' + s.replace(/\\/g, '\\\\').replace(/"/g, '\\"').replace(/\n/g, '\\n').replace(/\r/g, '\\r') + '"';
    const must = s === ''
      || /^[\s\-?:,\[\]{}#&*!|>'"%@`]/.test(s)
      || /:\s|\s#|:$|\s$|&/.test(s)
      || /^\d{1,2}:\d{2}/.test(s)
      || /^\d{4}-\d{2}-\d{2}/.test(s)
      || /^(true|false|null|yes|no|on|off|~|[-+]?(\.\d+|\d+(\.\d*)?)([eE][-+]?\d+)?|0x[0-9a-fA-F]+)$/i.test(s)
      || (inflow && /[,\[\]{}]/.test(s));
    return must ? "'" + s.replace(/'/g, "''") + "'" : s;
  }
  const scal = (v) => v === null || typeof v !== 'object';
  const leaf = (v) => v && typeof v === 'object' && !Array.isArray(v) && Object.values(v).every(scal);
  const keys_of = (m) => Object.keys(m).filter((k) => m[k] !== undefined);
  const inline_map = (m) => '{ ' + keys_of(m).map((k) => k + ': ' + (Array.isArray(m[k]) ? inline_list(m[k]) : q(m[k], true))).join(', ') + ' }';
  // (a question asked by custom code stands on one line, as the files write it: its values words, or
  // lists of words and of small maps)
  const flat_item = (v) => v && typeof v === 'object' && !Array.isArray(v) && Object.values(v).every((x) => scal(x) || (Array.isArray(x) && x.every((y) => scal(y) || leaf(y))));
  const inline_list = (l) => '[' + l.map((x) => (scal(x) ? q(x, true) : inline_map(x))).join(', ') + ']';
  // (in a flow, these lists of small maps stand on their key's line, as the trial writes them)
  const INLINE = new Set(['where', 'sort', 'again']);

  // the text of a file: `flowish` writes a flow's small maps on one line
  function yaml(root, flowish, lead) {
    const out = lead ? [lead.replace(/\n+$/, '')] : [];
    function map(m, pad, first) {
      keys_of(m).forEach((k, i) => {
        const v = m[k], head = (i === 0 && first !== undefined ? first : pad) + k + ':';
        // (the question a button asks first is words, quoted as the definition's files write it)
        if (k === 'ask-first' && typeof v === 'string' && !/[\n\r]/.test(v)) out.push(head + " '" + v.replace(/'/g, "''") + "'");
        else if (scal(v)) out.push(head + ' ' + q(v, false));
        else if (Array.isArray(v)) {
          if (!v.length) out.push(head + ' []');
          else if (v.every(scal) || (flowish && INLINE.has(k))) out.push(head + ' ' + inline_list(v));
          else { out.push(head); list(v, pad + '  ', k); }
        } else if (!keys_of(v).length) out.push(head + ' {}');
        // (a page's look, and a group's while and across, on one line as the files write them)
        else if ((flowish || k === 'look' || k === 'while' || k === 'across') && leaf(v) && k !== 'query') out.push(head + ' ' + inline_map(v));
        else { out.push(head); map(v, pad + '  '); }
      });
    }
    function list(l, pad, key) {
      for (const it of l) {
        if (scal(it)) out.push(pad + '- ' + q(it, false));
        else if (Array.isArray(it)) out.push(pad + '- ' + inline_list(it));
        else if (flowish && key === 'asks' && it.custom !== undefined && flat_item(it)) out.push(pad + '- ' + inline_map(it));
        else if (flowish && leaf(it)) {
          const ks = keys_of(it);
          if (key === 'steps' && ks.length === 1) out.push(pad + '- ' + ks[0] + ': ' + q(it[ks[0]], false));
          else out.push(pad + '- ' + inline_map(it));
        } else map(it, pad + '  ', pad + '- ');
      }
    }
    map(root, '');
    return out.join('\n') + '\n';
  }

  // the comment a file starts with, kept when it is written again
  const lead_of = (text) => { const ls = String(text || '').split('\n'), n = ls.findIndex((l) => !/^\s*#/.test(l)); return ls.slice(0, n < 0 ? ls.length : n).join('\n'); };

  // a flow as its file holds it, with nothing empty in it: its parts in the order its file
  // had them (`order`, read at load), a new flow's as the trial's files write them
  // (`after`, `on` and `writes` belong to a flow played by hand: the flow it follows, the displays
  // it is played on and the tables it writes; held as read, so Save keeps them)
  const PARTS = ['starts', 'takes', 'asks', 'does', 'gives', 'shows', 'after', 'on', 'writes', 'steps'];
  const HEAD_PARTS = ['reader', 'may-run'];
  function flow_file(o, order) {
    const f = { id: o.id, label: o.label || undefined, page: o.page };
    // (each part in the order its file had them: who it is played as, a made-up admin or member,
    // `reader:`, signed out where none is said; who may run it, the grants' `may-run`; then its parts.
    // A part the file did not have goes before the first part it had that a new file writes after it
    // (a new file: reader, may-run, then PARTS')
    const all = HEAD_PARTS.concat(PARTS), ks = (order || []).filter((k) => all.includes(k));
    for (const k of all) if (!ks.includes(k)) { const at = ks.findIndex((x) => all.indexOf(x) > all.indexOf(k)); if (at < 0) ks.push(k); else ks.splice(at, 0, k); }
    for (const k of ks) {
      if (k === 'reader') { if (o.reader) f.reader = o.reader; }
      else if (k === 'may-run') { if (Array.isArray(o['may-run'])) f['may-run'] = o['may-run'].slice(); }
      // (`starts:` is a timer's or a schedule's map, or the word `opening`)
      else if (o[k] && (o[k].length || (k === 'starts' && typeof o[k] === 'object'))) f[k] = o[k];
    }
    return { flow: f };
  }
  // (the order of a flow file's parts: the keys under `flow:`)
  const parts_order = (text) => String(text || '').split('\n').map((l) => /^ {2}([a-z-]+):/.exec(l)).filter(Boolean).map((m) => m[1]).filter((k) => PARTS.includes(k) || HEAD_PARTS.includes(k));

  // ---- a flow: from the reader's words to the file's, and back ----

  const typed = (v, type) => (type === 'number' && /^-?\d+(\.\d+)?$/.test(String(v)) ? Number(v) : v);

  // a value of a column, as its kind is written: a number plain, anything else as words
  const by_kind = (v, kind) => (['whole', 'number', 'money'].includes(kind) && /^-?\d+(\.\d+)?$/.test(String(v)) ? Number(v) : v);
  const kind_of_column = (tables, table, column) => { const t = (tables || []).find((x) => x.id === table); const c = t && t.columns.find((x) => x.id === column); return c ? c.kind : ''; };
  // a column an action gives, as the file writes it: numbered next, from an input, or a value
  const put_file = (c, kind) => (c.next ? { column: c.column, next: true } : c.is ? { column: c.column, is: c.is } : { column: c.column, value: by_kind(c.value === undefined ? '' : c.value, kind) });
  // the questions an action asks again where it names none: its own flow's over the table it writes
  const own_again = (o, table) => (table ? (o.asks || []).filter((a) => (a.query || {}).table === table).map((a) => a.id) : []);
  // (the questions it asks again: those it names, else its flow's own over its table, as the reader says)
  function asked_again(o, d) {
    const table = acted_table(d);
    const said = (d.again || []).length || !table ? (d.again || []).slice() : own_again(o, table);
    // (a notebook's output is asked again once it ran, as the reader asks it)
    return code_as(d) === 'notebook' && d.gives && !said.includes(d.gives) ? said.concat([d.gives]) : said;
  }

  // an action as the reader describes it, made its file's form (keys in the order the files write them)
  function action_of(d, o, type_of, tables) {
    const kind = d.kind || 'custom', x = { id: d.id };
    if (d.label && !(kind === 'custom' && d.label === d.custom)) x.label = d.label;
    // (an action of a flow on a timer or a schedule, or run as the page opens, runs each time it starts:
    // no button; one a dialog's button runs has no press of its own; one a change of an input starts
    // names that input: `trigger: { change: INPUT }`)
    if (d.change) x.trigger = { change: d.change };
    else if (!no_press(o) && (d.press || !d.runs_on)) x.trigger = { press: d.press };
    if (LAYERS.has(kind)) return layer_action_of(d, x);
    if (kind === 'frame') {
      // (the frame's own handler, handed the input it names)
      x.frame = d.frame; x.with = (d.with || []).slice();
      return said_after(o, d, x, '');
    }
    if (kind === 'custom') {
      x.custom = d.custom; x.as = d.as || 'function'; x.with = (d.with || []).slice();
      // (the row it acts on: its button is shut until one is picked)
      if (d.row) x.row = d.row;
      if (d.gives && d.as !== 'notebook') x.gives = d.gives;
      if (d.writes) x.writes = d.writes;
      if (d.as === 'notebook' && d.table) x.keeps = d.table;
      // (a notebook's output, the table it keeps: the reader asks it again as a question of the flow, which the file does not say)
      if (d.gives && d.as === 'notebook') x.gives = d.gives;
      // (the reader signed in as the one row its code answers)
      if (d.signs_in) x['signs-in'] = true;
      const read = d.as === 'notebook' && d.gives ? Object.assign({}, d, { again: (d.again || []).filter((q) => q !== d.gives) }) : d;
      said_after(o, read, x, d.as === 'notebook' ? d.table : d.writes);
      // (its answer's one row filling inputs: `fills`, each an input and the column it is given; written
      // last, after the words it says once done, as the files write it)
      if (d.as !== 'notebook' && (d.columns || []).some((c) => c.is)) x.fills = d.columns.filter((c) => c.is).map((c) => ({ input: c.is, column: c.column }));
      return x;
    }
    if (kind === 'set') {
      x.set = d.target;
      const c = (d.columns || [])[0] || {};
      if (d.from || d.by) { x.from = typed(d.from || '0', 'number'); x.by = typed(d.by || '1', 'number'); }
      else if (c.is) x.is = c.is; else x.value = typed(c.value === undefined ? '' : c.value, type_of(d.target));
      if (d.done) x.done = d.done;
      return x;
    }
    if (kind === 'again') { x.again = (d.again || []).slice(); if (d.done) x.done = d.done; return x; }
    if (kind === 'go') {
      x.go = d.target;
      // (each input of the page gone to: given an input or a row picked here, a value as written, or a
      // column of a one-row output; describe gives the last as `is` the output and `value` the column)
      if ((d.hands || []).length) x.with = d.hands.map(hand_file);
      // (a page on another server: its address a column of a one-row output)
      if (d.at && d.at.reads) x.at = { reads: d.at.reads, column: d.at.column };
      return x;
    }
    x[kind] = d.table;
    if (d.row) x.row = d.row;
    if ((d.columns || []).length) x.columns = d.columns.map((c) => put_file(c, kind_of_column(tables, d.table, c.column)));
    return said_after(o, d, x, d.table);
  }
  // what an action says of afterwards, after what it is: the question its button asks first, what it
  // empties once done, the questions asked again (written only where it is not what the package asks
  // again by itself: its flow's own over `table`) and the words the page tells once it is done
  function said_after(o, d, x, table) {
    if (d.ask_first) x['ask-first'] = d.ask_first;
    if ((d.clears || []).length) x.clears = d.clears.slice();
    if (!same(d.again || [], own_again(o, table))) x.again = (d.again || []).slice();
    if (d.done) x.done = d.done;
    return x;
  }
  // a go's hand as its panel holds it: how the input gone to is given (an input or a row picked here, a
  // value as written, or a column of a one-row output)
  function hand_draft(h) {
    if (h.reads !== undefined) return { input: h.input, how: 'reads', is: '', value: '', reads: h.reads, column: h.column || '' };
    if (h.is !== undefined) return { input: h.input, how: 'is', is: h.is, value: '', reads: '', column: '' };
    return { input: h.input, how: 'value', is: '', value: h.value === undefined ? '' : String(h.value), reads: '', column: '' };
  }
  // (and as its file writes it, from the panel)
  const hand_made = (h) => (h.how === 'reads' ? { input: h.input, reads: h.reads, column: h.column } : h.how === 'is' ? { input: h.input, is: h.is } : { input: h.input, value: h.value });
  // a go's hand as its file writes it: `{ input, is }`, `{ input, value }` or `{ input, reads, column }`
  function hand_file(h) {
    if (h.reads !== undefined) return { input: h.input, reads: h.reads, column: h.column };
    if (h.is && h.value) return { input: h.input, reads: h.is, column: h.value };
    if (h.is) return { input: h.input, is: h.is };
    return { input: h.input, value: h.value === undefined ? '' : h.value };
  }

  function from_described(f, elements, tables) {
    const type_of = (id) => (elements.find((e) => e.id === id) || {}).type;
    const o = { id: f.id, label: f.label, page: f.page };
    if (f.reader) o.reader = f.reader;
    const starts = starts_of(f.starts);
    if (starts) o.starts = starts;
    if (f.after) o.after = f.after;
    if ((f.on || []).length) o.on = f.on.slice();
    if ((f.writes || []).length) o.writes = f.writes.slice();
    o.takes = f.takes.map((t) => {
      if (t.what === 'press') return { press: t.id };
      if (t.what === 'output') return { flow: t.flow || '', output: t.id };
      // (one row picked among two tables: `one-of`, which describe gives as the take's flow)
      // (and the tables whose pick a row pressed here lets go: `lets-go`, which describe gives as `lets_go`)
      const lets = (x) => ((t.lets_go || []).length ? Object.assign(x, { 'lets-go': t.lets_go.slice() }) : x);
      if (t.what === 'row') return lets(t.flow ? { row: t.id, 'one-of': t.flow } : { row: t.id });
      // (several rows picked in a table: `{ rows: TABLE }`, kept as one text, their keys joined by commas)
      if (t.what === 'rows') return lets({ rows: t.id });
      // (a name of the page's address: `/runs/:run`, a value no control holds)
      // (or one the route does not name, which holds text or a list: `holds:`, given as the take's default)
      if (t.what === 'address') return HOLDS.includes(t.default) ? { address: t.id, holds: t.default } : { address: t.id };
      const x = { element: t.id };
      if (t.default !== '' && t.default !== undefined) x.default = typed(t.default, type_of(t.id));
      return x;
    });
    const nb_given = new Set(f.does.filter((d) => d.as === 'notebook' && d.gives).map((d) => d.gives));
    o.asks = f.asks.filter((a) => !(nb_given.has(a.id) && a.table && a.rows === 'latest' && String(a.label || '').startsWith('The answer the notebook '))).map((a) => {
      // (two outputs combined: `combine:` where a query says `query:`)
      if (a.rows === 'combined' && (a.combine || {}).how === 'over') return over_described(a);
      if (a.rows === 'combined') return combine_described(a);
      // (a question asked by custom code: its function, what it is handed, its answer's columns and key)
      if (a.rows === 'custom') return custom_ask_of(a);
      const qy = { table: a.table };
      if (a.rows) qy.rows = a.rows;
      if (a.where.length) qy.where = a.where.map((w) => (w.unless_empty ? { column: w.column, is: w.is, 'unless-empty': true } : { column: w.column, is: w.is }));
      if (a.columns.length) qy.columns = a.columns.slice();
      if (a.sort.length) qy.sort = a.sort.map((s) => (s.newest_first ? { column: s.column, 'newest-first': true } : { column: s.column }));
      if (a.limit) qy.limit = a.limit;
      const x = { id: a.id };
      if (a.label) x.label = a.label;
      x.query = qy;
      x.runs = 'live';
      if (a.again.length) x.again = a.again.map((p) => ({ press: p }));
      return x;
    });
    o.does = f.does.map((d) => action_of(d, o, type_of, tables));
    o.gives = f.gives.map((g) => { const x = { id: g.id, shape: g.shape, reach: g.reach }; if (g.columns.length) x.columns = g.columns.slice(); return x; });
    o.shows = f.shows.map(show_file);
    o.steps = f.steps.map((s) => ({ [s.verb]: s.verb === 'waits' ? typed(s.id, 'number') : s.id }));
    return o;
  }

  // ---- what a show says beside what it reads, as its file says it and as the reader describes it ----

  // a stat's tone as the file writes it: by-sign, { column: C }, { above: N, is: T } (describe says
  // them by-sign, column:C, above:N:T); one of no form is kept as it was read
  function tone_file(t) {
    const s = String(t || '');
    if (s.startsWith('column:')) return { column: s.slice(7) };
    const m = /^above:([^:]*):(.*)$/.exec(s);
    if (m) return { above: typed(m[1], 'number'), is: m[2] };
    return s;
  }
  const tone_said = (t) => (t && typeof t === 'object' ? ('column' in t ? 'column:' + t.column : 'above:' + t.above + ':' + (t.is || '')) : String(t || ''));
  // a chart's configuration as the file writes it: what it says, a candle's numbers where not their own
  function chart_file(c) {
    const x = { kind: c.kind };
    if (c.kind === 'candles') {
      for (const k of ['bars', 'day', 'symbol', 'from', 'to', 'head', 'playing']) if (c[k]) x[k] = c[k];
      for (const [k, dflt] of [['every', 1], ['recent', 0], ['in-view', 0]]) if (c[k] !== undefined && c[k] !== '' && Number(c[k]) !== dflt) x[k] = Number(c[k]);
      if (c.look && c.look !== 'plain') x.look = c.look;
      if (c.marks) x.marks = c.marks;
      // (its own title: a column of what it reads, or none; said last, as the files write it)
      if (c.title) x.title = c.title;
      return x;
    }
    if (c.time) x.time = c.time;
    x.values = (c.values || []).slice();
    for (const k of ['series', 'lines', 'label', 'note', 'title']) if (c[k]) x[k] = c[k];
    return x;
  }
  // and as the reader describes it: a candle's every key, its numbers as numbers (as describe gives
  // them; one that is no number stays as typed, for its fault)
  function chart_said(c) {
    if (c.kind === 'candles') {
      const n = (k, dflt) => { const v = c[k] === undefined || c[k] === '' ? dflt : c[k]; return Number.isFinite(Number(v)) ? Number(v) : String(v); };
      return { kind: 'candles', bars: c.bars || '', day: c.day || '', symbol: c.symbol || '', from: c.from || '', to: c.to || '', head: c.head || '', playing: c.playing || '', every: n('every', 1), recent: n('recent', 0), 'in-view': n('in-view', 0), look: c.look || 'plain', marks: c.marks || '', ...(c.title ? { title: c.title } : {}) };
    }
    const x = { kind: c.kind || '', time: c.time || '', values: (c.values || []).map(String), series: c.series || '' };
    for (const k of ['lines', 'label', 'note', 'title']) if (c[k]) x[k] = c[k];
    return x;
  }
  const TILE_KEYS = ['title', 'draw', 'caption', 'problem', 'figure', 'said', 'bars', 'cells'];
  function tiles_file(t) {
    const x = {};
    for (const k of TILE_KEYS) if (t[k]) x[k] = t[k];
    const dr = t.drawn || {}, d = {};
    for (const k of ['bars', 'number', 'table']) if (dr[k]) d[k] = dr[k];
    if (Object.keys(d).length) x.drawn = d;
    return x;
  }
  function tiles_said(t) {
    const x = {};
    for (const k of TILE_KEYS) x[k] = t[k] || '';
    const dr = t.drawn || {};
    x.drawn = { bars: dr.bars || '', number: dr.number || '', table: dr.table || '' };
    return x;
  }
  // (what a show is shown while: picked, unpicked, rows, no-rows of what it names, or an input holding a value)
  const WHILE_HOWS = ['picked', 'unpicked', 'rows', 'no-rows', 'holds'];
  const while_of = (s) => { for (const k of WHILE_HOWS) if (s.while && s.while[k] !== undefined) return { how: k, of: String(s.while[k]), is: k === 'holds' ? String(s.while.is === undefined ? '' : s.while.is) : '' }; return null; };
  // a show as the reader describes it, made its file's form (keys in the order the files write them)
  function show_file(s) {
    const x = { element: s.element };
    if (s.reads) x.reads = s.reads;
    if (s.column) x.column = s.column;
    if (s.format) x.format = s.format;
    if (s.tone) x.tone = tone_file(s.tone);
    // (a table's heads that sort it: `sort: true`)
    if (s.sort !== undefined && s.sort !== '') x.sort = s.sort === 'true' ? true : s.sort === 'false' ? false : s.sort;
    if (s.empty) x.empty = s.empty;
    if ((s.columns || []).length) x.columns = s.columns.map((c) => { const y = { column: c.column }; if (c.label) y.label = c.label; if (c.format) y.format = c.format; if (c.tone) y.tone = c.tone; return y; });
    if (s.ends && s.ends.reads) x.ends = { reads: s.ends.reads, from: s.ends.from, to: s.ends.to };
    if (s.chart && s.chart.kind) x.chart = chart_file(s.chart);
    if (s.tiles) x.tiles = tiles_file(s.tiles);
    if (s.cells) x.cells = cells_file(s.cells);
    const w = s.while || {};
    if (w.how === 'told') x.tells = 'done';
    else if (w.how === 'holds') x.while = { holds: w.of, is: w.is };
    else if (WHILE_HOWS.includes(w.how)) x.while = { [w.how]: w.of };
    return x;
  }
  // a show of the flow as the reader describes it: every key it always gives, the rest where said
  function show_said(s) {
    const x = { element: s.element, reads: s.reads || '', column: s.column || '', empty: s.empty || '', columns: (s.columns || []).map((c) => ({ column: c.column, label: c.label || '', format: c.format || '', tone: c.tone || '' })) };
    if (s.format) x.format = s.format;
    if (s.tone) x.tone = tone_said(s.tone);
    if (s.sort !== undefined) x.sort = String(s.sort);
    const w = while_of(s);
    if (s.tells === 'done') x.while = { how: 'told', of: '' };
    else if (w && w.how === 'holds') x.while = w;
    else if (w) x.while = { how: w.how, of: w.of };
    if (s.ends) x.ends = { reads: s.ends.reads || '', from: s.ends.from || '', to: s.ends.to || '' };
    if (s.chart && s.chart.kind) x.chart = chart_said(s.chart);
    if (s.tiles) x.tiles = tiles_said(s.tiles);
    if (s.cells) { const dr = s.cells.drawn || {}; x.cells = { editor: s.cells.editor || '', drawn: { status: dr.status || '', editing: dr.editing || '', source: dr.source || '', output: dr.output || '' } }; }
    return x;
  }
  // (code cells' editor and the page's elements drawn in their cards, as the file says them: each said, in its order)
  function cells_file(c) {
    const x = {};
    if (c.editor) x.editor = c.editor;
    const dr = {};
    for (const [k, v] of Object.entries(c.drawn || {})) if (v) dr[k] = v;
    if (Object.keys(dr).length) x.drawn = dr;
    return x;
  }

  // a question asked by custom code as its file says it (keys in the order the files write them)
  function custom_ask_of(a) {
    const x = { id: a.id };
    if (a.label) x.label = a.label;
    x.custom = a.custom || '';
    x.with = (a.with || []).slice();
    // (`columns: its-own`, the answer's own columns, which describe gives as ['*'])
    x.columns = (a.columns || []).length === 1 && a.columns[0] === '*' ? 'its-own' : (a.columns || []).slice();
    // (columns the data has after those it says: `more: true`)
    if (a.more !== undefined && a.more !== '') x.more = a.more === 'true' ? true : a.more === 'false' ? false : a.more;
    if ((a.key || []).length) x.key = a.key.slice();
    if ((a.again || []).length) x.again = a.again.map((p) => ({ press: p }));
    // (asked again at each refresh: `fresh: true`, which describe gives as a limit of -1)
    if (a.limit === -1) x.fresh = true;
    return x;
  }
  // (a question's answer's columns: a query's, or those custom code says it gives)
  const ask_columns = (q) => (q && q.custom !== undefined ? (Array.isArray(q.columns) ? q.columns : []) : ((q && q.query) || {}).columns || []);

  // a question over an earlier output as its file says it (`query: { output, rows, by, columns, where, sort, limit }`)
  function over_described(a) {
    const c = a.combine || {}, qy = { output: (c.of || [])[0] || '' };
    if (c.keep && c.keep !== 'all') qy.rows = c.keep;
    if (c.by) qy.by = c.by;
    if ((a.columns || []).length) qy.columns = a.columns.slice();
    if ((a.where || []).length) qy.where = a.where.map((w) => (w.unless_empty ? { column: w.column, is: w.is, 'unless-empty': true } : { column: w.column, is: w.is }));
    if ((a.sort || []).length) qy.sort = a.sort.map((s) => (s.newest_first ? { column: s.column, 'newest-first': true } : { column: s.column }));
    if (a.limit) qy.limit = a.limit;
    const x = { id: a.id };
    if (a.label) x.label = a.label;
    x.query = qy;
    if ((a.again || []).length) x.again = a.again.map((p) => ({ press: p }));
    return x;
  }
  // a combine as its file says it, from what the reader describes of it
  function combine_described(a) {
    const c = a.combine || {}, m = { of: (c.of || []).slice(), how: c.how || '' };
    if (c.on) m.on = c.on;
    if (c.by) m.by = c.by;
    if (c.how === 'join' && c.keep) m.keep = c.keep;
    if ((c.columns || []).length) m.columns = c.columns.map((w) => ({ column: w.column, formula: w.formula }));
    if ((c.same_name || []).length) m['same-name'] = c.same_name.map((x) => ({ column: x.column, from: x.from }));
    const x = { id: a.id };
    if (a.label) x.label = a.label;
    x.combine = m;
    return x;
  }
  // (a combine as the reader describes it: every key, '' or [] where it has none; a query's is empty)
  const NO_COMBINE = () => ({ of: [], how: '', on: '', by: '', keep: '', columns: [], same_name: [] });
  function combine_said(a) {
    const m = a.combine;
    if (!m) return NO_COMBINE();
    return { of: (m.of || []).slice(), how: m.how || '', on: m.on || '', by: m.by || '', keep: m.keep || 'both', columns: (m.columns || []).map((w) => ({ column: w.column || '', formula: w.formula === undefined ? '' : String(w.formula) })), same_name: (m['same-name'] || []).map((x) => ({ column: x.column || '', from: x.from || '' })) };
  }

  // ---- how a flow starts: from a button, as the page opens, on a timer, on a schedule ----

  // (a flow's `starts:` as its file writes it, from how the reader describes it; none for a button or the page opening)
  function starts_of(s) {
    if (!s) return null;
    if (s.how === 'every') {
      const x = { every: typed(String(s.every), 'number') };
      if (s.while) x.while = s.while;
      if (Number(s.at_most)) x['at-most'] = Number(s.at_most);
      return x;
    }
    if (s.how === 'schedule') return { schedule: { days: s.days, at: s.at, zone: s.zone } };
    // (its actions run once as the page opens: `starts: opening`)
    if (s.how === 'opening') return 'opening';
    return null;
  }
  const timed = (o) => !!(o.starts && o.starts.every !== undefined);
  const scheduled = (o) => !!(o.starts && o.starts.schedule);
  const unpressed = (o) => timed(o) || scheduled(o);
  const opening = (o) => o.starts === 'opening';
  // (a flow whose actions name no press: a timer's, a schedule's, or one run as the page opens)
  const no_press = (o) => unpressed(o) || opening(o);
  // how a flow starts, as the reader says it: press, opens, every, schedule
  function start_how(o) {
    if (timed(o)) return 'every';
    if (scheduled(o)) return 'schedule';
    if (opening(o)) return 'opening';
    return (o.does || []).some((d) => (d.trigger || {}).press) ? 'press' : 'opens';
  }
  // a timer's when in words ("every second while Counting is on, at most 5 runs"), as design.co's timer_words
  function timer_words(app, o) {
    const s = o.starts, n = /^\d+$/.test(String(s.every)) ? Number(s.every) : 0;
    let said = n === 1 ? 'every second' : 'every ' + n + ' seconds';
    if (s.while === 'always') said += ', always';
    else said += ' while ' + (element_of(app, o.page, s.while || '').label || s.while || '') + ' is on';
    if (Number(s['at-most']) > 0) said += ', at most ' + Number(s['at-most']) + ' runs';
    return said;
  }
  // a schedule's when in words ("each market day at 16:05, America/New_York"), as design.co's schedule_words
  function schedule_words(o) {
    const w = o.starts.schedule || {};
    return ({ weekdays: 'each weekday', market: 'each market day' }[w.days] || 'each day') + ' at ' + (w.at || '') + ', ' + (w.zone || '');
  }
  const start_words = (app, o) => (timed(o) ? timer_words(app, o) : scheduled(o) ? schedule_words(o) : opening(o) ? 'as the page opens' : '');
  // how a flow starts as the reader describes it (every key, '' or 0 where its kind has none)
  function start_described(app, o) {
    const s = o.starts || {}, w = s.schedule || {}, t = timed(o);
    return { how: start_how(o), every: t ? String(s.every) : '', while: t ? s.while || '' : '', at_most: t ? Number(s['at-most']) || 0 : 0, days: w.days || '', at: w.at || '', zone: w.zone || '', words: start_words(app, o) };
  }
  // the graph's start card and its links, as design.co's start_graph: the input it runs while,
  // each action it runs, what a timer's action sets, what a schedule's writes and the questions over it
  function start_graph(app, fl, cards, links, link, has) {
    const o = fl.o;
    if (!unpressed(o)) return;
    const said = start_words(app, o);
    cards.unshift({ id: 'start:' + o.id, kind: 'start', label: said.slice(0, 1).toUpperCase() + said.slice(1), words: timed(o) ? 'a timer, on the page' : 'a schedule, on the server', ref: o.id });
    const w = timed(o) ? o.starts.while || '' : '';
    if (w && w !== 'always') {
      if (!has('in:' + w)) { const e = element_of(app, o.page, w); cards.push({ id: 'in:' + w, kind: 'input', label: e.label, words: input_words(e.type), ref: w }); }
      link('in:' + w, 'start:' + o.id, 'while on');
    }
    for (const d of o.does || []) {
      if (timed(o) && verb_of(d) === 'set') {
        if (!has('out:' + d.set)) cards.push({ id: 'out:' + d.set, kind: 'output', label: d.set, words: 'output, ' + shape_words(give_named(app, d.set, o.page).shape), ref: d.set });
        link('do:' + d.id, 'out:' + d.set, 'sets');
      }
      if (scheduled(o) && d.writes) {
        if (!has('table:' + d.writes)) cards.push({ id: 'table:' + d.writes, kind: 'table', label: d.writes, words: 'table', ref: d.writes });
        link('do:' + d.id, 'table:' + d.writes, 'writes');
        for (const other of flows_among(app, o.page)) for (const a of other.o.asks || []) {
          if ((a.query || {}).table !== d.writes) continue;
          if (!has('ask:' + a.id)) cards.push({ id: 'ask:' + a.id, kind: 'question', label: ask_label(a), words: 'question, a query', ref: a.id });
          link('table:' + d.writes, 'ask:' + a.id, 'written, so asked again');
        }
      }
    }
  }

  // what the reader should answer for a flow, as `/flow/describe` words it (the self-check)
  // the question the reader asks for each notebook's output (the file says none): the table it keeps,
  // each key's latest row, of the columns the output lists
  function notebook_asks(o) {
    const out = [];
    for (const d of o.does || []) {
      if (code_as(d) !== 'notebook' || !d.gives || (o.asks || []).some((a) => a.id === d.gives)) continue;
      const g = (o.gives || []).find((x) => x.id === d.gives) || {}, qy = { table: d.keeps || '', rows: 'latest' };
      if ((g.columns || []).length) qy.columns = g.columns.slice();
      out.push({ id: d.gives, label: 'The answer the notebook ' + d.custom + ' keeps as ' + (d.keeps || ''), query: qy, runs: 'live', notebook: true });
    }
    return out;
  }
  const asks_seen = (o) => (o.asks || []).concat(notebook_asks(o));

  function described(app, fl) {
    const o = fl.o;
    return {
      id: o.id, file: fl.file, label: o.label || '', page: o.page || '',
      takes: (o.takes || []).map((t) => take_said(app, o, t)),
      asks: asks_seen(o).map((a) => {
        const qy = a.query || {};
        if (a.combine) return { id: a.id, label: a.label || '', table: '', rows: 'combined', where: [], columns: [], sort: [], limit: 0, again: [], combine: combine_said(a) };
        // (a question over an earlier output: a combine of that one output whose how is over, its where, columns, order and cut its own)
        if (is_over(a)) return { id: a.id, label: a.label || '', table: '', rows: 'combined', where: (qy.where || []).map((w) => ({ column: w.column, is: w.is, unless_empty: !!w['unless-empty'] })), columns: (qy.columns || []).slice(), sort: (qy.sort || []).map((s) => ({ column: s.column, newest_first: !!s['newest-first'] })), limit: Number(qy.limit) || 0, again: (a.again || []).map((p) => p.press), combine: { of: [qy.output], how: 'over', on: '', by: qy.by || '', keep: qy.rows || 'all', columns: [], same_name: [] } };
        if (a.custom !== undefined) return { id: a.id, label: a.label || '', table: '', rows: 'custom', where: [], columns: a.columns === 'its-own' ? ['*'] : ask_columns(a).slice(), sort: [], limit: a.fresh ? -1 : 0, again: (a.again || []).map((p) => p.press), combine: NO_COMBINE(), custom: a.custom || '', with: (a.with || []).slice(), key: (a.key || []).slice(), ...(a.more !== undefined ? { more: String(a.more) } : {}) };
        return { id: a.id, label: a.label || '', table: qy.table || '', rows: qy.rows || '', where: (qy.where || []).map((w) => ({ column: w.column, is: w.is, unless_empty: !!w['unless-empty'] })), columns: (qy.columns || []).slice(), sort: (qy.sort || []).map((s) => ({ column: s.column, newest_first: !!s['newest-first'] })), limit: Number(qy.limit) || 0, again: (a.again || []).map((p) => p.press), combine: NO_COMBINE() };
      }),
      does: (o.does || []).map((d) => action_described(app, o, d)),
      gives: (o.gives || []).map((g) => ({ id: g.id, shape: g.shape || '', reach: g.reach || '', columns: (g.columns || []).slice() })),
      shows: (o.shows || []).map(show_said),
      steps: (o.steps || []).map((s) => { const v = Object.keys(s)[0]; return { verb: v, id: String(s[v]) }; }),
      after: o.after || '', reader: o.reader || '', on: (o.on || []).map(String), writes: (o.writes || []).map(String), ends: ends_of(app, o),
      starts: start_described(app, o),
      ...graph_of(app, fl),
    };
  }

  // a take as the reader describes it: what it is, its id, its first value, the flow of an output (and
  // the other table of a row picked among two); a password says so
  function take_said(app, o, t) {
    if ('press' in t) return { what: 'press', id: t.press, default: '', flow: '' };
    const lets = (x) => ((t['lets-go'] || []).length ? Object.assign(x, { lets_go: t['lets-go'].map(String) }) : x);
    if ('row' in t) return lets({ what: 'row', id: t.row, default: '', flow: t['one-of'] || '' });
    if ('rows' in t) return lets({ what: 'rows', id: t.rows, default: '', flow: '' });
    if ('output' in t) return { what: 'output', id: t.output, default: '', flow: t.flow || '' };
    if ('address' in t) return { what: 'address', id: t.address, default: t.holds || '', flow: '' };
    const x = { what: 'element', id: t.element, default: t.default === undefined ? '' : String(t.default), flow: '' };
    if (secret(app, o.page, t.element)) x.secret = true;
    return x;
  }

  // the page a flow leaves the reader on, as the reader works it out: its own, or the last one a press
  // goes to (the frame's link to a page, `nav-<page>`, or a button whose action goes to one)
  function ends_of(app, o) {
    const a = S.app_of(st.model, app);
    const navs = ((a && a.pages) || []).filter((p) => String((p.meta || {}).nav) !== 'false').map((p) => p.id);
    let here = o.page || '';
    for (const s of o.steps || []) {
      if (Object.keys(s)[0] !== 'press') continue;
      const id = String(s.press);
      let gone = '';
      for (const f of F.apps[app].flows) if (f.o.page === here) for (const d of f.o.does || []) if (verb_of(d) === 'go' && ((d.trigger || {}).press === id)) gone = gone || d.go;
      if (gone) here = gone;
      else if (id.startsWith('nav-') && navs.includes(id.slice(4))) here = id.slice(4);
    }
    return here;
  }

  // ---- the graph: worked out as the reader works it out ----

  function element_of(app, page_id, id) {
    const a = S.app_of(st.model, app), p = a && a.pages.find((x) => x.id === page_id);
    return ((p && p.body && p.body.elements) || []).find((e) => e && e.id === id) || { id, label: '', type: '' };
  }
  // (a password, a text field whose look is `typed: hidden`: its value is never shown here)
  const secret = (app, page_id, id) => ((element_of(app, page_id, id).look || {}).typed === 'hidden');
  const shown_value = (app, page_id, id, v) => (secret(app, page_id, id) ? '••••••' : v);
  const input_words = (t) => ({ datepicker: 'input, a date', timepicker: 'input, a time', number: 'input, a number', checkbox: 'input, a tick' }[t] || 'input, text');
  const shape_words = (s) => (s === 'row' ? 'one row' : s === 'value' ? 'one value' : 'rows');
  // (the flows a graph is worked out among: those of the flow's page, as the reader works it out; the
  // app's where no page is said)
  const flows_among = (app, page) => F.apps[app].flows.filter((fl) => page === undefined || fl.o.page === page);
  const give_named = (app, id, page) => { for (const fl of flows_among(app, page)) for (const g of fl.o.gives || []) if (g.id === id) return g; return { shape: '' }; };

  // the question that gives an output, in any flow of the app (one of no id where none does)
  const ask_giving = (app, id, page) => { for (const fl of flows_among(app, page)) for (const a of asks_seen(fl.o)) if (a.id === id) return a; return { id: '', query: {} }; };
  const ask_label = (a) => a.label || 'Ask for ' + a.id;
  // (the custom code an action names, as the reader splits it: 'file.function', else '.')
  const custom_named = (d) => { const p = String(d.custom || '').split('.'); return p.length === 2 ? p[0] + '.' + p[1] : '.'; };
  const and_words = (l) => (l.length < 2 ? l.join('') : l.slice(0, -1).join(', ') + ' and ' + l[l.length - 1]);

  // what an action does, in words, as the reader says it ("writes a new row of things, then empties Name and Count")
  function action_words(app, o, d) {
    const k = verb_of(d) || 'custom', t = ON_TABLE.has(k) ? d[k] : '';
    let w = k === 'write' ? 'writes a new row of ' + t
      : k === 'change' ? 'changes the row of ' + t + ' picked in ' + (d.row || '')
      : k === 'remove' ? 'removes the row of ' + t + ' picked in ' + (d.row || '') + (d['ask-first'] ? ', asked first' : '')
      : k === 'set' ? 'sets ' + d.set
      : k === 'again' ? 'asks ' + (d.again || []).join(', ') + ' again'
      : k === 'go' ? 'goes to the page ' + d.go
      : LAYERS.has(k) ? layer_words(d)
      : k === 'frame' ? 'the frame\'s ' + d.frame + ', handed ' + (d.with || []).join(', ')
      : code_as(d) === 'notebook' ? 'runs the notebook ' + d.custom + ', its answer kept as ' + (d.keeps || '')
      : 'custom code ' + custom_named(d);
    const labels = (d.clears || []).map((c) => element_of(app, o.page, c).label || c);
    if (labels.length) w += ', then empties ' + and_words(labels);
    return w;
  }
  // an action's card: its label (its file's, else what it is) and its words ("action, asked first, removes the row picked")
  function step_label(d) {
    if (d.label) return d.label;
    const k = verb_of(d) || 'custom';
    // (the frame's handler is named as the reader names it: its handler, then a dot)
    return { write: 'Write a row', change: 'Change the row', remove: 'Remove the row', set: 'Set ' + d.set, again: 'Ask again', go: 'Go to ' + d.go, dialog: 'Open a dialog', drawer: 'Open a drawer', frame: d.frame + '.' }[k] || (code_as(d) === 'notebook' ? 'Notebook ' + d.custom : custom_named(d));
  }
  function step_words(d) {
    const k = verb_of(d) || 'custom', said = ['action'];
    if (k === 'custom') said.push(code_as(d) === 'notebook' ? 'a notebook' : 'custom code');
    if (d['ask-first']) said.push('asked first');
    const w = { write: 'writes a new row', change: 'changes the row picked', remove: 'removes the row picked', set: 'sets an input', again: 'asks again', go: 'goes to another page', dialog: 'opens a dialog', drawer: 'opens a drawer' }[k];
    if (w) said.push(w);
    return said.join(', ');
  }
  // an action of the flow as the reader describes it: every key, '' or [] where its kind has none
  function action_described(app, o, d) {
    const k = verb_of(d), table = acted_table(d);
    const columns = k === 'set' ? [{ column: '', is: d.is || '', value: d.value === undefined ? '' : String(d.value), next: false }]
      : k === 'go' ? [] : k === 'custom' ? (d.fills || []).map((f) => ({ column: f.column || '', is: f.input || '', value: '', next: false })) : (d.columns || []).map((c) => ({ column: c.column || '', is: c.is || '', value: c.value === undefined ? '' : String(c.value), next: !!c.next }));
    // (what it says beside its kind, only where it says it: the frame's handler, the input whose change
    // starts it, the words once done, another server, the reader signed in)
    const beside = {};
    if (k === 'frame') beside.frame = d.frame || '';
    if ((d.trigger || {}).change) beside.change = d.trigger.change;
    if (d.done) beside.done = d.done;
    if (d.at && d.at.reads) beside.at = { reads: d.at.reads, column: d.at.column || '' };
    if (d['signs-in']) beside.signs_in = true;
    return {
      ...beside,
      id: d.id, kind: k, label: d.label || '', words: action_words(app, o, d), press: (d.trigger || {}).press || '',
      custom: k === 'custom' ? (code_as(d) === 'notebook' ? String(d.custom || '') : custom_named(d)) : '', as: code_as(d), with: k === 'custom' || k === 'frame' ? (d.with || []).slice() : [], gives: d.gives || '',
      table, row: d.row || '', ask_first: d['ask-first'] || '', again: asked_again(o, d), columns,
      target: k === 'set' ? d.set || '' : k === 'go' ? d.go || '' : '',
      hands: k === 'go' ? (d.with || []).map((h) => (h.reads !== undefined ? { input: h.input || '', is: h.reads, value: h.column || '' } : { input: h.input || '', is: h.is || '', value: h.value === undefined ? '' : String(h.value) })) : [],
      clears: (d.clears || []).slice(),
      from: d.from === undefined ? '' : String(d.from), by: d.by === undefined ? '' : String(d.by), writes: d.writes || '',
      ...layer_described(app, o, d),
    };
  }

  // The graph, as the reader works it out (design.co's graph_of): the row a flow takes is the
  // table's own component card, and "the row picked" runs from it back to each action naming it
  // (a back link); an action links to the table it writes, and the table to each question asked
  // again (one of another flow is drawn too, with what shows it, where this flow does not).
  function graph_of(app, fl) {
    if (fl.kept) return { cards: fl.kept.cards.map((c) => ({ ...c })), links: fl.kept.links.map((l) => ({ ...l })) };
    const o = fl.o, cards = [], links = [], has = (id) => cards.some((c) => c.id === id);
    const link = (from, to, says, back) => links.push({ from, to, says, back: !!back });
    const shown = (id) => { const el = element_of(app, o.page, id); return { id: 'show:' + id, kind: 'component', label: el.label, words: 'component, a ' + el.type, ref: id }; };
    for (const t of o.takes || []) {
      if ('row' in t || 'rows' in t) { if (!has('show:' + picked_in(t))) cards.push(shown(picked_in(t))); continue; }
      if ('output' in t) { cards.push({ id: 'took:' + t.output, kind: 'taken', label: t.output, words: 'output of ' + (t.flow || ''), ref: t.output }); continue; }
      if ('address' in t) { cards.push({ id: 'in:' + t.address, kind: 'input', label: t.address, words: 'input, a name of the page\'s address', ref: t.address }); continue; }
      const id = 'press' in t ? t.press : t.element, el = element_of(app, o.page, id);
      if ('press' in t) cards.push({ id: 'press:' + id, kind: 'press', label: el.label + ' pressed', words: 'a press', ref: id });
      else cards.push({ id: 'in:' + id, kind: 'input', label: el.label, words: input_words(el.type), ref: id });
    }
    for (const a of asks_seen(o)) {
      // (a question over an earlier output: a card of its own beside the combine's, the output into it)
      if (is_over(a)) {
        cards.push({ id: 'mix:' + a.id, kind: 'combine', label: over_label(a.query), words: 'asks over an earlier output', ref: a.id });
        cards.push({ id: 'out:' + a.id, kind: 'output', label: a.id, words: 'output, ' + shape_words(give_named(app, a.id, o.page).shape), ref: a.id });
        const side = a.query.output;
        link((takes_output(o, side) ? 'took:' : 'out:') + side, 'mix:' + a.id, '');
        link('mix:' + a.id, 'out:' + a.id, '');
        continue;
      }
      // (two outputs combined: a card of its own, each output into it, it into its output)
      if (a.combine) {
        cards.push({ id: 'mix:' + a.id, kind: 'combine', label: mix_label(a.combine), words: 'combines two outputs', ref: a.id });
        cards.push({ id: 'out:' + a.id, kind: 'output', label: a.id, words: 'output, ' + shape_words(give_named(app, a.id, o.page).shape), ref: a.id });
        for (const side of a.combine.of || []) link((takes_output(o, side) ? 'took:' : 'out:') + side, 'mix:' + a.id, '');
        link('mix:' + a.id, 'out:' + a.id, '');
        continue;
      }
      // (a question asked by custom code: no table; what it is handed runs into it, a row picked as a back link)
      if (a.custom !== undefined) {
        cards.push({ id: 'ask:' + a.id, kind: 'question', label: ask_label(a), words: 'question, custom code ' + a.custom, ref: a.id });
        cards.push({ id: 'out:' + a.id, kind: 'output', label: a.id, words: 'output, ' + shape_words(give_named(app, a.id, o.page).shape), ref: a.id });
        for (const w of a.with || []) {
          if (takes_output(o, w)) link('took:' + w, 'ask:' + a.id, 'handed');
          else if (takes_row(o, w)) link('show:' + w, 'ask:' + a.id, 'the row picked', true);
          else if ((o.asks || []).some((x) => x.id === w)) link('out:' + w, 'ask:' + a.id, 'handed');
          else link('in:' + w, 'ask:' + a.id, 'handed');
        }
        for (const p of a.again || []) link('press:' + p.press, 'ask:' + a.id, 'asks again');
        link('ask:' + a.id, 'out:' + a.id, '');
        continue;
      }
      const qy = a.query || {}, src = qy.table || '';
      if (!has('table:' + src)) cards.push({ id: 'table:' + src, kind: 'table', label: src, words: 'table', ref: src });
      cards.push({ id: 'ask:' + a.id, kind: 'question', label: ask_label(a), words: 'question, a query', ref: a.id });
      cards.push({ id: 'out:' + a.id, kind: 'output', label: a.id, words: 'output, ' + shape_words(give_named(app, a.id, o.page).shape), ref: a.id });
      link('table:' + src, 'ask:' + a.id, '');
      for (const w of qy.where || []) link('in:' + w.is, 'ask:' + a.id, w.column + ' is');
      for (const p of a.again || []) link('press:' + p.press, 'ask:' + a.id, 'asks again');
      link('ask:' + a.id, 'out:' + a.id, '');
    }
    for (const d of o.does || []) {
      const k = verb_of(d) || 'custom', table = acted_table(d);
      cards.push({ id: 'do:' + d.id, kind: 'action', label: step_label(d), words: step_words(d), ref: d.id });
      if (unpressed(o)) link('start:' + o.id, 'do:' + d.id, 'each time');
      else if ((d.trigger || {}).press) link('press:' + d.trigger.press, 'do:' + d.id, 'starts');
      if (LAYERS.has(k)) layer_graph(d, cards, links);
      if (k === 'custom' || k === 'frame') for (const w of d.with || []) { if (takes_output(o, w)) link('took:' + w, 'do:' + d.id, 'handed'); else link('in:' + w, 'do:' + d.id, ''); }
      const puts = k === 'set' ? [{ column: '', is: d.is || '' }] : k === 'go' ? [] : d.columns || [];
      for (const p of puts) if (p.is) link('in:' + p.is, 'do:' + d.id, p.column || '');
      // (custom code's answer filling inputs: a back link from the action to each input it fills)
      if (k === 'custom') for (const f of d.fills || []) if (f.input) link('do:' + d.id, 'in:' + f.input, 'fills from ' + (f.column || ''), true);
      if (d.row) {
        if (!has('show:' + d.row)) cards.push(shown(d.row));
        link('show:' + d.row, 'do:' + d.id, 'the row picked', true);
      }
      if (table) {
        if (!has('table:' + table)) cards.push({ id: 'table:' + table, kind: 'table', label: table, words: 'table', ref: table });
        link('do:' + d.id, 'table:' + table, k === 'custom' ? 'keeps its answer' : k + 's');
      }
      if (k === 'go') {
        if (!has('page:' + d.go)) cards.push({ id: 'page:' + d.go, kind: 'page', label: d.go, words: 'page', ref: d.go });
        link('do:' + d.id, 'page:' + d.go, 'goes to');
      }
      for (const id of asked_again(o, d)) {
        const q = ask_giving(app, id, o.page);
        if (!has('ask:' + q.id)) cards.push({ id: 'ask:' + q.id, kind: 'question', label: ask_label(q), words: 'question, a query', ref: q.id });
        if (table) link('table:' + table, 'ask:' + q.id, 'has changed, so asked again');
        else link('do:' + d.id, 'ask:' + q.id, 'asks again');
        // (the reader draws what the flows of this page show: a flow of another page is its own)
        for (const other of F.apps[app].flows) {
          if (other.o.id === o.id || other.o.page !== o.page) continue;
          for (const sh of other.o.shows || []) {
            if (sh.reads !== q.id) continue;
            if (!has('show:' + sh.element)) cards.push(shown(sh.element));
            if (!links.some((l) => l.from === 'ask:' + q.id && l.to === 'show:' + sh.element)) link('ask:' + q.id, 'show:' + sh.element, 'shows');
          }
        }
      }
      if (d.gives) {
        if (!has('out:' + d.gives)) cards.push({ id: 'out:' + d.gives, kind: 'output', label: d.gives, words: 'output, ' + shape_words(give_named(app, d.gives, o.page).shape), ref: d.gives });
        link('do:' + d.id, 'out:' + d.gives, '');
      }
    }
    for (const s of o.shows || []) {
      if (!has('show:' + s.element)) cards.push(shown(s.element));
      // (a show that reads nothing, only shown while something holds: no line into it)
      if (s.reads) link(takes_row(o, s.reads) ? 'show:' + s.reads : takes_output(o, s.reads) ? 'took:' + s.reads : 'out:' + s.reads, 'show:' + s.element, s.column || '');
    }
    start_graph(app, fl, cards, links, link, has);
    return { cards, links };
  }

  // ---- a dialog or a drawer an action opens (screen 13), as the reader reads it ----

  // (what a dialog holds is numbered after its element: what it asks first, then its buttons)
  const layer_el = (d) => String(d[verb_of(d)] || '');
  const layer_asked = (d) => (d.asks || []).map((a, i) => ({ id: layer_el(d) + '-' + (i + 1), label: a.label || '', kind: a.kind || '', from: a.from === undefined ? '' : String(a.from), to: a.to === undefined ? '' : String(a.to) }));
  const layer_buttons = (d) => { const n = (d.asks || []).length; return (d.buttons || []).map((b, i) => ({ id: layer_el(d) + '-' + (n + i + 1), label: b.label || '', then: b.then || '' })); };
  // (the button of one of the flow's dialogs that runs an action, '' where none does)
  function runs_on(o, id) {
    for (const d of o.does || []) if (LAYERS.has(verb_of(d))) for (const b of layer_buttons(d)) if (b.then === id) return b.id;
    return '';
  }
  // (what the flow's dialogs ask, by id: the dialog's action and the question)
  function asked_in(o, id) {
    for (const d of o.does || []) if (LAYERS.has(verb_of(d))) for (const a of layer_asked(d)) if (a.id === id) return { d, a };
    return null;
  }
  // the inputs and buttons the flow's dialogs hold, as the page's elements are read (a step is done to them)
  function layer_parts(o) {
    const out = [];
    for (const d of o.does || []) {
      if (!LAYERS.has(verb_of(d))) continue;
      for (const a of layer_asked(d)) out.push({ id: a.id, label: a.label || a.id, type: a.kind === 'whole' ? 'number' : 'textfield', in_layer: d.id });
      for (const b of layer_buttons(d)) out.push({ id: b.id, label: b.label || b.id, type: 'button', in_layer: d.id });
    }
    return out;
  }
  // in words, as the reader says it: "opens the dialog things-recount-dialog on the row picked in things-list, asking things-recount-dialog-1"
  function layer_words(d) {
    let w = 'opens the ' + verb_of(d) + ' ' + layer_el(d);
    if (d.row) w += ' on the row picked in ' + d.row;
    const asked = layer_asked(d).map((a) => a.id);
    if (asked.length) w += ', asking ' + asked.join(', ');
    return w;
  }
  // an action's keys of its dialog, as describe gives them (every action has them; '' and [] where it opens none)
  function layer_described(app, o, d) {
    const k = verb_of(d), on = LAYERS.has(k);
    return {
      layer: on ? layer_el(d) : '', title: on ? element_of(app, o.page, layer_el(d)).label || '' : '',
      asked: on ? layer_asked(d) : [], buttons: on ? layer_buttons(d) : [], reads: on ? (d.shows || []).map(String) : [],
      says: on ? String(d.says || '') : '', runs_on: runs_on(o, d.id),
    };
  }
  // the file's form of a dialog's action (after its id, label and press): its element, the row it is
  // handed, the columns it shows, its line of words, what it asks, its buttons
  function layer_action_of(d, x) {
    const num = (v) => (/^-?\d+(\.\d+)?$/.test(String(v)) ? Number(v) : v);
    x[d.kind] = d.layer;
    if (d.row) x.row = d.row;
    if ((d.reads || []).length) x.shows = d.reads.slice();
    if (d.says) x.says = d.says;
    if ((d.asked || []).length) x.asks = d.asked.map((a) => { const y = { label: a.label }; if (a.kind) y.kind = a.kind; if (a.from !== '') y.from = num(a.from); if (a.to !== '') y.to = num(a.to); return y; });
    if ((d.buttons || []).length) x.buttons = d.buttons.map((b) => ({ label: b.label, then: b.then }));
    return x;
  }
  // its cards and lines in the graph (design.co's layer_cards and layer_links): an input card for each
  // thing it asks, a line to it, and a line to each action a button does next, saying the button's words
  function layer_graph(d, cards, links) {
    const k = verb_of(d);
    for (const a of layer_asked(d)) cards.push({ id: 'in:' + a.id, kind: 'input', label: a.label || a.id, words: (a.kind === 'whole' ? 'input, a whole number, asked in the ' : 'input, text, asked in the ') + k, ref: a.id });
    for (const a of layer_asked(d)) links.push({ from: 'do:' + d.id, to: 'in:' + a.id, says: 'asks', back: false });
    for (const b of layer_buttons(d)) if (b.then && b.then !== 'close') links.push({ from: 'do:' + d.id, to: 'do:' + b.then, says: b.label, back: false });
  }

  // where each card stands: a column by the longest path from what feeds nothing, rows stacked
  const CW = 164, CH = 50, GX = 104, GY = 14, PAD = 16;
  function layout(g) {
    const col = {}, known = new Set(g.cards.map((c) => c.id));
    const links = g.links.filter((l) => known.has(l.from) && known.has(l.to) && l.from !== l.to);
    for (const c of g.cards) col[c.id] = 0;
    for (let n = 0; n < g.cards.length; n++) {
      let moved = false;
      // (a back link, "the row picked" from a table's card to an action, may close a circle: it does not set a column)
      for (const l of links) if (!l.back && col[l.to] < col[l.from] + 1 && col[l.from] + 1 < g.cards.length) { col[l.to] = col[l.from] + 1; moved = true; }
      if (!moved) break;
    }
    const most = Math.max(0, ...Object.values(col)), at = {};
    for (let c = 0; c <= most; c++) {
      const here = g.cards.filter((x) => col[x.id] === c);
      const want = here.map((x, i) => {
        const fed = links.filter((l) => l.to === x.id && col[l.from] < c && at[l.from]).map((l) => at[l.from].y);
        return { x, i, y: c === 0 || !fed.length ? i * (CH + GY) : fed.reduce((s, v) => s + v, 0) / fed.length };
      });
      if (c > 0) want.sort((a, b) => a.y - b.y || a.i - b.i);
      let prev = -Infinity;
      const ys = want.map((w) => (prev = Math.max(w.y, prev + CH + GY)));
      // (a column's block is centred on where its cards want to be, then kept from overlapping)
      const over = ys.reduce((s, y, k) => s + (y - want[k].y), 0) / Math.max(1, ys.length);
      prev = -Infinity;
      want.forEach((w, k) => { const y = Math.max(0, ys[k] - over, prev + CH + GY); prev = y; at[w.x.id] = { x: c * (CW + GX), y, col: c }; });
    }
    const top = Math.min(0, ...Object.values(at).map((p) => p.y));
    for (const p of Object.values(at)) { p.x += PAD; p.y += PAD - top; }
    // (each back link runs in a lane of its own under the cards)
    const backs = links.filter((l) => l.back);
    backs.forEach((l, i) => { l.lane = i; });
    const width = PAD * 2 + (most + 1) * CW + most * GX, height = PAD * 2 + Math.max(CH, ...Object.values(at).map((p) => p.y - PAD + CH)) + 22 + backs.length * 14;
    return { at, links, width, height, col };
  }

  // a line from one card to another: right side to left side, square corners, around cards in between.
  // A back link (the row picked) leaves its card from below, runs under every card and comes into
  // the action's left side, as the agreed screen draws "the row picked".
  function route(L, l) {
    const a = L.at[l.from], b = L.at[l.to], x1 = a.x + CW, y1 = a.y + CH / 2, x2 = b.x, y2 = b.y + CH / 2;
    if (l.back) {
      const lane = Math.max(...Object.values(L.at).map((p) => p.y + CH)) + GY + 6 + 14 * (l.lane || 0), xs = a.x + CW / 2, xe = x2 - GX / 3 - 6 * (l.lane || 0);
      const yin = b.y + CH * 0.78;
      return { d: `M${xs},${a.y + CH} V${lane} H${xe} V${yin} H${x2 - 1}`, lx: xs, ly: a.y + CH, tx: x2, ty: yin, mx: (xs + xe) / 2, my: lane - 5 };
    }
    const between = Object.entries(L.at).filter(([id, p]) => p.col > a.col && p.col < b.col);
    const clear = (y) => !between.some(([, p]) => y > p.y - 6 && y < p.y + CH + 6);
    if (b.col === a.col + 1) { const xm = x1 + GX / 2; return { d: `M${x1},${y1} H${xm} V${y2} H${x2 - 1}`, lx: x1, ly: y1, tx: x2, ty: y2 }; }
    if (b.col > a.col + 1) {
      if (clear(y2)) { const xm = x1 + GX / 2; return { d: `M${x1},${y1} H${xm} V${y2} H${x2 - 1}`, lx: x1, ly: y1, tx: x2, ty: y2 }; }
      if (clear(y1)) { const xm = x2 - GX / 2; return { d: `M${x1},${y1} H${xm} V${y2} H${x2 - 1}`, lx: x1, ly: y1, tx: x2, ty: y2 }; }
      const lane = Math.max(...between.map(([, p]) => p.y + CH)) + GY / 2;
      return { d: `M${x1},${y1} H${x1 + GX / 2} V${lane} H${x2 - GX / 2} V${y2} H${x2 - 1}`, lx: x1, ly: y1, tx: x2, ty: y2 };
    }
    const lane = Math.max(...Object.values(L.at).map((p) => p.y + CH)) + GY / 2 + 4;
    return { d: `M${x1},${y1} H${x1 + GX / 3} V${lane} H${x2 - GX / 3} V${y2} H${x2 - 1}`, lx: x1, ly: y1, tx: x2, ty: y2 };
  }

  // ---- the definitions, read ----

  const app_key = (a) => a.id;
  const flow_now = () => { if (!F.open) return null; const [a, id] = F.open.split('::'); const A = F.apps[a]; return A ? A.flows.find((f) => f.o.id === id) || null : null; };
  const app_of_open = () => (F.open ? F.open.split('::')[0] : '');
  const newform = (a) => !!(a && F.apps[a.id]);

  async function describe(a) {
    const r = await (await helper('/flow/describe?at=' + a.at)).json();
    return r;
  }

  // A flow that says more than this page's cards can hold (a thing it takes, an action, a way to
  // start or a show's `while:` of a kind the forms do not know) is `kept`: its graph is the reader's
  // own (the cards and links `/flow/describe` gives), its cards are read and not changed here, and
  // Save writes its file as it was read, never from this page's model. Every form the design
  // package's README says has its cards and controls here (since 2026-11-20); this is the guard for
  // the forms the package gains later, until they have theirs.
  // The forms the package gained later on 2026-11-20 have theirs too: a question over an earlier
  // output (a combine whose how is `over`, its card beside the combine's), a notebook that gives the
  // table it keeps (`gives` on a notebook's action), several rows picked in a table (`{ rows: TABLE }`),
  // heads that sort a table (`sort` on a show), custom code's columns that are the data's (`more` on a
  // question) and a trace's spans (a show of an element of the kit's `spans`); a group drawn as a
  // layer (`layer` and `in` on a page's group) is the page's, held in its details.
  // And the Code page's forms: a name of the address that holds a value (`holds:` on an address
  // take, said as its `default`: the Input card's Holds), a code editor taken (the Input card's Edits
  // and the buttons its keys press) and code cells taken and shown (the component's cells: its editor
  // and the page's elements drawn in its cards); a text's look `listing` is the page's, as every look.
  // And the forms of the Simulation page's looks (2026-11-20) have theirs since 2026-11-21: an
  // element's looks its manifest declares (a list laid as a row, a button's weight, its width and a
  // row's own button, a table's height cap, a text's tone) on its panel and the press's card, a
  // group's grid and its buttons at its end on the group's panel, a chart's own title on the show's
  // chart card and the words custom code chooses once done (`done: { column }`) on the action's.
  // And a group's two forms (2026-11-21), a group shown only while something holds (`while:`) and a
  // grid's columns read from an output (`across: { reads, column }`), have theirs on the group's panel.
  const KNOWN_TAKES = new Set(['element', 'press', 'row', 'rows', 'output', 'address']), KNOWN_DOES = new Set(ACT_KINDS.map(([k]) => k));
  const KNOWN_STARTS = new Set(['press', 'opens', 'every', 'schedule', 'opening']), KNOWN_WHILE = new Set(WHILE_HOWS.concat(['told']));
  const beyond = (fl, kinds, els, groups) => (fl.takes || []).some((t) => !KNOWN_TAKES.has(t.what))
    || (fl.does || []).some((d) => d.kind && !KNOWN_DOES.has(d.kind)) || !!(fl.starts && !KNOWN_STARTS.has(fl.starts.how))
    || (fl.shows || []).some((s) => (s.while && s.while.how && !KNOWN_WHILE.has(s.while.how)) || (s.tone && !/^(by-sign|column:.+|above:[^:]*:.*)$/.test(s.tone)))
    || (fl.asks || []).some((a) => a.combine && a.combine.how && !['join', 'stack', 'add-up', 'over'].includes(a.combine.how))
    || (fl.takes || []).some((t) => t.what === 'address' && !!t.default && !HOLDS.includes(t.default))
    // (a table's pick let go by a row pressed in another of a take that is no row's: the checker's fault, kept as written)
    || (fl.takes || []).some((t) => (t.lets_go || []).length > 0 && t.what !== 'row' && t.what !== 'rows');

  // The keys of a flow the reader gives that this page knows (what `described` gives back). A flow
  // the reader gives another key of is kept by hand: shown as its file says it, Save leaving its
  // file as it was, and the page says which key; it is never read into a model that would drop it.
  const FLOW_KEYS = new Set(['id', 'file', 'label', 'page', 'reader', 'takes', 'asks', 'does', 'gives', 'shows', 'steps', 'after', 'on', 'writes', 'ends', 'starts', 'cards', 'links']);
  const unknown_keys = (fl) => Object.keys(fl || {}).filter((k) => !FLOW_KEYS.has(k));
  // (a value as the check says it, whatever it is: a key one side lacks is said as nothing)
  const said_as = (v) => (v === undefined ? 'nothing' : String(JSON.stringify(v)).slice(0, 300));

  async function load(folders) {
    // (every definition described at once)
    const mine = st.model.apps.filter((a) => a.newform);
    const told = await Promise.all(mine.map((a) => describe(a).catch((e) => ({ faults: ['the helper cannot describe this definition: ' + e.message], flows: [], pages: [], tables: [], samples: [], inputs: {}, app: {} }))));
    for (const [n, a] of mine.entries()) {
      const f = folders.find((x) => x.at === a.at) || { files: {} };
      const desc = told[n];
      const lead = {};
      for (const [name, text] of Object.entries(f.files)) lead[name] = lead_of(text);
      const elements = (desc.pages || []).flatMap((p) => p.elements || []);
      // (a number, and a table's row place, kept as a number: the file writes it plain; so is one the
      // file writes so, as what a dialog asks, which no element of the page is)
      let plain = {};
      try { plain = entered_in(S.parse(f.files['samples/inputs.yaml'] || '')); } catch (e) { /* the reader says what is wrong with it */ }
      const kept_as = (k, v) => { const e = elements.find((x) => x.id === k); return (e && (e.type === 'number' || e.type === 'table')) || typeof plain[k] === 'number' ? typed(v, 'number') : v; };
      // (in the order the file lists them)
      const inputs = {}, order = Object.keys(plain);
      for (const k of order) if (k in (desc.inputs || {})) inputs[k] = kept_as(k, desc.inputs[k]);
      for (const [k, v] of Object.entries(desc.inputs || {})) if (!(k in inputs)) inputs[k] = kept_as(k, v);
      F.apps[a.id] = {
        at: a.at, desc, lead, inputs, unsaid: order.filter((k) => !(k in inputs)), has_inputs: 'samples/inputs.yaml' in f.files, journeys: {},
        flows: (desc.flows || []).map((fl) => {
          // (a key of the reader's this page does not know: the flow kept by hand, and said so)
          const strange = unknown_keys(fl);
          const why = strange.length ? 'the reader gives ' + strange.map((k) => '`' + k + '`').join(', ') + ' of this flow, which this page does not know' : '';
          let o = null;
          if (!strange.length) o = from_described(fl, elements, desc.tables || []);
          else { try { o = from_described(fl, elements, desc.tables || []); } catch (e) { o = { id: fl.id, label: fl.label || '', page: fl.page || '', takes: [], asks: [], does: [], gives: [], shows: [], steps: [] }; } }
          const keep = !!why || beyond(fl, new Map(elements.map((e) => [e.id, e.type])), new Map(elements.map((e) => [e.id, e])), new Map((desc.pages || []).flatMap((p) => p.groups || []).map((g) => [g.id, g])));
          return { id: fl.id, file: fl.file, order: parts_order(f.files[fl.file]), o, kept: keep ? { text: f.files[fl.file] || '', cards: fl.cards || [], links: fl.links || [], does: fl.does || [], why } : null };
        }),
        build: null, run: null, tests: null, state: null, built_faults: [], played: {}, playing: null,
      };
      // (each flow's file as it was read, and its model then: Save writes a part of it unchanged as it was)
      for (const x of F.apps[a.id].flows) { x.text = f.files[x.file]; x.read = canon(flow_file(x.o, x.order).flow); }
      // (who may run each flow, where its file says: the reader's grants)
      for (const g of ((desc.grants || {}).flows || [])) { const x = F.apps[a.id].flows.find((y) => y.o.id === g.id); if (x && g.says) x.o['may-run'] = g.said.slice(); }
    }
    // (an input is what the kit's manifests call one)
    const kit_inputs = st.model.apps.flatMap((a) => S.parts_of(a)).filter((pt) => pt.role === 'input').map((pt) => pt.draws);
    if (kit_inputs.length) { INPUT_TYPES.clear(); for (const t of kit_inputs) INPUT_TYPES.add(t); }
    // (a page asked for with ?flow=app.flow opens on its flow)
    const want = new URLSearchParams(location.search).get('flow');
    if (want && want.includes('.')) { const [a, id] = want.split('.'); if (F.apps[a] && F.apps[a].flows.some((x) => x.o.id === id)) F.want = [a, id]; }
  }
  // (once the page has chosen its first page: the flow asked for, opened)
  function opened() { if (F.want) { open_flow(F.want[0], F.want[1], true); F.want = null; } }

  // ---- files: what Save writes for an app in the new form ----

  function text_of(app, file) {
    const A = F.apps[app.id];
    if (!A) return null;
    const lead = A.lead[file] || '';
    // (app.yaml read from its file: written over its text, what did not change keeping its lines)
    if (file === 'app.yaml') return (typeof app.text === 'string' && S.rewrite(app.text, app.raw, entry_lines)) || yaml(app.raw, false, lead);
    // (a page read from its file is written over the text it was read from: an element that did not
    // change keeps its lines and its quoting, as the file had them; a new page as this writer writes it)
    if (file.startsWith('pages/')) { const p = app.pages.find((x) => x.file === file); return !p ? null : (typeof p.text === 'string' && S.rewrite(p.text, { page: tidy_page(p.body) }, entry_lines)) || yaml({ page: tidy_page(p.body) }, false, lead); }
    if (A.journeys[file]) return A.journeys[file];
    if (file === 'samples/inputs.yaml') return inputs_text((st.texts[app.at] || {})[file], A.inputs, lead, A.unsaid);
    const fl = A.flows.find((x) => x.file === file);
    if (fl) return fl.kept ? fl.kept.text : parts_kept(fl, yaml(flow_file(fl.o, fl.order), true, lead));
    return null;
  }
  // (what samples/inputs.yaml holds: its entries stand under `inputs:`, or alone, as the reader takes both)
  const entered_in = (v) => { const own = v && v.inputs !== undefined ? v.inputs : v; return own && typeof own === 'object' && !Array.isArray(own) ? own : {}; };
  // (what the tests enter, over the file's text: a value that did not change stays as the file writes
  // it. So does one the reader gave nothing of, in its place: `unsaid`, one no element has, and every
  // one where it did not answer, as of a design with one file it cannot read)
  function inputs_text(text, inputs, lead, unsaid) {
    let old = null;
    try { old = typeof text === 'string' ? S.parse(text) : null; } catch (e) { /* not read: written anew, which Save does not do over it */ }
    if (!old) return yaml({ inputs }, false, lead);
    const was = entered_in(old), had = Object.keys(was), same_as = (k, v) => (Object.prototype.hasOwnProperty.call(was, k) && String(was[k]) === String(v) ? was[k] : v);
    const now = {}, stays = (k) => unsaid.includes(k) && !(k in inputs);
    let i = 0; // (the file's entries gone past)
    const past = (to) => { for (; i < had.length && (i < to || stays(had[i])); i++) if (stays(had[i])) now[had[i]] = was[had[i]]; };
    for (const [k, v] of Object.entries(inputs)) {
      past(had.indexOf(k));
      now[k] = same_as(k, v);
      if (had[i] === k || !(had[i] in inputs)) i++; // (itself, or the one it was called before)
    }
    past(had.length);
    return S.rewrite(text, had.length && was === old ? now : { ...old, inputs: now }, entry_lines);
  }
  // (an entry changed or new in a file written over its text: its lines as this page's writer
  // writes them, at the file's place: `pad` before each, `lead` (a list item's dash) before the first)
  const entry_lines = (k, v, pad, lead) => lines_of(k, v, false, pad, lead), flow_lines = (k, v, pad, lead) => lines_of(k, v, true, pad, lead);
  const lines_of = (k, v, flowish, pad, lead) => yaml({ [k]: v }, flowish).replace(/\n$/, '').split('\n').map((l, i) => (i === 0 && lead !== undefined ? lead : pad) + l);
  // (a value as one text whatever the order of its keys: what a part is, read and now)
  function canon(v) {
    if (Array.isArray(v)) return '[' + v.map(canon).join(',') + ']';
    if (v && typeof v === 'object') return '{' + Object.keys(v).filter((k) => v[k] !== undefined).sort().map((k) => JSON.stringify(k) + ':' + canon(v[k])).join(',') + '}';
    return JSON.stringify(v === undefined ? null : v);
  }
  // a flow's file's lines: those up to `flow:`, then each part under it (a key at two spaces and
  // the lines under it)
  function file_parts(text) {
    const lines = String(text || '').replace(/^\uFEFF|\n$/g, '').split('\n'), head = [], parts = [];
    let i = 0;
    while (i < lines.length && lines[i] !== 'flow:') head.push(lines[i++]);
    if (i < lines.length) head.push(lines[i++]);
    for (; i < lines.length; i++) {
      const m = /^ {2}([a-z-]+):/.exec(lines[i]);
      if (m) parts.push({ key: m[1], lines: [lines[i]] });
      else if (parts.length) parts[parts.length - 1].lines.push(lines[i]);
      else head.push(lines[i]);
    }
    return { head, parts };
  }
  // (the comments and blank lines at the end of each of `xs`, a part's lines or an item's, stand with
  // the next: taken off them and given as those above each, and those under the last)
  function above_each(xs) {
    const ups = [];
    let under = [];
    for (const ls of xs) {
      ups.push(under);
      let n = ls.length;
      while (n > 1 && /^\s*(#|$)/.test(ls[n - 1])) n--;
      under = ls.splice(n);
    }
    return { ups, under };
  }
  // What Save writes of a flow read from its file: the file as it was where nothing of the flow
  // changed, else each part that did not change as its file had it and the others as written now
  // (a flow's file is never written over in a form of the page's own where its words still hold).
  // The comments above a part stand with it, and go where it goes, as `rewrite` keeps a page's.
  function parts_kept(fl, made) {
    if (typeof fl.text !== 'string' || !fl.read) return made;
    const now = flow_file(fl.o, fl.order).flow;
    if (canon(now) === fl.read) return fl.text;
    const was = JSON.parse(fl.read), old = file_parts(fl.text), mine = file_parts(made);
    if (!old.head.includes('flow:')) return made;
    const out = old.head.slice(), { ups, under } = above_each(old.parts.map((x) => x.lines));
    const top = S.headed(ups, () => 2, (n) => mine.parts.some((p) => p.key === old.parts[n].key));
    for (const p of mine.parts) {
      const n = old.parts.findIndex((x) => x.key === p.key);
      if (n < 0) { out.push(...p.lines); continue; }
      out.push(...top.by[n]);
      if (p.key in was && canon(was[p.key]) === canon(now[p.key])) out.push(...old.parts[n].lines);
      else out.push(...(items_kept(old.parts[n].lines, p.lines, was[p.key], now[p.key]) || part_over(old.parts[n].lines, p.key, was[p.key], now[p.key]) || p.lines));
    }
    return out.concat(top.left, under).join('\n') + '\n';
  }
  // A part that changed and is no list of items on lines of their own (the label, a timer, a list on
  // one line), written over its own lines: the comment at a line's end stays. Null where it cannot be.
  function part_over(lines, key, was, now) {
    const cut = lines.map((l) => l.slice(Math.min(2, l.length)));
    if (lines.slice(1).some((l) => l.trim() && !l.startsWith('  '))) return null;
    try {
      const old = S.parse(cut.join('\n') + '\n'), want = { [key]: said_kept(old[key], was, now) };
      const over = S.rewrite(cut.join('\n') + '\n', want, flow_lines);
      return canon(S.parse(over)) === canon(want) ? over.replace(/\n$/, '').split('\n').map((l) => (l ? '  ' + l : l)) : null;
    } catch (e) { return null; }
  }
  // A list part that changed: each of its items that did not change keeps its lines as the file had
  // them (its key order, its comments, a spelling of the README's two), the others as written now;
  // the comments above an item go where it goes. Null where the file's items cannot be told apart by
  // their lines.
  function items_kept(old_lines, made_lines, was, now) {
    const split = (lines) => {
      const head = [lines[0]], items = [];
      for (const l of lines.slice(1)) {
        if (/^ {4}- /.test(l)) items.push([l]);
        else if (items.length) items[items.length - 1].push(l);
        else head.push(l);
      }
      return { head, items };
    };
    if (!Array.isArray(was) || !Array.isArray(now)) return null;
    const a = split(old_lines), b = split(made_lines);
    if (a.items.length !== was.length || b.items.length !== now.length || !/^ {2}[a-z-]+:\s*(#|$)/.test(old_lines[0])) return null;
    // (an item changed where it stood: written over its own lines, so only its changed key's lines
    // change, as `rewrite` writes a page's element: a map the file wrote on one line stays on one)
    const from = found_in(was, now), { ups, under } = above_each(a.items), top = S.headed(ups, () => 4, (n) => from.includes(n));
    const out = a.head.slice();
    now.forEach((item, j) => {
      const n = from[j];
      if (n < 0) return void out.push(...b.items[j]);
      out.push(...top.by[n], ...(canon(was[n]) === canon(item) ? a.items[n] : item_over(a.items[n], was[n], item) || b.items[j]));
    });
    return out.concat(top.left, under);
  }
  // (which of the items `was` each one `now` is, as `S.found` tells it, whatever the order of their keys)
  const found_in = (was, now) => S.found(JSON.parse(canon(was)), JSON.parse(canon(now)), () => false);
  // (an item's lines, `- ` at four spaces, written over for its value now; null where they cannot be,
  // or where what they say read back is not the value. A key the file says that the flow's model
  // does not hold, as a candle's `every: 1` at its default, is said again where it was)
  function item_over(lines, was, now) {
    if (!now || typeof now !== 'object' || Array.isArray(now) || !/^ {4}- \S/.test(lines[0] || '')) return null;
    const pad = ' '.repeat(6), one = lines.length === 1 && /^ {4}- \{.*\}\s*(#.*)?$/.test(lines[0]);
    if (!one && lines.slice(1).some((l) => l.trim() && !l.startsWith(pad))) return null;
    const text = one ? 'x: ' + lines[0].slice(6) + '\n' : [lines[0].slice(6)].concat(lines.slice(1).map((l) => l.slice(Math.min(6, l.length)))).join('\n') + '\n';
    let made, back, want;
    try { const old = S.parse(text); want = said_kept(one ? old.x : old, was, now); made = S.rewrite(text, one ? { x: want } : want); back = S.parse(made); } catch (e) { return null; }
    if (typeof made !== 'string' || !back || canon(one ? back.x : back) !== canon(want)) return null;
    // (an item the file wrote on one line, `- { … }`: on one line again)
    if (one) return /^x: \{.*\}\s*(#.*)?\n$/.test(made) ? ['    - ' + made.slice(3, -1)] : null;
    const ls = made.replace(/\n$/, '').split('\n');
    return ['    - ' + ls[0]].concat(ls.slice(1).map((l) => (l ? pad + l : l)));
  }
  // (the value now, with what the file says (`old`) that the model as read (`was`) did not hold. What
  // is as it was read stays as the file has it, in the file's own words and order, or left out, as a
  // question's `runs: live` may be; a list's items are held each to the one it was)
  function said_kept(old, was, now) {
    const map = (v) => v !== null && typeof v === 'object' && !Array.isArray(v);
    const as_read = (x, y) => x !== undefined && canon(x) === canon(y);
    if (old !== undefined && as_read(was, now)) return old;
    if ([old, was, now].every(Array.isArray) && old.length === was.length) {
      const from = found_in(was, now);
      return now.map((x, i) => (from[i] < 0 ? x : said_kept(old[from[i]], was[from[i]], x)));
    }
    if (!map(old) || !map(now)) return now;
    const out = {};
    for (const k of Object.keys(old)) {
      if (now[k] !== undefined) out[k] = said_kept(old[k], map(was) ? was[k] : undefined, now[k]);
      else if (!map(was) || was[k] === undefined) out[k] = old[k];
    }
    for (const k of Object.keys(now)) if (now[k] !== undefined && !(k in out) && !(map(was) && as_read(was[k], now[k]))) out[k] = now[k];
    return out;
  }
  // (a page's file with nothing empty in it)
  function tidy_page(b) {
    const out = {};
    for (const k of Object.keys(b || {})) if (!(Array.isArray(b[k]) && !b[k].length) && b[k] !== undefined) out[k] = b[k];
    return out;
  }

  // What this page wrote, held to what the reader reads back: thing by thing and key by key, every
  // key the reader gives (a key it gives that the page's model does not hold is a difference too)
  function held_to(mine, theirs) {
    if (Array.isArray(mine)) return Array.isArray(theirs) && mine.length === theirs.length && mine.every((m, i) => held_to(m, theirs[i]));
    if (mine && typeof mine === 'object') {
      if (!theirs || typeof theirs !== 'object' || Array.isArray(theirs)) return false;
      const ks = new Set(Object.keys(mine).concat(Object.keys(theirs)));
      return [...ks].every((k) => held_to(mine[k], theirs[k]));
    }
    return JSON.stringify(mine) === JSON.stringify(theirs);
  }

  // (an app changed here since it was written is not what the reader has read: it is held to the
  // reader's answer after the Save that writes that too)
  const unsaved = (app) => [...st.dirty].some((k) => k.startsWith(app + '::'));
  // (after Save: who may see each page and run each flow, as the reader works it out, is what the
  // grid shows)
  function grants_held(app, theirs) {
    if (!theirs || unsaved(app)) return;
    const g = grants_of(app);
    for (const p of g.pages) { const t = (theirs.pages || []).find((x) => x.id === p.id); if (t && t.see.join(' ') !== p.see.join(' ')) F.check.push('app.yaml: who may see ' + p.id + ' is read back as ' + t.see.join(', ') + ', not ' + p.see.join(', ')); }
    for (const f of g.flows) { const t = (theirs.flows || []).find((x) => x.id === f.id); if (t && t.run.join(' ') !== f.run.join(' ')) F.check.push(f.fl.file + ': who may run ' + f.id + ' is read back as ' + t.run.join(', ') + ', not ' + f.run.join(', ')); }
    if ((theirs.when_refused === 'hide') !== g.hide) F.check.push('app.yaml: when-refused is read back as ' + theirs.when_refused);
  }

  // after Save: the reader asked again, and held to what was written
  async function saved(wrote) {
    F.check = [];
    // (what was written is now what the file holds)
    for (const a of st.model.apps) {
      const A = F.apps[a.id];
      if (!A) continue;
      for (const fl of A.flows) if (!fl.kept && (wrote || []).includes(a.id + '::' + fl.file)) { const t = text_of(a, fl.file); fl.text = t; fl.read = canon(flow_file(fl.o, fl.order).flow); }
    }
    const now = Date.now();
    for (const key of wrote || []) (F.saved_at || (F.saved_at = {}))[key.split('::')[0]] = now;
    for (const a of st.model.apps) {
      const A = F.apps[a.id];
      if (!A) continue;
      try { A.desc = await describe(a); } catch (e) { F.check.push(a.id + ': not described again: ' + e.message); continue; }
      for (const fl of A.flows) {
        if (fl.kept) continue;
        const theirs = (A.desc.flows || []).find((x) => x.id === fl.o.id);
        if (unsaved(a.id)) continue;
        const mine = described(a.id, fl);
        if (!theirs) { F.check.push(fl.file + ': the reader found no flow ' + fl.o.id); continue; }
        // (a key the reader now gives that this page does not know: the flow is kept by hand from here, its file as it is now)
        const strange = unknown_keys(theirs);
        if (strange.length) {
          const why = 'the reader gives ' + strange.map((k) => '`' + k + '`').join(', ') + ' of this flow, which this page does not know';
          fl.kept = { text: fl.text || '', cards: theirs.cards || [], links: theirs.links || [], does: theirs.does || [], why };
          F.check.push(fl.file + ': kept by hand: ' + why + '; Save leaves its file as it is');
          continue;
        }
        for (const k of new Set(Object.keys(mine).concat(Object.keys(theirs)))) if (!held_to(mine[k], theirs[k])) F.check.push(fl.file + ': `' + k + '` is read back as ' + said_as(theirs[k]) + ', not ' + said_as(mine[k]));
      }
      const wrote = JSON.stringify(Object.keys(A.inputs).sort().map((k) => [k, String(A.inputs[k])])), read = unsaved(a.id) ? wrote : JSON.stringify(Object.keys(A.desc.inputs || {}).sort().map((k) => [k, String(A.desc.inputs[k])]));
      if (wrote !== read) F.check.push('samples/inputs.yaml is read back as ' + read + ', not ' + wrote);
      A.has_inputs = true;
      grants_held(a.id, A.desc.grants);
    }
  }

  function problems() {
    const out = [];
    for (const a of st.model.apps) {
      const A = F.apps[a.id];
      if (!A) continue;
      // (a fault is said once: the reader's, then what Build adds; one about a flow is its file's)
      // (and where describe says one is: its file and the thing it names, as the Studio's own check did)
      const placed = new Map((A.desc.faults_at || []).map((x) => [x.says, x]));
      const seen = new Set(), put = (file, says) => {
        if (seen.has(says)) return;
        seen.add(says);
        const m = /^flow ([a-z0-9-]+)/.exec(says), fl = m && A.flows.find((x) => x.o.id === m[1]), at = placed.get(says);
        // (a page's fault that starts with an element's id, as `x is a wobble, which…`: at that element)
        const em = !at && !fl && /^pages\//.test(file) && /^([A-Za-z][A-Za-z0-9_-]*)[ :]/.exec(says), named = em && st.ix.by.get(a.id + '.' + em[1]);
        out.push({ app: a.id, file: at && at.file ? at.file : fl ? fl.file : file, at: at ? at.at : named ? em[1] : '', says });
      };
      for (const p of A.desc.pages || []) for (const says of p.faults || []) put('pages/' + p.id + '.yaml', says);
      for (const says of A.desc.faults || []) put('', says);
      for (const says of A.built_faults || []) put('Build', says);
    }
    for (const says of F.check) out.push({ app: '', file: 'read back', at: '', says });
    return out;
  }

  // what the Studio's own check (spec.js) says, where the reader does not say it: an app not in the
  // new form (its definition is the Studio's to read), or one with a change typed and not saved yet
  // (the reader reads what is saved; these are marked `typed`). A saved definition's faults are
  // describe's alone (problems).
  function typed_checks() {
    const unsaved = (app) => [...st.dirty].some((k) => k.startsWith(app + '::'));
    // (a fault the reader says of what is saved is said once: not again beside it as its typed twin,
    // in the Studio's words, of the same thing of the same file)
    const said = problems(), saved = new Set(said.map((x) => x.app + '\n' + x.says));
    const things = new Set(said.filter((x) => x.at).map((x) => x.app + '\n' + (x.file || '') + '\n' + x.at));
    const twin = (x) => saved.has(x.app + '\n' + x.says) || (!!x.at && things.has(x.app + '\n' + (x.file || '') + '\n' + x.at));
    return S.check(st.model).filter((x) => !x.app || !F.apps[x.app] || unsaved(x.app)).filter((x) => !(x.app && F.apps[x.app] && twin(x))).map((x) => (x.app && F.apps[x.app] ? Object.assign({}, x, { typed: true }) : x));
  }

  // ---- changing things ----

  // (a change marks its file, and the page is drawn again once the press or the Tab is done,
  // with the control in hand kept in hand. A change of a value only is drawn again around
  // the card's panel, which is kept as it is: a press landing on it is not lost. A change of
  // what the panel holds (a field more or less) draws the panel again, but never while a
  // pointer is down: the press finishes on the control it began on, then the panel is drawn.)
  function mark(app, file) {
    st.dirty.add(app + '::' + file);
    F.changed_at[app] = Date.now();
    soft();
  }
  let pending = 0, down = false, waiting = false, only_values = true;
  document.addEventListener('pointerdown', () => { down = true; }, true);
  const up = () => { down = false; if (waiting) { clearTimeout(pending); pending = setTimeout(redraw, 0); } };
  document.addEventListener('pointerup', up, true);
  document.addEventListener('pointercancel', up, true);
  function later(values) {
    if (!values) only_values = false;
    waiting = true;
    clearTimeout(pending);
    pending = setTimeout(redraw, 0);
  }
  const soft = () => later(true);
  function redraw() {
    if (down) return; // (drawn when the pointer is let go)
    // (a choice being typed into a select is not cut short: its words are read for a second)
    const at = document.activeElement;
    if (at && at.tagName === 'SELECT' && at._typed && Date.now() - at._typed < 1000) {
      if (!at._held) { at._held = true; at.addEventListener('blur', () => { at._typed = 0; later(true); }, { once: true }); }
      pending = setTimeout(redraw, 1000 - (Date.now() - at._typed) + 20);
      return;
    }
    const k = at && at.dataset && at.dataset.k;
    waiting = false;
    F.soft = only_values; only_values = true;
    st.ix = S.index(st.model);
    try { draw(); } finally { F.soft = false; }
    const now = document.activeElement;
    if (k && (!now || now === document.body || !now.isConnected || now.dataset.k !== k)) {
      const again = [...document.querySelectorAll('[data-k="' + CSS.escape(k) + '"]')].find((e) => e.offsetParent !== null);
      if (again) again.focus();
    }
  }

  const page_of = (app, id) => { const a = S.app_of(st.model, app); return a && a.pages.find((p) => p.id === id); };
  const body_of = (app, id) => { const p = page_of(app, id); if (!p) return null; if (!p.body) p.body = { id: p.id }; return p.body; };

  // an element put on a page at the end of its section's elements (before the section's dialogs and
  // drawers, which Build writes after the rest of a section: they take no room where they stand)
  function put_element(app, page_id, el) {
    const b = body_of(app, page_id);
    const list = b.elements || (b.elements = []);
    let at = -1;
    list.forEach((e, i) => { if (e && e.group === el.group && (LAYERS.has(el.type) || !LAYERS.has(e.type))) at = i; });
    if (at < 0) list.push(el); else list.splice(at + 1, 0, el);
    mark(app, page_of(app, page_id).file);
  }
  function put_group(app, page_id, id, label) {
    const b = body_of(app, page_id);
    const gs = b.groups || (b.groups = []);
    if (!gs.some((g) => g.id === id)) gs.push({ id, label });
    mark(app, page_of(app, page_id).file);
  }
  function drop_element(app, page_id, id) {
    const b = body_of(app, page_id);
    if (!b || !b.elements) return;
    const i = b.elements.findIndex((e) => e && e.id === id);
    if (i >= 0) { b.elements.splice(i, 1); mark(app, page_of(app, page_id).file); }
  }
  // (is an element another flow's too: then it stays on the page)
  const used_elsewhere = (app, fl, id) => F.apps[app].flows.some((x) => x !== fl && JSON.stringify(flow_file(x.o)).includes('"' + id + '"'));

  // an id changed wherever the app's flows, its page and its samples speak of it
  function rename(app, kind, was, now, giver) {
    if (!was || was === now) return;
    follow(S.app_of(st.model, app), kind, was, now, giver); // (page.js)
    if (F.sel && F.sel.endsWith(':' + was)) F.sel = F.sel.slice(0, -was.length) + now;
  }

  // ---- opening ----

  function open_flow(app, id, quiet) {
    F.open = app + '::' + id; F.mode = 'flow'; F.sel = ''; F.adding = ''; F.draft = null; F.confirm = '';
    const fl = flow_now();
    st.flow = ''; st.step = -1;
    if (fl && fl.o.page) open_page(app, fl.o.page);
    else st.app = app;
    if (!quiet) draw();
    state_of(app);
  }

  async function state_of(app) {
    const A = F.apps[app];
    try { A.state = await (await helper('/flow/state?at=' + A.at)).json(); } catch (e) { A.state = null; }
    if (A.state && A.state.running && !A.run) A.run = { running: true, url: A.state.url, port: A.state.port, already: true };
    if (F.mode === 'run') later(true);
  }

  // ---- drawing: small things ----

  function el(tag, attrs, ...kids) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === undefined || v === null || v === false) continue;
      if (k === 'class') e.className = v;
      else if (k === 'text') e.textContent = v;
      else if (k.startsWith('on')) e[k] = v;
      else if (k === 'k') e.dataset.k = v;
      else if (k === 'value') e.value = v;
      else if (k === 'checked') e.checked = !!v;
      else if (k === 'disabled') e.disabled = !!v;
      else e.setAttribute(k, v === true ? '' : v);
    }
    for (const c of kids.flat()) if (c !== null && c !== undefined && c !== false) e.append(c instanceof Node ? c : document.createTextNode(String(c)));
    return e;
  }
  let uid = 0;
  // a labelled field: <label for> and its control
  function fld(words, control, hint) {
    if (!control.id) control.id = 'fv-' + (++uid);
    const row = el('div', { class: 'fv-field' }, el('label', { for: control.id, text: words }), control);
    if (hint) row.append(el('span', { class: 'fv-hint', text: hint }));
    return row;
  }
  const text = (k, value, change, more) => el('input', { type: 'text', k, value: value === undefined || value === null ? '' : String(value), spellcheck: 'false', autocomplete: 'off', onchange: (ev) => change(ev.target.value.trim()), ...(more || {}) });
  const num = (k, value, change) => el('input', { type: 'number', k, value: value === undefined || value === null ? '' : String(value), onchange: (ev) => change(ev.target.value.trim()) });
  function pick(k, options, value, change, more) {
    // (a choice of what it already holds changes nothing: a draft's resets, as a page chosen again
    // emptying what a go hands, are for a choice that changes it)
    const s = el('select', { k, onchange: (ev) => { if (ev.target.value === s._chosen) return; s._chosen = ev.target.value; change(ev.target.value); }, onkeydown: (ev) => { if (ev.key.length === 1) s._typed = Date.now(); }, ...(more || {}) });
    for (const o of options) { const [v, w] = Array.isArray(o) ? o : [o, o]; const opt = el('option', { value: v, text: w }); if (v === value) opt.selected = true; s.append(opt); }
    if (!options.some((o) => (Array.isArray(o) ? o[0] : o) === value)) s.selectedIndex = options.length ? 0 : -1;
    else s._chosen = value;
    return s;
  }
  const tick = (k, words, on, change, name) => { const c = el('input', { type: 'checkbox', k, checked: on, 'aria-label': name || words, onchange: (ev) => change(ev.target.checked) }); return el('label', { class: 'fv-tick' }, c, words); };
  const button = (words, act, more) => el('button', { type: 'button', text: words, onclick: act, ...(more || {}) });
  const human = (id) => { const s = String(id || '').replace(/[-_]+/g, ' ').trim(); return s ? s[0].toUpperCase() + s.slice(1) : ''; };

  // ---- ids: one nothing in the app uses, suggested as the label is typed ----

  const used_id = (app, x) => !!st.ix.by.get(app + '.' + x);
  // (a component's: its label's id and its kind, movers-table; anything else's: a number at the end)
  function free_id(app, words, kind, taken) {
    const busy = taken || ((x) => used_id(app, x));
    let base = slug(words || '');
    if (!base) return '';
    if (!busy(base)) return base;
    if (kind) { if (!busy(base + '-' + kind)) return base + '-' + kind; base = base + '-' + kind; }
    for (let n = 2; ; n++) if (!busy(base + '-' + n)) return base + '-' + n;
  }
  // what is wrong with an id as it is typed ('' when nothing is)
  function id_fault(app, x, was, taken) {
    if (!x) return '';
    if (!/^[A-Za-z][A-Za-z0-9_-]*$/.test(x)) return 'an id is a letter, then letters, digits, - or _';
    if (x !== was && (taken ? taken(x) : used_id(app, x))) return 'the id ' + x + ' is used already in this app';
    return '';
  }
  // a Label and an Id field: while the card is new and its id not typed, the id follows the label
  // (a free one); a clash is said beside the id as it is typed
  function label_and_id(app, d, was, keys, opts) {
    const o = opts || {}, taken = o.taken, kind = o.kind || '';
    const said = el('span', { class: 'fv-clash', role: 'status', 'aria-live': 'polite' });
    const say = () => { said.textContent = id_fault(app, d.id, was, taken); };
    const id = text(keys[1], d.id, (v) => { d.id = o.slugged ? slug(v) : v; d.id_typed = true; o.changed && o.changed(); soft(); }, { oninput: (ev) => { d.id = ev.target.value.trim(); d.id_typed = true; say(); } });
    const label = text(keys[0], d.label, (v) => { d.label = v; o.changed && o.changed(); soft(); }, {
      oninput: (ev) => {
        if (was !== null || d.id_typed) return;
        d.id = free_id(app, ev.target.value, typeof kind === 'function' ? kind() : kind, taken);
        id.value = d.id; say();
      },
    });
    say();
    const id_row = fld(o.id_words || 'Id', id, o.hint);
    id_row.insertBefore(said, id_row.children[2] || null);
    return [fld(o.label_words || 'Label', label), id_row];
  }

  // (an ordered pick of some of a list: ticked ones first, in their order, moved up and down)
  function ordered(k, all, chosen, change) {
    const box = el('div', { class: 'fv-order' });
    const now = chosen.filter((c) => all.includes(c)).concat(chosen.filter((c) => !all.includes(c)));
    const rest = all.filter((c) => !now.includes(c));
    now.forEach((c, i) => {
      const row = el('div', { class: 'fv-ord on' }, tick(k + '.' + c, c, true, () => change(now.filter((x) => x !== c)), c + ', chosen ' + (i + 1) + ' of ' + now.length));
      const up = button('↑', () => { const n = now.slice(); [n[i - 1], n[i]] = [n[i], n[i - 1]]; change(n); }, { title: 'Earlier', 'aria-label': 'Move ' + c + ' earlier', k: k + '.' + c + '.up', disabled: i === 0 });
      const down = button('↓', () => { const n = now.slice(); [n[i + 1], n[i]] = [n[i], n[i + 1]]; change(n); }, { title: 'Later', 'aria-label': 'Move ' + c + ' later', k: k + '.' + c + '.down', disabled: i === now.length - 1 });
      row.append(el('span', { class: 'fv-n', text: String(i + 1) }), up, down);
      box.append(row);
    });
    for (const c of rest) box.append(el('div', { class: 'fv-ord' }, tick(k + '.' + c, c, false, () => change(now.concat([c])), c + ', not chosen')));
    return box;
  }

  // a section of the page: one it has, or a new one (label and id)
  function section_pick(app, page_id, d, k) {
    const p = page_of(app, page_id), gs = (p && p.body && p.body.groups) || [];
    const box = el('div', { class: 'fv-sub' });
    // (a button may stand in a toolbar of the page instead, as the palette offers it)
    const bars = k === 'btn' ? (((p && p.body && p.body.elements) || []).filter((e) => e && e.type === 'toolbar' && e.id)) : [];
    const opts = gs.map((g) => [g.id, g.label + '  (' + g.id + ')']).concat(bars.map((t) => [t.id, 'in the toolbar ' + (t.label || t.id) + '  (' + t.id + ')'])).concat([['+new', 'A new section…']]);
    if (!d.group) d.group = gs.length ? gs[gs.length - 1].id : '+new';
    box.append(fld('Section', pick(k + '.section', opts, d.group, (v) => { const more = (v === '+new') !== (d.group === '+new'); d.group = v; d.group_chosen = true; d.touch && d.touch(); later(!more); })));
    if (d.group === '+new') {
      const g = { id: d.gid, label: d.glabel };
      const [name, id] = label_and_id(app, g, null, [k + '.section.label', k + '.section.id'], {
        label_words: 'Section name', id_words: 'Section id', slugged: true,
        changed: () => { d.glabel = g.label; d.gid = g.id; d.gid_typed = g.id_typed; d.touch && d.touch(); },
      });
      g.id_typed = d.gid_typed;
      // (the id follows the name as it is typed, into the draft too)
      const ln = name.querySelector('input'), inp = ln.oninput;
      ln.oninput = (ev) => { inp(ev); d.gid = g.id; };
      box.append(name, id);
    }
    return box;
  }
  // (the section chosen, made where it is new; '' where it cannot be)
  function section_made(app, page_id, d) {
    if (d.group !== '+new') return d.group;
    if (!d.gid || !d.glabel) return '';
    put_group(app, page_id, d.gid, d.glabel);
    d.group = d.gid;
    return d.gid;
  }

  // ---- drawing: the flows of an app (under the stage in Page mode, in the rail otherwise) ----

  const full = () => { const a = app_now(); return !!((F.mode === 'flow' || F.mode === 'run' || F.mode === 'links') && flow_now()) || ((F.mode === 'new' || F.mode === 'flow' || F.mode === 'links') && newform(a)) || (F.mode === 'grants' && !!F.apps[F.grants_app]); };

  function flow_buttons(app, into, li) {
    const A = F.apps[app.id];
    const put = (n) => into.append(li ? el('li', { class: 'fv-li' }, n) : n);
    if (!A.flows.length) into.append(el(li ? 'li' : 'p', { class: 'fv-none', text: 'None yet' }));
    for (const fl of A.flows) {
      const on = F.open === app.id + '::' + fl.o.id;
      const p = page_of(app.id, fl.o.page);
      const b = button('', () => { if (on && F.mode !== 'page' && li) { F.mode = 'page'; draw(); } else if (!on || F.mode === 'page' || F.mode === 'new') open_flow(app.id, fl.o.id); }, { class: 'fv-flow' + (on && F.mode !== 'new' ? ' on' : ''), k: 'flow.' + fl.o.id, title: fl.o.label || fl.o.id, 'aria-current': on && F.mode !== 'new' ? 'true' : null });
      b.append(el('span', { text: human(fl.o.id) }), el('small', { text: p ? p.meta.label : fl.o.page || 'no page' }));
      if (!li) { const o = outcome(app.id, fl); if (o) b.append(o); }
      put(b);
    }
    put(button('+ New flow', () => { st.app = app.id; F.mode = 'new'; F.draft = null; F.open = ''; F.about = null; F.dropping = false; draw(); }, { class: 'fv-new' + (F.mode === 'new' && st.app === app.id ? ' on' : ''), k: 'newflow.' + app.id }));
    put(button('Who may…', () => open_grants(app.id), { class: 'fv-new', k: 'grants.' + app.id, title: 'Who may see each page and run each flow' }));
  }

  // (a flow's last outcome in the rail: its unit test and its play; a flow never run shows nothing)
  function outcome(app, fl) {
    const A = F.apps[app], t = test_of(A, fl), marks = [];
    if (t) marks.push(el('span', { class: 'fv-out ' + (t.ok ? 'ok' : 'no'), text: (t.ok ? '✓' : '✗') + ' test', title: 'its unit test ' + (t.ok ? 'passed' : 'failed' + (t.says ? ': ' + t.says : '')) }));
    const by = SURFACES.map(([sf, w]) => [w, played_on(A, fl.o.id, sf)]);
    if (by.some(([, x]) => x.state)) {
      const now = by.filter(([, x]) => x.state === 'playing' || x.state === 'waiting').length;
      const no = by.filter(([, x]) => x.state === 'no').map(([w]) => w), done = by.filter(([, x]) => x.state === 'ok' || x.state === 'no').length;
      const words = now ? '… playing' : no.length ? '✗ ' + no.join(', ') : !done ? '– not played' : done === 4 ? '✓ played on all 4' : '✓ played on ' + done;
      marks.push(el('span', { class: 'fv-out ' + (now || !done ? 'wait' : no.length ? 'no' : 'ok'), text: words, title: by.map(([w, x]) => w + ': ' + (x.state === 'no' ? x.words : x.state === 'left' ? 'not played: ' + x.words : x.state || 'not played')).join('\n') }));
    }
    return marks.length ? el('span', { class: 'fv-outs' }, ...marks) : null;
  }

  // Page mode: every new-form app's flows, under the stage
  function draw_list() {
    const fl_ul = $('flows');
    if (full()) return;
    for (const app of st.model.apps) {
      if (!F.apps[app.id]) continue;
      fl_ul.append(el('li', { class: 'kindh', text: 'Flows of ' + app.name }));
      flow_buttons(app, fl_ul, true);
      if (F.apps[app.id].flows.length) fl_ul.append(el('li', { class: 'fv-li' }, button('The app\'s links', () => open_links(app.id), { class: 'fv-new', k: 'links.' + app.id, title: 'Every flow of ' + app.name + ', and what links them' })));
    }
  }

  // the rail at the left of the flow view: the app's flows, a new one, and its problems
  function rail(a) {
    const box = el('nav', { class: 'fv-rail', 'aria-label': 'Flows of ' + a.name });
    box.append(el('h2', { text: 'Flows of ' + a.name }));
    const list = el('div', { class: 'fv-rlist' });
    flow_buttons(a, list, false);
    box.append(list);
    const A = F.apps[a.id];
    if (A.flows.length) box.append(button('The app\'s links', () => open_links(a.id), { k: 'links.' + a.id, class: 'fv-new', title: 'Every flow of ' + a.name + ', and what links them' }));
    if (A.flows.length) box.append(button(F.busy === 'play' && A.playing && A.playing.flows.length > 1 ? 'Running all…' : 'Run all', () => run_all(a.id), { k: 'flow.runall', class: 'fv-runall', disabled: !!F.busy, title: 'Play every flow of ' + a.name + ' on Web, Phone, VR and AR (about ' + 13 * A.flows.length + ' s), starting the preview first when it is not running' }));
    const bad = problems_of(a.id);
    box.append(el('h2', { text: 'Problems' + (bad.length ? ' (' + bad.length + ')' : '') }));
    const pl = el('ul', { class: 'fv-problems' });
    bad.forEach((x, i) => {
      const words = (x.typed ? 'typed, not saved · ' : '') + [x.file, x.at].filter(Boolean).join(' · ') + ': ' + x.says;
      pl.append(el('li', {}, button(words, () => press_problem(x), { class: 'fv-prob', k: 'problem.' + i, title: 'Show where it is' })));
    });
    if (!bad.length) pl.append(el('li', { class: 'fv-none', text: 'none' }));
    box.append(pl);
    return box;
  }
  // (an app's problems: the Studio's own reading, the reader's, Build's)
  const problems_of = (app) => typed_checks().filter((x) => x.app === app).concat(problems().filter((x) => x.app === app || !x.app));

  // a problem pressed: a fault that names a flow opens it, with the card it names chosen
  function press_problem(x) {
    const m = /^flow ([a-z0-9-]+)/.exec(x.says || '');
    const A = F.apps[x.app];
    const fl = A && m && A.flows.find((f) => f.o.id === m[1]);
    if (fl) {
      const hit = named_in(x.app, fl, x.says);
      if (F.open !== x.app + '::' + fl.o.id || F.mode === 'page' || F.mode === 'new') open_flow(x.app, fl.o.id, true);
      if (F.mode === 'run') F.mode = 'flow';
      F.adding = ''; F.draft = null; F.confirm = '';
      F.sel = hit && hit.card ? hit.card : '';
      F.seen = null;
      draw();
      return;
    }
    // (a fault that starts with an element's id, as Build's look faults do: the card of a flow that has it)
    const em = /^([A-Za-z][A-Za-z0-9_-]*)[ :]/.exec(x.says || '');
    if (A && em) {
      for (const f of A.flows) {
        const c = graph_of(x.app, f).cards.find((k) => ['input', 'press', 'component'].includes(k.kind) && k.ref === em[1]);
        if (!c) continue;
        if (F.open !== x.app + '::' + f.o.id || F.mode === 'page' || F.mode === 'new') open_flow(x.app, f.o.id, true);
        F.mode = 'flow'; F.adding = ''; F.draft = null; F.confirm = ''; F.sel = c.id; F.seen = null;
        draw();
        return;
      }
    }
    // (any other: the page and the thing it names, in Page mode)
    const row = st.ix.by.get(x.app + '.' + x.at);
    if (row) { F.mode = 'page'; show(row); st.sel = key_of(row); draw(); }
  }

  // what a fault names in a flow: the card (earliest named, a question or an action before its
  // output), or the step
  function named_in(app, fl, says) {
    const rest = String(says || '').replace(/^flow [a-z0-9-]+[,:]?\s*/, '');
    const steps = fl.o.steps || [];
    const sm = /a step (?:names|enters|presses) ([A-Za-z0-9_-]+)/.exec(rest);
    if (sm) { const i = steps.findIndex((s) => Object.values(s)[0] === sm[1]); return { card: '', step: i }; }
    const esc = (x) => x.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    const rank = { question: 0, action: 0, input: 1, press: 1, component: 1, output: 2, table: 3 };
    let best = null;
    for (const c of graph_of(app, fl).cards) {
      if (!c.ref) continue;
      const lead = c.kind === 'question' ? '(?:question )?' : c.kind === 'action' ? '(?:action )?' : c.kind === 'table' ? '(?:the table )?' : '';
      const m = new RegExp('(^|[^A-Za-z0-9_-])' + lead + esc(c.ref) + '(?![A-Za-z0-9_-])').exec(rest);
      if (!m) continue;
      const at = m.index + m[1].length;
      if (!best || at < best.at || (at === best.at && rank[c.kind] < rank[best.kind])) best = { at, kind: c.kind, card: c.id };
    }
    return best ? { card: best.card, step: -1 } : null;
  }
  // the reader's faults of a card that say one of `keys`: each said at the control it names (a card of
  // null: any of the flow's)
  function said_at(app, fl, card, keys) {
    const out = el('div', { class: 'fv-list fv-at' });
    for (const x of problems_of(app)) {
      const m = /^flow ([a-z0-9-]+)/.exec(x.says || '');
      if (!m || m[1] !== fl.o.id || !keys.some((k) => x.says.includes(k))) continue;
      const hit = named_in(app, fl, x.says);
      if (card === null || (hit && hit.card === card)) out.append(el('p', { class: 'fv-said bad', role: 'status', text: x.says.replace(/^flow [a-z0-9-]+, /, '') }));
    }
    return out;
  }
  // (the cards and steps the app's faults name in a flow, marked)
  function marked(app, fl) {
    const cards = new Set(), steps = new Set();
    for (const x of problems_of(app)) {
      const m = /^flow ([a-z0-9-]+)/.exec(x.says || '');
      if (!m) {
        // (a fault of an element, as a look's: its card in this flow)
        const em = /^([A-Za-z][A-Za-z0-9_-]*)[ :]/.exec(x.says || '');
        const c = em && graph_of(app, fl).cards.find((k) => ['input', 'press', 'component'].includes(k.kind) && k.ref === em[1]);
        if (c) cards.add(c.id);
        continue;
      }
      if (m[1] !== fl.o.id) continue;
      const hit = named_in(app, fl, x.says);
      if (hit && hit.card) cards.add(hit.card);
      if (hit && hit.step >= 0) steps.add(hit.step);
    }
    return { cards, steps };
  }

  // ---- the steps of a flow ----

  // a failed step's test, said in the steps' own words
  function step_failure(app, fl, t) {
    if (!t || t.ok) return null;
    const m = /assertion failed: ([A-Za-z0-9_-]+) (changes|is shown)/.exec(t.says || '');
    if (!m) return null;
    const o = fl.o, steps = o.steps || [], verb = m[2] === 'changes' ? 'changes' : 'shows';
    const i = steps.findIndex((s) => s[verb] === m[1]);
    if (i < 0) return null;
    const A = F.apps[app], label = (id) => element_of(app, o.page, id).label || id;
    const did = (s) => { const v = Object.keys(s)[0], id = s[v]; return (VERB_WORDS[v] || v) + ' ' + label(id) + ((v === 'enter' || v === 'pick') && A.inputs[id] !== undefined ? ', ' + shown_value(app, o.page, id, A.inputs[id]) : ''); };
    let words = 'step ' + (i + 1) + ' did not hold: ' + label(m[1]) + (verb === 'changes' ? ' did not change' : ' was not shown');
    let j = i - 1;
    while (j >= 0 && ['shows', 'changes'].includes(Object.keys(steps[j])[0])) j--;
    if (j >= 0) words += ' after step ' + (j + 1) + ' (' + did(steps[j]) + ')';
    const s = (o.shows || []).find((x) => x.element === m[1]), ask = s && (o.asks || []).find((a) => a.id === s.reads);
    const table = ask && (ask.query || {}).table;
    const hint = table ? label(m[1]) + ' reads the question ' + (ask.label || ask.id) + ' over ' + table + ': what a test sees is that table\'s sample rows (samples/' + table + '.yaml). If none of them answers what the steps enter, nothing changes.' : '';
    return { step: i, words, hint };
  }

  // the steps: chips (moved earlier and later, taken out), a step added, what the test said
  function draw_steps(bar, chain, fl, app) {
    chain.textContent = ''; bar.textContent = '';
    const A = F.apps[app], o = fl.o, steps = o.steps || (o.steps = []);
    bar.append(el('strong', { text: 'Steps of ' + human(o.id) }), el('span', { class: 'hint', text: 'what a person does, and what is then true: the flow\'s test plays them' }));
    const els = (((page_of(app, o.page) || {}).body || {}).elements || []).concat(layer_parts(o));
    const d = F.stepdraft || (F.stepdraft = { verb: 'enter', id: '' });
    const fit = d.verb === 'waits' ? [] : els.filter((e) => e && e.id && fits_verb(d.verb, e, o));
    if (d.verb !== 'waits' && d.id && !fit.some((e) => e.id === d.id)) d.id = '';
    const tools = el('span', { class: 'pushed' });
    tools.append(pick('step.verb', VERBS.map((v) => [v, VERB_WORDS[v]]), d.verb, (v) => { d.verb = v; later(); }, { 'aria-label': 'What the step does' }));
    // (a wait is seconds, not an element: the timer's runs are seen to step, then to stop)
    if (d.verb === 'waits') tools.append(el('label', { class: 'fv-hint' }, el('input', { type: 'number', min: '1', k: 'step.seconds', value: d.id, 'aria-label': 'The seconds it waits', onchange: (ev) => { d.id = ev.target.value.trim(); } }), ' seconds'));
    else tools.append(pick('step.element', [['', fit.length ? 'choose ' + { press: 'a button', enter: 'an input', pick: 'an input or a row', shows: 'a component', changes: 'a component', stays: 'a component' }[d.verb] : 'nothing on the page fits']].concat(fit.map((e) => [e.id, e.label + ' (' + e.id + ')'])), d.id, (v) => { d.id = v; later(); }, { 'aria-label': 'The element the step is on' }));
    // (a row picked in a table: at the place samples/inputs.yaml keeps, 1 the first row shown)
    const picks_table = d.verb === 'pick' && (els.find((e) => e && e.id === d.id) || {}).type === 'table';
    if (picks_table) {
      if (d.place === undefined || d.place_of !== d.id) { d.place = A.inputs[d.id] === undefined ? '1' : String(A.inputs[d.id]); d.place_of = d.id; }
      tools.append(el('label', { class: 'fv-hint' }, 'row ', el('input', { type: 'number', min: '1', k: 'step.place', value: d.place, 'aria-label': 'The place of the row picked (1 the first row)', onchange: (ev) => { d.place = ev.target.value.trim(); } })));
    }
    tools.append(button('+ Step', () => {
      if (!d.id) return;
      if (d.verb === 'waits' && !/^\d+$/.test(d.id)) return;
      steps.push({ [d.verb]: d.verb === 'waits' ? Number(d.id) : d.id });
      if (picks_table) {
        const n = Math.max(1, Math.round(Number(d.place) || 1));
        if (A.inputs[d.id] !== n || !A.has_inputs) { A.inputs[d.id] = n; mark(app, 'samples/inputs.yaml'); }
      }
      d.id = ''; d.place = undefined; mark(app, fl.file);
    }, { k: 'step.add' }));
    if (!fl.kept) bar.append(tools);
    const t = test_of(A, fl), failed = step_failure(app, fl, t), bad = marked(app, fl).steps;
    // (where the player found a step that did not hold, on which displays)
    const by_step = {};
    const played = SURFACES.map(([sf, w]) => [w, played_on(A, o.id, sf)]).filter(([, x]) => x.state === 'no');
    for (const [w, x] of played) if (x.step >= 0) (by_step[x.step] || (by_step[x.step] = [])).push(w);
    chain.append(el('span', { class: 'start', text: 'Start' }));
    const move = (i, by) => { const j = i + by; [steps[i], steps[j]] = [steps[j], steps[i]]; mark(app, fl.file); later(); };
    steps.forEach((s, i) => {
      const v = Object.keys(s)[0], e = els.find((x) => x && x.id === s[v]);
      const no = (failed && failed.step === i) || bad.has(i) || !!by_step[i];
      const box = el('div', { class: 'step' + (e || v === 'waits' ? '' : ' lost') + (v === 'shows' || v === 'changes' || v === 'stays' ? ' check' : '') + (no ? ' bad' : ''), title: [failed && failed.step === i ? failed.words : '', by_step[i] ? 'did not hold when played on ' + by_step[i].join(', ') : ''].filter(Boolean).join('\n') });
      if (by_step[i]) box.append(el('span', { class: 'fv-stepon', text: by_step[i].join(' ') }));
      const words = el('span', {}, el('small', { text: (i + 1) + ' · ' + (VERB_WORDS[v] || v) }), el('strong', { text: v === 'waits' ? s[v] + ' s' : e ? e.label : s[v] + '?' }));
      box.append(el('i', { class: 'ico', text: { press: '◉', pick: '▾', enter: 'T', shows: '✓', changes: 'Δ', waits: '◷', stays: '=' }[v] || '?' }), words);
      const nm = 'step ' + (i + 1);
      if (!fl.kept) box.append(el('span', { class: 'fv-stepmv' },
        button('‹', () => move(i, -1), { class: 'fv-x', title: 'Earlier', 'aria-label': 'Move ' + nm + ' earlier', k: 'step.' + i + '.up', disabled: i === 0 }),
        button('›', () => move(i, 1), { class: 'fv-x', title: 'Later', 'aria-label': 'Move ' + nm + ' later', k: 'step.' + i + '.down', disabled: i === steps.length - 1 }),
        button('×', () => { steps.splice(i, 1); mark(app, fl.file); later(); }, { class: 'fv-x', title: 'Take this step out', 'aria-label': 'Take ' + nm + ' out', k: 'step.' + i + '.x' })));
      chain.append(el('i', { class: 'arrow', text: '→' }), box);
    });
    if (t) {
      const said = t.ok ? '✓ its test passed' : failed ? '✗ ' + failed.words : '✗ its test failed' + (t.says ? ': ' + t.says : '');
      const line = el('span', { class: 'fv-test ' + (t.ok ? 'ok' : 'no'), text: said, title: t.name + (t.says ? ': ' + t.says : '') });
      chain.append(line);
      if (failed && failed.hint) chain.append(el('span', { class: 'fv-test-hint', text: failed.hint }));
    }
    // (one line for the displays where a step failed the same way)
    const same = [];
    for (const [w, x] of played) { const g = same.find((y) => y.words === x.words); if (g) g.on.push(w); else same.push({ words: x.words, on: [w] }); }
    for (const g of same) chain.append(el('span', { class: 'fv-test no fv-played', text: '✗ played on ' + g.on.join(', ') + ': ' + g.words }));
  }
  const test_name = (fl) => 'flow_' + fl.o.id.replace(/-/g, '_') + '_runs_its_steps';
  const test_of = (A, fl) => (A && A.tests && A.tests.tests ? A.tests.tests.find((t) => t.name === test_name(fl)) : null);


  // ---- the app's links: its flows, and what links them (agreed screen 10) ----

  // What links the flows of an app, worked out from what describe gives of each flow (its takes,
  // asks, does, gives, shows), each time, kept nowhere: [{from, to, says, kind}] of flows, one
  // a thing the second takes from the first. A flow takes from another
  //   an output it gives (`output`: shown, handed to custom code, or a question's condition),
  //   the row a reader picks in a table it shows (`row`),
  //   a table it writes, which the second asks (`table`),
  //   a question of its own an action of the other asks again (`again`),
  //   an input of its page the other's action hands a value on its way there (`hands`).
  function app_links(app) {
    const A = F.apps[app], flows = A.flows, out = [];
    const add = (from, to, says, kind) => { if (from && to && from !== to && !out.some((x) => x.from === from && x.to === to && x.says === says)) out.push({ from, to, says, kind }); };
    const giver = (id) => flows.find((x) => (x.o.gives || []).some((g) => g.id === id));
    const writes = (fl, t) => (fl.o.does || []).some((d) => { const k = verb_of(d); return ON_TABLE.has(k) && d[k] === t; });
    for (const fl of flows) {
      const o = fl.o, reads = new Set();
      for (const x of o.shows || []) if (x.reads) reads.add(x.reads);
      for (const d of o.does || []) for (const w of d.with || []) if (typeof w === 'string') reads.add(w);
      for (const a of o.asks || []) for (const w of (a.query || {}).where || []) if (w.is) reads.add(w.is);
      for (const r of reads) { const g = giver(r); if (g && g !== fl && !takes_output(o, r)) add(g, fl, r, 'output'); }
      for (const t of o.takes || []) if ('output' in t) { const g = flows.find((x) => x.o.id === t.flow); if (g && g !== fl) add(g, fl, t.output, 'output'); }
      for (const t of o.takes || []) if (picked_in(t)) { const owner = flows.find((x) => x !== fl && (x.o.shows || []).some((sh) => sh.element === picked_in(t))); if (owner) add(owner, fl, picked_in(t), 'row'); }
      for (const a of o.asks || []) { const t = (a.query || {}).table; if (t) for (const w of flows) if (w !== fl && writes(w, t)) add(w, fl, t, 'table'); }
      for (const d of o.does || []) {
        for (const q of asked_again(o, d)) { const owner = flows.find((x) => x !== fl && (x.o.asks || []).some((a) => a.id === q)); if (owner) add(fl, owner, q, 'again'); }
        if (verb_of(d) === 'go') for (const h of d.with || []) for (const x of flows) if (x !== fl && x.o.page === d.go && (x.o.takes || []).some((t) => t.element === h.input)) add(fl, x, h.input, 'hands');
      }
    }
    return out;
  }
  const fl_name = (fl) => human(fl.o.id);
  // a link in the words of the flow it comes from ("gives session") and of the one it goes to ("takes session")
  function link_words(app, l, side) {
    const page = (l.kind === 'row' ? l.to : l.from).o.page, lab = element_of(app, page, l.says).label || l.says;
    if (side === 'from') return { output: 'gives ' + l.says, row: 'shows ' + lab + ', whose row is picked', table: 'writes ' + l.says, again: 'asks ' + l.says + ' again', hands: 'hands ' + lab + ' a value' }[l.kind];
    return { output: 'takes ' + l.says, row: 'takes the row picked in ' + lab, table: 'reads ' + l.says, again: 'its ' + l.says + ' is asked again', hands: 'gets ' + lab }[l.kind];
  }
  // what a flow gives, in a few words, for the list of the app's flows
  function gives_words(app, fl) {
    const o = fl.o, g = (o.gives || []).map((x) => x.id + (x.reach === 'app' ? ', to the app' : ''));
    if (g.length) return 'gives ' + and_words(g);
    const w = (o.does || []).map((d) => { const k = verb_of(d); return ON_TABLE.has(k) ? d[k] : ''; }).filter(Boolean);
    if (w.length) return 'writes ' + and_words([...new Set(w)]);
    return 'gives nothing';
  }
  // the sections of its page a flow's elements stand in
  function sections_of(app, fl) {
    const p = page_of(app, fl.o.page), ids = (fl.o.takes || []).map((t) => t.element || t.press || picked_in(t)).concat((fl.o.shows || []).map((x) => x.element));
    const out = [];
    for (const id of ids) { const e = element_of(app, fl.o.page, id), g = e.group && S.group_of(p, e.group); const w = g ? g.label : e.group; if (w && !out.includes(w)) out.push(w); }
    return out;
  }

  function open_links(app) {
    const A = F.apps[app];
    if (!A) return;
    if (app_of_open() !== app || !flow_now()) F.open = A.flows.length ? app + '::' + A.flows[0].o.id : '';
    F.mode = 'links'; F.sel = ''; F.adding = ''; F.draft = null; F.confirm = ''; F.about = null; F.dropping = false;
    links_page(app);
    draw();
  }

  // (the app and page in hand follow the flow picked in Links, as in Flow mode, so the top bar
  // names them: it said the page last opened, of another app, found by hand 2026-11-19)
  function links_page(app) {
    const fl = flow_now();
    if (fl && fl.o.page) open_page(app, fl.o.page);
    else st.app = app;
  }

  // the rail in Links: the app's flows by page, each with what it gives
  function links_rail(a) {
    const box = el('nav', { class: 'fv-rail fv-lrail', 'aria-label': 'Flows of ' + a.name });
    box.append(el('h2', { text: 'Flows of ' + a.name }));
    const A = F.apps[a.id];
    for (const p of a.pages) {
      const mine = A.flows.filter((fl) => fl.o.page === p.id);
      if (!mine.length) continue;
      box.append(el('h3', { class: 'fv-lpage', text: p.meta.label }));
      for (const fl of mine) {
        const on = F.open === a.id + '::' + fl.o.id;
        const b = button('', () => { F.open = a.id + '::' + fl.o.id; links_page(a.id); draw(); }, { class: 'fv-flow' + (on ? ' on' : ''), k: 'links.flow.' + fl.o.id, 'aria-pressed': on ? 'true' : 'false', title: fl.o.label || fl.o.id });
        b.append(el('span', { text: fl_name(fl) }), el('small', { text: gives_words(a.id, fl) }));
        box.append(b);
      }
    }
    const lost = A.flows.filter((fl) => !a.pages.some((p) => p.id === fl.o.page));
    if (lost.length) { box.append(el('h3', { class: 'fv-lpage', text: 'On no page of the app' })); for (const fl of lost) box.append(button(fl_name(fl), () => { F.open = a.id + '::' + fl.o.id; links_page(a.id); draw(); }, { class: 'fv-flow', k: 'links.flow.' + fl.o.id })); }
    if (!A.flows.length) box.append(el('p', { class: 'fv-none', text: 'None yet' }));
    box.append(button('+ New flow', () => { st.app = a.id; F.mode = 'new'; F.draft = null; F.open = ''; draw(); }, { class: 'fv-new', k: 'links.newflow' }));
    return box;
  }

  // the links of the flow picked: what it takes from (other flows, the tables it asks, its page's
  // inputs), the flow, and who takes from it, each other flow pressed to see its links in turn
  function links_view(app, fl) {
    const a = S.app_of(st.model, app), A = F.apps[app], box = el('section', { class: 'fv-links-view', 'aria-label': 'The app\'s flows and their links' });
    if (!fl) { box.append(el('p', { class: 'fv-hint', text: a.name + ' has no flows yet.' })); return box; }
    const o = fl.o, all = app_links(app), page = page_of(app, o.page), here = (x) => x.o.page === o.page;
    const pname = (x) => ((page_of(app, x.o.page) || {}).meta || {}).label || x.o.page;
    const head = el('div', { class: 'fv-head' });
    head.append(el('div', { class: 'fv-title' }, el('h1', { text: 'Links of the flow ' + fl_name(fl) }), el('p', { text: 'What it takes from other flows, and who takes from it' })));
    head.append(el('div', { class: 'fv-acts' }, button('Open the flow', () => open_flow(app, o.id), { k: 'links.open', class: 'fv-go' })));
    box.append(head);
    const card = (cls, name, words, act, k, title) => {
      const kids = [el('b', { text: name }), el('span', { text: words })];
      if (!act) return el('div', { class: 'fv-lcard ' + cls, title: title || name }, ...kids);
      const b = button('', act, { class: 'fv-lcard ' + cls, k, title: title || name });
      b.append(...kids);
      return b;
    };
    const flow_card = (x, words, k) => card('flow ' + (here(x) ? 'here' : 'away'), fl_name(x), words, () => { F.open = app + '::' + x.o.id; links_page(app); draw(); }, k, (x.o.label || '') + ' · on ' + pname(x));
    const ins = el('div', { class: 'fv-lcol fv-lin', role: 'list', 'aria-label': 'What it takes from' });
    const outs = el('div', { class: 'fv-lcol fv-lout', role: 'list', 'aria-label': 'Who takes from it' });
    const into = all.filter((l) => l.to === fl), from = all.filter((l) => l.from === fl);
    // (one card a flow, with every link it has to the flow picked)
    const each = (ls, side) => { const by = new Map(); for (const l of ls) { const x = side === 'from' ? l.from : l.to; if (!by.has(x)) by.set(x, []); by.get(x).push(link_words(app, l, side)); } return [...by]; };
    for (const [x, ws] of each(into, 'from')) ins.append(flow_card(x, ws.join('; '), 'links.in.' + x.o.id));
    const tables = [...new Set((o.asks || []).map((x) => (x.query || {}).table).filter(Boolean))];
    for (const t of tables) {
      const by = A.flows.filter((x) => x !== fl && (x.o.does || []).some((d) => { const k = verb_of(d); return ON_TABLE.has(k) && d[k] === t; }));
      const tb = (A.desc.tables || []).find((x) => x.id === t);
      ins.append(card('table', t, 'a table it asks' + (by.length ? ', written by ' + and_words(by.map(fl_name)) : tb && !tb.writes ? ', copied in' : '')));
    }
    for (const t of o.takes || []) if (t.element) {
      const e = element_of(app, o.page, t.element), also = A.flows.filter((x) => x !== fl && (x.o.takes || []).some((y) => y.element === t.element));
      ins.append(card('input', e.label || t.element, 'an input of ' + (page ? page.meta.label : o.page) + (also.length ? ', also taken by ' + and_words(also.map(fl_name)) : '')));
    }
    for (const [x, ws] of each(from, 'to')) outs.append(flow_card(x, ws.join('; '), 'links.out.' + x.o.id));
    if (!ins.children.length) ins.append(el('p', { class: 'fv-hint', text: 'It takes from nothing: no input, no table, no other flow.' }));
    if (!outs.children.length) outs.append(el('p', { class: 'fv-hint', text: 'No other flow takes from it.' }));
    for (const c of [...ins.children, ...outs.children]) if (c.classList.contains('fv-lcard')) c.setAttribute('role', 'listitem');
    const gives = (o.gives || []).map((g) => g.id);
    const mid = el('div', { class: 'fv-lcard picked', 'aria-current': 'true' }, el('b', { text: fl_name(fl) }), el('span', { text: 'the flow picked' }));
    const arrow = (words) => el('div', { class: 'fv-larrow', role: 'img', 'aria-label': words }, el('i'));
    const graph = el('div', { class: 'fv-lgraph' }, ins, arrow('From what it takes from to ' + fl_name(fl)), mid, arrow('From ' + fl_name(fl) + ' to who takes from it'), outs);
    box.append(graph);
    const away = [...into.map((l) => l.from), ...from.map((l) => l.to)].filter((x) => !here(x));
    const legend = el('div', { class: 'fv-legend' }, el('span', { class: 'fv-lkey here', text: (page ? page.meta.label : o.page) + ', this page' }));
    for (const pn of [...new Set(away.map(pname))]) legend.append(el('span', { class: 'fv-lkey away', text: pn + ', another page' }));
    box.append(legend);
    const secs = sections_of(app, fl);
    const took = into.map((l) => (l.kind === 'row' ? 'the row picked in ' + (element_of(app, o.page, l.says).label || l.says) : l.kind === 'output' || l.kind === 'table' ? l.says : '')).filter(Boolean).concat(tables).concat((o.takes || []).filter((t) => t.element).map((t) => element_of(app, o.page, t.element).label || t.element));
    box.append(el('div', { class: 'fv-labout' },
      el('h2', { class: 'fv-lname', text: fl_name(fl) }),
      el('span', { class: 'fv-hint', text: 'On ' + (page ? page.meta.label : o.page) + (secs.length ? ', section' + (secs.length > 1 ? 's ' : ' ') + and_words(secs) : '') }),
      el('span', { text: (took.length ? 'Takes ' + and_words([...new Set(took)]) + '. ' : 'Takes nothing. ') + (gives.length ? 'Gives ' + and_words(gives) + '.' : 'Gives nothing.') + (o.label ? ' ' + o.label + '.' : '') })));
    return box;
  }

  // ---- who may: see a page, run a flow (screen 15), as the reader works it out ----
  //
  // The roles are the workspace's, from Myna (a grant on a project): owner, editor, viewer. A page's
  // entry in app.yaml says who may see it (`may-see`), a flow's own file who may run it (`may-run`),
  // app.yaml's `when-refused` whether a control refused is shown off (the default) or hidden. A page
  // or flow that says nothing is every role's; a flow is run only by whoever may see its page and
  // run each flow it takes an output from (design.co's grants_made, its notes and its faults, in the
  // same words). The grid writes a key only where it says less than that: ticked as it would be
  // anyway, the key goes.

  const ROLES = ['owner', 'editor', 'viewer'];
  const in_order = (xs) => ROLES.filter((r) => xs.includes(r));
  const both = (a, b) => in_order(a.filter((r) => b.includes(r)));
  const many = (r) => r + 's';
  const capital = (t) => (t ? t[0].toUpperCase() + t.slice(1) : t);
  const one_of = (r) => (r === 'owner' || r === 'editor' ? 'an ' : 'a ') + r;
  const who_may = (rs) => (!rs.length ? 'no one' : rs.length === 1 ? one_of(rs[0]) : rs.slice(0, -1).map(one_of).join(', ') + ' or ' + one_of(rs[rs.length - 1]));
  const by_hand = (p) => p.meta['by-hand'] === true || String(p.meta['by-hand']) === 'true';

  function grants_of(app) {
    const a = S.app_of(st.model, app), A = F.apps[app];
    const pages = a.pages.map((p) => {
      const says = Array.isArray(p.meta['may-see']), said = says ? p.meta['may-see'].map(String) : [];
      return { id: p.id, label: p.meta.label || p.id, by_hand: by_hand(p), says, said, see: says ? in_order(said) : ROLES.slice() };
    });
    const sees = (pid) => { const p = pages.find((x) => x.id === pid); return p ? p.see : ROLES.slice(); };
    const label_of = (pid) => { const p = pages.find((x) => x.id === pid); return p && p.label ? p.label : pid; };
    const flows = A.flows.map((fl) => {
      const said_v = fl.o['may-run'], says = Array.isArray(said_v), said = says ? said_v.map(String) : [];
      const takes = (fl.o.takes || []).filter((t) => 'output' in t && t.flow).map((t) => ({ flow: t.flow, output: t.output }));
      return { id: fl.o.id, fl, page: fl.o.page, says, said, takes, run: both(says ? in_order(said) : ROLES.slice(), sees(fl.o.page)) };
    });
    const flow_of = (id) => flows.find((x) => x.id === id);
    for (let n = 0; n < flows.length; n++) for (const f of flows) for (const t of f.takes) { const g = flow_of(t.flow); if (g) f.run = both(f.run, g.run); }
    // (what the reader would give a flow that said nothing: its page's, and its givers')
    for (const f of flows) {
      let d = sees(f.page);
      for (const t of f.takes) { const g = flow_of(t.flow); if (g) d = both(d, g.run); }
      f.fallback = d;
    }
    const followed = (r, f, output, g) => (!sees(g.page).includes(r)
      ? capital(many(r)) + ' may not see ' + label_of(g.page) + ', but ' + f.id + ' takes ' + output + ' from it: ' + many(r) + ' may not run ' + f.id + ' either'
      : capital(many(r)) + ' may not run ' + g.id + ', but ' + f.id + ' takes ' + output + ' from it: ' + many(r) + ' may not run ' + f.id + ' either');
    const notes = [], faults = [];
    for (const f of flows) for (const t of f.takes) {
      const g = flow_of(t.flow);
      if (!g) continue;
      for (const r of ROLES) if (sees(f.page).includes(r) && !g.run.includes(r) && !(f.says && f.said.includes(r))) notes.push(followed(r, f, t.output, g) + '. Right as it stands.');
    }
    const how = a.raw.application ? a.raw.application['when-refused'] : undefined;
    if (how !== undefined && how !== '' && how !== 'off' && how !== 'hide') faults.push('when-refused is off (the control shut, saying who may) or hide, not ' + how);
    for (const p of pages) if (p.says) {
      for (const w of p.said) if (!ROLES.includes(w)) faults.push('the page ' + p.id + ' may be seen by ' + w + ', a role the workspace does not have (its roles: ' + ROLES.join(', ') + ')');
      if (!p.said.includes('owner')) faults.push('the page ' + p.id + ' leaves out owner: an owner (every admin of the workspace is one) sees every page');
      if (p.by_hand) faults.push('the page ' + p.id + ' is written by hand, and says who may see it: a page by hand keeps its own grants, not in the trial yet');
    }
    for (const f of flows) if (f.says) {
      const here = pages.find((x) => x.id === f.page);
      for (const w of f.said) if (!ROLES.includes(w)) faults.push('flow ' + f.id + ' may be run by ' + w + ', a role the workspace does not have (its roles: ' + ROLES.join(', ') + ')');
      if (!f.said.includes('owner')) faults.push('flow ' + f.id + ' leaves out owner: an owner (every admin of the workspace is one) runs every flow');
      if (here && here.by_hand) faults.push('flow ' + f.id + ' is on a page written by hand, and says who may run it: a page by hand keeps its own grants, not in the trial yet');
      for (const r of in_order(f.said)) {
        if (!sees(f.page).includes(r)) { faults.push(capital(many(r)) + ' may not see ' + label_of(f.page) + ', but may run ' + f.id + ' on it: a flow is run only by whoever may see its page'); continue; }
        for (const t of f.takes) { const g = flow_of(t.flow); if (g && !g.run.includes(r)) faults.push(followed(r, f, t.output, g)); }
      }
    }
    return { pages, flows, hide: how === 'hide', notes, faults, sees };
  }

  // (a tick of the grid changed: what the file says, written only where it says less than the rest)
  function see_ticked(app, pid, r, on) {
    const a = S.app_of(st.model, app), p = a.pages.find((x) => x.id === pid);
    const now = grants_of(app).sees(pid), next = in_order(on ? now.concat([r]) : now.filter((x) => x !== r));
    if (same(next, ROLES)) delete p.meta['may-see']; else p.meta['may-see'] = next;
    mark(app, 'app.yaml');
    grants_kept(app);
  }
  function run_ticked(app, fid, r, on) {
    const g = grants_of(app), f = g.flows.find((x) => x.id === fid);
    const next = in_order(on ? f.run.concat([r]) : f.run.filter((x) => x !== r));
    if (same(next, f.fallback)) delete f.fl.o['may-run']; else f.fl.o['may-run'] = next;
    mark(app, f.fl.file);
    grants_kept(app);
  }
  // (a role a flow says it may be run by, and may no longer see its page or run what the flow
  // takes from, leaves what the flow says: the grid never writes a fault)
  function grants_kept(app) {
    for (let n = 0; n < 4; n++) {
      const g = grants_of(app);
      for (const f of g.flows) {
        if (!f.says) continue;
        const next = both(in_order(f.said), f.fallback);
        if (same(next, f.fallback)) delete f.fl.o['may-run']; else if (!same(next, in_order(f.said))) f.fl.o['may-run'] = next; else continue;
        mark(app, f.fl.file);
      }
    }
  }
  function refused_ticked(app, how) {
    const ap = S.app_of(st.model, app).raw.application;
    if (how === 'hide') ap['when-refused'] = 'hide'; else delete ap['when-refused'];
    mark(app, 'app.yaml');
  }

  function open_grants(app) {
    if (!F.apps[app]) return;
    if (F.mode !== 'grants') F.grants_from = F.mode;
    F.mode = 'grants'; F.grants_app = app; st.app = app;
    F.sel = ''; F.adding = ''; F.draft = null; F.confirm = ''; F.about = null; F.dropping = false;
    if (!F.grants_role) F.grants_role = 'viewer';
    draw();
  }

  // the grid of roles against each page and, under it, its flows; what a control refused is; what
  // a reader of a role sees on a page; where it holds; and what the checker says
  function grants_view(app) {
    const a = S.app_of(st.model, app), g = grants_of(app), box = el('section', { class: 'fv-grants', 'aria-label': 'Who may see each page and run each flow' });
    const head = el('div', { class: 'fv-head' });
    head.append(el('div', { class: 'fv-title' }, el('h1', { text: 'Who may see each page and run each flow' }), el('p', { text: 'The roles are the workspace\'s, from Myna: ' + ROLES.join(', ') })));
    head.append(el('div', { class: 'fv-acts' }, button('Back to the app', () => { F.mode = F.grants_from && F.grants_from !== 'grants' ? F.grants_from : 'page'; draw(); }, { k: 'grants.back' })));
    box.append(head);
    const left = el('div', { class: 'fv-gcol fv-gmain' }), right = el('div', { class: 'fv-gcol fv-gside' });
    const grid = el('table', { class: 'fv-ggrid' });
    grid.append(el('thead', {}, el('tr', {}, el('th', { scope: 'col', text: 'Page or flow' }), ...ROLES.map((r) => el('th', { scope: 'col', text: capital(r) })))));
    const body = el('tbody');
    const cell = (k, on, change, name, why) => el('td', {}, el('input', { type: 'checkbox', k, checked: on, disabled: !!why, title: why || null, 'aria-label': name + (why ? ' (' + why + ')' : ''), onchange: (ev) => change(ev.target.checked) }));
    for (const p of g.pages) {
      const tr = el('tr', { class: 'fv-gpage' }, el('th', { scope: 'row', text: p.label + ' (page)' }));
      for (const r of ROLES) {
        const why = r === 'owner' ? 'an owner sees every page' : p.by_hand ? 'a page written by hand keeps its own grants' : '';
        tr.append(cell('grants.see.' + p.id + '.' + r, p.see.includes(r), (on) => see_ticked(app, p.id, r, on), capital(r) + ' sees ' + p.label, why));
      }
      body.append(tr);
      for (const f of g.flows.filter((x) => x.page === p.id)) {
        const fr = el('tr', { class: 'fv-gflow' }, el('td', { class: 'fv-gname', title: f.fl.o.label || f.id }, fl_name(f.fl)));
        for (const r of ROLES) {
          let why = r === 'owner' ? 'an owner runs every flow' : p.by_hand ? 'a page written by hand keeps its own grants' : !p.see.includes(r) ? capital(many(r)) + ' may not see ' + p.label : '';
          if (!why) for (const t of f.takes) { const giver = g.flows.find((x) => x.id === t.flow); if (giver && !giver.run.includes(r)) { why = f.id + ' takes ' + t.output + ' from ' + giver.id + ', which ' + many(r) + ' may not run'; break; } }
          fr.append(cell('grants.run.' + f.id + '.' + r, f.run.includes(r), (on) => run_ticked(app, f.id, r, on), capital(r) + ' runs ' + fl_name(f.fl), why));
        }
        body.append(fr);
      }
    }
    grid.append(body);
    left.append(el('div', { class: 'fv-gcard' }, el('div', { class: 'fv-gscroll' }, grid)));
    const seg = el('div', { class: 'fv-seg', role: 'group', 'aria-label': 'When someone may not run a flow' });
    seg.append(button('Show its control off, saying who may', () => refused_ticked(app, 'off'), { k: 'grants.off', class: g.hide ? '' : 'on', 'aria-pressed': g.hide ? 'false' : 'true' }));
    seg.append(button('Hide its control', () => refused_ticked(app, 'hide'), { k: 'grants.hide', class: g.hide ? 'on' : '', 'aria-pressed': g.hide ? 'true' : 'false' }));
    left.append(el('div', { class: 'fv-gcard' }, el('span', { class: 'fv-hint', text: 'When someone may not run a flow' }), seg));
    // (what a reader of a role sees on a page: its presses, shut or hidden, and the line saying who may)
    const role = F.grants_role === 'editor' ? 'editor' : 'viewer';
    const pages = g.pages.filter((p) => !p.by_hand);
    const want = pages.find((p) => p.id === F.grants_page) || pages.find((p) => g.flows.some((f) => f.page === p.id && (!p.see.includes(role) || !f.run.includes(role)))) || pages[0];
    const sees = el('div', { class: 'fv-gcard fv-gsees' });
    const pick_row = el('div', { class: 'fv-padd' });
    const rs = el('div', { class: 'fv-seg', role: 'group', 'aria-label': 'Whose view' });
    for (const r of ['editor', 'viewer']) rs.append(button(capital(r), () => { F.grants_role = r; draw(); }, { k: 'grants.as.' + r, class: role === r ? 'on' : '', 'aria-pressed': role === r ? 'true' : 'false' }));
    pick_row.append(rs);
    if (pages.length) pick_row.append(pick('grants.page', pages.map((p) => [p.id, p.label]), want.id, (v) => { F.grants_page = v; draw(); }, { 'aria-label': 'The page seen' }));
    sees.append(el('span', { class: 'fv-hint', text: 'What ' + one_of(role) + ' sees on ' + (want ? want.label : 'a page') }), pick_row);
    if (want && !want.see.includes(role)) sees.append(el('p', { class: 'fv-gnot', text: 'Not in the sidebar. Its address says: You may not see ' + want.label + ': ' + who_may(want.see) + ' may.' }));
    else if (want) {
      const row = el('div', { class: 'fv-gpresses' }), off = [];
      let hidden = 0;
      for (const f of g.flows.filter((x) => x.page === want.id)) {
        const presses = [...new Set((f.fl.o.takes || []).map((t) => t.press).concat((f.fl.o.does || []).map((d) => (d.trigger || {}).press), (f.fl.o.asks || []).flatMap((q) => (q.again || []).map((x) => x.press))).filter(Boolean))];
        for (const pr of presses) {
          const e = element_of(app, want.id, pr), may = f.run.includes(role);
          if (!may && g.hide) { hidden++; continue; }
          row.append(el('button', { type: 'button', class: 'fv-gpress', disabled: !may, text: e.label || pr, tabindex: '-1' }));
          if (!may) off.push([e.label || pr, f.run]);
        }
      }
      if (!row.children.length) row.append(el('span', { class: 'fv-hint', text: hidden ? 'No control ' + one_of(role) + ' may press: each is hidden' : 'No control of a flow on this page' }));
      sees.append(row);
      const by = new Map();
      for (const [w, run] of off) { const key = run.join(' '); if (!by.has(key)) by.set(key, []); if (!by.get(key).includes(w)) by.get(key).push(w); }
      const line = [...by].map(([run, ws]) => and_words(ws) + ': ' + who_may(run ? run.split(' ') : []) + ' may.').join(' ');
      if (line) sees.append(el('p', { class: 'fv-hint', text: line }));
      if (g.hide && hidden) sees.append(el('p', { class: 'fv-hint', text: hidden + ' control' + (hidden > 1 ? 's' : '') + ' ' + one_of(role) + ' may not press ' + (hidden > 1 ? 'are' : 'is') + ' not drawn.' }));
    }
    right.append(sees);
    right.append(el('div', { class: 'fv-gcard' }, el('strong', { text: 'Where it holds' }), el('span', { text: 'The server refuses a flow someone may not run, whatever the page sends. A page someone may not see leaves the sidebar, and its address says so. A flow that takes another\'s output needs both flows allowed.' })));
    const said = el('div', { class: 'fv-gcard' }, el('strong', { text: 'What the checker says' }));
    for (const w of g.faults) said.append(el('span', { class: 'fv-said bad', text: w }));
    for (const w of g.notes) said.append(el('span', { text: w }));
    if (!g.faults.length && !g.notes.length) said.append(el('span', { class: 'fv-hint', text: 'Every role may do all it is ticked for: nothing to say.' }));
    right.append(said);
    box.append(el('div', { class: 'fv-gbody' }, left, right));
    return box;
  }

  // ---- drawing: the middle ----

  function draw_middle() {
    const view = $('flowview'), stage = $('stage'), a = app_now();
    const fl = flow_now(), showing = (F.mode === 'flow' || F.mode === 'run') && fl, making = F.mode === 'new' && newform(a);
    const empty = !fl && F.mode === 'flow' && newform(a);
    const linking = F.mode === 'links' && !!(fl || newform(a));
    const granting = F.mode === 'grants' && !!F.apps[F.grants_app];
    const whole = !!(showing || making || empty || linking || granting);
    document.body.classList.toggle('fv-full', whole);
    document.body.classList.toggle('fv-granting', granting);
    stage.hidden = whole;
    view.hidden = !whole;
    // (the Page · Flow · Run switch, while a flow in the new form is open, or a new one is made)
    const modes = $('modes');
    modes.textContent = '';
    if (fl && !making) for (const [m, w] of [['page', 'Page'], ['flow', 'Flow'], ['run', 'Run'], ['links', 'Links'], ['grants', 'Who may']]) modes.append(button(w, () => { if (m === 'grants') { open_grants(app_of_open()); return; } F.mode = m; draw(); if (m === 'run') state_of(app_of_open()); }, { class: F.mode === m ? 'on' : '', k: 'mode.' + m, 'aria-pressed': F.mode === m ? 'true' : 'false', title: m === 'links' ? 'The app\'s flows, and what links them' : m === 'grants' ? 'Who may see each page and run each flow' : null }));
    else if (making) modes.append(button('Page', () => { F.mode = 'page'; F.draft = null; draw(); }, { k: 'mode.page', 'aria-pressed': 'false' }), button('New flow', null, { class: 'on', disabled: true, 'aria-pressed': 'true' }));
    else if (empty) modes.append(button('Page', () => { F.mode = 'page'; draw(); }, { k: 'mode.page', 'aria-pressed': 'false' }), button('Flow', null, { class: 'on', disabled: true, 'aria-pressed': 'true' }));
    modes.hidden = !(fl || making || empty);
    if (!whole) return;
    // (the rail, drawn each time; the flow's column: what is drawn again each time, the card's
    // panel (kept while only a value changed), and the running app's frames, made once a run)
    let col = $('fv-col'), main = $('fv-main'), devs = $('fv-devs'), r = view.querySelector(':scope > .fv-rail');
    if (!col) { col = el('div', { id: 'fv-col' }); main = el('div', { id: 'fv-main' }); devs = el('div', { id: 'fv-devs' }); col.append(main, devs); view.append(col); }
    const appA = granting ? S.app_of(st.model, F.grants_app) : making || empty || (linking && !fl) ? a : S.app_of(st.model, app_of_open());
    const nr = granting ? el('nav', { class: 'fv-rail', hidden: true }) : linking ? links_rail(appA) : rail(appA);
    if (r) r.replaceWith(nr); else view.insertBefore(nr, col);
    const scroll = view.scrollTop, og = main.querySelector('.fv-graph'), gscroll = og ? [og.scrollLeft, og.scrollTop] : null;
    devs.hidden = !(F.mode === 'run' && fl && !making);
    if (making) { main.textContent = ''; main.append(new_flow_form(a)); view.scrollTop = scroll; return; }
    if (linking) { main.textContent = ''; main.append(links_view(appA.id, fl)); view.scrollTop = scroll; return; }
    if (granting) { main.textContent = ''; main.append(grants_view(appA.id)); view.scrollTop = scroll; return; }
    if (empty) {
      main.textContent = '';
      main.append(el('section', { class: 'fv-new-form fv-none-yet' }, el('h1', { text: a.name + ' has no flows' }), el('p', { class: 'fv-hint', text: 'A flow is what a reader does, end to end: what it takes, asks or does, what it gives, where that is shown, and its steps.' }),
        el('div', { class: 'fv-padd' }, button('+ New flow', () => { F.mode = 'new'; F.draft = null; draw(); }, { k: 'empty.newflow', class: 'fv-go' }))));
      return;
    }
    // (the panel kept: a value changed in it, and nothing else of it)
    const old = main.querySelector(':scope > .fv-panel');
    const kept = F.soft && F.mode === 'flow' && old && old._key === panel_key() ? old : null;
    for (const c of [...main.children]) if (c !== kept) c.remove();
    const before = (n) => { if (kept) main.insertBefore(n, kept); else main.append(n); };
    before(head(fl));
    if (F.mode === 'flow' && !fl.kept) before(starts_part(fl));
    before(graph(fl));
    if (F.mode === 'flow') {
      if (kept) patch_panel(kept, fl); else main.append(panel(fl));
      main.append(steps_part(fl));
      main.append(file_part(fl));
    } else {
      main.append(steps_part(fl));
      if (unpressed(fl.o)) main.append(runs_part(app_of_open(), fl));
      main.append(looks_part(fl));
      run_view(fl, main, devs);
    }
    const g = main.querySelector('.fv-graph');
    if (gscroll && g) { g.scrollLeft = gscroll[0]; g.scrollTop = gscroll[1]; }
    // (a card just chosen is brought into the graph's view)
    const on = g && g.querySelector('.fv-card.on');
    if (on && F.seen !== F.sel) {
      const x = on.offsetLeft, y = on.offsetTop;
      if (x < g.scrollLeft || x + on.offsetWidth > g.scrollLeft + g.clientWidth) g.scrollLeft = Math.max(0, x - (g.clientWidth - on.offsetWidth) / 2);
      if (y < g.scrollTop || y + on.offsetHeight > g.scrollTop + g.clientHeight) g.scrollTop = Math.max(0, y - (g.clientHeight - on.offsetHeight) / 2);
    }
    F.seen = F.sel;
    view.scrollTop = scroll;
  }

  // the steps, under the graph and the panel
  function steps_part(fl) {
    const box = el('section', { class: 'fv-steps', 'aria-label': 'Steps of ' + human(fl.o.id) });
    const bar = el('div', { class: 'row fv-stepbar' }), chain = el('div', { class: 'fv-chain' });
    draw_steps(bar, chain, fl, app_of_open());
    box.append(bar, chain);
    return box;
  }
  // the flow's file as Save writes it, folded away
  function file_part(fl) {
    const ap = S.app_of(st.model, app_of_open());
    const d = el('details', { class: 'fv-file', ontoggle: (ev) => { F.file_open = ev.target.open; } });
    if (F.file_open) d.open = true;
    d.append(el('summary', { text: 'Its file: ' + fl.file + (st.dirty.has(ap.id + '::' + fl.file) ? ' (changed, not saved)' : '') }), el('pre', { text: text_of(ap, fl.file) || '' }));
    return d;
  }

  // ---- It starts: screen 14's choices, and Its last runs ----

  // (how the flow starts, chosen: a button or the page opening write no `starts:`; a timer or a
  // schedule do, and their actions then run each time it starts, with no button)
  function start_chosen(app, fl, how) {
    const o = fl.o;
    F.start_hint = '';
    if (how === 'press' || how === 'opens') {
      delete o.starts;
      const pressed = (o.does || []).some((d) => (d.trigger || {}).press);
      if (how === 'press' && !pressed) F.start_hint = 'A flow starts from a button where an action runs when it is pressed: add a button, then choose it under Runs when on each action.';
      if (how === 'opens' && pressed) F.start_hint = 'Its actions run when their buttons are pressed; what it asks is asked as the page opens.';
    } else {
      if (how === 'every' && !timed(o)) {
        const w = start_inputs(app, o)[0];
        o.starts = { every: 1, while: w ? w.id : 'always' };
      }
      if (how === 'opening') o.starts = 'opening';
      if (how === 'schedule' && !scheduled(o)) o.starts = { schedule: { days: 'market', at: '16:05', zone: 'America/New_York' } };
      for (const d of o.does || []) delete d.trigger;
    }
    mark(app, fl.file);
    later();
  }
  // (the inputs a timer may run while: a yes or no the flow's page has)
  const start_inputs = (app, o) => ((((page_of(app, o.page) || {}).body || {}).elements) || []).filter((e) => e && e.id && (e.type === 'toggle' || e.type === 'checkbox'));
  // (a timer's `starts:` made again in its file's order: every, while, at-most)
  function timer_put(o, key, v) {
    const s = Object.assign({}, o.starts, { [key]: v });
    const x = { every: s.every };
    if (s.while) x.while = s.while;
    if (s['at-most'] !== '' && s['at-most'] !== undefined && Number(s['at-most']) > 0) x['at-most'] = Number(s['at-most']);
    o.starts = x;
  }

  function starts_part(fl) {
    const app = app_of_open(), o = fl.o, how = start_how(o);
    const box = el('section', { class: 'fv-starts', 'aria-label': 'How the flow starts' });
    const seg = el('div', { class: 'fv-seg', role: 'group', 'aria-label': 'It starts' }, el('span', { class: 'fv-lab', text: 'It starts' }));
    for (const [k, w] of [['press', 'From a button'], ['opens', 'When the page opens'], ['opening', 'Its actions as the page opens'], ['every', 'Every so often'], ['schedule', 'On a schedule']]) seg.append(button(w, () => start_chosen(app, fl, k), { k: 'start.' + k, class: how === k ? 'on' : '', 'aria-pressed': how === k ? 'true' : 'false' }));
    box.append(seg);
    // (who it is played as: signed out, or a made-up admin or member of a scratch workspace, `reader:`)
    const as = o.reader || '';
    const rseg = el('div', { class: 'fv-seg', role: 'group', 'aria-label': 'It is played as' }, el('span', { class: 'fv-lab', text: 'Played as' }));
    for (const [k, w] of [['', 'Signed out'], ['admin', 'A made-up admin'], ['member', 'A made-up member']]) rseg.append(button(w, () => { if (k) o.reader = k; else delete o.reader; mark(app, fl.file); later(); }, { k: 'reader.' + (k || 'none'), class: as === k ? 'on' : '', 'aria-pressed': as === k ? 'true' : 'false', title: k ? 'played signed in as a made-up ' + k + ' (play.py --readers); Build writes it no test of its steps' : 'played signed out' }));
    if (as && !['admin', 'member'].includes(as)) rseg.append(el('span', { class: 'fv-said bad', text: 'it says reader: ' + as + ', which is neither admin nor member' }));
    box.append(rseg);
    const labels = (o.does || []).map((d) => step_label(d));
    const each = labels.length ? and_words(labels) : 'nothing yet: add an action';
    if (how === 'every') {
      const s = o.starts, ins = start_inputs(app, o);
      const row = el('div', { class: 'fv-line-row fv-start-row' });
      row.append(fld('Every', el('span', { class: 'fv-line-row' }, num('start.seconds', s.every, (v) => { timer_put(o, 'every', typed(v, 'number')); mark(app, fl.file); later(); }), el('span', { class: 'fv-hint', text: 'seconds' })), 'a whole number, 1 at the least'));
      row.append(fld('While', pick('start.while', [['always', 'always']].concat(ins.map((e) => [e.id, e.label + ' is on'])), s.while || 'always', (v) => { timer_put(o, 'while', v); mark(app, fl.file); later(); }), ins.length ? 'a yes or no on the page, or always' : 'the page has no yes or no (a toggle or a tick): always'));
      row.append(fld('At most', num('start.at_most', s['at-most'] === undefined ? '' : s['at-most'], (v) => { timer_put(o, 'at-most', v); mark(app, fl.file); later(); }), 'runs; empty: no end of its own'));
      box.append(row);
      const wl = s.while && s.while !== 'always' ? element_of(app, o.page, s.while).label || s.while : '';
      const stops = [wl ? 'when ' + wl + ' is off' : '', 'when the page closes', Number(s['at-most']) > 0 ? 'after ' + Number(s['at-most']) + ' runs' : ''].filter(Boolean);
      box.append(el('p', { class: 'fv-start-said' }, el('strong', { text: 'Each time ' }), each + '.'),
        el('p', { class: 'fv-start-said' }, el('strong', { text: 'It stops ' }), (stops.length > 1 ? stops.slice(0, -1).join(', ') + ' or ' + stops[stops.length - 1] : stops[0]) + '.'),
        el('p', { class: 'fv-hint', text: 'A run that takes longer than its interval: the next waits, none piles up. The page\'s tick, the server\'s refresh, runs it.' }));
    } else if (how === 'schedule') {
      const w = o.starts.schedule;
      const put = (k, v) => { o.starts = { schedule: Object.assign({ days: w.days, at: w.at, zone: w.zone }, { [k]: v }) }; mark(app, fl.file); later(); };
      const row = el('div', { class: 'fv-line-row fv-start-row' });
      row.append(fld('When', pick('start.days', [['each', 'Each day'], ['weekdays', 'Weekdays'], ['market', 'Market days']], w.days || 'each', (v) => put('days', v)), w.days === 'market' ? 'market days from the NYSE calendar' : ''));
      row.append(fld('At', text('start.at', w.at, (v) => put('at', v), { placeholder: '16:05' }), 'HH:MM, a 24-hour clock'));
      row.append(fld('Time zone', text('start.zone', w.zone, (v) => put('zone', v), { placeholder: 'America/New_York' }), 'a named zone'));
      box.append(row);
      const writes = (o.does || []).filter((d) => d.writes).map((d) => d.writes);
      box.append(el('p', { class: 'fv-start-said' }, el('strong', { text: 'Each time ' }), each + '.'),
        el('p', { class: 'fv-start-said' }, el('strong', { text: 'It writes ' }), writes.length ? and_words(writes) + '.' : 'nothing yet: its custom code says the table it writes.'),
        el('p', { class: 'fv-hint', text: 'It runs on the server, with no page open. A run that fails is kept with its fault, and the next run still happens. A flow reading the table it writes is asked again when the run ends.' }));
    } else if (how === 'opening') {
      box.append(el('p', { class: 'fv-start-said' }, el('strong', { text: 'Each time the page opens ' }), each + ', before the reader does anything.'),
        el('p', { class: 'fv-hint', text: 'An action run as the page opens is custom code (fields filled from what was kept), a value set, or questions asked again; it runs on no press.' }));
      box.append(said_at(app, fl, null, ['as the page opens', 'starts as the page opens']));
    } else if (F.start_hint) box.append(el('p', { class: 'fv-hint', text: F.start_hint }));
    if (unpressed(o)) box.append(runs_part(app, fl));
    return box;
  }

  // the last runs Myna's scheduler kept of the app's schedules: flow, at, took, said
  function runs_part(app, fl) {
    const A = F.apps[app], got = (F.runs || (F.runs = {}))[app];
    const box = el('div', { class: 'fv-runs', role: 'group', 'aria-label': 'Its last runs' });
    box.append(el('div', { class: 'fv-line-row' }, el('strong', { text: 'Its last runs' }), button(got && got.reading ? 'Reading…' : 'Read again', () => read_runs(app), { k: 'runs.read', disabled: !!(got && got.reading) })));
    if (timed(fl.o)) box.append(el('p', { class: 'fv-hint', text: 'A timer runs on the page: its runs are seen in Run, as its steps play. The runs kept are the schedules\'.' }));
    if (!got) { read_runs(app); box.append(el('p', { class: 'fv-hint', text: 'reading…' })); return box; }
    if (got.fault) box.append(el('p', { class: 'fv-said bad', text: got.fault }));
    const c = got.columns || {}, n = (c.flow || []).length;
    if (!n) { box.append(el('p', { class: 'fv-hint', text: 'No schedule of this app has run yet: Myna\'s scheduler runs them when they are due, and keeps each run here.' })); return box; }
    const t = el('table', { class: 'fv-rows fv-runs-table' });
    t.append(el('thead', {}, el('tr', {}, ...['Flow', 'At', 'Took', 'Said'].map((h) => el('th', { text: h })))));
    const tb = el('tbody');
    for (let i = 0; i < n; i++) {
      const bad = !!c.fault[i], ms = Number(c.took_ms[i]) || 0;
      tb.append(el('tr', { class: bad ? 'bad' : '' }, el('td', { text: human(c.flow[i]) }), el('td', { text: String(c.at[i]).replace('T', ' ').slice(0, 19) }), el('td', { text: ms < 1000 ? ms + ' ms' : (ms / 1000).toFixed(1) + ' s' }), el('td', { text: bad ? 'fault: ' + c.fault[i] : c.said[i] })));
    }
    t.append(tb);
    box.append(t);
    void A;
    return box;
  }
  async function read_runs(app) {
    const R = F.runs || (F.runs = {});
    if (R[app] && R[app].reading) return;
    R[app] = Object.assign({}, R[app] || {}, { reading: true });
    try { R[app] = await (await helper('/flow/runs?at=' + F.apps[app].at)).json(); }
    catch (e) { R[app] = { columns: {}, fault: /has no \/flow\/runs/.test(e.message) ? 'this helper cannot read the runs (it was started before /flow/runs: start it again)' : e.message }; }
    later(true);
  }

  // what Build or Run last said of this app, and whether the definition changed since
  function said_now(app) {
    if (!F.said || F.said_app !== app) return null;
    const since = (F.saved_at || {})[app] > F.said_at;
    if (F.said_kind === 'run' && since) return { text: 'the preview at ' + F.said_url + ' is older than the definition: it was saved since the run. Run the flow again to see it.', bad: true };
    if (F.said_kind === 'built' && since) return { text: 'built before the last Save: Build again to write the page from the definition as it is.', bad: true };
    return { text: F.said, bad: /fault|not |refused|failed|stopped|cannot/.test(F.said) };
  }

  function head(fl) {
    const app = app_of_open(), A = F.apps[app], o = fl.o;
    const box = el('div', { class: 'fv-head' });
    const title = el('div', { class: 'fv-title' });
    if (F.about && F.about.flow === F.open) {
      const d = F.about;
      title.append(fld('Name', text('fa.name', d.name, (v) => { d.name = v; }, { 'aria-label': 'The flow\'s name' }), 'its id and file: flows/' + (slug(d.name) || 'ID') + '.yaml'));
      title.append(fld('Sentence', text('fa.label', d.label, (v) => { d.label = v; }, { 'aria-label': 'What a reader does or sees' })));
      title.append(el('div', { class: 'fv-padd' }, button('Keep', () => about_kept(app, fl), { k: 'fa.keep', class: 'fv-go' }), button('Cancel', () => { F.about = null; draw(); }, { k: 'fa.cancel' }), el('span', { class: 'fv-said bad', text: d.fault || '' })));
    } else {
      title.append(el('h1', { text: 'Flow: ' + human(o.id) }), el('p', { text: o.label || 'no sentence yet' }));
    }
    const acts = el('div', { class: 'fv-acts' });
    if (!F.about && !fl.kept) acts.append(button('Rename…', () => { F.about = { flow: F.open, name: human(o.id), label: o.label || '' }; F.dropping = false; draw(); }, { k: 'flow.about', title: 'Change the flow\'s name and its sentence' }));
    if (!fl.kept) acts.append(button('Remove flow…', () => { F.dropping = true; F.about = null; draw(); }, { k: 'flow.remove', title: 'Take the flow out of the app' }));
    acts.append(button(F.busy === 'build' ? 'Building…' : 'Build', () => build(app), { k: 'build', disabled: !!F.busy, title: 'Save, then write the page from the definition' }));
    acts.append(button(F.busy === 'run' ? 'Running…' : 'Run the flow', () => run(app), { k: 'run', class: 'fv-go', disabled: !!F.busy, title: 'Save, build, start the app in a preview, then play the page\'s tests' }));
    box.append(title, acts);
    if (F.dropping) {
      const goes = dropped_with(app, fl);
      box.append(el('div', { class: 'fv-confirm fv-drop', role: 'alertdialog', 'aria-label': 'Remove the flow' },
        el('span', { text: 'Remove ' + human(o.id) + '? Its file ' + fl.file + ' goes at Save' + (goes.length ? ', and with it ' + goes.map((e) => e.label + ' (' + e.id + ')').join(', ') + ', which no other flow uses' : '; it leaves nothing on the page that only it uses') + '.' }),
        button('Remove the flow', () => drop_flow(app, fl, goes), { k: 'flow.remove.yes', class: 'fv-danger' }),
        button('Keep it', () => { F.dropping = false; draw(); }, { k: 'flow.remove.no' })));
    }
    if (F.mode === 'flow' && fl.kept) {
      box.append(el('div', { class: 'fv-add fv-kept', role: 'note' }, el('span', { class: 'fv-hint', text: 'Kept by hand' + (fl.kept.why ? ': ' + fl.kept.why : ': it says more than these cards hold') + '. It is shown as its file says it and is not changed here: its cards, its steps and its name are read from ' + fl.file + ', and Save leaves that file as it is.' })));
    } else if (F.mode === 'flow') {
      const add = el('div', { class: 'fv-add', role: 'group', 'aria-label': 'Add a card' }, el('span', { class: 'fv-hint', text: 'Add a card' }));
      for (const [kind, w] of [['input', 'Input'], ['press', 'Button'], ['question', 'Question'], ['combine', 'Combine'], ['action', 'Action'], ['component', 'Component']]) add.append(button(w, () => { F.adding = kind; F.sel = ''; F.draft = null; F.confirm = ''; draw(); }, { k: 'add.' + kind, class: F.adding === kind ? 'on' : '', 'aria-pressed': F.adding === kind ? 'true' : 'false' }));
      add.append(button('From another flow', () => { F.adding = 'other'; F.sel = ''; F.draft = null; F.confirm = ''; draw(); }, { k: 'add.other', class: F.adding === 'other' ? 'on' : '', 'aria-pressed': F.adding === 'other' ? 'true' : 'false', title: 'Take an output another flow gives' }));
      box.append(add);
    } else {
      const steps = el('div', { class: 'fv-add', role: 'group', 'aria-label': 'What it was found to do' }, el('span', { class: 'fv-hint', text: 'Found' }));
      // (the page's unit tests keep their own line; each display's mark is the step player's)
      const tests = (A.tests && A.tests.tests) || [];
      const tests_ok = tests.filter((x) => x.ok).length;
      steps.append(el('span', { class: 'fv-chip ' + (!tests.length ? 'wait' : tests_ok === tests.length ? 'ok' : 'no'), text: !tests.length ? '· its tests' : (tests_ok === tests.length ? '✓' : '✗') + ' its tests: ' + tests_ok + ' of ' + tests.length, title: tests.map((x) => (x.ok ? '✓ ' : '✗ ') + x.name + (x.says ? ': ' + x.says : '')).join('\n') || 'the page\'s unit tests: not run yet' }));
      for (const [sf, w] of SURFACES) {
        const pl = played_on(A, o.id, sf);
        steps.append(el('span', { class: 'fv-chip ' + (pl.state === 'ok' ? 'ok' : pl.state === 'no' ? 'no' : 'wait'), text: (pl.state === 'playing' ? '… ' : pl.state === 'waiting' ? '· ' : pl.state ? MARK[pl.state] + ' ' : '· ') + w, title: pl.state === 'no' ? pl.words : pl.state === 'left' ? 'not played: ' + pl.words : pl.state === 'ok' ? 'played: every step held on ' + w : pl.state ? 'being played' : 'not played yet: Run the flow' }));
      }
      box.append(steps);
    }
    const said = said_now(app);
    if (said) box.append(el('div', { class: 'fv-said' + (said.bad ? ' bad' : ''), text: said.text, role: 'status' }));
    // (Build's faults, one a line, each showing what it names)
    const faults = A.built_faults || [];
    if (faults.length && F.said_app === app) {
      const ul = el('ul', { class: 'fv-faults', 'aria-label': 'Build\'s faults' });
      faults.forEach((f, i) => {
        const fx = { app, file: 'Build', at: '', says: f };
        ul.append(el('li', {}, button(f, () => press_problem(fx), { class: 'fv-prob', k: 'fault.' + i, title: 'Show what it names' })));
      });
      box.append(ul, el('p', { class: 'fv-said bad fv-nothing', text: 'nothing was written' }));
    }
    return box;
  }

  // ---- a flow renamed, a flow removed ----

  function about_kept(app, fl) {
    const d = F.about, A = F.apps[app], id = slug(d.name || '');
    const fail = (s) => { d.fault = s; draw(); };
    if (!id || !/^[a-z][a-z0-9-]*$/.test(id)) return fail('the flow needs a name');
    if (id !== fl.o.id && A.flows.some((f) => f.o.id === id)) return fail('there is a flow ' + id + ' already');
    const held = id === fl.o.id ? null : A.flows.find((f) => f !== fl && f.file === 'flows/' + id + '.yaml');
    if (held) return fail(held.file + ' holds the flow ' + held.o.id);
    if (!d.label) return fail('say in a sentence what a reader does or sees');
    fl.o.label = d.label;
    if (id !== fl.o.id) {
      // (a new name is a new file: the old one is taken away at Save)
      const was = fl.file;
      F.gone.add(app + '::' + was);
      st.dirty.add(app + '::' + was);
      // (a flow whose output another takes: the take names it by its new name)
      for (const x of A.flows) for (const t of x.o.takes || []) if ('output' in t && t.flow === fl.o.id) { t.flow = id; mark(app, x.file); }
      // (so do a flow that starts after it and the journeys that play it)
      for (const x of A.flows) if (x.o.after === fl.o.id) { x.o.after = id; mark(app, x.file); }
      journeys_renamed(app, fl.o.id, id);
      fl.o.id = id; fl.id = id; fl.file = 'flows/' + id + '.yaml';
      F.gone.delete(app + '::' + fl.file);
      if (A.lead[was] && !A.lead[fl.file]) A.lead[fl.file] = A.lead[was];
      F.open = app + '::' + id;
      if (F.section[app + '::' + was]) F.section[app + '::' + id] = F.section[app + '::' + was];
    }
    F.about = null;
    mark(app, fl.file);
    later();
  }

  // (a flow's id changed in the journeys' files, which this page does not draw: each one's new text)
  function journeys_renamed(app, was, now) {
    const A = F.apps[app];
    for (const [file, read] of Object.entries(st.texts[A.at] || {})) {
      if (!/^journeys\/[^/]+\.yaml$/.test(file)) continue;
      const text = A.journeys[file] || read;
      let o = null;
      try { o = S.parse(text); } catch (e) { continue; } // (one that cannot be read is said by the reader)
      const j = o && o.journey;
      if (!j || !Array.isArray(j.flows) || !j.flows.includes(was)) continue;
      j.flows = j.flows.map((x) => (x === was ? now : x));
      A.journeys[file] = S.rewrite(text, o);
      mark(app, file);
    }
  }

  // (the elements only this flow uses: they go with it)
  function dropped_with(app, fl) {
    const els = ((page_of(app, fl.o.page) || {}).body || {}).elements || [];
    const mine = new Set();
    for (const t of fl.o.takes || []) mine.add(t.element || t.press || picked_in(t));
    for (const s of fl.o.shows || []) mine.add(s.element);
    for (const d of fl.o.does || []) if (LAYERS.has(verb_of(d))) mine.add(layer_el(d));
    return els.filter((e) => e && mine.has(e.id) && !used_elsewhere(app, fl, e.id));
  }
  function drop_flow(app, fl, goes) {
    const A = F.apps[app];
    const used = (fl.o.gives || []).flatMap((g) => takers_of(app, fl.o.id, g.id).map((x) => g.id + ' (taken by ' + human(x.o.id) + ')'));
    if (used.length) { F.dropping = false; say(app, 'remove', 'not removed: an output in use is not removed, ' + used.join(', ')); draw(); return; }
    for (const e of goes) drop_element(app, fl.o.page, e.id);
    // (what the tests enter in them, and in what a dialog that goes asks)
    const asked = (fl.o.does || []).filter((d) => LAYERS.has(verb_of(d)) && goes.some((e) => e.id === layer_el(d))).flatMap((d) => layer_asked(d));
    for (const e of [...goes, ...asked]) if (e.id in A.inputs) { delete A.inputs[e.id]; mark(app, 'samples/inputs.yaml'); }
    A.flows = A.flows.filter((x) => x !== fl);
    F.gone.add(app + '::' + fl.file);
    st.dirty.add(app + '::' + fl.file);
    F.sel = ''; F.dropping = false; F.edit = null;
    st.ix = S.index(st.model);
    // (Flow mode stays: on the next flow, or on the app's empty state with New flow)
    const next = A.flows[0];
    st.app = app;
    if (next) open_flow(app, next.o.id);
    else { F.open = ''; F.mode = 'flow'; draw(); }
  }

  function graph(fl) {
    const app = app_of_open(), g = graph_of(app, fl), L = layout(g);
    const box = el('div', { class: 'fv-graph', 'aria-label': 'The flow\'s graph' });
    if (!g.cards.length) { box.append(el('p', { class: 'fv-empty', text: 'No cards yet: add an input, a button, a question, an action or a component above.' })); return box; }
    const canvas = el('div', { class: 'fv-canvas' });
    canvas.style.width = L.width + 'px'; canvas.style.height = L.height + 'px';
    const NS = 'http://www.w3.org/2000/svg', svg = document.createElementNS(NS, 'svg');
    svg.setAttribute('width', L.width); svg.setAttribute('height', L.height); svg.setAttribute('class', 'fv-lines');
    const defs = document.createElementNS(NS, 'defs');
    for (const m of ['n', 'on', 'off']) {
      const mk = document.createElementNS(NS, 'marker');
      mk.setAttribute('id', 'fv-arrow-' + m); mk.setAttribute('viewBox', '0 0 8 8'); mk.setAttribute('refX', '7'); mk.setAttribute('refY', '4'); mk.setAttribute('markerWidth', '8'); mk.setAttribute('markerHeight', '8'); mk.setAttribute('markerUnits', 'userSpaceOnUse'); mk.setAttribute('orient', 'auto');
      const p = document.createElementNS(NS, 'path'); p.setAttribute('d', 'M0,0 L8,4 L0,8 z'); p.setAttribute('class', 'fv-head-' + m);
      mk.append(p); defs.append(mk);
    }
    svg.append(defs);
    const outs = {}, ins = {};
    for (const l of L.links) { outs[l.from] = (outs[l.from] || 0) + 1; ins[l.to] = (ins[l.to] || 0) + 1; }
    const sel = F.sel;
    for (const l of L.links) {
      const r = route(L, l), state = !sel ? 'n' : l.from === sel || l.to === sel ? 'on' : 'off';
      const path = document.createElementNS(NS, 'path');
      path.setAttribute('d', r.d); path.setAttribute('class', 'fv-line ' + state); path.setAttribute('marker-end', 'url(#fv-arrow-' + state + ')');
      const hit = document.createElementNS(NS, 'path');
      hit.setAttribute('d', r.d); hit.setAttribute('class', 'fv-hit');
      const t = document.createElementNS(NS, 'title');
      const from = g.cards.find((c) => c.id === l.from), to = g.cards.find((c) => c.id === l.to);
      t.textContent = (from ? from.label : l.from) + ' → ' + (to ? to.label : l.to) + (l.says ? ': ' + l.says : '');
      hit.append(t);
      svg.append(path, hit);
      if (l.says) {
        // (its words beside it: by the card it comes to where that has one line in, else by the one it leaves)
        const tx = document.createElementNS(NS, 'text');
        tx.setAttribute('class', 'fv-says ' + state);
        if (l.back) { tx.setAttribute('x', r.mx); tx.setAttribute('y', r.my); tx.setAttribute('text-anchor', 'middle'); }
        else if (ins[l.to] === 1) { tx.setAttribute('x', r.tx - 8); tx.setAttribute('y', r.ty - 6); tx.setAttribute('text-anchor', 'end'); }
        else if (outs[l.from] === 1) { tx.setAttribute('x', r.lx + 6); tx.setAttribute('y', r.ly - 6); }
        else continue;
        // (words wider than the gap between columns stand on two lines, above the line)
        const cut = l.says.length * 6 > GX - 14 && !l.back ? l.says.lastIndexOf(' ', Math.ceil(l.says.length / 2) + 2) : -1;
        if (cut > 0) {
          const x = tx.getAttribute('x'), y = Number(tx.getAttribute('y'));
          for (const [i, part] of [l.says.slice(0, cut), l.says.slice(cut + 1)].entries()) {
            const sp = document.createElementNS(NS, 'tspan');
            sp.setAttribute('x', x); sp.setAttribute('y', y - 12 + i * 12); sp.textContent = part;
            tx.append(sp);
          }
        } else tx.textContent = l.says;
        svg.append(tx);
      }
    }
    canvas.append(svg);
    const near = new Set(sel ? L.links.filter((l) => l.from === sel || l.to === sel).flatMap((l) => [l.from, l.to]) : []);
    const A = F.apps[app], bad = marked(app, fl).cards;
    for (const c of g.cards) {
      const p = L.at[c.id];
      const cls = 'fv-card k-' + c.kind + (c.id === sel ? ' on' : '') + (sel && c.id !== sel ? (near.has(c.id) ? ' near' : ' far') : '') + (bad.has(c.id) ? ' bad' : '');
      const b = button('', () => { F.sel = F.sel === c.id ? '' : c.id; F.adding = ''; F.draft = null; F.confirm = ''; F.mode = F.mode === 'run' ? 'run' : 'flow'; draw(); }, { class: cls, k: 'card.' + c.id, title: c.label + ' · ' + c.words + (bad.has(c.id) ? ' · a fault names it' : ''), 'aria-pressed': c.id === sel ? 'true' : 'false', 'aria-label': (c.label || '(no label)') + ', ' + c.words + (bad.has(c.id) ? ', a fault names it' : '') });
      b.style.left = p.x + 'px'; b.style.top = p.y + 'px'; b.style.width = CW + 'px'; b.style.height = CH + 'px';
      b.append(el('strong', { text: c.label || '(no label)' }), el('span', { text: c.words }));
      canvas.append(b);
      // (under a card, only what the helper answered of it: a question's last Try)
      const tried = c.kind === 'question' || c.kind === 'combine' ? F.tried[app + '::' + fl.o.id + '::' + c.ref] : null;
      if (tried) { const u = el('div', { class: 'fv-under' + (tried.refused ? ' bad' : ''), text: tried.refused ? 'Try refused' : 'tried: ' + tried.count + ' row' + (tried.count === 1 ? '' : 's') }); u.style.left = p.x + 'px'; u.style.top = (p.y + CH + 2) + 'px'; u.style.width = CW + 'px'; canvas.append(u); }
    }
    box.append(canvas);
    box.append(el('p', { class: 'fv-legend', text: (sel ? 'The card ringed is the one chosen; the blue lines are its links.' : 'Press a card to see it below; its links turn blue.') + (bad.size ? ' A card edged red is one a fault names.' : '') }));
    void A;
    return box;
  }

  // ---- drawing: a card's panel ----

  // in words: what a card comes from and goes to
  function from_to(fl, id) {
    const g = graph_of(app_of_open(), fl), name = (x) => { const c = g.cards.find((k) => k.id === x); return c ? c.label : x.split(':').slice(1).join(':'); };
    const and = (l) => (l.length < 2 ? l.join('') : l.slice(0, -1).join(', ') + ' and ' + l[l.length - 1]);
    const from = [...new Set(g.links.filter((l) => l.to === id).map((l) => name(l.from)))], to = [...new Set(g.links.filter((l) => l.from === id).map((l) => name(l.to)))];
    return [from.length ? 'Comes from ' + and(from) + '.' : 'Comes from nothing in the flow.', to.length ? 'Goes to ' + and(to) + '.' : 'Goes nowhere yet.'].join(' ');
  }

  function panel(fl) {
    const app = app_of_open();
    const box = el('section', { class: 'fv-panel', 'aria-label': 'The card chosen' });
    box._key = panel_key();
    if (F.adding) { const a = adder(fl, app, F.adding); box._d = a._d; box.append(a); return box; }
    const g = graph_of(app, fl), c = g.cards.find((x) => x.id === F.sel);
    if (fl.kept) {
      if (!c) { box.append(el('p', { class: 'fv-empty', text: 'Press a card in the graph to read it here.' })); return box; }
      const act = c.kind === 'action' ? fl.kept.does.find((d) => d.id === c.ref) : null;
      box.append(el('div', { class: 'fv-ptop' }, el('h2', { text: c.label || c.ref }), el('span', { class: 'fv-hint', text: c.words || c.kind }), el('span', { class: 'fv-ft', text: from_to(fl, c.id) })));
      const body = el('div', { class: 'fv-pbody' });
      if (act) body.append(el('p', { text: (act.words || '') + (act.again && act.again.length ? '; then asks again: ' + act.again.join(', ') : '') + '.' }));
      if (act && act.columns && act.columns.length) body.append(el('p', { class: 'fv-hint', text: 'Its columns: ' + act.columns.map((k) => k.column + (k.next ? ' numbered next' : k.is ? ' from ' + k.is : ' = “' + k.value + '”')).join(', ') + '.' }));
      if (act && act.ask_first) body.append(el('p', { class: 'fv-hint', text: 'Asks first: “' + act.ask_first + '”' }));
      body.append(el('p', { class: 'fv-hint', text: 'Read from ' + fl.file + '. This card is not changed here yet: change the file, and it is read again when the page is opened.' }));
      box.append(body);
      return box;
    }
    if (!c) { box.append(el('p', { class: 'fv-empty', text: 'Press a card in the graph to change it here, or add one.' })); return box; }
    if (c.kind === 'start') {
      box.append(el('div', { class: 'fv-ptop' }, el('h2', { text: c.label }), el('span', { class: 'fv-hint', text: timed(fl.o) ? 'Start, a timer on the page' : 'Start, a schedule on the server' }), el('span', { class: 'fv-ft', text: from_to(fl, c.id) })));
      box.append(el('div', { class: 'fv-pbody' }, el('p', { class: 'fv-hint', text: 'How the flow starts is chosen under It starts, above the graph: ' + (timed(fl.o) ? 'its interval, the input it runs while, and the most runs it makes.' : 'its days, its time and its time zone.') })));
      return box;
    }
    const own_q = c.kind !== 'question' || (fl.o.asks || []).some((a) => a.id === c.ref);
    const row_only = c.kind === 'component' && takes_row(fl.o, c.ref) && !(fl.o.shows || []).some((s) => s.element === c.ref);
    const written = c.kind === 'table' && (fl.o.does || []).some((d) => ON_TABLE.has(verb_of(d)) && d[verb_of(d)] === c.ref);
    const by_code = c.kind === 'question' && own_q && ((fl.o.asks || []).find((a) => a.id === c.ref) || {}).custom !== undefined;
    const kind_words = { taken: 'Output of another flow, taken', input: 'Input', press: 'Button', table: written ? 'Table, written by the flow' : 'Table, read by the flow', question: by_code ? 'Question, asked by custom code' : own_q ? 'Question, a query over a table' : notebook_asks(fl.o).some((x) => x.id === c.ref) ? 'Question, what a notebook keeps' : 'Question of another flow, asked again here', output: 'Output', component: row_only ? 'Component, its row picked' : 'Component', action: 'Action', page: 'Page, gone to', combine: is_over((fl.o.asks || []).find((x) => x.id === c.ref)) ? 'A question over an earlier output' : 'Two outputs combined into one' }[c.kind];
    const top = el('div', { class: 'fv-ptop' }, el('h2', { text: c.label || c.ref }), el('span', { class: 'fv-hint', text: kind_words }), el('span', { class: 'fv-ft', text: from_to(fl, c.id) }));
    if (c.kind === 'input' || c.kind === 'press') {
      const others = F.apps[app].flows.filter((x) => x !== fl && (x.o.takes || []).some((t) => t.element === c.ref || t.press === c.ref)).map((x) => human(x.o.id));
      if (others.length) top.append(el('span', { class: 'fv-hint fv-shared', text: 'also taken by ' + others.join(', ') }));
    }
    const in_layer = c.kind === 'input' ? asked_in(fl.o, c.ref) : null;
    if (c.kind !== 'table' && c.kind !== 'page' && own_q && !in_layer) {
      if (F.confirm === c.id) top.append(el('span', { class: 'fv-confirm' }, 'Remove it from the flow' + (['input', 'press', 'component'].includes(c.kind) ? ' and its element from the page' : '') + '?', button('Remove', () => remove_card(fl, app, c), { k: 'remove.yes', class: 'fv-danger' }), button('Keep it', () => { F.confirm = ''; draw(); }, { k: 'remove.no' })));
      else top.append(button('Remove…', () => { F.confirm = c.id; draw(); }, { k: 'remove', title: 'Take the card out of the flow' }));
    }
    box.append(top);
    const body = el('div', { class: 'fv-pbody' });
    // (the form of the card in hand is kept while it is in hand: a new section half typed stays. It is
    // read again where the card was changed elsewhere since, as in Details: its old words, kept,
    // would be written back over the new ones at the next change made here)
    const held = (make) => {
      const id = F.open + '::' + c.id;
      if (!F.edit || F.edit.id !== id || F.edit.from !== said_by(make)) F.edit = { id, d: make(), make, from: said_by(make) };
      return F.edit.d;
    };
    if (in_layer) body.append(asked_view(app, fl, in_layer));
    else if (c.kind === 'input' && (fl.o.takes || []).some((t) => t.address === c.ref)) body.append(address_view(fl, app, c.ref));
    else if (c.kind === 'input') body.append(input_form(fl, app, held(() => input_draft(fl, app, c.ref)), c.ref));
    else if (c.kind === 'press') body.append(press_form(fl, app, held(() => press_draft(fl, app, c.ref)), c.ref));
    else if (c.kind === 'table') body.append(table_view(app, c.ref, written));
    else if (c.kind === 'question' && !own_q) body.append(asked_elsewhere(app, fl, c.ref));
    else if (c.kind === 'question') body.append(asked_form(fl, app, held(() => question_draft(fl, c.ref)), c.ref));
    else if (c.kind === 'combine') body.append(combine_form(fl, app, held(() => (is_over((fl.o.asks || []).find((a) => a.id === c.ref)) ? over_draft(fl, c.ref) : combine_draft(fl, c.ref))), c.ref));
    else if (c.kind === 'output') body.append(output_form(fl, app, held(() => output_draft(fl, c.ref)), c.ref));
    else if (c.kind === 'taken') body.append(taken_view(fl, app, c.ref));
    else if (c.kind === 'page') body.append(el('p', { class: 'fv-hint', text: 'A page of the app: an action of this flow goes to it, by a link that hands it the inputs its form names.' }));
    else if (row_only) body.append(row_view(app, fl, c.ref));
    else if (c.kind === 'component') body.append(component_form(fl, app, held(() => component_draft(fl, app, c.ref)), c.ref));
    else if (c.kind === 'action') body.append(action_form(fl, app, held(() => action_draft(fl, app, c.ref)), c.ref));
    box.append(body);
    if (F.edit && F.edit.id === F.open + '::' + c.id) box._d = F.edit.d;
    return box;
  }
  // (what the panel holds: while it is the same, a value changed leaves the panel be)
  const panel_key = () => [F.open, F.mode, F.sel, F.adding, F.confirm, F.busy].join('|');
  // the panel kept, its words that follow the values made true again
  function patch_panel(box, fl) {
    const app = app_of_open(), g = graph_of(app, fl), c = g.cards.find((x) => x.id === F.sel);
    if (c) {
      const h2 = box.querySelector('.fv-ptop h2'), ft = box.querySelector('.fv-ptop .fv-ft');
      if (h2) h2.textContent = c.label || c.ref;
      if (ft) ft.textContent = from_to(fl, c.id);
    }
    const d = box._d;
    if (d) {
      for (const p of box.querySelectorAll('.fv-fault')) p.textContent = d.fault || '';
      if (d.patch) d.patch();
    }
  }

  // the form of a card being added: the same form, empty, and Add
  function adder(fl, app, kind) {
    if (kind === 'other') return other_adder(fl, app);
    const d = F.draft || (F.draft = blank(fl, app, kind));
    const words = { input: 'A new input', press: 'A new button', question: 'A new question', combine: 'Combine two outputs', action: 'A new action', component: 'A new component' }[kind];
    const top = el('div', { class: 'fv-ptop' }, el('h2', { text: words }), el('span', { class: 'fv-hint', text: { input: 'a control the reader fills in; its element goes on the page', press: 'a button the reader presses; its element goes on the page', question: 'a query over one table, or custom code, and the output it gives', combine: 'two outputs the flow has or takes, made one: joined, one after the other, or added up', action: 'what a button does: a row written, changed or removed, a value set, questions asked again, a page gone to, or custom code', component: 'what shows an output on the page' }[kind] }));
    const body = el('div', { class: 'fv-pbody' });
    const forms = { input: input_form, press: press_form, question: asked_form, combine: combine_form, action: action_form, component: component_form };
    body.append(forms[kind](fl, app, d, null));
    const acts = el('div', { class: 'fv-padd' }, button('Add the ' + { input: 'input', press: 'button', question: 'question', combine: 'combined output', action: 'action', component: 'component' }[kind], () => {
      const fault = commit(fl, app, kind, d, null);
      if (fault) { d.fault = fault; draw(); return; }
      F.adding = ''; F.draft = null; draw();
    }, { k: 'add.do', class: 'fv-go' }), button('Cancel', () => { F.adding = ''; F.draft = null; draw(); }, { k: 'add.cancel' }));
    const box = el('div', {}, top, body, acts);
    box._d = d;
    return box;
  }

  function blank(fl, app, kind) {
    const sec = F.section[app + '::' + fl.o.id] || '';
    if (kind === 'input') return { from: 'new', take: '', id: '', label: '', type: 'datepicker', group: sec, first: '', test: '' };
    if (kind === 'press') return { from: 'new', take: '', id: '', label: '', group: sec, primary: false, look: {} };
    if (kind === 'combine') return combine_blank(fl, app);
    if (kind === 'question') { const t = (F.apps[app].desc.tables || [])[0]; return { id: '', label: '', table: t ? t.id : '', rows: 'latest', where: [], columns: [], sort: [], limit: '', again: [] }; }
    if (kind === 'action') {
      // (a new action writes a row where the app has a table it may write, else it is custom code)
      const p = (fl.o.takes || []).find((t) => 'press' in t), w = writable(app);
      const d = { id: '', label: '', press: p ? p.press : '', kind: w.length ? 'write' : 'custom', custom: '', as: 'function', keeps: '', with: [], gives: '', shape: 'row', reach: 'page', columns: '',
        table: w.length ? w[0].id : '', row: '', puts: [], fills: [], ask: false, question: '', again: null, clears: [], target: '', set_how: 'value', set_value: '', set_is: '', page: '', hands: [], change: '', handler: '', done: '', signs_in: false, code_row: '', at_reads: '', at_column: '', by_hand: false };
      d.id = action_id(fl, d.kind);
      return d;
    }
    const outs = fl.o.gives || [];
    const rows = outs.length ? [] : row_tables(app, fl.o.page, '');
    if (rows.length) return { kind: 'stat', reads: rows[0].id, row_read: true, id: '', label: '', group: sec, empty: '', cols: null, column: '' };
    return { kind: outs.length && outs[0].shape === 'row' ? 'stat' : 'table', reads: outs.length ? outs[0].id : '', row_read: false, id: '', label: '', group: sec, empty: '', cols: null, column: '' };
  }

  // ---- what an action works on: the tables it may write, the rows a reader picks, the questions ----

  // the tables data.yaml marks `writes: true`
  const writable = (app) => (F.apps[app].desc.tables || []).filter((t) => t.writes);
  const table_of = (app, id) => (F.apps[app].desc.tables || []).find((t) => t.id === id);
  // (what the kit's manifest says of a type's component: as the page read the kit beside the design
  // (spec.js), else as describe gives it, else nothing, and then a table picks a row, a button asks first)
  const part_of = (app, type) => S.part_drawing(S.app_of(st.model, app), type) || (((F.apps[app] || {}).desc || {}).components || []).find((x) => x.draws === type) || {};
  const picks_row = (app, type) => { const p = part_of(app, type); return 'picks_row' in p ? !!p.picks_row : type === 'table'; };
  const asks_first_ok = (app, type) => { const p = part_of(app, type); return 'asks_first' in p ? !!p.asks_first : p.role ? p.role === 'press' : type === 'button'; };
  // what a table element shows: the show of it in any flow, and the question it reads
  const show_of = (app, id) => { for (const fl of F.apps[app].flows) for (const s of fl.o.shows || []) if (s.element === id) return s; return null; };
  // the table elements of a page whose row a reader may pick: shown from a question (over `table`
  // where one is named), and of a component that picks a row
  function row_tables(app, page_id, table) {
    const els = ((page_of(app, page_id) || {}).body || {}).elements || [];
    return els.filter((e) => {
      if (!e || !e.id || !picks_row(app, e.type)) return false;
      const s = show_of(app, e.id), q = s && ask_giving(app, s.reads);
      return !!(q && q.id) && (!table || (q.query || {}).table === table);
    });
  }
  // the columns of the row picked in a table element: its question's, else its table's
  function row_columns(app, id) {
    const s = show_of(app, id), q = s ? ask_giving(app, s.reads) : null, qy = (q && q.query) || {};
    if (q && q.id && (q.combine || is_over(q))) return out_cols(app, q.id).map((c) => c.id);
    if (ask_columns(q).length) return ask_columns(q).slice();
    const t = table_of(app, qy.table);
    return t ? t.columns.map((c) => c.id) : [];
  }
  // the questions of a page, of every flow on it, in the flows' order
  const page_questions = (app, page_id) => F.apps[app].flows.filter((x) => x.o.page === page_id).flatMap((x) => x.o.asks || []);
  // (a free id for a new action in its flow: what it is, as the sample's add, change, remove)
  function action_id(fl, kind) {
    const base = { write: 'add', change: 'change', remove: 'remove', set: 'set', again: 'again', go: 'go', dialog: 'open-dialog', drawer: 'open-drawer' }[kind];
    if (!base) return '';
    const busy = (x) => (fl.o.does || []).some((d) => d.id === x);
    if (!busy(base)) return base;
    for (let n = 2; ; n++) if (!busy(base + '-' + n)) return base + '-' + n;
  }
  // a row take put in the flow where it has none: before what it takes besides (what a reader picks
  // comes first, as the sample's flows say it)
  function take_row(o, id) {
    if (!id || takes_row(o, id)) return;
    const ts = o.takes || (o.takes = []);
    let at = 0;
    while (at < ts.length && ('row' in ts[at] || 'rows' in ts[at])) at++;
    ts.splice(at, 0, { row: id });
  }

  // a draft from what the flow holds, for each kind
  function input_draft(fl, app, id) {
    const e = element_of(app, fl.o.page, id), t = (fl.o.takes || []).find((x) => x.element === id) || {};
    return { id, label: e.label, type: e.type === 'textfield' && (e.look || {}).typed === 'hidden' ? 'password' : e.type, look: Object.assign({}, e.look || {}), group: e.group || '', first: t.default === undefined ? '' : String(t.default), test: F.apps[app].inputs[id] === undefined ? '' : String(F.apps[app].inputs[id]) };
  }
  function press_draft(fl, app, id) { const e = element_of(app, fl.o.page, id); return { id, label: e.label, group: e.group || '', primary: !!e.primary, look: Object.assign({}, e.look || {}) }; }
  function question_draft(fl, id) {
    const a = (fl.o.asks || []).find((x) => x.id === id) || { query: {} }, qy = a.query || {};
    if (a.custom !== undefined) return { id, label: a.label || '', by_code: true, custom: a.custom || '', with: (a.with || []).slice(), own_cols: a.columns === 'its-own', more: a.more === true, fresh: !!a.fresh, cols: Array.isArray(a.columns) ? a.columns.join(', ') : '', key: (a.key || [])[0] || '', table: '', rows: 'latest', where: [], columns: [], sort: [], limit: '', again: (a.again || []).map((p) => p.press) };
    return { id, label: a.label || '', table: qy.table || '', rows: qy.rows || 'latest', where: (qy.where || []).map((w) => ({ column: w.column, is: w.is, unless: !!w['unless-empty'] })), columns: (qy.columns || []).slice(), sort: (qy.sort || []).map((s) => ({ column: s.column, newest: !!s['newest-first'] })), limit: qy.limit === undefined ? '' : String(qy.limit), again: (a.again || []).map((p) => p.press) };
  }
  function action_draft(fl, app, id) {
    const d = (fl.o.does || []).find((x) => x.id === id) || {}, g = (fl.o.gives || []).find((x) => x.id === d.gives) || {};
    const kind = verb_of(d) || 'custom';
    const hands = kind === 'go' ? (d.with || []).map(hand_draft) : [];
    const coded = kind === 'custom' && code_as(d) !== 'notebook';
    return layer_draft(fl, app, d, {
      id, id_typed: true, label: d.label || '', press: (d.trigger || {}).press || '', change: (d.trigger || {}).change || '', kind,
      custom: kind === 'custom' ? d.custom || '' : '', handler: kind === 'frame' ? d.frame || '' : '', as: code_as(d) || 'function', keeps: d.keeps || '', with: kind === 'custom' || kind === 'frame' ? (d.with || []).slice() : [],
      done: d.done || '', signs_in: !!d['signs-in'], code_row: kind === 'custom' ? d.row || '' : '', at_reads: (d.at || {}).reads || '', at_column: (d.at || {}).column || '', by_hand: kind === 'go' && !!(page_of(app, d.go) || { meta: {} }).meta['by-hand'], gives: d.gives || '', shape: g.shape || 'row', reach: g.reach || 'page', columns: (g.columns || []).join(', '),
      table: ON_TABLE.has(kind) ? d[kind] : (writable(app)[0] || {}).id || '', row: d.row || '',
      puts: (d.columns || []).map((c) => ({ column: c.column, how: c.next ? 'next' : c.is ? 'in' : 'value', is: c.is || '', value: c.value === undefined ? '' : String(c.value) })),
      ask: !!d['ask-first'], question: d['ask-first'] || '',
      again: ON_TABLE.has(kind) || kind === 'again' ? asked_again(fl.o, d) : (coded || kind === 'frame') && d.again ? d.again.slice() : null, clears: (d.clears || []).slice(),
      target: kind === 'set' ? d.set || '' : '', set_how: kind === 'set' && d.is ? 'input' : kind === 'set' && (d.from !== undefined || d.by !== undefined) ? 'count' : 'value', set_value: d.value === undefined ? '' : String(d.value), set_is: d.is || '',
      page: kind === 'go' ? d.go || '' : '', hands,
      writes: d.writes || '', from: d.from === undefined ? '' : String(d.from), by: d.by === undefined ? '' : String(d.by),
      fills: kind === 'custom' ? (d.fills || []).map((f) => ({ input: f.input || '', column: f.column || '' })) : [],
    });
  }
  function component_draft(fl, app, id) {
    const s = (fl.o.shows || []).find((x) => x.element === id) || {}, e = element_of(app, fl.o.page, id);
    const d = { kind: e.type || 'table', sort: s.sort === true, cells: s.cells ? JSON.parse(JSON.stringify(s.cells)) : null, reads: s.reads || '', row_read: !!s.reads && takes_row(fl.o, s.reads), id, label: e.label, group: e.group || '', empty: s.empty || '', column: s.column || '', format: s.format || '', cols: (s.columns || []).map((c) => ({ column: c.column, label: c.label || '', format: c.format || '', tone: c.tone || '', shown: true })) };
    return Object.assign(d, shown_draft(s));
  }
  // (what a show says beside what it reads, as its panel holds it: its tone, when it is shown, a
  // slider's ends, a chart's and a grid of tiles' configuration)
  function shown_draft(s) {
    const t = s.tone, w = while_of(s) || { how: '', of: '', is: '' };
    return {
      tone_how: !t ? '' : typeof t === 'object' ? ('column' in t ? 'column' : 'above') : String(t), tone_column: t && typeof t === 'object' ? t.column || '' : '', tone_above: t && typeof t === 'object' && t.above !== undefined ? String(t.above) : '', tone_is: t && typeof t === 'object' ? t.is || '' : '',
      while_how: s.tells === 'done' ? 'told' : w.how, while_of: w.of, while_is: w.is,
      ends: s.ends ? { reads: s.ends.reads || '', from: s.ends.from || '', to: s.ends.to || '' } : null,
      chart: s.chart ? JSON.parse(JSON.stringify(s.chart)) : null,
      tiles: s.tiles ? JSON.parse(JSON.stringify(s.tiles)) : null,
    };
  }
  // and the show made from it, in the order the files write a show's keys
  function show_made(d, base) {
    const x = base;
    if (d.format) x.format = d.format;
    if (d.tone_how === 'by-sign') x.tone = 'by-sign';
    else if (d.tone_how === 'column') x.tone = { column: d.tone_column };
    else if (d.tone_how === 'above') x.tone = { above: typed(d.tone_above, 'number'), is: d.tone_is };
    return x;
  }
  function show_rest(d, x) {
    if (d.ends && d.ends.reads) x.ends = { reads: d.ends.reads, from: d.ends.from, to: d.ends.to };
    if (d.chart && d.chart.kind) x.chart = chart_file(d.chart);
    if (d.tiles) x.tiles = tiles_file(d.tiles);
    if (d.while_how === 'told') x.tells = 'done';
    else if (d.while_how === 'holds') x.while = { holds: d.while_of, is: d.while_is };
    else if (d.while_how) x.while = { [d.while_how]: d.while_of };
    return x;
  }

  // a change to an existing card is made as it is typed; a new one waits for Add
  const live = (fl, app, kind, d, was) => () => {
    if (was === null) return;
    d.fault = commit(fl, app, kind, d, was) || '';
    // (what the card says now is this form's own doing)
    if (F.edit && F.edit.d === d) F.edit.from = said_by(F.edit.make);
  };
  // (a card as its form would be filled in from it: the same words while nothing of it changed)
  const said_by = (make) => { try { return JSON.stringify(make()); } catch (e) { return ''; } };

  // (the page's elements of a kind that this flow does not take yet: a second flow can take them too)
  function on_page_not_taken(fl, app, press) {
    const els = ((page_of(app, fl.o.page) || {}).body || {}).elements || [];
    const taken = new Set((fl.o.takes || []).map((t) => t.element || t.press || picked_in(t)));
    return els.filter((e) => e && e.id && !taken.has(e.id) && (press ? e.type === 'button' || e.type === 'list' : INPUT_TYPES.has(e.type) || e.type === 'tabs'));
  }
  // (the names a page's route holds, :NAME, that the flow does not take yet)
  function address_names(app, fl) {
    const route = String((((page_of(app, fl.o.page) || {}).meta || {}).route) || '');
    const names = [...route.matchAll(/:([A-Za-z_][A-Za-z0-9_]*)/g)].map((m) => m[1]);
    return names.filter((n) => !(fl.o.takes || []).some((t) => t.address === n));
  }
  // a name of the page's address the flow takes: what the route says, and what is handed it
  function address_view(fl, app, id) {
    const p = page_of(app, fl.o.page), route = ((p || {}).meta || {}).route || '';
    const t = (fl.o.takes || []).find((x) => x.address === id) || {}, named = new RegExp(':' + id + '(?![A-Za-z0-9_])').test(route);
    const users = (fl.o.does || []).concat(fl.o.asks || []).filter((x) => (x.with || []).includes(id)).map((x) => x.label || x.id);
    // (what it holds: a name of the route's path, or a key of the address's query holding text or a list)
    const seg = el('div', { class: 'fv-seg', role: 'group', 'aria-label': 'What it holds' }, el('span', { class: 'fv-lab', text: 'Holds' }));
    for (const [v, w] of (named || !t.holds ? [['', 'A name of its route']] : []).concat([['text', 'Text'], ['list', 'A list']])) seg.append(button(w, () => {
      if ((t.holds || '') === v) return;
      if (v) t.holds = v; else delete t.holds;
      mark(app, fl.file); later();
    }, { k: 'in.holds.' + (v || 'route'), class: (t.holds || '') === v ? 'on' : '', 'aria-pressed': (t.holds || '') === v ? 'true' : 'false' }));
    return el('div', { class: 'fv-col' },
      t.holds ? fld('Address', el('code', { k: 'in.route', text: route + '?' + id + '=' + (t.holds === 'list' ? 'a|b' : '…') }), 'a key of the address\'s query: kept as a fact of the page, so a reload opens the same; ' + (t.holds === 'list' ? 'its values joined by bars, handed to custom code as a list' : 'handed to custom code as text'))
        : fld('Route', el('code', { k: 'in.route', text: route }), 'the page\'s address names it as :' + id + '; no control holds it'),
      seg,
      el('p', { class: 'fv-hint', text: users.length ? 'Handed to ' + and_words(users) + '.' : 'Nothing is handed it yet: custom code takes it by its name (with: [' + id + ']).' }),
      said_at(app, fl, 'in:' + id, ['address', 'holds']));
  }
  // a new card's choice: an element the page has, or a new one
  function has_or_new(fl, app, d, press, k) {
    const there = on_page_not_taken(fl, app, press);
    const named = press ? [] : address_names(app, fl);
    // (a table of the page whose row a reader picks, the flow does not take yet: its row taken, `{ row: TABLE }`)
    const tables = press ? [] : (((page_of(app, fl.o.page) || {}).body || {}).elements || []).filter((e) => e && e.id && picks_row(app, e.type) && !(fl.o.takes || []).some((t) => picked_in(t) === e.id || t.element === e.id));
    // (a name of its address is offered to every input: one its route names, or a key of its query that holds a value)
    if (press && !there.length && !tables.length) { d.from = 'new'; return null; }
    if (!there.length && d.from === 'page') d.from = 'new';
    const box = el('div', { class: 'fv-sub' });
    const seg = el('div', { class: 'fv-seg', role: 'group', 'aria-label': press ? 'Which button' : 'Which input' }, el('span', { class: 'fv-lab', text: press ? 'Button' : 'Input' }));
    for (const [w, words] of (there.length ? [['page', 'One the page has']] : []).concat([['new', 'A new one']]).concat(press ? [] : [['address', 'A name of its address']]).concat(tables.length ? [['row', 'The row picked in a table']] : [])) seg.append(button(words, () => { d.from = w; if (w === 'address' && !named.includes(d.take)) d.take = named[0] || ''; if (w === 'row' && !tables.some((e) => e.id === d.take)) d.take = tables[0].id; later(); }, { k: k + '.from.' + w, class: d.from === w ? 'on' : '', 'aria-pressed': d.from === w ? 'true' : 'false' }));
    box.append(seg);
    if (d.from === 'address') {
      const p = page_of(app, fl.o.page);
      const route = ((p || {}).meta || {}).route || '', held_ = !named.includes(d.take);
      box.append(fld('Its name', pick(k + '.address', named.map((n) => [n, n + '  (:' + n + ' of ' + route + ')']).concat([['', 'one its route does not name, that holds a value…']]), held_ ? '' : d.take, (v) => { d.take = v; if (v) d.holds = ''; later(); }), 'a name the route ' + route + ' holds: the thing the page shows, handed to custom code; or a key of its query'));
      if (held_) {
        box.append(fld('Name', text(k + '.address.name', d.take, (v) => { d.take = v; soft(); }), 'a key of the address\'s query (' + route + '?NAME=…): kept as a fact of the page, so a reload opens the same'));
        const seg2 = el('div', { class: 'fv-seg', role: 'group', 'aria-label': 'What it holds' }, el('span', { class: 'fv-lab', text: 'Holds' }));
        for (const [v, w] of [['text', 'Text'], ['list', 'A list']]) seg2.append(button(w, () => { d.holds = v; later(); }, { k: k + '.address.holds.' + v, class: d.holds === v ? 'on' : '', 'aria-pressed': d.holds === v ? 'true' : 'false' }));
        box.append(seg2, el('p', { class: 'fv-hint', text: 'a list is kept as its values joined by bars, and handed to custom code as the list' }));
      }
      return box;
    }
    if (d.from === 'row') {
      box.append(fld('Its table', pick(k + '.row', tables.map((e) => [e.id, e.label + '  (' + e.id + ')']), d.take, (v) => { d.take = v; soft(); }), 'a table of ' + ((page_of(app, fl.o.page) || {}).meta || {}).label + ': the row a reader picks in it, handed to what the flow does and shown while one is picked'));
      box.append(picks_part(d.several, (v) => { d.several = v; later(); }, k + '.picks'));
      return box;
    }
    if (d.from === 'page') {
      if (!there.some((e) => e.id === d.take)) d.take = there[0].id;
      box.append(fld('Its element', pick(k + '.take', there.map((e) => [e.id, e.label + '  (' + e.id + ')']), d.take, (v) => { d.take = v; soft(); }), (press ? 'a button' : 'an input') + ' of ' + ((page_of(app, fl.o.page) || {}).meta || {}).label + ' this flow does not take yet; it stays one element, taken by both flows'));
    }
    return box;
  }

  function input_form(fl, app, d, was) {
    const go = live(fl, app, 'input', d, was), box = el('div', { class: 'fv-cols' });
    d.touch = go;
    const left = el('div', { class: 'fv-col' });
    const which = was === null ? has_or_new(fl, app, d, false, 'in') : null;
    if (which) left.append(which);
    if (was === null && (d.from === 'address' || d.from === 'row')) { box.append(left, fault_line(d)); return box; }
    if (was === null && d.from === 'page') {
      const right = el('div', { class: 'fv-col' });
      right.append(fld('First value', text('in.first', d.first, (v) => { d.first = v; }), 'what it holds in this flow before anyone changes it (empty: its kind\'s own)'));
      box.append(left, right, fault_line(d));
      return box;
    }
    left.append(...label_and_id(app, d, was, ['in.label', 'in.id'], { changed: go, hint: 'the element\'s id on the page' }));
    left.append(fld('Kind', pick('in.kind', KINDS_IN.map(([w, t]) => [t, w]).concat(KINDS_IN.some((x) => x[1] === d.type) ? [] : [[d.type, d.type]]), d.type, (v) => { d.type = v; if (v === 'password') d.first = ''; go(); later(); }), d.type === 'password' ? 'a text field drawn as dots; handed to custom code alone, which hashes it' : ''));
    left.append(said_at(app, fl, 'in:' + (was || d.id), ['a password']));
    left.append(section_pick(app, fl.o.page, d, 'in'));
    const right = el('div', { class: 'fv-col' });
    right.append(fld('First value', text('in.first', d.first, (v) => { d.first = v; go(); soft(); }), 'what it holds before anyone changes it (empty: its kind\'s own)'));
    right.append(fld('What a test enters', text('in.test', d.test, (v) => { d.test = v; go(); soft(); }, secret(app, fl.o.page, d.id) ? { type: 'password' } : null), 'kept in samples/inputs.yaml'));
    if (d.type === 'code-editor') right.append(editor_part(app, fl, d, go, 'in:' + (was || d.id)));
    box.append(left, right, fault_line(d));
    return box;
  }
  // a code editor (the kit's code-editor): a cell or a whole file, and the buttons of the page its
  // keys press (`look: { mode, save, run, whole }`), Ctrl+S, Ctrl+Enter and Ctrl+Shift+Enter
  const EDITOR_KEYS = [['save', 'Ctrl+S presses'], ['run', 'Ctrl+Enter presses'], ['whole', 'Ctrl+Shift+Enter presses']];
  function editor_part(app, fl, d, go, card) {
    const lk = d.look || (d.look = {}), box = el('div', { class: 'fv-col' });
    const mode = (looks_of(app, 'code-editor').find((x) => x.id === 'mode') || { default: 'cell', options: ['cell', 'file'] });
    const now = lk.mode || mode.default;
    const seg = el('div', { class: 'fv-seg', role: 'group', 'aria-label': 'What it edits' }, el('span', { class: 'fv-lab', text: 'Edits' }));
    for (const v of mode.options) seg.append(button(v === 'cell' ? 'A cell' : v === 'file' ? 'A whole file' : v, () => { if (now === v) return; lk.mode = v; go(); later(); }, { k: 'in.mode.' + v, class: now === v ? 'on' : '', 'aria-pressed': now === v ? 'true' : 'false' }));
    box.append(seg);
    const buttons = ((body_of(app, fl.o.page) || {}).elements || []).filter((e) => e && e.id && e.type === 'button');
    for (const [key, words] of EDITOR_KEYS) {
      const v = lk[key] || '';
      box.append(fld(words, pick('in.key.' + key, [['', 'no button']].concat(buttons.map((b) => [b.id, b.label + '  (' + b.id + ')'])).concat(v && !buttons.some((b) => b.id === v) ? [[v, v]] : []), v, (x) => { if (x) lk[key] = x; else delete lk[key]; go(); later(); }, { 'aria-label': 'The button ' + words.replace(' presses', '') + ' presses' })));
    }
    box.append(el('p', { class: 'fv-hint', text: 'Each key keeps the text and presses its button, so a press the server refuses is refused alike. In VR and AR it is drawn with Save, Run and Run all.' }), said_at(app, fl, card, ['its key', 'presses', 'code editor']));
    return box;
  }

  function press_form(fl, app, d, was) {
    const go = live(fl, app, 'press', d, was), box = el('div', { class: 'fv-cols' });
    d.touch = go;
    const left = el('div', { class: 'fv-col' });
    const which = was === null ? has_or_new(fl, app, d, true, 'btn') : null;
    if (which) left.append(which);
    if (was === null && d.from === 'page') { box.append(left, fault_line(d)); return box; }
    left.append(...label_and_id(app, d, was, ['btn.label', 'btn.id'], { changed: go }));
    left.append(section_pick(app, fl.o.page, d, 'btn'));
    const right = el('div', { class: 'fv-col' });
    if (was !== null && element_of(app, fl.o.page, was).type === 'list') {
      // (a list whose entry is pressed: the press is of its entries, the list's own words and looks are its component's)
      left.append(el('p', { class: 'fv-hint', k: 'btn.list', text: 'A list: a press of one of its entries, handed to what the press does as the entry\'s words.' }));
      box.append(left, right, fault_line(d));
      return box;
    }
    // (the tick stands in the field column, on one line, under Section)
    left.append(el('div', { class: 'fv-field' }, el('span', { class: 'fv-lab', 'aria-hidden': 'true' }), tick('btn.primary', 'The main action of its section (primary)', d.primary, (v) => { d.primary = v; go(); soft(); })));
    right.append(look_editor(app, 'button', d.look, 'btn.look', (look, ready) => { if (ready) go(); later(); }, was === null ? null : file_look(app, fl.o.page, was)));
    // (a row's own button: one in each row of the table its action's `row:` names; the flow says it
    // as a pick of that table, then a press of the button)
    if (d.look.stands === 'in-rows') {
      const act = (fl.o.does || []).find((x) => (x.trigger || {}).press === (was || d.id));
      const t = act && act.row;
      right.append(el('p', { class: 'fv-hint', k: 'btn.in-rows', text: t ? 'It stands in the rows of ' + (element_of(app, fl.o.page, t).label || t) + ' (' + t + '): a button in each row, one press of it the row picked and ' + (act.label || act.id) + ' run on it. The flow says it as a pick of ' + t + ', then a press of this button.' : 'It stands in the rows of the table its action\'s row names: give the action that it starts a row (`row:`), a table the flow picks.' }));
    }
    box.append(left, right, fault_line(d));
    return box;
  }
  // ---- looks: what the kit's manifest lets an element of a type pick (agreed screen 6) ----

  // the looks Build writes for a type, from the reader's components (`/flow/describe`)
  function looks_of(app, type) {
    return (part_of(app, type).looks || []).filter((lk) => lk.built);
  }
  // an icon of Crow's own set, drawn small
  function icon_svg(name, px) {
    const NS = 'http://www.w3.org/2000/svg', svg = document.createElementNS(NS, 'svg');
    svg.setAttribute('viewBox', '0 0 24 24'); svg.setAttribute('width', px || 18); svg.setAttribute('height', px || 18); svg.setAttribute('aria-hidden', 'true'); svg.setAttribute('class', 'fv-ico');
    const p = document.createElementNS(NS, 'path');
    p.setAttribute('d', (window.CROW_ICONS || {})[name] || ''); p.setAttribute('fill', 'none'); p.setAttribute('stroke', 'currentColor'); p.setAttribute('stroke-width', '2'); p.setAttribute('stroke-linecap', 'round'); p.setAttribute('stroke-linejoin', 'round');
    svg.append(p);
    return svg;
  }
  // a look's words: "text", "icon (refresh)", "both (refresh)"
  function look_words(app, type, look) {
    const out = [];
    for (const lk of looks_of(app, type)) {
      const v = (look || {})[lk.id] || lk.default;
      out.push(lk.label + ': ' + v + (lk.needs_icon.includes(v) && look.icon ? ' (' + look.icon + ')' : ''));
    }
    return out.join(' · ');
  }
  // the choices of each look, and the icon where the choice needs one; `changed` is called
  // with the look as it now is (a choice that needs an icon waits for one when none is picked)
  // (`said`: the look the element's page file says, as read: a look the file says stays said, its
  // default too, so a choice changed and put back leaves the file as it was)
  function look_editor(app, type, look, k, changed, said) {
    const box = el('div', { class: 'fv-look' });
    const lks = looks_of(app, type);
    if (!lks.length) return box;
    for (const lk of lks) {
      // (a choice that is a whole number kept as a number, as the files write `rows: 8`; a look with
      // no default, a table's rows, has a choice of none)
      const v = look[lk.id] === undefined || look[lk.id] === '' ? lk.default : String(look[lk.id]);
      const seg = el('div', { class: 'fv-seg', role: 'group', 'aria-label': lk.label }, el('span', { class: 'fv-lab', text: lk.label }));
      for (const o of (lk.default === '' ? [''] : []).concat(lk.options)) seg.append(button(o === '' ? 'none' : o === 'text' ? 'Text' : o === 'icon' ? 'Icon' : o === 'both' ? 'Icon and text' : o, () => {
        if (o === lk.default && !(said && said[lk.id] !== undefined)) delete look[lk.id]; else look[lk.id] = /^\d+$/.test(o) ? Number(o) : o;
        // (the icon goes with a choice of the look that needs one, not with another look's choice)
        if (lk.needs_icon.length && !lk.needs_icon.includes(o)) delete look.icon;
        changed(look, !lk.needs_icon.includes(o) || !!look.icon);
      }, { k: k + '.' + lk.id + '.' + (o === '' ? 'none' : o), class: v === o ? 'on' : '', 'aria-pressed': v === o ? 'true' : 'false' }));
      box.append(seg);
      if (lk.needs_icon.includes(v)) {
        box.append(el('p', { class: 'fv-hint', text: look.icon ? 'Its icon: ' + look.icon + '. Crow draws it from its own set.' : 'Choose its icon: a button that shows an icon names one.' }));
        const grid = el('div', { class: 'fv-icons', role: 'group', 'aria-label': 'Icons of Crow\'s set' });
        for (const name of lk.icons) {
          const b = button('', () => { look.icon = name; changed(look, true); }, { class: 'fv-iconpick' + (look.icon === name ? ' on' : ''), k: k + '.icon.' + name, title: name, 'aria-pressed': look.icon === name ? 'true' : 'false', 'aria-label': 'Icon ' + name.replace(/_/g, ' ') });
          b.append(icon_svg(name), el('span', { text: name }));
          grid.append(b);
        }
        box.append(grid);
      }
    }
    return box;
  }
  // the look an element's page file says, as read (null where it says none)
  function file_look(app, page, id) {
    const p = page_of(app, page);
    if (!p || typeof p.text !== 'string') return null;
    try {
      const v = (S.parse(p.text) || {}).page || {};
      const e = (v.elements || []).concat(...(v.tabs || []).map((t) => t.elements || [])).find((x) => x && x.id === id);
      return e && e.look && typeof e.look === 'object' ? e.look : null;
    } catch (err) { return null; }
  }
  const look_ready = (app, type, look) => looks_of(app, type).every((lk) => !lk.needs_icon.includes(String((look || {})[lk.id] || lk.default)) || !!(look || {}).icon);
  // (the look an element keeps in its page's file: nothing for the defaults, the choice first, then the icon)
  function set_look(e, look) {
    const kept = {};
    for (const k of Object.keys(look || {})) if (k !== 'icon' && look[k]) kept[k] = look[k];
    if (look && look.icon && Object.keys(kept).length) kept.icon = look.icon;
    if (Object.keys(kept).length) e.look = kept; else delete e.look;
  }

  // (a form's fault, said in one place the panel keeps: a value changed rewrites its words only)
  const fault_line = (d) => { const p = el('p', { class: 'fv-said bad fv-fault', text: d.fault || '', role: 'status' }); p._d = d; return p; };

  function table_view(app, id, written) {
    const t = (F.apps[app].desc.tables || []).find((x) => x.id === id);
    if (!t) return el('p', { class: 'fv-said bad', text: 'data.yaml declares no table ' + id });
    const rows = (F.apps[app].desc.samples || []).find((s) => s.table === id);
    const tb = el('table', { class: 'fv-rows' }, el('thead', {}, el('tr', {}, el('th', { text: 'Column' }), el('th', { text: 'Kind' }), el('th', { text: 'Key' }), el('th', { text: 'Needed' }))));
    const body = el('tbody');
    for (const c of t.columns) body.append(el('tr', {}, el('td', {}, el('code', { text: c.id })), el('td', { text: c.kind }), el('td', { text: t.key.includes(c.id) ? 'key' : '' }), el('td', { text: c.needed ? 'needed' : '' })));
    tb.append(body);
    const how = written ? 'an action of the flow writes it (data.yaml marks it writes: true); its columns are declared there, not changed here' : 'the flow reads it and does not change it here' + (t.writes ? ' (data.yaml marks it writes: true: an action may write it)' : '');
    return el('div', { class: 'fv-col' }, el('p', { class: 'fv-hint', text: 'Declared in data.yaml; ' + how + '. Its key: ' + t.key.join(', ') + '.' + (rows ? ' ' + rows.rows + ' sample row' + (rows.rows === 1 ? '' : 's') + ' in samples/.' : '') }), tb);
  }
  // a question of another flow that this flow's action asks again: read here, changed in its own flow
  function asked_elsewhere(app, fl, id) {
    // (a notebook's output: the table it keeps asked again once it ran, which its action says)
    const nb = notebook_asks(fl.o).find((a) => a.id === id), act = nb && (fl.o.does || []).find((d) => d.gives === id);
    if (nb) return el('div', { class: 'fv-col' }, el('p', { class: 'fv-hint', k: 'ask.notebook', text: 'What the notebook ' + act.custom + ' keeps, given as ' + id + ': the rows of ' + (act.keeps || '?') + ', each key\'s latest, asked again once it has run. It is said at the action ' + step_label(act) + ' (its Gives).' }),
      el('div', { class: 'fv-padd' }, button('Open ' + step_label(act), () => { F.sel = 'do:' + act.id; F.edit = null; draw(); }, { k: 'ask.notebook.open' })));
    const owner = F.apps[app].flows.find((x) => (x.o.asks || []).some((a) => a.id === id));
    const box = el('div', { class: 'fv-col' }, el('p', { class: 'fv-hint', text: owner ? 'Asked in the flow ' + human(owner.o.id) + ' (over ' + ((ask_giving(app, id).query || {}).table || '?') + '); an action of this flow asks it again. It is changed in its own flow.' : 'No flow of the app asks ' + id + '.' }));
    if (owner) box.append(el('div', { class: 'fv-padd' }, button('Open ' + human(owner.o.id), () => open_flow(app, owner.o.id), { k: 'ask.open' })));
    return box;
  }
  // (how many rows a reader picks in a table: one, `{ row: T }`, or several, `{ rows: T }`, a press on a
  // row putting it with the others picked and a press on one picked letting it go)
  function picks_part(several, change, k) {
    const seg = el('div', { class: 'fv-seg', role: 'group', 'aria-label': 'How many rows a reader picks' }, el('span', { class: 'fv-lab', text: 'Picks' }));
    for (const [w, words, on] of [['one', 'One row', !several], ['several', 'Several rows', !!several]]) seg.append(button(words, () => change(w === 'several'), { k: k + '.' + w, class: on ? 'on' : '', 'aria-pressed': on ? 'true' : 'false' }));
    return el('div', { class: 'fv-list' }, seg, el('span', { class: 'fv-hint', text: several ? 'their keys kept as one text, joined by commas: handed to custom code or a go as one value; a stat cannot show a column of several' : 'the row pressed, its columns shown by a stat and handed to what the flow does' }));
  }
  // a table element whose row the flow takes: what it is, and what of this flow names the row
  function row_view(app, fl, id) {
    const e = element_of(app, fl.o.page, id), s = show_of(app, id), owner = s && F.apps[app].flows.find((x) => (x.o.shows || []).includes(s));
    const uses = (fl.o.does || []).filter((d) => d.row === id).map((d) => step_label(d)).concat((fl.o.shows || []).filter((x) => x.reads === id).map((x) => element_of(app, fl.o.page, x.element).label + ' shows its ' + (x.column || 'row')));
    return el('div', { class: 'fv-col' },
      el('p', { class: 'fv-hint', text: 'The row a reader presses in ' + (e.label || id) + ' is taken by this flow: the line "the row picked" runs from here to what names it' + (uses.length ? ' (' + uses.join('; ') + ')' : '') + '.' }),
      el('p', { class: 'fv-hint', text: owner ? 'Its rows are shown by the flow ' + human(owner.o.id) + ' (' + s.reads + ').' : 'No flow shows rows in it yet.' }),
      picks_part(takes_rows(fl.o, id), (v) => { const t = (fl.o.takes || []).find((x) => picked_in(x) === id); if (!t || v === ('rows' in t)) return; picked_as(t, v, id); mark(app, fl.file); later(); }, 'row.picks'),
      said_at(app, fl, 'show:' + id, ['rows picked', 'picks several', 'one row picked']),
      takes_rows(fl.o, id) ? '' : one_of_part(app, fl, id),
      lets_go_part(app, fl, id));
  }
  // (a take of a row made one of several rows, or back: its table first, then a let-go it says, in the
  // file's order; one of two tables' pick is one row's alone)
  function picked_as(t, several, id) {
    const lg = t['lets-go'];
    for (const k of Object.keys(t)) if (k !== 'one-of' || several) delete t[k];
    const one = t['one-of'];
    delete t['one-of'];
    if (several) t.rows = id; else { t.row = id; if (one) t['one-of'] = one; }
    if (lg) t['lets-go'] = lg;
  }
  // (the other tables whose pick a row pressed in this one lets go: `lets-go: [TABLE]` on its take,
  // one way only; a table named must be one whose row the flow takes)
  function lets_go_part(app, fl, id) {
    const t = (fl.o.takes || []).find((x) => picked_in(x) === id);
    if (!t) return '';
    const others = (((page_of(app, fl.o.page) || {}).body || {}).elements || []).filter((e) => e && e.id && e.id !== id && picks_row(app, e.type));
    const now = (t['lets-go'] || []).map(String);
    const put = (o, on) => {
      const next = on ? now.concat(now.includes(o) ? [] : [o]) : now.filter((x) => x !== o);
      if (next.length) t['lets-go'] = next; else delete t['lets-go'];
      mark(app, fl.file); later();
    };
    const list = el('div', { class: 'fv-list', role: 'group', 'aria-label': 'The tables whose pick a row pressed here lets go' });
    for (const e of others) list.append(tick('row.lets-go.' + e.id, e.label + ' (' + e.id + ')', now.includes(e.id), (v) => put(e.id, v), 'A row pressed here lets ' + (e.label || e.id) + '\'s pick go'));
    for (const o of now.filter((x) => !others.some((e) => e.id === x))) list.append(tick('row.lets-go.' + o, o + ' (not a table of the page)', true, (v) => put(o, v)));
    if (!others.length && !now.length) list.append(el('span', { class: 'fv-hint', text: 'the page has no other table whose row is picked' }));
    return el('div', { class: 'fv-field top' }, el('span', { class: 'fv-lab', text: 'Lets go' }),
      el('div', { class: 'fv-col' }, list,
        el('span', { class: 'fv-hint', text: 'a row pressed in ' + (element_of(app, fl.o.page, id).label || id) + ' lets each ticked table\'s pick go (one way only): the flow takes that table\'s row too' }),
        said_at(app, fl, 'show:' + id, ['lets-go', 'pick go'])));
  }
  // (two tables of one pick: `{ row: A, one-of: B }`, a row pressed in one letting the other's go)
  function one_of_part(app, fl, id) {
    const t = (fl.o.takes || []).find((x) => x.row === id);
    if (!t) return '';
    const others = (((page_of(app, fl.o.page) || {}).body || {}).elements || []).filter((e) => e && e.id && e.id !== id && picks_row(app, e.type));
    const now = t['one-of'] || '';
    return el('div', { class: 'fv-field' }, el('label', { text: 'One pick with' }),
      pick('row.one-of', [['', 'no other table']].concat(others.map((e) => [e.id, e.label + ' (' + e.id + ')'])).concat(now && !others.some((e) => e.id === now) ? [[now, now]] : []), now, (v) => { if (v) t['one-of'] = v; else delete t['one-of']; mark(app, fl.file); later(); }, { 'aria-label': 'The table whose pick is one with this one' }),
      el('span', { class: 'fv-hint', text: 'a row pressed in either lets the other\'s go' }),
      said_at(app, fl, 'show:' + id, ['as one with']));
  }

  function question_form(fl, app, d, was) {
    const go = live(fl, app, 'question', d, was), A = F.apps[app], box = el('div', { class: 'fv-cols' });
    const t = (A.desc.tables || []).find((x) => x.id === d.table), cols = t ? t.columns.map((c) => c.id) : [];
    const inputs = (fl.o.takes || []).filter((x) => 'element' in x).map((x) => x.element), presses = (fl.o.takes || []).filter((x) => 'press' in x).map((x) => x.press);
    const label_of = (id) => element_of(app, fl.o.page, id).label || id;
    const left = el('div', { class: 'fv-col' });
    const gives_taken = (x) => (fl.o.gives || []).some((g) => g.id === x) || used_id(app, x);
    const clash = el('span', { class: 'fv-clash', role: 'status', 'aria-live': 'polite', text: id_fault(app, d.id, was, gives_taken) });
    const gives = fld('Gives', text('q.id', d.id, (v) => { d.id = v; go(); soft(); }, { oninput: (ev) => { clash.textContent = id_fault(app, ev.target.value.trim(), was, gives_taken); } }), 'the output\'s name: rows, to its flow');
    gives.insertBefore(clash, gives.children[2] || null);
    left.append(gives);
    left.append(fld('Label', text('q.label', d.label, (v) => { d.label = v; go(); soft(); }), 'its card\'s words (empty: Ask for ' + (d.id || 'its output') + ')'));
    left.append(fld('Table', pick('q.table', (A.desc.tables || []).map((x) => x.id), d.table, (v) => { d.table = v; d.where = []; d.columns = []; d.sort = []; go(); later(); })));
    left.append(fld('Rows', pick('q.rows', [['latest', 'The latest of each key'], ['all', 'Every row']], d.rows, (v) => { d.rows = v; go(); soft(); })));
    const where = el('div', { class: 'fv-list' });
    d.where.forEach((w, i) => {
      where.append(el('div', { class: 'fv-line-row' },
        pick('q.where.' + i + '.column', cols, w.column, (v) => { w.column = v; go(); soft(); }, { 'aria-label': 'Column of condition ' + (i + 1) }),
        el('span', { class: 'fv-hint', text: 'is' }),
        pick('q.where.' + i + '.is', [['', 'an input…']].concat(inputs.map((x) => [x, label_of(x) + ' (the input)'])), w.is, (v) => { w.is = v; go(); later(); }, { 'aria-label': 'Input of condition ' + (i + 1) }),
        tick('q.where.' + i + '.unless', 'unless empty', w.unless, (v) => { w.unless = v; go(); soft(); }, 'Condition ' + (i + 1) + ' holds unless the input is empty'),
        button('×', () => { d.where.splice(i, 1); go(); later(); }, { class: 'fv-x', 'aria-label': 'Take condition ' + (i + 1) + ' out', k: 'q.where.' + i + '.x' })));
    });
    where.append(button('+ Where', () => { d.where.push({ column: cols[0] || '', is: inputs[0] || '', unless: true }); go(); later(); }, { k: 'q.where.add', disabled: !cols.length }));
    left.append(el('div', { class: 'fv-field top' }, el('span', { class: 'fv-lab', text: 'Where' }), where));
    left.append(el('div', { class: 'fv-field top' }, el('span', { class: 'fv-lab', text: 'Columns' }), ordered('q.col', cols, d.columns, (n) => { d.columns = n; go(); later(); })));
    const order = el('div', { class: 'fv-list' });
    d.sort.forEach((s, i) => {
      order.append(el('div', { class: 'fv-line-row' },
        pick('q.sort.' + i + '.column', cols, s.column, (v) => { s.column = v; go(); later(); }, { 'aria-label': 'Column of order ' + (i + 1) }),
        tick('q.sort.' + i + '.newest', first_words(t, s.column), s.newest, (v) => { s.newest = v; go(); soft(); }, 'Order ' + (i + 1) + ': ' + first_words(t, s.column)),
        button('×', () => { d.sort.splice(i, 1); go(); later(); }, { class: 'fv-x', 'aria-label': 'Take order ' + (i + 1) + ' out', k: 'q.sort.' + i + '.x' })));
    });
    order.append(button('+ Order', () => { d.sort.push({ column: cols[0] || '', newest: true }); go(); later(); }, { k: 'q.sort.add', disabled: !cols.length }));
    left.append(el('div', { class: 'fv-field top' }, el('span', { class: 'fv-lab', text: 'Order' }), order));
    left.append(fld('Limit', num('q.limit', d.limit, (v) => { d.limit = v; go(); soft(); }), 'at most this many rows (empty: all)'));
    const again = el('div', { class: 'fv-list' });
    again.append(el('span', { class: 'fv-hint', text: 'When what it takes changes, and again when' }));
    for (const p of presses) again.append(tick('q.again.' + p, label_of(p) + ' is pressed', d.again.includes(p), (v) => { d.again = v ? d.again.concat([p]) : d.again.filter((x) => x !== p); go(); soft(); }, 'Asked again when ' + label_of(p) + ' is pressed'));
    if (!presses.length) again.append(el('span', { class: 'fv-hint', text: '(the flow takes no button)' }));
    left.append(el('div', { class: 'fv-field top' }, el('span', { class: 'fv-lab', text: 'Asked' }), again));
    box.append(left);
    if (was !== null) box.append(try_box(fl, app, d));
    box.append(fault_line(d));
    return box;
  }
  // ---- a question asked by custom code (agreed screen 9, for a question) ----
  //
  // `custom: file.function` on an ask: a Crow function of custom/file.co handed what `with` names
  // (inputs, a row picked, an output of the flow or one it takes), its answer's columns said beside
  // it and the column a table showing it picks a row by (`key`). The reader runs no notebook for a
  // question, so it is written as a Crow function alone.

  // a question's form: asked by a query over a table, or by custom code; the switch keeps what both have
  function asked_form(fl, app, d, was) {
    const seg = el('div', { class: 'fv-seg', role: 'group', 'aria-label': 'Asked by' }, el('span', { class: 'fv-lab', text: 'Asked by' }));
    for (const [w, words] of [[false, 'A query over a table'], [true, 'Custom code']]) seg.append(button(words, () => {
      if (!!d.by_code === w) return;
      d.by_code = w;
      if (w) { d.custom = d.custom || ''; d.with = d.with || []; d.cols = d.cols !== undefined ? d.cols : (d.columns || []).join(', '); d.key = d.key || ''; }
      else if (!d.table) { const t0 = (F.apps[app].desc.tables || [])[0]; d.table = t0 ? t0.id : ''; }
      live(fl, app, 'question', d, was)(); later();
    }, { k: 'q.by.' + (w ? 'code' : 'query'), class: !!d.by_code === w ? 'on' : '', 'aria-pressed': !!d.by_code === w ? 'true' : 'false' }));
    const form = d.by_code ? custom_question_form(fl, app, d, was) : question_form(fl, app, d, was);
    return el('div', {}, seg, form);
  }
  // what a question asked by custom code may be handed: the flow's inputs, the rows it takes, the
  // outputs it takes, and the outputs of its other questions
  const ask_handable = (fl, id) => code_handable(fl.o, id);
  // what custom code may be handed: the inputs the flow takes (and names of the page's address), the
  // rows it takes, the outputs it takes, its own questions' outputs and its custom actions' (an action
  // its own answer), the reader whose preferences the frame keeps, and the reader's role
  function code_handable(o, self) {
    const out = [], put = (x) => { if (x && x !== self && !out.includes(x)) out.push(x); };
    for (const t of o.takes || []) put(t.element || t.address || picked_in(t) || t.output);
    for (const a of o.asks || []) put(a.id);
    for (const x of o.does || []) if (x.custom !== undefined && x.as !== 'notebook') put(x.gives);
    put('reader'); put('reader-role');
    return out;
  }
  // the frame's own handlers an action may run, as the checker knows them (design.co's frame_handlers)
  const FRAME_HANDLERS = ['shell_set_theme'];
  const FRAME_WORDS = { shell_set_theme: 'the reader\'s theme, kept as their own' };
  // (Afterwards, for custom code and the frame's handler: the questions asked again, what it empties,
  // the words once done; a function writing a table asks its own over it again unless others are ticked)
  function afterwards_part(fl, app, d, was, go, table, empties) {
    const o = fl.o, qs = page_questions(app, o.page), own = own_again(o, table);
    const label_of = (id) => element_of(app, o.page, id).label || id;
    const chosen = d.again === null || d.again === undefined ? own : d.again;
    const after = el('div', { class: 'fv-list' });
    const asked = qs.filter((q) => chosen.includes(q.id)).map((q) => ask_label(q));
    after.append(el('span', { class: 'fv-after', text: asked.length ? 'once it is done, ' + and_words(asked) + (asked.length === 1 ? ' is' : ' are') + ' asked again' : 'once it is done, no question is asked again' }));
    for (const q of qs) after.append(tick('a.again.' + q.id, ask_label(q), chosen.includes(q.id), (v) => { d.again = qs.map((x) => x.id).filter((x) => (x === q.id ? v : chosen.includes(x))); d.again_touched = true; go(); later(); }, 'Ask ' + ask_label(q) + ' again'));
    if (!qs.length) after.append(el('span', { class: 'fv-hint', text: '(no flow of this page asks a question yet)' }));
    after.append(said_at(app, fl, 'do:' + (was || d.id), ['again, which']));
    const ins = empties ? clearable(o).concat((o.gives || []).filter((g) => (o.does || []).some((x) => x.gives === g.id)).map((g) => g.id)) : [];
    if (ins.length) {
      after.append(el('span', { class: 'fv-hint', text: 'then empties' }));
      for (const i of ins) after.append(tick('a.clears.' + i, label_of(i), d.clears.includes(i), (v) => { d.clears = cleared_now(d.clears, i, v); go(); later(); }, 'Empty ' + label_of(i) + ' once it is done'));
      after.append(said_at(app, fl, 'do:' + (was || d.id), ['empties']));
    }
    after.append(done_line(app, fl, d, was, go));
    return el('div', { class: 'fv-field top' }, el('span', { class: 'fv-lab', text: 'Afterwards' }), after);
  }
  // (the words the page tells once it is done, `done:`: a notice of the page that tells them shows them)
  function done_line(app, fl, d, was, go) {
    const told = F.apps[app].flows.some((x) => x.o.page === fl.o.page && (x.o.shows || []).some((s) => (s.tells || '') === 'done'));
    const box = el('div', { class: 'fv-list' });
    // (custom code that gives an output may instead say a column of the one row it answers, `done: {
    // column }`: the words its code chooses; the columns offered are the ones its output gives)
    const coded = (d.kind || 'custom') === 'custom' && d.as !== 'notebook';
    // (an output the flow takes from another, as Skip stock gives start-session's replay: the columns
    // that flow says it gives)
    const typed_cols = coded ? String(d.columns || '').split(',').map((c) => c.trim()).filter(Boolean) : [];
    const theirs = coded && !typed_cols.length && d.gives ? ((F.apps[app].flows.map((x) => (x.o.gives || []).find((g) => g.id === d.gives && (g.columns || []).length)).find(Boolean)) || {}).columns || [] : [];
    const cols = typed_cols.length ? typed_cols : theirs.slice();
    const by_col = !!d.done && typeof d.done === 'object';
    if (coded || by_col) {
      const seg = el('div', { class: 'fv-seg', role: 'group', 'aria-label': 'What it tells once done' });
      for (const [w, words] of [['words', 'Words'], ['column', 'A column of its answer']]) seg.append(button(words, () => {
        if ((w === 'column') === by_col) return;
        d.done = w === 'column' ? { column: cols.includes('said') ? 'said' : cols[0] || '' } : '';
        go(); later();
      }, { k: 'a.done.how.' + w, class: (w === 'column') === by_col ? 'on' : '', 'aria-pressed': (w === 'column') === by_col ? 'true' : 'false' }));
      box.append(el('div', { class: 'fv-line-row' }, el('span', { class: 'fv-hint', text: 'then tells' }), seg));
    }
    if (by_col) {
      const c = d.done.column || '';
      const opts = [['', 'a column…']].concat(cols.map((x) => [x, x])).concat(c && !cols.includes(c) ? [[c, c]] : []);
      box.append(el('div', { class: 'fv-line-row' }, el('span', { class: 'fv-hint', text: 'the column' }), pick('a.done.column', opts, c, (v) => { d.done = { column: v }; go(); later(); }, { 'aria-label': 'The column of its answer the page tells once done' }), el('span', { class: 'fv-hint', text: 'of the one row it answers; nothing where it is empty' })));
    } else box.append(el('div', { class: 'fv-line-row' }, coded ? '' : el('span', { class: 'fv-hint', text: 'then tells' }), text('a.done', d.done, (v) => { d.done = v; go(); later(); }, { 'aria-label': 'Words the page tells once it is done', placeholder: 'nothing: as Saved' })));
    if (done_fault(d)) box.append(el('p', { class: 'fv-said bad', role: 'status', text: done_fault(d) }));
    else if (d.done && !told) box.append(el('p', { class: 'fv-said bad', role: 'status', text: 'no notice of the page tells it: a Notice component shown while it tells what was done' }));
    box.append(said_at(app, fl, 'do:' + (was || d.id), ['once done']));
    return box;
  }
  // (a go's page, what each input there is handed, and the server it is on)
  function go_part(fl, app, d, was, go, left, right, label_of) {
    const o = fl.o, a = S.app_of(st.model, app), pages = (a ? a.pages : []).filter((p) => p.id !== o.page);
    left.append(fld('Page', pick('a.go', [['', 'a page…']].concat(pages.map((p) => [p.id, p.meta.label + '  (' + p.meta.route + ')' + (p.meta['by-hand'] ? ', by hand' : '')])), d.page, (v) => { d.page = v; d.hands = []; d.by_hand = !!(page_of(app, v) || { meta: {} }).meta['by-hand']; go(); later(); }), 'a page of the app; a link goes to it'));
    // (the inputs there: its elements, and the names its flows take of its address; a page by hand's typed)
    const there = (((page_of(app, d.page) || {}).body || {}).elements || []).filter((e) => e && e.id && INPUT_TYPES.has(e.type)).map((e) => [e.id, e.label + ' (' + e.id + ')']);
    for (const x of F.apps[app].flows) if (x.o.page === d.page) for (const t of x.o.takes || []) if ('address' in t && !there.some((p) => p[0] === t.address)) there.push([t.address, t.address + ' (of its address)']);
    const mine = page_inputs_taken(o).concat((o.takes || []).filter((x) => picked_in(x) !== undefined).map(picked_in));
    const ones = (o.gives || []).filter((g) => g.shape === 'row');
    const hands = el('div', { class: 'fv-list' });
    d.hands.forEach((h, i) => {
      const line = el('div', { class: 'fv-line-row fv-hand' });
      const known = there.some((p) => p[0] === h.input);
      if (d.by_hand || !known && h.input && !there.length) line.append(text('a.hand.' + i + '.input', h.input, (v) => { h.input = v; go(); later(); }, { 'aria-label': 'The input ' + (i + 1) + ' of the page gone to', placeholder: 'its input' }));
      else line.append(pick('a.hand.' + i + '.input', [['', 'an input…']].concat(there).concat(known || !h.input ? [] : [[h.input, h.input]]), h.input, (v) => { h.input = v; go(); later(); }, { 'aria-label': 'The input ' + (i + 1) + ' of the page gone to' }));
      line.append(el('span', { class: 'fv-hint', text: 'gets' }));
      line.append(pick('a.hand.' + i + '.how', [['is', 'an input or row here'], ['value', 'a fixed value'], ['reads', 'a column of an output']], h.how, (v) => { h.how = v; go(); later(); }, { 'aria-label': 'How input ' + (i + 1) + ' is given' }));
      if (h.how === 'is') line.append(pick('a.hand.' + i + '.is', [['', 'one…']].concat(mine.map((x) => [x, label_of(x)])), h.is, (v) => { h.is = v; go(); later(); }, { 'aria-label': 'What input ' + (i + 1) + ' gets' }));
      else if (h.how === 'value') line.append(text('a.hand.' + i + '.value', h.value, (v) => { h.value = v; go(); later(); }, { 'aria-label': 'The value input ' + (i + 1) + ' gets' }));
      else {
        line.append(pick('a.hand.' + i + '.reads', [['', 'an output…']].concat(ones.map((g) => [g.id, g.id])), h.reads, (v) => { h.reads = v; h.column = ''; go(); later(); }, { 'aria-label': 'The output input ' + (i + 1) + ' reads' }));
        const cols = out_cols(app, h.reads).map((c) => c.id || c);
        line.append(pick('a.hand.' + i + '.column', [['', 'a column…']].concat(cols.map((c) => [c, c])).concat(h.column && !cols.includes(h.column) ? [[h.column, h.column]] : []), h.column, (v) => { h.column = v; go(); later(); }, { 'aria-label': 'The column input ' + (i + 1) + ' gets' }));
      }
      line.append(button('×', () => { d.hands.splice(i, 1); go(); later(); }, { class: 'fv-x', 'aria-label': 'Take hand ' + (i + 1) + ' out', k: 'a.hand.' + i + '.x' }));
      hands.append(line);
    });
    if (d.page) hands.append(button('+ Hand an input', () => { const free = there.find((p) => !d.hands.some((h) => h.input === p[0])); d.hands.push({ input: free ? free[0] : '', how: 'is', is: mine[0] || '', value: '', reads: '', column: '' }); go(); later(); }, { k: 'a.hand.add' }));
    if (d.page && !there.length && !d.by_hand) hands.append(el('span', { class: 'fv-hint', text: 'that page has no input to hand anything' }));
    hands.append(said_at(app, fl, 'do:' + (was || d.id), ['hands']));
    if (d.page) right.append(el('div', { class: 'fv-field top' }, el('span', { class: 'fv-lab', text: 'Hands it' }), hands));
    // (a page on another server: the address a column of a one-row output gives)
    const at = el('div', { class: 'fv-line-row' },
      pick('a.at.reads', [['', 'this server']].concat(ones.map((g) => [g.id, 'the address ' + g.id + ' gives'])), d.at_reads, (v) => { d.at_reads = v; d.at_column = ''; go(); later(); }, { 'aria-label': 'The server it goes to' }));
    if (d.at_reads) { const cols = out_cols(app, d.at_reads).map((c) => c.id || c); at.append(pick('a.at.column', [['', 'a column…']].concat(cols.map((c) => [c, c])), d.at_column, (v) => { d.at_column = v; go(); later(); }, { 'aria-label': 'The column that says the address' })); }
    right.append(el('div', { class: 'fv-field top' }, el('span', { class: 'fv-lab', text: 'On' }), at, said_at(app, fl, 'do:' + (was || d.id), ['another server', ' at:'])));
  }
  function custom_question_form(fl, app, d, was) {
    const go = live(fl, app, 'question', d, was), box = el('div', { class: 'fv-cols fv-act' });
    const o = fl.o, presses = (o.takes || []).filter((x) => 'press' in x).map((x) => x.press);
    const label_of = (id) => element_of(app, o.page, id).label || id;
    const left = el('div', { class: 'fv-col' }), right = el('div', { class: 'fv-col' });
    const gives_taken = (x) => (o.gives || []).some((g) => g.id === x) || used_id(app, x);
    const clash = el('span', { class: 'fv-clash', role: 'status', 'aria-live': 'polite', text: id_fault(app, d.id, was, gives_taken) });
    const gives = fld('Gives', text('q.id', d.id, (v) => { d.id = v; go(); soft(); }, { oninput: (ev) => { clash.textContent = id_fault(app, ev.target.value.trim(), was, gives_taken); } }), 'the output\'s name');
    gives.insertBefore(clash, gives.children[2] || null);
    left.append(gives);
    left.append(fld('Label', text('q.label', d.label, (v) => { d.label = v; go(); soft(); }), 'its card\'s words (empty: Ask for ' + (d.id || 'its output') + ')'));
    const how = el('div', { class: 'fv-seg', role: 'group', 'aria-label': 'Written as' }, el('span', { class: 'fv-lab', text: 'Written as' }),
      button('A Crow function', null, { k: 'q.as.function', class: 'on', 'aria-pressed': 'true' }),
      button('A notebook', null, { k: 'q.as.notebook', disabled: true, 'aria-pressed': 'false', title: 'A question is asked by a Crow function: a notebook keeps its answer as a table, which a query then asks' }));
    left.append(how);
    left.append(fld('Custom code', text('q.custom', d.custom, (v) => { d.custom = v; go(); later(); }, { placeholder: 'file.function' }), 'a Crow function of custom/file.co, as telemetry.performance'));
    left.append(el('div', { class: 'fv-field top' }, el('span', { class: 'fv-lab', text: 'Handed' }), ordered('q.with', ask_handable(fl, was || d.id), d.with, (n) => { d.with = n; go(); later(); })));
    left.append(said_at(app, fl, 'ask:' + (was || d.id), ['is handed']));
    left.append(el('div', { class: 'fv-field' }, el('span', { class: 'fv-lab', text: 'Columns' }), tick('q.own', 'its own: each reading has columns of its own, shown as they come', !!d.own_cols, (v) => { d.own_cols = v; if (v) d.key = ''; go(); later(); }, 'Its answer has columns of its own')));
    if (!d.own_cols) left.append(fld('Its columns', text('q.cols', d.cols, (v) => { d.cols = v; go(); later(); }), 'with commas: the columns its answer has'));
    // (and columns the data has after those: a metric or a param a column, as many as the runs have)
    if (!d.own_cols) left.append(el('div', { class: 'fv-field' }, el('span', { class: 'fv-lab', text: 'And more' }), tick('q.more', 'columns of its own after these, each shown under its own name', !!d.more, (v) => { d.more = v; go(); soft(); }, 'Its answer has columns of its own after those it says')));
    left.append(said_at(app, fl, 'ask:' + (was || d.id), ['columns of its answer', 'its key', 'own columns', 'says more']));
    const cols = String(d.cols || '').split(',').map((c) => c.trim()).filter(Boolean);
    if (!d.own_cols) left.append(fld('Key', pick('q.key', [['', 'no key']].concat(cols.map((c) => [c, c])), d.key, (v) => { d.key = v; go(); soft(); }), 'the column a table showing it picks a row by'));
    const again = el('div', { class: 'fv-list' });
    again.append(el('span', { class: 'fv-hint', text: 'When what it is handed changes, and again when' }));
    again.append(tick('q.fresh', 'the page refreshes (its reading changes outside the page)', !!d.fresh, (v) => { d.fresh = v; go(); soft(); }, 'Asked again at each refresh'));
    for (const p of presses) again.append(tick('q.again.' + p, label_of(p) + ' is pressed', d.again.includes(p), (v) => { d.again = v ? d.again.concat([p]) : d.again.filter((x) => x !== p); go(); soft(); }, 'Asked again when ' + label_of(p) + ' is pressed'));
    if (!presses.length) again.append(el('span', { class: 'fv-hint', text: '(the flow takes no button)' }));
    left.append(el('div', { class: 'fv-field top' }, el('span', { class: 'fv-lab', text: 'Asked' }), again));
    box.append(left);
    const g = (o.gives || []).find((x) => x.id === (was || d.id)) || { shape: 'rows' };
    right.append(code_part(fl, app, { as: 'function', custom: d.custom, with: d.with, gives: d.id, shape: g.shape || 'rows', columns: d.cols, asked: true }, was, []));
    box.append(right);
    box.append(fault_line(d));
    return box;
  }
  // a question asked by custom code, made true in the flow
  function commit_custom_question(fl, app, d, was) {
    const o = fl.o, ok_id = (x) => /^[A-Za-z][A-Za-z0-9_-]*$/.test(x || '');
    if (!ok_id(d.id)) return 'the output it gives needs a name: a letter, then letters, digits, - or _';
    if (d.id !== was && (o.gives || []).some((g) => g.id === d.id)) return 'the flow gives ' + d.id + ' already';
    if (!/^[A-Za-z_][A-Za-z0-9_]*\.[A-Za-z_][A-Za-z0-9_]*$/.test(d.custom || '')) return 'custom code is written file.function, as telemetry.performance';
    const cols = String(d.cols || '').split(',').map((c) => c.trim()).filter(Boolean);
    if (!d.own_cols && !cols.length) return 'say the columns its answer has (or that they are its own)';
    if (!d.own_cols && cols.some((c) => !/^[A-Za-z_][A-Za-z0-9_]*$/.test(c))) return 'a column is named by letters, digits and _';
    if (d.own_cols && d.key) return 'an answer of its own columns has no key (its rows are shown, not picked)';
    if (d.key && !cols.includes(d.key)) return 'its key ' + d.key + ' is not among its columns';
    if (d.with.includes(d.id)) return 'it is handed ' + d.id + ', itself';
    const handable = ask_handable(fl, was || d.id);
    const stray = d.with.find((w) => !handable.includes(w));
    if (stray) return 'it is handed ' + stray + ', which the flow does not take';
    const a = { id: d.id };
    if (d.label) a.label = d.label;
    a.custom = d.custom; a.with = d.with.slice(); a.columns = d.own_cols ? 'its-own' : cols;
    if (d.more && !d.own_cols) a.more = true;
    if (d.key) a.key = [d.key];
    if (d.fresh) a.fresh = true;
    if (d.again.length) a.again = d.again.map((p) => ({ press: p }));
    const asks = o.asks || (o.asks = []);
    if (was === null) { asks.push(a); (o.gives || (o.gives = [])).push({ id: d.id, shape: 'rows', reach: 'flow' }); F.sel = 'ask:' + d.id; }
    else {
      const i = asks.findIndex((x) => x.id === was);
      if (i >= 0) asks[i] = carried(asks[i], a, OWN_CASK, OWN_ASKS);
      if (d.id !== was) { a.id = was; rename(app, 'output', was, d.id, fl.o.id); a.id = d.id; }
    }
    mark(app, fl.file);
    return '';
  }
  // Try for a question asked by custom code: its function called with the samples' inputs, each output
  // it is handed asked of the app's data (the design package's try.co, as for a query)
  async function ask_try(fl, app, question, key) {
    F.busy = 'call'; draw();
    try {
      await save();
      const got = await (await helper('/flow/try', { at: F.apps[app].at, flow: fl.o.id, question, inputs: F.apps[app].inputs })).json();
      if (!got.refused) { got.total = got.count; got.names = got.names || Object.keys(got.columns || {}); got.count = got.names.length ? ((got.columns || {})[got.names[0]] || []).length : 0; }
      F.tried[key] = got;
    } catch (e) { F.tried[key] = { refused: e.message }; }
    F.busy = ''; draw();
  }

  // (an order's tick, worded by its column's kind; the file keeps newest-first whatever the kind)
  function first_words(t, column) {
    const c = t && t.columns.find((x) => x.id === column), kind = c ? c.kind : '';
    if (['whole', 'number', 'money', 'int', 'float', 'decimal'].includes(kind)) return 'largest first';
    if (['date', 'time', 'datetime', 'timestamp', 'moment', 'day'].includes(kind)) return 'newest first';
    if (kind === 'text') return 'Z to A';
    return 'last first';
  }

  // Try: the question asked of the sample rows, with the inputs its conditions name
  function try_box(fl, app, d) {
    const A = F.apps[app], key = app + '::' + fl.o.id + '::' + d.id, got = F.tried[key];
    const ins = [...new Set(d.where.map((w) => w.is).filter(Boolean))];
    const vals = F.tryvals || (F.tryvals = {});
    const box = el('div', { class: 'fv-col fv-try' });
    for (const i of ins) {
      if (!(key + i in vals)) vals[key + i] = A.inputs[i] === undefined ? '' : String(A.inputs[i]);
      const tf = text('try.' + i, vals[key + i], (v) => { vals[key + i] = v; });
      if (secret(app, fl.o.page, i)) tf.type = 'password';
      box.append(fld(element_of(app, fl.o.page, i).label || i, tf, 'the input ' + i));
    }
    const row = el('div', { class: 'fv-line-row' }, button(F.busy === 'try' ? 'Trying…' : 'Try', () => try_it(fl, app, d, ins, vals, key), { k: 'try', class: 'fv-go', disabled: !!F.busy, title: 'Save, then ask the question of the sample rows' }));
    if (got && !got.refused) row.append(el('span', { class: 'fv-hint', text: got.count + ' row' + (got.count === 1 ? '' : 's') + ' in ' + (Math.round(got.ms * 10) / 10) + ' ms' + (ins.length ? ', with ' + ins.map((i) => (element_of(app, fl.o.page, i).label || i) + (got.given[i] ? ' ' + got.given[i] : ' left empty')).join(', ') : '') }));
    box.append(row);
    if (got && got.refused) box.append(el('p', { class: 'fv-said bad', text: 'Refused: ' + got.refused }));
    else if (got) box.append(rows_table(got, got.order));
    return box;
  }
  function rows_table(got, order, shown) {
    const cols = (order && order.length ? order : Object.keys(got.columns || {})).filter((c) => c in (got.columns || {}));
    const n = got.count || (cols.length ? got.columns[cols[0]].length : 0);
    const t = el('table', { class: 'fv-rows' });
    const hr = el('tr');
    for (const c of cols) hr.append(el('th', { text: shown && shown[c] ? shown[c].label : c }));
    t.append(el('thead', {}, hr));
    const tb = el('tbody');
    for (let i = 0; i < n; i++) {
      const r = el('tr');
      for (const c of cols) {
        let v = got.columns[c][i];
        const s = shown && shown[c], td = el('td');
        if (s && s.format === 'money' && v !== '' && v !== null && !isNaN(Number(v))) v = (Number(v) < 0 ? '-$' : '$') + Math.abs(Number(v)).toFixed(2);
        if (s && s.tone === 'by-sign' && Number(got.columns[c][i]) < 0) td.className = 'neg';
        if (s && s.tone === 'by-sign' && Number(got.columns[c][i]) > 0) td.className = 'pos';
        if (typeof got.columns[c][i] === 'number') td.classList.add('n');
        td.textContent = v === null || v === undefined ? '' : String(v);
        r.append(td);
      }
      tb.append(r);
    }
    t.append(tb);
    return el('div', { class: 'fv-scroll' }, t);
  }
  async function try_it(fl, app, d, ins, vals, key) {
    F.busy = 'try'; draw();
    try {
      await save();
      const given = {};
      for (const i of ins) given[i] = vals[key + i] || '';
      const got = await (await helper('/flow/try', { at: F.apps[app].at, flow: fl.o.id, question: d.id, inputs: given })).json();
      got.given = given; got.order = d.columns.slice();
      F.tried[key] = got;
    } catch (e) { F.tried[key] = { refused: e.message, given: {} }; }
    F.busy = ''; draw();
  }

  // ---- two outputs combined (agreed screen 16) ----
  //
  // A question that combines two outputs the flow has or takes (`combine:` where a query says
  // `query:`): joined on a column (the rows in both, or every row of the first), put one after the
  // other, or added up by a column; and columns worked out from the others by a formula. Its card is
  // `mix:ID`; each output it combines runs into it, and it into its output. The columns are worked
  // out as the reader works them out (design.co's output_source and mix_columns).

  const MIX_HOW = [['join', 'Join rows'], ['stack', 'Put one after the other'], ['add-up', 'Add up by a column']];
  const NUMBER_KINDS = new Set(['whole', 'number', 'money']);
  const mix_label = (m) => (m.how === 'join' ? 'Join on ' + (m.on || '') : m.how === 'stack' ? 'Put one after the other' : m.how === 'add-up' ? 'Add up by ' + (m.by || '') : 'Combine two outputs');
  // (the side a column both sides have is kept from: '' where none is said)
  const kept_from = (m, column) => ((m['same-name'] || []).find((x) => x.column === column) || {}).from || '';

  // the columns of an output, each with its kind ('' where none is known)
  function out_cols(app, id, depth) {
    const n = depth || 0;
    if (n > 8) return [];
    const q = ask_giving(app, id);
    if (q.id && is_over(q)) return over_cols(app, q.query, n);
    if (q.id && q.combine) {
      const sides = q.combine.of || [];
      return sides.length === 2 ? mix_cols(q.combine, out_cols(app, sides[0], n + 1), out_cols(app, sides[1], n + 1)) : [];
    }
    if (q.id && q.custom !== undefined) return (Array.isArray(q.columns) ? q.columns : []).map((c) => ({ id: c, kind: '' }));
    if (q.id) {
      const qy = q.query || {}, t = table_of(app, qy.table), all = t ? t.columns.map((c) => ({ id: c.id, kind: c.kind })) : [];
      return (qy.columns || []).length ? qy.columns.map((c) => ({ id: c, kind: (all.find((x) => x.id === c) || {}).kind || '' })) : all;
    }
    return (give_named(app, id).columns || []).map((c) => ({ id: c, kind: '' }));
  }
  // the columns two outputs combined give, in order (a join's: the first's, then the second's
  // not joined on, a column both have kept from the side said; added up: the column added up by and
  // every number column; one after the other: the first's), then each worked out, a number
  function mix_cols(m, ca, cb) {
    const second = (m.of || [])[1] || '', ia = ca.map((c) => c.id), ib = cb.map((c) => c.id);
    let cols = [];
    if (m.how === 'join') {
      cols = ca.filter((c) => !(c.id !== m.on && ib.includes(c.id) && kept_from(m, c.id) === second));
      for (const c of cb) if (c.id !== m.on && (!ia.includes(c.id) || kept_from(m, c.id) === second)) cols.push(c);
    } else if (m.how === 'add-up') {
      const by = ca.find((c) => c.id === m.by);
      if (by) cols.push(by);
      for (const c of ca) if (c.id !== m.by && NUMBER_KINDS.has(c.kind)) cols.push(c);
    } else cols = ca.slice();
    for (const w of m.columns || []) cols.push({ id: w.column, kind: 'number' });
    return cols;
  }

  // a formula's pieces, and why it is none of the grammar ('' where it is one), as the reader says it
  function formula_pieces(t) {
    const out = [], s = String(t || '');
    let i = 0;
    while (i < s.length) {
      const ch = s[i];
      if (ch === ' ') { i++; continue; }
      if ('+-*/()'.includes(ch)) { out.push(ch); i++; continue; }
      if (/[A-Za-z0-9_.]/.test(ch)) { let k = i + 1; while (k < s.length && /[A-Za-z0-9_.]/.test(s[k])) k++; out.push(s.slice(i, k)); i = k; continue; }
      out.push(ch); i++;
    }
    return out;
  }
  const name_piece = (p) => /^[A-Za-z_][A-Za-z0-9_]*$/.test(p);
  const number_piece = (p) => /^[0-9][0-9.]*$/.test(p) && !isNaN(Number(p));
  function formula_fault(t) {
    const ps = formula_pieces(t);
    if (!ps.length) return 'it is empty';
    let want = true, depth = 0, named = false;
    for (const p of ps) {
      if (want) {
        if (name_piece(p)) { want = false; named = true; } else if (number_piece(p)) want = false;
        else if (p === '(') depth++;
        else return p + ' stands where a column or a number is wanted';
      } else if (['+', '-', '*', '/'].includes(p)) want = true;
      else if (p === ')') { depth--; if (depth < 0) return 'a bracket is closed that was never opened'; }
      else return p + ' stands where + - * / or a closing bracket is wanted';
    }
    if (want) return 'it ends where a column or a number is wanted';
    if (depth > 0) return 'a bracket is not closed';
    return named ? '' : 'it names no column';
  }
  const formula_names = (t) => [...new Set(formula_pieces(t).filter(name_piece))];

  // the outputs a combine may take: the flow's own (but its own output), and those it takes
  function mix_offers(app, fl, own) {
    const o = fl.o, found = [];
    for (const g of o.gives || []) if (g.id !== own) found.push({ id: g.id, shape: g.shape, words: shape_words(g.shape) + ', of this flow' });
    for (const t of o.takes || []) {
      if (!('output' in t)) continue;
      const x = F.apps[app].flows.find((y) => y.o.id === t.flow), g = x && (x.o.gives || []).find((y) => y.id === t.output);
      found.push({ id: t.output, shape: g ? g.shape : 'rows', words: (g ? shape_words(g.shape) : 'rows') + ', from ' + (x ? human(x.o.id) + ' on ' + page_words(app, x.o.page, '') : t.flow), far: !!x && x.o.page !== o.page });
    }
    return found;
  }

  // what the checker will say of a combine, said as it is made (the reader's own words)
  function mix_faults(app, fl, d) {
    const what = 'flow ' + fl.o.id + ', question ' + (d.id || '…'), out = [];
    const [a, b] = d.of;
    if (!a || !b) return [what + ' combines two outputs: choose both'];
    const ca = out_cols(app, a), cb = out_cols(app, b), m = combine_of(d), ia = ca.map((c) => c.id), ib = cb.map((c) => c.id);
    if (d.how === 'join') {
      if (!d.on) out.push(what + ' joins ' + a + ' and ' + b + ' on no column (on: COLUMN)');
      else {
        if (ca.length && !ia.includes(d.on)) out.push(what + ' joins on ' + d.on + ', which ' + a + ' lacks');
        if (cb.length && !ib.includes(d.on)) out.push(what + ' joins on ' + d.on + ', which ' + b + ' lacks');
        const ka = (ca.find((c) => c.id === d.on) || {}).kind, kb = (cb.find((c) => c.id === d.on) || {}).kind;
        if (ka && kb && ka !== kb) out.push(what + ' joins on ' + d.on + ', ' + ka + ' in ' + a + ' and ' + kb + ' in ' + b + ': kinds that do not add up');
      }
      for (const c of ca) if (c.id !== d.on && ib.includes(c.id) && !kept_from(m, c.id)) out.push(what + ': both ' + a + ' and ' + b + ' have the column ' + c.id + ': say which to keep (same-name: [{ column: ' + c.id + ', from: ' + b + ' }])');
    } else if (ca.length && cb.length) {
      for (const c of ca) {
        const o2 = cb.find((x) => x.id === c.id);
        if (!o2) out.push(what + ' puts ' + a + ' and ' + b + ' one after the other: ' + b + ' lacks ' + c.id + ', which ' + a + ' has');
        else if (c.kind && o2.kind && c.kind !== o2.kind) out.push(what + ': the column ' + c.id + ' is ' + c.kind + ' in ' + a + ' and ' + o2.kind + ' in ' + b + ': kinds that do not add up');
      }
      for (const c of cb) if (!ia.includes(c.id)) out.push(what + ' puts ' + a + ' and ' + b + ' one after the other: ' + a + ' lacks ' + c.id + ', which ' + b + ' has');
    }
    if (d.how === 'add-up') {
      if (!d.by) out.push(what + ' adds up by no column (by: COLUMN)');
      else if (ca.length && !ia.includes(d.by)) out.push(what + ' adds up by ' + d.by + ', which ' + a + ' lacks');
      if (ca.length && !ca.some((c) => c.id !== d.by && NUMBER_KINDS.has(c.kind))) out.push(what + ' adds up by ' + d.by + ', and ' + a + ' has no column of numbers to add up');
    }
    const there = mix_cols(Object.assign({}, m, { columns: [] }), ca, cb);
    for (const w of d.columns) {
      if (!name_piece(w.column || '')) { out.push(what + ' works out a column ' + (w.column || '') + ': a column is named by a letter, then letters, digits or _'); continue; }
      if (there.some((c) => c.id === w.column)) out.push(what + ' works out ' + w.column + ', a column it has already');
      const why = formula_fault(w.formula);
      if (why) out.push(what + ' works out ' + w.column + ' as ' + (w.formula || '') + ', which is no formula of the designer\'s (' + why + '): column names and numbers, joined by + - * / and brackets');
      else for (const nm of formula_names(w.formula)) {
        const c = there.find((x) => x.id === nm);
        if (!c && (ca.length || cb.length)) out.push(what + ' works out ' + w.column + ' from ' + nm + (ia.includes(nm) || ib.includes(nm) ? ', which the combined rows leave out' : ', which neither ' + a + ' nor ' + b + ' has'));
        else if (c && c.kind && !NUMBER_KINDS.has(c.kind)) out.push(what + ' works out ' + w.column + ' from ' + nm + ', which is ' + c.kind + ': a column worked out adds up numbers');
      }
      there.push({ id: w.column, kind: 'number' });
    }
    return out;
  }

  // a combine's file form, from its draft: of, how, on (a join) or by (added up), keep (a join),
  // the columns worked out, which of two columns of one name is kept
  function combine_of(d) {
    const m = { of: d.of.slice(), how: d.how };
    if (d.how === 'join' && d.on) m.on = d.on;
    if (d.how === 'add-up' && d.by) m.by = d.by;
    if (d.how === 'join') m.keep = d.keep || 'both';
    const cols = d.columns.filter((w) => w.column || w.formula).map((w) => ({ column: w.column, formula: w.formula }));
    if (cols.length) m.columns = cols;
    const same = d.same.filter((x) => x.column && x.from);
    if (same.length) m['same-name'] = same.map((x) => ({ column: x.column, from: x.from }));
    return m;
  }

  function combine_draft(fl, id) {
    const a = (fl.o.asks || []).find((x) => x.id === id) || {}, m = a.combine || {};
    return { id, label: a.label || '', of: (m.of || []).slice(0, 2).concat(['', '']).slice(0, 2), how: m.how || 'join', on: m.on || '', by: m.by || '', keep: m.keep || 'both', columns: (m.columns || []).map((w) => ({ column: w.column || '', formula: w.formula === undefined ? '' : String(w.formula) })), same: (m['same-name'] || []).map((x) => ({ column: x.column, from: x.from })) };
  }

  function combine_blank(fl, app) {
    const offers = mix_offers(app, fl, ''), rows = offers.filter((x) => x.shape !== 'value');
    return { id: '', label: '', of: [(rows[0] || {}).id || '', (rows[1] || {}).id || ''], how: 'join', on: '', by: '', keep: 'both', columns: [], same: [] };
  }

  // a combine put in the flow (was: the id it had, null for a new one): the ask, and the output it gives
  function commit_combine(fl, app, d, was) {
    const o = fl.o;
    if (!/^[A-Za-z][A-Za-z0-9_-]*$/.test(d.id || '')) return 'the output it gives needs a name: a letter, then letters, digits, - or _';
    if (d.id !== was && (o.gives || []).some((g) => g.id === d.id)) return 'the flow gives ' + d.id + ' already';
    if (!d.of[0] || !d.of[1]) return 'choose the two outputs it combines';
    if (d.of[0] === d.of[1]) return 'it combines two outputs: choose another for the second';
    if (d.of.includes(d.id)) return 'it combines ' + d.id + ', itself: its output needs a name of its own';
    const a = { id: d.id };
    if (d.label) a.label = d.label;
    a.combine = combine_of(d);
    const asks = o.asks || (o.asks = []);
    if (was === null) { asks.push(a); (o.gives || (o.gives = [])).push({ id: d.id, shape: 'rows', reach: 'flow' }); F.sel = 'mix:' + d.id; }
    else {
      const i = asks.findIndex((x) => x.id === was);
      if (i >= 0) asks[i] = carried(asks[i], a, OWN_MIX);
      if (d.id !== was) { a.id = was; rename(app, 'output', was, d.id, fl.o.id); a.id = d.id; }
    }
    mark(app, fl.file);
    return '';
  }

  // the panel: what it combines, how, on and keep, the columns worked out; beside it the graph of it,
  // the rows it gives with the samples' values (Try), and what the checker says
  function combine_form(fl, app, d, was) {
    // (a new one: two outputs combined, or a question over one output)
    if (was === null) {
      const seg = el('div', { class: 'fv-seg', role: 'group', 'aria-label': 'What it is' }, el('span', { class: 'fv-lab', text: 'It is' }));
      for (const [w, words] of [[false, 'Two outputs combined'], [true, 'A question over one output']]) seg.append(button(words, () => { if (!!d.over === w) return; F.draft = w ? over_blank(fl, app) : combine_blank(fl, app); later(); }, { k: 'mix.kind.' + (w ? 'over' : 'two'), class: !!d.over === w ? 'on' : '', 'aria-pressed': !!d.over === w ? 'true' : 'false' }));
      const inner = d.over ? over_form(fl, app, d, was) : combine_form_two(fl, app, d, was);
      return el('div', {}, seg, inner);
    }
    return d.over ? over_form(fl, app, d, was) : combine_form_two(fl, app, d, was);
  }
  function combine_form_two(fl, app, d, was) {
    const go = live(fl, app, 'combine', d, was), box = el('div', { class: 'fv-cols fv-mix' });
    d.touch = go;
    const offers = mix_offers(app, fl, was === null ? '' : was), offer = (id) => offers.find((x) => x.id === id);
    const left = el('div', { class: 'fv-col' });
    left.append(el('p', { class: 'fv-hint', k: 'mix.where', text: 'In the flow ' + human(fl.o.id) + (d.id ? ', its output ' + d.id : '') + '.' }));
    left.append(...label_and_id(app, d, was, ['mix.label', 'mix.id'], { changed: go, kind: 'output', id_words: 'Gives', label_words: 'Label', hint: 'the output\'s name: rows, to its flow', taken: (x) => (fl.o.gives || []).some((g) => g.id === x) }));
    // (it combines: two outputs, each said with where it is from)
    const list = el('div', { class: 'fv-list', role: 'group', 'aria-label': 'It combines' });
    list.append(el('span', { class: 'fv-lab', text: 'It combines' }));
    ['First', 'Second'].forEach((w, i) => {
      const opts = [['', 'an output…']].concat(offers.map((x) => [x.id, x.id]));
      const o2 = offer(d.of[i]);
      list.append(el('div', { class: 'fv-line-row fv-mix-side' }, el('span', { class: 'fv-hint', text: w }),
        pick('mix.of.' + i, opts, d.of[i], (v) => { d.of[i] = v; d.on = ''; d.by = ''; d.same = []; go(); later(); }, { 'aria-label': w + ' output it combines' }),
        el('span', { class: 'fv-hint', text: o2 ? o2.words : '' })));
    });
    left.append(list);
    // (how: three choices, as the screen draws them)
    const how = el('div', { class: 'fv-seg', role: 'group', 'aria-label': 'How' }, el('span', { class: 'fv-lab', text: 'How' }));
    for (const [k, w] of MIX_HOW) how.append(button(w, () => { d.how = k; go(); later(); }, { k: 'mix.how.' + k, class: d.how === k ? 'on' : '', 'aria-pressed': d.how === k ? 'true' : 'false' }));
    left.append(how);
    const ca = out_cols(app, d.of[0]), cb = out_cols(app, d.of[1]), ib = cb.map((c) => c.id);
    if (d.how === 'join') {
      const both = ca.filter((c) => ib.includes(c.id)).map((c) => c.id);
      const on = fld('On', pick('mix.on', [['', 'a column…']].concat(both.map((c) => [c, c])), d.on, (v) => { d.on = v; go(); later(); }), 'a column both have');
      const keep = fld('Keep', pick('mix.keep', [['both', 'rows in both'], ['first', 'every row of ' + (d.of[0] || 'the first')]], d.keep, (v) => { d.keep = v; go(); soft(); }));
      left.append(el('div', { class: 'fv-line-row fv-mix-on' }, on, keep));
      // (a column both have, not joined on: which side it is kept from, asked)
      for (const c of both.filter((x) => x !== d.on)) {
        const s = d.same.find((x) => x.column === c);
        left.append(fld('Both have ' + c, pick('mix.same.' + c, [['', 'keep which?'], [d.of[0], 'from ' + d.of[0]], [d.of[1], 'from ' + d.of[1]]], s ? s.from : '', (v) => { d.same = d.same.filter((x) => x.column !== c); if (v) d.same.push({ column: c, from: v }); go(); soft(); }), 'two columns of one name: one is kept'));
      }
    } else if (d.how === 'add-up') {
      left.append(fld('By', pick('mix.by', [['', 'a column…']].concat(ca.map((c) => [c.id, c.id])), d.by, (v) => { d.by = v; go(); later(); }), 'one row for each of its values, every number column added up'));
    }
    // (the columns worked out from the others: a name and a formula each)
    const made = el('div', { class: 'fv-list fv-mix-made' });
    made.append(el('span', { class: 'fv-lab wide', text: 'A column worked out from the others' }));
    d.columns.forEach((w, i) => {
      made.append(el('div', { class: 'fv-line-row' },
        text('mix.col.' + i + '.name', w.column, (v) => { w.column = v; go(); soft(); }, { 'aria-label': 'Name of worked-out column ' + (i + 1), placeholder: 'name' }),
        el('span', { class: 'fv-hint', text: '=' }),
        text('mix.col.' + i + '.formula', w.formula, (v) => { w.formula = v; go(); soft(); }, { 'aria-label': 'Formula of worked-out column ' + (i + 1), placeholder: 'quantity * price', class: 'fv-formula' }),
        button('×', () => { d.columns.splice(i, 1); go(); later(); }, { class: 'fv-x', 'aria-label': 'Take worked-out column ' + (i + 1) + ' out', k: 'mix.col.' + i + '.x' })));
    });
    made.append(button('Add a column', () => { d.columns.push({ column: '', formula: '' }); later(); }, { k: 'mix.col.add' }));
    made.append(el('span', { class: 'fv-hint', text: 'column names and numbers, joined by + - * / and brackets' }));
    left.append(made);
    box.append(left);
    // (beside it: in the graph, with the samples' values, what the checker says)
    const right = el('div', { class: 'fv-col' });
    const chain = el('div', { class: 'fv-mix-chain', k: 'mix.graph', 'aria-label': 'In the graph' });
    const ins = el('div', { class: 'fv-mix-ins' });
    for (const s of d.of) { if (!s) continue; const o2 = offer(s); ins.append(el('span', { class: 'fv-mix-card' + (o2 && o2.far ? ' away' : ''), text: s + (o2 && o2.far ? ', ' + o2.words.replace(/^rows, /, '') : '') })); }
    const out_card = el('span', { class: 'fv-mix-card', text: d.id || 'its output' });
    const shown_by = (fl.o.shows || []).filter((s) => s.reads === d.id).map((s) => element_of(app, fl.o.page, s.element).label || s.element);
    chain.append(ins, el('span', { class: 'fv-mix-arrow', text: '→' }), el('span', { class: 'fv-mix-card on', text: mix_label(d) }), el('span', { class: 'fv-mix-arrow', text: '→' }), out_card);
    if (shown_by.length) chain.append(el('span', { class: 'fv-mix-arrow', text: '→' }), el('span', { class: 'fv-mix-card', text: shown_by.join(', ') }));
    right.append(el('strong', { text: 'In the graph' }), chain);
    if (was !== null) right.append(mix_try_box(fl, app, d));
    // (what the checker says, said again as a value is typed: the panel is kept while it is)
    const checker = el('div', { class: 'fv-mix-check', k: 'mix.checker', role: 'status' });
    const say = () => {
      const read = ((F.apps[app].desc || {}).pages || []).flatMap((p) => p.faults || []).concat((F.apps[app].desc || {}).faults || []);
      const words = [...new Set(mix_faults(app, fl, d).concat(read.filter((x) => d.id && (x.includes('question ' + d.id + ' ') || x.includes('question ' + d.id + ':') || x.includes(' ' + d.id + ' combined')))))];
      checker.replaceChildren(el('strong', { text: 'What the checker says' }));
      if (words.length) for (const w of words) checker.append(el('p', { class: 'fv-said bad', text: w }));
      else checker.append(el('p', { class: 'fv-hint', text: 'Nothing wrong.' }));
      checker.append(el('p', { class: 'fv-hint', text: 'When either output changes, ' + (d.id || 'its output') + ' is worked out again.' }));
      out_card.textContent = d.id || 'its output';
    };
    d.patch = say;
    right.append(checker);
    say();
    box.append(right);
    box.append(fault_line(d));
    return box;
  }

  // ---- a question over an earlier output, beside the combine ----
  //
  // `query: { output: X, ... }` where a query says `table:`: the rows of an output the flow gives or
  // takes, kept where a column is an input's value, all kept, counted or a column added up (a row
  // for each value of `by` where it says one), ordered and cut. The reader reads it as a combine of
  // the one output whose how is `over`: its card is `mix:ID`, the output run into it.

  const OVER_ROWS = [['all', 'Keep its rows'], ['count', 'Count them'], ['sum', 'Add up columns']];
  const is_over = (a) => !!(a && a.query && a.query.output !== undefined);
  // (its card's words, as the reader says them: "Count by day", "Sum by day", "Rows of all-things")
  function over_label(q) {
    const k = q.rows || 'all', by = q.by || '';
    if (k === 'count') return by ? 'Count by ' + by : 'Count';
    if (k === 'sum') return by ? 'Sum by ' + by : 'Sum';
    return 'Rows of ' + (q.output || '');
  }
  // the columns it gives: the column counted or added up by and the count or the columns added up, or those kept
  function over_cols(app, q, depth) {
    const side = out_cols(app, q.output, (depth || 0) + 1), kind = (c) => (side.find((x) => x.id === c) || {}).kind || '';
    const by = q.by && (q.rows === 'count' || q.rows === 'sum') ? [{ id: q.by, kind: kind(q.by) }] : [];
    if (q.rows === 'count') return by.concat([{ id: 'count', kind: 'whole' }]);
    const cols = (q.columns || []).map((c) => ({ id: c, kind: kind(c) }));
    if (q.rows === 'sum') return by.concat(cols);
    return cols.length ? cols : side;
  }
  // its file form, from its panel's draft, in the order the files write it
  function over_of(d) {
    const q = { output: d.of };
    if (d.rows !== 'all' || d.said_all) q.rows = d.rows;
    if (d.by && d.rows !== 'all') q.by = d.by;
    if (d.columns.length && d.rows !== 'count') q.columns = d.columns.slice();
    if (d.where.length) q.where = d.where.map((w) => (w.unless ? { column: w.column, is: w.is, 'unless-empty': true } : { column: w.column, is: w.is }));
    if (d.sort.length) q.sort = d.sort.map((s) => (s.newest ? { column: s.column, 'newest-first': true } : { column: s.column }));
    if (String(d.limit || '').trim()) q.limit = typed(String(d.limit).trim(), 'number');
    return q;
  }
  function over_draft(fl, id) {
    const a = (fl.o.asks || []).find((x) => x.id === id) || { query: {} }, q = a.query || {};
    return { over: true, id, label: a.label || '', of: q.output || '', rows: q.rows || 'all', said_all: q.rows === 'all', by: q.by || '', columns: (q.columns || []).slice(), where: (q.where || []).map((w) => ({ column: w.column, is: w.is, unless: !!w['unless-empty'] })), sort: (q.sort || []).map((s) => ({ column: s.column, newest: !!s['newest-first'] })), limit: q.limit === undefined ? '' : String(q.limit) };
  }
  function over_blank(fl, app) {
    const rows = mix_offers(app, fl, '').filter((x) => x.shape !== 'value');
    return { over: true, id: '', label: '', of: (rows[0] || {}).id || '', rows: 'all', said_all: false, by: '', columns: [], where: [], sort: [], limit: '' };
  }
  // what the checker will say of it, said as it is made (the reader's own words)
  function over_faults(app, fl, d) {
    const what = 'flow ' + fl.o.id + ', question ' + (d.id || '…'), out = [], offers = mix_offers(app, fl, d.id);
    if (!d.of) return [what + ' asks over no output: choose one'];
    if (d.of === d.id) out.push(what + ' asks over itself');
    const side = offers.find((x) => x.id === d.of);
    if (!side && d.of !== d.id) out.push(what + ' asks over ' + d.of + ', which the flow neither gives nor takes (takes: { flow: …, output: ' + d.of + ' })');
    else if (side && side.shape === 'value') out.push(what + ' asks over ' + d.of + ', which is one value: a question asks over rows');
    const cols = out_cols(app, d.of), ids = cols.map((c) => c.id), lists = (c) => !ids.length || ids.includes(c);
    for (const w of d.where) if (w.column && !lists(w.column)) out.push(what + ' keeps the rows whose ' + w.column + ' is ' + (w.is || '') + ', and ' + d.of + ' lists no ' + w.column);
    if (d.rows === 'all' && d.by) out.push(what + ' says by: ' + d.by + ', and keeps every row: by is for rows counted or added up (rows: count, rows: sum)');
    if (d.rows !== 'all' && d.by && !lists(d.by)) out.push(what + ' counts or adds up by ' + d.by + ', which ' + d.of + ' does not list');
    if (d.rows === 'sum' && !d.columns.length) out.push(what + ' adds up no column (columns: [the columns of numbers to add up])');
    if (d.rows === 'sum') for (const c of d.columns) {
      const k = (cols.find((x) => x.id === c) || {}).kind;
      if (c === d.by) out.push(what + ' adds up ' + c + ', the column it adds up by');
      else if (!lists(c)) out.push(what + ' adds up ' + c + ', which ' + d.of + ' does not list');
      else if (k && !NUMBER_KINDS.has(k)) out.push(what + ' adds up ' + c + ', which is ' + k + ': a sum adds up numbers');
    }
    if (d.rows === 'count' && d.columns.length) out.push(what + ' counts the rows and names columns: a count gives count, and the column it counts by');
    if (d.rows === 'all') for (const c of d.columns) if (!lists(c)) out.push(what + ' asks ' + d.of + ' for the column ' + c + ', which ' + d.of + ' does not list');
    const has = over_cols(app, over_of(d)).map((c) => c.id);
    for (const s of d.sort) if (s.column && has.length && !has.includes(s.column)) out.push(what + ' orders by ' + s.column + ', which its rows do not have');
    return out;
  }
  // a question over an output put in the flow (was: the id it had, null for a new one), and its output
  function commit_over(fl, app, d, was) {
    const o = fl.o;
    if (!/^[A-Za-z][A-Za-z0-9_-]*$/.test(d.id || '')) return 'the output it gives needs a name: a letter, then letters, digits, - or _';
    if (d.id !== was && (o.gives || []).some((g) => g.id === d.id)) return 'the flow gives ' + d.id + ' already';
    if (!d.of) return 'choose the output it asks over';
    if (d.of === d.id) return 'it asks over ' + d.id + ', itself: its output needs a name of its own';
    if (d.where.some((w) => !w.column || !w.is)) return 'each condition names a column and an input';
    if (d.sort.some((s) => !s.column)) return 'each order names a column';
    if (String(d.limit || '').trim() && !/^\d+$/.test(String(d.limit).trim())) return 'its limit is a whole number of rows';
    const a = { id: d.id };
    if (d.label) a.label = d.label;
    a.query = over_of(d);
    const asks = o.asks || (o.asks = []);
    if (was === null) { asks.push(a); (o.gives || (o.gives = [])).push({ id: d.id, shape: 'rows', reach: 'flow' }); F.sel = 'mix:' + d.id; }
    else {
      const i = asks.findIndex((x) => x.id === was);
      if (i >= 0) asks[i] = carried(asks[i], a, OWN_OVER);
      if (d.id !== was) { a.id = was; rename(app, 'output', was, d.id, fl.o.id); a.id = d.id; }
    }
    mark(app, fl.file);
    return '';
  }
  // the panel: the output it asks over, its rows kept, counted or added up, by, its conditions, its
  // order and its cut; beside it the graph of it and what the checker says
  function over_form(fl, app, d, was) {
    const go = live(fl, app, 'combine', d, was), box = el('div', { class: 'fv-cols fv-mix' });
    d.touch = go;
    const o = fl.o, offers = mix_offers(app, fl, was === null ? '' : was).filter((x) => x.shape !== 'value' || x.id === d.of);
    const inputs = page_inputs_taken(o), label_of = (id) => element_of(app, o.page, id).label || id;
    const left = el('div', { class: 'fv-col' });
    left.append(el('p', { class: 'fv-hint', k: 'over.where', text: 'In the flow ' + human(o.id) + (d.id ? ', its output ' + d.id : '') + '.' }));
    left.append(...label_and_id(app, d, was, ['over.label', 'over.id'], { changed: go, kind: 'output', id_words: 'Gives', label_words: 'Label', hint: 'the output\'s name: rows, to its flow', taken: (x) => (o.gives || []).some((g) => g.id === x) }));
    const side = offers.find((x) => x.id === d.of);
    left.append(fld('Asks over', pick('over.of', [['', 'an output…']].concat(offers.map((x) => [x.id, x.id + '  (' + x.words + ')'])).concat(d.of && !side ? [[d.of, d.of]] : []), d.of, (v) => { d.of = v; d.by = ''; d.columns = []; d.where = []; d.sort = []; go(); later(); }, { 'aria-label': 'The output it asks over' }), 'an output this flow gives, or takes from another flow (of its page, or of the app)'));
    const how = el('div', { class: 'fv-seg', role: 'group', 'aria-label': 'Its rows' }, el('span', { class: 'fv-lab', text: 'Its rows' }));
    // (a by and columns not written for these rows are kept in hand, so a press back gives them again)
    for (const [k, w] of OVER_ROWS) how.append(button(w, () => { if (d.rows === k) return; d.rows = k; go(); later(); }, { k: 'over.rows.' + k, class: d.rows === k ? 'on' : '', 'aria-pressed': d.rows === k ? 'true' : 'false' }));
    left.append(how);
    const cols = out_cols(app, d.of).map((c) => c.id), colp = (k, v, ch, words) => pick(k, [['', 'a column…']].concat(cols.map((c) => [c, c])).concat(v && !cols.includes(v) ? [[v, v]] : []), v, ch, { 'aria-label': words });
    if (d.rows !== 'all') left.append(fld('By', colp('over.by', d.by, (v) => { d.by = v; go(); later(); }, 'The column it counts or adds up by'), 'empty: one row for them all; else a row for each value of the column'));
    if (d.rows !== 'count') left.append(el('div', { class: 'fv-field top' }, el('span', { class: 'fv-lab', text: d.rows === 'sum' ? 'Adds up' : 'Columns' }), ordered('over.col', cols.filter((c) => c !== d.by), d.columns, (n) => { d.columns = n; go(); later(); }), el('span', { class: 'fv-hint', text: d.rows === 'sum' ? 'the columns of numbers added up' : 'those kept, in order (none ticked: every one)' })));
    const where = el('div', { class: 'fv-list' });
    d.where.forEach((w, i) => {
      where.append(el('div', { class: 'fv-line-row' },
        colp('over.where.' + i + '.column', w.column, (v) => { w.column = v; go(); soft(); }, 'Column of condition ' + (i + 1)),
        el('span', { class: 'fv-hint', text: 'is' }),
        pick('over.where.' + i + '.is', [['', 'an input…']].concat(inputs.map((x) => [x, label_of(x) + ' (the input)'])).concat(w.is && !inputs.includes(w.is) ? [[w.is, w.is]] : []), w.is, (v) => { w.is = v; go(); later(); }, { 'aria-label': 'Input of condition ' + (i + 1) }),
        tick('over.where.' + i + '.unless', 'unless empty', w.unless, (v) => { w.unless = v; go(); soft(); }, 'Condition ' + (i + 1) + ' holds unless the input is empty'),
        button('×', () => { d.where.splice(i, 1); go(); later(); }, { class: 'fv-x', 'aria-label': 'Take condition ' + (i + 1) + ' out', k: 'over.where.' + i + '.x' })));
    });
    where.append(button('+ Where', () => { d.where.push({ column: cols[0] || '', is: inputs[0] || '', unless: true }); go(); later(); }, { k: 'over.where.add', disabled: !cols.length || !inputs.length }));
    left.append(el('div', { class: 'fv-field top' }, el('span', { class: 'fv-lab', text: 'Where' }), where));
    const gives = over_cols(app, over_of(d)).map((c) => c.id);
    const order = el('div', { class: 'fv-list' });
    d.sort.forEach((s, i) => {
      order.append(el('div', { class: 'fv-line-row' },
        pick('over.sort.' + i + '.column', [['', 'a column…']].concat(gives.map((c) => [c, c])).concat(s.column && !gives.includes(s.column) ? [[s.column, s.column]] : []), s.column, (v) => { s.column = v; go(); later(); }, { 'aria-label': 'Column of order ' + (i + 1) }),
        tick('over.sort.' + i + '.newest', 'the most first', s.newest, (v) => { s.newest = v; go(); soft(); }, 'Order ' + (i + 1) + ': the most first'),
        button('×', () => { d.sort.splice(i, 1); go(); later(); }, { class: 'fv-x', 'aria-label': 'Take order ' + (i + 1) + ' out', k: 'over.sort.' + i + '.x' })));
    });
    order.append(button('+ Order', () => { d.sort.push({ column: gives[0] || '', newest: true }); go(); later(); }, { k: 'over.sort.add', disabled: !gives.length }));
    left.append(el('div', { class: 'fv-field top' }, el('span', { class: 'fv-lab', text: 'Order' }), order));
    left.append(fld('Limit', num('over.limit', d.limit, (v) => { d.limit = v; go(); soft(); }), 'at most this many rows (empty: all)'));
    box.append(left);
    // (beside it: in the graph, and what the checker says)
    const right = el('div', { class: 'fv-col' });
    const out_card = el('span', { class: 'fv-mix-card', text: d.id || 'its output' });
    const shown_by = (o.shows || []).filter((s) => s.reads === (was || d.id)).map((s) => element_of(app, o.page, s.element).label || s.element);
    const chain = el('div', { class: 'fv-mix-chain', k: 'over.graph', 'aria-label': 'In the graph' }, el('div', { class: 'fv-mix-ins' }, el('span', { class: 'fv-mix-card' + (side && side.far ? ' away' : ''), text: d.of || 'an output' })),
      el('span', { class: 'fv-mix-arrow', text: '→' }), el('span', { class: 'fv-mix-card on', text: over_label({ output: d.of, rows: d.rows, by: d.by }) }), el('span', { class: 'fv-mix-arrow', text: '→' }), out_card);
    if (shown_by.length) chain.append(el('span', { class: 'fv-mix-arrow', text: '→' }), el('span', { class: 'fv-mix-card', text: shown_by.join(', ') }));
    right.append(el('strong', { text: 'In the graph' }), chain, el('p', { class: 'fv-hint', k: 'over.gives', text: 'It gives ' + (gives.length ? gives.join(', ') : 'the rows of ' + (d.of || 'the output')) + '.' }));
    const checker = el('div', { class: 'fv-mix-check', k: 'over.checker', role: 'status' });
    const say = () => {
      const read = ((F.apps[app].desc || {}).pages || []).flatMap((p) => p.faults || []).concat((F.apps[app].desc || {}).faults || []);
      const words = [...new Set(over_faults(app, fl, d).concat(read.filter((x) => d.id && (x.includes('question ' + d.id + ' ') || x.includes('question ' + d.id + ':') || x.includes('over an earlier output')))))];
      checker.replaceChildren(el('strong', { text: 'What the checker says' }));
      if (words.length) for (const w of words) checker.append(el('p', { class: 'fv-said bad', text: w }));
      else checker.append(el('p', { class: 'fv-hint', text: 'Nothing wrong.' }));
      checker.append(el('p', { class: 'fv-hint', text: 'When ' + (d.of || 'the output') + ' changes, ' + (d.id || 'its output') + ' is worked out again.' }));
      out_card.textContent = d.id || 'its output';
    };
    d.patch = say;
    right.append(checker);
    say();
    box.append(right);
    box.append(fault_line(d));
    return box;
  }

  // Try: the two outputs worked out over the app's data (the samples' rows where a table has none),
  // with the samples' inputs, and combined
  function mix_try_box(fl, app, d) {
    const key = app + '::' + fl.o.id + '::' + d.id, got = F.tried[key];
    const box = el('div', { class: 'fv-try' }, el('strong', { text: 'With the samples\' values' }));
    const row = el('div', { class: 'fv-line-row' }, button(F.busy === 'try' ? 'Working it out…' : 'Try', () => mix_try_it(fl, app, d, key), { k: 'mix.try', class: 'fv-go', disabled: !!F.busy, title: 'Save, then work it out of the sample rows' }));
    const given = got && got.given ? Object.entries(got.given) : [];
    if (got && !got.refused) row.append(el('span', { class: 'fv-hint', text: got.count + ' row' + (got.count === 1 ? '' : 's') + ' in ' + (Math.round(got.ms * 10) / 10) + ' ms' + (given.length ? ', with ' + given.map(([k, v]) => (element_of(app, fl.o.page, k).label || k) + ' ' + v).join(', ') : '') }));
    box.append(row);
    if (got && got.refused) box.append(el('p', { class: 'fv-said bad', text: 'Refused: ' + got.refused }));
    else if (got) {
      // (each column as the component that shows it formats it, where one does)
      const s = (fl.o.shows || []).find((x) => x.reads === d.id), shown = {};
      for (const c of (s && s.columns) || []) shown[c.column] = { label: c.label || c.column, format: c.format || '', tone: c.tone || '' };
      box.append(rows_table(got, got.names || [], shown));
    }
    return box;
  }
  async function mix_try_it(fl, app, d, key) {
    F.busy = 'try'; draw();
    try {
      await save();
      // (every input the flow takes, at the value a test enters)
      const given = {};
      for (const t of fl.o.takes || []) if ('element' in t && F.apps[app].inputs[t.element] !== undefined) given[t.element] = String(F.apps[app].inputs[t.element]);
      const got = await (await helper('/flow/try', { at: F.apps[app].at, flow: fl.o.id, question: d.id, inputs: given })).json();
      got.given = given;
      F.tried[key] = got;
    } catch (e) { F.tried[key] = { refused: e.message, given: {} }; }
    F.busy = ''; draw();
  }

  function output_draft(fl, id) {
    const g = (fl.o.gives || []).find((x) => x.id === id) || {};
    return { id, shape: g.shape || 'rows', reach: g.reach || 'flow', columns: (g.columns || []).join(', ') };
  }
  function output_form(fl, app, d, id) {
    const g = (fl.o.gives || []).find((x) => x.id === id) || {};
    const ask = (fl.o.asks || []).find((a) => a.id === id), act = (fl.o.does || []).find((x) => x.gives === id);
    const box = el('div', { class: 'fv-cols' }), left = el('div', { class: 'fv-col' });
    const go = live(fl, app, 'output', d, id);
    left.append(fld('Name', text('out.id', d.id, (v) => { d.id = v; go(); soft(); })));
    left.append(fld('Shape', pick('out.shape', SHAPES, d.shape, (v) => { d.shape = v; go(); later(); })));
    left.append(fld('Reach', pick('out.reach', REACHES, d.reach, (v) => { d.reach = v; go(); soft(); })));
    if (d.shape !== 'rows' || (g.columns || []).length) left.append(fld('Columns', text('out.columns', d.columns, (v) => { d.columns = v; go(); soft(); }), 'its columns, with commas'));
    left.append(el('p', { class: 'fv-hint', text: ask ? 'The rows the question ' + (ask.label || 'Ask for ' + ask.id) + ' gives, ' + ask_columns(ask).length + ' columns.' : act ? 'The row ' + act.custom + ' gives.' : 'Nothing in this flow gives it.' }));
    // (who takes it: each flow that takes it, opened from here; it is not removed while one does)
    const takers = takers_of(app, fl.o.id, id);
    const right = el('div', { class: 'fv-col fv-whose' });
    right.append(el('p', { k: 'out.whose', text: 'Whose: this flow\'s, ' + human(fl.o.id) + '. ' + (takers.length ? 'Taken by ' + and_words(takers.map((x) => human(x.o.id) + ' (' + page_words(app, x.o.page, fl.o.page) + ')')) + ': it is not removed while ' + (takers.length === 1 ? 'it takes' : 'they take') + ' it.' : 'No other flow takes it' + (d.reach === 'flow' ? ': its reach is its flow.' : ' yet.')) }));
    if (takers.length) right.append(el('div', { class: 'fv-padd' }, ...takers.map((x) => button('Open ' + human(x.o.id), () => open_flow(app, x.o.id), { k: 'out.open.' + x.o.id }))));
    box.append(left, right, fault_line(d));
    return box;
  }

  // (the components that show nothing unless they read an output; the others may be shown alone, while
  // something holds: a button, words, a notice, an input)
  const READS_NEEDED = new Set(['table', 'stat', 'list', 'chart', 'tiles', 'spans', 'code-cells']);
  // (what code cells read gives: a card a row; the elements of the page drawn in a card)
  const CELL_COLUMNS = ['number', 'status', 'took', 'source', 'output', 'editing'], CELL_DRAWN = [['status', 'Its heading'], ['editing', 'Its editing words'], ['source', 'Its source'], ['output', 'Its output']];
  // (the columns a trace's spans are read by: a span's own, keyed by id)
  const SPAN_COLUMNS = ['id', 'name', 'span_type', 'began', 'ended', 'depth', 'took'];
  const FORMATS = [['', 'none'], ['money', 'money'], ['count', 'count'], ['whole', 'whole'], ['percent', 'percent'], ['date', 'date'], ['time', 'time'], ['datetime', 'date and time']];
  const TONES = ['up', 'down', 'accent', 'muted'];
  const CHART_KINDS = [['bars', 'Bars'], ['line', 'A line'], ['lines', 'Lines'], ['points', 'Points'], ['candles', 'Candles']];
  // what is wrong with a show's parts, by the control that says it ('' nothing): the checker's words
  function show_faults(app, fl, d, kind) {
    const o = fl.o, out = {}, ins = page_inputs_taken(o);
    const outs = (o.gives || []).map((g) => g.id).concat((o.takes || []).filter((t) => 'output' in t).map((t) => t.output));
    if (d.while_how && d.while_how !== 'told' && !d.while_of) out.while = 'say what it is shown while';
    else if ((d.while_how === 'picked' || d.while_how === 'unpicked') && !takes_row(o, d.while_of)) out.while = 'a row of ' + d.while_of + ' is picked, which the flow does not take as a row';
    else if ((d.while_how === 'rows' || d.while_how === 'no-rows') && !outs.includes(d.while_of)) out.while = d.while_of + ' has rows, which nothing gives';
    else if (d.while_how === 'holds' && !ins.includes(d.while_of)) out.while = 'it holds a value, which the flow does not take as an input';
    else if (d.while_how === 'holds' && String(d.while_is) === '') out.while = 'it is shown while ' + d.while_of + ' holds a value, and says none';
    else if (d.while_how === 'told' && kind !== 'notice') out.while = 'it tells what was done, and is a ' + kind + ': a notice tells it';
    if (d.tone_how && kind !== 'stat') out.tone = 'it is a ' + kind + ', and a tone is a stat\'s';
    else if (d.tone_how && !d.column) out.tone = 'it is toned, and names no column its value is';
    else if (d.tone_how === 'column' && !d.tone_column) out.tone = 'choose the column that names its tone';
    else if (d.tone_how === 'above' && !/^-?\d+(\.\d+)?$/.test(String(d.tone_above).trim())) out.tone = 'it is toned above ' + (d.tone_above || 'nothing') + ', which is no number';
    else if (d.tone_how === 'above' && !TONES.includes(d.tone_is)) out.tone = 'it is toned ' + (d.tone_is || 'nothing') + ' above ' + d.tone_above + ', which is no tone (up, down, accent, muted)';
    if (d.format && !d.column) out.format = 'it is shown as ' + d.format + ', and names no column (a stat\'s format is its column\'s)';
    if (d.ends && (d.ends.reads || d.ends.from || d.ends.to)) {
      if (kind !== 'slider') out.ends = 'it is a ' + kind + ', and only a slider has ends';
      else if (!d.ends.reads || !d.ends.from || !d.ends.to) out.ends = 'it takes its ends from an output, and says not all of it';
    }
    const c = d.chart;
    if (kind === 'chart') {
      if (!c || !c.kind) out.chart = 'it says no configuration';
      else if (c.kind === 'candles') { for (const k of ['bars', 'day', 'symbol', 'from', 'to', 'head']) if (!c[k]) { out.chart = k === 'bars' ? 'it says no route that answers its bars' : 'it names no column for its ' + k; break; } if (!out.chart && !/^\//.test(c.bars)) out.chart = 'it names its bars at ' + c.bars + ', which is no route of the app (one starts /)'; }
      else if (!c.time) out.chart = 'it names no column for its time';
      else if (!(c.values || []).length) out.chart = 'it names no column for its values';
      else if (c.kind === 'lines' && !c.lines) out.chart = 'it is of lines, and names no column for its lines';
      else if (c.kind === 'points' && c.series) out.chart = 'it is of points, which is one chart: no series';
    }
    if (kind === 'tiles' && d.tiles && (!d.tiles.title || !d.tiles.draw)) out.tiles = 'name the column for a tile\'s ' + (!d.tiles.title ? 'title' : 'kind (draw)');
    return out;
  }
  function component_form(fl, app, d, was) {
    const go = live(fl, app, 'component', d, was), box = el('div', { class: 'fv-cols' });
    d.touch = go;
    const o = fl.o, card = 'show:' + (was || d.id);
    // (a new component: one the page has that this flow shows nothing in yet, or a new one)
    let has = null;
    if (was === null) {
      const shown = new Set((o.shows || []).map((x) => x.element));
      const there = (((page_of(app, o.page) || {}).body || {}).elements || []).filter((e) => e && e.id && !shown.has(e.id) && e.type !== 'group');
      if (there.length) {
        has = el('div', { class: 'fv-sub' });
        const seg = el('div', { class: 'fv-seg', role: 'group', 'aria-label': 'Which component' }, el('span', { class: 'fv-lab', text: 'Component' }));
        for (const [w, words] of [['new', 'A new one'], ['page', 'One the page has']]) seg.append(button(words, () => { d.from = w; if (w === 'page' && !d.take) d.take = there[0].id; go(); later(); }, { k: 'c.from.' + w, class: (d.from || 'new') === w ? 'on' : '', 'aria-pressed': (d.from || 'new') === w ? 'true' : 'false' }));
        has.append(seg);
        if (d.from === 'page') has.append(fld('Its element', pick('c.take', there.map((e) => [e.id, e.label + '  (' + e.id + ', a ' + e.type + ')']), d.take, (v) => { d.take = v; go(); later(); }), 'an element of the page: what this flow says of it (what it reads, when it is shown)'));
      }
    }
    const from_page = was === null && d.from === 'page';
    const kind = from_page ? element_of(app, o.page, d.take).type || '' : d.kind;
    // (what it may read: the flow's own outputs, and those it takes from other flows, as their flows give them)
    const taken = (o.takes || []).filter((t) => 'output' in t).map((t) => ({ t, x: F.apps[app].flows.find((y) => y.o.id === t.flow) })).filter((p) => p.x);
    const outs = (o.gives || []).concat(taken.map((p) => (p.x.o.gives || []).find((g) => g.id === p.t.output)).filter(Boolean));
    const out = d.row_read ? null : outs.find((x) => x.id === d.reads);
    const ask = d.row_read ? null : (o.asks || []).concat(taken.flatMap((p) => p.x.o.asks || [])).find((a) => a.id === d.reads), qcols = ask ? (ask.combine || is_over(ask) ? out_cols(app, ask.id).map((c) => c.id) : ask_columns(ask)) : out ? out_cols(app, out.id).map((c) => c.id) : [];
    const left = el('div', { class: 'fv-col' });
    if (has) left.append(has);
    // (what it reads: an output of the flow, or the row a reader picks in a table of the page, which a stat shows a column of)
    const rows = row_tables(app, o.page, '').filter((e) => e.id !== was);
    const reads_opts = (READS_NEEDED.has(kind) ? [] : [['', 'nothing: it is shown as it is']]).concat(outs.map((x) => [x.id, x.id + ' (' + shape_words(x.shape) + ')'])).concat(rows.map((e) => ['row:' + e.id, 'the row picked in ' + (e.label || e.id)]));
    left.append(fld('Reads', pick('c.reads', reads_opts, d.row_read ? 'row:' + d.reads : d.reads, (v) => {
      d.cols = null; d.column = '';
      if (v.startsWith('row:')) { d.reads = v.slice(4); d.row_read = true; if (was === null && !from_page) d.kind = 'stat'; }
      else { d.reads = v; d.row_read = false; const o2 = outs.find((x) => x.id === v); if (o2 && was === null && !from_page && (d.kind === 'stat' || d.kind === 'table')) d.kind = o2.shape === 'row' ? 'stat' : 'table'; }
      go(); later();
    })));
    left.append(said_at(app, fl, card, [' reads ', 'takes its words', 'takes its entries', 'which is not rows', 'not one row']));
    if (!from_page) {
      const kinds = el('div', { class: 'fv-seg fv-kinds', role: 'group', 'aria-label': 'Components that fit' }, el('span', { class: 'fv-hint', text: 'Components that fit ' + (d.row_read || (out && out.shape === 'row') ? 'one row' : d.reads ? 'rows' : 'nothing read') }));
      // (the kit's components that show an output, by their manifests; an existing card keeps its own)
      const shown = S.parts_of(S.app_of(st.model, app)).filter((pt) => pt.role === 'shows');
      const list = shown.length ? shown : [{ draws: 'table', label: 'Table' }, { draws: 'stat', label: 'Stat' }, { draws: 'chart', label: 'Chart' }];
      if (was !== null && !list.some((pt) => pt.draws === kind)) list.push({ draws: kind, label: capital(kind) });
      for (const pt of list) { const k = pt.draws; kinds.append(button(pt.label, () => { d.kind = k; if (k === 'chart' && !d.chart) d.chart = { kind: 'bars', values: [] }; if (k === 'tiles' && !d.tiles) d.tiles = {}; go(); later(); }, { k: 'c.kind.' + k, class: kind === k ? 'on' : '', 'aria-pressed': kind === k ? 'true' : 'false', disabled: (was !== null && kind !== k) || (d.row_read && k === 'table') })); }
      left.append(kinds);
      left.append(...label_and_id(app, d, was, ['c.label', 'c.id'], { changed: go, kind: () => d.kind }));
      if (was === null || d.group) left.append(section_pick(app, o.page, d, 'c'));
    }
    const faults = show_faults(app, fl, d, kind);
    const bad = (k) => (faults[k] ? el('p', { class: 'fv-said bad', role: 'status', k: 'c.' + k + '.fault', text: faults[k] }) : '');
    const ocols = d.row_read ? row_columns(app, d.reads) : qcols.length ? qcols : out ? out.columns || [] : [];
    const col_pick = (k, value, change, words) => pick(k, [['', 'a column…']].concat(ocols.map((x) => [x, x])).concat(value && !ocols.includes(value) ? [[value, value]] : []), value, change, { 'aria-label': words });
    if (kind === 'table') {
      left.append(fld('Empty words', text('c.empty', d.empty, (v) => { d.empty = v; go(); soft(); }), 'shown when there is no row'));
      if (!d.cols) d.cols = qcols.map((c) => ({ column: c, label: c, format: '', tone: '', shown: true }));
      // (every column of its question, in the question's order; one not ticked is not shown)
      const seen = d.cols.map((c) => c.column);
      for (const c of qcols) if (!seen.includes(c)) d.cols.push({ column: c, label: c, format: '', tone: '', shown: false });
      d.cols.sort((x, y) => (qcols.indexOf(x.column) < 0 ? 1e6 : qcols.indexOf(x.column)) - (qcols.indexOf(y.column) < 0 ? 1e6 : qcols.indexOf(y.column)));
      const t = el('table', { class: 'fv-coltab' }, el('thead', {}, el('tr', {}, el('th', { text: 'Column' }), el('th', { text: 'Shown as' }), el('th', { text: 'Format' }), el('th', { text: 'Tone' }), el('th', { text: 'Shown' }))));
      const tb = el('tbody');
      d.cols.forEach((c) => {
        const lab = text('c.col.' + c.column + '.label', c.label, (v) => { c.label = v; go(); soft(); }, { 'aria-label': 'Label of ' + c.column });
        const fmt = pick('c.col.' + c.column + '.format', FORMATS.concat(c.format && !FORMATS.some((f) => f[0] === c.format) ? [[c.format, c.format]] : []), c.format, (v) => { c.format = v; go(); soft(); }, { 'aria-label': 'Format of ' + c.column });
        const tone = pick('c.col.' + c.column + '.tone', [['', 'none'], ['by-sign', 'by sign']].concat(c.tone && c.tone !== 'by-sign' ? [[c.tone, c.tone]] : []), c.tone, (v) => { c.tone = v; go(); soft(); }, { 'aria-label': 'Tone of ' + c.column });
        const sh = el('input', { type: 'checkbox', k: 'c.col.' + c.column + '.shown', checked: c.shown, 'aria-label': 'Show the column ' + c.column, onchange: (ev) => { c.shown = ev.target.checked; go(); soft(); } });
        tb.append(el('tr', {}, el('td', {}, el('code', { text: c.column })), el('td', {}, lab), el('td', {}, fmt), el('td', {}, tone), el('td', {}, sh)));
      });
      t.append(tb);
      if (!d.cols.length) left.append(el('p', { class: 'fv-hint', text: 'The question it reads names no columns yet.' }));
      else left.append(el('div', { class: 'fv-scroll' }, t));
      left.append(said_at(app, fl, card, ['shows C as', ' as ', 'format']));
      // (its heads sort it: a press on a column's head sorts its rows by it, a second press the other way)
      left.append(el('div', { class: 'fv-field' }, el('span', { class: 'fv-lab', text: 'Heads' }), tick('c.sort', 'sort it: a press on a column\'s head sorts its rows by it, again the other way', !!d.sort, (v) => { d.sort = v; go(); soft(); }, 'Its heads sort it')));
      left.append(said_at(app, fl, card, ['says sort', 'sorts by its heads']));
    } else if (kind === 'spans') {
      // (a trace's spans as a waterfall: a line a span, moved in by its depth, its bar where it began and as wide as it took)
      const lacks = d.reads ? SPAN_COLUMNS.filter((c) => !ocols.includes(c)) : [];
      left.append(el('div', { class: 'fv-field top' }, el('span', { class: 'fv-lab', text: 'Its spans' }), el('div', { class: 'fv-list' },
        el('p', { class: 'fv-hint', k: 'c.spans', text: 'A line a span, moved in by its depth, its bar placed where it began and as wide as it took. Its question gives ' + SPAN_COLUMNS.join(', ') + ', keyed by id' + (takes_row(o, was || d.id) ? '; the flow takes the span pressed as a row picked.' : '.') }),
        lacks.length ? el('p', { class: 'fv-said bad', role: 'status', k: 'c.spans.fault', text: (d.reads || '') + ' does not give ' + lacks.join(', ') }) : '',
        said_at(app, fl, card, ['the spans', 'a span of', 'spans picked'])))); 
    } else if (kind === 'code-cells') {
      // (a notebook's cells, a card a row: the row being edited draws the page's code editor in its card)
      const c = d.cells || (d.cells = { editor: '', drawn: {} }), dr = c.drawn || (c.drawn = {});
      const els = ((body_of(app, o.page) || {}).elements || []).filter((e) => e && e.id && e.id !== (was || d.id)), eds = els.filter((e) => e.type === 'code-editor');
      const lacks = d.reads ? CELL_COLUMNS.filter((x) => !ocols.includes(x)) : [];
      const epick = (k, v, list, none, change, words) => pick(k, [['', none]].concat(list.map((e) => [e.id, e.label + '  (' + e.id + ')'])).concat(v && !list.some((e) => e.id === v) ? [[v, v]] : []), v || '', change, { 'aria-label': words });
      left.append(fld('Empty words', text('c.empty', d.empty, (v) => { d.empty = v; go(); soft(); }), 'shown when there is no cell'));
      const list = el('div', { class: 'fv-list' },
        el('p', { class: 'fv-hint', k: 'c.cells', text: 'A card a row: its heading (number, status, took), its source numbered and Crow coloured, and its output. Its question gives ' + CELL_COLUMNS.join(', ') + ', and a key; a reader picks a cell by its heading' + (takes_row(o, was || d.id) ? ' (the flow takes it as a row picked).' : '.') }),
        lacks.length ? el('p', { class: 'fv-said bad', role: 'status', k: 'c.cells.fault', text: (d.reads || '') + ' does not give ' + lacks.join(', ') }) : '',
        fld('Its editor', epick('c.cells.editor', c.editor, eds, 'none: the source read alone', (v) => { c.editor = v; go(); later(); }, 'The code editor the cell being edited draws'), 'the page\'s code editor, drawn in the card whose editing says true'));
      for (const [k, w] of CELL_DRAWN) list.append(fld(w, epick('c.cells.drawn.' + k, dr[k], els, 'drawn by the cells alone', (v) => { if (v) dr[k] = v; else delete dr[k]; go(); later(); }, w + ' of the first card read'), 'an element of the page drawn in the cards, not where it stands'));
      list.append(said_at(app, fl, card, ['the cells', 'a card', 'the editor']));
      left.append(el('div', { class: 'fv-field top' }, el('span', { class: 'fv-lab', text: 'Its cells' }), list));
    } else if (kind === 'chart') left.append(chart_part(app, fl, d, ocols, go, col_pick, bad, card));
    else if (kind === 'tiles') left.append(tiles_part(app, fl, d, ocols, go, col_pick, bad, card));
    else if (kind === 'slider') {
      const e = d.ends || (d.ends = { reads: '', from: '', to: '' });
      const ones = outs.filter((x) => x.shape === 'row');
      const ecols = e.reads ? out_cols(app, e.reads).map((c) => c.id) : [];
      const epick = (k, v, ch, w) => pick(k, [['', 'a column…']].concat(ecols.map((c) => [c, c])).concat(v && !ecols.includes(v) ? [[v, v]] : []), v, ch, { 'aria-label': w });
      left.append(el('div', { class: 'fv-field top' }, el('span', { class: 'fv-lab', text: 'Its ends' }), el('div', { class: 'fv-list' },
        el('div', { class: 'fv-line-row' }, pick('c.ends.reads', [['', 'the kit\'s own (0 to 100)']].concat(ones.map((g) => [g.id, 'from ' + g.id])), e.reads, (v) => { e.reads = v; e.from = ''; e.to = ''; go(); later(); }, { 'aria-label': 'The output its ends come from' })),
        e.reads ? el('div', { class: 'fv-line-row' }, el('span', { class: 'fv-hint', text: 'from' }), epick('c.ends.from', e.from, (v) => { e.from = v; go(); later(); }, 'Its first end'), el('span', { class: 'fv-hint', text: 'to' }), epick('c.ends.to', e.to, (v) => { e.to = v; go(); later(); }, 'Its last end')) : '',
        bad('ends'), said_at(app, fl, card, ['ends'])))); 
    } else if (d.reads) {
      const words = { stat: d.row_read ? 'the column of the row picked it shows (the flow takes that row)' : 'the column of its row it shows', list: 'the column whose words are its entries', button: 'the column whose words it says (its label where there is no row)', select: 'the column whose values are its choices', tabs: 'the column whose values are its tabs', radio: 'the column whose values are its choices', text: 'the column whose words it shows' }[kind] || 'the column of its row it shows';
      left.append(fld('Shows', col_pick('c.column', d.column, (v) => { d.column = v; go(); soft(); }, 'The column it shows'), words));
      if (kind === 'list') left.append(fld('Empty words', text('c.empty', d.empty, (v) => { d.empty = v; go(); soft(); }), 'shown when there is no entry'));
      if (kind === 'list') {
        const pressed = F.apps[app].flows.some((x) => (x.o.takes || []).some((t) => t.press === (was || d.id)));
        left.append(el('p', { class: 'fv-hint', k: 'c.entry', text: pressed ? 'A press of an entry is taken by a flow: its action is handed the entry\'s words.' : 'An entry pressed: a flow takes a press of this list, as of a button, and its action is handed the entry\'s words.' }));
      }
      if (kind === 'stat') {
        left.append(fld('Format', pick('c.format', FORMATS.concat(d.format && !FORMATS.some((f) => f[0] === d.format) ? [[d.format, d.format]] : []), d.format, (v) => { d.format = v; go(); later(); }, { 'aria-label': 'How its value is written' }), 'how its value is written'));
        left.append(bad('format'), said_at(app, fl, card, ['shown as', 'format']));
        const tone = el('div', { class: 'fv-list' });
        const seg = el('div', { class: 'fv-seg', role: 'group', 'aria-label': 'Toned' });
        for (const [w, words] of [['', 'Not toned'], ['by-sign', 'By sign'], ['column', 'By a column'], ['above', 'Above a number']]) seg.append(button(words, () => { d.tone_how = w; go(); later(); }, { k: 'c.tone.how.' + (w || 'none'), class: d.tone_how === w ? 'on' : '', 'aria-pressed': d.tone_how === w ? 'true' : 'false' }));
        tone.append(seg);
        if (d.tone_how === 'column') tone.append(el('div', { class: 'fv-line-row' }, el('span', { class: 'fv-hint', text: 'its tone named by' }), col_pick('c.tone.column', d.tone_column, (v) => { d.tone_column = v; go(); later(); }, 'The column that names its tone')));
        if (d.tone_how === 'above') tone.append(el('div', { class: 'fv-line-row' }, pick('c.tone.is', [['', 'a tone…']].concat(TONES.map((t) => [t, t])), d.tone_is, (v) => { d.tone_is = v; go(); later(); }, { 'aria-label': 'The tone above the number' }), el('span', { class: 'fv-hint', text: 'while above' }), text('c.tone.above', d.tone_above, (v) => { d.tone_above = v; go(); later(); }, { 'aria-label': 'The number it is toned above', inputmode: 'decimal' })));
        tone.append(bad('tone'), said_at(app, fl, card, ['toned', 'a tone']));
        left.append(el('div', { class: 'fv-field top' }, el('span', { class: 'fv-lab', text: 'Tone' }), tone));
      }
    }
    left.append(while_part(app, fl, d, kind, go, bad, card));
    // (a table whose rows the flow takes: one row picked, or several)
    if (was !== null && takes_row(o, was)) left.append(picks_part(takes_rows(o, was), (v) => { const t = (o.takes || []).find((x) => picked_in(x) === was); if (!t || v === ('rows' in t)) return; picked_as(t, v, was); mark(app, fl.file); later(); }, 'c.picks'), said_at(app, fl, card, ['rows picked', 'picks several', 'one row picked']));
    if (was !== null && takes_row(o, was) && !takes_rows(o, was)) left.append(one_of_part(app, fl, was));
    if (was !== null && takes_row(o, was)) left.append(lets_go_part(app, fl, was));
    box.append(left);
    if (d.kind === 'table' && was !== null) {
      // (a preview: the component's own headings over what Try last answered)
      const right = el('div', { class: 'fv-col' });
      const p = page_of(app, fl.o.page), sec = (((p || {}).body || {}).groups || []).find((g) => g.id === d.group);
      right.append(el('p', { class: 'fv-hint', text: 'Placed in ' + (p ? p.meta.label : fl.o.page) + ', section ' + (sec ? sec.label : d.group) }));
      const got = F.tried[app + '::' + fl.o.id + '::' + d.reads];
      const shown = {};
      for (const c of d.cols || []) if (c.shown) shown[c.column] = c;
      const card = el('div', { class: 'fv-preview' });
      // (drawn again in place as a column's words change: the panel is not)
      d.patch = () => {
        const shown = {};
        for (const c of d.cols || []) if (c.shown) shown[c.column] = c;
        card.textContent = '';
        card.append(el('strong', { text: d.label }));
        if (got && !got.refused) card.append(rows_table(got, (d.cols || []).filter((c) => c.shown).map((c) => c.column), shown));
        else card.append(el('p', { class: 'fv-hint', text: 'Press Try on the question it reads to see its rows here, as this table shows them.' }));
      };
      d.patch();
      right.append(card);
      box.append(right);
    } else d.patch = null;
    box.append(fault_line(d));
    return box;
  }
  // (when it is shown: always, while a row is picked or not, while an output has rows or none, while
  // an input holds a value; a notice while it tells what the page's actions did)
  function while_part(app, fl, d, kind, go, bad, card) {
    const o = fl.o, rowed = (o.takes || []).filter((t) => 'row' in t).map((t) => t.row);
    const outs = (o.gives || []).filter((g) => g.shape !== 'value').map((g) => g.id).concat((o.takes || []).filter((t) => 'output' in t).map((t) => t.output));
    const ins = page_inputs_taken(o);
    const name = (id) => element_of(app, o.page, id).label || id;
    const hows = [['', 'Always']].concat(rowed.length ? [['picked', 'While a row is picked'], ['unpicked', 'While no row is picked']] : []).concat(outs.length ? [['rows', 'While an output has rows'], ['no-rows', 'While an output has none']] : []).concat(ins.length ? [['holds', 'While an input holds a value']] : []).concat(kind === 'notice' || d.while_how === 'told' ? [['told', 'While it tells what was done']] : []);
    if (d.while_how && !hows.some((h) => h[0] === d.while_how)) hows.push([d.while_how, d.while_how]);
    const box = el('div', { class: 'fv-list' });
    box.append(pick('c.while', hows, d.while_how, (v) => { d.while_how = v; d.while_of = v === 'picked' || v === 'unpicked' ? rowed[0] || '' : v === 'rows' || v === 'no-rows' ? outs[0] || '' : v === 'holds' ? ins[0] || '' : ''; d.while_is = ''; go(); later(); }, { 'aria-label': 'When it is shown' }));
    const what = d.while_how === 'picked' || d.while_how === 'unpicked' ? rowed : d.while_how === 'rows' || d.while_how === 'no-rows' ? outs : d.while_how === 'holds' ? ins : null;
    if (what) {
      const line = el('div', { class: 'fv-line-row' }, pick('c.while.of', [['', 'one…']].concat(what.map((x) => [x, d.while_how === 'holds' || d.while_how === 'picked' || d.while_how === 'unpicked' ? name(x) : x])).concat(d.while_of && !what.includes(d.while_of) ? [[d.while_of, d.while_of]] : []), d.while_of, (v) => { d.while_of = v; go(); later(); }, { 'aria-label': 'What it is shown while' }));
      if (d.while_how === 'holds') line.append(el('span', { class: 'fv-hint', text: 'holds' }), text('c.while.is', d.while_is, (v) => { d.while_is = v; go(); later(); }, { 'aria-label': 'The value it holds' }));
      box.append(line);
    }
    if (d.while_how === 'told') box.append(el('span', { class: 'fv-hint', text: 'the words an action of the page says once done (done:), in its tone, until the next action starts' }));
    box.append(bad('while'), said_at(app, fl, card, ['shown while', 'is picked', 'has rows', 'holds a value', 'tells what was done']));
    return el('div', { class: 'fv-field top' }, el('span', { class: 'fv-lab', text: 'Shown' }), box);
  }
  // (a chart's configuration: its kind, the columns across and up, its series, lines or points; a chart
  // of candles its route, its row's columns and its numbers)
  function chart_part(app, fl, d, ocols, go, col_pick, bad, card) {
    const c = d.chart || (d.chart = { kind: 'bars', values: [] });
    const box = el('div', { class: 'fv-list' });
    const seg = el('div', { class: 'fv-seg', role: 'group', 'aria-label': 'Chart kind' });
    for (const [k, w] of CHART_KINDS) seg.append(button(w, () => { if (c.kind === k) return; const was = c.kind; c.kind = k; if (k === 'candles' || was === 'candles') { for (const x of Object.keys(c)) if (x !== 'kind') delete c[x]; if (k !== 'candles') c.values = []; } if (k !== 'lines') delete c.lines; if (k !== 'points') { delete c.label; delete c.note; } else delete c.series; go(); later(); }, { k: 'c.chart.kind.' + k, class: c.kind === k ? 'on' : '', 'aria-pressed': c.kind === k ? 'true' : 'false' }));
    box.append(seg);
    const line = (words, ctl, hint) => el('div', { class: 'fv-line-row' }, el('span', { class: 'fv-hint fv-w', text: words }), ctl, hint ? el('span', { class: 'fv-hint', text: hint }) : '');
    const colk = (k, words, hint) => line(words, col_pick('c.chart.' + k, c[k] || '', (v) => { if (v) c[k] = v; else delete c[k]; go(); later(); }, words), hint);
    if (c.kind === 'candles') {
      box.append(line('Bars at', text('c.chart.bars', c.bars || '', (v) => { if (v) c.bars = v; else delete c.bars; go(); later(); }, { 'aria-label': 'The route that answers its bars', placeholder: '/app/bars' }), 'the app\'s route that answers a symbol\'s bars of a day'));
      for (const [k, w] of [['day', 'Day'], ['symbol', 'Symbol'], ['from', 'From'], ['to', 'To'], ['head', 'Head'], ['playing', 'Playing']]) box.append(colk(k, w, { from: 'the window\'s first second', to: 'its last', head: 'shown up to', playing: 'a yes-no, where said' }[k]));
      const numk = (k, words, dflt, hint) => line(words, text('c.chart.' + k, c[k] === undefined ? '' : String(c[k]), (v) => { if (v === '' || Number(v) === dflt) delete c[k]; else c[k] = /^-?\d+$/.test(v) ? Number(v) : v; go(); later(); }, { 'aria-label': words, inputmode: 'numeric', placeholder: String(dflt) }), hint);
      box.append(numk('every', 'Every', 1, 'a candle\'s seconds'), numk('recent', 'Recent', 0, 'the seconds before the head shown (0, all)'), numk('in-view', 'In view', 0, 'candles across at first (0, Kite\'s own)'));
      box.append(line('Look', pick('c.chart.look', [['plain', 'plain'], ['scanner', 'scanner']], c.look || 'plain', (v) => { if (v === 'plain') delete c.look; else c.look = v; go(); later(); }, { 'aria-label': 'Its look' })));
      const outs = (fl.o.gives || []).map((g) => g.id);
      box.append(line('Marks', pick('c.chart.marks', [['', 'none']].concat(outs.map((x) => [x, x])).concat(c.marks && !outs.includes(c.marks) ? [[c.marks, c.marks]] : []), c.marks || '', (v) => { if (v) c.marks = v; else delete c.marks; go(); later(); }, { 'aria-label': 'The output drawn over its candles' }), 'rows drawn over it: a mark, a level or a band'));
    } else {
      box.append(colk('time', c.kind === 'points' ? 'Across' : 'Time', c.kind === 'points' ? 'the numbers across' : 'the column across'));
      const vals = el('div', { class: 'fv-line-row' }, el('span', { class: 'fv-hint fv-w', text: c.kind === 'points' ? 'Up' : 'Values' }), ordered('c.chart.values', ocols, c.values || [], (n) => { c.values = n; go(); later(); }));
      box.append(vals);
      if (c.kind !== 'points') box.append(colk('series', 'Series', 'a chart for each distinct cell (where said)'));
      if (c.kind === 'lines') box.append(colk('lines', 'Lines', 'a line for each distinct cell'));
      if (c.kind === 'points') { box.append(colk('label', 'Label', 'a point\'s words')); box.append(colk('note', 'Note', 'its first cell said under the chart')); }
    }
    // (its own title, `title:`: none said, Kite's title is the element's label; a column of what it
    // reads, its first cell; or none, its box's label alone saying what it is)
    const tcols = ocols.concat(c.title && c.title !== 'none' && !ocols.includes(c.title) ? [c.title] : []);
    box.append(line('Title', pick('c.chart.title', [['', 'the element\'s label'], ['none', 'none']].concat(tcols.map((x) => [x, 'the column ' + x])), c.title || '', (v) => { if (v) c.title = v; else delete c.title; go(); later(); }, { 'aria-label': 'Its title' }), 'Kite\'s title over it: a column\'s first cell, or none'));
    box.append(bad('chart'), said_at(app, fl, card, ['configuration', 'is of ', 'names no column', 'names the column', 'its bars', 'its points', 'its lines', 'the look', 'over its candles', 'its title']));
    return el('div', { class: 'fv-field top' }, el('span', { class: 'fv-lab', text: 'Chart' }), box);
  }
  // (a grid of tiles: the columns of a tile's parts, the outputs its bars and cells come from, and the
  // page's elements the first tile of each kind carries)
  function tiles_part(app, fl, d, ocols, go, col_pick, bad, card) {
    const t = d.tiles || (d.tiles = {}), box = el('div', { class: 'fv-list' });
    box.append(fld('Empty words', text('c.empty', d.empty, (v) => { d.empty = v; go(); soft(); }), 'shown when there is no tile'));
    const line = (words, ctl, hint) => el('div', { class: 'fv-line-row' }, el('span', { class: 'fv-hint fv-w', text: words }), ctl, hint ? el('span', { class: 'fv-hint', text: hint }) : '');
    for (const [k, w, h] of [['title', 'Title', 'needed'], ['draw', 'Kind', 'needed: bars, number or table'], ['caption', 'Caption', 'the line under a card'], ['problem', 'Problem', 'why it has no answer'], ['figure', 'Figure', 'a number tile\'s figure'], ['said', 'Said', 'the words under it']]) box.append(line(w, col_pick('c.tiles.' + k, t[k] || '', (v) => { if (v) t[k] = v; else delete t[k]; go(); later(); }, w), h));
    const outs = (fl.o.gives || []).map((g) => g.id);
    const opick = (k, v, ch, w) => pick(k, [['', 'none']].concat(outs.map((x) => [x, x])).concat(v && !outs.includes(v) ? [[v, v]] : []), v, ch, { 'aria-label': w });
    box.append(line('Bars', opick('c.tiles.bars', t.bars || '', (v) => { if (v) t.bars = v; else delete t.bars; go(); later(); }, 'The output of a row a bar'), 'a row a bar: tile, label, amount'));
    box.append(line('Cells', opick('c.tiles.cells', t.cells || '', (v) => { if (v) t.cells = v; else delete t.cells; go(); later(); }, 'The output of a row a cell'), 'a row a cell: tile, at, name, cell'));
    const els = (((page_of(app, fl.o.page) || {}).body || {}).elements || []).filter((e) => e && e.id).map((e) => e.id);
    const dr = t.drawn || {};
    for (const k of ['bars', 'number', 'table']) box.append(line('First ' + k + ' tile', pick('c.tiles.drawn.' + k, [['', 'its own']].concat(els.map((x) => [x, x])).concat(dr[k] && !els.includes(dr[k]) ? [[dr[k], dr[k]]] : []), dr[k] || '', (v) => { const n = Object.assign({}, t.drawn || {}); if (v) n[k] = v; else delete n[k]; if (Object.keys(n).length) t.drawn = n; else delete t.drawn; go(); later(); }, { 'aria-label': 'The element the first ' + k + ' tile carries' }), 'an element of the page drawn inside it'));
    box.append(bad('tiles'), said_at(app, fl, card, ['the tiles', 'a tile', 'tile\'s', 'its bars', 'have no key']));
    return el('div', { class: 'fv-field top' }, el('span', { class: 'fv-lab', text: 'Tiles' }), box);
  }

  // An action's form, as the agreed screen 7 draws it: Runs when · Step (what it is) · Table ·
  // Row · Asks first · Afterwards; the kinds the screen does not draw follow its pattern.
  function action_form(fl, app, d, was) {
    const go = live(fl, app, 'action', d, was), box = el('div', { class: 'fv-cols fv-act' });
    d.touch = go;
    const o = fl.o, A = F.apps[app];
    const inputs = (o.takes || []).filter((x) => 'element' in x).map((x) => x.element), presses = (o.takes || []).filter((x) => 'press' in x).map((x) => x.press);
    const label_of = (id) => element_of(app, o.page, id).label || (asked_in(o, id) || { a: {} }).a.label || id;
    const left = el('div', { class: 'fv-col' }), right = el('div', { class: 'fv-col' });
    if (no_press(o)) left.append(fld('Runs when', el('span', { class: 'fv-chip', k: 'a.runs', text: 'each time it starts' }), start_words(app, o)));
    else left.append(fld('Runs when', runs_when(fl, app, d, presses, label_of, go)));
    left.append(said_at(app, fl, 'do:' + (was || d.id), ['starts on a', 'shut until', 'press of']));
    const seg = el('div', { class: 'fv-seg fv-kinds', role: 'group', 'aria-label': 'Step' }, el('span', { class: 'fv-lab', text: 'Step' }));
    // (the four of the agreed screen and custom code in the row; the rarer three behind More…, shown once pressed or chosen)
    const rare = new Set(['set', 'again', 'go', 'frame']), more = d.more || rare.has(d.kind);
    for (const [k, w] of ACT_KINDS) if (more || !rare.has(k)) seg.append(button(w, () => {
      if (d.kind === k) return;
      d.kind = k;
      if (was === null && !d.id_typed) d.id = k === 'custom' ? (String(d.custom || '').split('.')[1] || '') : action_id(fl, k);
      if (k === 'again' && d.again === null) d.again = [];
      go(); later();
    }, { k: 'a.kind.' + k, class: d.kind === k ? 'on' : '', 'aria-pressed': d.kind === k ? 'true' : 'false' }));
    if (!more) seg.append(button('More…', () => { d.more = true; later(); }, { k: 'a.kind.more', title: 'Set a value · Ask again · Go to a page · The frame\'s handler', 'aria-expanded': 'false' }));
    left.append(seg);
    const k = d.kind || 'custom';
    if (k === 'custom') {
      // (Written as: a Crow function, `custom: file.function`, or a notebook, `custom: NAME` of notebooks/)
      const nb = d.as === 'notebook';
      const how = el('div', { class: 'fv-seg', role: 'group', 'aria-label': 'Written as' }, el('span', { class: 'fv-lab', text: 'Written as' }));
      for (const [w, words] of [['function', 'A Crow function'], ['notebook', 'A notebook']]) how.append(button(words, () => {
        if (d.as === w) return;
        d.as = w;
        if (w === 'notebook') { d.with = d.with.filter((x) => inputs.includes(x)); d.custom = String(d.custom || '').split('.')[0]; }
        if (was === null && !d.id_typed) d.id = w === 'notebook' ? d.custom : (String(d.custom || '').split('.')[1] || '');
        go(); later();
      }, { k: 'a.as.' + w, class: d.as === w ? 'on' : '', 'aria-pressed': d.as === w ? 'true' : 'false' }));
      left.append(how);
      if (nb) left.append(fld('Notebook', text('a.custom', d.custom, (v) => { d.custom = v; if (was === null && !d.id_typed) d.id = v; go(); later(); }, { placeholder: 'name' }), 'notebooks/NAME.co, a notebook of Myna\'s Code page'));
      else left.append(fld('Custom code', text('a.custom', d.custom, (v) => { d.custom = v; if (was === null && !d.id_typed) d.id = (v.split('.')[1] || ''); go(); later(); }, { placeholder: 'file.function' }), 'a Crow function, as session.start'));
      left.append(fld('Id', text('a.id', d.id, (v) => { d.id = v; d.id_typed = true; go(); soft(); }), 'the action\'s own id (its ' + (nb ? 'notebook' : 'function') + '\'s name unless said)'));
      left.append(fld('Label', text('a.label', d.label, (v) => { d.label = v; go(); soft(); }), nb ? 'empty: Notebook NAME' : 'empty: file.function'));
      // (a function is handed inputs and the outputs the flow takes; a notebook inputs alone)
      const handable = nb ? inputs : code_handable(o, null);
      left.append(el('div', { class: 'fv-field top' }, el('span', { class: 'fv-lab', text: 'Handed' }), ordered('a.with', handable, d.with, (n) => { d.with = n; go(); later(); })));
      if (nb) {
        const tables = A.desc.tables || [];
        left.append(fld('Keeps its answer as', pick('a.keeps', [['', 'a table…']].concat(tables.map((t) => [t.id, t.id + (t.filled_by === 'notebooks/' + d.custom + '.co' ? '' : '  (filled by ' + (t.filled_by || 'nothing said') + ')')])), d.keeps, (v) => { d.keeps = v; if (!d.again_touched) d.again = null; go(); later(); }), 'a table of data.yaml, filled-by: notebooks/' + (d.custom || 'NAME') + '.co'));
        // (what it keeps, given as an output: the table, each key's latest row, of the columns it lists)
        left.append(fld('Gives', text('a.gives', d.gives, (v) => { d.gives = v; go(); later(); }), 'empty: it gives nothing; else the output\'s name, rows of the table it keeps, which another flow may take'));
        if (d.gives) {
          left.append(fld('Reach', pick('a.reach', REACHES, d.reach, (v) => { d.reach = v; go(); soft(); })));
          left.append(fld('Its columns', text('a.columns', d.columns, (v) => { d.columns = v; go(); soft(); }), 'with commas: those of ' + (d.keeps || 'the table') + ' it gives (empty: every one)'));
        }
        left.append(said_at(app, fl, 'do:' + (was || d.id), [' gives ', 'the table it keeps']));
      } else {
        left.append(fld('Gives', text('a.gives', d.gives, (v) => { d.gives = v; go(); soft(); }), 'the output\'s name'));
        left.append(fld('Shape', pick('a.shape', SHAPES, d.shape, (v) => { d.shape = v; go(); soft(); })));
        left.append(fld('Reach', pick('a.reach', REACHES, d.reach, (v) => { d.reach = v; go(); soft(); })));
        left.append(fld('Its columns', text('a.columns', d.columns, (v) => { d.columns = v; go(); soft(); }), 'with commas: day, mode, …'));
        if (scheduled(o)) left.append(fld('Writes', pick('a.writes', [['', 'no table…']].concat(writable(app).map((t) => [t.id, t.id])), d.writes, (v) => { d.writes = v; go(); later(); }), 'the table a run writes: a table data.yaml marks writes: true'));
      }
      if (!nb) left.append(fills_part(fl, app, d, page_inputs_taken(o).concat((o.takes || []).filter((x) => 'row' in x).map((x) => x.row)), label_of, go));
      if (!nb) {
        // (the row it acts on: its button shut until one is picked)
        const rowed = (o.takes || []).filter((x) => picked_in(x) !== undefined).map(picked_in);
        right.append(fld('Row', pick('a.code.row', [['', 'none: it acts on no row picked']].concat(rowed.map((r) => [r, 'The row picked in ' + (element_of(app, o.page, r).label || r)])), d.code_row, (v) => { d.code_row = v; go(); later(); }), 'its button is shut until a row is picked'));
        right.append(said_at(app, fl, 'do:' + (was || d.id), ['names its row by']));
        right.append(el('div', { class: 'fv-field' }, el('span', { class: 'fv-lab', text: 'Signs in' }), tick('a.signs', 'as the one row it answers (id, name, role)', d.signs_in, (v) => { d.signs_in = v; go(); later(); }, 'Sign the reader in as the row its code answers')));
        right.append(said_at(app, fl, 'do:' + (was || d.id), ['signs the reader in']));
      }
      right.append(afterwards_part(fl, app, d, was, go, nb ? d.keeps : d.writes, !nb));
      box.append(left);
      right.append(code_part(fl, app, d, was, handable));
      box.append(right);
      box.append(fault_line(d));
      return box;
    }
    const qs = page_questions(app, o.page);
    const q_ticks = (chosen, change, name) => {
      const list = el('div', { class: 'fv-list' });
      for (const q of qs) {
        const over = (q.query || {}).table || '';
        list.append(tick('a.again.' + q.id, ask_label(q) + (ON_TABLE.has(k) && over !== d.table ? ' (over ' + over + ')' : ''), chosen.includes(q.id), (v) => change(v ? qs.map((x) => x.id).filter((x) => x === q.id || chosen.includes(x)) : chosen.filter((x) => x !== q.id)), name(q)));
      }
      if (!qs.length) list.append(el('span', { class: 'fv-hint', text: '(no flow of this page asks a question yet)' }));
      return list;
    };
    if (LAYERS.has(k)) layer_part(fl, app, d, was, left, right, go);
    else if (ON_TABLE.has(k)) {
      const tables = writable(app), t = table_of(app, d.table);
      if (!tables.length) left.append(el('p', { class: 'fv-said bad', text: 'data.yaml marks no table writes: true, so no action may write one' }));
      left.append(fld('Table', pick('a.table', tables.map((x) => [x.id, x.id]), d.table, (v) => { d.table = v; d.puts = []; d.row = ''; if (!d.again_touched) d.again = null; go(); later(); }), 'a table data.yaml marks writes: true'));
      if (k !== 'remove' && t) left.append(puts_part(app, fl, d, t, k, inputs.concat(layer_parts(o).filter((x) => x.type !== 'button').map((x) => x.id)), label_of, go));
      // (Row: the table of the page whose row picked names the row; one there is shown as the screen's chip)
      if (k !== 'write') {
        const cands = row_tables(app, o.page, d.table);
        if (!cands.some((e) => e.id === d.row)) d.row = cands.length ? cands[0].id : '';
        let row;
        if (!cands.length) row = el('span', { class: 'fv-said bad', text: 'no table of ' + (((page_of(app, o.page) || {}).meta || {}).label || o.page) + ' shows rows of ' + (d.table || 'a table') + ' yet: a Table component reading a question over it picks the row' });
        else if (cands.length === 1) row = el('span', { class: 'fv-chip fv-rowchip', k: 'a.row', text: 'The row picked ' }, el('span', { text: 'in ' + (cands[0].label || cands[0].id) }));
        else row = pick('a.row', cands.map((e) => [e.id, 'The row picked in ' + (e.label || e.id)]), d.row, (v) => { d.row = v; go(); later(); });
        right.append(el('div', { class: 'fv-field' }, el('span', { class: 'fv-lab', text: 'Row' }), row, el('span', { class: 'fv-hint', text: takes_row(o, d.row) || !d.row ? '' : 'the flow takes this row once the action is ' + (was === null ? 'added' : 'kept') })));
      }
      // (Asks first: only where the button's component asks first, by the kit's manifest)
      const btype = element_of(app, o.page, d.press).type || 'button';
      if (asks_first_ok(app, btype)) {
        const words = text('a.ask.words', d.question, (v) => { d.question = v; go(); soft(); }, { 'aria-label': 'What it asks', disabled: !d.ask, placeholder: { write: 'Write this row?', change: 'Change this row?', remove: 'Remove this row?' }[k] });
        right.append(el('div', { class: 'fv-field' }, el('span', { class: 'fv-lab', text: 'Asks first' }),
          el('span', { class: 'fv-line-row' }, tick('a.ask', '', d.ask, (v) => { d.ask = v; if (v && !d.question) d.question = { write: 'Write this row?', change: 'Change this row?', remove: 'Remove this row?' }[k]; go(); later(); }, 'Ask before ' + { write: 'writing', change: 'changing', remove: 'removing' }[k]), words)));
      } else right.append(el('div', { class: 'fv-field' }, el('span', { class: 'fv-lab', text: 'Asks first' }), el('span', { class: 'fv-hint', text: 'its button\'s component cannot ask first (no asks-first in the kit\'s manifest)' })));
      // (Afterwards: the questions asked again, the page's over the table ticked where none is chosen, and what it empties)
      if (d.again === null) d.again = qs.filter((q) => (q.query || {}).table === d.table).map((q) => q.id);
      const asked = qs.filter((q) => d.again.includes(q.id)).map((q) => ask_label(q));
      const after = el('div', { class: 'fv-list' }, el('span', { class: 'fv-after', text: asked.length ? (d.table || 'the table') + ' has changed, so ' + and_words(asked) + (asked.length === 1 ? ' is' : ' are') + ' asked again' : (d.table || 'the table') + ' has changed; no question is asked again' }));
      after.append(q_ticks(d.again, (n) => { d.again = n; d.again_touched = true; go(); later(); }, (q) => 'Ask ' + ask_label(q) + ' again'));
      const emptied = inputs.concat((o.takes || []).filter((x) => picked_in(x) !== undefined).map(picked_in));
      if (emptied.length) {
        after.append(el('span', { class: 'fv-hint', text: 'then empties' }));
        for (const i of emptied) after.append(tick('a.clears.' + i, label_of(i), d.clears.includes(i), (v) => { d.clears = cleared_now(d.clears, i, v); go(); later(); }, 'Empty ' + label_of(i) + ' once it is done'));
      }
      after.append(done_line(app, fl, d, was, go));
      right.append(el('div', { class: 'fv-field top' }, el('span', { class: 'fv-lab', text: 'Afterwards' }), after));
    } else if (k === 'frame') {
      // (the frame's own handler, handed one input: Myna's workbench round every page)
      left.append(fld('Handler', pick('a.frame', [['', 'a handler…']].concat(FRAME_HANDLERS.map((h) => [h, h + ' (' + FRAME_WORDS[h] + ')'])).concat(d.handler && !FRAME_HANDLERS.includes(d.handler) ? [[d.handler, d.handler]] : []), d.handler, (v) => { d.handler = v; if (was === null && !d.id_typed) d.id = v.replace(/_/g, '-'); go(); later(); }), 'the frame\'s own handler it runs'));
      left.append(el('div', { class: 'fv-field top' }, el('span', { class: 'fv-lab', text: 'Handed' }), ordered('a.with', page_inputs_taken(o), d.with, (n) => { d.with = n; go(); later(); })));
      left.append(said_at(app, fl, 'do:' + (was || d.id), ['the frame']));
      right.append(afterwards_part(fl, app, d, was, go, '', true));
    } else if (k === 'set') {
      const page_inputs = (((page_of(app, o.page) || {}).body || {}).elements || []).filter((e) => e && e.id && INPUT_TYPES.has(e.type));
      // (a timer's set: an input, or a value the flow gives to the page, named here)
      if (timed(o)) left.append(fld('Value', text('a.set', d.target, (v) => { d.target = v; go(); later(); }), 'a value it gives the page (one value), or an input\'s id'));
      else left.append(fld('Input', pick('a.set', [['', 'an input…']].concat(page_inputs.map((e) => [e.id, e.label + ' (' + e.id + ')'])), d.target, (v) => { d.target = v; go(); later(); }), 'the input it sets'));
      const how = el('div', { class: 'fv-seg', role: 'group', 'aria-label': 'It is given' }, el('span', { class: 'fv-lab', text: 'To' }));
      for (const [w, words] of [['value', 'A value'], ['input', 'Another input']].concat(timed(o) ? [['count', 'Counts up']] : [])) how.append(button(words, () => { d.set_how = w; go(); later(); }, { k: 'a.set.how.' + w, class: d.set_how === w ? 'on' : '', 'aria-pressed': d.set_how === w ? 'true' : 'false' }));
      left.append(how);
      if (d.set_how === 'count') left.append(el('div', { class: 'fv-line-row' }, fld('From', num('a.set.from', d.from, (v) => { d.from = v; go(); soft(); }), 'its first value'), fld('By', num('a.set.by', d.by, (v) => { d.by = v; go(); soft(); }), 'added each run')));
      else if (d.set_how === 'input') left.append(fld('Its value', pick('a.set.is', [['', 'an input…']].concat(inputs.filter((x) => x !== d.target).map((x) => [x, label_of(x) + ' (the input)'])), d.set_is, (v) => { d.set_is = v; go(); later(); }), 'an input this flow takes'));
      else left.append(fld('Its value', text('a.set.value', d.set_value, (v) => { d.set_value = v; go(); soft(); }), 'typed; empty empties it'));
      right.append(el('div', { class: 'fv-field top' }, el('span', { class: 'fv-lab', text: 'Afterwards' }), done_line(app, fl, d, was, go)));
    } else if (k === 'again') {
      if (d.again === null) d.again = [];
      left.append(el('div', { class: 'fv-field top' }, el('span', { class: 'fv-lab', text: 'Asks again' }), q_ticks(d.again, (n) => { d.again = n; go(); later(); }, (q) => 'Ask ' + ask_label(q) + ' again')));
      right.append(el('div', { class: 'fv-field top' }, el('span', { class: 'fv-lab', text: 'Afterwards' }), done_line(app, fl, d, was, go)));
    } else if (k === 'go') {
      go_part(fl, app, d, was, go, left, right, label_of);
    }
    left.append(fld('Label', text('a.label', d.label, (v) => { d.label = v; go(); soft(); }), 'its card\'s words (empty: what it is)'));
    left.append(fld('Id', text('a.id', d.id, (v) => { d.id = v; d.id_typed = true; go(); soft(); }), 'the action\'s own id'));
    box.append(left, right, fault_line(d));
    void A;
    return box;
  }
  // (custom code's answer filling inputs, `fills:`: each input the flow takes given a column of the one
  // row the function answers, a fault said at its line, as the reader says it)
  // (text as it is, a yes-no from 'true', a whole number from its text; and the row picked in a table
  // the flow takes as a row, by the column's key)
  const HOLDS_FILLED = new Set(['text', 'yes-no', 'whole', '']);
  function fill_faults(fl, app, d) {
    const o = fl.o, out = {}, taken = page_inputs_taken(o);
    const cols = String(d.columns || '').split(',').map((c) => c.trim()).filter(Boolean);
    (d.fills || []).forEach((f, i) => {
      const e = element_of(app, o.page, f.input), holds = (part_of(app, e.type) || {}).holds || '';
      if (!f.input) out[i] = 'choose the input it fills';
      // (a name of the address that holds a value is filled as an input: the one cell custom code gives)
      else if (!e.type && (o.takes || []).some((t) => t.address === f.input && t.holds)) { if (!f.column) out[i] = 'choose the column whose value fills ' + f.input; }
      else if (e.type && picks_row(app, e.type)) { if (!takes_row(o, f.input)) out[i] = 'it fills the row picked in ' + f.input + ', which the flow does not take as a row'; else if (!f.column) out[i] = 'choose the column whose value picks the row'; }
      else if (secret(app, o.page, f.input)) out[i] = 'it fills ' + f.input + ', a password: nothing puts a password back';
      else if (!e.type || !INPUT_TYPES.has(e.type)) out[i] = f.input + ' is no input of the page';
      else if (!taken.includes(f.input)) out[i] = 'the flow does not take ' + f.input;
      else if (!HOLDS_FILLED.has(holds)) out[i] = (e.label || f.input) + ' holds ' + holds + ': custom code fills text, yes or no and whole numbers';
      else if (!f.column) out[i] = 'choose the column ' + (e.label || f.input) + ' is given';
      else if (cols.length && !cols.includes(f.column)) out[i] = (d.gives || 'its output') + ' does not list ' + f.column + ' among its columns';
    });
    if ((d.fills || []).length && d.shape !== 'row' && !('shape' in out)) out.shape = 'it fills inputs from ' + (d.gives || 'its output') + ', which is not one row: its shape is one row';
    if ((d.fills || []).length && !d.gives) out.gives = 'it fills inputs from what it gives: name its output';
    return out;
  }
  function fills_part(fl, app, d, inputs, label_of, go) {
    const box = el('div', { class: 'fv-list fv-fills', k: 'a.fills' }), faults = fill_faults(fl, app, d);
    const cols = String(d.columns || '').split(',').map((c) => c.trim()).filter(Boolean);
    box.append(el('span', { class: 'fv-hint', text: d.fills.length ? 'its answer\'s one row puts back' : 'its answer fills no input' }));
    d.fills.forEach((f, i) => {
      const column = cols.length ? pick('a.fill.' + i + '.column', [['', 'a column…']].concat(cols.map((c) => [c, c])), f.column, (v) => { f.column = v; go(); later(); }, { 'aria-label': 'The column fill ' + (i + 1) + ' takes' })
        : text('a.fill.' + i + '.column', f.column, (v) => { f.column = v; go(); later(); }, { 'aria-label': 'The column fill ' + (i + 1) + ' takes', placeholder: 'a column' });
      box.append(el('div', { class: 'fv-line-row fv-fill' },
        pick('a.fill.' + i + '.input', [['', 'an input…']].concat(inputs.map((x) => [x, label_of(x)])), f.input, (v) => { f.input = v; go(); later(); }, { 'aria-label': 'The input fill ' + (i + 1) + ' puts back' }),
        el('span', { class: 'fv-hint', text: 'gets' }), column,
        button('×', () => { d.fills.splice(i, 1); go(); later(); }, { class: 'fv-x', 'aria-label': 'Take fill ' + (i + 1) + ' out', k: 'a.fill.' + i + '.x' })));
      if (faults[i]) box.append(el('p', { class: 'fv-said bad', k: 'a.fill.' + i + '.fault', role: 'status', text: faults[i] }));
    });
    const free = inputs.filter((x) => !d.fills.some((f) => f.input === x));
    box.append(button('+ Fill an input', () => { d.fills.push({ input: free[0] || '', column: cols.find((c) => !d.fills.some((f) => f.column === c)) || '' }); go(); later(); }, { k: 'a.fill.add', disabled: !inputs.length }));
    for (const k of ['shape', 'gives']) if (faults[k]) box.append(el('p', { class: 'fv-said bad', role: 'status', text: faults[k] }));
    return el('div', { class: 'fv-field top' }, el('span', { class: 'fv-lab', text: 'Fills' }), box);
  }
  // (a write's or a change's columns: what fills each, one line a column; a fault said at its column)
  function puts_part(app, fl, d, t, k, inputs, label_of, go) {
    const box = el('div', { class: 'fv-list fv-puts' }), faults = put_faults(d, t, k);
    const cols = t.columns.filter((c) => k === 'write' || !t.key.includes(c.id));
    const order = d.puts.map((p) => p.column).filter((c) => cols.some((x) => x.id === c)).concat(cols.map((c) => c.id).filter((c) => !d.puts.some((p) => p.column === c)));
    for (const id of order) {
      const c = cols.find((x) => x.id === id), p = d.puts.find((x) => x.column === id), key = t.key.includes(id);
      const how = !p ? '' : p.how === 'in' ? 'in:' + p.is : p.how;
      const opts = [['', 'nothing']].concat(key && c.kind === 'whole' && k === 'write' ? [['next', 'numbered next']] : []).concat(inputs.map((i) => ['in:' + i, label_of(i) + ' (the input)'])).concat([['value', 'a fixed value…']]);
      const line = el('div', { class: 'fv-line-row fv-put' + (faults[id] ? ' bad' : '') });
      const n = d.puts.indexOf(p);
      line.append(el('span', { class: 'fv-n', text: p ? String(n + 1) : '' }), el('code', { text: id }), el('span', { class: 'fv-hint', text: [c.kind, key ? 'key' : '', c.needed ? 'needed' : ''].filter(Boolean).join(', ') }));
      line.append(pick('a.col.' + id, opts, how, (v) => {
        const at = d.puts.findIndex((x) => x.column === id);
        if (!v) { if (at >= 0) d.puts.splice(at, 1); }
        else {
          const nw = { column: id, how: v.startsWith('in:') ? 'in' : v, is: v.startsWith('in:') ? v.slice(3) : '', value: at >= 0 ? d.puts[at].value : '' };
          if (at >= 0) d.puts[at] = nw; else d.puts.push(nw);
        }
        go(); later();
      }, { 'aria-label': 'What fills ' + id }));
      if (p && p.how === 'value') line.append(text('a.col.' + id + '.value', p.value, (v) => { p.value = v; go(); later(); }, { 'aria-label': 'The value of ' + id }));
      if (faults[id]) line.append(el('span', { class: 'fv-said bad', role: 'status', text: faults[id] }));
      box.append(line);
    }
    return el('div', { class: 'fv-field top' }, el('span', { class: 'fv-lab', text: k === 'write' ? 'Columns' : 'Changes' }), box);
  }
  // what is wrong with a write's or a change's columns, by column ('' nothing): the checker's faults, said where they are
  function put_faults(d, t, k) {
    const out = {};
    for (const c of t.columns) {
      const p = d.puts.find((x) => x.column === c.id), key = t.key.includes(c.id);
      if (p && p.how === 'value' && ['whole', 'number', 'money'].includes(c.kind) && !/^-?\d+(\.\d+)?$/.test(String(p.value).trim())) out[c.id] = 'a value of ' + c.id + ' is a number';
      else if (p && p.how === 'value' && c.kind === 'whole' && !/^-?\d+$/.test(String(p.value).trim())) out[c.id] = 'a value of ' + c.id + ' is a whole number';
      else if (k !== 'write') continue;
      else if (!p && key) out[c.id] = 'a new row gives every key column: ' + c.id + ' is its key';
      else if (!p && c.needed) out[c.id] = 'needed: a row of ' + t.id + ' needs its ' + c.id;
      else if (p && c.needed && p.how === 'value' && !String(p.value).trim() && (c.kind === 'text' || c.kind === 'date')) out[c.id] = 'needed: a row of ' + t.id + ' needs its ' + c.id + ', and an empty value is none';
    }
    return out;
  }
  // ---- an action that opens a dialog or a drawer (screen 13): its form, its draft, made true ----

  // (Runs when: a button the flow takes, or, for an action that is not a dialog's own, a button of one of
  // the flow's dialogs that does nothing else next: "Save is pressed, in How many are left?")
  function runs_when(fl, app, d, presses, label_of, go) {
    const o = fl.o, opts = [['', 'a button…']].concat(presses.map((p) => [p, label_of(p) + ' is pressed']));
    if (!LAYERS.has(d.kind)) {
      const mine = new Set((o.does || []).map((x) => x.id));
      for (const x of o.does || []) {
        if (!LAYERS.has(verb_of(x))) continue;
        const title = element_of(app, o.page, layer_el(x)).label || layer_el(x);
        for (const b of layer_buttons(x)) if (b.id === d.runs_on || !mine.has(b.then)) opts.push(['on:' + b.id, (b.label || b.id) + ' is pressed, in ' + title]);
      }
    }
    // (or a change of an input the flow takes: a choice made in a select, tabs or a radio, a tick)
    if (!LAYERS.has(d.kind)) for (const i of page_inputs_taken(o)) if (element_of(app, o.page, i).type) opts.push(['change:' + i, (element_of(app, o.page, i).label || i) + ' changes']);
    const now = !LAYERS.has(d.kind) && d.runs_on ? 'on:' + d.runs_on : d.change ? 'change:' + d.change : d.press;
    return pick('a.press', opts, now, (v) => {
      d.change = '';
      if (v.startsWith('on:')) { d.runs_on = v.slice(3); d.press = ''; } else if (v.startsWith('change:')) { d.runs_on = ''; d.press = ''; d.change = v.slice(7); } else { d.runs_on = ''; d.press = v; }
      go(); later();
    });
  }
  // (an action's draft, with the dialog's button that runs it, and a dialog's own parts)
  function layer_draft(fl, app, d, x) {
    const o = fl.o, k = verb_of(d), A = F.apps[app];
    x.runs_on = runs_on(o, x.id);
    if (!LAYERS.has(k)) return x;
    x.layer = layer_el(d); x.layer_typed = true;
    x.title = element_of(app, o.page, x.layer).label || '';
    x.asked = layer_asked(d).map((a) => ({ label: a.label, kind: a.kind || 'whole', from: a.from, to: a.to, test: A.inputs[a.id] === undefined ? '' : String(A.inputs[a.id]) }));
    x.buttons = layer_buttons(d).map((b) => ({ label: b.label, then: b.then }));
    x.reads = (d.shows || []).map(String);
    return x;
  }
  // (a free id for the dialog's element: the button's that opens it, then what it is: things-recount-dialog)
  function free_layer(app, fl, d) {
    const base = (d.press || fl.o.id) + '-' + d.kind;
    let x = base;
    for (let n = 2; st.ix.by.get(app + '.' + x); n++) x = base + '-' + n;
    return x;
  }
  // (a bound in words: "0 to the row's count")
  const bound_words = (a) => {
    if (a.kind !== 'whole' || (a.from === '' && a.to === '')) return '';
    const w = (b) => (/^-?\d+$/.test(String(b)) ? String(b) : 'the row\'s ' + b);
    return a.from !== '' && a.to !== '' ? w(a.from) + ' to ' + w(a.to) : a.from !== '' ? 'at least ' + w(a.from) : 'at most ' + w(a.to);
  };
  // (what is wrong with a dialog's form, '' nothing: the checker's faults, said before it is written)
  function layer_fault(d, cols) {
    if (!d.title) return 'it needs a title: the words over the ' + d.kind;
    for (const [i, a] of (d.kind === 'dialog' ? d.asked : []).entries()) {
      if (!a.label) return 'question ' + (i + 1) + ' needs its words';
      for (const b of [a.from, a.to]) if (b !== '' && a.kind === 'whole' && !/^-?\d+$/.test(String(b)) && !cols.includes(b)) return a.label + ' is bounded by ' + b + ', which the row picked lacks' + (cols.length ? ' (it has ' + cols.join(', ') + ')' : ' (it is handed no row)');
    }
    for (const [i, b] of d.buttons.entries()) if (!b.label) return 'button ' + (i + 1) + ' needs its words';
    if (!d.buttons.some((b) => b.then === 'close')) return 'it needs a way to close: a button that does nothing next (Cancel)';
    return '';
  }

  // the form's part for a dialog or a drawer: its title and element, what it is handed (the row picked)
  // and shows, what it asks (a dialog: each with its kind and bounds), its buttons and what each does next
  function layer_part(fl, app, d, was, left, right, go) {
    const o = fl.o, k = d.kind;
    d.asked = d.asked || []; d.buttons = d.buttons || []; d.reads = d.reads || [];
    if (!d.layer_typed) d.layer = free_layer(app, fl, d);
    left.append(fld('Its title', text('a.title', d.title, (v) => { d.title = v; go(); later(); }, { placeholder: k === 'dialog' ? 'How many are left?' : 'The thing' }), 'the words over it'));
    left.append(fld('Its element', text('a.layer', d.layer, (v) => { d.layer = v; d.layer_typed = true; go(); later(); }), 'the ' + k + ' on the page; what it holds is numbered after it'));
    // (It hands in: the row picked in a table of the page, shown as the screen's chip)
    const cands = row_tables(app, o.page, '');
    if (!cands.some((e) => e.id === d.row)) d.row = cands.length ? cands[0].id : '';
    let row;
    if (!cands.length) row = el('span', { class: 'fv-hint', text: 'nothing: no table of this page picks a row yet' });
    else if (cands.length === 1) row = el('span', { class: 'fv-chip fv-rowchip', k: 'a.row', text: 'The row picked ' }, el('span', { text: 'in ' + (cands[0].label || cands[0].id) }));
    else row = pick('a.row', cands.map((e) => [e.id, 'The row picked in ' + (e.label || e.id)]), d.row, (v) => { d.row = v; d.reads = []; go(); later(); });
    left.append(el('div', { class: 'fv-field' }, el('span', { class: 'fv-lab', text: 'It hands in' }), row));
    const cols = d.row ? row_columns(app, d.row) : [];
    if (cols.length) {
      const list = el('div', { class: 'fv-line-row fv-shows' });
      for (const c of cols) list.append(tick('a.shows.' + c, c, d.reads.includes(c), (v) => { d.reads = cols.filter((x) => (x === c ? v : d.reads.includes(x))); go(); later(); }, 'Show ' + c));
      left.append(el('div', { class: 'fv-field top' }, el('span', { class: 'fv-lab', text: k === 'drawer' ? 'It shows, read only' : 'It shows' }), list));
    }
    // (It asks: a dialog's questions, each an input of its own; a drawer asks nothing)
    const asks = el('div', { class: 'fv-list fv-asks' });
    if (k === 'drawer') asks.append(el('span', { class: 'fv-hint', text: 'nothing: a drawer shows the row it is handed, read only (a dialog asks)' }));
    else {
      d.asked.forEach((a, i) => {
        const n = 'a.asks.' + i, line = el('div', { class: 'fv-line-row fv-ask' });
        const bad = (b) => b !== '' && !/^-?\d+$/.test(String(b)) && !cols.includes(b);
        line.append(el('span', { class: 'fv-n', text: String(i + 1) }),
          text(n + '.label', a.label, (v) => { a.label = v; go(); later(); }, { 'aria-label': 'What question ' + (i + 1) + ' asks', placeholder: 'Left' }),
          pick(n + '.kind', [['whole', 'a whole number'], ['text', 'text']], a.kind, (v) => { a.kind = v; if (v !== 'whole') { a.from = ''; a.to = ''; } go(); later(); }, { 'aria-label': 'Its kind' }));
        if (a.kind === 'whole') line.append(
          text(n + '.from', a.from, (v) => { a.from = v; go(); later(); }, { 'aria-label': 'At least: a number, or a column of the row', placeholder: '1', class: bad(a.from) ? 'bad' : null }),
          el('span', { class: 'fv-hint', text: 'to' }),
          text(n + '.to', a.to, (v) => { a.to = v; go(); later(); }, { 'aria-label': 'At most: a number, or a column of the row', placeholder: cols[cols.length - 1] || '10', class: bad(a.to) ? 'bad' : null }));
        line.append(el('span', { class: 'fv-hint', text: 'a test enters' }), text(n + '.test', a.test, (v) => { a.test = v; go(); soft(); }, { 'aria-label': 'What a test enters', placeholder: 'test' }),
          button('×', () => { d.asked.splice(i, 1); go(); later(); }, { k: n + '.drop', title: 'Take it out', 'aria-label': 'Take out question ' + (i + 1) }));
        const said = [el('code', { text: d.layer + '-' + (i + 1) })];
        const bw = bound_words(a);
        if (bw) said.push(el('span', { text: ' · ' + bw }));
        line.append(el('span', { class: 'fv-hint fv-asked' }, ...said));
        asks.append(line);
      });
      asks.append(button('+ Add a question', () => { d.asked.push({ label: '', kind: 'whole', from: '', to: '', test: '' }); go(); later(); }, { k: 'a.asks.add' }));
    }
    right.append(el('div', { class: 'fv-field top' }, el('span', { class: 'fv-lab', text: 'It asks' }), asks));
    // (its buttons: each one's words, and what it does next: an action of the flow, or nothing, the dialog closing)
    const acts = (o.does || []).filter((x) => x.id !== was && !LAYERS.has(verb_of(x)) && verb_of(x) !== 'go');
    const btns = el('div', { class: 'fv-list fv-buttons' }), first = k === 'dialog' ? d.asked.length : 0;
    d.buttons.forEach((b, i) => {
      const n = 'a.buttons.' + i, line = el('div', { class: 'fv-line-row fv-lbutton' });
      const opts = [['close', 'nothing: it closes'], ['', 'the action made next…']].concat(acts.map((x) => [x.id, step_label(x) + ', then it closes']));
      if (b.then && !opts.some((x) => x[0] === b.then)) opts.push([b.then, b.then + ' (no action of the flow)']);
      line.append(el('span', { class: 'fv-n', text: String(i + 1) }),
        text(n + '.label', b.label, (v) => { b.label = v; go(); later(); }, { 'aria-label': 'Button ' + (i + 1) + '\'s words', placeholder: i ? 'Cancel' : 'Save' }),
        pick(n + '.then', opts, b.then, (v) => { b.then = v; go(); later(); }, { 'aria-label': 'What ' + (b.label || 'button ' + (i + 1)) + ' does next' }),
        button('×', () => { d.buttons.splice(i, 1); go(); later(); }, { k: n + '.drop', title: 'Take it out', 'aria-label': 'Take out button ' + (i + 1) }),
        el('span', { class: 'fv-hint fv-asked' }, el('code', { text: d.layer + '-' + (first + i + 1) })));
      btns.append(line);
    });
    btns.append(button('+ Add a button', () => { d.buttons.push({ label: '', then: '' }); go(); later(); }, { k: 'a.buttons.add' }));
    right.append(el('div', { class: 'fv-field top' }, el('span', { class: 'fv-lab', text: 'Its buttons, and what each does next' }), btns));
    const f = layer_fault(d, cols);
    if (f && was === null) right.append(el('p', { class: 'fv-hint fv-layer-said', text: 'Before it is added: ' + f }));
  }

  // a dialog's action made true: in the flow, its element on the page, what a test enters in it
  function commit_layer(fl, app, d, was) {
    const o = fl.o, k = d.kind, A = F.apps[app], ok_id = (x) => /^[A-Za-z][A-Za-z0-9_-]*$/.test(x || '');
    d.asked = d.asked || []; d.buttons = d.buttons || []; d.reads = d.reads || [];
    if (!ok_id(d.id)) return 'it needs an id';
    const does = o.does || (o.does = []);
    if (d.id !== was && does.some((y) => y.id === d.id)) return 'the flow has an action ' + d.id + ' already';
    if (!d.press) return 'choose the button that opens it';
    if (!ok_id(d.layer)) return 'its element\'s id is a letter, then letters, digits, - or _';
    const old = was === null ? null : does.find((y) => y.id === was);
    const old_el = old && LAYERS.has(verb_of(old)) ? layer_el(old) : '';
    if (d.layer !== old_el && st.ix.by.get(app + '.' + d.layer)) return 'the id ' + d.layer + ' is used already in this app';
    const cols = d.row ? row_columns(app, d.row) : [];
    const bad = layer_fault(d, cols) || given_no_more(app, o, old);
    if (bad) return bad;
    const num = (v) => (/^-?\d+(\.\d+)?$/.test(String(v)) ? Number(v) : v);
    const asked = k === 'dialog' ? d.asked : [];
    const x = { id: d.id };
    if (d.label) x.label = d.label;
    x.trigger = { press: d.press };
    x[k] = d.layer;
    if (d.row) x.row = d.row;
    const reads = cols.filter((c) => d.reads.includes(c));
    if (reads.length) x.shows = reads;
    if (asked.length) x.asks = asked.map((a) => { const y = { label: a.label, kind: a.kind }; if (a.kind === 'whole' && a.from !== '') y.from = num(a.from); if (a.kind === 'whole' && a.to !== '') y.to = num(a.to); return y; });
    x.buttons = d.buttons.map((b) => ({ label: b.label, then: b.then }));
    // (its element: the one it had, or a new one at the end of the opening button's section)
    const els = body_of(app, o.page).elements || [];
    const e = old_el ? els.find((y) => y && y.id === old_el) : null;
    if (e) {
      const before = JSON.stringify(e);
      e.type = k; e.label = d.title;
      if (d.layer !== old_el) { e.id = d.layer; rename(app, 'element', old_el, d.layer); }
      if (JSON.stringify(e) !== before) mark(app, page_of(app, o.page).file);
    } else {
      const gs = body_of(app, o.page).groups || [];
      const group = element_of(app, o.page, d.press).group || F.section[app + '::' + o.id] || (gs.length ? gs[gs.length - 1].id : '');
      const ne = { id: d.layer, type: k, label: d.title };
      if (group) ne.group = group;
      put_element(app, o.page, ne);
    }
    // (what a test enters in what it asks: samples/inputs.yaml, by the numbered ids)
    // (in the order they were: a value given again where it was is no change)
    const before = JSON.stringify(A.inputs), keep = Object.assign({}, A.inputs);
    if (old && LAYERS.has(verb_of(old))) for (const a of layer_asked(old)) delete A.inputs[a.id];
    asked.forEach((a, i) => { const id = d.layer + '-' + (i + 1); if (String(a.test || '') !== '') A.inputs[id] = id in keep && String(keep[id]) === String(a.test) ? keep[id] : a.kind === 'whole' ? num(a.test) : a.test; });
    const now = {};
    for (const k of Object.keys(keep)) if (k in A.inputs) now[k] = A.inputs[k];
    for (const k of Object.keys(A.inputs)) if (!(k in now)) now[k] = A.inputs[k];
    A.inputs = now;
    if (JSON.stringify(A.inputs) !== before) mark(app, 'samples/inputs.yaml');
    if (old) does[does.indexOf(old)] = carried(old, x, OWN_LAYER, OWN_DOES); else does.push(x);
    if (d.id !== was && was) for (const y of does) for (const b of y.buttons || []) if (b.then === was) b.then = d.id;
    if (d.row) take_row(o, d.row);
    if (was === null) F.sel = 'do:' + d.id; else if (d.id !== was && F.sel === 'do:' + was) F.sel = 'do:' + d.id;
    mark(app, fl.file);
    return '';
  }
  // (an action a dialog's button runs: that button does it next, and no other button does)
  function wire_button(o, on, id, was) {
    for (const x of o.does || []) {
      if (!LAYERS.has(verb_of(x))) continue;
      const ids = layer_buttons(x).map((b) => b.id);
      (x.buttons || []).forEach((b, i) => {
        if (on && ids[i] === on) b.then = id;
        else if ((id && b.then === id) || (was && b.then === was)) b.then = '';
      });
    }
  }
  // (custom code that gave an output gives it no more: the output goes where nothing else of the flow
  // gives it; why not, where another flow takes it)
  function given_no_more(app, o, old) {
    if (!old || !old.gives) return '';
    if ((o.asks || []).some((a) => a.id === old.gives) || (o.does || []).some((x) => x !== old && x.gives === old.gives)) return '';
    if (takers_of(app, o.id, old.gives).length) return old.gives + ' is taken by another flow: it is given while one takes it';
    o.gives = (o.gives || []).filter((g) => g.id !== old.gives);
    return '';
  }
  // (an action taken out: a button that ran it does nothing named next; a dialog's element, its steps and
  // what a test enters in it go with it)
  function layer_removed(fl, app, id) {
    const o = fl.o, d = (o.does || []).find((x) => x.id === id);
    wire_button(o, '', '', id);
    if (!d || !LAYERS.has(verb_of(d))) return;
    const A = F.apps[app], parts = new Set(layer_parts({ does: [d] }).map((x) => x.id).concat([layer_el(d)]));
    for (const a of layer_asked(d)) if (a.id in A.inputs) { delete A.inputs[a.id]; mark(app, 'samples/inputs.yaml'); }
    o.steps = (o.steps || []).filter((s) => !parts.has(Object.values(s)[0]));
    if (!used_elsewhere(app, fl, layer_el(d))) drop_element(app, o.page, layer_el(d));
  }
  // (a dialog's input card: read here; it is changed in the card of the action that opens the dialog)
  function asked_view(app, fl, hit) {
    const { d, a } = hit, k = verb_of(d), title = element_of(app, fl.o.page, layer_el(d)).label || layer_el(d);
    const bw = bound_words(a);
    const box = el('div', { class: 'fv-sub' });
    box.append(el('p', { text: 'Asked in the ' + k + ' “' + title + '”: ' + (a.kind === 'whole' ? 'a whole number' : 'text') + (bw ? ', ' + bw : '') + '.' }));
    box.append(el('p', { class: 'fv-hint', text: 'What it asks is changed in the card of the action that opens the ' + k + '.' }), button('Open “' + step_label(d) + '”', () => { F.sel = 'do:' + d.id; F.edit = null; draw(); }, { k: 'asked.open' }));
    return box;
  }

  async function read_code(app, file) {
    const key = app + '::' + file;
    F.code[key] = F.code[key] || { reading: true };
    const nb = file.startsWith('nb:'), name = nb ? file.slice(3) : file;
    try { F.code[key] = await (await helper('/flow/code?at=' + F.apps[app].at + '&file=' + encodeURIComponent(name) + (nb ? '&as=notebook' : ''))).json(); }
    catch (e) { F.code[key] = { refused: /has no \/flow\/code/.test(e.message) ? 'this helper cannot read custom code (it was started before /flow/code: start it again)' : e.message }; }
    draw();
  }

  // ---- a card's form, made true in the flow and on the page ----

  // (an item a panel made again: the keys its panel does not own are kept as they were, in their places;
  // x itself is the item, as what follows a commit may change it)
  // (one made another kind of thing keeps no key that says what it was: every kind's keys, `any`, are
  // the panel's then, or the reader would go by the old one's, which it reads first)
  function carried(old, x, owned, any) {
    if (!old) return x;
    if (any && kind_said(old) !== kind_said(x)) owned = any;
    const y = {};
    for (const k of Object.keys(old)) { if (!owned.has(k)) y[k] = old[k]; else if (k in x) y[k] = x[k]; }
    for (const k of Object.keys(x)) if (!(k in y)) y[k] = x[k];
    for (const k of Object.keys(x)) delete x[k];
    return Object.assign(x, y);
  }
  const OWN_ACT = new Set(['id', 'label', 'trigger', 'change', 'remove', 'write', 'row', 'columns', 'ask-first', 'clears', 'again', 'set', 'from', 'by', 'is', 'value', 'go', 'with', 'at', 'frame', 'done']);
  const OWN_CUSTOM = new Set(['id', 'label', 'trigger', 'custom', 'as', 'with', 'row', 'gives', 'fills', 'keeps', 'writes', 'signs-in', 'clears', 'again', 'done']);
  // (what an action or a question is, by the keys that say it)
  const kind_said = (x) => verb_of(x) || (x.query ? 'query' : x.combine ? 'combine' : '');
  // (what starts an action: a press of a button, a change of an input, or nothing where the flow names
  // no press; and what is wrong with it, as the checker says)
  const trigger_made = (o, d) => (no_press(o) ? null : d.change ? { change: d.change } : d.press ? { press: d.press } : null);
  function runs_fault(app, o, d) {
    if (no_press(o)) return '';
    if (!d.press && !d.change && !d.runs_on) return 'choose the button it runs on, or the input whose change starts it';
    if (d.change && secret(app, o.page, d.change)) return 'it starts on a change of ' + d.change + ', a password: it is sent by a press';
    return '';
  }
  // (the inputs a flow takes: the page's elements, and names of the page's address)
  const page_inputs_taken = (o) => (o.takes || []).filter((x) => 'element' in x || 'address' in x).map((x) => x.element || x.address);
  // (what an action may empty once done: the page's inputs it takes, and the rows picked in a table)
  const clearable = (o) => page_inputs_taken(o).concat((o.takes || []).filter((x) => picked_in(x) !== undefined).map(picked_in));
  // (a tick of what it empties: the list in the order it was said, one added at its end)
  const cleared_now = (list, i, v) => (v ? (list.includes(i) ? list : list.concat([i])) : list.filter((x) => x !== i));
  // (the words once done: 20 at most)
  const done_fault = (d) => (d.done && typeof d.done === 'object' ? (!d.done.column ? 'choose the column of its answer the page says once done' : '') : String(d.done || '').trim().split(/\s+/).length > 20 ? 'words once done are 20 at most: a notice says what was done, not why' : '');
  const OWN_LAYER = new Set(['id', 'label', 'trigger', 'dialog', 'drawer', 'row', 'shows', 'asks', 'buttons']);
  const OWN_DOES = new Set([...OWN_ACT, ...OWN_CUSTOM, ...OWN_LAYER]);
  // (a code editor's look: its mode and keys, each where the element said it, a new one at the end)
  function editor_look(e, look) {
    const lk = e.look || {};
    for (const k of ['mode'].concat(EDITOR_KEYS.map(([x]) => x))) { if ((look || {})[k]) lk[k] = look[k]; else delete lk[k]; }
    if (Object.keys(lk).length) e.look = lk; else delete e.look;
  }
  const OWN_SHOW = new Set(['element', 'reads', 'column', 'format', 'tone', 'sort', 'empty', 'columns', 'ends', 'chart', 'tiles', 'cells', 'while', 'tells']);
  const OWN_ASK = new Set(['id', 'label', 'query', 'runs', 'again']);
  const OWN_CASK = new Set(['id', 'label', 'custom', 'with', 'columns', 'more', 'key', 'fresh', 'again']);
  const OWN_ASKS = new Set([...OWN_ASK, ...OWN_CASK]);
  const OWN_MIX = new Set(['id', 'label', 'combine']);
  const OWN_OVER = new Set(['id', 'label', 'query']);
  function commit(fl, app, kind, d, was) {
    const o = fl.o, file = fl.file, A = F.apps[app];
    const ok_id = (x) => /^[A-Za-z][A-Za-z0-9_-]*$/.test(x || '');
    const taken = (x) => x !== was && !!st.ix.by.get(app + '.' + x);
    if (kind === 'input' && was === null && d.from === 'address') {
      // (a name of the page's address, which no control holds: the route names it, :NAME)
      if (!d.take) return 'choose the name of its address';
      if ((o.takes || []).some((t) => t.address === d.take || t.element === d.take)) return 'the flow takes ' + d.take + ' already';
      // (or a key of its query, which holds text or a list)
      const held_ = !address_names(app, fl).includes(d.take);
      if (held_ && !ok_id(d.take)) return 'its name is a letter, then letters, digits, - or _';
      if (held_ && !HOLDS.includes(d.holds)) return 'say what it holds: text or a list';
      (o.takes || (o.takes = [])).push(held_ ? { address: d.take, holds: d.holds } : { address: d.take });
      F.sel = 'in:' + d.take;
      mark(app, file);
      return '';
    }
    if (kind === 'input' && was === null && d.from === 'row') {
      // (the row a reader picks in a table of the page, taken where the flow takes its inputs)
      if (!d.take) return 'choose the table whose row it takes';
      if ((o.takes || []).some((t) => picked_in(t) === d.take || t.element === d.take)) return 'the flow takes ' + d.take + ' already';
      (o.takes || (o.takes = [])).push(d.several ? { rows: d.take } : { row: d.take });
      F.sel = 'show:' + d.take;
      mark(app, file);
      return '';
    }
    if ((kind === 'input' || kind === 'press') && was === null && d.from === 'page') {
      // (an element the page has already, taken by this flow too)
      if (!d.take) return 'choose its element';
      if ((o.takes || []).some((t) => t.element === d.take || t.press === d.take)) return 'the flow takes ' + d.take + ' already';
      const t = kind === 'press' ? { press: d.take } : { element: d.take };
      if (kind === 'input' && d.first !== '') t.default = typed(d.first, element_of(app, o.page, d.take).type);
      (o.takes || (o.takes = [])).push(t);
      F.sel = (kind === 'press' ? 'press:' : 'in:') + d.take;
      mark(app, file);
      return '';
    }
    if (kind === 'input' || kind === 'press') {
      if (!d.label) return 'it needs a label';
      if (!ok_id(d.id)) return 'its id is a letter, then letters, digits, - or _';
      if (taken(d.id)) return 'the id ' + d.id + ' is used already in this app';
      if (was === null && d.group === '+new' && (!d.gid || !d.glabel)) return 'a new section needs a name and an id';
      const group = section_made(app, o.page, d);
      if (!group) return 'choose its section';
      F.section[app + '::' + o.id] = group;
      const type = kind === 'press' ? 'button' : d.type === 'password' ? 'textfield' : d.type;
      if (kind === 'press' && !look_ready(app, 'button', d.look)) return 'its look shows an icon: choose the icon';
      if (kind === 'input' && d.type === 'password' && d.first !== '') return 'it takes ' + d.id + ', a password, with a default: a password starts empty';
      if (was === null) {
        const e = { id: d.id, type, label: d.label, group };
        if (kind === 'input' && d.type === 'password') e.look = Object.assign({}, PASSWORD);
        if (kind === 'input' && d.type === 'code-editor') editor_look(e, d.look);
        if (kind === 'press' && d.primary) e.primary = true;
        if (kind === 'press') set_look(e, d.look);
        put_element(app, o.page, e);
        (o.takes || (o.takes = [])).push(kind === 'press' ? { press: d.id } : { element: d.id });
      } else {
        const e = (body_of(app, o.page).elements || []).find((x) => x && x.id === was);
        if (e) {
          const before = JSON.stringify(e);
          // (an element in no section, as a button placed at the top: left where it is until a section is chosen)
          const moved = e.group !== group && (e.group !== undefined || !!d.group_chosen);
          // (a password made or unmade: its look's typed, the rest of its look kept)
          const was_secret = e.type === 'textfield' && (e.look || {}).typed === 'hidden';
          if (kind === 'input' && (d.type === 'password') !== was_secret) {
            if (d.type === 'password') e.look = Object.assign({}, e.look || {}, PASSWORD);
            else if (e.look) { delete e.look.typed; if (!Object.keys(e.look).length) delete e.look; }
          }
          // (a list whose entry is pressed stays a list: the press is of its entries, its looks a list's)
          const listed = kind === 'press' && e.type === 'list';
          e.label = d.label; if (!listed) e.type = type;
          if (kind === 'input' && type === 'code-editor') editor_look(e, d.look);
          if (kind === 'press' && !listed) { if (d.primary) e.primary = true; else delete e.primary; set_look(e, d.look); }
          if (moved) { const list = body_of(app, o.page).elements; list.splice(list.indexOf(e), 1); e.group = group; let at = -1; list.forEach((x, i) => { if (x && x.group === group) at = i; }); list.splice(at < 0 ? list.length : at + 1, 0, e); }
          if (d.id !== was) { e.id = d.id; rename(app, 'element', was, d.id); }
          if (JSON.stringify(e) !== before) mark(app, page_of(app, o.page).file);
        }
      }
      if (kind === 'input') {
        const t = (o.takes || []).find((x) => x.element === d.id);
        if (t) { if (d.first === '') delete t.default; else t.default = typed(d.first, d.type); }
        const before = JSON.stringify(A.inputs);
        if (d.test === '') delete A.inputs[d.id]; else A.inputs[d.id] = typed(d.test, d.type);
        if (JSON.stringify(A.inputs) !== before || !A.has_inputs) mark(app, 'samples/inputs.yaml');
      }
      if (was === null) F.sel = (kind === 'press' ? 'press:' : 'in:') + d.id;
      mark(app, file);
      return '';
    }
    if (kind === 'question' && d.by_code) return commit_custom_question(fl, app, d, was);
    if (kind === 'question') {
      if (!ok_id(d.id)) return 'the output it gives needs a name: a letter, then letters, digits, - or _';
      if (d.id !== was && (o.gives || []).some((g) => g.id === d.id)) return 'the flow gives ' + d.id + ' already';
      if (!d.table) return 'choose its table';
      const qy = { table: d.table };
      if (d.rows) qy.rows = d.rows;
      const where = d.where.filter((w) => w.column && w.is);
      if (where.length) qy.where = where.map((w) => (w.unless ? { column: w.column, is: w.is, 'unless-empty': true } : { column: w.column, is: w.is }));
      if (d.columns.length) qy.columns = d.columns.slice();
      const sort = d.sort.filter((s) => s.column);
      if (sort.length) qy.sort = sort.map((s) => (s.newest ? { column: s.column, 'newest-first': true } : { column: s.column }));
      if (String(d.limit).trim() !== '' && !isNaN(Number(d.limit))) qy.limit = Number(d.limit);
      const a = { id: d.id };
      if (d.label) a.label = d.label;
      a.query = qy; a.runs = 'live';
      if (d.again.length) a.again = d.again.map((p) => ({ press: p }));
      const asks = o.asks || (o.asks = []);
      if (was === null) { asks.push(a); (o.gives || (o.gives = [])).push({ id: d.id, shape: 'rows', reach: 'flow' }); F.sel = 'ask:' + d.id; }
      else {
        const i = asks.findIndex((x) => x.id === was);
        if (i >= 0) asks[i] = carried(asks[i], a, OWN_ASK, OWN_ASKS);
        if (d.id !== was) { a.id = was; rename(app, 'output', was, d.id, fl.o.id); a.id = d.id; }
      }
      mark(app, file);
      return '';
    }
    if (kind === 'combine') return d.over ? commit_over(fl, app, d, was) : commit_combine(fl, app, d, was);
    if (kind === 'action' && LAYERS.has(d.kind)) return commit_layer(fl, app, d, was);
    if (kind === 'action' && (d.kind || 'custom') !== 'custom') {
      const k = d.kind, x = { id: d.id };
      if (!ok_id(d.id)) return 'it needs an id';
      const does = o.does || (o.does = []);
      if (d.id !== was && does.some((y) => y.id === d.id)) return 'the flow has an action ' + d.id + ' already';
      const rf = runs_fault(app, o, d);
      if (rf) return rf;
      if (d.label) x.label = d.label;
      const trig = trigger_made(o, d);
      if (trig && !(trig.press && d.runs_on)) x.trigger = trig;
      if (done_fault(d)) return done_fault(d);
      let row = '';
      if (ON_TABLE.has(k)) {
        const t = table_of(app, d.table);
        if (!t) return 'choose the table it ' + k + 's';
        if (!t.writes) return 'data.yaml does not mark ' + t.id + ' writes: true';
        x[k] = d.table;
        if (k !== 'write') { if (!d.row) return 'choose the table whose row picked it ' + k + 's'; x.row = row = d.row; }
        if (k !== 'remove') {
          const bad = Object.values(put_faults(d, t, k));
          if (bad.length) return bad[0];
          const puts = d.puts.filter((p) => t.columns.some((c) => c.id === p.column) && (p.how !== 'in' || p.is));
          if (k === 'change' && !puts.length) return 'choose a column it changes';
          if (puts.length) x.columns = puts.map((p) => put_file({ column: p.column, next: p.how === 'next', is: p.how === 'in' ? p.is : '', value: p.value }, kind_of_column(A.desc.tables, d.table, p.column)));
        }
        if (d.ask && asks_first_ok(app, element_of(app, o.page, d.press).type || 'button')) x['ask-first'] = d.question || 'Remove this row?';
        const ins = (o.takes || []).filter((t2) => 'element' in t2).map((t2) => t2.element).concat((o.takes || []).filter((t2) => picked_in(t2) !== undefined).map(picked_in));
        const clears = d.clears.filter((i) => ins.includes(i));
        if (clears.length) x.clears = clears;
        // (asked again: written only where the choice is not what the package asks again by itself)
        const qs = page_questions(app, o.page);
        const chosen = d.again === null ? qs.filter((q) => (q.query || {}).table === d.table).map((q) => q.id) : d.again.slice();
        const own = own_again(o, d.table);
        if (!same(chosen, own)) {
          if (!chosen.length) return 'the flow\'s own questions over ' + d.table + ' are asked again unless others are ticked: tick one';
          x.again = chosen;
        }
        if (d.done) x.done = d.done;
      } else if (k === 'frame') {
        if (!d.handler) return 'name the frame\'s handler it runs';
        x.frame = d.handler; x.with = d.with.slice();
        const ins = clearable(o);
        const clears = d.clears.filter((i) => ins.includes(i));
        if (clears.length) x.clears = clears;
        if (d.again && d.again.length) x.again = d.again.slice();
        if (d.done) x.done = d.done;
      } else if (k === 'set') {
        if (!d.target) return timed(o) ? 'name the value it sets' : 'choose the input it sets';
        x.set = d.target;
        if (d.set_how === 'count') {
          const n = (v, dflt) => (String(v).trim() === '' ? dflt : String(v).trim());
          if (!/^-?\d+(\.\d+)?$/.test(n(d.from, '0')) || !/^-?\d+(\.\d+)?$/.test(n(d.by, '1'))) return 'from and by are numbers';
          x.from = Number(n(d.from, '0')); x.by = Number(n(d.by, '1'));
          // (a value it counts that no input holds is a value the flow gives the page)
          const gs = o.gives || (o.gives = []);
          if (!element_of(app, o.page, d.target).type && !gs.some((g) => g.id === d.target)) gs.push({ id: d.target, shape: 'value', reach: 'page' });
        } else if (d.set_how === 'input') { if (!d.set_is) return 'choose the input whose value it gives'; x.is = d.set_is; }
        else x.value = typed(d.set_value, element_of(app, o.page, d.target).type);
        if (d.done) x.done = d.done;
      } else if (k === 'again') {
        if (!(d.again || []).length) return 'tick a question it asks again';
        x.again = d.again.slice();
        if (d.done) x.done = d.done;
      } else if (k === 'go') {
        if (!d.page) return 'choose the page it goes to';
        x.go = d.page;
        const hands = (d.hands || []).filter((h) => h.input);
        for (const h of hands) if (h.how === 'reads' && (!h.reads || !h.column)) return 'choose the output and the column ' + h.input + ' gets';
        if (hands.length) x.with = hands.map(hand_made);
        if (d.at_reads) { if (!d.at_column) return 'choose the column of ' + d.at_reads + ' that says the server\'s address'; x.at = { reads: d.at_reads, column: d.at_column }; }
      }
      const old = was === null ? null : does.find((y) => y.id === was);
      const held = given_no_more(app, o, old);
      if (held) return held;
      if (old) does[does.indexOf(old)] = carried(old, x, OWN_ACT, OWN_DOES); else does.push(x);
      wire_button(o, d.runs_on || '', d.id, was);
      if (row) take_row(o, row);
      if (was === null) F.sel = 'do:' + d.id; else if (d.id !== was && F.sel === 'do:' + was) F.sel = 'do:' + d.id;
      mark(app, file);
      return '';
    }
    if (kind === 'action') {
      const nb = d.as === 'notebook';
      if (nb && !/^[A-Za-z_][A-Za-z0-9_]*$/.test(d.custom || '')) return 'a notebook is named by its file: letters, digits and _, as heavy (notebooks/heavy.co)';
      if (!nb && !/^[A-Za-z_][A-Za-z0-9_]*\.[A-Za-z_][A-Za-z0-9_]*$/.test(d.custom || '')) return 'custom code is written file.function, as session.start';
      if (!ok_id(d.id)) return 'it needs an id';
      if (d.id !== was && (o.does || []).some((y) => y.id === d.id)) return 'the flow has an action ' + d.id + ' already';
      const rf = runs_fault(app, o, d);
      if (rf) return rf;
      if (nb && !d.keeps) return 'choose the table its answer is kept as';
      if (done_fault(d)) return done_fault(d);
      if (d.code_row && !takes_row(o, d.code_row)) return 'it names its row by ' + d.code_row + ', which the flow does not take as a row ({ row: ' + d.code_row + ' })';
      if (d.signs_in && (nb || !d.gives || d.shape !== 'row')) return 'it signs the reader in as the row it answers: a Crow function giving one row';
      const x = { id: d.id };
      if (d.label) x.label = d.label;
      const trig = trigger_made(o, d);
      if (trig) x.trigger = trig;
      x.custom = d.custom; x.as = nb ? 'notebook' : 'function'; x.with = d.with.slice();
      if (d.code_row && !nb) x.row = d.code_row;
      if (d.gives && !nb) x.gives = d.gives;
      if (!nb && (d.fills || []).length) {
        const bad = Object.values(fill_faults(fl, app, d));
        if (bad.length) return bad[0];
      }
      if (nb) x.keeps = d.keeps;
      if (nb && d.gives) x.gives = d.gives;
      if (d.writes && scheduled(o) && !nb) x.writes = d.writes;
      if (d.signs_in && !nb) x['signs-in'] = true;
      const cleared = clearable(o).concat((o.gives || []).map((g) => g.id)).filter((i) => d.clears.includes(i));
      if (cleared.length) x.clears = d.clears.filter((i) => cleared.includes(i));
      if (!nb && d.again !== null && d.again !== undefined && !same(d.again, own_again(o, d.writes))) x.again = d.again.slice();
      const does = o.does || (o.does = []), gives = o.gives || (o.gives = []);
      const old = was === null ? null : does.find((y) => y.id === was);
      const was_out = old ? old.gives : '';
      if (nb) {
        // (asked again: the flow's own questions over the table it keeps, unless others are ticked)
        const chosen = d.again === null || d.again === undefined ? own_again(o, d.keeps) : d.again.slice();
        if (!same(chosen, own_again(o, d.keeps))) x.again = chosen;
        if (nb && d.gives && d.gives !== was_out && gives.some((g) => g.id === d.gives)) return 'the flow gives ' + d.gives + ' already';
        if (nb && d.gives && (o.asks || []).some((a) => a.id === d.gives)) return 'the flow asks a question named ' + d.gives + ': one gives it';
      }
      if (d.gives && !ok_id(d.gives)) return 'the output it gives needs a name: a letter, then letters, digits, - or _';
      // (an output it gives no more, or another of the flow's it gives now instead)
      if (was_out && was_out !== d.gives && (!d.gives || gives.some((g) => g.id === d.gives))) {
        const held = given_no_more(app, o, old);
        if (held) return held;
      }
      if (d.done) x.done = d.done;
      // (the inputs its answer fills: written last, after its words once done, as the files write it)
      if (!nb && (d.fills || []).length) x.fills = d.fills.map((f) => ({ input: f.input, column: f.column }));
      if (old) does[does.indexOf(old)] = carried(old, x, OWN_CUSTOM, OWN_DOES); else does.push(x);
      wire_button(o, d.runs_on || '', d.id, was);
      // (an action that gave, as its file says, an output this flow's gives does not say, as Skip
      // stock gives start-session's replay again and Cancel All the order a buy gives: that output
      // is another flow's, and stays unsaid here)
      const taken = !nb && !!d.gives && !!old && old.gives === d.gives && !(o.gives || []).some((y) => y.id === d.gives);
      if (d.gives && !taken) {
        const gs = o.gives || (o.gives = []);
        let g = gs.find((y) => y.id === d.gives) || gs.find((y) => y.id === was_out);
        if (!g) { g = { id: d.gives }; gs.push(g); }
        const called = g.id;
        const cols = d.columns.split(',').map((c) => c.trim()).filter(Boolean);
        // (a notebook's: rows of the table it keeps)
        const kept = { id: d.gives, shape: nb ? 'rows' : d.shape, reach: d.reach };
        if (cols.length) kept.columns = cols;
        for (const k of Object.keys(g)) delete g[k];
        Object.assign(g, kept);
        if (called !== d.gives) rename(app, 'output', called, d.gives, o.id);
      }
      if (was === null) F.sel = 'do:' + d.id; else if (d.id !== was && F.sel === 'do:' + was) F.sel = 'do:' + d.id;
      mark(app, file);
      return '';
    }
    if (kind === 'other') {
      // (the outputs ticked taken, those unticked given back: what used them is told so by the checker)
      const all = offered(app, fl), ts = o.takes || (o.takes = []);
      const keep = all.filter((x) => d.chosen.includes(x.flow + '.' + x.id));
      for (const x of keep) if (!x.ok) return x.id + ' of ' + human(x.flow) + ' is not taken here: ' + x.why;
      for (const x of keep) if (ts.some((t) => t.element === x.id || t.press === x.id || picked_in(t) === x.id || ('output' in t && t.output === x.id && t.flow !== x.flow))) return 'the flow takes something named ' + x.id + ' already';
      for (const x of all) if (x.has && !d.chosen.includes(x.flow + '.' + x.id)) untake(o, x.id);
      for (const x of keep) {
        if (ts.some((t) => 'output' in t && t.output === x.id && t.flow === x.flow)) continue;
        let at = 0;
        while (at < ts.length && ('row' in ts[at] || 'rows' in ts[at] || 'output' in ts[at])) at++;
        ts.splice(at, 0, { flow: x.flow, output: x.id });
      }
      F.sel = keep.length ? 'took:' + keep[keep.length - 1].id : '';
      mark(app, file);
      return '';
    }
    if (kind === 'output') {
      if (!ok_id(d.id)) return 'it needs a name';
      const g = (o.gives || []).find((x) => x.id === was);
      if (!g) return '';
      if (d.id !== was && (o.gives || []).some((x) => x.id === d.id)) return 'the flow gives ' + d.id + ' already';
      const cols = d.columns.split(',').map((c) => c.trim()).filter(Boolean);
      const before = JSON.stringify(g);
      g.shape = d.shape; g.reach = d.reach;
      // (its columns, said for rows too where its file says them: Myna's outputs of rows name theirs)
      if (cols.length) g.columns = cols; else delete g.columns;
      if (d.id !== was) rename(app, 'output', was, d.id, fl.o.id);
      if (d.id !== was || JSON.stringify(g) !== before) mark(app, file);
      return '';
    }
    if (kind === 'component') {
      const has = was === null && d.from === 'page';
      if (has && !d.take) return 'choose its element';
      if (has && (o.shows || []).some((x) => x.element === d.take)) return 'the flow shows ' + d.take + ' already';
      const kind_ = has ? element_of(app, o.page, d.take).type : d.kind;
      if (READS_NEEDED.has(kind_) && !d.reads && !(d.ends && d.ends.reads)) return 'choose the output it reads';
      if (!has) {
        if (!d.label) return 'it needs a label';
        if (!ok_id(d.id)) return 'its id is a letter, then letters, digits, - or _';
        if (taken(d.id)) return 'the id ' + d.id + ' is used already in this app';
        if (was === null && d.group === '+new' && (!d.gid || !d.glabel)) return 'a new section needs a name and an id';
      }
      const loose = has || (was !== null && !d.group);
      const group = loose ? d.group || '' : section_made(app, o.page, d);
      if (!loose && !group) return 'choose its section';
      if (!loose) F.section[app + '::' + o.id] = group;
      const bad = Object.values(show_faults(app, fl, d, kind_));
      if (bad.length) return bad[0];
      const s = { element: has ? d.take : d.id };
      if (d.reads) s.reads = d.reads;
      // (a stat of the row picked in a table: the flow takes that row)
      if (d.row_read) { if (!d.column) return 'choose the column of the row picked it shows'; take_row(o, d.reads); }
      if (kind_ === 'table' || kind_ === 'tiles') {
        show_made(d, s);
        if (kind_ === 'table' && d.sort) s.sort = true;
        if (d.empty) s.empty = d.empty;
        const cols = kind_ === 'table' ? (d.cols || []).filter((c) => c.shown).map((c) => { const y = { column: c.column }; if (c.label) y.label = c.label; if (c.format) y.format = c.format; if (c.tone) y.tone = c.tone; return y; }) : [];
        if (cols.length) s.columns = cols;
      } else {
        if (d.reads && d.column) s.column = d.column;
        show_made(d, s);
        // (what it says while it has nothing to show: a chart's too, as its file says it)
        if (d.empty && (kind_ === 'list' || kind_ === 'code-cells' || kind_ === 'chart')) s.empty = d.empty;
        if (kind_ === 'code-cells' && d.cells) { const c = cells_file(d.cells); if (Object.keys(c).length) s.cells = c; }
      }
      show_rest(d, s);
      const shows = o.shows || (o.shows = []);
      if (was === null) {
        if (!has) put_element(app, o.page, { id: d.id, type: d.kind, label: d.label, group });
        shows.push(s);
        F.sel = 'show:' + s.element;
      } else {
        const i = shows.findIndex((x) => x.element === was);
        if (i >= 0) shows[i] = carried(shows[i], s, OWN_SHOW);
        const e = (body_of(app, o.page).elements || []).find((x) => x && x.id === was);
        if (e) {
          const before = JSON.stringify(e);
          e.label = d.label;
          if (e.group !== group && group) { const list = body_of(app, o.page).elements; list.splice(list.indexOf(e), 1); e.group = group; let at = -1; list.forEach((x, k) => { if (x && x.group === group) at = k; }); list.splice(at < 0 ? list.length : at + 1, 0, e); }
          // (the page's file is written again only where its element changed)
          if (JSON.stringify(e) !== before || d.id !== was) mark(app, page_of(app, o.page).file);
        }
        if (d.id !== was) { s.element = was; if (e) e.id = d.id; rename(app, 'element', was, d.id); s.element = d.id; }
      }
      mark(app, file);
      return '';
    }
    return '';
  }

  // ---- outputs taken from other flows ----

  // the flows that take an output of a flow
  const takers_of = (app, flow_id, id) => F.apps[app].flows.filter((x) => x.o.id !== flow_id && (x.o.takes || []).some((t) => 'output' in t && t.output === id && t.flow === flow_id));
  // a page in words, from where the reader is: "this page", else its label
  const page_words = (app, id, here) => (id === here ? 'this page' : (((page_of(app, id) || {}).meta || {}).label || id));
  // an output given back: its take, and the actions it was handed to
  function untake(o, id) {
    o.takes = (o.takes || []).filter((t) => !('output' in t && t.output === id));
    for (const d of o.does || []) if (verb_of(d) === 'custom') d.with = (d.with || []).filter((x) => x !== id);
  }
  // the outputs a flow may take, of every other flow, by page: its own page's whose reach is the page
  // or the app, another page's whose reach is the app (as the checker holds them); each with why not
  function offered(app, fl) {
    const o = fl.o, found = [];
    for (const x of F.apps[app].flows) {
      if (x === fl) continue;
      for (const g of x.o.gives || []) {
        const here = x.o.page === o.page, ok = g.reach === 'app' || (here && g.reach === 'page');
        const why = ok ? '' : g.reach === 'page' ? 'its reach is its page' : 'its reach is its flow';
        found.push({ flow: x.o.id, page: x.o.page, id: g.id, shape: g.shape, reach: g.reach, ok, why, has: (o.takes || []).some((t) => 'output' in t && t.output === g.id && t.flow === x.o.id) });
      }
    }
    return found;
  }
  // the card "From another flow": the outputs it may take, by page, each a tick
  function other_adder(fl, app) {
    const o = fl.o, all = offered(app, fl);
    const d = F.draft || (F.draft = { chosen: all.filter((x) => x.has).map((x) => x.flow + '.' + x.id) });
    const top = el('div', { class: 'fv-ptop' }, el('h2', { text: 'From another flow' }), el('span', { class: 'fv-hint', text: 'an output another flow gives, taken by this one: its own page\'s whose reach is the page or the app, another page\'s whose reach is the app' }));
    const body = el('div', { class: 'fv-pbody fv-other' });
    const pages = [...new Set([o.page].concat(all.map((x) => x.page)))];
    for (const p of pages) {
      const mine = all.filter((x) => x.page === p);
      if (!mine.length) continue;
      const list = el('div', { class: 'fv-list', role: 'group', 'aria-label': 'Outputs of ' + page_words(app, p, '') });
      list.append(el('span', { class: 'fv-lab', text: page_words(app, p, '') + (p === o.page ? ' (this page)' : '') }));
      for (const x of mine) {
        const key = x.flow + '.' + x.id;
        const t = tick('other.' + key, x.id + ' · ' + shape_words(x.shape) + ', of ' + human(x.flow), d.chosen.includes(key), (v) => { d.chosen = v ? d.chosen.filter((y) => y !== key).concat([key]) : d.chosen.filter((y) => y !== key); }, 'Take ' + x.id + ' of ' + human(x.flow));
        if (!x.ok) { t.querySelector('input').disabled = true; t.append(el('span', { class: 'fv-hint', text: ' (' + x.why + ')' })); }
        list.append(t);
      }
      body.append(list);
    }
    if (!all.length) body.append(el('p', { class: 'fv-hint', text: 'No other flow of the app gives an output yet.' }));
    body.append(fault_line(d));
    const acts = el('div', { class: 'fv-padd' }, button('Take the outputs ticked', () => {
      const fault = commit(fl, app, 'other', d, null);
      if (fault) { d.fault = fault; draw(); return; }
      F.adding = ''; F.draft = null; draw();
    }, { k: 'add.do', class: 'fv-go' }), button('Cancel', () => { F.adding = ''; F.draft = null; draw(); }, { k: 'add.cancel' }));
    const box = el('div', {}, top, body, acts);
    box._d = d;
    return box;
  }
  // a taken output's panel: whose it is, where it goes, how it is handed over, and its flow opened
  function taken_view(fl, app, id) {
    const t = (fl.o.takes || []).find((x) => 'output' in x && x.output === id) || {};
    const giver = F.apps[app].flows.find((x) => x.o.id === t.flow), g = giver ? (giver.o.gives || []).find((x) => x.id === id) : null;
    const box = el('div', { class: 'fv-cols' }), left = el('div', { class: 'fv-col' }), right = el('div', { class: 'fv-col' });
    if (!giver || !g) { box.append(el('p', { class: 'fv-said bad', text: 'No flow ' + (t.flow || '') + ' gives ' + id + ' now: take it out, or give it again in that flow.' })); return box; }
    const ask = (giver.o.asks || []).find((a) => a.id === id);
    left.append(el('p', { k: 'took.whose', text: 'Whose: ' + human(giver.o.id) + (giver.o.label ? ', “' + giver.o.label + '”' : '') + ', on ' + page_words(app, giver.o.page, fl.o.page) + '.' }));
    left.append(el('p', { class: 'fv-hint', text: 'It is ' + shape_words(g.shape) + (ask ? ', the answer of ' + ask_label(ask) : '') + '; its reach is ' + ({ flow: 'its flow', page: 'its page', app: 'the app' }[g.reach] || g.reach) + '.' }));
    const gr = graph_of(app, fl), to = gr.links.filter((l) => l.from === 'took:' + id).map((l) => (gr.cards.find((c) => c.id === l.to) || {}).label || l.to);
    left.append(el('p', { k: 'took.goes', text: to.length ? 'Where it goes: ' + and_words(to) + '.' : 'Where it goes: nowhere yet. Hand it to an action, or show it in a component.' }));
    const across = giver.o.page !== fl.o.page;
    right.append(el('p', { class: 'fv-hint', text: !across ? 'On one page: Build hands it over as it is, one name the page\'s flows share.' : ask ? 'Across pages: Build asks its question again on this page, over the same table, so it answers as the other page does.' : 'Across pages: the platform keeps it as the table _shared_' + id.replace(/-/g, '_') + ' of the app\'s data, written each time ' + human(giver.o.id) + ' gives it, and this page reads it there.' }));
    right.append(el('div', { class: 'fv-padd' }, button('Open its flow', () => open_flow(app, giver.o.id), { k: 'took.open', class: 'fv-go' })));
    box.append(left, right);
    return box;
  }

  // ---- custom code read: a Crow function or a notebook, as the checker reads it ----

  // the cells of a notebook (each `--- %%` line begins one), as Myna's Code page reads them
  function cells_of(text) {
    const cells = [], lines = String(text || '').replace(/\n$/, '').split('\n');
    let held = [], first = true;
    for (const l of lines) {
      if (l.startsWith('--- %%')) { const j = held.join('\n'); if (!(first && j.trim() === '')) cells.push(j); held = []; first = false; }
      else held.push(l);
    }
    cells.push(held.join('\n'));
    return cells;
  }
  // (what stands after a function's `return` is never run: the columns Build's first lines name)
  const only_error = (lines, opening) => { const ws = lines.map((l) => l.trim()).filter((w) => w && !w.startsWith('---')); return (ws.length === 1 || opening.startsWith('return ')) && ws.length > 0 && ws[0].startsWith(opening); };
  // what code is, as the package's code_of says it: missing, no function, not written yet, written; and what it takes
  function code_state(got, nb, fn) {
    if (!got || !got.exists) return { state: got ? 'missing' : '', params: [] };
    if (nb) {
      const cells = cells_of(got.text), params = [];
      for (const l of cells[0].split('\n')) { const m = /^([A-Za-z_][A-Za-z0-9_]*) = /.exec(l); if (m && !params.includes(m[1])) params.push(m[1]); }
      return { state: only_error(cells[cells.length - 1].split('\n'), 'answer = error[') ? 'not written yet' : 'written', params, cells };
    }
    const lines = got.text.split('\n'), at = lines.findIndex((l) => l.startsWith('fn ' + fn + '['));
    if (at < 0) return { state: 'no function', params: [] };
    const body = [];
    for (let i = at + 1; i < lines.length && (lines[i].trim() === '' || lines[i].startsWith(' ')); i++) body.push(lines[i]);
    const inner = (lines[at].split('[')[1] || '').split(']')[0];
    return { state: only_error(body, 'return error[') ? 'not written yet' : 'written', params: inner.split(',').map((p) => p.split('=')[0].trim()).filter(Boolean) };
  }
  // a value handed to custom code, as its kind: an input's component's, an output's shape
  function handed_kind(app, o, w) {
    const t = (o.takes || []).find((x) => 'output' in x && x.output === w);
    if (t) { const g = ((F.apps[app].flows.find((x) => x.o.id === t.flow) || { o: {} }).o.gives || []).find((x) => x.id === w); return g ? shape_words(g.shape) : 'an output'; }
    const e = element_of(app, o.page, w);
    return (part_of(app, e.type) || {}).holds || ({ number: 'whole', checkbox: 'yes-no' }[e.type] || 'text');
  }
  // Myna's Code page, on the app's own address, with the file open
  const myna_code = (app, path) => { const port = ((F.apps[app].desc || {}).app || {}).port; return (port && port !== '0' ? 'http://localhost:' + port : '') + '/?current=' + encodeURIComponent(path); };
  // the code of a custom action, as screen 9 shows it: its file, what it takes (with kinds), what it
  // gives or keeps, the code (a notebook's three cells), Try with the flow's inputs, Myna's Code page
  function code_part(fl, app, d, was, handable) {
    const A = F.apps[app], o = fl.o, nb = d.as === 'notebook';
    const name = nb ? String(d.custom || '') : String(d.custom || '').split('.')[0], fn = nb ? '' : String(d.custom || '').split('.')[1] || '';
    const box = el('div', { class: 'fv-code-part' });
    if (!name) { box.append(el('p', { class: 'fv-hint', text: nb ? 'Name the notebook to read it here.' : 'Name its file and function, file.function, to read it here.' })); return box; }
    const path = (nb ? 'notebooks/' : 'custom/') + name + '.co', key = app + '::' + (nb ? 'nb:' : '') + name, got = F.code[key];
    if (got === undefined) read_code(app, (nb ? 'nb:' : '') + name);
    const cs = got && got.refused ? { state: '', params: [] } : code_state(got && !got.reading ? got : null, nb, fn);
    const chip = cs.state === 'not written yet' ? el('span', { class: 'fv-chip fv-notyet', k: 'code.state', text: 'Not written yet' })
      : cs.state === 'missing' ? el('span', { class: 'fv-chip', k: 'code.state', text: 'No file yet: Build writes its first lines' })
      : cs.state === 'no function' ? el('span', { class: 'fv-chip bad', k: 'code.state', text: 'No function ' + fn + ' in it' })
      : cs.state === 'written' ? el('span', { class: 'fv-chip fv-written', k: 'code.state', text: 'Written' })
      : el('span', { class: 'fv-hint', text: got && got.refused ? got.refused : 'reading…' });
    box.append(el('p', { class: 'fv-line-row' }, el('code', { text: path }), chip));
    const takes = el('div', { class: 'fv-list', k: 'code.takes' });
    for (const w of d.with) takes.append(el('span', { text: w.replace(/-/g, '_') + ' · ' + handed_kind(app, o, w) }));
    if (!d.with.length) takes.append(el('span', { class: 'fv-hint', text: 'nothing handed yet' }));
    box.append(el('div', { class: 'fv-field top' }, el('span', { class: 'fv-lab', text: 'It takes' }), takes));
    if (!nb && (cs.state === 'written' || cs.state === 'not written yet') && cs.params.length !== d.with.length) box.append(el('p', { class: 'fv-said bad', text: fn + ' takes ' + cs.params.length + ' (' + cs.params.join(', ') + '), and the flow hands it ' + d.with.length }));
    if (nb && cs.params.length) for (const w of d.with) if (!cs.params.includes(w.replace(/-/g, '_'))) box.append(el('p', { class: 'fv-said bad', text: 'its first cell does not give ' + w.replace(/-/g, '_') + ' (' + w.replace(/-/g, '_') + ' = …)' }));
    box.append(el('div', { class: 'fv-field' }, el('span', { class: 'fv-lab', text: 'It gives' }), el('span', { text: nb ? 'its answer, the last cell\'s answer' : d.gives ? d.gives + ', ' + shape_words(d.shape) + (d.columns ? ': ' + d.columns : '') : 'nothing' })));
    if (!d.asked) box.append(el('div', { class: 'fv-field' }, el('span', { class: 'fv-lab', text: 'It writes' }), el('span', { text: nb ? (d.keeps ? d.keeps + ', written whole each time it runs; a question over it shows it' : 'a table, once chosen') : 'no table: what it gives is the flow\'s output' })));
    if (got && got.exists) {
      if (nb) {
        const cells = cs.cells || cells_of(got.text), n = cells.length;
        const shown = [['What the flow hands in', cells[0]], ['Your code', cells.slice(1, Math.max(1, n - 1)).join('\n--- %%\n')], ['The answer, kept as a table', n > 1 ? cells[n - 1] : '']];
        for (const [w, t] of shown) box.append(el('div', { class: 'fv-cell' }, el('span', { class: 'fv-lab', text: w }), el('pre', { class: 'fv-code', tabindex: '0', 'aria-label': w + ', read only', text: t })));
      } else box.append(el('pre', { class: 'fv-code', tabindex: '0', 'aria-label': path + ', read only', text: got.text }));
    }
    const tk = app + '::' + o.id + '::call::' + (was || d.id), tried = F.tried[tk];
    const row = el('div', { class: 'fv-padd' });
    if (!nb) row.append(button(F.busy === 'call' ? 'Trying…' : 'Try with the flow\'s inputs', () => (d.asked ? ask_try : call_it)(fl, app, was || d.id, tk), { k: 'code.try', class: 'fv-go', disabled: !!F.busy || was === null, title: was === null ? 'add the ' + (d.asked ? 'question' : 'action') + ' first' : 'Save, then call the function with the samples\' inputs, each output it is handed asked of the app\'s data' }));
    row.append(el('a', { href: myna_code(app, path), target: '_blank', rel: 'noopener', k: 'code.myna', class: 'fv-link', text: 'Open in Myna\'s Code page' }));
    box.append(row);
    if (nb) box.append(el('p', { class: 'fv-hint', text: 'A notebook is tried cell by cell in Myna\'s Code page; the flow runs it whole, handed its inputs, when its button is pressed.' }));
    if (tried && tried.refused) box.append(el('p', { class: 'fv-said bad', k: 'code.tried', text: 'Refused: ' + tried.refused }));
    else if (tried) { box.append(el('p', { class: 'fv-hint', k: 'code.tried', text: tried.total + ' row' + (tried.total === 1 ? '' : 's') + ' in ' + (Math.round((tried.ms || 0) * 10) / 10) + ' ms, with the samples\' inputs' })); box.append(rows_table(tried, tried.names)); }
    void handable;
    return box;
  }
  async function call_it(fl, app, action, key) {
    F.busy = 'call'; draw();
    try {
      await save();
      const got = await (await helper('/flow/call', { at: F.apps[app].at, flow: fl.o.id, action, inputs: F.apps[app].inputs })).json();
      if (!got.refused) { got.columns = {}; (got.names || []).forEach((n, i) => { got.columns[n] = (got.rows || []).map((r) => r[i]); }); got.total = got.count; got.count = (got.rows || []).length; }
      F.tried[key] = got;
    } catch (e) { F.tried[key] = { refused: e.message }; }
    F.busy = ''; draw();
  }

  function remove_card(fl, app, c) {
    const o = fl.o, id = c.ref;
    // (an output another flow takes is not removed: the flows that take it are said)
    const gone_out = c.kind === 'output' || c.kind === 'question' || c.kind === 'combine' ? id : c.kind === 'action' ? ((o.does || []).find((d) => d.id === id) || {}).gives || '' : '';
    const users = gone_out ? takers_of(app, o.id, gone_out) : [];
    if (users.length) { F.confirm = ''; say(app, 'remove', 'not removed: ' + gone_out + ' is in use, taken by ' + users.map((x) => human(x.o.id)).join(', ') + ' (an output in use is not removed)'); draw(); return; }
    if (c.kind === 'taken') {
      untake(o, id);
      F.sel = ''; F.confirm = '';
      mark(app, fl.file);
      return;
    }
    if (c.kind === 'input' || c.kind === 'press') {
      const named = (o.takes || []).some((t) => t.address === id);
      o.takes = (o.takes || []).filter((t) => t.element !== id && t.press !== id && t.address !== id);
      for (const a of o.asks || []) if (a.custom !== undefined) a.with = (a.with || []).filter((x) => x !== id);
      for (const a of o.asks || []) { const qy = a.query || {}; if (qy.where) { qy.where = qy.where.filter((w) => w.is !== id); if (!qy.where.length) delete qy.where; } if (a.again) { a.again = a.again.filter((p) => p.press !== id); if (!a.again.length) delete a.again; } }
      for (const d of o.does || []) {
        if (verb_of(d) === 'custom' || verb_of(d) === 'frame') d.with = (d.with || []).filter((x) => x !== id);
        if (d.trigger && d.trigger.change === id) d.trigger = { press: '' };
        if (d.fills) { d.fills = d.fills.filter((f) => f.input !== id); if (!d.fills.length) delete d.fills; }
        if (d.trigger && d.trigger.press === id) d.trigger = { press: '' };
        if (d.columns) { d.columns = d.columns.filter((c) => c.is !== id); if (!d.columns.length) delete d.columns; }
        if (d.clears) { d.clears = d.clears.filter((x) => x !== id); if (!d.clears.length) delete d.clears; }
        if (d.is === id) { delete d.is; d.value = ''; }
        if (verb_of(d) === 'go' && d.with) { d.with = d.with.filter((h) => h.is !== id); if (!d.with.length) delete d.with; }
      }
      o.steps = (o.steps || []).filter((s) => Object.values(s)[0] !== id);
      // (an element gone from the page is shown nowhere: what the flow showed in it, its choices, goes too)
      if (!named && !used_elsewhere(app, fl, id)) { drop_element(app, o.page, id); o.shows = (o.shows || []).filter((s) => s.element !== id); if (id in F.apps[app].inputs) { delete F.apps[app].inputs[id]; mark(app, 'samples/inputs.yaml'); } }
    } else if (c.kind === 'question' || c.kind === 'combine') {
      o.asks = (o.asks || []).filter((a) => a.id !== id);
      o.gives = (o.gives || []).filter((g) => g.id !== id);
    } else if (c.kind === 'output') {
      o.gives = (o.gives || []).filter((g) => g.id !== id);
      for (const d of o.does || []) if (d.gives === id) delete d.gives;
    } else if (c.kind === 'action') {
      layer_removed(fl, app, id);
      o.does = (o.does || []).filter((d) => d.id !== id);
    } else if (c.kind === 'component') {
      // (a table whose row the flow takes: the row goes too, from the actions and stats that name it)
      if (takes_row(o, id)) {
        o.takes = o.takes.filter((t) => picked_in(t) !== id);
        for (const d of o.does || []) if (d.row === id) delete d.row;
        o.shows = (o.shows || []).filter((s) => s.reads !== id);
      }
      o.shows = (o.shows || []).filter((s) => s.element !== id);
      // (an element the flow also takes, a button or an input whose show this was, stays on the page)
      const kept = (o.takes || []).some((t) => t.press === id || t.element === id);
      if (!kept) o.steps = (o.steps || []).filter((s) => Object.values(s)[0] !== id);
      if (!kept && !used_elsewhere(app, fl, id)) drop_element(app, o.page, id);
    }
    F.sel = ''; F.confirm = '';
    mark(app, fl.file);
  }

  // ---- the new flow form ----

  function new_flow_form(a) {
    const app = a.id, A = F.apps[app];
    const d = F.draft || (F.draft = { name: '', id: '', label: '', which: a.pages.length ? 'has' : 'new', page: (a.pages[0] || {}).id || '', plabel: '', pid: '', route: '', group: '', glabel: '', gid: '' });
    const box = el('section', { class: 'fv-new-form', 'aria-label': 'New flow' });
    box.append(el('h1', { text: 'New flow' }));
    box.append(fld('Name', text('nf.name', d.name, (v) => { d.name = v; if (!d.id_typed) d.id = slug(v); later(); })));
    box.append(fld('Id', text('nf.id', d.id, (v) => { d.id = slug(v); d.id_typed = true; later(); }), 'its file: flows/' + (d.id || 'ID') + '.yaml'));
    box.append(fld('What a reader does or sees', text('nf.label', d.label, (v) => { d.label = v; later(); })));
    const seg = el('div', { class: 'fv-seg', role: 'group', 'aria-label': 'Page' }, el('span', { class: 'fv-lab', text: 'Page' }));
    seg.append(button('A page it has', () => { d.which = 'has'; d.group = ''; later(); }, { k: 'nf.page.has', class: d.which === 'has' ? 'on' : '', disabled: !a.pages.length, 'aria-pressed': d.which === 'has' ? 'true' : 'false' }));
    seg.append(button('A new page', () => { d.which = 'new'; d.group = '+new'; later(); }, { k: 'nf.page.new', class: d.which === 'new' ? 'on' : '', 'aria-pressed': d.which === 'new' ? 'true' : 'false' }));
    box.append(seg);
    if (d.which === 'has') {
      box.append(fld('Its page', pick('nf.page', a.pages.map((p) => [p.id, p.meta.label + '  (' + p.meta.route + ')']), d.page, (v) => { d.page = v; d.group = ''; later(); })));
      const p = page_of(app, d.page), gs = (p && p.body && p.body.groups) || [];
      const opts = gs.map((g) => [g.id, g.label + '  (' + g.id + ')']).concat([['+new', 'A new section…']]);
      if (!d.group) d.group = gs.length ? gs[gs.length - 1].id : '+new';
      box.append(fld('Section of the page', pick('nf.section', opts, d.group, (v) => { d.group = v; later(); })));
    } else {
      const two = el('div', { class: 'fv-two' });
      two.append(fld('Page name', text('nf.plabel', d.plabel, (v) => { d.plabel = v; if (!d.pid_typed) d.pid = slug(v); if (!d.route_typed) d.route = '/' + d.pid; later(); })));
      two.append(fld('Page id', text('nf.pid', d.pid, (v) => { d.pid = slug(v); d.pid_typed = true; if (!d.route_typed) d.route = '/' + d.pid; later(); })));
      two.append(fld('Address', text('nf.route', d.route, (v) => { d.route = v; d.route_typed = true; later(); })));
      box.append(two);
      d.group = '+new';
    }
    if (d.group === '+new') {
      const two = el('div', { class: 'fv-two' });
      two.append(fld('Section name', text('nf.slabel', d.glabel, (v) => { d.glabel = v; if (!d.gid_typed) d.gid = slug(v); later(); })));
      two.append(fld('Section id', text('nf.sid', d.gid, (v) => { d.gid = slug(v); d.gid_typed = true; later(); })));
      box.append(two);
    }
    const said = el('p', { class: 'fv-said bad', text: d.fault || '', role: 'status' });
    box.append(el('div', { class: 'fv-padd' }, button('Cancel', () => { F.mode = 'page'; F.draft = null; draw(); }, { k: 'nf.cancel' }), button('Create flow', () => make_flow(a, d), { k: 'nf.create', class: 'fv-go' })));
    box.append(said);
    void A;
    return box;
  }

  function make_flow(a, d) {
    const app = a.id, A = F.apps[app];
    const fail = (s) => { d.fault = s; draw(); };
    if (!d.id || !/^[a-z][a-z0-9-]*$/.test(d.id)) return fail('the flow needs a name');
    if (A.flows.some((f) => f.o.id === d.id)) return fail('there is a flow ' + d.id + ' already');
    if (!d.label) return fail('say in a sentence what a reader does or sees');
    let page = d.page;
    if (d.which === 'new') {
      if (!d.plabel || !d.pid) return fail('the new page needs a name and an id');
      if (a.pages.some((p) => p.id === d.pid) || st.ix.by.get(app + '.' + d.pid)) return fail('the id ' + d.pid + ' is used already');
      if (!/^\//.test(d.route || '')) return fail('a page\'s address starts with /');
    }
    if (d.group === '+new') {
      if (!d.glabel || !d.gid) return fail('the new section needs a name and an id');
      if (st.ix.by.get(app + '.' + d.gid)) return fail('the id ' + d.gid + ' is used already');
    }
    // (a file may hold a flow of another name, written by hand)
    const file = 'flows/' + d.id + '.yaml', held = A.flows.find((f) => f.file === file);
    if (held) return fail(file + ' holds the flow ' + held.o.id);
    if (d.which === 'new') {
      const meta = { id: d.pid, label: d.plabel, route: d.route };
      (a.raw.application.pages || (a.raw.application.pages = [])).push(meta);
      a.pages.push({ meta, id: d.pid, file: 'pages/' + d.pid + '.yaml', body: { id: d.pid } });
      page = d.pid;
      mark(app, 'app.yaml');
      mark(app, 'pages/' + d.pid + '.yaml');
    }
    let group = d.group;
    if (group === '+new') { put_group(app, page, d.gid, d.glabel); group = d.gid; }
    const fl = { id: d.id, file, o: { id: d.id, label: d.label, page } };
    A.flows.push(fl);
    F.section[app + '::' + d.id] = group;
    mark(app, fl.file);
    st.ix = S.index(st.model);
    F.draft = null;
    open_flow(app, d.id, true);
    later();
  }

  // ---- Build, Run, the steps ----

  async function save() {
    if (st.dirty.size) await window.save();
  }

  // (what Build or Run said, of which app, when: a run's line is not current once a Save came after it)
  function say(app, kind, words) { F.said = words; F.said_app = app; F.said_kind = kind; F.said_at = Date.now(); }

  async function build(app) {
    const A = F.apps[app];
    F.busy = 'build'; say(app, 'build', 'saving, then building…'); draw();
    try {
      await save();
      const r = await (await helper('/flow/build', { at: A.at })).json();
      A.build = r;
      // (the faults alone: the line Build closes on, 'nothing written', is not one more)
      A.built_faults = (r.faults || []).length ? r.faults.slice() : !r.ok && r.says ? [r.says] : [];
      const n = A.built_faults.length;
      if (r.ok && !n) say(app, 'built', 'built in ' + r.seconds + ' s: ' + (r.wrote || []).join(', '));
      else say(app, 'build', 'Build found ' + n + ' fault' + (n === 1 ? '' : 's') + ':');
    } catch (e) { say(app, 'build', 'not built: ' + e.message); }
    F.busy = ''; draw();
  }

  async function run(app, opts) {
    const o = opts || {}, A = F.apps[app];
    F.busy = 'run'; F.mode = o.stay ? F.mode : flow_now() ? 'run' : F.mode;
    const began = Date.now();
    const tick_ = setInterval(() => { say(app, 'busy', 'building and starting the app in a preview… ' + Math.round((Date.now() - began) / 1000) + ' s (about 20)'); draw(); }, 1000);
    say(app, 'busy', 'saving…'); draw();
    try {
      await save();
      const r = await (await helper('/flow/run', { at: A.at })).json();
      A.run = r; r.at = Date.now();
      A.built_faults = (r.faults || []).length ? r.faults.slice() : !r.running && r.says && !/does not hold together/.test(r.says) ? [r.says] : [];
      clearInterval(tick_);
      if (!r.running) { const n = (r.faults || []).length; say(app, 'build', n ? 'not running: Build found ' + n + ' fault' + (n === 1 ? '' : 's') + ':' : 'not running: ' + (r.says || 'the preview did not start')); F.busy = ''; draw(); return; }
      if (o.tests === false) { say(app, 'run', 'running at ' + r.url + ' (built and started in ' + Math.round((Date.now() - began) / 100) / 10 + ' s)'); F.said_url = r.url; F.busy = ''; draw(); return true; }
      say(app, 'busy', 'running at ' + r.url + ' (started in ' + r.started + ' s); playing the page\'s tests… (about 13 s)');
      A.tests = null; draw();
      const fl = flow_now(), page = fl ? fl.o.page : (st.page || '');
      const t0 = Date.now();
      const tt = setInterval(() => { say(app, 'busy', 'running at ' + r.url + '; playing the page\'s tests… ' + Math.round((Date.now() - t0) / 1000) + ' s'); draw(); }, 1000);
      try { A.tests = await (await helper('/flow/steps', { at: A.at, page })).json(); }
      catch (e) { A.tests = { ok: false, tests: [], says: e.message }; }
      clearInterval(tt);
      const n = (A.tests.tests || []).length, ok = (A.tests.tests || []).filter((t) => t.ok).length;
      say(app, 'run', 'running at ' + r.url + ' · its tests: ' + ok + ' of ' + n + ' passed in ' + A.tests.seconds + ' s' + (A.tests.says ? ' · ' + A.tests.says : ''));
      F.said_url = r.url;
    } catch (e) { clearInterval(tick_); say(app, 'build', 'not run: ' + e.message); F.busy = ''; draw(); return false; }
    F.busy = ''; draw();
    // (then the flow in view, played on the four displays by the step player)
    const fl = flow_now();
    if (o.play !== false && fl && A.run && A.run.running) await play(app, [fl.o.id]);
    return !!(A.run && A.run.running);
  }

  // every flow played (the preview started first when it is not running or is older than the definition)
  async function run_all(app) {
    const A = F.apps[app];
    const stale = !A.run || !A.run.running || ((F.saved_at || {})[app] || 0) > (A.run.at || 0) || [...st.dirty].some((k) => k.startsWith(app + '::'));
    if (stale && !(await run(app, { play: false, stay: true }))) return;
    await play(app, []);
  }

  // ---- the step player: each flow played on Web, Phone, VR and AR against the running preview ----

  const SURFACES = [['web', 'Web'], ['mobile', 'Phone'], ['vr', 'VR'], ['ar', 'AR']];
  async function play(app, flows) {
    const A = F.apps[app];
    const all = flows && flows.length ? flows : A.flows.map((x) => x.o.id);
    // (the device types the app is made for alone)
    const sf = devices_of(S.app_of(st.model, app)), on = and_words(sf.map((s) => SURFACES.find((x) => x[0] === s)[1]));
    A.playing = { flows: all, surfaces: sf, done: [], began: Date.now() };
    F.busy = 'play'; draw();
    const words = () => { const n = A.playing.done.length, of = all.length * sf.length; return 'playing ' + (all.length === 1 ? human(all[0]) : all.length + ' flows') + ' on ' + on + '… ' + n + ' of ' + of + ' done, ' + Math.round((Date.now() - A.playing.began) / 1000) + ' s (about ' + String(Math.round(3.5 * sf.length * all.length)) + ')'; };
    say(app, 'busy', words()); draw();
    const poll = setInterval(async () => {
      try { const s = await (await helper('/flow/state?at=' + A.at)).json(); if (s.playing && A.playing) A.playing.done = s.playing.done || []; } catch (e) { /* the next one */ }
      if (A.playing) { say(app, 'busy', words()); soft(); }
    }, 1000);
    try {
      const r = await (await helper('/flow/play', { at: A.at, flows: flows || [], surfaces: sf })).json();
      const now = Date.now();
      for (const x of r.results || []) { const p = A.played[x.flow] || (A.played[x.flow] = { by: {} }); p.at = now; p.by[x.surface] = x; }
      // (a journey that failed is named here: no flow's line and no display's frame shows it)
      const res = (r.results || []).filter((x) => !left_out(x)), left = (r.results || []).filter(left_out), bad = res.filter((x) => !x.ok);
      say(app, 'play', (res.length ? 'played ' + (all.length === 1 ? human(all[0]) : all.length + ' flows') + ' on ' + on + ' in ' + r.seconds + ' s: ' + (bad.length ? bad.length + ' of ' + res.length + ' failed' + bad.filter((x) => x.kind === 'journey').map((x) => '; ' + x.failure).join('') : 'every step held') + (left.length ? '; ' + left.length + ' left out' : '') : 'not played: ' + (left.length ? left[0].failure : r.says || 'the player answered nothing')));
    } catch (e) { say(app, 'play', 'not played: ' + e.message); }
    finally { clearInterval(poll); A.playing = null; F.busy = ''; draw(); }
  }
  // (one the player leaves out: on a display the flow's `on:` does not name, or one it plays nowhere,
  // as one with no steps or one whose steps write the app's own rows. It did not fail)
  const left_out = (x) => !!(x.off || x.not_played);
  // what is known of a flow on a display: {state: 'ok'|'no'|'left'|'playing'|'waiting'|'', words, step}
  function played_on(A, id, surface) {
    if (A.playing && A.playing.flows.includes(id)) {
      const d = A.playing.done.find((x) => x.flow === id && x.surface === surface);
      if (d) return { state: left_out(d) ? 'left' : d.ok ? 'ok' : 'no', words: d.ok ? '' : d.line.replace(/^\S+ on [^:]*: /, '').replace(/ \(\d+(\.\d+)? s\)$/, ''), step: step_of_line(d.line) };
      const order = [];
      for (const f of A.playing.flows) for (const [sf] of SURFACES) if ((A.playing.surfaces || [sf]).includes(sf)) order.push(f + '|' + sf);
      const next = order.find((k) => !A.playing.done.some((x) => x.flow + '|' + x.surface === k));
      return { state: next === id + '|' + surface ? 'playing' : 'waiting', words: '' };
    }
    const r = A.played[id] && A.played[id].by[surface];
    if (!r) return { state: '', words: '' };
    const bad = (r.steps || []).find((x) => x.ok === false);
    return { state: left_out(r) ? 'left' : r.ok ? 'ok' : 'no', words: r.ok ? '' : String(r.failure || '').replace(/^\S+ on \S+: /, ''), step: bad ? bad.n - 1 : -1, s: r.s };
  }
  const step_of_line = (line) => { const m = / step (\d+) /.exec(line || ''); return m ? Number(m[1]) - 1 : -1; };
  const MARK = { ok: '✓', no: '✗', left: '–', playing: '…', waiting: '·', '': '' };

  // the app as it runs, on the device types it is made for (page.js draws the frames)
  function run_view(fl, main, devs) {
    const app = app_of_open(), A = F.apps[app], r = A.run;
    if (!r || !r.running) {
      main.append(el('p', { class: 'fv-empty', text: F.busy === 'run' ? 'The app is starting in a preview: Build, then the app served interpreted (about 20 s).' : 'Run the flow to build the page, start the app in a preview and see it on each device type it is made for.' }));
      devs.hidden = true;
      return;
    }
    // (its address as the reader says it: the definition as saved, which is what runs)
    const p = page_of(app, fl.o.page), route = ((A.desc.pages || []).find((x) => x.id === fl.o.page) || {}).route || '/';
    const surfaces = devices_of(S.app_of(st.model, app));
    const said = said_now(app);
    if (said && F.said_kind === 'run' && said.bad) main.append(el('p', { class: 'fv-said bad fv-stale', text: 'What is shown here is the app as it ran, before the last Save.' }));
    const key = r.url + route + '|' + (A.run.started || '') + '|' + (A.run.at || '') + '|' + surfaces.join(',');
    if (devs.dataset.key === key) { frame_marks(fl, app, devs); return; }
    devs.textContent = '';
    devs.dataset.key = key;
    devs.append(device_frames(r.url, route, p ? p.meta.label : route, surfaces));
    frame_marks(fl, app, devs);
  }
  // (each frame's own tick or cross from the player, and the failing step's words under it)
  function frame_marks(fl, app, devs) {
    const A = F.apps[app];
    for (const f of devs.querySelectorAll('.fv-dev')) {
      const p = played_on(A, fl.o.id, f.dataset.surface), m = f.querySelector('.fv-devmark'), say_ = f.querySelector('.fv-devsay');
      f.classList.toggle('ok', p.state === 'ok'); f.classList.toggle('no', p.state === 'no');
      m.className = 'fv-devmark ' + p.state;
      m.textContent = p.state === 'playing' ? '… playing' : p.state === 'waiting' ? '· waiting' : p.state === 'left' ? '– not played' : MARK[p.state];
      m.title = p.state === 'left' ? 'the player left it out here' : p.state === 'ok' ? 'every step held on this display' + (p.s ? ' (' + p.s + ' s)' : '') : p.state === 'no' ? 'a step did not hold' : p.state ? 'the player is at it' : 'not played yet';
      say_.textContent = p.state === 'no' || p.state === 'left' ? p.words : p.state === 'playing' ? 'the player is playing ' + human(fl.o.id) + ' here (about 3 to 4 s)' : '';
      say_.className = 'fv-devsay' + (p.state === 'no' ? ' bad' : '');
    }
  }

  // ---- looks, in Run mode: the page's controls that have one ----

  function looks_part(fl) {
    const app = app_of_open(), A = F.apps[app], p = page_of(app, fl.o.page);
    const els = (((p || {}).body || {}).elements || []).filter((e) => e && e.id && looks_of(app, e.type).length);
    const box = el('section', { class: 'fv-looks', 'aria-label': 'Looks' });
    box.append(el('div', { class: 'row fv-stepbar' }, el('strong', { text: 'Looks' }), el('span', { class: 'hint', text: 'the page\'s controls that have a look: a pick saves, builds, starts the preview again and loads the four frames' })));
    if (!els.length) { box.append(el('p', { class: 'fv-hint', text: 'Nothing on ' + (p ? p.meta.label : 'the page') + ' has a look to pick.' })); return box; }
    const list = el('div', { class: 'fv-looklist' });
    for (const e of els) {
      const on = F.looking && F.looking.id === e.id;
      const row = el('div', { class: 'fv-lookrow' + (on ? ' on' : '') });
      const now = e.look || {};
      const shows = el('span', { class: 'fv-lookshow' });
      if (now.icon) shows.append(icon_svg(now.icon, 16));
      shows.append(el('span', { text: look_words(app, e.type, now) }));
      row.append(el('span', {}, el('strong', { text: e.label || e.id }), ' ', el('code', { text: e.id })), shows,
        button(on ? 'Close' : 'Change…', () => { F.looking = on ? null : { id: e.id, look: Object.assign({}, now) }; draw(); }, { k: 'look.' + e.id, disabled: !!F.busy, 'aria-expanded': on ? 'true' : 'false' }));
      list.append(row);
      if (on) list.append(el('div', { class: 'fv-lookedit' }, look_editor(app, e.type, F.looking.look, 'look.' + e.id, (look, ready) => { if (ready) take_look(app, fl, e, look); else draw(); }, file_look(app, fl.o.page, e.id))));
    }
    box.append(list);
    if (F.look_said) box.append(el('p', { class: 'fv-said' + (/not |fault/.test(F.look_said) ? ' bad' : ''), text: F.look_said, role: 'status' }));
    return box;
  }
  // a look picked in Run mode: saved, built, the preview started again, the frames loaded again
  async function take_look(app, fl, e, look) {
    set_look(e, look);
    mark(app, page_of(app, fl.o.page).file);
    F.looking = null;
    const t0 = Date.now();
    F.look_said = 'taking the look of ' + (e.label || e.id) + ': saving, building, starting the preview again…';
    const ok = await run(app, { play: false, stay: true, tests: false });
    const took = Math.round((Date.now() - t0) / 100) / 10;
    F.look_said = ok ? 'the look of ' + (e.label || e.id) + ' (' + look_words(app, e.type, e.look || {}) + ') taken in ' + took + ' s: saved, built, the preview started again and the four frames loaded again' : 'the look of ' + (e.label || e.id) + ' was not taken: Build or the preview said why above (' + took + ' s)';
    draw();
  }

  // ---- the whole, drawn ----

  function draw_all() {
    const a = app_now();
    draw_list();
    const fl = flow_now();
    // (Page mode: the strip's steps are the open flow's only while its app is the one in view)
    if (fl && F.mode === 'page' && app_of_open() === st.app) draw_steps($('chainbar'), $('chain'), fl, app_of_open());
    draw_middle();
    // (Who may: the crumb names the app and the view, as screen 15 draws it)
    if (F.mode === 'grants' && F.apps[F.grants_app]) $('crumb').textContent = S.app_of(st.model, F.grants_app).name + '  /  Who may';
    // (the header's Run: Run the flow, for an app in the new form)
    const rb = $('run');
    if (newform(a)) {
      rb.disabled = !!F.busy;
      rb.title = 'Save, build, start ' + a.name + ' in a preview and play its tests';
      rb.onclick = () => { if (!flow_now()) { const A = F.apps[a.id]; if (A.flows[0]) open_flow(a.id, A.flows[0].o.id, true); } run(a.id); };
    } else {
      rb.disabled = true;
      rb.title = 'Testing a running app against the design is not built yet';
      rb.onclick = null;
    }
    if (fl && F.mode !== 'page') { const A = F.apps[app_of_open()], ap = S.app_of(st.model, app_of_open()); $('file').textContent = '# ' + ap.folder + '/' + fl.file + '\n' + text_of(ap, fl.file); }
    if (F.check.length) $('status').textContent += ' · read back differently: ' + F.check.length;
  }

  // (a flow in the new form is chosen: page.js leaves the strip's steps to this)
  const owns_chain = () => !!flow_now() && app_of_open() === st.app;
  // (a file of a flow removed or renamed: Save takes it away)
  const gone = (app, file) => F.gone.has(app + '::' + file);
  const went = (app, file) => { F.gone.delete(app + '::' + file); };

  // What a page's group may be shown while, and read its grid's columns from (the group panel's
  // Shown while and Columns from): of what the page's flows take, ask or give. The tables taken as a
  // row; the outputs of rows given (a question's too) or taken from another flow; the inputs taken;
  // and the outputs a flow of the page gives with their columns
  function page_offers(app, page) {
    const A = F.apps[app];
    if (!A) return null;
    const fls = A.flows.filter((x) => x.o.page === page), rowed = [], ins = [], outs = [], given = [];
    // (a give's columns as a list of names; `columns: its-own`, a custom's own, names none here)
    const names = (c) => Array.isArray(c) ? c.map((y) => y && typeof y === 'object' ? String(y.column || y.id || '') : String(y)).filter(Boolean) : [];
    const cols_of = (o, id) => { const g = (o.gives || []).find((y) => y.id === id), q = (o.asks || []).find((y) => y.id === id); const a = names(g && g.columns); return a.length ? a : names(q && q.columns); };
    for (const x of fls) {
      for (const t of x.o.takes || []) if ('row' in t && !rowed.includes(t.row)) rowed.push(t.row);
      for (const i of page_inputs_taken(x.o)) if (!ins.includes(i)) ins.push(i);
      for (const g of x.o.gives || []) {
        if (g.shape === 'value') continue;
        if (!outs.some((y) => y.id === g.id)) outs.push({ id: g.id, by: x.o.label || x.o.id });
        if (!given.some((y) => y.id === g.id)) given.push({ id: g.id, by: x.o.label || x.o.id, columns: cols_of(x.o, g.id) });
      }
      for (const t of x.o.takes || []) {
        if (!('output' in t) || outs.some((y) => y.id === t.output)) continue;
        const from = A.flows.find((y) => y.o.id === t.flow), g = from && (from.o.gives || []).find((y) => y.id === t.output);
        if (!g || g.shape !== 'value') outs.push({ id: t.output, by: from ? from.o.label || from.o.id : t.flow || '' });
      }
    }
    return { rowed, ins, outs, given };
  }

  window.LoryFlow = { load, page_offers, opened, text_of, saved, problems, typed_checks, press_problem, draw: draw_all, owns_chain, gone, went, full, yaml, flow_file, from_described, described, graph_of, layout, state: F, state_of, run, build, said_of: said_now };
})();
