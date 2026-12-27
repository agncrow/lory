"""The Design page's work, with the programs it runs stood in for by small
scripts of this file's own: a `crow` that is slow, that starts others, or that
prints what it was given, a player and a checker that never end, an app that
answers in its own way.

    python3 -I studio/tests/tools_test.py

No Crow program is run and no browser opened.
"""
import http.server
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import unittest.mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), 'tests', 'drawn'))
import flowtools  # noqa: E402
import studio  # noqa: E402

APP = 'application:\n  id: app\n  serve:\n    port: %d\n'


class Scripts(unittest.TestCase):
    """A folder with an app, a tools folder, and scripts that say in `pids` which of them started."""

    def setUp(self):
        self.folder = os.path.realpath(tempfile.mkdtemp(prefix='tools-test-'))
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.pids = os.path.join(self.folder, 'pids')
        self.addCleanup(self.end_all)
        self.app = os.path.join(self.folder, 'app')
        self.design = os.path.join(self.app, 'design')
        self.put('app/design/app.yaml', APP % 1)
        for name in ('describe', 'generate', 'seed', 'try', 'call', 'runs', 'new'):
            self.put('tools/%s.co' % name, '')

    def put(self, name, text):
        path = os.path.join(self.folder, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(text)
        return path

    def script(self, name, text):
        """An executable of sh, which first writes its pid down; `pid COMMAND &` in it writes down another's."""
        path = self.put(name, '#!/bin/sh\necho $$ >> "%s"\n%s\n' % (self.pids, text))
        os.chmod(path, 0o755)
        return path

    def tools(self, crow, **more):
        tools = flowtools.Tools(self.script('crow', crow), os.path.join(self.folder, 'tools'), **more)
        self.addCleanup(tools.stop_all)
        return tools

    def started(self):
        try:
            return [int(x) for x in studio.read(self.pids).split()]
        except OSError:
            return []

    def running(self):
        """Which of the scripts are still there, by pid: this folder is in the command of each."""
        out = []
        for pid in self.started():
            said = subprocess.run(['ps', '-o', 'stat=,command=', '-p', str(pid)], capture_output=True, text=True).stdout
            if self.folder in said and not said.startswith('Z'):
                out.append(pid)
        return out

    def end_all(self):
        for pid in self.running():
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass

    def till(self, so, most=30):
        end = time.time() + most
        while not so():
            if time.time() > end:
                raise AssertionError('it never came')
            time.sleep(0.02)

    def gone(self):
        """Every script ended, a moment given to those just told to."""
        end = time.time() + 5
        while self.running() and time.time() < end:
            time.sleep(0.05)
        return self.running()


# a script that lasts, started by another: its pid is written down as the others' are
LONG = 'sh -c \'echo $$ >> "%s"; while :; do sleep 0.2; done\' "$0" &\n'


class WhatIsStarted(Scripts):
    def long(self):
        return LONG % self.pids

    def test_a_program_out_of_time_is_ended_with_what_it_started(self):
        tools = self.tools(self.long() + 'wait')
        with self.assertRaisesRegex(flowtools.Refused, 'took more than 1 s'):
            tools._crow(['run', 'x.co'], self.app, most=1)
        self.assertEqual(len(self.started()), 2)
        self.assertEqual(self.gone(), [])

    def player(self, text):
        """A play.py and a conform.py of `text` (Python), beside which sweep.py is found."""
        self.put('studio/play.py', text)
        self.put('studio/conform.py', text)
        self.put('tests/drawn/sweep.py', '')
        self.put('packages/kit/x', '')
        self.addCleanup(setattr, flowtools, 'HERE', flowtools.HERE)
        flowtools.HERE = os.path.join(self.folder, 'studio')

    # a player that starts one of its own, says a flow held, and never ends unless it is asked to:
    # then it writes that it was
    PLAYER = '''import os, signal, subprocess, sys, time
PIDS, ASKED = %r, %r
def pid(n):
    with open(PIDS, 'a') as f: f.write('%%d\\n' %% n)
def end(*_):
    open(ASKED, 'w').close(); child.terminate(); sys.exit(1)
pid(os.getpid())
child = subprocess.Popen([sys.executable, '-I', '-c', 'import time; time.sleep(60)', %r]); pid(child.pid)
signal.signal(signal.SIGTERM, end)
print('ok   one on Web: 2 steps (1.0 s)', flush=True)
while True: time.sleep(0.1)
'''

    def endless(self):
        self.asked = os.path.join(self.folder, 'asked')
        self.player(self.PLAYER % (self.pids, self.asked, self.folder))
        tools = self.tools('exit 0', drawn=os.path.join(self.folder, 'packages', 'drawn', 'web'))
        tools.state = lambda design: {'running': True, 'port': 1}
        return tools

    def test_a_play_and_a_check_out_of_time_are_asked_to_end_and_leave_nothing(self):
        tools = self.endless()
        for what, words in ((lambda: tools.play(self.design, [], ['web'], most=2), 'the play took more than 2 s'),
                            (lambda: tools.conform(self.design, 'home', [self.design], ['web'], most=2), 'the check took more than 2 s')):
            n = len(self.started())
            with self.assertRaisesRegex(flowtools.Refused, words):
                what()
            self.assertEqual(len(self.started()), n + 2)
            self.assertEqual(self.gone(), [], words)
            self.assertTrue(os.path.exists(self.asked), 'it was not given the time to end by itself')
            os.remove(self.asked)
        self.assertEqual(tools.busy, '')

    def test_the_studio_ended_in_the_middle_of_a_play_ends_it(self):
        self.endless()
        code = '''import sys, threading; sys.path.insert(0, %r); import studio, flowtools
flowtools.HERE = %r
tools = flowtools.Tools(%r, %r, %r); tools.state = lambda design: {'running': True, 'port': 1}
import atexit; atexit.register(tools.stop_all); studio.ended_with(0)
threading.Thread(target=lambda: tools.play(%r, [], ['web']), daemon=True).start()
while True: threading.Event().wait(1)
''' % (studio.HERE, flowtools.HERE, os.path.join(self.folder, 'crow'), os.path.join(self.folder, 'tools'), os.path.join(self.folder, 'packages', 'drawn', 'web'), self.design)
        p = subprocess.Popen([sys.executable, '-I', '-B', '-c', code])
        try:
            self.till(lambda: len(self.started()) >= 2)
            time.sleep(0.5)
            p.send_signal(signal.SIGTERM)
            try:
                p.wait(20)
            except subprocess.TimeoutExpired:
                self.fail('the Studio waits for the play to end')
            self.assertEqual(self.gone(), [])
        finally:
            p.kill()
            p.wait()

    def test_a_program_that_prints_what_is_no_text_is_read_all_the_same(self):
        tools = self.tools('printf \'fault: a \\377 b\\n\'; exit 1')
        self.assertEqual(tools.build(self.design)['faults'], ['a \ufffd b'])
        with open(os.path.join(self.app, '.preview.log'), 'wb') as f:
            f.write(b'stopped \xff here')
        self.assertEqual(flowtools.read_all(os.path.join(self.app, '.preview.log')), 'stopped \ufffd here')


class Asked(Scripts):
    # `crow run -i try.co DESIGN FLOW QUESTION DATA [x=1 …]` prints a program that is its own words; one of
    # .try/ is run by printing them, a while after it was started
    ECHO = '''case "$3" in
seed.co) exit 0;;
try.co|call.co) shift 6; printf '{"count": 0, "given": "%s"}\\n' "$*";;
*) sleep 0.4; cat "$3" || exit 1;;
esac'''

    def at_once(self, *asked):
        said = [None] * len(asked)

        def go(i):
            try:
                said[i] = asked[i]()
            except Exception as e:
                said[i] = e
        threads = [threading.Thread(target=go, args=(i,)) for i in range(len(asked))]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        return said

    def test_two_that_ask_for_a_design_at_once_start_the_reader_once(self):
        tools = self.tools('sleep 0.4; cat "$4/app.yaml" > /dev/null && echo \'{"faults": [], "app": {"id": "app"}}\'')
        said = self.at_once(*[lambda: tools.describe(self.design)] * 3)
        self.assertEqual([s if isinstance(s, Exception) else s['app'] for s in said], [{'id': 'app'}] * 3)
        self.assertEqual(len(self.started()), 1)
        # (and again once a file it reads has changed, or where it gave no answer)
        self.put('app/design/app.yaml', APP % 22)
        self.at_once(*[lambda: tools.describe(self.design)] * 2)
        self.assertEqual(len(self.started()), 2)

    def test_questions_asked_at_once_are_answered_each_for_its_own_inputs(self):
        tools = self.tools(self.ECHO)
        said = self.at_once(*[lambda n=n: tools.try_question(self.design, 'f', 'q', {'x': n}) for n in range(4)] + [lambda: tools.call(self.design, 'f', 'q', {'x': 9})])
        self.assertEqual([s.get('given', s) for s in said], ['data x=0', 'data x=1', 'data x=2', 'data x=3', 'data x=9'])
        self.assertFalse(os.path.exists(os.path.join(self.app, '.try')))

    def test_no_rows_where_the_samples_could_not_be_written_are_not_said_to_be_the_answer(self):
        tools = self.tools(self.ECHO.replace('seed.co) exit 0;;', 'seed.co) echo "refused: samples/things.yaml is not there" >&2; exit 1;;'))
        # (a definition with no tables has no samples: none is its answer)
        self.assertEqual(tools.try_question(self.design, 'f', 'q', {})['count'], 0)
        self.put('app/design/data.yaml', 'tables: []\n')
        for ask in (tools.try_question, tools.call):
            self.assertIn('samples/things.yaml is not there', ask(self.design, 'f', 'q', {}).get('refused', ''))
        # (rows there are, the app's own, are the answer all the same)
        tools = self.tools(self.ECHO.replace('seed.co) exit 0;;', 'seed.co) exit 1;;').replace('"count": 0', '"count": 2, "columns": {"n": [1, 2]}'))
        self.assertEqual(tools.try_question(self.design, 'f', 'q', {})['count'], 2)

    def test_a_question_is_asked_of_the_folder_the_app_keeps_its_data_in(self):
        tools = self.tools(self.ECHO)
        for said, folder in (('data: rows', 'rows'), ('data: "rows" # its tables', 'rows'), ('data: ../other', 'data'), ('data: /', 'data'), ('about: x', 'data')):
            self.put('app/design/app.yaml', APP % 1 + '  %s\n' % said)
            self.assertEqual(tools.try_question(self.design, 'f', 'q', {})['given'], folder, said)

    def test_a_pages_tests_are_told_of_no_workspace_but_their_own(self):
        self.put('app/generated/one.co', 'test a_page_holds[]\n')
        tools = self.tools('[ -z "$MYNA_WORKSPACE" ] && [ "$MYNA_DATA" != /a/real/one ] && echo "1 block passes" || { echo "test a_page_holds — it was told of $MYNA_WORKSPACE $MYNA_DATA"; echo "1 failing"; exit 1; }')
        tools.describe = lambda design, among=None: {'pages': [{'id': 'one', 'module': 'one'}], 'app': {}}
        with unittest.mock.patch.dict(os.environ, MYNA_WORKSPACE='/a/real/one', MYNA_DATA='/a/real/one'):
            said = tools.steps(self.design, 'one')
        self.assertEqual([(t['name'], t['ok'], t['says']) for t in said['tests']], [('a_page_holds', True, '')])

    def test_the_tests_of_two_pages_at_once_keep_their_data_apart(self):
        self.put('app/generated/one.co', 'test a_page_holds[]\n')
        # (each test run writes a file in the folder it was given, and wants it still there a while after)
        tools = self.tools('mkdir -p "$MYNA_DATA" && echo "$$" > "$MYNA_DATA/mine" && sleep 0.5 && [ "$(cat "$MYNA_DATA/mine")" = "$$" ] && echo "1 block passes" || { echo "test a_page_holds — its data was gone"; echo "1 failing"; exit 1; }')
        tools.describe = lambda design, among=None: {'pages': [{'id': 'one', 'module': 'one'}], 'app': {}}
        said = self.at_once(*[lambda: tools.steps(self.design, 'one') for _ in range(3)])
        self.assertEqual([[(t['name'], t['ok'], t['says']) for t in s['tests']] for s in said], [[('a_page_holds', True, '')]] * 3)
        self.assertFalse(os.path.exists(os.path.join(self.app, '.steps')))


class AppYaml(Scripts):
    # (the forms the design package's own reader takes, packages/design/yaml.co)
    FORMS = ('''# app: a note
application:
  id: my-app
  type: shell
  host:
    application: myna
  devices: [web, vr]
  serve:
    data-env: APP_DATA
    port: 4123
  data: rows
''', '''application: # the app
    id: "my-app"

    type: 'shell' # as Myna's
    devices:
        - web # the first

        # - ar
        - 'vr'
    host: { route: "/a, b", application: myna }
# port: 7
    data:   rows   # its tables
    serve: { data-env: APP_DATA, port: 4123 }''', '''application:
 serve:
  # port: 7
  port: "4123"
 id: my-app
 type: shell
 data: 'rows'
 host:
     application: "myna"
 navigation: { type: other, id: x, port: 9, data: y }
 devices:
   - web
   - vr
other:
 id: x
 devices: [ar]''')

    def test_what_app_yaml_says_is_read_in_every_form_it_may_be_written_in(self):
        import conform
        for form in self.FORMS:
            self.put('app/design/app.yaml', form)
            self.assertEqual((studio.port_of(self.design), studio.shell_design(self.design), len(studio.hosts_of(self.design, [self.design])), flowtools.data_folder(self.design), conform.devices_in(self.design)),
                             (4123, True, 1, 'rows', ('my-app', ['web', 'vr'])), form)

    def test_what_it_does_not_say_is_not_made_up(self):
        import conform
        for form in ('', 'application:\n', 'application:\n  id:\n  serve:\n  devices:\n', 'application:\n  navigation:\n    port: 4123\n    type: shell\n    data: rows\nserve:\n  port: 1\n', 'application: words\n', 'application:\n  serve: words\n  devices: []'):
            self.put('app/design/app.yaml', form)
            self.assertEqual((studio.port_of(self.design), studio.shell_design(self.design), studio.hosts_of(self.design, [self.design]), flowtools.data_folder(self.design), conform.devices_in(self.design)),
                             (0, False, [], 'data', ('', ['web', 'mobile', 'vr', 'ar'])), form)

    def test_only_a_folder_of_the_app_is_emptied_of_what_a_notebook_keeps(self):
        import argparse
        import play
        for said, there in (('rows', 'app/rows'), ('../other', 'app/data'), (self.folder + '/other', 'app/data')):
            for at in ('app/rows', 'app/data', 'other'):
                self.put(at + '/kept/x', '')
            self.put('app/design/app.yaml', APP % 1 + '  data: %s\n' % said)
            play.emptied(argparse.Namespace(design=self.design, app=self.app), ['kept'])
            self.assertEqual([at for at in ('app/rows', 'app/data', 'other') if not os.path.exists(os.path.join(self.folder, at, 'kept'))], [there], said)


class APreview(Scripts):
    def test_an_app_that_answers_its_first_page_with_a_refusal_is_running(self):
        class App(http.server.BaseHTTPRequestHandler):
            status = 200

            def do_GET(self):
                self.send_response(self.status)
                self.end_headers()

            def log_message(self, *a):
                pass
        s = http.server.HTTPServer(('127.0.0.1', 0), App)
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        tools = self.tools('exit 0')
        for status, up in ((200, True), (401, True), (403, True), (404, True), (500, False), (503, False)):
            App.status = status
            self.assertEqual(tools._answers(s.server_address[1]), up, status)


class ACheck(Scripts):
    def beside(self, name, text):
        """The Studio's folder with a program of this text in the place of its own."""
        self.put('studio/' + name, 'import json, sys\nreport = sys.argv[sys.argv.index("--json") + 1]\n' + text)
        self.addCleanup(setattr, flowtools, 'HERE', flowtools.HERE)
        flowtools.HERE = os.path.join(self.folder, 'studio')
        tools = self.tools('exit 0', drawn=os.path.join(self.folder, 'lory', 'packages', 'drawn', 'web'))
        tools.state = lambda design: {'running': True, 'port': 1}
        return tools

    def test_a_check_that_checked_nothing_does_not_say_the_page_holds(self):
        # (what the page is answered with no fault in it, it shows as "Held to its design")
        for text, words in (('print("app is made for web, not for vr")\njson.dump([{"page": "home", "faults": {}}], open(report, "w"))', 'on no display: app is made for web, not for vr'),
                            ('sys.exit("the design cannot be read")', 'the design cannot be read'),
                            ('json.dump([], open(report, "w"))', 'nothing')):
            tools = self.beside('conform.py', text)
            with self.assertRaisesRegex(flowtools.Refused, words):
                tools.conform(self.design, 'home', [self.design], ['vr'])

    def test_a_play_holds_where_a_flow_is_not_on_every_display(self):
        self.put('lory/tests/drawn/sweep.py', '')
        self.put('lory/packages/kit/kit.yaml', '')
        rows = [{'flow': 'a', 'surface': 'web', 'ok': True}, {'flow': 'a', 'surface': 'vr', 'ok': False, 'off': True}, {'flow': 'b', 'surface': 'web', 'ok': False, 'not_played': True}]
        for left, held in ((0, True), (1, False)):
            tools = self.beside('play.py', 'json.dump({"results": %r}, open(report, "w"))\nsys.exit(%d)' % (rows, left))
            self.assertEqual(tools.play(self.design, [], [])['ok'], held)
        # (and it is over with those, while the rest is played)
        go = os.path.join(self.folder, 'go')
        tools = self.beside('play.py', 'import os, time\nprint("ok    a on Web (2 steps, 1.0 s)\\nOFF   a on VR: not on this display (on: web)\\nNOT   b on Web, not played: it has no steps", flush=True)\n'
                                       'till = time.time() + 20\nwhile not os.path.exists(%r) and time.time() < till: time.sleep(0.05)\njson.dump({"results": %r}, open(report, "w"))' % (go, rows))
        playing = threading.Thread(target=tools.play, args=(self.design, [], []))
        playing.start()
        till = time.time() + 15
        while len((tools.playing.get(self.app) or {}).get('done', [])) < 3 and time.time() < till:
            time.sleep(0.05)
        done = list((tools.playing.get(self.app) or {}).get('done', []))
        self.put('go', '')
        playing.join()
        self.assertEqual([(x['flow'], x['surface'], x['ok'], x.get('off'), x.get('not_played')) for x in done],
                         [('a', 'web', True, None, None), ('a', 'vr', False, True, None), ('b', 'web', False, None, True)])


if __name__ == '__main__':
    unittest.main()
