"""The Design page's work on a definition in the new form: described, built,
one question tried, the app run in a preview, a page's tests and its flows
played, a page held to its design.

Each is the design package's own program (Crow, in the tools folder), run
with the crow named, or play.py or conform.py beside this file. Nothing here
reads a definition itself, but for a few words of its app.yaml (below): the
page and Build see it through the one reader.
"""
import contextlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))


# ---- app.yaml, read here ----
#
# A few of its words are wanted at once and often (the port of every project
# of a folder, whether a design is a shell's, the device types to check on),
# where the design package's reader takes seconds. They are read as that
# reader reads them (packages/design/yaml.co): maps and lists by indentation,
# however deep, or written on one line, words in quotes, a comment after a
# space.

def _spans(text):
    """Each character of a line, with whether it stands in quotes."""
    out, shut, i = [], '', 0
    while i < len(text):
        c = text[i]
        if not shut and c in '\'"' and (i == 0 or text[i - 1] in ' \t[{,'):
            shut = c
            out.append((c, True))
        elif shut and (c == '\\' and shut == '"' or c == shut == '\'' == text[i + 1:i + 2]):
            out += [(c, True), (text[i + 1:i + 2], True)]
            i += 1
        else:
            out.append((c, bool(shut)))
            if c == shut:
                shut = ''
        i += 1
    return out


def _bare(line):
    """A line without its comment."""
    spans = _spans(line)
    for i, (c, quoted) in enumerate(spans):
        if c == '#' and not quoted and (i == 0 or spans[i - 1][0] in ' \t'):
            return ''.join(x for x, _ in spans[:i]).rstrip()
    return line.rstrip()


def _value(text):
    """What is written on one line: a list (`[a, b]`), a map (`{ a: b }`) or
    words, their quotes taken off."""
    text = text.strip()
    if text[:1] + text[-1:] in ('[]', '{}'):
        parts, deep = [''], 0
        for c, quoted in _spans(text[1:-1]):
            deep += 0 if quoted else (c in '[{') - (c in ']}')
            if c == ',' and not quoted and not deep:
                parts.append('')
            else:
                parts[-1] += c
        parts = [p for p in parts if p.strip()]
        return [_value(p) for p in parts] if text[0] == '[' else dict(_pair(p.strip()) or (p, '') for p in parts)
    if len(text) > 1 and text[0] == text[-1] == '\'':
        return text[1:-1].replace('\'\'', '\'')
    if len(text) > 1 and text[0] == text[-1] == '"':
        try:
            return json.loads(text)
        except ValueError:
            return text[1:-1]
    return text


def _pair(text):
    """`key: value` as its key and its value, None where it is no such thing."""
    m = re.match(r'([A-Za-z0-9_-]+):(?:\s+(.*))?$', text)
    return (m.group(1), _value(m.group(2) or '')) if m else None


def app_says(design, *keys):
    """What a design's app.yaml says at a place of its `application:`, as
    app_says(design, 'serve', 'port'): its words, a list where it is one, ''
    where nothing is said there."""
    try:
        with open(os.path.join(design, 'app.yaml'), encoding='utf-8', errors='replace') as f:
            lines = [(len(l) - len(l.lstrip()), l.strip()) for l in map(_bare, f.read().splitlines()) if l.strip()]
    except OSError:
        return ''
    said = ''
    for key in ('application',) + keys:
        if isinstance(said, dict):
            # (from here on it is written on one line)
            said = said.get(key, '')
            continue
        if said != '' or not lines:
            return ''
        # (the lines of the map looked in are as deep as its first; those under a key of it are deeper)
        deep = lines[0][0]
        found = None
        for i, (d, words) in enumerate(lines):
            if d == deep:
                if found is not None:
                    lines = lines[:i]
                    break
                pair = _pair(words)
                if pair and pair[0] == key:
                    found, said = i, pair[1]
        if found is None:
            return ''
        lines = lines[found + 1:]
    if said == '' and lines and lines[0][1][:2] in ('- ', '-'):
        return [_value(words[1:]) for d, words in lines if d == lines[0][0]]
    return said


def data_folder(design):
    """The folder an app keeps its tables in, named from the app's own:
    app.yaml's `data:`, `data` where it says none or one outside the app
    (as the design package's data_folder has it)."""
    said = app_says(design, 'data')
    return said if isinstance(said, str) and said and said[0] not in '/.' and '..' not in said else 'data'


def hand_port(app):
    """The port a main.co written by hand serves (`serve[PORT, ...]`), 0 where none."""
    try:
        m = re.search(r'^serve\[(\d+)', read_all(os.path.join(app, 'main.co')), re.M)
    except OSError:
        return 0
    return int(m.group(1)) if m else 0

class Refused(Exception):
    """Something that could not be done, said in a line."""


def _tail(text, lines=12):
    kept = [l for l in (text or '').splitlines() if l.strip()]
    return '\n'.join(kept[-lines:])


def _end(p, most=10):
    """A program started in a session of its own ended, and with it what it
    started: asked to first (a player closes its browser and takes away the
    folder it had), and after `most` seconds made to."""
    for how, wait in ((signal.SIGTERM, most), (signal.SIGKILL, 5)):
        try:
            os.killpg(p.pid, how)
        except OSError:
            pass
        try:
            return p.wait(wait)
        except subprocess.TimeoutExpired:
            pass


class Tools:
    def __init__(self, crow='', tools='', drawn=''):
        self.crow = crow or os.environ.get('CROW') or shutil.which('crow') or 'crow'
        self.tools = os.path.abspath(tools) if tools else ''
        self.drawn = os.path.abspath(drawn) if drawn else ''
        self.previews = {}
        self.lock = threading.Lock()
        self.busy = ''       # 'run' or 'play' while one is going: the machine's heavy work, one at a time
        self.playing = {}    # app -> what the player is doing now: {flows, surfaces, done, began}
        self.described = {}  # (design, among) -> (what its files were, the reader's answer): asked again only once a file changes
        self.reading = {}    # (design, among) -> (what its files were, a lock held while the reader is at them)
        self.going = set()   # the programs at work now, ended with the Studio
        self.over = False    # the Studio is ending: nothing more is started
        self.scratch = {}    # a scratch folder (.try, .steps) -> how many are using it
        self.nth = 0         # a number of its own for each thing written in one

    def _take(self, what):
        with self.lock:
            if self.busy:
                raise Refused('a %s is going already: the player, the checker and a run take turns, one at a time' % {'play': 'play of the flows', 'check': 'check of a page'}.get(self.busy, 'run'))
            self.busy = what

    def _give(self):
        with self.lock:
            self.busy = ''

    # ---- running a program ----

    def _started(self, args, **how):
        """A program started in a session of its own, so that it is ended
        with all it started, and held while it runs (`_done` once it has
        ended): the Studio's end is its end too."""
        with self.lock:
            if self.over:
                raise Refused('the Studio is ending')
            p = subprocess.Popen(args, text=True, errors='replace', start_new_session=True, **how)
            self.going.add(p)
        return p

    def _done(self, p):
        with self.lock:
            self.going.discard(p)

    def _ran(self, args, cwd, most, env=None):
        """A program run to its end and its output read; one that takes more
        than `most` seconds is ended (and subprocess.TimeoutExpired raised)."""
        p = self._started(args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
        try:
            out, err = p.communicate(timeout=most)
        except subprocess.TimeoutExpired:
            _end(p)
            p.stdout.close()
            p.stderr.close()
            raise
        finally:
            self._done(p)
        return subprocess.CompletedProcess(args, p.returncode, out, err)

    def _crow(self, args, cwd, most=120, env=None):
        try:
            return self._ran([self.crow] + args, cwd, most, env)
        except FileNotFoundError:
            raise Refused('there is no crow at %s (serve --crow PATH names one)' % self.crow)
        except subprocess.TimeoutExpired:
            raise Refused('crow %s took more than %d s' % (' '.join(args[:3]), most))

    @contextlib.contextmanager
    def _scratch(self, app, name):
        """A name of its own in the app's folder `name` (.try, .steps), for
        as long as it is worked with. Two at once do not write over each
        other's, and the last to be done takes the folder away, with what a
        Studio that was ended left in it."""
        folder = os.path.join(app, name)
        with self.lock:
            os.makedirs(folder, exist_ok=True)
            self.scratch[folder] = self.scratch.get(folder, 0) + 1
            self.nth += 1
            mine = os.path.join(folder, str(self.nth))
        try:
            yield mine
        finally:
            with self.lock:
                self.scratch[folder] -= 1
                if not self.scratch[folder]:
                    del self.scratch[folder]
                    shutil.rmtree(folder, ignore_errors=True)

    def _tool(self, name):
        if not self.tools or not os.path.isfile(os.path.join(self.tools, name)):
            raise Refused('the design package\'s %s is not at %s (serve --tools FOLDER names it)' % (name, self.tools or 'any folder'))
        return name

    @staticmethod
    def app_of(design):
        """The app a definition builds: the folder the design folder is in."""
        return os.path.dirname(os.path.abspath(design))

    # ---- the definition, described ----

    def _files_of(self, folders, beside=()):
        """What the reader's answer depends on, as it stands on disk: every file of the designs
        named and of their apps' custom/ and queries/ folders, the design package's programs, the
        kit's manifests and the crow that runs them (each by its path, size and time)."""
        seen = []
        roots = []
        for d in folders:
            roots.append(d)
            for sub in ('custom', 'queries', 'notebooks'):
                roots.append(os.path.join(self.app_of(d), sub))
        # (of a design open beside it the reader takes its app.yaml and its pages alone: the host, and
        # the elements a `from` or a `reach` may name)
        for d in beside:
            roots.append(os.path.join(d, 'pages'))
            try:
                st = os.stat(os.path.join(d, 'app.yaml'))
                seen.append((os.path.join(d, 'app.yaml'), st.st_size, st.st_mtime_ns))
            except OSError:
                pass
        if self.tools:
            roots.append(os.path.join(self.tools, '..', 'kit', 'manifests'))
        for root in roots:
            for at, dirs, names in os.walk(root):
                dirs[:] = sorted(x for x in dirs if not x.startswith('.'))
                for n in sorted(names):
                    try:
                        st = os.stat(os.path.join(at, n))
                    except OSError:
                        continue
                    seen.append((os.path.join(at, n), st.st_size, st.st_mtime_ns))
        for one in ([os.path.join(self.tools, n) for n in sorted(os.listdir(self.tools)) if n.endswith('.co')] if self.tools and os.path.isdir(self.tools) else []) + [shutil.which(self.crow) or self.crow]:
            try:
                st = os.stat(one)
                seen.append((one, st.st_size, st.st_mtime_ns))
            except OSError:
                pass
        return tuple(seen)

    def describe(self, design, among=None):
        # (`among`: the designs open beside it, which its host is checked among; none named, not checked)
        # (the reader takes seconds a design: its answer is kept until a file it reads changes, so
        # a page opened again, and the designs a Save did not touch, are answered at once)
        key = (design, None if among is None else tuple(among))
        # (one who asks while the reader is at the same files waits for its answer, and starts no other:
        # the page opened while the helper reads its designs ahead)
        stood = self._files_of([design], among or ())
        with self.lock:
            if self.reading.get(key, (None,))[0] != stood:
                self.reading[key] = (stood, threading.Lock())
            turn = self.reading[key][1]
        with turn:
            return self._described(design, among, key, stood)

    def _described(self, design, among, key, stood):
        with self.lock:
            kept = self.described.get(key)
        if kept and kept[0] == stood:
            out = json.loads(kept[1])
            out['design'] = design
            out['folder'] = self.app_of(design)
            return out
        done = self._crow(['run', '-i', self._tool('describe.co'), design] + ([] if among is None else ['--among'] + list(among)), self.tools)
        if done.returncode != 0:
            return {'faults': ['the definition cannot be read: ' + _tail(done.stderr or done.stdout, 4)], 'pages': [], 'flows': [], 'tables': [], 'samples': [], 'inputs': {}, 'app': {}}
        try:
            out = json.loads(done.stdout)
            # (kept only where nothing changed while the reader ran)
            if self._files_of([design], among or ()) == stood:
                with self.lock:
                    self.described[key] = (stood, done.stdout)
        except ValueError:
            raise Refused('describe answered what is not JSON: ' + _tail(done.stdout, 3))
        out['design'] = design
        out['folder'] = self.app_of(design)
        return out

    # ---- Build ----

    def build(self, design):
        app = self.app_of(design)
        began = time.time()
        done = self._crow(['run', '-i', self._tool('generate.co'), design, app], self.tools)
        lines = (done.stdout or '').splitlines()
        wrote = [os.path.relpath(l[len('wrote '):], app) for l in lines if l.startswith('wrote ')]
        faults = [l[len('fault: '):] for l in lines if l.startswith('fault: ')]
        says = '' if done.returncode == 0 else _tail(done.stderr, 3)
        return {'ok': done.returncode == 0, 'wrote': wrote, 'faults': faults, 'says': says, 'seconds': round(time.time() - began, 2)}

    # ---- Try: one question asked ----

    def try_question(self, design, flow, question, inputs):
        for word in (flow, question):
            if not re.fullmatch(r'[A-Za-z0-9_-]+', word or ''):
                raise Refused('a flow and a question are named by an id')
        app = self.app_of(design)
        # (a table samples fill that holds no rows yet gets its sample rows first, as for custom code:
        # a combine works out an output of another flow over them; the app's own rows are never written)
        unseeded = self._unseeded(design)
        given = ['%s=%s' % (k, v) for k, v in sorted((inputs or {}).items()) if re.fullmatch(r'[A-Za-z0-9_-]+', k)]
        made = self._crow(['run', '-i', self._tool('try.co'), design, flow, question, data_folder(design)] + given, self.tools)
        if made.returncode != 0:
            return {'refused': 'the question could not be written as a program: ' + _tail(made.stderr or made.stdout, 3)}
        ran, took = self._tried(app, '%s-%s' % (flow, question), made.stdout)
        last = [l for l in (ran.stdout or '').splitlines() if l.startswith('{')]
        if ran.returncode != 0 or not last:
            return self._over(unseeded, {'refused': _tail(ran.stderr or ran.stdout, 3) or 'the question answered nothing', 'seconds': took})
        try:
            out = self._over(unseeded, json.loads(last[-1]))
        except ValueError:
            return {'refused': 'the answer is not JSON: ' + last[-1][:200], 'seconds': took}
        # (a question asked by custom code answers as a function called does, its rows by place:
        # given here as a query's answer is, each column's cells)
        if 'names' in out and 'columns' not in out:
            names = [str(n) for n in out.get('names') or []]
            rows = out.get('rows') or []
            out['columns'] = {n: [r[i] if i < len(r) else '' for r in rows] for i, n in enumerate(names)}
        out['seconds'] = took
        return out

    def _unseeded(self, design):
        """The tables samples fill that hold no rows yet given their sample rows: why not, in words, where
        they could not be, else '' (a definition with no tables has none to give)."""
        if not os.path.isfile(os.path.join(design, 'data.yaml')):
            return ''
        done = self.seed(design, empty_only=True)
        return '' if done['ok'] else 'the samples could not be written: ' + (done['says'] or 'seed.co said nothing of why')

    @staticmethod
    def _over(unseeded, out):
        """An answer as it is where the samples stand or it has rows; else no rows, or a refusal, is said
        with why the samples were not there to answer from."""
        if not unseeded or not out.get('refused') and (out.get('count') or out.get('rows')):
            return out
        return {'refused': unseeded + ('; and ' + out['refused'] if out.get('refused') else ''), 'seconds': out.get('seconds', 0)}

    def _tried(self, app, name, text):
        """A program written for the app, run from its folder and not kept:
        what it came to, and the seconds it took."""
        with self._scratch(app, '.try') as mine:
            path = '%s-%s.co' % (mine, name)
            with open(path, 'w', encoding='utf-8') as f:
                f.write(text)
            began = time.time()
            ran = self._crow(['run', '-i', os.path.relpath(path, app)], app, most=60)
            return ran, round(time.time() - began, 2)

    # ---- Try for custom code: an action's Crow function called ----

    def call(self, design, flow, action, inputs):
        """An action's Crow function called with the flow's inputs (those
        given, the samples' where none is), each output it is handed asked
        over the app's data folder; its answer as JSON."""
        for word in (flow, action):
            if not re.fullmatch(r'[A-Za-z0-9_-]+', word or ''):
                raise Refused('a flow and an action are named by an id')
        app = self.app_of(design)
        # (a table samples fill that holds no rows yet gets its sample rows first; the app's own rows are never written)
        unseeded = self._unseeded(design)
        given = ['%s=%s' % (k, v) for k, v in sorted((inputs or {}).items()) if re.fullmatch(r'[A-Za-z0-9_-]+', k)]
        made = self._crow(['run', '-i', self._tool('call.co'), design, flow, action, data_folder(design)] + given, self.tools)
        if made.returncode != 0:
            return {'refused': 'the call could not be written as a program: ' + _tail(made.stderr or made.stdout, 3)}
        ran, took = self._tried(app, 'call-%s-%s' % (flow, action), made.stdout)
        last = [l for l in (ran.stdout or '').splitlines() if l.startswith('{')]
        if ran.returncode != 0 or not last:
            return self._over(unseeded, {'refused': _tail(ran.stderr or ran.stdout, 3) or 'the function answered nothing', 'seconds': took})
        try:
            out = self._over(unseeded, json.loads(last[-1]))
        except ValueError:
            return {'refused': 'the answer is not JSON: ' + last[-1][:200], 'seconds': took}
        out['seconds'] = took
        return out

    # ---- the last runs of the app's schedules ("Its last runs") ----

    def runs(self, design):
        """The runs Myna's scheduler kept for the app a definition builds,
        newest first: {flow, at, took_ms, said, fault} as lists, a run at
        each place (none where no schedule ran yet)."""
        app = self.app_of(design)
        env = dict(os.environ, CROW=self.crow)
        done = self._crow(['run', '-i', self._tool('runs.co'), design, app, '10'], self.tools, env=env)
        last = [l for l in (done.stdout or '').splitlines() if l.startswith('{')]
        if not last:
            return {'columns': {}, 'fault': _tail(done.stderr or done.stdout, 3) or 'the runs could not be read'}
        try:
            return json.loads(last[-1])
        except ValueError:
            return {'columns': {}, 'fault': 'the runs are not JSON: ' + last[-1][:200]}

    # ---- custom code, read: what an action's panel shows ----

    def code(self, design, name, kind='function'):
        """The text of custom/NAME.co (a Crow function's file) or of
        notebooks/NAME.co (a notebook) in the app a definition builds
        (read only)."""
        if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', name or ''):
            raise Refused('custom code is named by its file, as session (custom/session.co)')
        app = self.app_of(design)
        path = os.path.join(app, 'notebooks' if kind == 'notebook' else 'custom', name + '.co')
        rel = os.path.relpath(path, app)
        if not os.path.isfile(path):
            return {'path': rel, 'exists': False, 'text': ''}
        return {'path': rel, 'exists': True, 'text': read_all(path)[:200000]}

    # ---- the preview: the app run interpreted on its own port ----

    def _answers(self, port, path='/'):
        try:
            with urllib.request.urlopen('http://127.0.0.1:%d%s' % (port, path), timeout=3) as r:
                return r.status < 500
        except urllib.error.HTTPError as e:
            # (an answer all the same: an app whose first page asks who is there, or that has none at `/`)
            with e:
                return e.code < 500
        except Exception:
            return False

    def state(self, design):
        app = self.app_of(design)
        with self.lock:
            had = self.previews.get(app)
        if not had:
            return {'running': False}
        alive = had['process'].poll() is None
        out = {'running': alive and self._answers(had['port']), 'port': had['port'], 'url': 'http://localhost:%d' % had['port'], 'since': had['since']}
        with self.lock:
            now = self.playing.get(app)
            if now:
                out['playing'] = json.loads(json.dumps(now))
        return out

    def stop(self, design):
        app = self.app_of(design)
        with self.lock:
            had = self.previews.pop(app, None)
        if had and had['process'].poll() is None:
            _end(had['process'])
        return {'running': False}

    def stop_all(self):
        """The Studio's end: the previews', and that of a play, a check or a
        program of the design package at work."""
        with self.lock:
            self.over, going = True, list(self.going)
        for p in going:
            _end(p, 20)
        for app in list(self.previews):
            self.stop(os.path.join(app, 'design'))

    def run(self, design, most=150):
        """Build, then the app served afresh: a running preview is ended first,
        since a served program reads its code once, when it starts."""
        self._take('run')
        try:
            return self._run(design, most)
        finally:
            self._give()

    def _run(self, design, most):
        port = int((self.describe(design).get('app') or {}).get('port') or 0)
        if not port:
            # (an app whose main.co is written by hand, as Myna's and finchdash's are: Build writes
            # its pages alone, and the preview serves the port its main.co names)
            port = hand_port(self.app_of(design))
        if not port:
            raise Refused('the definition names no port to serve the app on (app.yaml, serve: port), and the app has no main.co naming one')
        built = self.build(design)
        if not built['ok']:
            return dict(built, running=False)
        app = self.app_of(design)
        if not os.path.isfile(os.path.join(app, 'main.co')):
            raise Refused('Build wrote no main.co in ' + app)
        self.stop(design)
        seeded = self.seed(design, empty_only=True)
        built = dict(built, seeded=seeded)
        waited = time.time()
        while self._answers(port) and time.time() - waited < 15:
            time.sleep(0.3)
        if self._answers(port):
            raise Refused('port %d is taken by something the Studio did not start' % port)
        env = dict(os.environ)
        if self.drawn:
            env['CROW_DRAWN'] = self.drawn
        log = open(os.path.join(app, '.preview.log'), 'w', encoding='utf-8')
        began = time.time()
        try:
            process = self._started([self.crow, 'run', '-i', 'main.co'], cwd=app, stdout=log, stderr=subprocess.STDOUT, env=env)
        except FileNotFoundError:
            raise Refused('there is no crow at %s (serve --crow PATH names one)' % self.crow)
        finally:
            log.close()
        with self.lock:
            self.previews[app] = {'process': process, 'port': port, 'since': time.time()}
            self.going.discard(process)
        while time.time() - began < most:
            if process.poll() is not None:
                with self.lock:
                    self.previews.pop(app, None)
                return dict(built, running=False, says='the preview stopped as it started: ' + _tail(read_all(os.path.join(app, '.preview.log')), 6))
            if self._answers(port):
                return dict(built, running=True, port=port, url='http://localhost:%d' % port, started=round(time.time() - began, 1))
            time.sleep(0.5)
        self.stop(design)
        raise Refused('the preview did not answer on port %d within %d s' % (port, most))

    # ---- the samples put back: the design package's seed.co ----

    def seed(self, design, tables=(), empty_only=False):
        """Tables filled by samples written afresh from their sample rows (seed.co): those named, else
        every one; with `empty_only` only those with no rows yet (data/ is not kept in git, so a fresh
        clone has none), as Run does before the preview starts. Answers {ok, says}."""
        app = self.app_of(design)
        args = ['run', '-i', self._tool('seed.co'), os.path.abspath(design), app] + (['--if-empty'] if empty_only else []) + [str(t) for t in tables]
        done = self._crow(args, self.tools, env=dict(os.environ, CROW=self.crow))
        return {'ok': done.returncode == 0, 'says': _tail((done.stdout or '') + (done.stderr or ''), 6), 'own': done.returncode == 3}

    # ---- the flows played: play.py against the running preview, on four displays ----

    def play(self, design, flows, surfaces, kit='', most=900):
        """The design's flows played by play.py against the running preview, on
        the displays asked: each flow on each display, ok or the player's words
        for the failure, and each step's record."""
        app = self.app_of(design)
        now = self.state(design)
        if not now.get('running'):
            raise Refused('the app is not running in a preview: Run the flow first')
        surfaces = [x for x in (surfaces or ['web', 'mobile', 'vr', 'ar']) if x in ('web', 'mobile', 'vr', 'ar')]
        if not surfaces:
            raise Refused('the displays are web, mobile, vr and ar')
        flows = [str(f) for f in (flows or [])]
        for f in flows:
            if not re.fullmatch(r'[A-Za-z0-9_-]+', f):
                raise Refused('a flow is named by its id')
        lory = os.path.abspath(os.path.join(self.drawn, '..', '..', '..')) if self.drawn else ''
        kit = kit or (os.path.join(lory, 'packages', 'kit') if lory else '')
        sweeps = [os.path.join(os.path.dirname(HERE), 'tests', 'drawn'), os.path.join(lory, 'tests', 'drawn') if lory else '']
        sweeps = [x for x in sweeps if x and os.path.isfile(os.path.join(x, 'sweep.py'))]
        player = os.path.join(HERE, 'play.py')
        if not os.path.isfile(player):
            raise Refused('there is no play.py beside the Studio (%s)' % HERE)
        if not sweeps:
            raise Refused('the player needs Lory\'s tests/drawn/sweep.py, beside the Studio or under the --drawn folder\'s Lory')
        if not kit or not os.path.isdir(kit):
            raise Refused('the player needs Lory\'s component kit (packages/kit) and none was found from --drawn')
        self._take('play')
        began = time.time()
        with self.lock:
            self.playing[app] = {'flows': flows, 'surfaces': surfaces, 'done': [], 'began': began}
        fd, report = tempfile.mkstemp(prefix='played-', suffix='.json')
        os.close(fd)
        try:
            args = [sys.executable, '-I', '-c', LAUNCH, player, sweeps[0], os.path.abspath(design), '--at', 'http://127.0.0.1:%d' % now['port'],
                    '--tools', self.tools, '--kit', kit, '--crow', self.crow, '--app', app, '--surface', ','.join(surfaces), '--json', report]
            for f in flows:
                args += ['--flow', f]
            said, late = [], []
            try:
                p = self._started(args, cwd=tempfile.gettempdir(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            except OSError as e:
                raise Refused('the player could not be started: %s' % e)

            def out_of_time():
                late.append(True)
                _end(p, 20)
            killer = threading.Timer(most, out_of_time)
            killer.daemon = True
            killer.start()
            try:
                for line in p.stdout:
                    said.append(line.rstrip('\n'))
                    m = PLAYED.match(line)
                    if m:
                        one = {'flow': m.group(2), 'surface': SURFACE_OF[m.group(3)], 'ok': m.group(1) == 'ok', 'line': line.strip()[6:]}
                        if m.group(1) in LEFT:
                            one[LEFT[m.group(1)]] = True
                        with self.lock:
                            self.playing[app]['done'].append(one)
                p.wait()
            finally:
                killer.cancel()
                self._done(p)
            if late:
                raise Refused('the play took more than %d s' % most)
            try:
                with open(report, encoding='utf-8') as f:
                    got = json.load(f)
            except (OSError, ValueError):
                return {'ok': False, 'results': [], 'says': _tail('\n'.join(said), 8) or 'the player answered nothing', 'seconds': round(time.time() - began, 1)}
            results = got.get('results', [])
            # (what is not on a display, or is not to be played there, is no failure: the player says which are)
            return {'ok': p.returncode == 0 and bool(results), 'results': results,
                    'says': '' if results else _tail('\n'.join(said), 8), 'last': said[-1] if said else '', 'seconds': round(time.time() - began, 1)}
        finally:
            with self.lock:
                self.playing.pop(app, None)
            self._give()
            try:
                os.remove(report)
            except OSError:
                pass

    # ---- a page's tests: its design on four device types, its flows' steps ----

    def steps(self, design, page):
        said = self.describe(design)
        found = [p for p in said.get('pages', []) if p.get('id') == page]
        if not found:
            raise Refused('the definition has no page ' + str(page))
        module = found[0].get('module', '')
        data_env = (said.get('app') or {}).get('data_env', '')
        if not re.fullmatch(r'[A-Za-z0-9_]+', module or ''):
            raise Refused('a page\'s code is named by its module')
        app = self.app_of(design)
        code = os.path.join(app, 'generated', module + '.co')
        if not os.path.isfile(code):
            raise Refused('Build has not written generated/%s.co yet' % module)
        names = re.findall(r'^test ([A-Za-z0-9_]+)\[', read_all(code), flags=re.M)
        began = time.time()
        with self._scratch(app, '.steps') as mine:
            os.makedirs(mine)
            myna = os.path.join(os.path.relpath(mine, app), 'myna')
            env = dict(os.environ, MYNA_DATA=myna)
            # (a workspace named to the Studio itself is not the page's tests' to write in)
            env.pop('MYNA_WORKSPACE', None)
            if data_env and re.fullmatch(r'[A-Z][A-Z0-9_]*', data_env):
                env[data_env] = myna + '/scratch/data'
            ran = self._crow(['test', os.path.join('generated', module + '.co')], app, most=300, env=env)
        said = re.sub(r'\x1b\[[0-9;]*m', '', (ran.stdout or '') + (ran.stderr or ''))
        failed = {}
        for m in re.finditer(r'test ([A-Za-z0-9_]+) — (.*)', said):
            failed[m.group(1)] = m.group(2).strip()
        compiled = bool(re.search(r'blocks? pass|failing', said))
        tests = [{'name': n, 'ok': compiled and n not in failed, 'says': failed.get(n, '')} for n in names]
        return {'ok': ran.returncode == 0, 'tests': tests, 'says': '' if compiled else _tail(said, 8), 'seconds': round(time.time() - began, 1)}


    # ---- a new project: the design package's new.co, then Build ----

    def new_project(self, target, pid, name, port, host, services, devices, workspace, packages):
        """A project's skeleton written by new.co in its own folder (target): hosted by Myna
        (host 'myna') or standing alone ('none', with or without Myna's services), made for the
        device types given (web, phone, vr, ar). {ok, wrote, says}; nothing is left where new.co
        refused it."""
        for k in ('kit', 'magpie', 'myna'):
            if not packages.get(k):
                raise Refused('new.co links the %s package into a project, and the Studio found none (serve --%s FOLDER)' % (k, k))
        args = ['run', '-i', self._tool('new.co'), target, '--id', pid, '--name', name, '--port', str(port), '--host', host,
                '--services', services, '--devices', ','.join(devices), '--myna', packages['myna'], '--magpie', packages['magpie'], '--kit', packages['kit']]
        if workspace:
            args += ['--workspace', workspace]
        done = self._crow(args, self.tools)
        lines = (done.stdout or '').splitlines()
        wrote = [os.path.relpath(l[len('wrote '):].split(' -> ')[0], target) for l in lines if l.startswith('wrote ')]
        if done.returncode != 0:
            said = _tail(done.stderr or done.stdout, 3)
            said = re.sub(r'^.*runtime error:\s*', '', said, flags=re.S) or 'new.co refused it'
            return {'ok': False, 'says': said, 'wrote': []}
        return {'ok': True, 'design': os.path.join(target, 'design'), 'folder': target, 'port': port, 'wrote': wrote, 'says': ''}

    # ---- the browser checker: a page of the running app held to its design ----

    def conform(self, design, page, designs, surfaces, most=600):
        """conform.py over one page of the running preview, on the displays asked (the app's own
        device types alone: conform.py reads them from app.yaml): {ok, faults: [{surface, kind, at,
        says}], checked: [surfaces], seconds}. `designs` are the folders its reader needs before this
        one (a host's design first)."""
        if not re.fullmatch(r'[A-Za-z0-9_-]+', page or ''):
            raise Refused('a page is named by its id')
        now = self.state(design)
        if not now.get('running'):
            raise Refused('the app is not running in a preview: Run it first')
        checker = os.path.join(HERE, 'conform.py')
        if not os.path.isfile(checker):
            raise Refused('there is no conform.py beside the Studio (%s)' % HERE)
        surfaces = [x for x in (surfaces or ['web', 'mobile', 'vr', 'ar']) if x in ('web', 'mobile', 'vr', 'ar')]
        self._take('check')
        fd, report = tempfile.mkstemp(prefix='conform-', suffix='.json')
        os.close(fd)
        began = time.time()
        try:
            folders = [os.path.abspath(d) for d in designs if os.path.abspath(d) != os.path.abspath(design)] + [os.path.abspath(design)]
            args = [sys.executable, '-I', checker] + folders + ['--at', 'http://127.0.0.1:%d' % now['port'], '--page', page, '--surface', ','.join(surfaces), '--list', '--json', report]
            # (the definition read through the design package's one reader, run with this helper's crow)
            if self.tools:
                args += ['--tools', self.tools]
            if self.crow:
                args += ['--crow', self.crow]
            try:
                done = self._ran(args, tempfile.gettempdir(), most)
            except subprocess.TimeoutExpired:
                raise Refused('the check took more than %d s' % most)
            said = (done.stdout or '') + (done.stderr or '')
            try:
                with open(report, encoding='utf-8') as f:
                    got = json.load(f)
            except (OSError, ValueError):
                raise Refused(_tail(said, 6) or 'the checker answered nothing')
            rows = [r for r in got if r.get('page') == page]
            faults, checked = [], []
            for r in rows:
                for s, fs in (r.get('faults') or {}).items():
                    if s not in checked:
                        checked.append(s)
                    for f in fs:
                        kind, at, words = (list(f) + ['', '', ''])[:3]
                        faults.append({'surface': s, 'kind': kind, 'at': at, 'says': words})
            skipped = [l.strip() for l in said.splitlines() if ' is made for ' in l]
            # (an answer with no fault in it is a page that holds: one that was not looked at is none)
            if not rows:
                raise Refused('the checker said nothing of the page %s' % page)
            if not checked:
                raise Refused('the page was checked on no display' + (': ' + '; '.join(skipped) if skipped else ''))
            return {'ok': not faults, 'faults': faults, 'checked': [s for s in ('web', 'mobile', 'vr', 'ar') if s in checked],
                    'not_shown': [x for r in rows for x in r.get('not_shown') or []], 'skipped': skipped,
                    'says': '', 'seconds': round(time.time() - began, 1)}
        finally:
            self._give()
            try:
                os.remove(report)
            except OSError:
                pass

PLAYED = re.compile(r'^(ok|FAIL|OFF|NOT)\s+(\S+) on (Web|Phone|VR|AR)\b')
# (the player's words for a flow it leaves on a display, as its report marks one)
LEFT = {'OFF': 'off', 'NOT': 'not_played'}
SURFACE_OF = {'Web': 'web', 'Phone': 'mobile', 'VR': 'vr', 'AR': 'ar'}
# (play.py beside the Studio finds tests/drawn beside its folder when installed; a staged copy
# is handed the installed one's)
LAUNCH = 'import sys, runpy; p = sys.argv[1]; sys.path.insert(0, sys.argv[2]); sys.argv = [p] + sys.argv[3:]; runpy.run_path(p, run_name="__main__")'


def read_all(path):
    try:
        with open(path, encoding='utf-8', errors='replace') as f:
            return f.read()
    except OSError:
        return ''
