"""The Studio's server asked by hand, with no browser: who may ask the helper,
what it does with a design's files, and what it answers to a request that is
not as it should be.

    python3 -I studio/tests/server_test.py

Each test serves a design of its own, in a new folder that is removed after
it, on a free port of this machine.
"""
import http.client
import json
import os
import shutil
import socket
import sys
import tempfile
import threading
import tracemalloc
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import studio  # noqa: E402

OURS = {'X-Lory-Studio': '1'}


class Served(unittest.TestCase):
    def setUp(self):
        self.folder = os.path.realpath(tempfile.mkdtemp(prefix='server-test-'))
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.design = os.path.join(self.folder, 'app', 'design')
        self.put('app.yaml', 'application:\n  id: app\n')
        self.put('pages/home.yaml', 'page:\n  id: home\n')
        self.server = studio.serving('', 0, studio.Headset(), [self.design])
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def put(self, name, text):
        path = os.path.join(self.design, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(text)
        return path

    def ask(self, path, body=None, headers=OURS):
        """The answer's code and its text (read as JSON where it is that)."""
        c = http.client.HTTPConnection('127.0.0.1', self.port, timeout=20)
        try:
            c.request('GET' if body is None else 'POST', path, None if body is None else json.dumps(body), dict(headers, Host='localhost:%d' % self.port))
            r = c.getresponse()
            text = r.read().decode('utf-8')
            return r.status, json.loads(text) if r.getheader('Content-Type') == 'application/json' else text
        finally:
            c.close()

    def sent(self, words, more=b'', wait=10):
        """What comes back for bytes sent as they are, until the server ends the connection or says no more for `wait` seconds."""
        with socket.create_connection(('127.0.0.1', self.port), timeout=wait) as s:
            s.sendall(words.replace('\n', '\r\n').encode('latin-1') + more)
            got = b''
            try:
                while True:
                    part = s.recv(1 << 16)
                    if not part:
                        return got, True
                    got += part
            except socket.timeout:
                return got, False
            except ConnectionResetError:
                return got, True


class WhoMayAsk(Served):
    def test_a_page_of_another_site_is_refused_whatever_it_asks(self):
        for path, body in (('/spec/list', None), ('/spec/write', {'name': 'app.yaml', 'text': 'x'}), ('/device/state', None), ('/project/offered', None), ('/flow/run', {})):
            for headers in ({}, dict(OURS, Origin='http://evil.example'), {'Origin': 'http://localhost:3990'}, dict(OURS, Origin='null')):
                self.assertEqual(self.ask(path, body, headers)[0], 403, (path, headers))
        c = http.client.HTTPConnection('127.0.0.1', self.port, timeout=20)
        c.request('GET', '/spec/list', None, dict(OURS, Host='evil.example:%d' % self.port))
        self.assertEqual(c.getresponse().status, 403)
        c.close()
        self.assertEqual(studio.read(os.path.join(self.design, 'app.yaml')), 'application:\n  id: app\n')

    def test_what_a_refused_page_sends_is_not_held(self):
        # (the server runs in this program, so what it holds is counted here: 48 MB sent, a few MB held)
        piece = b'0' * (1 << 20)
        tracemalloc.start()
        try:
            with socket.create_connection(('127.0.0.1', self.port), timeout=20) as s:
                s.sendall(('POST /spec/write HTTP/1.1\r\nHost: localhost:%d\r\nOrigin: http://evil.example\r\nContent-Type: text/plain\r\nContent-Length: %d\r\n\r\n' % (self.port, 48 << 20)).encode())
                for _ in range(48):
                    s.sendall(piece)
                got = s.recv(1 << 16)
            held = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        self.assertIn(b' 403 ', got.split(b'\r\n', 1)[0])
        self.assertLess(held, 8 << 20)

    def test_a_refused_body_is_never_taken_for_the_next_request(self):
        inner = json.dumps({'at': 0, 'name': 'pages/slipped.yaml', 'text': 'x'}).encode()
        inner = b'POST /spec/write HTTP/1.1\r\nHost: localhost\r\nX-Lory-Studio: 1\r\nContent-Length: %d\r\n\r\n%s' % (len(inner), inner)
        for path in ('/spec/write', '/nothing'):
            for length in (str(len(inner)), '-1', 'abc'):
                self.sent('POST %s HTTP/1.1\nHost: localhost:%d\nOrigin: http://evil.example\nContent-Type: text/plain\nContent-Length: %s\n\n' % (path, self.port, length), inner, wait=1)
        self.assertFalse(os.path.exists(os.path.join(self.design, 'pages', 'slipped.yaml')))

    def test_a_body_past_the_most_or_of_no_length_is_said_to_be(self):
        head = 'POST /spec/write HTTP/1.1\nHost: localhost:%d\nX-Lory-Studio: 1\nContent-Length: ' % self.port
        for said in ('-1', 'abc', '\u00b2'):
            got, ended = self.sent(head + said + '\n\n', wait=5)
            self.assertIn(b' 400 ', got.split(b'\r\n', 1)[0], said)
            self.assertTrue(ended, said)
        was, studio.MOST_BODY = studio.MOST_BODY, 1000
        try:
            self.assertEqual(self.ask('/spec/write', {'at': 0, 'name': 'pages/home.yaml', 'text': 'x' * 1000})[0], 413)
            self.assertEqual(self.ask('/spec/write', {'at': 0, 'name': 'pages/home.yaml', 'text': 'x' * 900})[0], 200)
        finally:
            studio.MOST_BODY = was


class Pages(Served):
    def test_a_file_of_the_studio_is_served_and_nothing_beside_it(self):
        self.assertEqual(self.ask('/studio/', headers={})[0], 200)
        for path in ('/studio/../studio.py', '/studio/%2e%2e/studio.py', '/studio/..%2fstudio.py', '/studio//etc/hosts', '/studio/%00', '/app.yaml'):
            self.assertEqual(self.ask(path, headers={})[0], 404, path)


if __name__ == '__main__':
    unittest.main()
