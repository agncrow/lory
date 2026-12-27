"""The designer's walk: the trial's two flows built again in the Design page,
by its own controls, then built, and held to the page Build must write.

    python3 -I tests/designer_walk.py --scratch FOLDER [--crow CROW] [--trial DESIGNER-TRIAL] [--keep-shots]

1. A working copy of the trial's app is made in a new folder under FOLDER
   (`cp -R -P`, without generated/, myna_data/, .preview.log). In the copy the
   flows and the page are taken out of the definition (flows/*.yaml,
   pages/*.yaml, the page in app.yaml) and samples/inputs.yaml is emptied to
   `inputs: {}`; app.yaml's other keys, data.yaml, the tables' sample rows,
   custom/session.co and kit/ stay.
2. A helper of its own (studio.py serve, a free port) is started with the
   copy's design, the Design page opened in a headless Chrome, and both flows
   made again as a person would: presses at the controls' places, words typed,
   choices made from the keyboard. Nothing is called in the page and no file is
   written but by the page's Save.
3. Save, then the page's Build; the copy's generated/sim_trial.co is held to
   lory/packages/design/tests/trial/expected/sim_trial.co byte for byte (PASS, or the
   difference). It also says whether the reader reads back what the page
   wrote (the page's own self-check, after Save), whether the definition
   described now is the trial's own, how many controls were pressed and how
   long it took.
4. The helper and Chrome are stopped; the copy is kept, and its place said.

Standard library only; the browser is driven through studio.py's Chrome and Tab.
"""
import argparse
import base64
import difflib
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(HERE)
sys.path.insert(0, STUDIO)
import studio  # noqa: E402

DEFAULT_TRIAL = os.path.abspath(os.path.join(STUDIO, '..', '..', 'designer-trial'))


class Failed(Exception):
    pass


# ---- the working copy ----

def working_copy(trial, scratch):
    app = os.path.join(trial, 'app')
    into = tempfile.mkdtemp(prefix='designer-walk-', dir=scratch)
    copy = os.path.join(into, 'app')
    os.makedirs(copy)
    for name in sorted(os.listdir(app)):
        if name in ('generated', 'myna_data', '.preview.log'):
            continue
        subprocess.run(['cp', '-R', '-P', os.path.join(app, name), copy + '/'], check=True)
    design = os.path.join(copy, 'design')
    for folder in ('flows', 'pages'):
        for name in os.listdir(os.path.join(design, folder)):
            if name.endswith('.yaml'):
                os.remove(os.path.join(design, folder, name))
    inputs = os.path.join(design, 'samples', 'inputs.yaml')
    lead = [l for l in studio.read(inputs).splitlines() if l.startswith('#')]
    with open(inputs, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lead + ['inputs: {}']) + '\n')
    # (the page taken out of app.yaml: `pages:` and the lines under it)
    lines, out, skipping = studio.read(os.path.join(design, 'app.yaml')).splitlines(), [], False
    for l in lines:
        if l.startswith('  pages:'):
            skipping = True
            continue
        if skipping and (l.startswith('   ') or not l.strip()):
            continue
        skipping = False
        out.append(l)
    with open(os.path.join(design, 'app.yaml'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(out) + '\n')
    return copy


# ---- the helper ----

def free_port():
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    port = s.getsockname()[1]
    s.close()
    return port


def start_helper(copy, crow, tools, drawn, beside=(), port=0):
    """A helper of the walk's own on a copy's design, and on those of the copies BESIDE it (on PORT, or a free one)."""
    port = port or free_port()
    args = [sys.executable, '-I', os.path.join(STUDIO, 'studio.py'), 'serve', '--port', str(port), '--spec', os.path.join(copy, 'design'), '--tools', tools]
    for other in beside:
        args += ['--spec', os.path.join(other, 'design')]
    if crow:
        args += ['--crow', crow]
    if drawn:
        args += ['--drawn', drawn]
    log = open(os.path.join(os.path.dirname(copy), 'helper.log'), 'w')
    p = subprocess.Popen(args, cwd=STUDIO, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    return helper_up(p, port, log.name)


# (the walk's own asks of the helper on this machine: never through a proxy the environment names)
LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def helper_up(p, port, log, most=None):
    """A helper just started, once it answers its Design page: (p, port). It is given
    HELPER_WAIT seconds (90 unless said) and each ask 5 s, so a slow start (a new Python's first
    run, a loaded machine) is waited for; one that stops, or does not answer in time, is stopped
    (its whole group, by its pid) before the walk fails, so no helper is left running."""
    most = most or float(os.environ.get('HELPER_WAIT', '90'))
    till = time.time() + most
    while time.time() < till:
        try:
            with LOCAL.open('http://127.0.0.1:%d/studio/design.html' % port, timeout=5):
                return p, port
        except Exception:
            if p.poll() is not None:
                raise Failed('the helper stopped as it started: ' + studio.read(log)[-600:])
            time.sleep(0.2)
    stop_helper(p)
    raise Failed('the helper did not answer on port %d in %d s (stopped; its log: %s)' % (port, most, studio.read(log)[-300:].strip()))


def stop_helper(p):
    if p and p.poll() is None:
        try:
            os.killpg(os.getpgid(p.pid), signal.SIGTERM)
            p.wait(10)
        except Exception:
            try:
                os.killpg(os.getpgid(p.pid), signal.SIGKILL)
            except Exception:
                pass


def ask(port, path, body=None):
    req = urllib.request.Request('http://127.0.0.1:%d%s' % (port, path), data=None if body is None else json.dumps(body).encode(), headers={'X-Lory-Studio': '1', 'Content-Type': 'application/json'})
    with LOCAL.open(req, timeout=120) as r:
        return json.loads(r.read().decode())


# ---- a person at the page ----

class Person:
    """Presses, typing and choices at the page's own controls, found by their
    `data-k` (or a CSS selector), at the place the page draws them."""

    def __init__(self, tab, shots=''):
        self.t = tab
        self.presses = 0
        self.typed = 0
        self.chosen = 0
        self.shots = shots

    def js(self, code, timeout=30):
        return self.t.evaluate(code, timeout=timeout)

    def sel(self, k):
        return k if k[0] in '#.[' else '[data-k="%s"]' % k

    def where(self, k, most=10):
        s = json.dumps(self.sel(k))
        till = time.time() + most
        while True:
            # (aimed as a person aims: the control found, brought into view, and
            # pressed only once it is what lies under the pointer; a page that
            # moves between the look and the press is looked at again)
            got = self.js('(() => { const all = [...document.querySelectorAll(%s)], e = all.find((x) => x.offsetParent !== null) || all[0]; if (!e || e.disabled) return null; e.scrollIntoView({block: "center", inline: "nearest"}); const r = e.getBoundingClientRect(); if (!r.width || !r.height) return null; const x = r.left + r.width / 2, y = r.top + r.height / 2, h = document.elementFromPoint(x, y); return [x, y, !!h && (h === e || e.contains(h) || (h.tagName === "LABEL" && h.contains(e)))]; })()' % s)
            if got and (got[2] or time.time() > till):
                return got[:2]
            if time.time() > till:
                raise Failed('there is no control %s to press' % self.sel(k))
            time.sleep(0.1)

    def settle(self):
        # (the page draws itself again after a change, once the press or the Tab is done)
        time.sleep(0.05)
        self.js('new Promise((ok) => setTimeout(ok, 0))')

    def key(self, key, code=None, vk=None, mods=0, commands=None, text=None):
        d = {'type': 'keyDown', 'key': key, 'code': code or key, 'modifiers': mods}
        if vk:
            d['windowsVirtualKeyCode'] = vk
        if commands:
            d['commands'] = commands
        if text:
            d['text'] = text
            d['unmodifiedText'] = text
        self.t.ask('Input.dispatchKeyEvent', d)
        self.t.ask('Input.dispatchKeyEvent', {'type': 'keyUp', 'key': key, 'code': code or key, 'modifiers': mods})

    def press(self, k):
        x, y = self.where(k)
        for kind in ('mouseMoved', 'mousePressed', 'mouseReleased'):
            self.t.ask('Input.dispatchMouseEvent', {'type': kind, 'x': x, 'y': y, 'button': 'left', 'clickCount': 1})
        self.presses += 1
        self.settle()

    def type(self, k, words):
        self.press(k)
        self.key('a', 'KeyA', 65, mods=4, commands=['selectAll'])
        if words:
            self.t.ask('Input.insertText', {'text': words})
        else:
            self.key('Backspace', 'Backspace', 8)
        self.key('Tab', 'Tab', 9)
        self.typed += 1
        self.settle()
        got = self.js('(() => { const e = document.querySelector(%s); return e ? e.value : null; })()' % json.dumps(self.sel(k)))
        if got is not None and got.strip() != words.strip() and k.split('.')[-1] not in ('id', 'sid', 'pid'):
            raise Failed('%s holds %r after %r was typed' % (k, got, words))

    def choose(self, k, words):
        """A choice made as a person makes it from the keyboard: the select
        pressed, its list closed again, the choice's words typed."""
        self.press(k)
        self.key('Escape', 'Escape', 27)
        for ch in words:
            self.key(ch, text=ch)
        self.key('Tab', 'Tab', 9)
        self.chosen += 1
        self.settle()
        got = self.js('(() => { const e = document.querySelector(%s); return e && e.selectedOptions[0] ? e.selectedOptions[0].textContent : null; })()' % json.dumps(self.sel(k)))
        if got is None or not got.startswith(words):
            raise Failed('%s shows %r, not %r' % (k, got, words))

    def tick(self, k):
        self.press(k)

    def shot(self, name):
        if not self.shots:
            return
        img = self.t.ask('Page.captureScreenshot', {'format': 'png'})
        with open(os.path.join(self.shots, name + '.png'), 'wb') as f:
            f.write(base64.b64decode(img['data']))

    def wait(self, code, most=120, what=''):
        till = time.time() + most
        while not self.js(code):
            if time.time() > till:
                raise Failed('waited %d s for %s' % (most, what or code))
            time.sleep(0.2)


# ---- the two flows, as the trial's definition has them ----

APP = 'finchdash-trial'


def make_flows(me):
    # -- A session starts from a picked day: a new page, its first section --
    me.press('newflow.' + APP)
    me.type('nf.name', 'Start a session')
    me.type('nf.label', 'A session starts from a picked day')
    me.type('nf.plabel', 'Simulation (generated)')
    me.type('nf.pid', 'sim-trial')
    me.type('nf.route', '/sim-trial')
    me.type('nf.slabel', 'Session setup')
    me.type('nf.sid', 'sim-session-setup')
    me.shot('walk-new-flow')
    me.press('nf.create')
    for label, id_, kind, first, test in [
        ('Date', 'sim-date', 'Date', '', '2026-11-06'),
        ('Symbols (empty = all that pass the filters)', 'sim-symbols', 'Text', '', ''),
        ('Window start (ET)', 'sim-from', 'Time', '04:00', ''),
        ('Window end (ET)', 'sim-to', 'Time', '09:30', ''),
        ('Max symbols', 'sim-max-symbols', 'Number', '100', ''),
    ]:
        me.press('add.input')
        me.type('in.label', label)
        me.type('in.id', id_)
        me.choose('in.kind', kind)
        if first:
            me.type('in.first', first)
        if test:
            me.type('in.test', test)
        me.press('add.do')
    me.press('add.press')
    me.type('btn.label', 'Start session')
    me.type('btn.id', 'sim-start')
    me.tick('btn.primary')
    me.press('add.do')
    me.press('add.action')
    me.choose('a.press', 'Start session is pressed')
    me.type('a.custom', 'session.start')
    me.type('a.id', 'start')
    for i in ('sim-date', 'sim-symbols', 'sim-from', 'sim-to', 'sim-max-symbols'):
        me.tick('a.with.' + i)
    me.type('a.gives', 'session')
    me.choose('a.shape', 'one row')
    me.choose('a.reach', 'to the page')
    me.type('a.columns', 'day, mode, symbols, hours')
    me.press('add.do')
    first = True
    for label, id_, column in [('Day', 'sim-session-day', 'day'), ('Mode', 'sim-session-mode', 'mode'), ('Symbols', 'sim-session-symbols', 'symbols'), ('Window', 'sim-session-window', 'hours')]:
        me.press('add.component')
        me.choose('c.reads', 'session')
        me.press('c.kind.stat')
        me.type('c.label', label)
        me.type('c.id', id_)
        if first:
            me.choose('c.section', 'A new section')
            me.type('c.section.label', 'The session')
            me.type('c.section.id', 'sim-session')
            first = False
        me.choose('c.column', column)
        me.press('add.do')
    for verb, element in [('Pick', 'Date (sim-date)'), ('Press', 'Start session (sim-start)'), ('See change', 'Day (sim-session-day)')]:
        me.choose('step.verb', verb)
        me.choose('step.element', element)
        me.press('step.add')

    # -- Past sessions are listed: the page it has, a new section --
    me.press('newflow.' + APP)
    me.type('nf.name', 'Past sessions')
    me.type('nf.label', 'Past sessions are listed, newest first, for the day chosen')
    me.press('nf.page.has')
    me.choose('nf.page', 'Simulation (generated)')
    me.choose('nf.section', 'A new section')
    me.type('nf.slabel', 'Past sessions')
    me.type('nf.sid', 'sim-past-sessions')
    me.press('nf.create')
    me.press('add.input')
    me.type('in.label', 'Day')
    me.type('in.id', 'sim-past-day')
    me.choose('in.kind', 'Date')
    me.type('in.test', '2026-11-06')
    me.press('add.do')
    me.press('add.press')
    me.type('btn.label', 'Refresh')
    me.type('btn.id', 'sim-past-refresh')
    me.press('add.do')
    me.press('add.question')
    me.type('q.id', 'sessions')
    me.choose('q.table', 'sim_sessions')
    me.choose('q.rows', 'The latest of each key')
    me.press('q.where.add')
    me.choose('q.where.0.column', 'trade_date')
    me.choose('q.where.0.is', 'Day (the input)')
    for c in ('created_et', 'mode', 'trade_date', 'trade_count', 'win_count', 'loss_count', 'realized_pnl'):
        me.tick('q.col.' + c)
    me.press('q.sort.add')
    me.choose('q.sort.0.column', 'created_ms')
    me.type('q.limit', '50')
    me.tick('q.again.sim-past-refresh')
    me.press('add.do')
    me.press('add.component')
    me.choose('c.reads', 'sessions')
    me.press('c.kind.table')
    me.type('c.label', 'Past sessions')
    me.type('c.id', 'sim-past')
    me.type('c.empty', 'No sessions for that day')
    for c, label in [('created_et', 'At'), ('mode', 'Mode'), ('trade_date', 'Date'), ('trade_count', 'Trades'), ('win_count', 'Wins'), ('loss_count', 'Losses'), ('realized_pnl', 'P&L')]:
        me.type('c.col.%s.label' % c, label)
    me.choose('c.col.realized_pnl.format', 'money')
    me.choose('c.col.realized_pnl.tone', 'by sign')
    me.press('add.do')
    for verb, element in [('Type into', 'Day (sim-past-day)'), ('See change', 'Past sessions (sim-past)')]:
        me.choose('step.verb', verb)
        me.choose('step.element', element)
        me.press('step.add')


# (the definition as the reader describes it, without where it is)
def plain(d):
    d = json.loads(json.dumps(d))
    for k in ('design', 'folder'):
        d.pop(k, None)
    d['inputs'] = dict(sorted((d.get('inputs') or {}).items()))
    d['app'].pop('port', None)
    return d


def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--scratch', required=True, help='the folder the working copy is made in (a new folder in it)')
    p.add_argument('--trial', default=DEFAULT_TRIAL, help='the designer trial (its app/)')
    p.add_argument('--tools', default=os.path.abspath(os.path.join(STUDIO, '..', 'packages', 'design')), help='the design package (lory/packages/design)')
    p.add_argument('--crow', default=os.environ.get('CROW', ''), help='the crow the helper runs the design package with')
    p.add_argument('--drawn', default='', help='the drawn page\'s web folder, for the helper')
    p.add_argument('--shots', default='', help='a folder for a few pictures of the walk')
    a = p.parse_args()
    began = time.time()
    tools = a.tools
    expected = os.path.join(tools, 'tests', 'trial', 'expected', 'sim_trial.co')
    copy = working_copy(a.trial, os.path.abspath(a.scratch))
    print('working copy: ' + copy)
    helper, chrome = None, None
    code = 1
    try:
        helper, port = start_helper(copy, a.crow, tools, a.drawn)
        print('helper: http://127.0.0.1:%d/studio/design.html (pid %d)' % (port, helper.pid))
        before = ask(port, '/flow/describe?at=0')
        if before.get('flows') or before.get('pages'):
            raise Failed('the copy still has flows or pages: %s' % [f['id'] for f in before.get('flows', [])])
        chrome = studio.Chrome(size=(1600, 1000))
        tab = chrome.tab()
        tab.ask('Page.enable')
        tab.ask('Runtime.enable')
        tab.ask('Emulation.setDeviceMetricsOverride', {'width': 1600, 'height': 1000, 'deviceScaleFactor': 1, 'mobile': False})
        tab.ask('Page.navigate', {'url': 'http://127.0.0.1:%d/studio/design.html' % port})
        if a.shots:
            os.makedirs(a.shots, exist_ok=True)
        me = Person(tab, a.shots)
        me.wait('!!(window.LoryFlow && window.design && window.design.model && document.querySelector(\'[data-k="newflow.%s"]\'))' % APP, 30, 'the Design page')
        building = time.time()
        make_flows(me)
        me.shot('walk-built')
        print('the flows made in %.1f s: %d presses, %d fields typed, %d choices made' % (time.time() - building, me.presses, me.typed, me.chosen))
        me.press('#save')
        me.wait('document.getElementById("status").textContent.startsWith("saved")', 60, 'Save')
        me.press('build')
        me.wait('(() => { const s = document.querySelector(".fv-said"); return s && /^built in|^Build found|^not built/.test(s.textContent) && !document.querySelector(\'[data-k="build"]\').disabled; })()', 120, 'Build')
        said = me.js('document.querySelector(".fv-said").textContent')
        print('the page said: ' + said)
        for line in tab.said():
            print('  the page logged: ' + line[:300])
        check = me.js('LoryFlow.state.check')
        print('read back (the page\'s self-check after Save): ' + ('the same as written' if not check else '%d differences' % len(check)))
        for c in check:
            print('  ' + c)
        theirs, now = plain(ask(port, '/flow/describe?at=0')), None
        trial_d = plain(json.loads(subprocess.run([a.crow or 'crow', 'run', '-i', 'describe.co', os.path.join(a.trial, 'app', 'design')], cwd=tools, capture_output=True, text=True).stdout))
        for f in theirs.get('flows', []) + trial_d.get('flows', []):
            f.pop('file', None)
        same_def = theirs == trial_d
        print('the definition described: ' + ('the trial\'s own' if same_def else 'NOT the trial\'s'))
        if not same_def:
            for k in theirs:
                if theirs[k] != trial_d.get(k):
                    print('  %s differs:\n    made:  %s\n    trial: %s' % (k, json.dumps(theirs[k])[:600], json.dumps(trial_d.get(k))[:600]))
        made_page = os.path.join(copy, 'generated', 'sim_trial.co')
        if not os.path.isfile(made_page):
            raise Failed('Build wrote no generated/sim_trial.co')
        with open(made_page, 'rb') as f:
            got = f.read()
        with open(expected, 'rb') as f:
            want = f.read()
        if got == want:
            print('PASS: generated/sim_trial.co is byte for byte the package\'s tests/trial/expected/sim_trial.co (%d bytes)' % len(got))
            code = 0 if not check else 1
        else:
            print('FAIL: generated/sim_trial.co differs from the package\'s tests/trial/expected/sim_trial.co:')
            sys.stdout.writelines(difflib.unified_diff(want.decode('utf-8', 'replace').splitlines(True), got.decode('utf-8', 'replace').splitlines(True), 'expected/sim_trial.co', 'generated/sim_trial.co'))
        print('controls pressed: %d (and %d fields typed into, %d choices made from the keyboard)' % (me.presses, me.typed, me.chosen))
    except (Failed, studio.Refused) as e:
        print('FAIL: ' + str(e))
        if chrome:
            try:
                for line in tab.said():
                    print('  the page logged: ' + line[:300])
            except Exception:
                pass
    finally:
        if chrome:
            chrome.close()
        stop_helper(helper)
        print('took %.1f s; the helper is stopped; the working copy is kept at %s' % (time.time() - began, copy))
    return code


if __name__ == '__main__':
    sys.exit(main())
