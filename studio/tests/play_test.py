"""The player on a small page of this file's own: what it plays through, and
what it says did not hold. A script stands in for `crow` (it says the design
and puts samples back); the page and the browser are real.

    python3 -I studio/tests/play_test.py

A headless Chrome opens the page (LORY_CHROME names another; without one,
only the headset's side is tried, with a stand-in for it).
"""
import contextlib
import http.server
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(HERE)
sys.path.insert(0, STUDIO)
sys.path.insert(0, os.path.join(os.path.dirname(STUDIO), 'tests', 'drawn'))
import play  # noqa: E402
import studio  # noqa: E402

# the page: each part tells the app what is done to it over a socket, as Crow's pages do
PAGE = '''<!doctype html><title>x</title>
<style>body { margin: 0; font: 14px sans-serif } main > * { margin: 4px } #h-blank { width: 40px; height: 20px; border: 1px solid }</style>
<script>
  const socket = new WebSocket('ws://' + location.host + '/socket');
  const tell = (event, value) => { try { socket.send(JSON.stringify({event, value})); } catch (e) {} };
  const by = (id) => document.getElementById(id);
  const say = (id, words) => { let e = by(id); if (!e) { e = document.createElement('p'); e.id = id; document.querySelector('main').append(e); } e.textContent = words; return e; };
  const start = () => { by('h-name').querySelector('input').value = ''; by('h-kind').querySelector('select').value = 'light'; by('h-count').querySelector('input').value = '1'; };
  const rows = () => { by('h-rows').querySelector('tbody').innerHTML = '<tr data-crow-click="pick" onclick="tell(&quot;pick&quot;, 1)"><td>Rope</td></tr>'; };
</script>
<main class="mainbody"><h1 class="pagetitle">Home</h1>
  <div id="h-name"><label>Name<br><input type="text" oninput="tell('name', this.value)"></label></div>
  <div id="h-kind"><label>Kind<br><select onchange="tell('kind', this.value)"><option>light</option><option>heavy</option></select></label></div>
  <div id="h-count"><label>Count<br><input type="number" value="1" oninput="tell('count', this.value)"></label></div>
  <div id="h-view"><label><input type="radio" name="v" value="list" checked onchange="tell('view', 'list')">list</label> <label><input type="radio" name="v" value="grid" onchange="tell('view', 'grid')">grid</label></div>
  <input id="h-tick" type="checkbox" onchange="tell('tick', this.checked)">
  <button id="h-empty" onclick="tell('empty', null); start()">Empty</button>
  <button id="h-keep" onclick="tell('keep', null)">Keep</button>
  <button id="h-load" onclick="tell('load', null); setTimeout(rows, 1500)">Load</button>
  <button id="h-ask" onclick="tell('ask', null); say('h-list', 'Rows: rows could not be asked')">Ask</button>
  <button id="h-mute" onclick="tell('mute', null); say('h-note', 'Saved').hidden = true; say('h-late', '')">Mute</button>
  <button id="h-tell" onclick="tell('tell', null); by('h-told').hidden = false">Tell</button>
  <div id="h-rows"><p>Things</p><table><tbody></tbody></table></div>
  <p id="h-list">Rows: 3</p>
  <p id="h-told" hidden>Told</p>
  <div id="h-blank"></div>
</main>'''

ELEMENTS = {'h-name': 'textfield', 'h-kind': 'select', 'h-count': 'number', 'h-view': 'radio', 'h-tick': 'checkbox', 'h-empty': 'button', 'h-keep': 'button', 'h-load': 'button',
            'h-ask': 'button', 'h-mute': 'button', 'h-tell': 'button', 'h-rows': 'table', 'h-list': 'list', 'h-told': 'text', 'h-blank': 'text', 'h-note': 'text', 'h-late': 'text', 'h-table': 'table'}
INPUTS = {'h-name': 'Two words', 'h-kind': 'heavy', 'h-count': '1', 'h-view': 'list', 'h-tick': 'true', 'h-rows': 1, 'h-table': 'first'}


def flow(fid, *steps, **more):
    return dict({'id': fid, 'page': 'home', 'steps': [{'verb': s.split(' ')[0], 'id': s.split(' ')[1]} for s in steps], 'does': [], 'on': []}, **more)


def model(flows, devices=(), **more):
    return dict({'app': {'devices': list(devices)}, 'faults': [], 'journeys': [], 'inputs': INPUTS, 'flows': flows,
                 'pages': [{'id': 'home', 'label': 'Home', 'route': '/', 'elements': [{'id': i, 'label': i[2:].capitalize(), 'type': t} for i, t in ELEMENTS.items()]}]}, **more)


@unittest.skipUnless(os.path.exists(studio.CHROME), 'no Chrome at %s (LORY_CHROME names another)' % studio.CHROME)
class Runs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        class Site(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200 if self.path == '/' else 404)
                self.send_header('Content-Type', 'text/html; charset=utf-8')
                self.end_headers()
                self.wfile.write((PAGE if self.path == '/' else 'nothing here').encode('utf-8'))

            def log_message(self, *a):
                pass
        cls.server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Site)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.at = 'http://127.0.0.1:%d' % cls.server.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        self.folder = tempfile.mkdtemp(prefix='play-test-')
        self.addCleanup(shutil.rmtree, self.folder, True)
        os.makedirs(os.path.join(self.folder, 'app', 'design'))

    def played(self, said, *more):
        """What play.py says of a design and ends with: (its code, its words, {flow: 'ok' or its failure}, what crow was asked)."""
        put = {k: os.path.join(self.folder, k) for k in ('model.json', 'crow', 'asked', 'out.json')}
        for name in ('asked', 'out.json'):
            if os.path.exists(put[name]):
                os.remove(put[name])
        with open(put['model.json'], 'w', encoding='utf-8') as f:
            json.dump(said, f)
        with open(put['crow'], 'w', encoding='utf-8') as f:
            f.write('#!/bin/sh\nshift 2\necho "$1" "$4" >> %s\nif [ "$1" = describe.co ]; then cat %s; else echo put back; fi\n' % (put['asked'], put['model.json']))
        os.chmod(put['crow'], 0o755)
        r = subprocess.run([sys.executable, '-I', '-B', os.path.join(STUDIO, 'play.py'), os.path.join(self.folder, 'app', 'design'), '--at', self.at, '--tools', self.folder, '--kit', self.folder,
                            '--crow', put['crow'], '--wait', '2', '--settle', '0.1', '--json', put['out.json']] + list(more), capture_output=True, text=True, timeout=400)
        got = {}
        if os.path.exists(put['out.json']):
            with open(put['out.json'], encoding='utf-8') as f:
                got = {x['flow']: 'ok' if x['ok'] else x['failure'] for x in json.load(f)['results']}
        with open(put['asked'], encoding='utf-8') as f:
            asked = f.read().split('\n')
        return r.returncode, r.stdout + r.stderr, got, asked


class OnAPage(Runs):
    def test_what_a_reader_can_do_is_played_through(self):
        empties = [{'press': 'h-empty', 'kind': 'custom', 'clears': ['h-name', 'h-kind', 'h-count']}]
        code, said, got, _ = self.played(model([
            flow('words-emptied', 'enter h-name', 'press h-empty', does=empties),
            flow('a-choice-emptied', 'enter h-kind', 'press h-empty', does=empties),
            flow('emptied-to-what-was-put-in', 'enter h-count', 'press h-empty', does=empties),
            flow('chosen-already', 'enter h-view', 'stays h-list'),
            flow('a-tick-of-its-own', 'enter h-tick'),
            flow('rows-that-come-late', 'press h-load', 'pick h-rows'),
            flow('words-that-come-up', 'press h-tell', 'changes h-told')]), '--surface', 'web,mobile')
        self.assertEqual({k: v for k, v in got.items() if v != 'ok'}, {}, said)
        self.assertEqual((code, len(got)), (0, 7), said)

    def test_what_did_not_happen_is_not_said_to_hold(self):
        want = {'still-there': 'still holds “Two words”', 'a-failed-question-seen': 'its question failed', 'a-failed-question-changes': 'its question failed',
                'hidden-words': 'takes no room', 'no-words': 'shows no words', 'nothing-stays': 'shows no words', 'no-steps': 'has no steps', 'a-place-in-words': 'step 1 (Pick Table [h-table])'}
        code, said, got, _ = self.played(model([
            flow('still-there', 'enter h-name', 'press h-keep', does=[{'press': 'h-keep', 'kind': 'custom', 'clears': ['h-name']}]),
            flow('a-failed-question-seen', 'press h-ask', 'shows h-list'),
            flow('a-failed-question-changes', 'press h-ask', 'changes h-list'),
            flow('hidden-words', 'press h-mute', 'changes h-note'),
            flow('no-words', 'press h-mute', 'changes h-late'),
            flow('nothing-stays', 'press h-keep', 'stays h-blank'),
            flow('no-steps'),
            flow('a-place-in-words', 'pick h-table')]), '--surface', 'web')
        self.assertEqual((code, set(got)), (1, set(want)), said)
        for name, words in want.items():
            self.assertIn(words, got[name], name + '\n' + said)


class WhatIsLeft(Runs):
    def test_the_samples_are_put_back_after_a_step_that_could_not_be_done(self):
        code, said, got, asked = self.played(model([flow('writes', 'pick h-table', does=[{'press': 'h-keep', 'kind': 'write', 'table': 'things'}])]), '--surface', 'web')
        self.assertEqual((code, list(got)), (1, ['writes']), said)
        self.assertEqual(asked, ['describe.co ', 'seed.co things', 'seed.co things', ''], said)


class WhatIsAsked(Runs):
    def test_a_run_that_played_nothing_does_not_say_every_step_held(self):
        one = flow('one', 'shows h-list')
        for said, more in ((model([one], devices=['web']), ['--surface', 'vr']), (model([dict(one, on=['vr', 'ar'])]), ['--surface', 'web']), (model([]), []),
                           (model([dict(one, writes=['things'])]), ['--surface', 'web'])):
            code, words, got, _ = self.played(said, *more)
            self.assertEqual(code, 1, words)
            self.assertIn('played nothing', words)
            self.assertNotIn('every step held', words)

    def test_a_display_there_is_none_of_is_refused(self):
        for word in ('phone', 'web,vrr', ''):
            r = subprocess.run([sys.executable, '-I', '-B', os.path.join(STUDIO, 'play.py'), self.folder, '--at', self.at, '--tools', self.folder, '--kit', self.folder, '--crow', '/usr/bin/false', '--surface', word],
                               capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn('the displays are web, mobile, vr, ar', r.stderr)

    def test_a_flow_of_one_headset_display_is_not_said_to_differ_from_the_other(self):
        said, out = model([flow('one', 'shows h-list', on=['vr']), flow('both', 'shows h-list')]), io.StringIO()
        with mock.patch.object(play, 'Player'), mock.patch.object(play, 'describe', return_value=said), mock.patch.object(sys, 'argv', ['play.py', self.folder, '--at', 'http://127.0.0.1:1', '--tools', '.', '--kit', '.', '--crow', 'crow', '--surface', 'vr,ar']), \
                mock.patch.object(play, 'play', side_effect=lambda pl, m, turn, s, *a: {'flow': turn['id'], 'kind': 'flow', 'surface': s, 'steps': [], 'ok': True, 'failure': '', 's': 0.0}), contextlib.redirect_stdout(out):
            self.assertEqual(play.main(), 0, out.getvalue())
        self.assertNotIn('differ', out.getvalue())
        self.assertIn('played 2 flows and 0 journeys on VR, AR', out.getvalue())


class Headset(play.Player):
    """A drawn page of one control, stood in for: what a press or a key of it sends."""

    def __init__(self, tag, value, **more):
        self.at, self.tag, self.told, self.more, self.said, self.open = value, tag, value, more, [], False

    def js(self, code, timeout=60):
        return True

    def drawn_own(self, eid, label, kinds):
        return {'toggle': 't:1', 'radio': 'c:1', 'slider': 'r:1', 'select': 's:1'}[self.tag], 'by its target'

    def drawn_audit(self):
        items = list(enumerate(self.more.get('items', [])))
        targets = [{'id': 'c:1:%d' % i, 'name': x} for i, x in items]
        if self.tag == 'select':
            # (a button that reads as a choice does, the select, and what its open list shows)
            targets = [{'id': 'p:9', 'name': 'grid'}, {'id': 's:1', 'name': 'It'}]
            targets += [{'id': 'choices:s:1:%d' % i, 'name': x} for i, x in items if self.open and abs(i - self.more['items'].index(self.at)) < 5]
        return {'nodes': [{'key': 1, 'up': -1, 'id': 'h-it', 'node': 'control', 'tag': self.tag, 'words': 'It %s' % self.at if self.tag == 'select' else 'It', 'lo': str(self.more.get('lo', ''))}],
                'targets': targets}

    def drawn_told(self, eid):
        return str(self.told)

    def sent(self):
        return json.dumps(self.said)

    def sent_count(self):
        return len(self.said)

    def tell(self, value):
        if value != self.at:
            self.at = value
            self.said.append({'event': '__field:it', 'value': str(value).lower()})

    def drawn_hit(self, name):
        if self.tag == 'toggle':
            self.tell(not self.at)
        if self.tag == 'radio':
            self.tell(self.more['items'][int(name.split(':')[2])])
        if self.tag == 'select':
            self.open = name == 's:1'
            if name.startswith('choices:'):
                self.tell(self.more['items'][int(name.split(':')[3])])

    def drawn_key(self, key):
        if self.tag == 'select':
            if key == 'Escape':
                self.open = False
            else:
                items = self.more['items']
                self.tell(items[max(0, min(len(items) - 1, items.index(self.at) + (1 if key == 'ArrowDown' else -1)))])
            return
        lo, hi, step = (self.more[k] for k in ('lo', 'hi', 'step'))
        self.tell(lo if key == 'Home' else min(hi, self.at + step))


class InTheHeadset(unittest.TestCase):
    def test_a_slider_is_left_at_the_value_whatever_its_steps(self):
        for step, lo, value in ((5, 0, 50), (1, 0, 50), (0.5, 0, 3.5), (15, 30, 75), (5, 0, 0), (10, -10, 10)):
            pl = Headset('slider', 20, lo=lo, hi=100, step=step)
            pl.drawn_enter('h-it', 'It', value)
            self.assertEqual(pl.at, value, step)
            self.assertTrue(play.left_at(pl.said, value))
        # (one it only passes on its way is not what it was left at)
        self.assertFalse(play.left_at([{'event': 'a', 'value': '50'}, {'event': 'a', 'value': '55'}, {'event': 'b', 'value': None}], '50'))

    def test_a_tick_or_a_choice_that_stood_so_already_stays_so(self):
        for was in (True, False):
            pl = Headset('toggle', was)
            pl.drawn_enter('h-it', 'It', 'true')
            self.assertEqual((pl.at, play.left_at(pl.said, 'true')), (True, True))
        pl = Headset('radio', 'list', items=['list', 'grid'])
        with mock.patch.object(play.time, 'time', side_effect=range(0, 1000)):
            self.assertTrue(pl.drawn_enter('h-it', 'It', 'list').get('nothing_to_send'))
            self.assertFalse(pl.drawn_enter('h-it', 'It', 'grid').get('nothing_to_send'))
            # (nothing sent for a choice that is not on is a press that was not heard)
            deaf = Headset('radio', 'list', items=['list', 'grid'])
            deaf.tell = lambda value: None
            self.assertFalse(deaf.drawn_enter('h-it', 'It', 'grid').get('nothing_to_send'))

    def test_a_drop_downs_choice_is_pressed_in_its_own_list(self):
        with mock.patch.object(play.time, 'time', side_effect=range(0, 10000)):
            pl = Headset('select', 'list', items=['list', 'grid'])
            did = pl.drawn_enter('h-it', 'It', 'grid')
            self.assertEqual((pl.at, pl.open, did.get('nothing_to_send')), ('grid', False, None), did)
            self.assertIn('choices:s:1:1', did['how'])
            # (one that is on is pressed too, and says nothing)
            pl = Headset('select', 'grid', items=['list', 'grid'])
            self.assertTrue(pl.drawn_enter('h-it', 'It', 'grid').get('nothing_to_send'))
            deaf = Headset('select', 'list', items=['list', 'grid'])
            deaf.tell = lambda value: None
            self.assertFalse(deaf.drawn_enter('h-it', 'It', 'grid').get('nothing_to_send'))
            # (sixty choices, of which its list shows a few: the last and the first are reached all the same)
            for was, value in ((30, 'x59'), (30, 'x0'), (0, 'x40'), (3, 'x3')):
                pl = Headset('select', 'x%d' % was, items=['x%d' % i for i in range(60)])
                did = pl.drawn_enter('h-it', 'It', value)
                self.assertEqual((pl.at, pl.open), (value, False), did)
            pl = Headset('select', 'x3', items=['x%d' % i for i in range(9)])
            self.assertRaises(play.Played, pl.drawn_enter, 'h-it', 'It', 'x77')
            self.assertFalse(pl.open)

    def test_a_row_is_found_by_a_cell_drawn_cut(self):
        # (a narrow column draws a long name's first letters, of two rows the same ones)
        names = ['model-of-june', 'model-of-july', 'other']
        pl = Headset('table', '')
        texts = [[0, 20 * i, 50, 10, 0, 0, 0, 0, n if n == 'other' else 'model-of-…'] for i, n in enumerate(names)]
        pl.drawn_audit = lambda: {'targets': [{'id': 'w:1', 'x': 0, 'y': 0, 'w': 100, 'h': 100}], 'texts': texts}
        for place in (1, 2, 3):
            drawn, want, box = pl._row_drawn('h-it', 'w:1', [], [[n] for n in names], place)
            self.assertEqual((drawn and drawn[1], want), (20 * (place - 1), names[place - 1]))
        # (one wider than the panel is pressed where it is in sight)
        texts[2][0], texts[2][2] = 40, 5000
        self.assertEqual(pl._row_drawn('h-it', 'w:1', [], [[n] for n in names], 3)[0][:3], [40, 40, 60])
        # (words that begin another way are another row's)
        texts[2][8] = 'oth-…'
        self.assertIsNone(pl._row_drawn('h-it', 'w:1', [], [[n] for n in names], 3)[0])


if __name__ == '__main__':
    unittest.main()
