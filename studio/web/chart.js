// A chart of a design, drawn from real figures: candles, the lines over them, the
// volume under them, flat on every surface and, in a headset, with a third
// dimension that carries something of its own.
//
// A design says what a chart draws (`chart:` on an element of type chart):
//   sample: gp-daily            the real figures it is drawn with (samples/ID.yaml)
//   candles: daily              the size of a candle
//   lines: [vwap, lr20]         the lines over the candles
//   panes: [volume]             the panes under them
//   ladder: percent             the percent ladder down the left edge
//   marks: [high, low, last]    the marks on the candles
//   controls: [zoom-out, zoom-in, reset]
//   depth: volume-at-price      what the third dimension is, in VR and AR
//   depth-samples: [gp-hourly, gp-5m]   the nearer planes of `timeframes`
window.LoryChart = (() => {
  const UP = '#26a69a', DOWN = '#ef5350', VWAP = '#fbbf24', LR = '#e06bb0';
  // what the third dimension is, and what it says
  const DEPTHS = {
    flat: 'No depth: the chart as it is on a page.',
    'volume-at-price': 'Depth is the volume traded at each price: a shelf comes out of the price axis as far as the shares that changed hands there.',
    timeframes: 'Depth is the size of a candle: days at the back, hours in the middle, five minutes in front, on one price axis, so a level runs straight through all three.',
    'heavy-days-forward': 'Depth is a day\'s volume: a day that traded more stands nearer to you, a quiet one stays back.',
    layers: 'Depth is the kind of thing drawn: the grid at the back, then the candles, then the lines, the marks nearest.',
  };

  const has = (list, word) => Array.isArray(list) && list.includes(word);
  const et = (t, how) => new Intl.DateTimeFormat('en-US', { timeZone: 'America/New_York', ...how }).format(new Date(t));

  // the bars of a sample, each with the running VWAP and the 20-candle regression's end
  function prep(sample) {
    const bars = ((sample && sample.rows) || []).map((r) => ({ t: r[0], o: r[1], h: r[2], l: r[3], c: r[4], v: r[5] }));
    let pv = 0, vv = 0;
    bars.forEach((b, i) => {
      if (b.v > 0) { pv += b.c * b.v; vv += b.v; }
      b.vwap = vv ? pv / vv : null;
      const n = Math.min(20, i + 1);
      if (n >= 2) {
        const ys = bars.slice(i - n + 1, i + 1).map((x) => x.c), mx = (n - 1) / 2, my = ys.reduce((a, y) => a + y, 0) / n;
        let up = 0, down = 0;
        ys.forEach((y, k) => { up += (k - mx) * (y - my); down += (k - mx) * (k - mx); });
        b.lr = my + (up / down) * (n - 1 - mx);
      } else b.lr = null;
    });
    return bars;
  }

  // where things stand: the plot, the price scale, a candle's place
  function geom(bars, W, H, spec, range) {
    const axis = 46, top = 20, bottom = 16, vol = has(spec.panes, 'volume') ? Math.round(H * 0.17) : 0;
    const plot = W - axis, tall = H - top - bottom - vol;
    let lo = Math.min(...bars.map((b) => b.l)), hi = Math.max(...bars.map((b) => b.h));
    if (range) { lo = range[0]; hi = range[1]; } else { const pad = (hi - lo) * 0.07 || 1; lo -= pad; hi += pad; }
    const step = (plot - 14) / Math.max(1, bars.length);
    return { W, H, axis, top, bottom, vol, plot, tall, lo, hi, step, x: (i) => 5 + step * (i + 0.5), y: (p) => top + (hi - p) / (hi - lo) * tall, vmax: Math.max(1, ...bars.map((b) => b.v)) };
  }

  const n2 = (v) => (Math.round(v * 100) / 100).toFixed(2);
  const short = (v) => v >= 1e6 ? Math.round(v / 1e6) + 'M' : v >= 1e3 ? Math.round(v / 1e3) + 'K' : String(Math.round(v));
  const words = (x, y, text, more) => '<text x="' + x.toFixed(1) + '" y="' + y.toFixed(1) + '" ' + (more || '') + '>' + text + '</text>';

  // ---- the parts of a chart, each a piece of SVG ----

  function grid(bars, g, spec) {
    let out = '';
    const span = g.hi - g.lo, tick = [0.01, 0.02, 0.05, 0.1, 0.2, 0.25, 0.5, 1, 2, 5, 10, 20, 50].find((s) => span / s <= 7) || 100;
    for (let p = Math.ceil(g.lo / tick) * tick; p < g.hi; p += tick) {
      const y = g.y(p);
      out += '<line x1="0" x2="' + g.plot + '" y1="' + y.toFixed(1) + '" y2="' + y.toFixed(1) + '" class="c-grid"/>' + words(g.plot + 5, y + 3, n2(p), 'class="c-dim"');
    }
    out += '<line x1="' + g.plot + '" x2="' + g.plot + '" y1="' + g.top + '" y2="' + (g.H - g.bottom) + '" class="c-edge"/>';
    if (g.vol) out += '<line x1="0" x2="' + g.W + '" y1="' + (g.top + g.tall) + '" y2="' + (g.top + g.tall) + '" class="c-edge"/>' + words(g.plot + 5, g.top + g.tall + 11, short(g.vmax), 'class="c-dim"');
    // (the days, or the hours, along the bottom)
    const every = Math.max(1, Math.round(bars.length / 4)), small = bars.length > 1 && bars[1].t - bars[0].t < 86400000 * 0.9;
    bars.forEach((b, i) => {
      if (i % every !== Math.floor(every / 2)) return;
      out += words(g.x(i), g.H - 4, small ? et(b.t, { month: 'numeric', day: 'numeric', hour: '2-digit', minute: '2-digit', hour12: false }).replace(',', '') : et(b.t, { month: 'numeric', day: 'numeric' }), 'class="c-dim" text-anchor="middle"');
    });
    return out;
  }

  // the percent ladder: 0% at the close before the last candle
  function ladder(bars, g) {
    if (bars.length < 2) return '';
    const base = bars[bars.length - 2].c;
    let out = '';
    for (const pc of [-75, -50, -25, 0, 25, 50, 100, 150, 200, 300]) {
      const p = base * (1 + pc / 100);
      if (p <= g.lo || p >= g.hi) continue;
      const y = g.y(p);
      out += words(3, y + 3, (pc > 0 ? '+' : '') + pc + '%', 'class="c-ladder"');
      if (pc === 0) out += '<line x1="26" x2="' + g.plot + '" y1="' + y.toFixed(1) + '" y2="' + y.toFixed(1) + '" class="c-zero"/>';
    }
    return out;
  }

  function candle(b, i, g) {
    const x = g.x(i), w = Math.max(1.5, g.step * 0.64), c = b.c >= b.o ? UP : DOWN, y1 = g.y(Math.max(b.o, b.c)), y2 = g.y(Math.min(b.o, b.c));
    return '<line x1="' + x.toFixed(1) + '" x2="' + x.toFixed(1) + '" y1="' + g.y(b.h).toFixed(1) + '" y2="' + g.y(b.l).toFixed(1) + '" stroke="' + c + '" stroke-width="1"/>'
      + '<rect x="' + (x - w / 2).toFixed(1) + '" y="' + y1.toFixed(1) + '" width="' + w.toFixed(1) + '" height="' + Math.max(1, y2 - y1).toFixed(1) + '" fill="' + c + '"/>';
  }

  function volume_bar(b, i, g) {
    if (!g.vol) return '';
    const x = g.x(i), w = Math.max(1.5, g.step * 0.64), tall = Math.max(0.6, (b.v / g.vmax) * (g.vol - 6)), floor = g.top + g.tall + g.vol;
    return '<rect x="' + (x - w / 2).toFixed(1) + '" y="' + (floor - tall).toFixed(1) + '" width="' + w.toFixed(1) + '" height="' + tall.toFixed(1) + '" fill="' + (b.c >= b.o ? UP : DOWN) + '" opacity=".75"/>';
  }

  const candles = (bars, g) => bars.map((b, i) => candle(b, i, g) + volume_bar(b, i, g)).join('');

  function lines(bars, g, spec) {
    const path = (key, colour) => {
      const pts = bars.map((b, i) => b[key] == null ? '' : g.x(i).toFixed(1) + ',' + g.y(Math.min(g.hi, Math.max(g.lo, b[key]))).toFixed(1)).filter(Boolean);
      return pts.length > 1 ? '<polyline fill="none" stroke="' + colour + '" stroke-width="1.5" stroke-linejoin="round" points="' + pts.join(' ') + '"/>' : '';
    };
    return (has(spec.lines, 'vwap') ? path('vwap', VWAP) : '') + (has(spec.lines, 'lr20') ? path('lr', LR) : '');
  }

  function marks(bars, g, spec) {
    let out = '';
    const hi = bars.reduce((a, b, i) => (b.h > bars[a].h ? i : a), 0), lo = bars.reduce((a, b, i) => (b.l < bars[a].l ? i : a), 0);
    if (has(spec.marks, 'high')) out += words(g.x(hi) - 4, g.y(bars[hi].h) - 3, n2(bars[hi].h), 'class="c-mark" text-anchor="end"');
    if (has(spec.marks, 'low')) out += words(g.x(lo) - 4, g.y(bars[lo].l) + 9, n2(bars[lo].l), 'class="c-mark" text-anchor="end"');
    if (has(spec.marks, 'last')) {
      const b = bars[bars.length - 1], y = g.y(b.c), c = b.c >= b.o ? UP : DOWN;
      out += '<line x1="0" x2="' + g.plot + '" y1="' + y.toFixed(1) + '" y2="' + y.toFixed(1) + '" stroke="' + c + '" stroke-width="1" stroke-dasharray="3 3" opacity=".8"/>'
        + '<rect x="' + (g.plot + 1) + '" y="' + (y - 8).toFixed(1) + '" width="' + (g.axis - 2) + '" height="16" rx="2" fill="' + c + '"/>' + words(g.plot + g.axis / 2, y + 3.5, n2(b.c), 'class="c-tag" text-anchor="middle"');
    }
    return out;
  }

  const svg = (g, inner, fixed) => '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ' + g.W + ' ' + g.H + '"' + (fixed ? ' width="' + g.W + '" height="' + g.H + '"' : '') + '>' + inner + '</svg>';
  const make = (cls, html) => { const d = document.createElement('div'); d.className = cls; if (html) d.innerHTML = html; return d; };

  function header(sample, spec, extra) {
    const head = make('c-head');
    head.innerHTML = '<strong>' + ((sample && sample.symbol) || '') + '</strong><span>' + (spec.candles || (sample && sample.bars) || '') + '</span>' + (extra ? '<em>' + extra + '</em>' : '');
    if (Array.isArray(spec.controls) && spec.controls.length) {
      const zoom = make('c-zoom');
      for (const c of spec.controls) zoom.append(make('', { 'zoom-out': '−', 'zoom-in': '+', reset: '↺' }[c] || c));
      head.append(zoom);
    }
    return head;
  }

  // ---- the chart, flat: what a page shows ----

  function flat(sample, spec, narrow) {
    const box = make('chart-real'), bars = prep(sample);
    box.append(header(sample, spec));
    if (!bars.length) { box.append(make('c-none', 'no sample `' + (spec.sample || '') + '` in the design\'s samples/')); return box; }
    const g = geom(bars, narrow ? 340 : 560, narrow ? 250 : 300, spec);
    box.append(make('c-plot', svg(g, grid(bars, g, spec) + candles(bars, g) + lines(bars, g, spec) + (spec.ladder === 'percent' ? ladder(bars, g) : '') + marks(bars, g, spec))));
    return box;
  }

  // ---- the chart with a third dimension ----

  const W3 = 560, H3 = 320;
  const plane = (g, inner, z, cls) => { const p = make('c-plane' + (cls ? ' ' + cls : ''), svg(g, inner, true)); p.style.transform = 'translateZ(' + z + 'px)'; return p; };

  // `samples` names every sample of the application; `turn` is [yaw, pitch], kept by the caller
  function deep(sample, spec, samples, turn) {
    const kind = DEPTHS[spec.depth] ? spec.depth : 'flat', bars = prep(sample);
    const box = make('chart-real deep'), body = make('c-body');
    box.append(header(sample, spec, kind === 'flat' ? '' : kind));
    box.append(body);
    if (!bars.length) { body.append(make('c-none', 'no sample `' + (spec.sample || '') + '`')); return box; }
    const g = geom(bars, W3, H3, spec);
    body.style.width = W3 + 'px'; body.style.height = H3 + 'px';
    const whole = () => grid(bars, g, spec) + candles(bars, g) + lines(bars, g, spec) + (spec.ladder === 'percent' ? ladder(bars, g) : '') + marks(bars, g, spec);
    const back = make('c-back'); body.append(back);

    if (kind === 'flat') body.append(plane(g, whole(), 0));

    if (kind === 'layers') {
      body.append(plane(g, grid(bars, g, spec) + (spec.ladder === 'percent' ? ladder(bars, g) : ''), 0));
      body.append(plane(g, candles(bars, g), 34), plane(g, lines(bars, g, spec), 68), plane(g, marks(bars, g, spec), 102));
    }

    if (kind === 'heavy-days-forward') {
      body.append(plane(g, grid(bars, g, spec) + lines(bars, g, spec) + (spec.ladder === 'percent' ? ladder(bars, g) : ''), 0));
      const vs = bars.map((b) => Math.log(Math.max(1, b.v))), least = Math.min(...vs), most = Math.max(...vs);
      bars.forEach((b, i) => body.append(plane(g, candle(b, i, g) + volume_bar(b, i, g), Math.round(4 + 130 * (vs[i] - least) / ((most - least) || 1)))));
      body.append(plane(g, marks(bars, g, { marks: has(spec.marks, 'last') ? ['last'] : [] }), 0));
    }

    if (kind === 'volume-at-price') {
      body.append(plane(g, whole(), 0));
      const levels = (sample.levels || []).filter((l) => l[0] > g.lo && l[0] < g.hi), most = Math.max(1, ...levels.map((l) => l[1]));
      const row = levels.length > 1 ? Math.abs(g.y(levels[1][0]) - g.y(levels[0][0])) : 6, last = bars[bars.length - 1].c;
      for (const [price, vol] of levels) {
        const far = Math.round(6 + 190 * Math.sqrt(vol / most)), y = g.y(price) - row / 2, at = Math.abs(price - last) <= (levels[1][0] - levels[0][0]) / 2;
        // (a shelf out of the axis, as far as the volume at its price, and the face at its end)
        const shelf = make('c-shelf' + (at ? ' at' : '')), face = make('c-face' + (at ? ' at' : ''));
        shelf.style.cssText = 'left:' + g.plot + 'px;top:' + (y + row).toFixed(1) + 'px;width:' + g.axis + 'px;height:' + far + 'px;';
        face.style.cssText = 'left:' + g.plot + 'px;top:' + y.toFixed(1) + 'px;width:' + g.axis + 'px;height:' + Math.max(1, row - 1).toFixed(1) + 'px;transform:translateZ(' + far + 'px);';
        body.append(shelf, face);
      }
    }

    if (kind === 'timeframes') {
      const near = (Array.isArray(spec['depth-samples']) ? spec['depth-samples'] : []).map((id) => samples && samples[id]).filter(Boolean);
      const all = [sample, ...near], each = all.map(prep), range = [g.lo, g.hi];
      each.forEach((bs, k) => {
        if (!bs.length) return;
        const gk = geom(bs, W3, H3, spec, range), last = k === each.length - 1;
        const inner = (k === 0 ? grid(bs, gk, spec) + (spec.ladder === 'percent' ? ladder(bs, gk) : '') : '') + candles(bs, gk) + lines(bs, gk, spec) + (last ? marks(bs, gk, { marks: has(spec.marks, 'last') ? ['last'] : [] }) : '')
          + words(8, 14, all[k].bars || '', 'class="c-name"');
        body.append(plane(gk, inner, k * 120, k ? 'glass' : ''));
      });
    }

    // (the chart turned by a drag: in a headset, a step to its side)
    const set = () => { body.style.transform = 'rotateX(' + (-turn[1]) + 'deg) rotateY(' + turn[0] + 'deg)'; };
    set();
    body.onpointerdown = (ev) => {
      ev.preventDefault(); ev.stopPropagation();
      body.setPointerCapture(ev.pointerId);
      let x = ev.clientX, y = ev.clientY;
      body.onpointermove = (e2) => { turn[0] = Math.max(-75, Math.min(75, turn[0] + (e2.clientX - x) * 0.35)); turn[1] = Math.max(-60, Math.min(60, turn[1] + (e2.clientY - y) * 0.35)); x = e2.clientX; y = e2.clientY; set(); };
      body.onpointerup = () => { body.onpointermove = body.onpointerup = null; };
    };
    return box;
  }

  return { DEPTHS, flat, deep, prep };
})();
