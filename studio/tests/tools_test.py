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


class Asked(Scripts):
    # `crow run -i try.co DESIGN FLOW QUESTION DATA [x=1 …]` prints a program that is its own words; one of
    # .try/ is run by printing them, a while after it was started
    ECHO = '''case "$3" in
seed.co) exit 0;;
try.co|call.co) shift 6; printf '{"count": 0, "given": "%s"}\\n' "$*";;
*) sleep 0.4; cat "$3" || exit 1;;
esac'''

    def test_a_question_is_asked_of_the_folder_the_app_keeps_its_data_in(self):
        tools = self.tools(self.ECHO)
        for said, folder in (('data: rows', 'rows'), ('data: "rows" # its tables', 'rows'), ('data: ../other', 'data'), ('data: /', 'data'), ('about: x', 'data')):
            self.put('app/design/app.yaml', APP % 1 + '  %s\n' % said)
            self.assertEqual(tools.try_question(self.design, 'f', 'q', {})['given'], folder, said)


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


if __name__ == '__main__':
    unittest.main()
