"""The designer's timer walk: the kit sample's Clock page and its three
flows (a timer, a schedule, and the table the schedule writes) built again
in the Design page by its own controls, then built, and held to the page
Build must write.

    python3 -I tests/designer_timer_walk.py --scratch FOLDER [--crow CROW] [--sample KIT-SAMPLE] [--shots FOLDER]

1. A working copy of the kit sample is made in a new folder under FOLDER
   (`cp -R -P`, without generated/, scheduled/, schedules.json,
   myna_data/ and .crow/). In the copy the Clock page and its flows are
   taken out of the definition (pages/clock.yaml, flows/count-up.yaml,
   flows/day-totals.yaml, flows/sum-up-things.yaml, the page in app.yaml,
   clock-on in samples/inputs.yaml); data.yaml, the tables' sample rows and
   custom/totals.co stay.
2. A helper of its own (studio.py serve, a free port) is started with the
   copy's design, the Design page opened in a headless Chrome, and the
   three flows made again as a person would: presses at the controls'
   places, words typed, choices made from the keyboard. How each starts is
   chosen under It starts (Every so often, On a schedule).
3. Save, then the page's Build; the copy's generated/clock.co is held to
   the sample's generated/clock.co byte for byte, and so are
   scheduled/sum_up_things.co and schedules.json (PASS, or the
   difference). It also says whether the reader reads back what the page
   wrote, and how many controls were pressed.
4. The helper and Chrome are stopped; the copy is kept, and its place said.

Standard library only; the person at the page is designer_walk.py's.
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
from designer_walk import Failed, Person, start_helper, stop_helper, ask  # noqa: E402

DEFAULT_SAMPLE = os.path.abspath(os.path.join(STUDIO, '..', 'packages', 'kit', 'sample'))
APP = 'kit-sample'
GONE = ['pages/clock.yaml', 'flows/count-up.yaml', 'flows/day-totals.yaml', 'flows/sum-up-things.yaml']
HELD = ['generated/clock.co', 'scheduled/sum_up_things.co', 'schedules.json']


def working_copy(sample, scratch):
    into = tempfile.mkdtemp(prefix='designer-timer-walk-', dir=scratch)
    copy = os.path.join(into, 'sample')
    os.makedirs(copy)
    for name in sorted(os.listdir(sample)):
        if name in ('generated', 'scheduled', 'schedules.json', 'myna_data', '.crow', '.crow_build', '.preview.log'):
            continue
        subprocess.run(['cp', '-R', '-P', os.path.join(sample, name), copy + '/'], check=True)
    design = os.path.join(copy, 'design')
    for name in GONE:
        os.remove(os.path.join(design, name))
    # (the Clock page taken out of app.yaml: its three lines under `pages:`)
    lines, out, i = studio.read(os.path.join(design, 'app.yaml')).splitlines(), [], 0
    while i < len(lines):
        if lines[i].strip() == '- id: clock':
            i += 1
            while i < len(lines) and lines[i].startswith('      '):
                i += 1
            continue
        out.append(lines[i])
        i += 1
    with open(os.path.join(design, 'app.yaml'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(out) + '\n')
    inputs = os.path.join(design, 'samples', 'inputs.yaml')
    kept = [l for l in studio.read(inputs).splitlines() if not l.strip().startswith('clock-on:')]
    with open(inputs, 'w', encoding='utf-8') as f:
        f.write('\n'.join(kept) + '\n')
    return copy


def steps(me, made):
    for verb, what in made:
        me.choose('step.verb', verb)
        if verb == 'Wait':
            me.type('step.seconds', what)
        else:
            me.choose('step.element', what)
        me.press('step.add')


def make_flows(me):
    # -- Count up: a timer, every second while Counting is on, at most five runs --
    me.press('newflow.' + APP)
    me.type('nf.name', 'Count up')
    me.type('nf.label', 'The ticks count up while Counting is on, at most five')
    me.press('nf.page.new')
    me.type('nf.plabel', 'Clock')
    me.type('nf.pid', 'clock')
    me.type('nf.route', '/clock')
    me.type('nf.slabel', 'Every second')
    me.type('nf.sid', 'clock-timer')
    me.press('nf.create')
    me.press('add.input')
    me.type('in.label', 'Counting')
    me.type('in.id', 'clock-on')
    me.choose('in.kind', 'Yes or no')
    me.type('in.test', 'true')
    me.press('add.do')
    me.press('start.every')
    me.type('start.seconds', '1')
    me.choose('start.while', 'Counting is on')
    me.type('start.at_most', '5')
    me.shot('timer-walk-starts')
    me.press('add.action')
    me.press('a.kind.more')
    me.press('a.kind.set')
    me.type('a.set', 'ticks')
    me.press('a.set.how.count')
    me.type('a.set.from', '0')
    me.type('a.set.by', '1')
    me.type('a.id', 'tick')
    me.press('add.do')
    me.press('add.question')
    me.type('q.id', 'counted-things')
    me.choose('q.table', 'things')
    me.choose('q.rows', 'The latest of each key')
    for c in ('name', 'count'):
        me.tick('q.col.' + c)
    me.press('q.sort.add')
    me.choose('q.sort.0.column', 'id')
    me.press('add.do')
    me.press('add.action')
    me.press('a.kind.more')
    me.press('a.kind.again')
    # (the questions of the page over the table a new action would write are ticked already)
    if not me.js('document.querySelector(\'[data-k="a.again.counted-things"]\').checked'):
        me.tick('a.again.counted-things')
    me.type('a.id', 'recount')
    me.press('add.do')
    if me.js('!!document.querySelector(".fv-panel .fv-fault") && document.querySelector(".fv-panel .fv-fault").textContent'):
        raise Failed('the action was not added: ' + me.js('document.querySelector(".fv-panel .fv-fault").textContent'))
    me.press('add.component')
    me.choose('c.reads', 'ticks')
    me.press('c.kind.stat')
    me.type('c.label', 'Ticks')
    me.type('c.id', 'clock-ticks')
    me.press('add.do')
    me.press('add.component')
    me.choose('c.reads', 'counted-things')
    me.press('c.kind.table')
    me.type('c.label', 'Things counted')
    me.type('c.id', 'clock-things')
    me.choose('c.section', 'A new section')
    me.type('c.section.label', 'Things counted')
    me.type('c.section.id', 'clock-counted')
    me.type('c.col.name.label', 'Name')
    me.type('c.col.count.label', 'Count')
    me.press('add.do')
    steps(me, [('Type into', 'Counting (clock-on)'), ('Wait', '3'), ('See change', 'Ticks (clock-ticks)'), ('Wait', '4'), ('See change', 'Ticks (clock-ticks)'), ('Wait', '3'), ('See stay', 'Ticks (clock-ticks)')])
    me.shot('timer-walk-count-up')

    # -- Day totals: the table the schedule writes, asked as the page opens --
    me.press('newflow.' + APP)
    me.type('nf.name', 'Day totals')
    me.type('nf.label', 'The day\'s totals, newest first')
    me.press('nf.page.has')
    me.choose('nf.page', 'Clock')
    me.choose('nf.section', 'A new section')
    me.type('nf.slabel', 'Day totals')
    me.type('nf.sid', 'clock-day')
    me.press('nf.create')
    me.press('add.question')
    me.type('q.id', 'totals')
    me.choose('q.table', 'thing_totals')
    for c in ('day', 'things', 'total'):
        me.tick('q.col.' + c)
    me.press('q.sort.add')
    me.choose('q.sort.0.column', 'day')
    me.type('q.limit', '10')
    me.press('add.do')
    me.press('add.component')
    me.choose('c.reads', 'totals')
    me.press('c.kind.table')
    me.type('c.label', 'Day totals')
    me.type('c.id', 'clock-totals')
    me.type('c.empty', 'No totals yet')
    for c, label in [('day', 'Day'), ('things', 'Things'), ('total', 'Total')]:
        me.type('c.col.%s.label' % c, label)
    me.press('add.do')
    steps(me, [('See', 'Day totals (clock-totals)')])

    # -- Sum up things: a schedule, each market day at 16:05 New York time --
    me.press('newflow.' + APP)
    me.type('nf.name', 'Sum up things')
    me.type('nf.label', 'The things are summed up each market day')
    me.press('nf.page.has')
    me.choose('nf.page', 'Clock')
    me.press('nf.create')
    me.press('start.schedule')
    me.choose('start.days', 'Market days')
    me.type('start.at', '16:05')
    me.type('start.zone', 'America/New_York')
    me.press('add.action')
    me.press('a.kind.custom')
    me.type('a.custom', 'totals.sum_up')
    me.type('a.id', 'sum-up')
    me.choose('a.writes', 'thing_totals')
    me.press('add.do')
    me.shot('timer-walk-schedule')


def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--scratch', required=True, help='the folder the working copy is made in (a new folder in it)')
    p.add_argument('--sample', default=DEFAULT_SAMPLE, help='the kit sample (lory/packages/kit/sample)')
    p.add_argument('--tools', default=os.path.abspath(os.path.join(STUDIO, '..', 'packages', 'design')), help='the design package (lory/packages/design)')
    p.add_argument('--crow', default=os.environ.get('CROW', ''), help='the crow the helper runs the design package with')
    p.add_argument('--drawn', default='', help='the drawn page\'s web folder, for the helper')
    p.add_argument('--shots', default='', help='a folder for a few pictures of the walk')
    a = p.parse_args()
    began = time.time()
    sample = os.path.abspath(a.sample)
    copy = working_copy(sample, os.path.abspath(a.scratch))
    print('working copy: ' + copy)
    helper, chrome, tab = None, None, None
    code = 1
    try:
        helper, port = start_helper(copy, a.crow, a.tools, a.drawn)
        print('helper: http://127.0.0.1:%d/studio/design.html (pid %d)' % (port, helper.pid))
        before = ask(port, '/flow/describe?at=0')
        left = [f['id'] for f in before.get('flows', []) if f.get('page') == 'clock']
        if left:
            raise Failed('the copy still has flows on the Clock page: %s' % left)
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
        print('the flows made in %.1f s: %d presses, %d fields typed, %d choices made' % (time.time() - building, me.presses, me.typed, me.chosen))
        me.press('#save')
        me.wait('document.getElementById("status").textContent.startsWith("saved")', 60, 'Save')
        me.press('build')
        me.wait('(() => { const s = document.querySelector(".fv-said"); return s && /^built in|^Build found|^not built/.test(s.textContent) && !document.querySelector(\'[data-k="build"]\').disabled; })()', 180, 'Build')
        print('the page said: ' + me.js('document.querySelector(".fv-said").textContent'))
        for line in tab.said():
            print('  the page logged: ' + line[:300])
        check = me.js('LoryFlow.state.check')
        print('read back (the page\'s self-check after Save): ' + ('the same as written' if not check else '%d differences' % len(check)))
        for c in check:
            print('  ' + c)
        same = 0
        for rel in HELD:
            made, want = os.path.join(copy, rel), os.path.join(sample, rel)
            if not os.path.isfile(made):
                print('FAIL: Build wrote no ' + rel)
                continue
            got, exp = open(made, 'rb').read(), open(want, 'rb').read()
            if got == exp:
                same += 1
                print('PASS: %s is byte for byte the sample\'s (%d bytes)' % (rel, len(got)))
            else:
                print('FAIL: %s differs from the sample\'s:' % rel)
                sys.stdout.writelines(difflib.unified_diff(exp.decode('utf-8', 'replace').splitlines(True), got.decode('utf-8', 'replace').splitlines(True), 'sample/' + rel, 'made/' + rel))
        if same == len(HELD) and not check:
            code = 0
        print('controls pressed: %d (and %d fields typed into, %d choices made from the keyboard)' % (me.presses, me.typed, me.chosen))
    except (Failed, studio.Refused) as e:
        print('FAIL: ' + str(e))
        if tab:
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
