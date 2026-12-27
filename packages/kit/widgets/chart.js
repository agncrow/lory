// The kit's chart (manifests/chart.yaml): Kite's own chart program,
// lory/examples/page-charts/main.co, built for the web into its
// main_web/ (lory/packages/kite/web/build links it), which Myna links
// as its web/charts (an app it hosts serves it at /charts/), mounted in
// the widget's element by a page as
// `widget['chart', props = map[spec = …], on = map[pick = …]]` — the
// spec written by kit.charts (lory/packages/kit/charts.co). Myna links
// this module and chart.drawn.json into every app it hosts (widgets/):
// an app ships no chart program, widget or glue of its own.
//
// The page and the program speak as examples/page-charts/main.co says:
// the module gives the program `props` then the charts to draw (the
// page's JSON, with the colour behind the widget as `ground` — on a light
// page a dark one of its own, see ground_for), and the program prints
// `@height` (the canvas's height in CSS pixels, as its columns fall) and
// `@pick` (a press on a bar of a chart that offers its bars, sent to the
// page as `pick` with the chart's id and the bar's number). The bars of a candle
// chart the program asks the app for itself, where the spec says
// (`bars`, `candles`).
//
// A canvas is one WebGL context: a chart whose element left the page waits
// in a pool for the next mount, and a chart out of view is not stepped. A
// render may also turn a widget's element into another element (the page
// morphs what is there into what should be: a tab's chart into the next
// tab's header), keeping what the module put in it: such an element is no
// chart any more, so its canvas is taken out of it and pooled too, and if
// a later render makes it a chart again the module is told its new props
// (`update`), or nothing where they are the props it had: either way the
// module mounts it afresh (see the end of this file).
'use strict';

const LOADER = '/charts/crow.js';
const MODULE = '/charts/main.wasm';
const BUILD = 'cd lory/examples/page-charts && crow build --target web main.co';

let loading = null;
const pool = [];

// crow.js, loaded once: a classic script that declares `Crow` (one that
// did not load, from a server that was down, is asked for again by the
// next chart started)
function loaded() {
  if (loading) return loading;
  loading = new Promise((ok, no) => {
    if (typeof Crow !== 'undefined') return ok();
    // (a loader the grid's module is loading already is waited for: a
    // second would declare `Crow` again)
    const other = document.querySelector('script[src$="/crow.js"]');
    if (other) {
      const wait = setInterval(() => { if (typeof Crow !== 'undefined') { clearInterval(wait); ok(); } }, 50);
      other.addEventListener('load', () => ok());
      other.addEventListener('error', () => { clearInterval(wait); no(new Error('crow.js did not load')); });
      return;
    }
    const s = document.createElement('script');
    s.src = LOADER;
    s.onload = () => ok();
    s.onerror = () => { s.remove(); no(new Error('the charts are not built (' + LOADER + ' is missing): ' + BUILD)); };
    document.head.appendChild(s);
  });
  loading.catch(() => { loading = null; });
  return loading;
}

// the colour behind an element: the nearest background that is not see-through
function ground_of(el) {
  let at = el;
  while (at && at.nodeType === 1) {
    const m = /rgba?\((\d+),\s*(\d+),\s*(\d+)(?:,\s*([\d.]+))?\)/.exec(getComputedStyle(at).backgroundColor);
    if (m && (m[4] === undefined || Number(m[4]) > 0.99)) {
      return '#' + [m[1], m[2], m[3]].map((n) => Number(n).toString(16).padStart(2, '0')).join('');
    }
    at = at.parentElement;
  }
  return '#111827';
}

// the ground a chart is given: the colour behind it, or — on a light page
// (the reader's theme) — the program's own dark ground, since it draws
// dark panels and light inks: there a chart is a dark card
function ground_for(el) {
  const g = ground_of(el);
  const n = parseInt(g.slice(1), 16);
  const light = (0.2126 * ((n >> 16) & 255) + 0.7152 * ((n >> 8) & 255) + 0.0722 * (n & 255)) / 255;
  return light > 0.5 ? '#111827' : g;
}

// a chart canvas: its page, the element it is in, how to reach the page's
// handlers, the charts as last given, whether it zooms with the wheel
// (candles do; bars and lines leave the wheel to the page), whether it is
// in view, and why its program stopped, where it did
async function instance() {
  if (pool.length) return pool.pop();
  await loaded();
  const canvas = document.createElement('canvas');
  canvas.className = 'chart-canvas';
  canvas.style.cssText = 'display:block;width:100%;height:0;touch-action:none;border-radius:6px';
  const inst = { canvas, page: null, el: null, holder: null, send: null, known: null, active: false, zooms: false, seen: true, watch: null, stopped: '' };
  inst.page = await Crow.start({ canvas, module: MODULE, manual: true, said: (kind, text) => heard(inst, kind, text) });
  if (inst.stopped) throw new Error(inst.stopped);
  return inst;
}

// what the program printed
function heard(inst, kind, text) {
  if (kind !== 'log') {
    if (kind === 'error' || kind === 'stopped') console.error('chart: ' + text);
    if (kind === 'stopped') stopped(inst, text);
    return;
  }
  const at = text.indexOf(' ');
  const word = at < 0 ? text : text.slice(0, at);
  const rest = at < 0 ? '' : text.slice(at + 1);
  if (word === '@height') inst.canvas.style.height = Math.max(0, Number(rest) || 0) + 'px';
  if (word === '@pick' && inst.send) inst.send('pick', rest);
}

// the props applied: charts the program does not have yet are given it
function apply(inst, props) {
  const spec = typeof props.spec === 'string' ? props.spec : '';
  if (spec === inst.known) return;
  inst.known = spec;
  let words = spec;
  inst.zooms = false;
  try {
    const j = JSON.parse(spec);
    j.ground = ground_for(inst.el);
    inst.zooms = Array.isArray(j.charts) && j.charts.some((c) => c && c.kind === 'candles');
    if (inst.canvas.style.height === '0px' || inst.canvas.style.height === '0') inst.canvas.style.height = (Number(j.h) || 300) + 'px';
    words = JSON.stringify(j);
  } catch (e) {
    // (the program says the page gave no charts)
  }
  // (a finger drawn up or down bars and lines scrolls the page, as the
  // wheel over them does; candles are drawn and pinched themselves)
  inst.canvas.style.touchAction = inst.zooms ? 'none' : 'pan-y';
  inst.page.give({ type: 'props' });
  inst.page.give({ type: 'text', text: words });
}

// a frame a screen refresh while the chart is on the page and in view: the
// program draws when something happened
function loop(inst) {
  requestAnimationFrame((t) => {
    if (!inst.active) return;
    if (!inst.el || !inst.el.isConnected || inst.el.getAttribute('data-crow-widget') !== 'chart') {
      release(inst);
      return;
    }
    if (inst.seen) inst.page.step(t);
    loop(inst);
  });
}

function attach(inst, holder) {
  if (holder.failed) holder.el.textContent = '';
  holder.failed = '';
  holder.wait = 0;
  inst.el = holder.el;
  inst.holder = holder;
  inst.send = holder.send;
  inst.active = true;
  inst.seen = true;
  holder.el.appendChild(inst.canvas);
  if (typeof IntersectionObserver !== 'undefined') {
    inst.watch = new IntersectionObserver((entries) => {
      for (const entry of entries) inst.seen = entry.isIntersecting;
    }, { rootMargin: '200px' });
    inst.watch.observe(inst.canvas);
  }
  apply(inst, holder.props);
  loop(inst);
}

// a chart whose element left the page, or is a chart no more: its canvas
// out of the element and back in the pool (one whose program stopped draws
// nothing again, whatever it is given: it is let go)
function release(inst) {
  inst.active = false;
  if (inst.watch) inst.watch.disconnect();
  inst.watch = null;
  inst.canvas.remove();
  inst.canvas.style.height = '0';
  if (inst.holder) inst.holder.inst = null;
  inst.holder = null;
  inst.el = null;
  inst.send = null;
  inst.known = null;
  if (!inst.stopped) pool.push(inst);
}

// a program that stopped (charts it cannot read, a fault of its own): the
// chart's element says why, where a canvas would stand blank, until the
// page gives it other charts, which a program of their own draws
function stopped(inst, text) {
  inst.stopped = text || 'the program stopped';
  const holder = inst.holder;
  if (!holder) return;
  release(inst);
  failed(holder, 'the chart stopped: ' + inst.stopped, Infinity);
}

// a chart that has no canvas to draw in says why in its place; `after`: how
// long until it is tried again (milliseconds) with the charts it has
function failed(holder, why, after) {
  holder.pending = false;
  holder.failed = why;
  holder.again = performance.now() + after;
  // (the element may have become another meanwhile)
  if (holder.el.getAttribute('data-crow-widget') === 'chart') holder.el.textContent = why;
}

// a chart canvas put in the holder's element (one at a time is on its way)
function start(holder) {
  if (holder.inst || holder.pending) return;
  holder.pending = true;
  instance().then((inst) => {
    holder.pending = false;
    if (!holder.el.isConnected || holder.el.getAttribute('data-crow-widget') !== 'chart') {
      pool.push(inst);
      return;
    }
    holder.inst = inst;
    attach(inst, holder);
  }).catch((e) => {
    // (tried again after a second, then two, then four, to a minute: a
    // server that was down is up again, a browser that draws no WebGL is
    // not asked four times a second)
    holder.wait = Math.min(60000, holder.wait ? holder.wait * 2 : 1000);
    failed(holder, 'the chart did not load: ' + (e && e.message ? e.message : e), holder.wait);
  });
}

// a place the spec names for its bars ('' where it names none)
function named(props, key) {
  try {
    const j = JSON.parse(props && typeof props.spec === 'string' ? props.spec : '{}');
    return typeof j[key] === 'string' ? j[key] : '';
  } catch (e) {
    return '';
  }
}

export function mount(el, props, send) {
  const holder = { el, props, send, inst: null, pending: false, failed: '', again: 0, wait: 0 };
  el.__chart = holder;
  // (what Myna's room asks of a chart widget it stands out of its wall in
  // three dimensions: where the app answers a day's bars and every
  // symbol's candles — the places the spec names, which the program asks
  // too — and how the room tells it what its reader did: `pick id i`, a
  // bar of a chart pressed there, sent to the page as the program's own
  // pick is)
  el.__room = {
    get bars() { return named(holder.props, 'bars'); },
    get candles() { return named(holder.props, 'candles'); },
    told: (words) => {
      const w = String(words).split(' ');
      if (w[0] === 'pick' && w.length >= 3 && holder.send) holder.send('pick', w.slice(1).join(' '));
    },
  };
  // (the wheel over bars and lines is the page's: crow.js would keep it,
  // as it must for candles, which zoom with it)
  el.addEventListener('wheel', (e) => {
    if (holder.inst && !holder.inst.zooms) e.stopPropagation();
  }, { capture: true });
  start(holder);
}

export function update(el, props) {
  const holder = el.__chart;
  if (!holder) return;
  holder.props = props;
  if (holder.inst && holder.inst.active) apply(holder.inst, props);
  else start(holder);
}

// ---- charts the page did not tell the module of ----

// The page tells a module of a widget's props only when they differ from
// the last it told that element of. An element that was a chart, became
// another element and is a chart again with the props it had is told
// nothing, and holds no canvas (the module took it out when the element
// stopped being a chart). So the module looks itself, a few times a
// second, for chart elements it mounted once that hold no canvas now, and
// mounts them afresh with the props the element carries: one that failed
// when its time comes, saying why until then (its words may have gone with
// the element it was meanwhile).
setInterval(() => {
  for (const el of document.querySelectorAll('[data-crow-widget="chart"]')) {
    const holder = el.__chart;
    if (!holder || holder.inst || holder.pending) continue;
    if (holder.failed && performance.now() < holder.again) {
      if (el.textContent !== holder.failed) el.textContent = holder.failed;
      continue;
    }
    try {
      holder.props = JSON.parse(el.getAttribute('data-crow-props') || '{}');
    } catch (e) {
      continue;
    }
    start(holder);
  }
}, 250);

// ---- the page's keys, once ----

// crow.js listens for keys on the window, for every chart made, and stops
// a Backspace, a space or an arrow doing what the page would: a key typed
// anywhere but on a chart (or on the Code page's editor, which keeps its
// own) never reaches it
function ours(t) {
  if (!t || !t.tagName) return false;
  if (t.tagName === 'CANVAS' && (t.classList.contains('chart-canvas') || t.classList.contains('grid-canvas') || t.classList.contains('editor-canvas'))) return true;
  return t.tagName === 'TEXTAREA' && t.parentElement === document.body && t.style.opacity === '0';
}
document.addEventListener('keydown', (e) => { if (!ours(e.target)) e.stopPropagation(); });
document.addEventListener('keyup', (e) => { if (!ours(e.target)) e.stopPropagation(); });
