#!/usr/bin/env python3
"""The kit's chart widget (packages/kit/widgets/chart.js) in a real browser:
what it does with an element over its life, in headless Chrome. The chart
program is a stand-in (a `crow.js` of a few lines, which draws nothing and
writes down what it is asked), so no build is wanted and each fault can be
made on purpose:

- a program that cannot start (no WebGL, a server that is down) is tried
  again after a second, then two, then four, never four times a second, and
  the chart says why meanwhile;
- one that starts at last draws, and the words go;
- a program that stops on its charts says so in the chart's place, is not
  started again on the same charts, and is never handed another chart;
- given other charts, the element has a chart again;
- an element that becomes another and a chart again is mounted afresh.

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
CHROME = os.environ.get('LORY_CHROME') or '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'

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
(async () => {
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
        served = {'/': ('text/html', PAGE), '/chart.js': ('text/javascript', f.read()), '/charts/crow.js': ('text/javascript', STAND_IN)}

    class Quiet(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            kind, body = served.get(self.path, ('', None))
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
        chrome = subprocess.Popen([CHROME, '--headless=new', '--no-first-run', '--window-size=800,800',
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
            print("✓ the kit's chart in a browser: refused, recovered, stopped, given other charts, made another element and back")
        return 1 if failures else 0
    finally:
        shutil.rmtree(folder, ignore_errors=True)


if __name__ == '__main__':
    sys.exit(main())
