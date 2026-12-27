"""The checker held to pages that are their design and to pages that are not:
small pages of this file's own, served from it, on the web and on a phone.

    python3 -I studio/tests/conform_test.py

A headless Chrome opens them (LORY_CHROME names another; without one the
tests are skipped). The design is of the older form, which the Studio's own
reader reads in the browser: no Crow program is run.
"""
import http.server
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(HERE)
sys.path.insert(0, STUDIO)
sys.path.insert(0, os.path.join(os.path.dirname(STUDIO), 'tests', 'drawn'))
import conform  # noqa: E402
import studio  # noqa: E402

APP = '''application:
  id: app
  name: App
  type: app
  devices:
    - web
    - phone # a small screen
  pages:
    - { id: home, label: Home, route: / }
    - { id: more, label: More, route: /more }
'''
HOME = '''page:
  id: home
  groups:
    - { id: h-open, label: Open a folder }
  elements:
    - { id: h-go, type: button, label: Open, group: h-open }
    - { id: h-path, type: textfield, label: Folder, group: h-open }
    - { id: h-rows, type: table, label: Rows, group: h-open }
    - { id: h-view, type: tabs, label: View, group: h-open }
    - { id: h-dots, type: chart, label: Dots, group: h-open }
'''
MORE = '''page:
  id: more
  groups:
    - { id: m-all, label: All }
  elements:
    - { id: m-word, type: text, label: Word, group: m-all }
'''
RUN = '''page:
  id: run
  elements:
    - { id: r-name, type: text, label: Name }
'''

# the page as its design has it, an element a line
PARTS = {
    'h-go': '<button id="h-go">Open</button>',
    'h-path': '<div id="h-path" class="crow-field"><label>Folder<br><input type="text"></label></div>',
    'h-rows': '<div id="h-rows"><p>Rows</p><table><tbody><tr><td><a href="/runs/a1">a1</a></td></tr></tbody></table></div>',
    'h-view': '<div id="h-view" class="crow-tabs" title="View"><label><input type="radio" name="v">One</label></div>',
    'h-dots': '<div id="h-dots"><p>Dots</p><svg width="40" height="20"></svg></div>',
}
ICON = '<svg class="icon icon-play" width="16" height="16"></svg>'


def framed(body, title='Home'):
    return ('<!doctype html><title>x</title><style>body { margin: 0; font: 14px sans-serif } input { width: 90px }</style><nav><div id="nav-group-app"><a id="nav-home" href="/">Home</a> <a id="nav-more" href="/more">More</a></div></nav>'
            '<main class="mainbody"><h1 class="pagetitle">%s</h1>%s</main>' % (title, body))


def home(**changed):
    """The home page, with the parts named written as said ('' left out)."""
    parts = dict(PARTS, **{k.replace('_', '-'): v for k, v in changed.items()})
    return framed('<section id="h-open"><h3>Open a folder</h3>%s</section>' % ''.join(parts.values()))


@unittest.skipUnless(os.path.exists(studio.CHROME), 'no Chrome at %s (LORY_CHROME names another)' % studio.CHROME)
class Pages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = {}

        class Site(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                status, text = cls.pages.get(self.path, (404, 'nothing here'))
                self.send_response(status)
                self.send_header('Content-Type', 'text/html; charset=utf-8')
                self.end_headers()
                self.wfile.write(text.encode('utf-8'))

            def log_message(self, *a):
                pass
        cls.server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Site)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        self.folder = tempfile.mkdtemp(prefix='conform-test-')
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.design = os.path.join(self.folder, 'design')
        self.put('app.yaml', APP)
        self.put('pages/home.yaml', HOME)
        self.put('pages/more.yaml', MORE)
        self.pages.clear()
        self.pages.update({'/': (200, home()), '/more': (200, framed('<section id="m-all"><h3>All</h3><p id="m-word">Word</p></section>', 'More'))})

    def put(self, name, text):
        path = os.path.join(self.design, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(text)

    def checked(self, *more, at=None):
        """What conform.py says and ends with: (its code, its words, {page: {display: [its faults]}})."""
        out = os.path.join(self.folder, 'report.json')
        if os.path.exists(out):
            os.remove(out)
        r = subprocess.run([sys.executable, '-I', '-B', os.path.join(STUDIO, 'conform.py'), self.design, '--at', at or 'http://127.0.0.1:%d' % self.server.server_address[1], '--settle', '0.1', '--list', '--json', out] + list(more),
                           capture_output=True, text=True, timeout=240)
        try:
            with open(out, encoding='utf-8') as f:
                got = {p['page']: p['faults'] for p in json.load(f)}
        except OSError:
            got = {}
        return r.returncode, r.stdout + r.stderr, got


class WhatPasses(Pages):
    def test_a_page_that_is_its_design_holds(self):
        code, said, got = self.checked()
        self.assertEqual((code, got), (0, {'home': {'web': [], 'mobile': []}, 'more': {'web': [], 'mobile': []}}), said)
        self.assertIn('held 2 pages on Web, Phone', said)

    def test_an_empty_table_and_a_figure_named_as_its_card_hold(self):
        self.put('pages/home.yaml', HOME + '    - { id: h-n, type: stat, label: Open, group: h-open }\n')
        self.pages['/'] = (200, home(h_rows='<div id="h-rows"><p>Rows</p><p>No rows yet</p></div>', h_n='<div id="h-n" class="stat" style="border: 1px solid"><b style="font-size: 20px">12</b></div>'))
        code, said, _ = self.checked('--page', 'home', '--surface', 'web')
        self.assertEqual(code, 0, said)

    def test_a_button_of_each_row_of_a_table_is_not_counted_as_not_shown(self):
        self.put('pages/home.yaml', HOME + '    - { id: h-pin, type: button, label: Pin, group: h-open, look: { stands: in-rows } }\n')
        code, said, _ = self.checked('--page', 'home', '--surface', 'web')
        self.assertEqual(code, 0, said)
        self.assertRegex(said, r'app/home +ok +0 of 6\n')
        # (and in the new form, as describe says it: a script stands in for the crow that runs it)
        parts = [dict(zip(('id', 'type', 'label', 'group'), x + ('h-open',))) for x in (
            ('h-go', 'button', 'Open'), ('h-path', 'textfield', 'Folder'), ('h-rows', 'table', 'Rows'), ('h-view', 'tabs', 'View'), ('h-dots', 'chart', 'Dots'))]
        parts.append({'id': 'h-pin', 'type': 'button', 'label': 'Pin', 'group': 'h-open', 'look': {'stands': 'in-rows'}})
        told = {'app': {'id': 'app', 'name': 'App', 'type': 'app'}, 'pages': [{'id': 'home', 'label': 'Home', 'route': '/', 'groups': [{'id': 'h-open', 'label': 'Open a folder'}], 'elements': parts},
                                                                              {'id': 'more', 'label': 'More', 'route': '/more', 'groups': [], 'elements': []}]}
        for name, text in (('data.yaml', ''), ('describe.co', ''), ('told.json', json.dumps(told)), ('crow', '#!/bin/sh\ncat %s\n' % os.path.join(self.design, 'told.json'))):
            self.put(name, text)
        os.chmod(os.path.join(self.design, 'crow'), 0o755)
        code, said, _ = self.checked('--page', 'home', '--surface', 'web', '--tools', self.design, '--crow', os.path.join(self.design, 'crow'))
        self.assertEqual(code, 0, said)
        self.assertRegex(said, r'app/home +ok +0 of 6\n')


class WhatFails(Pages):
    def test_each_part_that_is_not_its_design_is_a_fault(self):
        for part, text, kind, words in (
                ('h_go', '<button id="h-go">Delete</button>', 'label', 'reads “Delete”'),
                ('h_path', '<div id="h-path"><label>Address<br><input type="text"></label></div>', 'label', 'labels it “Folder”'),
                ('h_view', '<div id="h-view">View One Two</div>', 'kind', 'the design says tabs'),
                ('h_dots', '<div id="h-dots"><p>Dots</p><button>%s</button></div>' % ICON, 'kind', 'the design says chart'),
                ('h_rows', '<div id="h-rows"><p>Rows</p><p>Rows: rows could not be asked</p></div>', 'asked', 'rows could not be asked'),
                ('h_go', PARTS['h-go'] + '<button id="h-go">Close</button>', 'surfaces', 'stands on 2 places')):
            self.pages['/'] = (200, home(**{part: text}))
            code, said, got = self.checked('--page', 'home', '--surface', 'web')
            self.assertEqual(code, 1, text + '\n' + said)
            self.assertEqual([(k, at) for k, at, _ in got['home']['web']], [(kind, part.replace('_', '-'))], said)
            self.assertIn(words, got['home']['web'][0][2])

    def test_a_page_with_nothing_of_its_design_is_a_fault(self):
        self.pages['/'] = (200, framed('<p>Come back later</p>'))
        code, said, got = self.checked('--page', 'home', '--surface', 'web')
        self.assertEqual((code, [f[2] for f in got['home']['web']]), (1, ['nothing of the design is on the page, none of its 5 elements and no card']), said)

    def test_a_page_the_app_does_not_give_is_said_to_be(self):
        # (its whole frame is there: what the app answered is what tells)
        self.pages['/more'] = (404, framed('<section id="m-all"><h3>All</h3><p id="m-word">Word</p></section>', 'More'))
        code, said, got = self.checked('--page', 'more', '--surface', 'web')
        self.assertEqual(code, 1, said)
        self.assertIn('the app answered 404 at ', got['more']['web'][0][2])
        code, said, got = self.checked('--page', 'more', '--surface', 'web', at='http://127.0.0.1:1')
        self.assertEqual(code, 1, said)
        self.assertIn('could not be opened', got['more']['web'][0][2])

    def test_a_page_reached_from_one_that_cannot_be_opened_does_not_end_the_check(self):
        self.put('app.yaml', APP + '    - { id: run, label: Run, route: "/runs/:run", nav: false, from: h-rows }\n')
        self.put('pages/run.yaml', RUN)
        self.pages['/runs/a1'] = (200, framed('<p id="r-name">Name</p>', 'a1'))
        code, said, got = self.checked('--page', 'run', '--page', 'more', '--surface', 'web')
        self.assertEqual((code, got), (0, {'run': {'web': []}, 'more': {'web': []}}), said)
        self.pages['/'] = (500, 'no')
        code, said, got = self.checked('--page', 'run', '--page', 'more', '--surface', 'web')
        self.assertEqual((code, got['more']), (1, {'web': []}), said)
        self.assertIn('the page with `h-rows` could not be opened: the app answered 500', got['run']['web'][0][2])


class WhatIsAsked(Pages):
    def test_a_page_or_a_display_there_is_none_of_is_refused(self):
        for more, words in ((['--page', 'hme'], 'the design has no page hme (it has home, more)'), (['--surface', 'phone'], 'the displays are web, mobile, vr, ar'), (['--surface', ''], 'the displays are'),
                            (['--surface', 'web,vrr'], 'the displays are')):
            code, said, _ = self.checked(*more)
            self.assertEqual(code, 1, said)
            self.assertIn(words, said)

    def test_a_check_that_held_nothing_does_not_say_the_app_is_its_design(self):
        code, said, got = self.checked('--surface', 'vr')
        self.assertEqual((code, got), (1, {'home': {}, 'more': {}}), said)
        self.assertIn('held no page', said)
        self.assertNotIn('the app is its design', said)

    def test_a_hidden_file_beside_the_design_is_none_of_it(self):
        os.symlink('nobody@nowhere:1', os.path.join(self.design, 'pages', '.#home.yaml'))
        self.assertFalse(conform.new_form(self.design))
        code, said, _ = self.checked('--page', 'more', '--surface', 'web')
        self.assertEqual(code, 0, said)


if __name__ == '__main__':
    unittest.main()
