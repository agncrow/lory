"""The designer's tables walk: the Data page's Build, a table's Remove and its
Rename, on a working copy of the kit sample, by the page's own controls.

    python3 -I tests/designer_tables_walk.py --scratch FOLDER [--crow CROW] [--sample KIT-SAMPLE] [--shots FOLDER]

1. A working copy of the kit sample is made in a new folder under FOLDER
   (`cp -R -P`, without generated/, imports/, scheduled/, schedules.json,
   myna_data/, data/ and .crow/), and a helper of its own (studio.py serve, a
   free port) started with its design, the Design page opened in a headless
   Chrome.
2. Build from the Data page: its Build pressed, and the page says it built.
   The programs it writes (generated/*.co, imports/*.co, main.co,
   schedules.json) are the sample's byte for byte.
3. The table things (read by flows, filled by a flow) is asked to be removed:
   refused, the refusal naming the flows that read it; asked to be renamed:
   refused the same way. Nothing is marked changed.
4. A new table spare (one column, name) is made and saved, renamed spares
   (data.yaml says spares, and no spare), then removed: data.yaml is again
   byte for byte as it was read.
5. The helper and Chrome are stopped; the copy is kept, and its place said.

Standard library only; the person at the page is designer_walk.py's.
"""
import argparse
import difflib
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
from designer_walk import Failed, Person, start_helper, stop_helper  # noqa: E402

DEFAULT_SAMPLE = os.path.abspath(os.path.join(STUDIO, '..', 'packages', 'kit', 'sample'))
LEFT_OUT = ('generated', 'imports', 'scheduled', 'schedules.json', 'myna_data', 'data', '.crow', '.crow_build', '.preview.log')
APP = 'kit-sample'


def working_copy(sample, scratch):
    into = tempfile.mkdtemp(prefix='designer-tables-walk-', dir=scratch)
    copy = os.path.join(into, 'sample')
    os.makedirs(copy)
    for name in sorted(os.listdir(sample)):
        if name not in LEFT_OUT:
            subprocess.run(['cp', '-R', '-P', os.path.join(sample, name), copy + '/'], check=True)
    return copy


def saved(me):
    me.press('#save')
    me.wait('document.getElementById("status").textContent.startsWith("saved")', 60, 'Save')
    me.wait('!!(window.LoryFlow && LoryFlow.state && Array.isArray(LoryFlow.state.check))', 30, 'the read-back')
    time.sleep(0.5)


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
    data_yaml = os.path.join(copy, 'design', 'data.yaml')
    first = open(data_yaml, 'rb').read()
    helper, chrome, tab, me = None, None, None, None
    code, fails = 1, 0
    try:
        helper, port = start_helper(copy, a.crow, a.tools, a.drawn)
        print('helper: http://127.0.0.1:%d/studio/design.html (pid %d)' % (port, helper.pid))
        chrome = studio.Chrome(size=(1600, 1000))
        tab = chrome.tab()
        tab.ask('Page.enable')
        tab.ask('Runtime.enable')
        tab.ask('Emulation.setDeviceMetricsOverride', {'width': 1600, 'height': 1000, 'deviceScaleFactor': 1, 'mobile': False})
        tab.ask('Page.navigate', {'url': 'http://127.0.0.1:%d/studio/design.html' % port})
        if a.shots:
            os.makedirs(a.shots, exist_ok=True)
        me = Person(tab, a.shots)
        me.wait('!!(window.LoryData && window.design && window.design.model && LoryFlow.state.apps[%r] && LoryFlow.state.apps[%r].desc)' % (APP, APP), 60, 'the Design page')
        me.press('#data')
        me.wait('!document.getElementById("datapage").hidden && !!document.querySelector(\'[data-k="dp.build"]\')', 30, 'the Data page')

        # -- Build, from the Data page --
        me.press('dp.build')
        me.wait('(() => { const s = document.querySelector(\'[data-k="dp.built"]\'), b = document.querySelector(\'[data-k="dp.build"]\'); return s && /^built in|^Build found|^not built/.test(s.textContent) && b && !b.disabled; })()', 240, 'Build from the Data page')
        said = me.js('document.querySelector(\'[data-k="dp.built"]\').textContent')
        print('the Data page said: ' + said)
        me.shot('tables-built')
        if not said.startswith('built in'):
            fails += 1
            print('FAIL: Build from the Data page did not build')
        held = ['main.co', 'schedules.json']
        for folder in ('generated', 'imports'):
            held += [folder + '/' + f for f in sorted(os.listdir(os.path.join(sample, folder))) if f.endswith('.co')]
        same = 0
        for rel in held:
            made, want = os.path.join(copy, rel), os.path.join(sample, rel)
            if not os.path.isfile(made):
                fails += 1
                print('FAIL: no ' + rel + ' was written')
                continue
            got, exp = open(made, 'rb').read(), open(want, 'rb').read()
            if got == exp:
                same += 1
            else:
                fails += 1
                print('FAIL: %s differs from the sample\'s:' % rel)
                sys.stdout.writelines(difflib.unified_diff(exp.decode('utf-8', 'replace').splitlines(True), got.decode('utf-8', 'replace').splitlines(True), 'sample/' + rel, 'made/' + rel))
        print('%s: Build from the Data page wrote %d of %d programs byte for byte the sample\'s' % ('PASS' if same == len(held) else 'FAIL', same, len(held)))

        # -- a table read by flows: Remove and Rename refused, saying which --
        me.press('dp.table.things')
        me.press('dp.remove')
        me.press('dp.remove.yes')
        me.wait('!!document.querySelector(\'[data-k="dp.refused"]\')', 10, 'the refusal')
        no = me.js('document.querySelector(\'[data-k="dp.refused"]\').textContent')
        print('Remove of things: ' + no)
        me.shot('tables-remove-refused')
        # (its readers as the reader says them: a flow asking a query over it, or acting on it)
        readers = me.js('LoryFlow.state.apps[%r].desc.flows.filter((f) => (f.asks || []).some((q) => q.table === "things") || (f.does || []).some((x) => x.table === "things")).map((f) => f.id)' % APP)
        if not no.startswith('Not removed: things is') or not all(r in no for r in readers):
            fails += 1
            print('FAIL: the refusal does not name every reader (%s)' % ', '.join(readers))
        else:
            print('PASS: Remove of things is refused, naming its readers (%s)' % ', '.join(readers))
        me.press('dp.rename')
        me.type('dp.rename.name', 'goods')
        me.press('dp.rename.ok')
        me.wait('!!document.querySelector(\'[data-k="dp.refused"]\')', 10, 'the refusal')
        no = me.js('document.querySelector(\'[data-k="dp.refused"]\').textContent')
        print('Rename of things: ' + no)
        if not no.startswith('Not renamed: things is') or not all(r in no for r in readers):
            fails += 1
            print('FAIL: the rename\'s refusal does not name every reader')
        else:
            print('PASS: Rename of things is refused the same way')
        dirty = me.js('[...st.dirty]')
        if dirty:
            fails += 1
            print('FAIL: a refusal marked changed: ' + ', '.join(dirty))

        # -- a table nothing reads: made, renamed, removed --
        me.press('dp.new-table')
        me.type('dp.new-name', 'spare')
        me.press('dp.new-ok')
        me.press('dp.add-column')
        me.type('dp.col.0.id', 'name')
        me.choose('dp.col.0.kind', 'Text')
        me.tick('dp.col.0.key')
        saved(me)
        made = studio.read(data_yaml)
        print('data.yaml gained spare: %s' % ('- id: spare' in made))
        me.press('dp.table.spare')
        me.press('dp.rename')
        me.type('dp.rename.name', 'spares')
        me.press('dp.rename.ok')
        me.shot('tables-renamed')
        saved(me)
        made = studio.read(data_yaml)
        if '- id: spares' in made and '- id: spare\n' not in made:
            print('PASS: spare renamed spares in data.yaml')
        else:
            fails += 1
            print('FAIL: data.yaml after the rename: ' + made[-400:])
        me.press('dp.table.spares')
        me.press('dp.remove')
        me.shot('tables-remove-asked')
        me.press('dp.remove.yes')
        saved(me)
        if open(data_yaml, 'rb').read() == first:
            print('PASS: spares removed, and data.yaml is byte for byte as it was read')
        else:
            fails += 1
            print('FAIL: data.yaml after the remove differs:')
            sys.stdout.writelines(difflib.unified_diff(first.decode().splitlines(True), studio.read(data_yaml).splitlines(True), 'read', 'saved'))
        check = me.js('LoryFlow.state.check') or []
        print('read back (the page\'s self-check after Save): ' + ('the same as written' if not check else '%d differences' % len(check)))
        for c in check:
            print('  ' + c)
        if not fails and not check:
            code = 0
        print('controls pressed: %d (and %d fields typed into, %d choices made from the keyboard)' % (me.presses, me.typed, me.chosen))
    except (Failed, studio.Refused, subprocess.CalledProcessError) as e:
        print('FAIL: ' + str(e))
        if tab:
            try:
                if me:
                    me.shot('tables-failed')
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
