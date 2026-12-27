#!/usr/bin/env python3
"""The kit's chart widget (packages/kit/widgets/chart.js) and its styles
(packages/kit/css/kit.css) in a real browser, headless Chrome.

What the widget does with an element over its life. The chart program is a
stand-in (a `crow.js` of a few lines, which draws nothing and writes down
what it is asked), so no build is wanted and each fault can be made on
purpose:

- a program that cannot start (no WebGL, a server that is down) is tried
  again after a second, then two, then four, never four times a second, and
  the chart says why meanwhile;
- one that starts at last draws, and the words go;
- a program that stops on its charts says so in the chart's place, is not
  started again on the same charts, and is never handed another chart;
- given other charts, the element has a chart again;
- bars and lines leave the wheel, and a finger drawn up or down, to the page,
  which would not scroll past them; candles take both;
- an element that becomes another and a chart again is mounted afresh.

And a table of forty columns in a card, on a computer's window and on a
tablet's: the page is no wider than its window, the table goes by sideways
in its card, and its pager stays in sight wherever it stands; a table that
fits has its pager where Crow puts it, at the right.

And a page whose names are two hundred letters with no place to break (the
workspace in the top bar, a heading, a line of words, a list's entry, a
choice, a tab, what a program printed), on a computer, a tablet and a phone:
nothing pushes the page sideways or ends past its edge, and a dashboard's
tiles are three across, two and one, a table's as wide as the grid.

    python3 -I tests/kit/browser.py      (from the repository's root)

Nothing is installed: the browser is this Mac's Chrome (LORY_CHROME names
another), and the rest is Python's own library.
"""
import http.server
import json
import os
import queue
import shutil
import subprocess
import sys
import tempfile
import threading

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WIDGET = os.path.join(ROOT, 'packages', 'kit', 'widgets', 'chart.js')
STYLES = os.path.join(ROOT, 'packages', 'kit', 'css', 'kit.css')
CHROME = os.environ.get('LORY_CHROME') or '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
# (held to this machine: it uses no proxy, and any other host is one it cannot find, so neither the page nor the
# browser itself sends anything out)
HELD = ['--no-proxy-server', '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1, EXCLUDE localhost']

# the stand-in for crow.js: `refuse` while a start is refused; a program
# given charts whose words hold `bad` stops, as Crow's own does, and draws
# nothing after
STAND_IN = """
var refuse = '';
var starts = 0;
var programs = [];
var Crow = { start: (o) => {
  starts++;
  if (refuse) return Promise.reject(new Error(refuse));
  const page = { n: programs.length, charts: [], stopped: false,
    give: (e) => { if (e.type === 'text') page.charts.push(e.text); },
    step: () => {
      if (page.stopped || !page.charts.length) return false;
      if (page.charts[page.charts.length - 1].includes('bad')) { page.stopped = true; o.said('stopped', 'it holds nothing to draw'); return false; }
      o.said('log', '@height 200');
      return true;
    } };
  programs.push(page);
  return Promise.resolve(page);
} };
"""

# a card with a table of `n` columns, as a page Build wrote draws it, with
# what Crow's own stylesheet says of tables
CARD = """<!DOCTYPE html><html><head><link rel="stylesheet" href="/kit.css"><style>
body { margin: 0; } table { border-collapse: collapse; width: 100%; } th, td { padding: 8px 12px; white-space: nowrap; }
td.crow-pager { text-align: right; } .stack { display: flex; flex-direction: column; }
</style></head><body><div class="mainbody stack"><div class="card stack" style="padding: 16px"><div id="rows"></div></div></div>
<script>
const n = Number(location.search.slice(1));
const row = (of) => '<tr>' + Array.from({ length: n }, (_, i) => of(i)).join('') + '</tr>';
document.getElementById('rows').innerHTML = '<table><thead>' + row((i) => '<th>column number ' + i + '</th>') + '</thead><tbody>'
  + row((i) => '<td>' + i + '</td>') + '</tbody><tfoot><tr><td class="crow-pager" colspan="' + n + '"><button>Previous</button><span>1 of 1</span><button>Next</button></td></tr></tfoot></table>';
</script></body></html>
"""

# a page as Build writes one, everything in it named with two hundred letters,
# with what Crow's own stylesheet says of its parts
NAMES = """<!DOCTYPE html><html><head><link rel="stylesheet" href="/kit.css"><style>
body { margin: 0; } .stack { display: flex; flex-direction: column; } .row, .crow-tabs { display: flex; }
@media (max-width: 599px) { .crow-tabs { overflow-x: auto; max-width: 100%; } }
</style></head><body><div class="shell"><div class="main">
<div class="topwrap"><div class="row topbar" style="flex-wrap: nowrap; justify-content: space-between">
  <div class="row brand" style="flex-wrap: wrap"><p>The frame</p><button>New thing</button></div>
  <div class="row tools" style="flex-wrap: nowrap"><label class="ctl wspick">Workspace <select><option>NAME</option></select></label><input><button>Account</button></div>
</div></div>
<div class="mainbody stack"><div class="card stack" style="padding: 16px">
  <h2>NAME</h2><p>NAME</p><div class="row"><p>NAME</p></div>
  <div class="stack kit-list kit-pressed"><div class="stack kit-entries"><button class="kit-entry">NAME</button></div></div>
  <label class="ctl crow-select">Table <select><option>NAME</option></select></label>
  <div class="ctl crow-tabs"><label><input type="radio" name="tab">NAME</label><label><input type="radio" name="tab">Other</label></div>
  <pre>NAME</pre>
  <div class="grid kit-tiles" style="display: grid; gap: 16px; grid-template-columns: repeat(3, 1fr)">
    <div class="kit-tile kit-tile-wide"><p>NAME</p></div><div class="kit-tile"><p>NAME</p></div><div class="kit-tile">b</div><div class="kit-tile">c</div>
  </div>
</div></div></div></div>
<script>document.body.innerHTML = document.body.innerHTML.replaceAll('NAME', 'along'.repeat(40));</script></body></html>
"""

PAGE = """<!DOCTYPE html><html><head><title>kit chart</title></head><body>
<div id="one" data-crow-widget="chart" style="width:400px"></div>
<div id="two" data-crow-widget="chart" style="width:400px"></div>
<script src="/charts/crow.js"></script>
<script type="module">
import * as chart from '/chart.js';
const troubles = [];
window.addEventListener('error', (e) => troubles.push(String(e.message)));
const wait = (ms) => new Promise((ok) => setTimeout(ok, ms));
// (waited for, not timed: a machine under load is slow)
const until = async (what, ms) => { const t = performance.now(); while (!what() && performance.now() - t < (ms || 20000)) await wait(30); return !!what(); };
const one = document.getElementById('one'), two = document.getElementById('two');
const spec = (title) => ({ spec: JSON.stringify({ h: 200, charts: [{ id: title, kind: 'bars' }] }) });
const canvases = (el) => el.querySelectorAll('canvas').length;
// the page's own props on the element, as Crow writes them
const tell = (el, props, how) => { el.setAttribute('data-crow-props', JSON.stringify(props)); how(el, props, () => {}); };
const got = {};
// a card with a table of `n` columns in a window `wide` across: whether the
// page keeps to it, whether the table goes sideways in its card, and how
// far the pager's end is from the card's, as it opens and once moved along
const card = async (wide, n) => {
  const frame = document.createElement('iframe');
  frame.style.cssText = 'border:0;height:300px;width:' + wide + 'px';
  frame.src = '/card?' + n;
  document.body.appendChild(frame);
  const doc = () => frame.contentDocument;
  await until(() => doc() && doc().readyState === 'complete' && doc().querySelector('.crow-pager'));
  const box = doc().getElementById('rows');
  const off = () => Math.round(box.getBoundingClientRect().right - doc().querySelector('.crow-pager').getBoundingClientRect().right);
  const said = { kept: doc().documentElement.scrollWidth <= wide, goes: box.scrollWidth > box.clientWidth, opened: off() };
  box.scrollLeft = 700;
  await wait(50);
  said.moved = off();
  frame.remove();
  return said;
};
// a page of long names in a window `wide` across: whether it keeps to it,
// what of it ends past its edge, how many tiles stand side by side, and how
// far a table's tile is from being as wide as the grid
const named = async (wide) => {
  const frame = document.createElement('iframe');
  frame.style.cssText = 'border:0;height:600px;width:' + wide + 'px';
  frame.src = '/names';
  document.body.appendChild(frame);
  const doc = () => frame.contentDocument;
  await until(() => doc() && doc().readyState === 'complete' && doc().querySelector('.kit-tiles') && !doc().querySelector('.kit-tiles').textContent.includes('NAME'));
  const past = [...doc().querySelectorAll('h2, p, button, select, input, pre, .crow-tabs label')].filter((e) => e.getBoundingClientRect().right > wide + 1 && !(wide < 600 && e.closest('.crow-tabs')));
  const grid = doc().querySelector('.kit-tiles').getBoundingClientRect();
  const tiles = [...doc().querySelectorAll('.kit-tile')].map((e) => e.getBoundingClientRect());
  const said = { kept: doc().documentElement.scrollWidth <= wide, past: past.map((e) => e.tagName + ' ' + e.className), across: tiles.filter((t) => Math.abs(t.top - tiles[1].top) < 1).length, short: Math.round(grid.width - tiles[0].width) };
  frame.remove();
  return said;
};
(async () => {
  got.names = [await named(1200), await named(800), await named(390)];
  got.wide = [await card(1200, 40), await card(800, 40)];
  got.narrow = await card(1200, 3);
  refuse = 'no WebGL2';
  tell(one, spec('first'), chart.mount);
  await until(() => one.textContent !== '');
  const began = performance.now();
  await wait(2500);
  got.starts = starts;
  got.over = Math.round(performance.now() - began);
  got.why = one.textContent;
  refuse = '';
  got.recovered = await until(() => canvases(one) === 1);
  got.words_after = one.textContent;
  got.charts = programs[0] && programs[0].charts.length;
  // charts it stops on
  const before = starts;
  tell(one, spec('bad'), chart.update);
  got.stopped = await until(() => one.textContent.includes('stopped'));
  got.stopped_words = one.textContent;
  got.stopped_canvases = canvases(one);
  await wait(1200);
  got.starts_after_stop = starts - before;
  // another chart is not drawn by the program that stopped
  tell(two, spec('second'), chart.mount);
  got.second = await until(() => canvases(two) === 1);
  got.second_drawn_by = programs.findIndex((p) => p.charts.some((c) => c.includes('second')));
  // what the wheel and a finger over it are: the page's, or the chart's
  const kept = () => {
    const turn = new WheelEvent('wheel', { deltaY: 120, bubbles: true, cancelable: true });
    let heard = false;
    const canvas = two.querySelector('canvas');
    canvas.addEventListener('wheel', () => { heard = true; }, { once: true });
    canvas.dispatchEvent(turn);
    return [heard, canvas.style.touchAction];
  };
  got.bars_take = kept();
  tell(two, { spec: JSON.stringify({ h: 200, charts: [{ id: 'fourth', kind: 'candles' }] }) }, chart.update);
  got.candles_take = kept();
  // other charts for the first
  tell(one, spec('third'), chart.update);
  got.third = await until(() => canvases(one) === 1 && programs.some((p) => p.charts.some((c) => c.includes('third'))));
  got.third_words = one.textContent;
  // the element another for a while, then the same chart again
  one.setAttribute('data-crow-widget', 'other');
  got.taken_out = await until(() => canvases(one) === 0);
  one.setAttribute('data-crow-widget', 'chart');
  got.back = await until(() => canvases(one) === 1);
  got.troubles = troubles;
  got.programs = programs.length;
})().catch((e) => { got.error = String(e && e.stack || e); }).then(() => fetch('/report', { method: 'POST', body: JSON.stringify(got) }));
</script></body></html>
"""


def checked(got):
    """What the page found, against what the widget should do: the failures,
    each in words."""
    wanted = [
        ('error', None, 'the check itself'),
        ('wide', [{'kept': True, 'goes': True, 'opened': 0, 'moved': 0}] * 2, 'a table wider than its card goes by inside it, its pager in sight'),
        ('narrow', {'kept': True, 'goes': False, 'opened': 0, 'moved': 0}, 'and one that fits is as it was'),
        ('names', [{'kept': True, 'past': [], 'across': n, 'short': 0} for n in (3, 2, 1)], 'no long name pushes a page sideways, and tiles stand as many side by side as fit'),
        ('troubles', [], 'errors on the page'),
        ('why', 'the chart did not load: no WebGL2', 'a chart that cannot start says why'),
        ('recovered', True, 'one that can start at last is drawn'),
        ('words_after', '', 'and its words are gone'),
        ('stopped', True, 'a program that stops is said'),
        ('stopped_words', 'the chart stopped: it holds nothing to draw', 'with its reason'),
        ('stopped_canvases', 0, 'in place of a blank canvas'),
        ('starts_after_stop', 0, 'and is not started again on the same charts'),
        ('second', True, 'another chart is drawn'),
        ('second_drawn_by', 1, 'by a program of its own, not the one that stopped'),
        ('bars_take', [False, 'pan-y'], 'bars leave the wheel and a finger drawn up or down to the page'),
        ('candles_take', [True, 'none'], 'and candles take both'),
        ('third', True, 'given other charts the element has a chart again'),
        ('third_words', '', 'and no words'),
        ('taken_out', True, 'an element that is a chart no more holds no canvas'),
        ('back', True, 'and has one when it is a chart again'),
    ]
    failures = [f'{said}: wanted {want!r}, got {got.get(name)!r}' for name, want, said in wanted if got.get(name) != want]
    # (at once, after a second, and after two more: a slow machine may have
    # come to a later one)
    if not 1 <= got.get('starts', 0) <= 2 + got.get('over', 0) // 2000:
        failures.append(f"a chart that cannot start was started {got.get('starts')} times in {got.get('over')} ms")
    return failures


def main():
    folder = tempfile.mkdtemp(prefix='lory-kit-browser-')
    reports = queue.Queue()
    with open(WIDGET, encoding='utf-8') as f:
        served = {'/': ('text/html', PAGE), '/card': ('text/html', CARD), '/names': ('text/html', NAMES), '/chart.js': ('text/javascript', f.read()), '/charts/crow.js': ('text/javascript', STAND_IN)}
    with open(STYLES, encoding='utf-8') as f:
        served['/kit.css'] = ('text/css', f.read())

    class Quiet(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            kind, body = served.get(self.path.split('?')[0], ('', None))
            if body is None:
                self.send_response(404)
                self.end_headers()
                return
            self.send_response(200)
            self.send_header('Content-Type', kind + '; charset=utf-8')
            self.end_headers()
            self.wfile.write(body.encode('utf-8'))

        def do_POST(self):
            reports.put(self.rfile.read(int(self.headers.get('Content-Length') or 0)).decode('utf-8', 'replace'))
            self.send_response(204)
            self.end_headers()

    server = http.server.ThreadingHTTPServer(('127.0.0.1', int(os.environ.get('LORY_PORT') or 0)), Quiet)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        chrome = subprocess.Popen([CHROME, '--headless=new', *HELD, '--no-first-run', '--window-size=800,800',
                                   '--disable-background-timer-throttling', '--disable-renderer-backgrounding',
                                   '--disable-backgrounding-occluded-windows', f'--user-data-dir={folder}/profile',
                                   f'http://127.0.0.1:{server.server_address[1]}/'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            said = reports.get(timeout=300)
        except queue.Empty:
            said = ''
        finally:
            chrome.terminate()
            try:
                chrome.wait(10)
            except subprocess.TimeoutExpired:
                chrome.kill()
                chrome.wait()
            server.shutdown()
        if not said:
            print('✗ the page reported nothing in five minutes')
            return 1
        failures = checked(json.loads(said))
        for f in failures:
            print('✗', f)
        if not failures:
            print("✓ the kit's chart in a browser: refused, recovered, stopped, given other charts, made another element and back; the wheel and a finger over bars are the page's; a wide table goes by in its card, and long names stay in theirs")
        return 1 if failures else 0
    finally:
        shutil.rmtree(folder, ignore_errors=True)


if __name__ == '__main__':
    sys.exit(main())
