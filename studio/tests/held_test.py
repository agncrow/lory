"""No test of this repository reaches past this machine: every program that
starts a browser holds it there (studio.py's `held_to`), so what a page asks
for elsewhere, and what the browser asks its makers, is refused before
anything is sent.

    python3 -I studio/tests/held_test.py

What stands elsewhere is stood in for, by servers of this file's own: one
under a name (`outside.localhost`, which a browser takes to this machine by
itself), one under a number (`::1`, this machine's other one). Each writes
down what it hears. Without a Chrome (LORY_CHROME names another) the two
tests that open a page are skipped.
"""
import ast
import http.server
import os
import re
import socket
import sys
import threading
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.dirname(HERE))
import studio  # noqa: E402

# each way a page has of asking for something: a picture, a request, a line
# sent as it goes, a socket; `home` this machine by its name
PAGE = """<!doctype html><title>asks</title><script>
const told = {};
const ask = (name, wanted) => wanted.then(() => { told[name] = 'came'; }, () => { told[name] = 'refused'; });
const picture = (at) => new Promise((ok, no) => { const i = new Image(); i.onload = i.onerror = (e) => (e.type === 'load' ? ok : no)(); i.src = at; });
const socket = (at) => new Promise((ok, no) => { const s = new WebSocket(at); s.onopen = ok; s.onerror = no; });
const all = Promise.all([
  ask('picture', picture('http://outside.localhost:NAMED/picture')),
  ask('request', fetch('http://outside.localhost:NAMED/request')),
  ask('socket', socket('ws://outside.localhost:NAMED/socket')),
  ask('number', fetch('http://[::1]:NUMBERED/number')),
  ask('home', fetch('http://localhost:HOME/home')),
]).then(() => JSON.stringify(told));
navigator.sendBeacon('http://outside.localhost:NAMED/told', 'x');
</script>"""
DOT = b'\x89PNG\r\n\x1a\n\0\0\0\rIHDR\0\0\0\1\0\0\0\1\x08\6\0\0\0\x1f\x15\xc4\x89\0\0\0\nIDATx\x9cc\0\1\0\0\5\0\1\r\n-\xb4\0\0\0\0IEND\xaeB`\x82'


class Six(http.server.ThreadingHTTPServer):
    address_family = socket.AF_INET6


class Hears(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.server.heard.append(self.path)
        body, kind = (self.server.page.encode(), 'text/html') if self.path == '/' else (DOT, 'image/png')
        self.send_response(200)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(body)

    do_POST = do_GET

    def log_message(self, *words):
        pass


class ABrowserHeld(unittest.TestCase):
    def server(self, kind, host):
        s = kind((host, 0), Hears)
        s.heard, s.page = [], ''
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        return s

    def opened(self, at):
        """The page at `at` (`home` or `named`) opened by the Studio's browser: what it says of each thing it asked for."""
        self.home, self.named = self.server(http.server.ThreadingHTTPServer, '127.0.0.1'), self.server(http.server.ThreadingHTTPServer, '127.0.0.1')
        self.numbered = self.server(Six, '::1')
        ports = {'HOME': self.home, 'NAMED': self.named, 'NUMBERED': self.numbered}
        self.home.page = self.named.page = re.sub('HOME|NAMED|NUMBERED', lambda m: str(ports[m.group()].server_address[1]), PAGE)
        url = 'http://127.0.0.1:%d/' % self.home.server_address[1] if at == 'home' else 'http://outside.localhost:%d/' % self.named.server_address[1]
        chrome = studio.Chrome(at=url)
        try:
            tab = chrome.tab()
            self.addCleanup(tab.close)
            tab.ask('Page.navigate', {'url': url})
            till = time.time() + 30
            while tab.evaluate('typeof all') != 'object':
                self.assertLess(time.time(), till, 'the page did not open')
                time.sleep(0.05)
            told = tab.evaluate('all')
            # (what is sent as the page goes on has no answer to wait for)
            time.sleep(0.5)
            return ast.literal_eval(told)
        finally:
            chrome.close()

    @unittest.skipUnless(os.path.exists(studio.CHROME), 'no Chrome at %s (LORY_CHROME names another)' % studio.CHROME)
    def test_a_page_reaches_this_machine_alone(self):
        told = self.opened('home')
        self.assertEqual(told, {'picture': 'refused', 'request': 'refused', 'socket': 'refused', 'number': 'refused', 'home': 'came'})
        self.assertEqual((self.named.heard, self.numbered.heard), ([], []))

    @unittest.skipUnless(os.path.exists(studio.CHROME), 'no Chrome at %s (LORY_CHROME names another)' % studio.CHROME)
    def test_a_page_that_another_machine_serves_reaches_that_machine_too(self):
        # (and so the page above would have been heard, had its browser not been held)
        told = self.opened('named')
        self.assertEqual((told['picture'], told['request'], told['number'], told['home']), ('came', 'came', 'refused', 'came'))
        self.assertLessEqual({'/', '/picture', '/request', '/socket', '/told'}, set(self.named.heard))
        self.assertEqual(self.numbered.heard, [])

    def test_the_hosts_let_by_are_those_of_the_pages_given(self):
        self.assertEqual(studio.held_to(), ['--no-proxy-server', '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1, EXCLUDE localhost'])
        self.assertEqual(studio.held_to(''), studio.held_to())
        self.assertEqual(studio.held_to('http://localhost:3900/a?b=c'), studio.held_to())
        self.assertEqual(studio.held_to('https://App.example:3900/a', 'http://[fe80::1]:80/')[1], studio.held_to()[1] + ', EXCLUDE app.example, EXCLUDE fe80::1')
        # (an address is no place to write a rule in)
        self.assertEqual(studio.held_to('http://a,EXCLUDE *:80/'), studio.held_to())


class EveryBrowser(unittest.TestCase):
    def test_every_program_that_starts_a_browser_holds_it(self):
        found = 0
        for folder, folders, files in os.walk(ROOT):
            folders[:] = [f for f in folders if not f.startswith('.') and f not in ('crow_modules', 'node_modules', 'main_web', 'target')]
            for name in files:
                path = os.path.join(folder, name)
                if not name.endswith('.py') or path == os.path.abspath(__file__):
                    continue
                tree = ast.parse(studio.read(path), path)
                held = [ast.literal_eval(n.value) for n in ast.walk(tree) if isinstance(n, ast.Assign) and [getattr(t, 'id', '') for t in n.targets] == ['HELD']]
                for n in ast.walk(tree):
                    if isinstance(n, ast.List) and n.elts and getattr(n.elts[0], 'id', '') == 'CHROME':
                        found += 1
                        kept = [ast.unparse(e.value) for e in n.elts if isinstance(e, ast.Starred)]
                        where = '%s:%d' % (os.path.relpath(path, ROOT), n.lineno)
                        self.assertTrue('HELD' in kept or any(k.startswith('held_to(') for k in kept), where + ' starts a browser that is not held to this machine')
                        self.assertTrue('HELD' not in kept or held == [studio.held_to()], where + ' holds its browser otherwise than studio.py does')
        self.assertGreaterEqual(found, 15)


if __name__ == '__main__':
    unittest.main()
