#!/usr/bin/env python3
"""The drawn page's host script (packages/drawn/web/drawn.js) in a real
browser, headless Chrome: what it hands the program, what it sends the
server and where it leads, over a page's life. The program is a stand-in (a
`crow.js` of a few lines that writes down what it is given and prints what it
is told to), and so is the socket, so no build is wanted, no app is served,
and a lost connection or a late answer is made on purpose:

- a send is numbered, and the program told its number and its event; the
  server's answers are handed on, one that says only that number too;
- a socket lost is said to the program, nothing is sent meanwhile, and the
  one made anew says what was sent is answered, and carries the page's query;
- a title that comes by itself is the tab's;
- a link is followed as the browser follows it: a page of the app by its
  socket, wherever its address is written from; anything else by the browser;
- a page gone to is the tab's session where that stands at the address, and
  begun from the address where it stands at another.

    python3 -I tests/drawn/host.py      (from the repository's root)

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
WEB = os.path.join(ROOT, 'packages', 'drawn', 'web')
CHROME = os.environ.get('LORY_CHROME') or '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
# (held to this machine: it uses no proxy, and any other host is one it cannot find, so neither the page nor the
# browser itself sends anything out)
HELD = ['--no-proxy-server', '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1, EXCLUDE localhost']

# the stand-in for crow.js, and for the browser's sockets: each made is kept
# in `stand.sockets`, opened, spoken through and lost by the check below
STAND_IN = """
window.stand = { given: [], sockets: [], says: null };
window.Crow = { start: (o) => {
  stand.says = o.said;
  return Promise.resolve({ give: (e) => stand.given.push(e), vr_supported: async () => false, ar_supported: async () => false });
} };
window.WebSocket = class {
  constructor(url) { this.url = url; this.readyState = 0; this.sent = []; this.ends = []; stand.sockets.push(this); }
  addEventListener(on, f) { if (on === 'close') this.ends.push(f); }
  send(t) { this.sent.push(JSON.parse(t)); }
  open() { this.readyState = 1; this.onopen({}); }
  tell(m) { this.onmessage({ data: JSON.stringify(m) }); }
  lose() { this.readyState = 3; for (const f of this.ends) f({}); this.onclose({}); }
  close() { this.readyState = 3; setTimeout(() => { for (const f of this.ends) f({}); this.onclose({}); }, 0); }
};
"""

CHECK = """
(async () => {
const { given, sockets } = stand;
const wait = (ms) => new Promise((ok) => setTimeout(ok, ms));
// (waited for, not timed: a machine under load is slow)
const until = async (what, ms) => { const t = performance.now(); while (!what() && performance.now() - t < (ms || 20000)) await wait(20); return !!what(); };
const troubles = [];
window.addEventListener('error', (e) => troubles.push(String(e.message)));
// where the browser would go, written down and not gone to
const led = [];
navigation.addEventListener('navigate', (e) => { if (!e.destination.sameDocument) { led.push(e.destination.url); e.preventDefault(); } });
const told = () => given.filter((e) => e.type === 'told').map((e) => JSON.parse(e.text));
const last = () => sockets[sockets.length - 1];
// a socket's page and the query it was given (`!` where it does not ask for the page drawn)
const at = (k) => { const u = new URL(k.url); return u.pathname + (u.searchParams.get('drawn') === '1' ? ' ' : '! ') + (u.searchParams.get('q') || ''); };
const print = (line) => stand.says('log', line);
const got = {};
const run = async () => {
  await until(() => sockets.length === 1);
  const one = last();
  got.first = at(one);
  one.open();
  one.tell({ type: 'session', token: 'S1' });
  one.tell({ type: 'tree', tree: { node: 'text', text: 'a' }, head: { title: 'A' } });
  got.title = document.title;
  print('@send {"event": "__field:one", "value": "x"}');
  print('@send {"event": "add"}');
  got.sent = one.sent;
  got.numbers = told().filter((m) => m.type === 'sent');
  one.tell({ type: 'ack', ack: 2 });
  got.answered = told().filter((m) => m.type === 'ack');
  one.tell({ type: 'head', head: { title: 'A, done' } });
  got.title_alone = document.title;
  // the page's own address moved by a handler, then its socket lost
  one.tell({ type: 'url', path: '/a', query: 'tab=2' });
  got.html = document.getElementById('html').getAttribute('href');
  one.lose();
  got.lost = told().filter((m) => m.type === 'offline').length;
  given.length = 0;
  print('@send {"event": "add"}');
  got.while_lost = told();
  await until(() => sockets.length === 2);
  got.again = at(last());
  got.token = new URL(last().url).searchParams.get('t');
  last().open();
  got.anew = told().slice(-1).map((m) => m.type);
  got.back = told().map((m) => m.type + ' ' + (m.path || m.ack));
  // links (and the session each socket brings: a link's, then Back's)
  const session = (k) => new URL(k.url).searchParams.get('t') || '';
  got.sessions = {};
  const follow = async (href) => {
    const n = sockets.length;
    const here = location.pathname + location.search;
    led.length = 0;
    print('@go ' + href);
    await wait(60);
    const made = sockets.slice(n).map(at);
    const address = location.pathname + location.search;
    if (sockets.length > n) { last().open(); history.back(); await until(() => location.pathname + location.search === here && sockets.length > n + 1); if (sockets.length > n + 1) last().open(); }
    got.sessions[href] = sockets.slice(n).map(session);
    return [made.join(', '), led.join(', '), made.length ? address : ''];
  };
  got.links = {};
  for (const href of ['/two', '/two?x=1', '/two?q=a?b&c=d%20e', '/two#part', '#part', '#', '/a?tab=2#part', '?tab=3', 'three', location.origin + '/two', 'https://example.com/x', '//example.com/y', 'mailto:a@example.com', 'javascript:document.title=1']) got.links[href] = await follow(href);
  // the tab's sessions of two pages, each left and led to again by a link:
  // `/a` stands at `tab=2`, and `/two` says no address of its own
  const led_to = (href) => { print('@go ' + href); const t = session(last()); last().open(); return t; };
  got.kept = [led_to('/two')];
  last().tell({ type: 'session', token: 'T1' });
  got.kept.push(led_to('/a?tab=2'), led_to('/two?x=1'), led_to('/a'), led_to('/a?tab=2'));
  // (an address moved to another path takes its session with it; and one
  // the HTML page left stands no one here knows where)
  last().tell({ type: 'url', path: '/b', query: 'tab=2' });
  got.kept.push(led_to('/a?tab=2'), led_to('/b?tab=2'));
  last().tell({ type: 'url', path: '/b', query: 'tab=a%20b%2Fc' });
  got.kept.push(led_to('/two'), led_to('/b?tab=a+b/c'));
  last().tell({ type: 'url', path: '/a', query: 'tab=2' });
  sessionStorage.setItem('crow-session:/two', 'H1');
  got.kept.push(led_to('/two'), led_to('/a?tab=2'));
  // a link to what the app serves and is no page: no socket opens for it
  led.length = 0;
  print('@go /report.csv');
  await wait(20);
  last().lose();
  await until(() => led.length > 0, 8000);
  got.file = [led.join(', '), location.pathname, at(last())];
  got.troubles = troubles;
};
await run().catch((e) => { got.error = String(e && e.stack || e); });
fetch('/report', { method: 'POST', body: JSON.stringify(got) });
})();
"""


def checked(got, base):
    """What the page found, against what the host should do: the failures,
    each in words."""
    links = got.get('links') or {}
    wanted = [
        (got.get('error'), None, 'the check itself'),
        (got.get('troubles'), [], 'errors on the page'),
        (got.get('first'), '/_ws/a tab=1', "the page's socket, its query with it"),
        (got.get('title'), 'A · drawn', "the page's title is the tab's"),
        (got.get('sent'), [{'event': '__field:one', 'value': 'x', 'seq': 1}, {'event': 'add', 'seq': 2}], 'a send is numbered'),
        (got.get('numbers'), [{'type': 'sent', 'seq': 1, 'event': '__field:one'}, {'type': 'sent', 'seq': 2, 'event': 'add'}], 'and the program told its number and its event'),
        (got.get('answered'), [{'type': 'ack', 'ack': 2}], 'an answer that says only its number is handed on'),
        (got.get('title_alone'), 'A, done · drawn', "a title that comes by itself is the tab's"),
        (got.get('lost'), 1, 'a socket lost is said to the program'),
        (got.get('while_lost'), [], 'and nothing is sent, nor numbered, without one'),
        (got.get('again'), '/_ws/a tab=2', "the socket made anew carries the page's query as it is now"),
        (got.get('token'), 'S1', 'and its session'),
        (got.get('anew'), ['ack'], 'what was sent on the one before is answered by it'),
        (got.get('back'), ['host /a', 'ack 2'], 'and it is told of nothing else'),
        (links.get('/two'), ['/_ws/two ', '', '/_drawn/two'], "a link to another page opens its socket"),
        (links.get('/two?x=1'), ['/_ws/two x=1', '', '/_drawn/two?x=1'], 'with its query'),
        (links.get('/two?q=a?b&c=d%20e'), ['/_ws/two q=a%3Fb&c=d+e', '', '/_drawn/two?q=a?b&c=d%20e'], 'all of it'),
        (links.get('/two#part'), ['/_ws/two ', '', '/_drawn/two'], 'and without a mark of a place in it'),
        (links.get('#part'), ['', '', ''], 'one to a place in the page shown opens nothing'),
        (links.get('#'), ['', '', ''], 'nor does one to its top'),
        (links.get('/a?tab=2#part'), ['', '', ''], 'nor does the same place named whole'),
        (links.get('?tab=3'), ['/_ws/a tab=3', '', '/_drawn/a?tab=3'], 'a link of a query alone is to this page'),
        ((got.get('sessions') or {}).get('?tab=3'), ['', 'S1'], "begun from the link's address, not the tab's session at another, which Back brings"),
        (got.get('kept'), ['', 'S1', 'T1', '', 'S1', '', 'S1', 'T1', 'S1', '', 'S1'], "a link to where the tab's session of a page stands brings it, and one to elsewhere does not"),
        (links.get('three'), ['/_ws/three ', '', '/_drawn/three'], 'one of a name alone is beside it'),
        (links.get(base + '/two'), ['/_ws/two ', '', '/_drawn/two'], 'one that names the app whole is to its page'),
        (links.get('https://example.com/x'), ['', 'https://example.com/x', ''], 'a link out of the app is the browser\'s'),
        (links.get('//example.com/y'), ['', 'http://example.com/y', ''], 'and one that names only another host'),
        (links.get('mailto:a@example.com'), ['', 'mailto:a@example.com', ''], 'and a letter to someone'),
        (links.get('javascript:document.title=1'), ['', '', ''], 'a script is not followed'),
        (got.get('html'), '/a?tab=2', 'the link to the HTML page is to the address shown'),
        (got.get('file'), [base + '/report.csv', '/_drawn/a', '/_ws/a tab=2'], "a link to a file is the browser's, once no socket opens for it, from the page that holds it"),
    ]
    return [f'{said}: wanted {want!r}, got {was!r}' for was, want, said in wanted if was != want]


def main():
    folder = tempfile.mkdtemp(prefix='lory-drawn-host-')
    reports = queue.Queue()

    def read(name):
        with open(os.path.join(WEB, name), encoding='utf-8') as f:
            return f.read()

    page = read('index.html').replace('</body>', '<script src="/check.js"></script></body>')
    served = {'/_drawn/a': ('text/html', page), '/_drawn/drawn.js': ('text/javascript', read('drawn.js')),
              '/_drawn/build/crow.js': ('text/javascript', STAND_IN), '/check.js': ('text/javascript', CHECK),
              '/report.csv': ('text/csv', 'a,b\n1,2\n')}

    class Quiet(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def answer(self, whole):
            kind, body = served.get(self.path.split('?')[0], ('', None))
            if body is None:
                self.send_response(404)
                self.end_headers()
                return
            self.send_response(200)
            self.send_header('Content-Type', kind + '; charset=utf-8')
            self.end_headers()
            if whole:
                self.wfile.write(body.encode('utf-8'))

        def do_GET(self):
            self.answer(True)

        def do_HEAD(self):
            self.answer(False)

        def do_POST(self):
            reports.put(self.rfile.read(int(self.headers.get('Content-Length') or 0)).decode('utf-8', 'replace'))
            self.send_response(204)
            self.end_headers()

    server = http.server.ThreadingHTTPServer(('127.0.0.1', int(os.environ.get('LORY_PORT') or 0)), Quiet)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{server.server_address[1]}'
    try:
        chrome = subprocess.Popen([CHROME, '--headless=new', *HELD, '--no-first-run', '--window-size=800,800',
                                   '--disable-background-timer-throttling', '--disable-renderer-backgrounding',
                                   '--disable-backgrounding-occluded-windows', f'--user-data-dir={folder}/profile',
                                   f'{base}/_drawn/a?tab=1'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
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
        failures = checked(json.loads(said), base)
        for f in failures:
            print('✗', f)
        if not failures:
            print("✓ the drawn page's host: sends and answers, a socket lost and made anew, titles, links")
        return 1 if failures else 0
    finally:
        shutil.rmtree(folder, ignore_errors=True)


if __name__ == '__main__':
    sys.exit(main())
