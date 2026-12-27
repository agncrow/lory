// Lory's drawn page, the host's script (Crow's one-view-design.md, phase 4).
//
// A served Crow app answers /_drawn<path> with index.html (CROW_DRAWN names
// this folder). This script opens <path>'s own socket with drawn=1 and
// changes=1 — the socket the HTML page opens, its session the same — and
// hands the program (build/main.wasm, Lory's `drawn` package) every
// message the server sends: the page's tree (on connecting, a page
// changed, a resync), then its values by id and the changes to it, keyed
// by where in the tree they are (a server from before changes sends the
// tree whole instead, which the program takes as well). What the program
// prints it does:
//
//   @send {json}      sent on the socket, numbered (`seq`): the page's own
//                     events, as the HTML page sends them; the program is
//                     told the number (`sent`)
//   @go address       a link followed: that page's socket opened instead,
//                     with no reload (a headset's session goes on), the
//                     address kept in step; what is no page of the app (a
//                     file it serves, another site) opened by the browser
//   @back             the page before, as the browser's Back
//   @panels …         where each panel hangs (what `lory_targets` maps by)
//   @targets [...]    what can be pressed, a box of the room's page each
//   @shown n          the panels stand as the server's first n trees,
//                     values and changes made them (a change is taken in,
//                     built and laid over frames: what is measured waits
//                     for this)
//
// For a run with nobody in the headset (over a cable, a desk's console):
// `drawn_reveal(name)` scrolls a control out of view (a `hidden` target)
// into it; `drawn_press` does so itself before it presses one.
// `drawn_press(name)` presses what `lory_targets()` names so (or its id,
// `grab:page`, `key:a`), as a controller's trigger presses it — the
// pointer on it, the trigger down a frame and up the next — and
// `drawn_type(words)` presses the drawn keyboard's keys for them (the
// focus in a field: the keyboard up; a character with no key is left out
// and named in `drawn_untyped`). Both answer a promise, true where every
// press was made. `drawn_settled()` says whether the page stands as the
// server last told it.
//
// Nothing here draws or lays out: the page is the program's to draw. The
// page stands alone — no HTML page is kept open beside it.
//
// What a desk measures it by, shown with ?stats (and read by
// `window.drawn_stats()`): each frame's own work (the program's frame and
// its WebGL calls: the requestAnimationFrame callback, a screen's or a
// headset's) and the time from one frame's start to the next's; each
// press's time to its change (the line sent, to the end of the frame that
// shows the server's answer to it: the program's `@shown`), and its two
// parts: the server's (`wait_*`, the line sent to the answer come) and
// the frames from the answer's coming to its showing (`shown_frames_*`,
// the one it came in counted: a desk's walk paces its frames itself, so
// these say what a headset's 72 a second make of it); the server's
// messages: their bytes, by kind, the time this page took to read each,
// and with CROW_DEV its render's time; and the worst frame's work from
// one taking a tree, values or changes in to the one that shows it (the
// program reads it, builds the controls it touched, lays them:
// `layout_*`, by kind).
'use strict';

const canvas = document.getElementById('room');
const said = document.getElementById('said');
const state = document.getElementById('state');
const stats_el = document.getElementById('stats');
const params = new URLSearchParams(location.search);

// the page drawn: this page's address less /_drawn
const page_of = () => (location.pathname.replace(/^\/_drawn/, '') || '/');
let path = page_of();
// a query, less what is this page's own
const query_in = (search) => {
  const q = new URLSearchParams(search);
  q.delete('stats');
  q.delete('enter');
  return q.toString();
};
const query_of = () => query_in(location.search);
// an address's path and its query (which may hold a `?` of its own), and
// the two written one way: addresses that say the same are the same text
const parts_of = (to) => { const i = to.indexOf('?'); return i < 0 ? [to, ''] : [to.slice(0, i), to.slice(i + 1)]; };
const address_in = (to) => { const [p, q] = parts_of(to), own = query_in(q); return p + (own ? '?' + own : ''); };

let room = null;            // the program
let ws = null;
let seq = 0;
let delay = 100;
let closing = false;        // the socket closed by us (another page), not lost
let linked = '';            // the link that led to this page, until its socket opens
let gone_to = '';           // the address this page was gone to by, a link's or Back's, until then
let come = false;           // the socket's page has told its tree
let panels = null;          // where the program says each panel hangs
let targets = [];           // what it says can be pressed

// ---- what is measured ----

const frames = [];          // ms of each frame's own work, the last 600
const intervals = [];       // ms from each frame's start to the next's, the last 600
const layouts = [];         // { kind, ms }: the worst frame from a message taken in to its showing
const parses = [];          // ms this page took to read each of the server's messages
let told_n = 0;             // the server's trees, values and changes given the program
let shown_n = 0;            // how many of them the program says it shows (`@shown`)
let laying = [];            // { kind, n, worst } of each message given, not yet shown
let last_start = null;
const changes = [];         // ms from a press's line to its change drawn
const waits = [];           // ms from a press's line to the server's answer to it, come
const spans = [];           // frames from an answer's coming to its showing, that one counted
const ticks = [];           // { bytes, ms } of each message the server sent by itself
const answers = [];         // { bytes, ms, kind } of each message that answered a press
const sent_at = new Map();  // seq -> when its line was sent
let owed = [];              // presses answered, waiting for the frame that shows the answer
const keep = (list, v, most) => { list.push(v); if (list.length > most) list.shift(); };
const pct = (list, p) => {
  if (!list.length) return null;
  const s = list.slice().sort((a, b) => a - b);
  return s[Math.min(s.length - 1, Math.floor(p * s.length))];
};
let last_bytes = 0;
// what the server last said of the page (its trees and values, as text):
// what a test reads the page by (`drawn_seen`)
const heard_lately = [];
window.drawn_seen = (words) => heard_lately.some((t) => t.includes(words));
window.drawn_heard = heard_lately;
window.drawn_sent = [];
let last_ack = 0;

// a frame's own work, timed about the callback that draws it (a screen's
// requestAnimationFrame, a headset's session's)
function timed(cb) {
  return (t, xr) => {
    const t0 = performance.now();
    if (last_start !== null) keep(intervals, t0 - last_start, 600);
    last_start = t0;
    cb(t, xr);
    const t1 = performance.now();
    keep(frames, t1 - t0, 600);
    if (laying.length) {
      const left = [];
      for (const l of laying) {
        l.worst = Math.max(l.worst, t1 - t0);
        if (l.n <= shown_n) keep(layouts, { kind: l.kind, ms: l.worst }, 200);
        else left.push(l);
      }
      laying = left;
    }
    if (owed.length) {
      const left = [];
      for (const o of owed) {
        if (o.n <= shown_n) keep(changes, t1 - o.t0, 200);
        else left.push(o);
      }
      owed = left;
    }
  };
}
const raf = window.requestAnimationFrame.bind(window);
window.requestAnimationFrame = (cb) => raf(timed(cb));
// (a headset's session's own: each session the page asks for is timed,
// whatever made it — a browser's, or Lory Studio's made-up headset)
if (navigator.xr && navigator.xr.requestSession) {
  const ask = navigator.xr.requestSession.bind(navigator.xr);
  navigator.xr.requestSession = async (...args) => {
    const session = await ask(...args);
    const own = session.requestAnimationFrame.bind(session);
    session.requestAnimationFrame = (cb) => own(timed(cb));
    return session;
  };
}

window.drawn_stats = () => {
  const r = (v) => (v === null ? null : Math.round(v * 100) / 100);
  const laid = (kind) => layouts.filter((l) => l.kind === kind).map((l) => l.ms);
  const bytes_of = (kind) => answers.filter((a) => a.kind === kind).map((a) => a.bytes);
  return {
    interval_median: r(pct(intervals, 0.5)), interval_p95: r(pct(intervals, 0.95)), interval_worst: r(pct(intervals, 1)),
    layout_tree_median: r(pct(laid('tree'), 0.5)), layout_tree_worst: r(pct(laid('tree'), 1)),
    layout_changes_median: r(pct(laid('changes'), 0.5)), layout_changes_worst: r(pct(laid('changes'), 1)),
    layout_values_median: r(pct(laid('values'), 0.5)), layout_values_worst: r(pct(laid('values'), 1)),
    parse_median: r(pct(parses, 0.5)), parse_worst: r(pct(parses, 1)),
    answer_kinds: answers.map((a) => a.kind), answer_bytes_median: pct(answers.map((t) => t.bytes), 0.5),
    answer_changes_bytes_worst: pct(bytes_of('changes'), 1), answer_tree_bytes_worst: pct(bytes_of('tree'), 1),
    frames: frames.length, frame_median: r(pct(frames, 0.5)), frame_p95: r(pct(frames, 0.95)), frame_worst: r(pct(frames, 1)),
    wait_median: r(pct(waits, 0.5)), wait_worst: r(pct(waits, 1)), shown_frames_median: pct(spans, 0.5), shown_frames_worst: pct(spans, 1),
    changes: changes.length, change_median: r(pct(changes, 0.5)), change_p95: r(pct(changes, 0.95)), change_worst: r(pct(changes, 1)),
    ticks: ticks.length, tick_bytes_median: pct(ticks.map((t) => t.bytes), 0.5), tick_bytes_worst: pct(ticks.map((t) => t.bytes), 1),
    tick_ms_median: r(pct(ticks.filter((t) => t.ms !== null).map((t) => t.ms), 0.5)), tick_ms_worst: r(pct(ticks.filter((t) => t.ms !== null).map((t) => t.ms), 1)),
    answers: answers.length, answer_bytes_worst: pct(answers.map((t) => t.bytes), 1),
    answer_ms_worst: r(pct(answers.filter((t) => t.ms !== null).map((t) => t.ms), 1)),
  };
};
// each frame's own work, the last 600 (ms), and the lines the program printed lately
window.drawn_frames = () => frames.map((v) => Math.round(v * 10) / 10);
window.drawn_reset = () => { frames.length = 0; changes.length = 0; waits.length = 0; spans.length = 0; ticks.length = 0; answers.length = 0; intervals.length = 0; layouts.length = 0; parses.length = 0; last_start = null; };
if (params.has('stats')) {
  stats_el.style.display = 'block';
  setInterval(() => {
    const s = window.drawn_stats();
    stats_el.textContent = `frame ${s.frame_median} ms · p95 ${s.frame_p95} · every ${s.interval_median} ms\npress→change ${s.change_median} ms · worst ${s.change_worst} · ${s.answer_bytes_median} B\nlaid: changes ${s.layout_changes_median} ms · tree ${s.layout_tree_median} ms\ntick ${s.tick_bytes_median} B · ${s.tick_ms_median} ms server`;
  }, 500);
}

function fail(text) {
  said.style.display = 'block';
  said.textContent = text;
}

// ---- the socket: the page's own, with drawn=1 ----

// the tab's session for a page is kept under its path, as the HTML page
// keeps it, so the drawn page and the HTML page of one tab are one session;
// and beside it where that session stands: its token, then the address the
// server says it has (no address: a page that carries no facts in one)
const key = () => 'crow-session:' + path;
const stands = () => 'crow-stands:' + path;
const stored = (k) => { try { return sessionStorage.getItem(k) || ''; } catch (e) { return ''; } };
const store = (k, v) => { try { if (v) sessionStorage.setItem(k, v); else sessionStorage.removeItem(k); } catch (e) {} };

// the session a socket brings, the tab's own. A page gone to starts from the
// address it was gone to by, where the tab's session stands at another: the
// server shows a session as it was left, address and all, and a link from
// one day of a page to the next had led nowhere. (One the HTML page left,
// whose address is not known here: Back brings it, as it does there, and a
// link does not)
function token() {
  const t = stored(key());
  if (!gone_to || !t) return t;
  const at = stored(stands());
  if (at === t || at === t + ' ' + address_in(gone_to)) return t;
  return linked || at.startsWith(t + ' ') ? '' : t;
}

function url_of() {
  const q = ['drawn=1', 'changes=1'];
  const t = token();
  if (t) q.push('t=' + encodeURIComponent(t));
  // (the address's query, which a session made anew starts from: a link's,
  // or the page's own with the server started again, the tab's session let go)
  const query = query_of();
  if (query) q.push('q=' + encodeURIComponent(query));
  return location.origin.replace(/^http/, 'ws') + '/_ws' + path + '?' + q.join('&');
}

function give(message) {
  if (room) room.give({ type: 'told', text: JSON.stringify(message) });
}

// the sockets opened and not yet closed: one, the page's own, once a
// change of page has settled (a sweep's link check counts them)
const sockets = new Set();
window.drawn_sockets = () => [...sockets].filter((k) => k.readyState <= 1).length;

function connect() {
  closing = false;
  come = false;
  // (one socket is the page's: one left for another page, `go`, neither
  // tells the program anything more nor is opened again when it closes.
  // It had done both: its close, coming after the next page's socket was
  // opened, opened one more, and every socket left open told the program
  // its own page's changes, each laid into the page shown)
  const sock = new WebSocket(url_of());
  ws = sock;
  sockets.add(sock);
  sock.addEventListener('close', () => sockets.delete(sock));
  state.textContent = 'connecting…';
  sock.onopen = () => {
    if (sock !== ws) return sock.close();
    delay = 100;
    linked = '';
    gone_to = '';
    state.textContent = path;
    give({ type: 'host', path });
    // (what was sent on the socket before this one is answered by the page
    // this one sends first, or was lost with it: nothing waits for it)
    sent_at.clear();
    if (seq) give({ type: 'ack', ack: seq });
  };
  sock.onclose = () => {
    if (sock !== ws || closing) return;
    // (a link to what the app serves and is no page of it, a file: no
    // socket ever opens for it, and it is the browser's to open)
    const to = linked;
    if (to) {
      fetch(to, { method: 'HEAD', credentials: 'same-origin' }).then((r) => {
        // (a page's socket may only be late: it is given a second and more)
        if (linked !== to || !r.ok || (/html/.test(r.headers.get('content-type') || '') && delay < 1000)) return;
        linked = '';
        // (from the page that holds the link, shown again)
        window.addEventListener('popstate', () => { location.href = to; }, { once: true });
        history.back();
      }).catch(() => {});
    }
    state.textContent = 'offline: trying again';
    // (said to the program, whose bar says it to a reader in a headset, and
    // which sends nothing until there is a socket again: `host`)
    give({ type: 'offline' });
    setTimeout(() => { if (sock === ws) connect(); }, Math.min(delay, 5000));
    delay *= 2;
  };
  sock.onmessage = (e) => {
    if (sock !== ws) return;
    const bytes = e.data.length;
    const p0 = performance.now();
    const msg = JSON.parse(e.data);
    keep(parses, performance.now() - p0, 400);
    if (msg.type === 'dev') {
      // (with CROW_DEV: the server's own time for the render it just sent)
      const p = msg.panel;
      if (p && typeof p.render_ms === 'number') {
        const into = last_ack ? answers : ticks;
        if (into.length && into[into.length - 1].ms === null) into[into.length - 1].ms = p.render_ms;
      }
      return;
    }
    if (msg.type === 'session') {
      store(key(), msg.token);
      store(stands(), msg.token);
      return;
    }
    if (msg.type === 'sign') { fetch(msg.url, { method: 'POST', credentials: 'same-origin' }); return; }
    if (msg.type === 'download') {
      const link = document.createElement('a');
      link.href = msg.url;
      link.download = msg.name;
      document.body.appendChild(link);
      link.click();
      link.remove();
      return;
    }
    if (msg.type === 'url') {
      // the page's address set by a handler: kept in this page's, under /_drawn
      const to = (msg.path || path);
      const target = '/_drawn' + (to === '/' ? '/' : to) + (msg.query ? '?' + msg.query : '');
      const t = stored(key());
      if (to !== path) {
        store(key(), '');
        store(stands(), '');
        path = to;
        store(key(), t);
      }
      store(stands(), t && t + ' ' + address_in(path + '?' + (msg.query || '')));
      history.replaceState(null, '', target + (params.has('stats') ? (target.includes('?') ? '&' : '?') + 'stats' : ''));
      document.getElementById('html').href = path + (msg.query ? '?' + msg.query : '');
      give({ type: 'url', path });
      return;
    }
    const told = msg.type === 'tree' || msg.type === 'values' || msg.type === 'changes';
    if (told) {
      if (msg.ack) {
        last_ack = msg.ack;
        const t0 = sent_at.get(msg.ack);
        if (t0 !== undefined) {
          sent_at.delete(msg.ack);
          owed.push({ t0, n: told_n + 1, f: frames.length });
          keep(waits, performance.now() - t0, 200);
        }
        keep(answers, { bytes, ms: null, kind: msg.type }, 400);
      } else {
        last_ack = 0;
        keep(ticks, { bytes, ms: null, kind: msg.type }, 400);
      }
      last_bytes = bytes;
    }
    // (with an answer, or alone where the title is all that changed)
    if (msg.head) document.title = (msg.head.title || path) + ' · drawn';
    // (the last tree as it came: what a profile hands the program again,
    // `studio.py profile --each`)
    if (msg.type === 'tree') { heard_lately.length = 0; window.drawn_tree_text = e.data; come = true; }
    if (told) keep(heard_lately, e.data, 40);
    if (told) { told_n += 1; laying.push({ kind: msg.type, n: told_n, worst: 0 }); }
    // (sends taken together are answered by the last one's number: those
    // before it are answered too)
    if (msg.ack) for (const n of [...sent_at.keys()]) if (n <= msg.ack) sent_at.delete(n);
    // (an answer to a send that changed nothing says its number alone)
    if (told || msg.type === 'head' || msg.type === 'ack') give(msg);
  };
}

// (`window.drawn_dry` set: what would be sent is kept in `drawn_sent` and
// not sent — a sweep presses a button that would change the app's data so,
// and reads what it would have sent)
window.drawn_dry = false;
function send(text) {
  let m;
  try { m = JSON.parse(text); } catch (e) { return; }
  if (window.drawn_dry) { keep(window.drawn_sent, JSON.stringify(Object.assign({ dry: true }, m)), 100); return; }
  if (!ws || ws.readyState !== 1) return;
  m.seq = ++seq;
  keep(window.drawn_sent, JSON.stringify(m), 100);
  sent_at.set(m.seq, performance.now());
  ws.send(JSON.stringify(m));
  // (the program is told the send's number and its event: a slider moved,
  // a field typed in or a box ticked is drawn as the reader left it until
  // the server's answer carries that number, `ack`)
  give({ type: 'sent', seq: m.seq, event: m.event });
}

// a link pressed, followed as the browser follows it on the HTML page: its
// address is read from this page's own, and one out of the app — another
// site, a letter to someone — is the browser's to open
function follow(href) {
  let to = null;
  const here = address_in(path + location.search);
  try { to = new URL(href, location.origin + here); } catch (e) { return; }
  // (a place in the page shown, or its top, `#`, is no other page: its socket
  // is not opened again)
  if (to.href.includes('#') && to.origin === location.origin && address_in(to.pathname + to.search) === here) return;
  if (to.origin === location.origin) go(to.pathname + to.search, true);
  else if (/^(https?|mailto|tel|sms):$/.test(to.protocol)) location.href = to.href;
}

// another page of the app: its socket opened instead, the address kept
function go(to, push) {
  const [p, q] = parts_of(to);
  if (push) history.pushState(null, '', '/_drawn' + p + (q ? '?' + q : '') + (params.has('stats') ? (q ? '&' : '?') + 'stats' : ''));
  path = p;
  document.getElementById('html').href = to;
  closing = true;
  if (ws) ws.close();
  linked = push ? to : '';
  gone_to = to;
  connect();
}
window.addEventListener('popstate', () => go(page_of() + (location.search || ''), false));

// ---- what the program prints ----

function heard(kind, text) {
  if (kind === 'error' || kind === 'stopped') return fail(kind === 'stopped' ? 'the drawn page stopped: ' + text : text);
  if (kind !== 'log') return;
  if (text.startsWith('@send ')) return send(text.slice(6));
  if (text.startsWith('@go ')) return follow(text.slice(4).trim());
  if (text === '@back') return history.back();
  if (text.startsWith('@panels ')) return hung(text.split(' '), text);
  if (text.startsWith('@shown ')) {
    shown_n = Number(text.slice(7)) || shown_n;
    for (const o of owed) if (o.n <= shown_n && !o.seen) { o.seen = true; keep(spans, frames.length - o.f + 1, 200); }
    return;
  }
  if (text.startsWith('@audit ')) {
    try { audit_got = JSON.parse(text.slice(7)); } catch (e) { audit_got = { error: String(e), text: text.slice(0, 400) }; }
    for (const ok of audit_waits.splice(0)) ok(audit_got);
    return;
  }
  if (text.startsWith('@targets ')) {
    try { targets = JSON.parse(text.slice(9)); } catch (e) { targets = []; }
    return;
  }
}

// where the program says each panel hangs (`@panels cols wide tall`, then
// nine numbers a panel: its top left corner, its top right, its bottom
// left, in the room's metres)
function hung(w, text) {
  const n = w.slice(4).map(Number), at = [];
  for (let k = 0; k * 9 + 8 < n.length; k++) at.push([n.slice(k * 9, k * 9 + 3), n.slice(k * 9 + 3, k * 9 + 6), n.slice(k * 9 + 6, k * 9 + 9)]);
  panels = { cols: Number(w[1]), wide: Number(w[2]), tall: Number(w[3]), at, sig: text };
}

// a box of the room's page as four corners in the room: top left, top
// right, bottom right, bottom left
function corners(b) {
  const k = Math.max(0, Math.min(panels.at.length - 1, Math.floor(b.x / panels.wide)));
  const p = panels.at[k], x0 = b.x - k * panels.wide;
  const at = (px, py) => [0, 1, 2].map((i) => p[0][i] + (p[1][i] - p[0][i]) * (px / panels.wide) + (p[2][i] - p[0][i]) * (py / panels.tall));
  return [at(x0, b.y), at(x0 + b.w, b.y), at(x0 + b.w, b.y + b.h), at(x0, b.y + b.h)];
}

// whether the page stands as the server last told it: its tree come and laid,
// and every line sent answered. A test asks before it reads the page: on a
// busy machine a page, or an answer, is seconds in coming
window.drawn_settled = () => come && shown_n >= told_n && !sent_at.size;

// a box of the room's page (left, top, width, height) as its four corners
// in the room (what a sweep sizes the words the program drew by)
window.drawn_corners = (b) => (panels ? corners({ x: b[0], y: b[1], w: b[2], h: b[3] }) : null);

// What the reader can press, each as four corners in the room's metres:
// what Lory Studio measures a room by (how many degrees a control takes
// from where its reader is).
window.lory_targets = () => {
  if (!panels) return [];
  // (a target `hidden` is laid but scrolled out of its panel's window: a
  // table's pager or sorts below what is shown; `drawn_reveal` brings it in)
  return targets.map((t) => ({ name: t.name, id: t.id, kind: 'target', quad: corners(t), hidden: !!t.hidden }));
};

// ---- presses made by the host (a run with nobody in the headset) ----

const frame_done = () => new Promise((ok) => {
  // (a frame of the headset's session, or the screen's; a second at most,
  // where a hidden page runs few)
  const t0 = frames.length + intervals.length;
  const end = performance.now() + 1000;
  const wait = () => ((frames.length + intervals.length) !== t0 || performance.now() > end ? ok() : setTimeout(wait, 4));
  wait();
});
const frames_done = async (n) => { for (let i = 0; i < n; i++) await frame_done(); };

// what can be pressed by that name or id, as the program last said
// (one shown before one scrolled out of its window)
const named_as = (name) => (t) => t.name === name || t.id === name;
const target_of = (name) => targets.find((t) => !t.hidden && t.name === name) || targets.find((t) => !t.hidden && t.id === name) || targets.find(named_as(name));

// a control scrolled out of its panel's window (a `hidden` target)
// brought into view: its panel scrolled to it, over the next frame.
// Answers whether there was one to bring
window.drawn_reveal = (name) => {
  const t = targets.find((u) => u.hidden && named_as(name)(u));
  if (!t || !room) return false;
  give({ type: 'reveal', id: t.id });
  return true;
};

// whether a control of that name (its words, or its id) can be pressed
window.drawn_named = (name) => !!target_of(name);
// the box of a control of that name, as the program last said it
window.drawn_target = (name) => target_of(name) || null;

window.drawn_press = async (name) => {
  let t = target_of(name);
  if (!t || !room) return false;
  if (t.hidden) {
    // (out of view: scrolled to first, as a reader would, then pressed)
    const id = t.id;
    window.drawn_reveal(id);
    for (let i = 0; i < 30 && t.hidden; i++) {
      await frame_done();
      t = targets.find((u) => u.id === id) || t;
    }
    if (t.hidden) return false;
    // (a column scrolled inside a scrolled panel settles a frame or two
    // after the panel: where the control came to rest is read again)
    await frames_done(4);
    t = targets.find((u) => u.id === id) || t;
    if (t.hidden) return false;
  }
  give({ type: 'press', x: t.x + t.w / 2, y: t.y + t.h / 2 });
  // (down the frame it is taken in, up the next)
  await frames_done(3);
  return true;
};

// What the program drew, written down (a sweep of the page checks it): every
// panel laid anew on the next frame, each text and box it drew with where
// it stands and what it is clipped to, each panel's window, what can be
// pressed and the tree's words node by node (main.co's `audit_said`).
// Answers a promise of it (null where none came in five seconds)
let audit_got = null;
const audit_waits = [];
window.drawn_audit = () => new Promise((ok) => {
  if (!room) return ok(null);
  audit_waits.push(ok);
  give({ type: 'audit' });
  setTimeout(() => { const i = audit_waits.indexOf(ok); if (i >= 0) { audit_waits.splice(i, 1); ok(null); } }, 5000);
});

// the faces the drawn keyboard shows on the other face of its keys, the
// shift pressed (gui.co's `_key_rows`): a letter's other case, and on the
// foot's row `-` `/` `:` under `_` `@` `+`
const shift_pairs = { '-': '_', '/': '@', ':': '+', '_': '-', '@': '/', '+': ':' };
const other_face = (face) => {
  if (face !== face.toLowerCase()) return face.toLowerCase();
  if (face !== face.toUpperCase()) return face.toUpperCase();
  return shift_pairs[face] || '';
};
// a control of that name drawn, waited for over a few frames (the keys
// are told again a frame or three after the shift turns them)
const named_soon = async (name, most) => {
  for (let i = 0; i < most && !target_of(name); i++) await frame_done();
  return !!target_of(name);
};

// the characters the last `drawn_type` found no key for, in order
window.drawn_untyped = [];

window.drawn_type = async (words) => {
  let all = true;
  window.drawn_untyped = [];
  for (const ch of String(words)) {
    const face = ch === ' ' ? 'space' : ch === '\n' ? '⏎' : ch;
    const name = 'key ' + face;
    // (the keyboard's shift is a lock: where the face wanted is on the
    // other face of the keys alone — a capital while small letters show,
    // `@` while `/` does — the shift is pressed before it and again after,
    // so it is left as it was found)
    const other = other_face(face);
    let shifted = false;
    if (!target_of(name) && other && target_of('key ' + other)) {
      await window.drawn_press('key ⇧');
      shifted = true;
      await named_soon(name, 30);
    }
    if (!target_of(name) || !(await window.drawn_press(name))) {
      all = false;
      window.drawn_untyped.push(ch);
    }
    await frames_done(1);
    if (shifted) {
      await window.drawn_press('key ⇧');
      await named_soon('key ' + other, 30);
    }
  }
  return all;
};

Crow.start({ canvas, module: '/_drawn/build/main.wasm', said: heard }).then(async (page) => {
  room = page;
  window.crow = page;
  connect();
  // (a headset's browser that refuses the session says why on the page:
  // a press that did nothing told the reader nothing)
  const refused = (what) => (e) => {
    const why = String(e && e.message ? e.message : e);
    said.style.display = 'block';
    said.textContent = 'The headset would not start ' + what + ': ' + why + (/not supported/i.test(why) ? '\nClose and reopen the browser, then press Enter ' + what + ' again.' : '');
    setTimeout(() => { said.style.display = 'none'; }, 12000);
  };
  // Enter VR: the headset's own world, the vr theme; Enter AR (where the
  // browser offers `immersive-ar`): the room seen through the drawing,
  // the ar theme — the program reads which from each frame (`blend`).
  // `?enter` (or `?enter=vr`) enters VR as the page opens, `?enter=ar` AR
  const enter = params.get('enter');
  if (await page.vr_supported()) {
    const vr = document.getElementById('vr');
    vr.style.display = 'block';
    vr.onclick = () => page.enter_vr().catch(refused('VR'));
    if (params.has('enter') && enter !== 'ar') page.enter_vr().catch(() => {});
  }
  if (page.ar_supported && await page.ar_supported()) {
    const ar = document.getElementById('ar');
    ar.style.display = 'block';
    ar.onclick = () => page.enter_ar().catch(refused('AR'));
    if (enter === 'ar') page.enter_ar().catch(() => {});
  }
}).catch((e) => fail(String(e && e.message ? e.message : e)));
document.getElementById('html').href = path + (query_of() ? '?' + query_of() : '');
