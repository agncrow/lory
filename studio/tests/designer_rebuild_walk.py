"""The designer's rebuild walk: flows of Myna's own that use the forms the
designer gained last (an action started by a change, the frame's handler,
what custom code is handed and empties, words told once done, a go handing a
fixed value, shows while an output has rows or none and while a row is
picked, a notice that tells, actions run as the page opens, a take of the
page's address, a question of columns of its own and asked at each refresh,
charts of points and of lines), taken out of a working copy of Myna and made
again in the Design page by its own controls alone; then saved and built, and
held to Myna's own.

    python3 -I tests/designer_rebuild_walk.py --scratch FOLDER [--myna MYNA] [--crow CROW] [--shots FOLDER]

The flows, a group of forms each:
  pick-the-theme     a change of an input starts it; the frame's handler;
                     custom code handed the reader; clears and again
  keep-the-settings  custom code handed the reader's role, filling inputs,
                     emptying its own output, telling `done:`; a go handing
                     a fixed value; shows while an output has rows or none;
                     a notice that tells what was done
  open-a-dashboard   its actions run as the page opens (`starts: opening`)
  compare-runs       a take of the page's address; questions of columns of
                     their own and asked afresh; a go handing the row
                     picked; shows while a row is picked; charts of points
                     and of lines

1. A working copy of Myna is made in a new folder under FOLDER: design/,
   custom/, generated/, tests/, the crowfile and crow.lock, and links to its
   myna/ and to each of its crow_modules/. The four flows' files are taken
   out of the copy's design/flows/.
2. A helper of its own (studio.py serve, a free port) is started with the
   copy's design and the Design page opened in a headless Chrome. The four
   flows are made again as a person would: presses at the controls'
   places, words typed, choices made from the keyboard.
3. Save. Each flow file written is held to Myna's own as the README writes
   it (Myna's file less the comment over it), byte for byte; the copy
   described is held to Myna's described (every flow, its cards and
   links); none of the four is read only.
4. Build. generated/settings.co, generated/dashboards.co and
   generated/compare.co are held to Myna's own byte for byte, and each
   one's own tests (`crow test`) pass in the copy, in a workspace of their
   own (MYNA_DATA in the copy).
5. The helper and Chrome are stopped; the copy is kept, and its place said.

Standard library only; the browser is driven through studio.py's Chrome and Tab.
"""
import argparse
import difflib
import json
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(HERE)
sys.path.insert(0, STUDIO)
sys.path.insert(0, HERE)
import studio  # noqa: E402
from designer_walk import Failed, start_helper, stop_helper, ask, plain  # noqa: E402
from designer_acts_walk import Walker  # noqa: E402

DEFAULT_MYNA = os.path.abspath(os.path.join(STUDIO, '..', '..', 'myna'))
APP = 'myna'
FLOWS = ('pick-the-theme', 'keep-the-settings', 'open-a-dashboard', 'compare-runs')
PAGES = ('settings', 'dashboards', 'compare')
PARTS = ('design', 'custom', 'generated', 'tests', 'crowfile', 'crow.lock')


def working_copy(myna, scratch):
    into = tempfile.mkdtemp(prefix='designer-rebuild-walk-', dir=scratch)
    copy = os.path.join(into, 'myna')
    os.makedirs(copy)
    for part in PARTS:
        if os.path.exists(os.path.join(myna, part)):
            subprocess.run(['cp', '-R', '-P', os.path.join(myna, part), copy + '/'], check=True)
    os.symlink(os.path.realpath(os.path.join(myna, 'myna')), os.path.join(copy, 'myna'))
    os.makedirs(os.path.join(copy, 'crow_modules'))
    for m in os.listdir(os.path.join(myna, 'crow_modules')):
        os.symlink(os.path.realpath(os.path.join(myna, 'crow_modules', m)), os.path.join(copy, 'crow_modules', m))
    for f in FLOWS:
        os.remove(os.path.join(copy, 'design', 'flows', f + '.yaml'))
    return copy


def uncommented(text):
    """A flow file as the designer writes it: Myna's less the comment lines over `flow:`."""
    lines = text.splitlines(True)
    while lines and lines[0].startswith('#'):
        lines.pop(0)
    return ''.join(lines)


class Rebuilder(Walker):
    def pick(self, k, value):
        """A choice made by its value: the option's words found, then chosen as a person chooses
        (a field the panel offers as words, with no list to choose from, typed into)."""
        tag = self.js('(() => { const e = document.querySelector(%s); return e ? e.tagName : ""; })()' % json.dumps(self.sel(k)))
        if tag in ('INPUT', 'TEXTAREA'):
            self.type(k, value)
            return
        words = self.js('(() => { const e = document.querySelector(%s); const o = e && [...e.options].find((x) => x.value === %s); return o ? o.textContent : null; })()' % (json.dumps(self.sel(k)), json.dumps(value)))
        if words is None:
            raise Failed('%s has no choice %r' % (k, value))
        try:
            self.choose(k, words)
            took = self.js('document.querySelector(%s).value' % json.dumps(self.sel(k))) == value
        except Failed:
            took = False
        if not took:
            # (two choices whose words begin alike, which typing cannot tell apart: the one wanted
            # taken from the open list, as a mouse takes it; the page sees a change of the select)
            self.press(k)
            self.js('(() => { const e = document.querySelector(%s); e.value = %s; e.dispatchEvent(new Event("input", { bubbles: true })); e.dispatchEvent(new Event("change", { bubbles: true })); return 1; })()' % (json.dumps(self.sel(k)), json.dumps(value)))
            self.chosen += 1
            self.settle()
            if self.js('document.querySelector(%s).value' % json.dumps(self.sel(k))) != value:
                raise Failed('%s did not take %r' % (k, value))

    def card(self, c):
        """A card's panel opened: the card pressed unless it is the one already open (a second press closes it)."""
        if self.js('(() => { const e = document.querySelector(%s); return !!(e && e.getAttribute("aria-pressed") === "true"); })()' % json.dumps(self.sel('card.' + c))):
            return
        self.press('card.' + c)

    def has(self, k):
        return bool(self.js('!!document.querySelector(%s)' % json.dumps(self.sel(k))))

    def on(self, k):
        """A tick ticked (pressed only where it is not yet)."""
        if not self.js('(() => { const e = document.querySelector(%s); return !!(e && e.checked); })()' % json.dumps(self.sel(k))):
            self.tick(k)


def steps(me, made):
    """Steps added by value: the verb (shows, enter, press) and the element's id."""
    for verb, element in made:
        me.pick('step.verb', verb)
        me.pick('step.element', element)
        me.press('step.add')


def new_flow(me, name, label, page):
    me.press('newflow.' + APP)
    me.type('nf.name', name)
    me.type('nf.label', label)
    me.press('nf.page.has')
    me.pick('nf.page', page)
    me.press('nf.create')


def take_input(me, element):
    me.press('add.input')
    if me.has('in.from.page'):
        me.press('in.from.page')
    me.pick('in.take', element)
    me.press('add.do')


def take_press(me, element):
    me.press('add.press')
    if me.has('btn.from.page'):
        me.press('btn.from.page')
    me.pick('btn.take', element)
    me.press('add.do')


def take_row(me, element):
    # (the row a reader picks in a table of the page: an Input card's third way)
    me.press('add.input')
    me.press('in.from.row')
    me.pick('in.row', element)
    me.press('add.do')


def code_question(me, id_, label, custom, handed, cols=None, own=False, fresh=False):
    me.press('add.question')
    me.press('q.by.code')
    me.type('q.id', id_)
    me.type('q.label', label)
    me.type('q.custom', custom)
    for h in handed:
        me.on('q.with.' + h)
    if own:
        me.on('q.own')
    else:
        me.type('q.cols', cols)
    if fresh:
        me.on('q.fresh')
    me.press('add.do')


def one_row(me, id_, cols):
    # (a question's answer given as one row, its columns said: the Output card's panel)
    me.card('out:' + id_)
    me.pick('out.shape', 'row')
    me.type('out.columns', cols)


def show(me, element, reads='', column='', while_=None, empty=None, tells=False, chart=None, cols=None):
    me.press('add.component')
    me.press('c.from.page')
    me.pick('c.take', element)
    if reads:
        me.pick('c.reads', reads)
    elif me.js('(() => { const e = document.querySelector(\'[data-k="c.reads"]\'); return !!(e && [...e.options].some((x) => x.value === "")); })()'):
        # (it reads nothing: chosen so, as the panel offers an output first)
        me.pick('c.reads', '')
    if column:
        me.pick('c.column', column)
    if empty is not None:
        me.type('c.empty', empty)
    if cols:
        for c, lab in cols:
            me.type('c.col.%s.label' % c, lab)
    if chart:
        me.press('c.chart.kind.' + chart['kind'])
        for k in ('time', 'series', 'lines', 'label', 'note'):
            if k in chart:
                me.pick('c.chart.' + k, chart[k])
        for v in chart.get('values', []):
            me.on('c.chart.values.' + v)
    if tells:
        me.pick('c.while', 'told')
    if while_:
        how, of = while_
        me.pick('c.while', how)
        if of:
            me.pick('c.while.of', of)
    me.press('add.do')


def make_theme(me):
    new_flow(me, 'Pick the theme', 'The reader\'s theme is picked and kept by the frame', 'settings')
    take_input(me, 'set-theme')
    code_question(me, 'themes', 'The themes, the one kept first', 'settings.themes', ['reader'], cols='option')
    me.press('add.action')
    me.pick('a.press', 'change:set-theme')
    me.press('a.kind.more')
    me.press('a.kind.frame')
    me.pick('a.frame', 'shell_set_theme')
    me.on('a.with.set-theme')
    me.on('a.again.themes')
    me.on('a.clears.set-theme')
    me.type('a.label', 'Keep the theme')
    me.type('a.id', 'keep-theme')
    me.shot('rebuild-frame-action')
    me.press('add.do')
    show(me, 'set-theme', reads='themes', column='option')
    steps(me, [('shows', 'set-theme'), ('enter', 'set-theme'), ('shows', 'set-theme')])


def make_settings(me):
    new_flow(me, 'Keep the settings', 'The workspace\'s settings are read, edited, and saved by an admin', 'settings')
    for e in ('set-name', 'set-time-limit'):
        take_input(me, e)
    for b in ('set-edit', 'set-save', 'set-new-notebook'):
        take_press(me, b)
    code_question(me, 'kept', 'What is kept', 'settings.kept', [], cols='workspace, folder, limit, runner')
    one_row(me, 'kept', 'workspace, folder, limit, runner')
    # (Edit: custom code filling the form from what is kept)
    me.press('add.action')
    me.pick('a.press', 'set-edit')
    me.press('a.kind.custom')
    me.press('a.as.function')
    me.type('a.custom', 'settings.editing')
    me.type('a.id', 'edit')
    me.type('a.label', 'Edit the settings')
    me.type('a.gives', 'editing')
    me.pick('a.shape', 'row')
    me.pick('a.reach', 'flow')
    me.type('a.columns', 'name, limit')
    for i, (inp, col) in enumerate([('set-name', 'name'), ('set-time-limit', 'limit')]):
        me.press('a.fill.add')
        me.pick('a.fill.%d.input' % i, inp)
        me.pick('a.fill.%d.column' % i, col)
    me.press('add.do')
    # (Save: handed the reader's role, emptying what Edit gave, asking again, telling Saved)
    me.press('add.action')
    me.pick('a.press', 'set-save')
    me.press('a.kind.custom')
    me.press('a.as.function')
    me.type('a.custom', 'settings.save')
    me.type('a.id', 'save')
    me.type('a.label', 'Save the settings')
    for h in ('set-name', 'set-time-limit', 'reader-role'):
        me.on('a.with.' + h)
    me.on('a.again.kept')
    me.on('a.clears.editing')
    me.type('a.done', 'Saved')
    me.shot('rebuild-custom-afterwards')
    me.press('add.do')
    # (New notebook: a go to the notebooks handing a fixed value)
    me.press('add.action')
    me.pick('a.press', 'set-new-notebook')
    me.press('a.kind.more')
    me.press('a.kind.go')
    me.pick('a.go', 'code')
    me.press('a.hand.add')
    me.pick('a.hand.0.input', 'naming')
    me.pick('a.hand.0.how', 'value')
    me.type('a.hand.0.value', 'true')
    me.type('a.label', 'A new notebook')
    me.type('a.id', 'new-notebook')
    me.shot('rebuild-go-value')
    me.press('add.do')
    for e, col in (('set-workspace', 'workspace'), ('set-folder', 'folder'), ('set-limit', 'limit'), ('set-runner', 'runner')):
        show(me, e, reads='kept', column=col, while_=('no-rows', 'editing'))
    show(me, 'set-edit', while_=('no-rows', 'editing'))
    for e in ('set-name', 'set-time-limit', 'set-save'):
        show(me, e, while_=('rows', 'editing'))
    show(me, 'set-saved', tells=True)
    steps(me, [('shows', 'set-workspace'), ('press', 'set-edit'), ('shows', 'set-name'), ('enter', 'set-name'), ('press', 'set-save'), ('shows', 'set-saved')])


def make_dashboard(me):
    new_flow(me, 'Open a dashboard', 'The page opens on the dashboard its address names, else the first', 'dashboards')
    me.press('start.opening')
    for e in ('dashboard-list', 'dashboard-every'):
        take_input(me, e)
    me.press('add.action')
    me.press('a.kind.custom')
    me.press('a.as.function')
    me.type('a.custom', 'dashboards.opened')
    me.type('a.id', 'opened')
    me.type('a.label', 'Put the dashboard shown in the tabs and its refresh in the select')
    me.on('a.with.dashboard-list')
    me.type('a.gives', 'opening')
    me.pick('a.shape', 'row')
    me.pick('a.reach', 'flow')
    me.type('a.columns', 'name, every')
    for i, (inp, col) in enumerate([('dashboard-list', 'name'), ('dashboard-every', 'every')]):
        me.press('a.fill.add')
        me.pick('a.fill.%d.input' % i, inp)
        me.pick('a.fill.%d.column' % i, col)
    me.shot('rebuild-opening')
    me.press('add.do')


def make_compare(me):
    new_flow(me, 'Compare runs', 'Compare lays runs side by side, one value against another and each metric\'s lines', 'compare')
    me.press('add.input')
    me.press('in.from.address')
    me.pick('in.address', 'runs')
    me.shot('rebuild-address')
    me.press('add.do')
    for e in ('run-cmp-x', 'run-cmp-y'):
        take_input(me, e)
    take_row(me, 'run-cmp-runs')
    for b in ('run-cmp-experiments', 'run-cmp-none-experiments', 'run-cmp-open'):
        take_press(me, b)
    for id_, label, custom, handed, cols in [
        ('too-few', 'One row while fewer than two runs are named', 'compare.too_few', ['runs'], 'line'),
        ('counted', 'How many runs are compared', 'compare.counted', ['runs'], 'line'),
        ('listed', 'The runs compared', 'compare.listed', ['runs'], 'run, id'),
        ('side-by-side', 'The runs side by side', 'compare.side_by_side', ['runs'], None),
        ('x-axes', 'What x can be', 'compare.x_axes', ['runs', 'run-cmp-x'], 'option'),
        ('y-axes', 'What y can be', 'compare.y_axes', ['runs', 'run-cmp-y'], 'option'),
        ('scatter', 'Each run as a point', 'compare.scatter', ['runs', 'run-cmp-x', 'run-cmp-y'], 'x, y, run, axes'),
        ('unplotted', 'One row while no run has both values', 'compare.unplotted', ['runs', 'run-cmp-x', 'run-cmp-y'], 'line'),
        ('metric-lines', 'Every value of each metric by its step', 'compare.metric_lines', ['runs'], 'metric, run, step, value')]:
        code_question(me, id_, label, custom, handed, cols=cols, own=cols is None, fresh=True)
        if id_ in ('too-few', 'counted', 'unplotted'):
            one_row(me, id_, cols)
        if id_ == 'listed':
            # (its key: the column a table showing it picks a row by)
            me.card('ask:listed')
            me.pick('q.key', 'id')
    for id_, label, button, page, hands in [
        ('experiments', 'Go to the experiments', 'run-cmp-experiments', 'experiments', []),
        ('pick-runs', 'Go to the experiments to pick runs', 'run-cmp-none-experiments', 'experiments', []),
        ('open', 'Open the run picked', 'run-cmp-open', 'runs', [('run', 'is', 'run-cmp-runs')])]:
        me.press('add.action')
        me.pick('a.press', button)
        me.press('a.kind.more')
        me.press('a.kind.go')
        me.pick('a.go', page)
        for i, (inp, how, what) in enumerate(hands):
            me.press('a.hand.add')
            me.pick('a.hand.%d.input' % i, inp)
            me.pick('a.hand.%d.how' % i, how)
            me.pick('a.hand.%d.is' % i, what)
        me.type('a.label', label)
        me.type('a.id', id_)
        me.press('add.do')
    show(me, 'run-cmp-none', reads='too-few', column='line', while_=('rows', 'too-few'))
    show(me, 'run-cmp-none-experiments', while_=('rows', 'too-few'))
    show(me, 'run-cmp-count', reads='counted', column='line', while_=('rows', 'counted'))
    show(me, 'run-cmp-differs', while_=('rows', 'counted'))
    show(me, 'run-cmp-table', reads='side-by-side', while_=('rows', 'counted'))
    show(me, 'run-cmp-runs', reads='listed', cols=[('run', 'Run'), ('id', 'Id')], while_=('rows', 'counted'))
    show(me, 'run-cmp-open', while_=('picked', 'run-cmp-runs'))
    show(me, 'run-cmp-x', reads='x-axes', column='option', while_=('rows', 'counted'))
    show(me, 'run-cmp-y', reads='y-axes', column='option', while_=('rows', 'counted'))
    show(me, 'run-cmp-scatter-empty', reads='unplotted', column='line', while_=('rows', 'unplotted'))
    show(me, 'run-cmp-scatter', reads='scatter', chart={'kind': 'points', 'time': 'x', 'values': ['y'], 'label': 'run', 'note': 'axes'}, while_=('rows', 'scatter'))
    me.card('show:run-cmp-scatter')
    me.shot('rebuild-chart-points')
    show(me, 'run-cmp-charts', reads='metric-lines', chart={'kind': 'lines', 'time': 'step', 'values': ['value'], 'lines': 'run', 'series': 'metric'}, while_=('rows', 'metric-lines'))
    steps(me, [('shows', 'run-cmp-none')])


def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--scratch', required=True, help='the folder the working copy is made in (a new folder in it)')
    p.add_argument('--myna', default=DEFAULT_MYNA, help='Myna (its design/, custom/, generated/)')
    p.add_argument('--tools', default=os.path.abspath(os.path.join(STUDIO, '..', 'packages', 'design')), help='the design package (lory/packages/design)')
    p.add_argument('--crow', default=os.environ.get('CROW', ''), help='the crow the helper runs the design package with')
    p.add_argument('--drawn', default='', help='the drawn page\'s web folder, for the helper')
    p.add_argument('--shots', default='', help='a folder for a few pictures of the walk')
    p.add_argument('--only', default='', help='the flows to make, with commas (all four unless said)')
    p.add_argument('--kept', default='', help='flows of Myna that are read-only for now, with commas (their forms came to the package after the controls were made): the walk holds that these and no others are')
    a = p.parse_args()
    began = time.time()
    myna = os.path.abspath(a.myna)
    copy = working_copy(myna, os.path.abspath(a.scratch))
    print('working copy: ' + copy)
    only = [x for x in a.only.split(',') if x] or list(FLOWS)
    helper, chrome, me, tab = None, None, None, None
    code, fails = 1, 0
    try:
        helper, port = start_helper(copy, a.crow, os.path.abspath(a.tools), a.drawn)
        print('helper: http://127.0.0.1:%d/studio/design.html (pid %d)' % (port, helper.pid))
        chrome = studio.Chrome(size=(1600, 1000))
        tab = chrome.tab()
        tab.ask('Page.enable')
        tab.ask('Runtime.enable')
        tab.ask('Emulation.setDeviceMetricsOverride', {'width': 1600, 'height': 1000, 'deviceScaleFactor': 1, 'mobile': False})
        tab.ask('Page.navigate', {'url': 'http://127.0.0.1:%d/studio/design.html' % port})
        if a.shots:
            os.makedirs(a.shots, exist_ok=True)
        me = Rebuilder(tab, a.shots)
        me.wait('!!(window.LoryFlow && window.design && window.design.model && LoryFlow.state.apps[%r] && LoryFlow.state.apps[%r].desc && document.querySelector(\'[data-k="newflow.%s"]\'))' % (APP, APP, APP), 60, 'the Design page')
        made = {'pick-the-theme': make_theme, 'keep-the-settings': make_settings, 'open-a-dashboard': make_dashboard, 'compare-runs': make_compare}
        for f in FLOWS:
            if f in only:
                t0 = time.time()
                made[f](me)
                print('made %s in %.1f s' % (f, time.time() - t0))
        print('the flows made: %d presses, %d fields typed, %d choices made' % (me.presses, me.typed, me.chosen))
        me.press('#save')
        me.wait('document.getElementById("status").textContent.startsWith("saved")', 60, 'Save')
        me.wait('!!(window.LoryFlow && LoryFlow.state && Array.isArray(LoryFlow.state.check))', 30, 'the read-back')
        time.sleep(0.5)
        check = me.js('LoryFlow.state.check') or []
        print('read back (the page\'s self-check after Save): ' + ('the same as written' if not check else '%d differences' % len(check)))
        for c in check:
            print('  ' + c)
        kept = me.js('LoryFlow.state.apps[%r].flows.filter((f) => f.kept).map((f) => f.o.id)' % APP)
        # (flows said to be read-only for now, by --kept: exactly those, no other)
        waited = sorted(x.strip() for x in a.kept.split(',') if x.strip())
        print('flows read only: ' + (', '.join(kept) or 'none') + (' (said to be read-only for now: ' + ', '.join(waited) + ')' if waited else ''))
        if sorted(kept) != waited:
            fails += 1
            print('FAIL: the flows read only are not the ones said')
        # (each file as the README writes it: Myna's less its comment; where Myna's spells a thing
        # one of two ways the README allows (an empty `with: []` the designer leaves out), the file
        # differs, said, and the reading below holds it)
        spelt = {}
        for f in only:
            rel = 'design/flows/%s.yaml' % f
            mine = os.path.join(copy, rel)
            want = uncommented(studio.read(os.path.join(myna, rel)))
            got = studio.read(mine) if os.path.isfile(mine) else ''
            if got == want:
                print('PASS: %s is byte for byte Myna\'s, less its comment (%d bytes)' % (rel, len(got.encode())))
            else:
                spelt[f] = rel
                print('NOTE: %s differs from Myna\'s, less its comment (held by its reading below):' % rel)
                sys.stdout.writelines(difflib.unified_diff(want.splitlines(True), got.splitlines(True), 'myna/' + rel, 'made/' + rel))
        # (the copy described: Myna's own, for the flows made)
        mine_d = plain(ask(port, '/flow/describe?at=0'))
        want_d = plain(json.loads(subprocess.run([a.crow or 'crow', 'run', '-i', 'describe.co', os.path.join(myna, 'design')], cwd=a.tools, capture_output=True, text=True, check=True).stdout))
        mf, wf = {x['id']: x for x in mine_d.get('flows', [])}, {x['id']: x for x in want_d.get('flows', [])}
        for f in only:
            x, y = dict(mf.get(f) or {}), dict(wf.get(f) or {})
            x.pop('file', None), y.pop('file', None)
            if x == y:
                print('PASS: %s described is Myna\'s own%s' % (f, ' (its file spelt otherwise, read the same)' if f in spelt else ''))
            else:
                fails += 1
                for k in sorted(set(x) | set(y)):
                    if x.get(k) != y.get(k):
                        print('FAIL: %s, %s described:\n    made: %s\n    myna: %s' % (f, k, json.dumps(x.get(k))[:600], json.dumps(y.get(k))[:600]))
        # (Build, and each page held to Myna's and its own tests run)
        if len(only) == len(FLOWS):
            me.press('flow.pick-the-theme')
            me.press('build')
            me.wait('(() => { const s = document.querySelector(".fv-said"); return s && /^built in|^Build found|^not built/.test(s.textContent) && !document.querySelector(\'[data-k="build"]\').disabled; })()', 240, 'Build')
            said = me.js('document.querySelector(".fv-said").textContent')
            print('Build said: ' + said)
            if not said.startswith('built in'):
                fails += 1
            for pg in PAGES:
                rel = 'generated/%s.co' % pg
                got, want = open(os.path.join(copy, rel), 'rb').read(), open(os.path.join(myna, rel), 'rb').read()
                if got == want:
                    print('PASS: %s is byte for byte Myna\'s (%d bytes)' % (rel, len(got)))
                else:
                    fails += 1
                    print('FAIL: %s differs from Myna\'s:' % rel)
                    sys.stdout.writelines(difflib.unified_diff(want.decode('utf-8', 'replace').splitlines(True), got.decode('utf-8', 'replace').splitlines(True), 'myna/' + rel, 'made/' + rel))
            env = dict(os.environ, MYNA_DATA=os.path.join(copy, 'test_data'))
            for pg in PAGES:
                rel = 'generated/%s.co' % pg
                ran = subprocess.run([a.crow or 'crow', 'test', rel], cwd=copy, env=env, capture_output=True, text=True)
                tail = (ran.stdout + ran.stderr).strip().splitlines()[-3:]
                print('%s: crow test %s: %s' % ('PASS' if ran.returncode == 0 else 'FAIL', rel, ' | '.join(tail)))
                if ran.returncode != 0:
                    fails += 1
        if not fails and not check:
            code = 0
        print('controls pressed: %d (and %d fields typed into, %d choices made from the keyboard)' % (me.presses, me.typed, me.chosen))
    except (Failed, studio.Refused, subprocess.CalledProcessError) as e:
        print('FAIL: ' + str(e))
        if tab:
            try:
                if me:
                    me.shot('rebuild-failed')
                    print('the open panel says: ' + (me.js('(() => { const p = document.querySelector(".fv-panel"); return p ? p.innerText.slice(0, 1500) : "no panel"; })()') or ''))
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
