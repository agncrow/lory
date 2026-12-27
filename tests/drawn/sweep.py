"""A sweep of a real app's pages, each drawn (Lory's drawn page,
packages/drawn) and held against its HTML page, in Lory Studio's made-up
headset. For every page a sweep file names, the HTML page is opened and its
words read, then its drawn page (`/_drawn<path>`) is entered and the drawn
program asked what it drew (`drawn_audit()`: every text and box of a frame
laid anew, where each stands and what it is clipped to, each panel's
window, what can be pressed, and the tree's words node by node). It checks
four things a page and reports the faults of each:

  content      every node of the tree is drawn (none a placeholder, none
               dropped: its words are among what was drawn), each table's
               shown columns' cells drawn, and the HTML page's words found
               among the drawn page's (what is not is listed)
  layout       no words overlapping other words, cut by the box they are
               clipped to, or standing past their panel's edge; no box
               standing past it
  function     (with --function) each control does what the HTML one does:
               a link goes to its page and Back returns, tabs and radios
               choose, a select opens and chooses, a field raises the drawn
               keyboard, a disclosure opens, a table's pager, sort, columns
               and rows answer; a button (or a row's action) pressed sends
               the event its HTML click sends — pressed dry (`drawn_dry`:
               what would be sent kept, not sent), so no data of the app is
               changed; what the sweep file names `never` (an order's BUY
               and SELL) is not pressed at all, only found drawn and sized
  legibility   words at or above 14 dp tall, targets at or above 48 dp (as
               Studio measures them: walk.js's `sized`)
  ar           (with --theme ar) the page entered in AR (the room seen
               through the drawing) is drawn in the ar theme: no box drawn
               pure black, every word's ground (the boxes under it, laid
               one over another) opaque and above black, and every word
               reading at 4.5:1 or more against it
  stand out    (with --function, on a page with a chart widget) its Stand
               out stands it on a panel of its own beside the page (drawn
               there, bigger, legible, its charts still targets, a box in
               the page that puts it back, nothing sent), it stays out
               across a link and Back, and Put back returns it

Usage (from Lory's root, the app served with CROW_DRAWN naming a drawn
page's folder):

    python3 -I tests/drawn/sweep.py tests/drawn/sweep_finchdash.json --at http://127.0.0.1:3991
    python3 -I tests/drawn/sweep.py SWEEP.json --at URL --page /reports     one page (fast)
    python3 -I tests/drawn/sweep.py SWEEP.json --at URL --function          the controls pressed too (slow)
    python3 -I tests/drawn/sweep.py SWEEP.json --at URL --theme ar          entered in AR, its theme checked too
    --json FILE writes the whole report; --shots DIR keeps a picture of each page drawn

It exits 1 where any page has a fault of the kinds checked (`--allow FILE`:
a JSON of faults known and let by, by page and kind).
"""
import argparse
import base64
import json
import math
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'studio'))
import studio  # noqa: E402

# what a placeholder says (drawing.co's and widgets.co's): a node drawn as one is not drawn
PLACEHOLDERS = ['a node this renderer does not know', 'an HTML element of its own, not a Crow control', 'its children:',
                'a control this renderer does not know', 'no line of it is a column of its frame', 'which this page does not draw',
                'its props name no charts', 'a picture with no address', 'reading what it is drawn as…',
                'what it is drawn as did not come']
TEXT_DP = 14.0
TARGET_DP = 48.0
# the ar theme's grounds: opaque, and no channel under this (black is
# nothing on a see-through display); words read at this contrast or more
GROUND_LEAST = 0.12
CONTRAST_LEAST = 4.5
# a box drawn this dark is black
BLACK = 0.02

# the helpers the sweep runs in the page: frames pumped while a promise is
# kept (the made-up headset's clock is the sweep's), a condition waited for
HELPERS = r"""
window.__sw = window.__sw || (() => {
  const sleep = (ms) => new Promise((ok) => setTimeout(ok, ms));
  const pump = () => { const s = window.LoryHeadset && LoryHeadset.now; if (s && s.inside) s.pump(); };
  return {
    sleep, pump,
    // (in a real headset the frames are its own, 72 a second: waited for, not pumped)
    async frames(n, pause = 3) { const real = !window.LoryHeadset; for (let i = 0; i < n; i++) { pump(); await sleep(real ? 16 : pause); } },
    async pumped(p, most = 2000) {
      let done = false, v = null;
      p.then((x) => { done = true; v = x; }, (e) => { done = true; v = { error: String(e) }; });
      for (let i = 0; i < most && !done; i++) { pump(); await sleep(4); }
      return v;
    },
    async until(f, most_ms = 5000) {
      const end = Date.now() + most_ms;
      while (Date.now() < end) { let yes = false; try { yes = f(); } catch (e) {} if (yes) return true; pump(); await sleep(10); }
      return false;
    },
    targets() { return (typeof lory_targets === 'function' ? lory_targets() : []); },
    // (a page has its bar's targets before it has its tree; an app may serve an older drawn page, which
    // says only that a tree came)
    stands() { return !!window.crow && this.targets().length > 0 && (window.drawn_settled ? drawn_settled() : !!window.drawn_tree_text); },
    named(n) { return this.targets().filter((t) => t.name === n); },
  };
})();
"""


def norm_tokens(words):
    return re.findall(r'[0-9a-z]+', (words or '').lower().replace('−', '-'))


class Swept:
    def __init__(self, args):
        self.args = args
        self.chrome = studio.Chrome(show=args.show, size=(1400, 1000), at=args.at)
        self.tab = self.chrome.tab()
        self.tab.ask('Page.enable')
        self.tab.ask('Runtime.enable')
        src = studio.read(os.path.join(studio.WEB, 'headset.js')) + '\n' + studio.read(os.path.join(studio.WEB, 'walk.js')) + '\nLoryHeadset.simulate();\n' + HELPERS
        self.tab.ask('Page.addScriptToEvaluateOnNewDocument', {'source': src})

    def js(self, code, timeout=60):
        return self.tab.evaluate(code, timeout=timeout)

    def go(self, url):
        self.tab.ask('Page.navigate', {'url': url})
        till = time.time() + 40
        time.sleep(0.2)
        while True:
            try:
                if self.js('document.readyState') == 'complete':
                    break
            except studio.Refused:
                pass
            if time.time() > till:
                raise studio.Refused('the page did not load: ' + url)
            time.sleep(0.1)

    def opened(self, url):
        """A page opened, and there: one the browser could not open (it stands on an error page of
        its own then) or the app answers with an error is said to be that, not read as the page."""
        self.go(url)
        kind, status = self.js("[location.protocol, (performance.getEntriesByType('navigation')[0] || {}).responseStatus || 0]")
        if kind == 'chrome-error:':
            raise studio.Refused('%s could not be opened' % url)
        if status >= 400:
            raise studio.Refused('the app answered %d at %s' % (status, url))

    def opened_drawn(self, url):
        """A drawn page opened, and the program that draws it there: that is a build of examples/drawn, which a clone
        of Lory has none of, and without it the page stands black and nothing on it says why."""
        self.opened(url)
        if self.js("""(performance.getEntriesByType('resource').find((e) => new URL(e.name).pathname === '/_drawn/build/crow.js')
          || {}).responseStatus || 0""") >= 400:
            raise studio.Refused("Lory's drawn page is not built (cd examples/drawn && crow build --target web main.co, in Lory)")

    def close(self):
        self.chrome.close()

    # ---- the HTML page ----

    def html_page(self, url):
        self.opened(url)
        time.sleep(self.args.settle)
        return self.js(r"""(() => {
          const shown = (e) => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e); return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };
          const words = [document.body.innerText];
          for (const e of document.querySelectorAll('input, textarea')) if (shown(e) && e.type !== 'hidden' && e.type !== 'password') words.push(e.value || '');
          for (const e of document.querySelectorAll('select')) if (shown(e) && e.selectedOptions[0]) words.push(e.selectedOptions[0].text);
          const count = (q) => [...document.querySelectorAll(q)].filter(shown).length;
          // (what a reader can press without scrolling: the first screen's controls, by their words)
          const first = [];
          for (const e of document.querySelectorAll('button, a[href], summary, [role=tab]')) {
            if (!shown(e)) continue;
            const r = e.getBoundingClientRect();
            // (a drawn panel shows 720 dp of a page drawn at 1.45 dp a CSS pixel: its top 496 px)
            if (r.bottom <= 0 || r.top >= Math.min(innerHeight, 496) || r.right <= 0 || r.left >= innerWidth) continue;
            const name = (e.innerText || '').replace(/\s+/g, ' ').trim();
            if (name) first.push(name);
          }
          return {first: first, words: words.join('\n'), controls: {buttons: count('button'), links: count('a[href]'), inputs: count('input:not([type=hidden]), textarea'), selects: count('select'), tables: count('table'), canvases: count('canvas'), svgs: count('svg'), imgs: count('img')}};
        })()""")

    # ---- the drawn page ----

    def drawn_page(self, url):
        self.opened_drawn(url)
        ok = self.js("__sw.until(() => __sw.stands(), 60000)", timeout=70)
        if not ok:
            raise studio.Refused('the drawn page did not stand in 60 s: its tree told and laid, and something of it to press')
        self.js("LoryHeadset.now.enter(window.crow, %s).then(() => __sw.frames(30))" % json.dumps(self.args.theme), timeout=60)
        self.settle()

    def settle(self, frames=40):
        # (what was sent answered and shown, on a busy machine seconds later; then a widget's
        # descriptor, its bars, a picture: fetched; frames pumped while they come)
        self.js("__sw.until(() => __sw.stands(), 20000)", timeout=30)
        self.js("(async () => { for (let i = 0; i < %d; i++) { __sw.pump(); await __sw.sleep(15); } })()" % frames, timeout=60)

    def audit(self):
        got = self.js("__sw.pumped(drawn_audit()).then((a) => JSON.stringify(a))", timeout=60)
        a = json.loads(got) if got else None
        if not a:
            raise studio.Refused('the drawn page said nothing of what it drew (no `@audit`: an old build?)')
        # the words' sizes and the targets' from where the head is (Studio's own measure)
        a['sized'] = json.loads(self.js(r"""(() => {
          const m = LoryHeadset.now.pose().head, head = [m[12], m[13], m[14]];
          const texts = [];
          (%s).forEach((t, i) => { const q = drawn_corners([t[0], t[1], Math.max(t[2], 1), t[3]]); if (q) texts.push({name: String(i), kind: 'text', quad: q}); });
          return JSON.stringify({texts: LoryWalk.sized(texts, head).map((s) => [Number(s.name), s.dp_h]),
                                 targets: LoryWalk.sized(lory_targets(), head).map((s) => [s.name, s.dp_w, s.dp_h, s.least])});
        })()""" % json.dumps(a['texts'])))
        return a

    def shot(self, path):
        url = self.js("(() => { const c = LoryHeadset.now.shoot('left', 1400); return c ? c.toDataURL('image/png') : ''; })()")
        if url:
            with open(path, 'wb') as f:
                f.write(base64.b64decode(url.split(',', 1)[1]))


class OnQuest(Swept):
    """The same sweep in a real headset's browser, over the cable
    (`--quest`): each page opened there, its VR session entered (the press
    it needs given by DevTools), the drawn page asked what it drew and its
    controls pressed by name (`drawn_press`), so nobody wears it. The
    headset is kept lit while it runs (its proximity sensor answered for)
    and the sensor given back after. What a headset's own frames cost is
    read beside each page; legibility is the made-up headset's to measure
    (where the reader stands is not a headset's on a desk)."""

    def __init__(self, args):
        self.args = args
        self.hs = studio.Headset()
        print('-- in the headset on the cable: ' + self.hs.name())
        studio.adb('shell', 'am', 'broadcast', '-a', 'com.oculus.vrpowermanager.prox_close')
        studio.adb('shell', 'input', 'keyevent', 'KEYCODE_WAKEUP')
        port = int(args.at.rsplit(':', 1)[1].split('/')[0])
        if port not in self.hs.reverses():
            studio.adb('reverse', 'tcp:%d' % port, 'tcp:%d' % port)
        self.src = studio.read(os.path.join(studio.WEB, 'walk.js')) + '\n' + HELPERS
        if not self.hs.tabs():
            studio.adb('shell', 'am', 'start', '-a', 'android.intent.action.VIEW', '-d', args.at + '/')
            time.sleep(8)

    def js(self, code, timeout=60, gesture=False):
        return self.hs.run(code, timeout=timeout, gesture=gesture)

    def go(self, url):
        tab, _ = self.hs.tab()
        tab.ask('Page.navigate', {'url': url}, 15)
        till = time.time() + 40
        time.sleep(0.4)
        while True:
            try:
                if self.js('document.readyState') == 'complete':
                    break
            except studio.Refused:
                pass
            if time.time() > till:
                raise studio.Refused('the page did not load in the headset: ' + url)
            time.sleep(0.2)
        self.js(self.src + '\n1')

    def drawn_page(self, url):
        self.opened_drawn(url)
        if not self.js("__sw.until(() => __sw.stands(), 60000)", timeout=70):
            raise studio.Refused('the drawn page did not stand in 60 s: its tree told and laid, and something of it to press (is the headset\'s browser in front?)')
        try:
            self.js("window.crow.enter_%s().then(() => 1)" % self.args.theme, timeout=30, gesture=True)
        except studio.Refused as e:
            raise studio.Refused('the headset would not start %s: %s (its browser closed and opened again clears a session left behind)' % (self.args.theme.upper(), e))
        self.js("__sw.sleep(1200)")
        ran = self.js("(async () => { drawn_reset(); await __sw.sleep(1000); return drawn_stats().frames; })()")
        if not ran:
            raise studio.Refused('in VR, but no frame is drawn (a boundary or system dialog over it in the headset?)')
        self.settle()

    def audit(self):
        got = self.js("__sw.pumped(drawn_audit()).then((a) => JSON.stringify(a))", timeout=60)
        a = json.loads(got) if got else None
        if not a:
            raise studio.Refused('the drawn page said nothing of what it drew (no `@audit`: an old build?)')
        a['sized'] = None
        s = json.loads(self.js("JSON.stringify(drawn_stats())"))
        a['device'] = {k: s.get(k) for k in ('frames', 'frame_median', 'frame_p95', 'frame_worst', 'interval_median', 'interval_p95', 'layout_tree_median')}
        return a

    def shot(self, path):
        with open(path, 'wb') as f:
            f.write(self.hs.shot())

    def close(self):
        try:
            studio.adb('shell', 'am', 'broadcast', '-a', 'com.oculus.vrpowermanager.automation_disable')
        except studio.Refused:
            pass
        self.hs.unforward()


# ---- what an audit says ----

def panel_of(a, x):
    return max(0, min(len(a['live']) - 1, int(math.floor((x + 1.0) / a['cell']))))


def visible(e):
    x0, y0, x1, y1 = max(e[0], e[4]), max(e[1], e[5]), min(e[0] + e[2], e[6]), min(e[1] + e[3], e[7])
    return (x0, y0, x1, y1) if x1 > x0 + 0.5 and y1 > y0 + 0.5 else None


def layout_faults(a):
    out = []
    widths = a['widths']
    texts = [t for t in a['texts'] if t[8].strip() and t[12] > 0.05]
    shown = []
    for i, t in enumerate(texts):
        v = visible(t)
        if not v:
            continue
        k = panel_of(a, t[0])
        left = k * a['cell']
        right = left + widths[k]
        if t[2] > 1 and (v[2] - v[0]) < t[2] - 1.5:
            out.append({'kind': 'cut', 'words': t[8], 'at': [round(t[0] - left), round(t[1])], 'panel': k,
                        'says': 'words cut by the box they are clipped to (%.0f of %.0f px shown)' % (v[2] - v[0], t[2])})
        if v[0] < left - 1.0 or v[2] > right + 1.0:
            out.append({'kind': 'past edge', 'words': t[8], 'at': [round(t[0] - left), round(t[1])], 'panel': k,
                        'says': 'words standing past their panel\'s edge (%.0f to %.0f of 0 to %.0f)' % (v[0] - left, v[2] - left, widths[k])})
        shown.append((i, t, v, k))
    for b in a['boxes']:
        if b[12] < 0.05 or b[2] < 2 or b[3] < 2:
            continue
        v = visible(b)
        if not v:
            continue
        k = panel_of(a, b[0])
        left = k * a['cell']
        if v[0] < left - 2.0 or v[2] > left + widths[k] + 2.0:
            out.append({'kind': 'past edge', 'words': '(a box %.0f by %.0f)' % (b[2], b[3]), 'at': [round(b[0] - left), round(b[1])], 'panel': k,
                        'says': 'a box standing past its panel\'s edge (%.0f to %.0f of 0 to %.0f)' % (v[0] - left, v[2] - left, widths[k])})
    # boxes over boxes and words: two filled boxes of a panel that meet
    # without one holding the other (controls laid over each other), words
    # that cross a filled box's edge (out of their control, or over
    # another), and words a box drawn after them lies over
    solid = []
    for b in a['boxes']:
        if b[12] < 0.9 or b[2] < 4 or b[3] < 4:
            continue
        v = visible(b)
        if v:
            solid.append((b, v, panel_of(a, b[0])))
    holds = lambda o, i, m=1.5: o[0] <= i[0] + m and o[1] <= i[1] + m and o[2] >= i[2] - m and o[3] >= i[3] - m
    meet = lambda p, q: (min(p[2], q[2]) - max(p[0], q[0]), min(p[3], q[3]) - max(p[1], q[1]))
    for n, (b, v, k) in enumerate(solid):
        for c, w, k2 in solid[n + 1:]:
            if k2 != k:
                continue
            ox, oy = meet(v, w)
            # (a thin track a knob stands on, a slider's, is drawn so)
            across = lambda p, q: q[1] <= p[1] + 0.5 and q[3] >= p[3] - 0.5 and p[3] - p[1] <= 8
            if across(v, w) or across(w, v):
                continue
            if ox > 3 and oy > 3 and not holds(v, w) and not holds(w, v):
                left = k * a['cell']
                out.append({'kind': 'boxes meet', 'words': '(boxes %.0f by %.0f and %.0f by %.0f)' % (b[2], b[3], c[2], c[3]), 'at': [round(max(v[0], w[0]) - left), round(max(v[1], w[1]))], 'panel': k,
                            'says': 'two filled boxes laid over each other (%.0f by %.0f px), neither holding the other' % (ox, oy)})
    for i, t, v, k in shown:
        for b, w, k2 in solid:
            if k2 != k:
                continue
            ox, oy = meet(v, w)
            if ox <= 2 or oy <= 0.35 * t[3]:
                continue
            left = k * a['cell']
            if b[13] > t[13] and len(t) > 13:
                out.append({'kind': 'covered', 'words': t[8], 'at': [round(v[0] - left), round(v[1])], 'panel': k,
                            'says': 'words under a box drawn after them (%.0f by %.0f px of them)' % (ox, oy)})
            elif not holds(w, v):
                out.append({'kind': 'crosses', 'words': t[8], 'at': [round(v[0] - left), round(v[1])], 'panel': k,
                            'says': 'words crossing the edge of a filled box (%.0f by %.0f px in it, %.0f by %.0f the box)' % (ox, oy, b[2], b[3])})
    # words over words: the visible parts of two texts of a panel meeting by
    # more than a sliver (a line's own height, less its leading)
    shown.sort(key=lambda s: s[2][1])
    for n, (i, t, v, k) in enumerate(shown):
        for j, u, w, k2 in shown[n + 1:]:
            if w[1] >= v[3]:
                break
            if k2 != k:
                continue
            ox = min(v[2], w[2]) - max(v[0], w[0])
            oy = min(v[3], w[3]) - max(v[1], w[1])
            if ox > 2.0 and oy > 0.35 * min(t[3], u[3]):
                if t[8] == u[8] and abs(t[0] - u[0]) < 0.5 and abs(t[1] - u[1]) < 0.5:
                    continue
                left = k * a['cell']
                out.append({'kind': 'overlap', 'words': '%s / %s' % (t[8], u[8]), 'at': [round(max(v[0], w[0]) - left), round(max(v[1], w[1]))], 'panel': k,
                            'says': 'words laid over other words (%.0f by %.0f px)' % (ox, oy)})
    return out


def content_faults(a, html):
    out = []
    drawn_words = [t[8] for t in a['texts']]
    # (a control under a panel's fold is not drawn until it is scrolled to,
    # and is named as a hidden target a press reveals: its words are the
    # page's, as a scrolled HTML page's are)
    drawn_words += [t.get('name') or '' for t in a.get('targets', []) if t.get('hidden')]
    corpus = ' '.join(drawn_words)
    tokens = set(norm_tokens(corpus))
    # (a word too wide for its line is drawn in pieces: a token is drawn
    # when it is among the words run together, too)
    joined = ''.join(norm_tokens(''.join(drawn_words)))

    class Drawn:
        def __init__(self, whole):
            self.whole = whole

        def __contains__(self, t):
            return t in self.whole or t in joined
    tokens = Drawn(tokens)
    for w in drawn_words:
        for p in PLACEHOLDERS:
            if p in w:
                out.append({'kind': 'placeholder', 'words': w, 'says': 'a node drawn as a placeholder'})
    seen_nodes = 0
    deep = any(t > 2400 for t in (a.get('talls') or [])[:2])
    far = []
    for n in a['nodes']:
        words = n.get('words') or ''
        toks = [t for t in norm_tokens(words)]
        if toks:
            seen_nodes += 1
            missing = [t for t in toks if t not in tokens]
            if missing and deep:
                # (a panel far longer than its window lays only what is
                # within 2000 px of it, gui's `_drawn_bare`: the rest is
                # laid as it is scrolled near, and is not a control
                # `drawn_press` can name until then)
                far.append(words[:40])
            elif missing:
                out.append({'kind': 'dropped', 'words': words[:120], 'node': '%s %s' % (n['node'], n['tag']),
                            'says': 'a node\'s words not drawn: %s' % ' '.join(missing[:8])})
        if 'cells' in n and n['cells']:
            cols = n['cells'][0]
            drawn_cols = n['window'] if n.get('window') else [i for i, c in enumerate(cols) if all(t in tokens for t in norm_tokens(c))]
            windowed = len(cols) - len(drawn_cols)
            lost = []
            for row in n['cells'][1:]:
                for i in drawn_cols:
                    if i < len(row):
                        for t in norm_tokens(row[i]):
                            if t not in tokens:
                                lost.append(row[i])
                                break
            if lost:
                out.append({'kind': 'dropped', 'words': ', '.join(lost[:6]), 'node': 'rows',
                            'says': '%d cells of a table\'s shown columns not drawn' % len(lost)})
            if windowed:
                out.append({'kind': 'note', 'words': ', '.join(c for i, c in enumerate(cols) if i not in drawn_cols)[:160], 'node': 'rows',
                            'says': '%d of %d columns behind the table\'s column window (its ◀ ▶ show them)' % (windowed, len(cols))})
    if far:
        out.append({'kind': 'note', 'words': ', '.join(sorted(set(far)))[:160],
                    'says': '%d nodes\' words far under a long panel\'s fold, laid as it is scrolled near' % len(far)})
    if html is not None:
        html_tokens = norm_tokens(html['words'])
        lost = []
        for t in html_tokens:
            if t not in tokens and t not in lost:
                lost.append(t)
        if lost:
            out.append({'kind': 'html words', 'words': ' '.join(lost[:40]), 'says': '%d words of the HTML page not among the drawn page\'s' % len(lost)})
    return out, seen_nodes


def first_view_faults(html, targets):
    # what the HTML page shows to press on its first screen is in view on
    # the drawn page as it opens too (on any panel), not scrolled out under
    # something else: a page whose side stood over its body drew every
    # word, and nothing of the body could be seen
    out = []
    if not html:
        return out
    seen, known = {}, {}
    for t in targets:
        name = re.sub(r'\s+', ' ', str(t.get('name') or '')).strip()
        known[name] = known.get(name, 0) + 1
        if not t.get('hidden'):
            seen[name] = seen.get(name, 0) + 1
    missed, both = [], 0
    for name in dict.fromkeys(html.get('first') or []):
        if name in known:
            both += 1
            if not seen.get(name):
                missed.append(name)
    # (a long side's last links under its panel's fold are a scroll away,
    # as a short window's are: a note; most of the screen out of view is a
    # page that opens on the wrong thing: a fault)
    if missed and len(missed) * 2 <= both:
        out.append({'kind': 'note', 'words': ', '.join(missed[:12]), 'says': '%d of the HTML page\'s %d first-screen controls are under a panel\'s fold as the drawn page opens' % (len(missed), both)})
    elif missed:
        out.append({'kind': 'out of the first view', 'words': ', '.join(missed[:12]), 'says': '%d of the HTML page\'s first-screen controls are scrolled out of view as the drawn page opens' % len(missed)})
    return out


def legibility_faults(a):
    out = []
    small_texts = {}
    for i, dp in a['sized']['texts']:
        t = a['texts'][i]
        if not t[8].strip() or t[12] < 0.05 or not visible(t):
            continue
        if dp < TEXT_DP - 0.05:
            key = (t[8][:60], round(dp, 1))
            small_texts[key] = small_texts.get(key, 0) + 1
    for (w, dp), n in sorted(small_texts.items(), key=lambda kv: kv[0][1]):
        out.append({'kind': 'small words', 'words': w, 'says': '%.1f dp tall (%d drawn so), under %g' % (dp, n, TEXT_DP)})
    for name, w, h, least in a['sized']['targets']:
        if least < TARGET_DP - 0.05:
            out.append({'kind': 'small target', 'words': name, 'says': '%.0f by %.0f dp, under %g' % (w, h, TARGET_DP)})
    return out


# ---- the ar theme: solid grounds, words that read ----

def _light(x):
    return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4


def luminance(c):
    return 0.2126 * _light(c[0]) + 0.7152 * _light(c[1]) + 0.0722 * _light(c[2])


def contrast(a, b):
    la, lb = luminance(a), luminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def ground_under(a, t, v, boxes):
    """What a word stands on: every filled box of its panel drawn before it
    whose shown part holds the word's middle, laid one over another in the
    order drawn (their colours over what is under, by their opacity),
    from nothing. Answers its colour and its opacity."""
    cx, cy = (v[0] + v[2]) / 2.0, (v[1] + v[3]) / 2.0
    k = panel_of(a, t[0])
    col, alpha = [0.0, 0.0, 0.0], 0.0
    for b, w, k2 in boxes:
        if k2 != k or b[13] > t[13]:
            continue
        if not (w[0] <= cx <= w[2] and w[1] <= cy <= w[3]):
            continue
        ba = b[12]
        out = ba + alpha * (1.0 - ba)
        if out > 0:
            col = [(b[9 + i] * ba + col[i] * alpha * (1.0 - ba)) / out for i in range(3)]
        alpha = out
    return col, alpha


def ar_faults(a):
    """The ar theme's promise, held to what a frame drew: no box pure black
    (a see-through display shows it as nothing), every word on a ground
    that is opaque and above black, and every word at 4.5:1 or more on it
    (a word's own opacity laid over its ground first)."""
    out = []
    if a.get('theme') and a['theme'] != 'ar':
        out.append({'kind': 'theme', 'words': a['theme'], 'says': 'entered in AR, but drawn in the %s theme' % a['theme']})
    boxes = []
    for b in sorted(a['boxes'], key=lambda b: b[13]):
        if b[12] < 0.05 or b[2] < 2 or b[3] < 2:
            continue
        v = visible(b)
        if not v:
            continue
        boxes.append((b, v, panel_of(a, b[0])))
        if max(b[9], b[10], b[11]) < BLACK and b[12] >= 0.5:
            k = panel_of(a, b[0])
            out.append({'kind': 'black box', 'words': '(a box %.0f by %.0f)' % (b[2], b[3]), 'at': [round(b[0] - k * a['cell']), round(b[1])], 'panel': k,
                        'says': 'a box drawn black (%.2f %.2f %.2f, opacity %.2f): nothing on a see-through display' % (b[9], b[10], b[11], b[12])})
    seen = set()
    for t in a['texts']:
        if not t[8].strip() or t[12] < 0.05:
            continue
        v = visible(t)
        if not v:
            continue
        col, alpha = ground_under(a, t, v, boxes)
        k = panel_of(a, t[0])
        at = [round(t[0] - k * a['cell']), round(t[1])]
        if alpha < 0.99:
            f = ('see-through ground', t[8][:60])
            if f not in seen:
                seen.add(f)
                out.append({'kind': 'see-through', 'words': t[8], 'at': at, 'panel': k, 'says': 'words on a ground of opacity %.2f: the room shows through it' % alpha})
            continue
        if max(col) < GROUND_LEAST:
            f = ('black ground', t[8][:60])
            if f not in seen:
                seen.add(f)
                out.append({'kind': 'black ground', 'words': t[8], 'at': at, 'panel': k, 'says': 'words on a ground of %.2f %.2f %.2f: under %.2f, black to a see-through display' % (col[0], col[1], col[2], GROUND_LEAST)})
            continue
        ta = t[12]
        ink = [t[9 + i] * ta + col[i] * (1.0 - ta) for i in range(3)]
        r = contrast(ink, col)
        if r < CONTRAST_LEAST - 0.005:
            f = ('contrast', t[8][:60], round(r, 1))
            if f not in seen:
                seen.add(f)
                out.append({'kind': 'contrast', 'words': t[8], 'at': at, 'panel': k, 'says': 'words at %.2f:1 on their ground (%.2f %.2f %.2f on %.2f %.2f %.2f), under %g' % (r, ink[0], ink[1], ink[2], col[0], col[1], col[2], CONTRAST_LEAST)})
    return out


# ---- function: each control pressed (or pressed dry) ----

def function_checks(sw, a, page, never):
    out, done = [], []
    nodes = {str(n['key']): n for n in a['nodes']}
    targets = [t for t in a['targets'] if not t.get('hidden')] + [t for t in a['targets'] if t.get('hidden')]
    never_re = re.compile(never, re.I) if never else None

    def sent_since(n0):
        return json.loads(sw.js('JSON.stringify(drawn_sent.slice(%d))' % n0))

    def press(name_or_id, dry):
        n0 = sw.js('drawn_sent.length')
        sw.js('drawn_dry = %s' % ('true' if dry else 'false'))
        ok = sw.js('__sw.pumped(drawn_press(%s))' % json.dumps(name_or_id), timeout=60)
        sw.js('__sw.frames(4)')
        sw.js('drawn_dry = false')
        return ok, n0

    def note(kind, name, ok, says):
        (done if ok else out).append({'kind': kind, 'words': name, 'says': says, 'ok': ok})

    seen_kinds = set()
    quiet_option = None
    for t in targets:
        tid, name = t['id'], t['name']
        what = tid.split(':')[0]
        if never_re and never_re.search(name or ''):
            note('never pressed', name, True, 'drawn and a target; never pressed (an order)')
            continue
        key = tid.split(':')[1] if ':' in tid else ''
        node = nodes.get(key)
        if what == 'p' and node is not None:
            ok, n0 = press(tid, True)
            got = sent_since(n0)
            want = node.get('click')
            if node.get('disabled'):
                note('button', name, ok and not got, 'disabled, pressed dry: sent %s (the HTML page sends nothing)' % (got[-1] if got else 'nothing'))
            elif want:
                w = dict(want)
                match = any(json.loads(g).get('event') == w.get('event') and json.loads(g).get('value', None) == w.get('value', None) for g in got)
                note('button', name, ok and match, 'pressed dry: sent %s, the HTML click sends %s' % (got[-1] if got else 'nothing', json.dumps(w)))
            else:
                # (no click in the tree: a form's button sends its form's
                # submit; any other sends nothing, as the HTML page's)
                note('button', name, bool(ok), 'pressed dry: sent %s (no click of its own: a form\'s submit, or nothing, as the HTML page)' % (got[-1] if got else 'nothing'))
        elif what == 'c' and tid.count(':') == 2 and 'c' not in seen_kinds and sum(t['id'].startswith('c:%s:' % key) for t in targets) > 1:
            # (tabs or a radio's option: chosen, and chosen back; the only
            # one there is, chosen as it is, says nothing of the others)
            ok, n0 = press(tid, True)
            got = sent_since(n0)
            if ok and any('__field:' in g for g in got):
                note('tabs/radio', name, True, 'an option pressed dry: sent %s' % got[-1])
                seen_kinds.add('c')
                quiet_option = None
            elif quiet_option is None:
                # (the option already chosen sends nothing, as the HTML
                # page's: a fault only where no option of the page sends)
                quiet_option = (name, ok, got[-1] if got else 'nothing')
        elif what == 's' and 's' not in seen_kinds:
            def offered():
                # (what its open list shows, each choice a target of its own)
                sw.js('__sw.frames(6)')
                return [i for i in json.loads(sw.js('JSON.stringify(__sw.targets().map((t) => t.id))')) if i.startswith('choices:%s:' % tid)]
            ok, n0 = press(tid, True)
            choices = offered()
            # (one that offers a single choice, a workspace's one project,
            # has no other to send: shut again, and the next one asked)
            if ok and len(choices) == 1:
                sw.js("crow.give({type: 'key', key: 'Escape', code: 'Escape', shift: false, ctrl: false, alt: false, meta: false})")
                sw.js('__sw.frames(4)')
                continue
            # (the next choice by keys, or the one before where the last
            # is chosen: no change, nothing sent)
            for arrow in ('ArrowDown', 'ArrowUp'):
                if arrow == 'ArrowUp':
                    press(tid, True)
                    sw.js('__sw.frames(6)')
                sw.js("drawn_dry = true; crow.give({type: 'key', key: '%s', code: '%s', shift: false, ctrl: false, alt: false, meta: false})" % (arrow, arrow))
                sw.js('__sw.frames(3)')
                sw.js("crow.give({type: 'key', key: 'Enter', code: 'Enter', shift: false, ctrl: false, alt: false, meta: false})")
                sw.js('__sw.frames(4)')
                sw.js('drawn_dry = false')
                got = sent_since(n0)
                if any('__select:' in g for g in got):
                    break
            note('select', name, ok and any('__select:' in g for g in got), 'opened (%d choices) and a choice made by keys, dry: sent %s' % (len(choices), got[-1] if got else 'nothing'))
            # (and by a press where a choice stands: the first or, where it
            # is the one that is on, the second)
            got = []
            for one in choices[:2]:
                press(tid, True)
                offered()
                ok, n0 = press(one, True)
                got = sent_since(n0)
                if any('__select:' in g for g in got):
                    break
            note('select', name, ok and any('__select:' in g for g in got), 'opened, and a choice pressed where it stands, dry: sent %s' % (got[-1] if got else 'nothing'))
            seen_kinds.add('s')
        elif what == 'f' and 'f' not in seen_kinds:
            ok, n0 = press(tid, True)
            up = sw.js("__sw.until(() => __sw.targets().some((t) => t.name === 'key q'), 3000)")
            sw.js("crow.give({type: 'key', key: 'Tab', code: 'Tab', shift: false, ctrl: false, alt: false, meta: false})")
            sw.js("__sw.until(() => !__sw.targets().some((t) => t.name === 'key q'), 3000)")
            note('field', name, bool(ok and up), 'pressed: the drawn keyboard %s' % ('up, then let go by Tab' if up else 'did not come up'))
            seen_kinds.add('f')
        elif what == 'd' and 'd' not in seen_kinds:
            h0 = sw.js('__sw.targets().length')
            ok, n0 = press(tid, False)
            h1 = sw.js('__sw.targets().length')
            ok2, _ = press(tid, False)
            note('disclosure', name, ok and ok2, 'opened and closed (targets %d, opened %d)' % (h0, h1))
            seen_kinds.add('d')
        elif what == 'n' and tid.endswith(':1') and 'n' not in seen_kinds:
            ok, n0 = press(tid, False)
            got = sent_since(n0)
            answered = sw.js("__sw.until(() => false, 600)") is not None
            back, _ = press(tid[:-1] + '0', False)
            note('pager', name, ok and (any('__page' in g for g in got) or not got), 'next page: sent %s; and back' % (got[-1] if got else 'nothing (paged here)'))
            seen_kinds.add('n')
        elif what == 'o' and 'o' not in seen_kinds:
            ok, n0 = press(tid, False)
            got = sent_since(n0)
            note('sort', name, ok, 'a sorted header: sent %s' % (got[-1] if got else 'nothing (sorted here)'))
            seen_kinds.add('o')
        elif what == 'k' and tid.endswith(':1') and 'k' not in seen_kinds:
            ok, n0 = press(tid, False)
            note('columns', name, ok, 'the next columns shown')
            press(tid[:-1] + '0', False)
            seen_kinds.add('k')
        elif what == 'w' and 'w' not in seen_kinds:
            ok, n0 = press(tid, True)
            got = sent_since(n0)
            note('rows', name, ok, 'a row pressed dry: sent %s' % (got[-1] if got else 'nothing (it has no click)'))
            seen_kinds.add('w')
    if quiet_option is not None and 'c' not in seen_kinds:
        note('tabs/radio', quiet_option[0], False, 'an option pressed dry: sent %s (no option of the page sent a choice)' % quiet_option[2])
    return out, done


def link_check(sw, base, page, a):
    """A link of the page pressed (its own, else the sidebar's first that goes
    elsewhere), the page it names shown, and Back returning."""
    here = page['path']
    links = [n for n in a['nodes'] if n.get('href') and n['href'].split('?')[0] != here and n['href'].startswith('/')]
    if not links:
        return None
    n = links[0]
    tid = 'g:%s' % n['key']
    ok = sw.js('__sw.pumped(drawn_press(%s))' % json.dumps(tid), timeout=60)
    want = '/_drawn' + n['href'].split('?')[0]
    went = sw.js("__sw.until(() => location.pathname === %s && window.drawn_tree_text && __sw.targets().length > 0, 15000)" % json.dumps(want))
    sw.js('history.back()')
    back = sw.js("__sw.until(() => location.pathname === %s, 15000)" % json.dumps('/_drawn' + here))
    sw.js('__sw.frames(20)')
    # (one socket once the two changes of page have settled: a socket left
    # open tells the program another page's changes, and a change every
    # page hears, the sidebar closed, is then laid once for each)
    one = sw.js("__sw.until(() => typeof drawn_sockets === 'function' && drawn_sockets() === 1, 3000)")
    time.sleep(0.6)
    open_now = sw.js("typeof drawn_sockets === 'function' ? drawn_sockets() : -1")
    return {'kind': 'link', 'words': n['words'][:40] or n['href'], 'ok': bool(ok and went and back and one and open_now == 1),
            'says': 'pressed: %s %s; Back: %s; sockets open after: %s (one is the page\'s)' % (n['href'], 'shown' if went else 'NOT shown', 'returned' if back else 'did NOT return', open_now)}


def stand_check(sw, base, page, a, args):
    """A chart widget's Stand out pressed: its charts on a panel of their own
    beside the page (the room's columns 5 to 7), drawn there and bigger than
    in the page, legible, each chart still a target, a box in the page that
    puts them back, nothing sent; out still after a link and Back; and Put
    back returning them to the page. Answers (faults, passed)."""
    out, done = [], []
    cell = a['cell']
    so = [t for t in a['targets'] if t['id'].startswith('so:')]
    if not so:
        return out, done

    def note(ok, words, says):
        (done if ok else out).append({'kind': 'stand out', 'words': words, 'says': says, 'ok': ok})

    # (found by its name as the page stands now: a link and Back have just
    # had it read anew, and its nodes' keys are no page's before it)
    named = "__sw.targets().find((t) => t.id.startsWith('so:') && t.name === %s)" % json.dumps(so[0]['name'])
    sw.js('__sw.until(() => %s, 8000)' % named, timeout=60)
    tid = sw.js('(%s || {id: %s}).id' % (named, json.dumps(so[0]['id'])))
    key = tid.split(':')[1]
    charts = lambda ts: [t for t in ts if t['id'].startswith('x:%s:' % key)]
    n0 = sw.js('drawn_sent.length')
    ok = sw.js('__sw.pumped(drawn_press(%s))' % json.dumps(tid), timeout=60)
    up = sw.js("__sw.until(() => drawn_named('grab:stand0') && drawn_named('pb:%s:s'), 5000)" % key)
    sw.settle(20)
    sent = json.loads(sw.js('JSON.stringify(drawn_sent.slice(%d))' % n0))
    if not (ok and up):
        note(False, so[0]['name'], 'Stand out pressed (%s): its panel %s' % ('found' if ok else 'NOT found', 'came' if up else 'did NOT come'))
        return out, done
    b = sw.audit()
    if args.keep_audit:
        a['stood'] = b
    note(not sent, so[0]['name'], 'Stand out sent %s (the surface\'s own: nothing)' % (sent[-1] if sent else 'nothing'))
    stood = charts(b['targets'])
    off = [t for t in stood if t['x'] < 5 * cell]
    note(bool(stood) and not off, so[0]['name'], '%d chart%s of it targets on its own panel (%s)' % (len(stood), '' if len(stood) == 1 else 's', ', '.join('%s at column %d' % (t['name'], int(t['x'] // cell)) for t in stood[:4])))
    left = [t for t in b['targets'] if t['id'] == 'pb:%s' % key]
    note(bool(left) and left[0]['x'] < 2 * cell, so[0]['name'], 'a box left in the page that puts it back: %s' % ('there' if left else 'NONE'))
    words = [t for t in b['texts'] if panel_of(b, t[0]) >= 5 and t[8].strip() and visible(t)]
    note(len(words) > 2, so[0]['name'], '%d words drawn on its panel' % len(words))
    if b.get('sized') is not None:
        after = {s[0]: s for s in b['sized']['targets']}
        small = [s for s in b['sized']['texts'] if panel_of(b, b['texts'][s[0]][0]) >= 5 and b['texts'][s[0]][8].strip() and visible(b['texts'][s[0]]) and s[1] < TEXT_DP - 0.05]
        note(not small, so[0]['name'], 'its words at %g dp or more%s' % (TEXT_DP, '' if not small else ': %d under (%s, %.1f dp)' % (len(small), b['texts'][small[0][0]][8][:30], small[0][1])))
        own = [t['name'] for t in b['targets'] if panel_of(b, t['x']) >= 5]
        tiny = [n for n in own if n in after and after[n][3] < TARGET_DP - 0.05]
        note(not tiny, so[0]['name'], 'its %d targets at %g dp or more%s' % (len(own), TARGET_DP, '' if not tiny else ': %s' % ', '.join(tiny[:4])))
        # (bigger: its charts' titles, as tall as the reader sees them, in
        # the page and on its own panel)
        titles = [w.strip() for w in so[0]['name'][len('stand out '):].split('·') if w.strip()]

        def title_dp(aud, own):
            got = {}
            for i, dp in aud['sized']['texts']:
                t = aud['texts'][i]
                # (a chart of candles is titled 'ZNB · 1 s', or 'ZNB' where
                # it is narrow: known by its first part)
                said = t[8].split('·')[0].strip()
                if said in titles and (panel_of(aud, t[0]) >= 5) == own:
                    got[said] = max(got.get(said, 0), dp)
            return got
        was, now_dp = title_dp(a, False) if a.get('sized') else {}, title_dp(b, True)
        grew = [(n, was[n], now_dp[n]) for n in titles if n in was and n in now_dp]
        note(bool(grew) and all(g[2] > g[1] * 1.05 for g in grew), so[0]['name'], 'bigger on its own panel: %s' % (', '.join('%s %.1f to %.1f dp' % g for g in grew[:3]) or 'no title measured (in the page %s; on its panel %s)' % (sorted(was), sorted(now_dp))))
    lay = [f for f in layout_faults(b) if f.get('panel', 0) >= 5]
    note(not lay, so[0]['name'], 'its panel laid clean%s' % ('' if not lay else ': %s %s' % (lay[0]['kind'], lay[0]['words'][:30])))
    if args.theme == 'ar':
        bad = [f for f in ar_faults(b) if f.get('panel', 0) >= 5]
        note(not bad, so[0]['name'], 'its panel in the ar theme%s' % ('' if not bad else ': %d faults (%s %s)' % (len(bad), bad[0]['kind'], bad[0]['words'][:30])))
    # (a link and Back: the charts stand out still, the surface's own)
    here = page['path']
    links = [n for n in b['nodes'] if n.get('href') and n['href'].split('?')[0] != here and n['href'].startswith('/')]
    if links and not page.get('no_link'):
        sw.js('__sw.pumped(drawn_press(%s))' % json.dumps('g:%s' % links[0]['key']), timeout=60)
        went = sw.js("__sw.until(() => location.pathname === %s && __sw.targets().length > 0, 15000)" % json.dumps('/_drawn' + links[0]['href'].split('?')[0]))
        gone = sw.js("__sw.until(() => !drawn_named('grab:stand0'), 8000)")
        sw.js('history.back()')
        back = sw.js("__sw.until(() => location.pathname === %s, 15000)" % json.dumps('/_drawn' + here))
        still = sw.js("__sw.until(() => drawn_named('grab:stand0'), 15000)")
        note(bool(went and gone and back and still), so[0]['name'], 'to %s and Back: %s there, %s on coming back' % (links[0]['href'], 'none stood out' if gone else 'one stood out (of the other page?)', 'stood out still' if still else 'NOT stood out'))
        sw.settle(20)
    pb = [t for t in json.loads(sw.js('JSON.stringify(__sw.targets())')) if t['id'].startswith('pb:') and t['id'].endswith(':s')]
    if not pb:
        note(False, so[0]['name'], 'no Put back on its panel')
        return out, done
    ok = sw.js('__sw.pumped(drawn_press(%s))' % json.dumps(pb[0]['id']), timeout=60)
    back = sw.js("__sw.until(() => !drawn_named('grab:stand0') && __sw.targets().some((t) => t.id.startsWith('so:')), 5000)")
    sw.settle(10)
    c = sw.audit()
    left = [t for t in c['targets'] if panel_of(c, t['x']) >= 5]
    # (by its name: the page come back to is read anew, and its nodes' keys
    # are no page's before it)
    again = [t for t in c['targets'] if t['id'].startswith('so:') and t['name'] == so[0]['name']]
    note(bool(ok and back and again) and not left, so[0]['name'], 'Put back: its panel %s, its Stand out in the page again%s' % ('gone' if back else 'NOT gone', '' if not left else ', but %d targets still on a stand panel' % len(left)))
    return out, done


# ---- a page ----

def prepared(sw, steps):
    """A page brought to the state it is checked in: presses (real) and waits."""
    said = []
    for s in steps or []:
        if 'tries' in s:
            # (pressed again till it is so: a press whose answer is a
            # chance's, a random pick that can find nothing)
            ok = False
            for n in range(s['tries']):
                sw.js('__sw.pumped(drawn_press(%s))' % json.dumps(s['press']), timeout=60)
                ok = sw.js('__sw.until(() => (%s), %d)' % (s['until'], s.get('most', 8000)), timeout=60)
                if ok:
                    break
            said.append('%s %s (%d presses of %s)' % (s.get('says', s['until']), 'so' if ok else 'NOT so', n + 1, s['press']))
            continue
        if 'press' in s:
            ok = sw.js('__sw.pumped(drawn_press(%s))' % json.dumps(s['press']), timeout=60)
            said.append('%s %s' % (s['press'], 'pressed' if ok else 'NOT found'))
        if 'until' in s:
            ok = sw.js('__sw.until(() => (%s), %d)' % (s['until'], s.get('most', 8000)), timeout=60)
            said.append('%s %s' % (s.get('says', s['until']), 'so' if ok else 'NOT so'))
        if 'frames' in s:
            sw.js('__sw.frames(%d, 10)' % s['frames'], timeout=120)
        if 'js' in s:
            sw.js(s['js'])
    return said


def swept(sw, base, page, args, sweep):
    r = {'page': page.get('name') or page['path'], 'path': page['path'], 'faults': {}, 'notes': [], 'passed': []}
    query = page.get('query', '')
    html = None
    if not args.no_html:
        html = sw.html_page(base + page['path'] + (('?' + query) if query else ''))
        r['html_controls'] = html['controls']
    sw.drawn_page(base + '/_drawn' + page['path'] + (('?' + query) if query else ''))
    opened = json.loads(sw.js("JSON.stringify(lory_targets().map((t) => ({name: t.name, hidden: !!t.hidden})))") or '[]')
    r['prepared'] = prepared(sw, page.get('steps'))
    sw.settle(page.get('settle', 40))
    a = sw.audit()
    r['counts'] = {'texts': len(a['texts']), 'boxes': len(a['boxes']), 'targets': len(a['targets']), 'nodes': len(a['nodes'])}
    content, worded = content_faults(a, html)
    r['counts']['worded nodes'] = worded
    layout = layout_faults(a)
    for f in first_view_faults(html, opened):
        if f['kind'] == 'note':
            r['notes'].append(f)
        else:
            layout.append(f)
    legible = legibility_faults(a) if a.get('sized') is not None else None
    if args.theme == 'ar':
        r['faults']['ar'] = ar_faults(a)
    if a.get('device'):
        r['device'] = a['device']
    r['faults']['content'] = [f for f in content if f['kind'] not in ('note', 'html words')]
    r['notes'] += [f for f in content if f['kind'] in ('note', 'html words')]
    r['faults']['layout'] = layout
    r['faults']['legibility'] = legible
    if args.shots:
        os.makedirs(args.shots, exist_ok=True)
        sw.shot(os.path.join(args.shots, re.sub(r'[^a-z0-9]+', '_', r['page'].lower()).strip('_') + '.png'))
    if args.function:
        bad, good = function_checks(sw, a, page, sweep.get('never', ''))
        if not page.get('no_link'):
            l = link_check(sw, base, page, a)
            if l:
                (good if l['ok'] else bad).append(l)
        sb, sg = stand_check(sw, base, page, a, args)
        bad += sb
        good += sg
        r['faults']['function'] = bad
        r['passed'] += good
    if args.keep_audit:
        r['audit'] = a
    return r


def told(r, allow):
    print('== %s (%s)' % (r['page'], r['path']))
    for p in r.get('prepared', []):
        print('   prepared: ' + p)
    c = r.get('counts', {})
    if c:
        print('   %d texts, %d boxes, %d targets, %d nodes (%d with words)' % (c['texts'], c['boxes'], c['targets'], c['nodes'], c.get('worded nodes', 0)))
    if r.get('error'):
        print('   NOT SWEPT: ' + r['error'])
    d = r.get('device')
    if d:
        print('   headset: frame %s ms median, %s p95, %s worst; every %s ms; the tree laid in %s ms' % (d.get('frame_median'), d.get('frame_p95'), d.get('frame_worst'), d.get('interval_median'), d.get('layout_tree_median')))
    let = allow.get(r['path'], {}) if allow else {}
    bad = 0
    for kind in ('content', 'layout', 'function', 'legibility', 'ar'):
        fs = r['faults'].get(kind)
        if fs is None:
            if kind != 'ar':
                print('   %-10s (not checked)' % kind)
            continue
        let_by = set(let.get(kind, []))
        real = [f for f in fs if f['words'] not in let_by]
        bad += len(real)
        print('   %-10s %s' % (kind, 'ok' if not real else '%d fault%s' % (len(real), '' if len(real) == 1 else 's')))
        for f in real[:30]:
            print('      %-12s %-50s %s' % (f['kind'], (f['words'] or '')[:50], f['says']))
        if len(real) > 30:
            print('      … and %d more' % (len(real) - 30))
    for n in r.get('notes', []):
        print('   note: %s %s' % (n['says'], ('(' + n['words'][:120] + ')') if n['words'] else ''))
    if r.get('passed'):
        said = list(dict.fromkeys('%s %s' % (p['kind'], (p['words'] or '')[:24]) for p in r['passed']))
        print('   pressed: ' + ', '.join(said[:40]))
    return bad


def main():
    p = argparse.ArgumentParser(description='A real app swept page by page: each page drawn, held against its HTML page')
    p.add_argument('sweep', help='the sweep file: the app\'s pages, what to do on each, what is never pressed')
    p.add_argument('--at', required=True, help='the app\'s address (http://127.0.0.1:3991)')
    p.add_argument('--page', action='append', default=[], help='only this page (its path, or its name); may be given again')
    p.add_argument('--function', action='store_true', help='press the controls too (slower)')
    p.add_argument('--no-html', action='store_true', help='do not open the HTML pages (faster: their words are not compared)')
    p.add_argument('--settle', type=float, default=1.5, help='seconds an HTML page is given to settle')
    p.add_argument('--json', default='', help='write the whole report here')
    p.add_argument('--shots', default='', help='keep a picture of each drawn page in this folder')
    p.add_argument('--allow', default='', help='faults known and let by: {path: {kind: [words, …]}}')
    p.add_argument('--keep-audit', action='store_true', help='the audits in the JSON report')
    p.add_argument('--theme', choices=('vr', 'ar'), default='vr', help='enter in VR (the vr theme) or AR (the room seen through the drawing: the ar theme, and its check)')
    p.add_argument('--quest', action='store_true', help='in the real headset on the cable, not the made-up one (its browser open; nobody need wear it)')
    p.add_argument('--show', action='store_true', help='a browser window, not a headless one')
    args = p.parse_args()
    with open(args.sweep, encoding='utf-8') as f:
        sweep = json.load(f)
    allow = {}
    if args.allow:
        with open(args.allow, encoding='utf-8') as f:
            allow = json.load(f)
    base = args.at.rstrip('/')
    pages = sweep['pages']
    if args.page:
        pages = [pg for pg in pages if pg['path'] in args.page or pg.get('name') in args.page]
        if not pages:
            print('no page of the sweep is named so: ' + ', '.join(args.page))
            return 2
    sw = OnQuest(args) if args.quest else Swept(args)
    results, bad = [], 0
    t0 = time.time()
    try:
        for page in pages:
            t1 = time.time()
            try:
                r = swept(sw, base, page, args, sweep)
            except studio.Refused as e:
                r = {'page': page.get('name') or page['path'], 'path': page['path'], 'faults': {}, 'notes': [], 'error': str(e)}
                bad += 1
            r['seconds'] = round(time.time() - t1, 1)
            results.append(r)
            bad += told(r, allow)
    finally:
        sw.close()
    print('-- swept %d page%s in %.0f s: %s' % (len(results), '' if len(results) == 1 else 's', time.time() - t0, 'no fault' if not bad else '%d fault%s' % (bad, '' if bad == 1 else 's')))
    kinds = ('content', 'layout', 'function', 'legibility') + (('ar',) if args.theme == 'ar' else ())
    print('   %-34s' % 'page' + ''.join(' %-9s' % ('legible' if k == 'legibility' else k) for k in kinds))
    for r in results:
        cells = []
        for kind in kinds:
            fs = r['faults'].get(kind)
            cells.append('-' if fs is None else ('ok' if not fs else str(len(fs))))
        print('   %-34s' % r['page'][:34] + ''.join(' %-9s' % c for c in cells) + ('  NOT SWEPT' if r.get('error') else ''))
    if args.json:
        with open(args.json, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=1)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
