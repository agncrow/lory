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
import time
import tracemalloc
import unittest
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import studio  # noqa: E402
# (a headset that somebody has on this Mac's cable is asked nothing: there is no cable tool here)
studio.ADB = ''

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


class DesignFiles(Served):
    def test_a_file_is_written_whole_and_nothing_is_left_beside_it(self):
        code, got = self.ask('/spec/write', {'at': 0, 'name': 'pages/new/one.yaml', 'text': 'page:\n  id: één\n'})
        self.assertEqual((code, got), (200, {'written': 'pages/new/one.yaml'}))
        self.assertEqual(studio.read(os.path.join(self.design, 'pages', 'new', 'one.yaml')), 'page:\n  id: één\n')
        self.assertEqual(os.listdir(os.path.join(self.design, 'pages', 'new')), ['one.yaml'])

    def test_saves_of_one_file_at_once_all_succeed_and_leave_one_of_the_texts(self):
        texts = ['# %s\n' % k + ('%s: a line of text\n' % k) * n for k, n in (('a', 3000), ('b', 1200), ('c', 5000), ('d', 200))]
        for path, name, file in (('/spec/write', 'pages/home.yaml', os.path.join(self.design, 'pages', 'home.yaml')), ('/spec/query', 'queries/one.sql', os.path.join(self.folder, 'app', 'queries', 'one.sql'))):
            for _ in range(15):
                codes = []
                asked = [threading.Thread(target=lambda t=t: codes.append(self.ask(path, {'at': 0, 'name': name, 'text': t})[0])) for t in texts]
                for t in asked:
                    t.start()
                for t in asked:
                    t.join()
                self.assertEqual(codes, [200] * 4)
                self.assertIn(studio.read(file), texts)
            self.assertEqual([n for n in os.listdir(os.path.dirname(file)) if n.endswith('.part')], [])

    def test_a_save_that_fails_leaves_the_file_as_it_was(self):
        # (half of a surrogate pair is no text a file can hold: the write stops part way)
        code, _ = self.ask('/spec/write', {'at': 0, 'name': 'pages/home.yaml', 'text': 'page: ' + 'x' * 100000 + '\ud800'})
        self.assertEqual(code, 500)
        self.assertEqual(studio.read(os.path.join(self.design, 'pages', 'home.yaml')), 'page:\n  id: home\n')
        self.assertEqual(os.listdir(os.path.join(self.design, 'pages')), ['home.yaml'])

    def test_a_file_outside_the_design_is_neither_read_nor_written(self):
        outside = os.path.join(self.folder, 'outside.yaml')
        with open(outside, 'w', encoding='utf-8') as f:
            f.write('kept')
        os.symlink(outside, os.path.join(self.design, 'linked.yaml'))
        for name in ('../../outside.yaml', outside, 'pages/../../../outside.yaml', 'linked.yaml', 'app.txt', ''):
            self.assertEqual(self.ask('/spec/write', {'at': 0, 'name': name, 'text': 'x'})[0], 409, name)
            self.assertEqual(self.ask('/spec/remove', {'at': 0, 'name': name})[0], 409, name)
        self.assertEqual(self.ask('/spec/read?at=0&name=..%2F..%2Foutside.yaml')[0], 409)
        self.assertEqual(self.ask('/spec/read?at=0&name=linked.yaml')[0], 409)
        self.assertEqual(self.ask('/spec/query', {'at': 0, 'name': 'queries/../x.sql', 'text': 'x'})[0], 409)
        self.assertEqual(studio.read(outside), 'kept')

    def test_a_file_that_cannot_be_read_is_named(self):
        # (one such keeps the whole design from being opened: its name is what a reader needs)
        for name, put in (('pages/latin.yaml', lambda at: open(at, 'wb').write(b'page: caf\xe9\n')), ('pages/away.yaml', lambda at: os.symlink('/etc/hosts', at))):
            at = os.path.join(self.design, name)
            put(at)
            # (the page asks for all of them, and for one at a time where it is refused)
            for path in ('/spec/all?at=0', '/spec/read?at=0&name=' + name):
                code, said = self.ask(path)
                self.assertEqual(code, 409, said)
                self.assertIn(name, str(said))
            os.remove(at)
        self.assertEqual(self.ask('/spec/all?at=0')[0], 200)

    def test_a_hidden_file_is_none_of_the_designs(self):
        # (an editor's lock is a link to nowhere, macOS's own `._` file is not text)
        os.symlink('someone@a.mac.1766', os.path.join(self.design, 'pages', '.#home.yaml'))
        with open(os.path.join(self.design, 'pages', '._home.yaml'), 'wb') as f:
            f.write(b'\x00\x05\x16\x07\xb0\xff')
        self.put('.removed/20260101-000000-old.yaml', 'x')
        self.assertEqual(self.ask('/spec/list')[1]['folders'][0]['files'], ['app.yaml', 'pages/home.yaml'])
        code, got = self.ask('/spec/all?at=0')
        self.assertEqual(code, 200, got)
        self.assertEqual(sorted(got['files']), ['app.yaml', 'pages/home.yaml'])

    def test_two_files_removed_at_once_are_both_kept(self):
        # (within a second, and of names that come to one: `pages/a.yaml` and `pages-a.yaml`)
        kept = {}
        for text in ('first', 'second', 'third'):
            self.put('pages/a.yaml', text)
            kept[self.ask('/spec/remove', {'at': 0, 'name': 'pages/a.yaml'})[1]['kept']] = text
        self.put('pages-a.yaml', 'another')
        kept[self.ask('/spec/remove', {'at': 0, 'name': 'pages-a.yaml'})[1]['kept']] = 'another'
        self.assertEqual({name: studio.read(os.path.join(self.design, name)) for name in kept}, kept)
        self.assertEqual(len(kept), 4)

    def test_a_project_that_is_gone_is_not_made_again_by_a_save(self):
        os.rename(os.path.join(self.folder, 'app'), os.path.join(self.folder, 'thrown away'))
        self.assertEqual(self.ask('/spec/write', {'at': 0, 'name': 'pages/home.yaml', 'text': 'x'})[0], 409)
        self.assertEqual(self.ask('/spec/query', {'at': 0, 'name': 'queries/one.sql', 'text': 'x'})[0], 409)
        self.assertFalse(os.path.exists(os.path.join(self.folder, 'app')))


class AnotherDesign(Served):
    """The Studio started again on other designs while a page of the first stands open: its number is another's now."""

    def setUp(self):
        super().setUp()
        self.first, self.design = self.design, os.path.join(self.folder, 'other', 'design')
        self.put('app.yaml', 'application:\n  id: other\n')
        self.put('pages/home.yaml', 'page:\n  id: home\n  label: The other\'s\n')

        class Tools:
            run = describe = lambda self, design, *more: {'design': design}
        self.tools = Tools()

    def on(self, *designs):
        self.server = studio.serving('', 0, studio.Headset(), list(designs), self.tools)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def asked(self):
        """What each ask of design 0, read from the first's folder, is answered."""
        mine = {'at': 0, 'of': self.first}
        got = {path: self.ask(path, body) for path, body in (('/spec/write', dict(mine, name='pages/home.yaml', text='mine')), ('/spec/query', dict(mine, name='queries/one.sql', text='mine')),
                                                             ('/flow/run', mine), ('/spec/remove', dict(mine, name='pages/home.yaml')))}
        of = '?at=0&of=' + urllib.parse.quote(self.first)
        return dict(got, **{path: self.ask(path + of + '&name=app.yaml') for path in ('/spec/all', '/spec/kit', '/spec/read', '/spec/queries', '/flow/describe')})

    def test_an_ask_that_names_a_folder_not_open_now_is_refused(self):
        self.on(self.design)
        for path, (code, said) in self.asked().items():
            self.assertEqual(code, 409, path)
            self.assertIn(self.first, said, path)
        self.assertIn('The other\'s', studio.read(os.path.join(self.design, 'pages', 'home.yaml')))
        self.assertEqual(sorted(os.listdir(os.path.join(self.folder, 'other'))), ['design'])

    def test_and_is_answered_for_that_folder_wherever_it_stands_in_the_list(self):
        self.on(self.design, self.first)
        for path, (code, said) in self.asked().items():
            self.assertEqual(code, 200, (path, said))
            self.assertNotIn(os.path.dirname(self.design), json.dumps(said), path)
            self.assertNotIn('id: other', json.dumps(said), path)
        self.assertIn('The other\'s', studio.read(os.path.join(self.design, 'pages', 'home.yaml')))
        self.assertEqual(os.listdir(os.path.join(self.first, 'pages')), [])
        self.assertEqual(studio.read(os.path.join(self.folder, 'app', 'queries', 'one.sql')), 'mine')


class NewProjects(unittest.TestCase):
    def test_two_made_at_once_are_given_a_port_and_a_folder_each(self):
        folder = tempfile.mkdtemp(prefix='projects-')
        self.addCleanup(shutil.rmtree, folder, True)
        self.addCleanup(setattr, studio, 'answers', studio.answers)
        studio.answers = lambda port: False   # (nothing is asked of the ports themselves)

        class Tools:
            def new_project(self, target, pid, name, port, *more):
                time.sleep(0.3)
                os.makedirs(os.path.join(target, 'design'), exist_ok=True)
                with open(os.path.join(target, 'design', 'app.yaml'), 'w', encoding='utf-8') as f:
                    f.write('application:\n  id: %s\n  serve:\n    port: %d\n' % (pid, port))
                return {'ok': True, 'port': port}

            def build(self, design):
                return {'ok': True}
        projects, said = studio.Projects([], folder), []

        def make(name):
            try:
                said.append((name, projects.made(Tools(), {'name': name, 'devices': ['web']})['port']))
            except studio.Refused as e:
                said.append((name, 'is there already' in str(e)))
        threads = [threading.Thread(target=make, args=(name,)) for name in ('One', 'Two', 'Two')]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(sorted(str(p) for _, p in said), ['4000', '4001', 'True'], said)


class Pages(Served):
    def test_a_file_of_the_studio_is_served_and_nothing_beside_it(self):
        self.assertEqual(self.ask('/studio/', headers={})[0], 200)
        for path in ('/studio/../studio.py', '/studio/%2e%2e/studio.py', '/studio/..%2fstudio.py', '/studio//etc/hosts', '/studio/%00', '/app.yaml'):
            self.assertEqual(self.ask(path, headers={})[0], 404, path)


if __name__ == '__main__':
    unittest.main()
