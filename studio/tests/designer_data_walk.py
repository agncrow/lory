"""The designer's Data walk: the kit sample's stock (a table copied in from a
shop's database each morning) made again in the Design page's Data page by
its own controls, then saved and built, and held to the sample.

    python3 -I tests/designer_data_walk.py --scratch FOLDER [--crow CROW] [--sample KIT-SAMPLE] [--shots FOLDER]

1. A working copy of the kit sample is made in a new folder under FOLDER
   (`cp -R -P`, without generated/, imports/, scheduled/, schedules.json,
   myna_data/, data/ and .crow/). In the copy the stock is taken out of the
   definition: its table, the source stock-db and the import import-stock
   (data.yaml's `sources:` and `imports:`), samples/stock.yaml and
   queries/stock.sql. The other tables, flows and pages stay.
2. A helper of its own (studio.py serve, a free port) is started with the
   copy's design and the Design page opened in a headless Chrome. In the
   Data page, as a person would (presses at the controls' places, words
   typed, choices made from the keyboard): the source made (SQLite, its
   address in KIT_STOCK_DB), the table stock made and its four columns
   added (name the key, and needed), An import chosen to fill it (its
   label, its query opened and typed, its argument shop=Market, every day
   at 07:00 New York time), and its two sample rows edited in.
3. Save, then the page's Build (the Data page shut, a flow opened, its Build). Held: the definition described now is the
   sample's own (every table, source, import and sample row); the query
   written is the sample's byte for byte; and so are the programs Build
   writes (generated/*.co, imports/*.co, main.co, schedules.json). PASS, or
   the difference. Nothing is run against a database: Build writes the
   import's program, and nothing runs it.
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
from designer_walk import Failed, Person, start_helper, stop_helper, ask, plain  # noqa: E402

DEFAULT_SAMPLE = os.path.abspath(os.path.join(STUDIO, '..', 'packages', 'kit', 'sample'))
LEFT_OUT = ('generated', 'imports', 'scheduled', 'schedules.json', 'myna_data', 'data', '.crow', '.crow_build', '.preview.log')
LABEL = 'The stock of a shop is copied in each morning'


def working_copy(sample, scratch):
    into = tempfile.mkdtemp(prefix='designer-data-walk-', dir=scratch)
    copy = os.path.join(into, 'sample')
    os.makedirs(copy)
    for name in sorted(os.listdir(sample)):
        if name in LEFT_OUT:
            continue
        subprocess.run(['cp', '-R', '-P', os.path.join(sample, name), copy + '/'], check=True)
    design = os.path.join(copy, 'design')
    os.remove(os.path.join(design, 'samples', 'stock.yaml'))
    os.remove(os.path.join(copy, 'queries', 'stock.sql'))
    # (data.yaml without the stock: the table's entry and the comment over it, and the
    # top-level sources: and imports: with the comments over them)
    lines, out, i = studio.read(os.path.join(design, 'data.yaml')).splitlines(), [], 0
    while i < len(lines):
        l = lines[i]
        if l.strip() == '- id: stock':
            while out and out[-1].lstrip().startswith('#') and out[-1].startswith('  '):
                out.pop()
            i += 1
            while i < len(lines) and lines[i].startswith('    '):
                i += 1
            continue
        if l in ('sources:', 'imports:'):
            while out and out[-1].startswith('#'):
                out.pop()
            i += 1
            while i < len(lines) and (lines[i].startswith(' ') or not lines[i].strip()):
                i += 1
            continue
        out.append(l)
        i += 1
    while out and out[-1].startswith('#'):
        out.pop()
    with open(os.path.join(design, 'data.yaml'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(out) + '\n')
    return copy


def make_stock(me, query):
    me.press('#data')
    me.wait('!document.getElementById("datapage").hidden && !!document.querySelector(\'[data-k="dp.new-table"]\')', 30, 'the Data page')
    me.shot('data-walk-opened')
    # -- the source: the shop's database, read only, its address in KIT_STOCK_DB --
    me.press('dp.new-source')
    me.type('dp.new-name', 'stock-db')
    me.press('dp.new-ok')
    me.choose('dp.src.kind', 'SQLite')
    me.type('dp.src.env', 'KIT_STOCK_DB')
    # -- the table and its columns --
    me.press('dp.new-table')
    me.type('dp.new-name', 'stock')
    me.press('dp.new-ok')
    for i, (col, kind) in enumerate([('name', 'Text'), ('shop', 'Text'), ('count', 'Whole number'), ('price', 'Money')]):
        me.press('dp.add-column')
        me.type('dp.col.%d.id' % i, col)
        me.choose('dp.col.%d.kind' % i, kind)
    me.tick('dp.col.0.key')
    me.tick('dp.col.0.needed')
    me.shot('data-walk-columns')
    # -- what fills it: an import of the source, each morning --
    me.press('dp.fill.import')
    me.type('dp.im.label', LABEL)
    me.choose('dp.im.source', 'stock-db')
    if me.js('document.querySelector(\'[data-k="dp.im.query"]\').value') != 'queries/stock.sql':
        me.type('dp.im.query', 'queries/stock.sql')
    me.press('dp.im.open')
    me.type('dp.im.sql', query)
    me.press('dp.im.add-arg')
    me.type('dp.im.arg.0.name', 'shop')
    me.type('dp.im.arg.0.default', 'Market')
    me.choose('dp.im.days', 'Day')
    me.type('dp.im.at', '07:00')
    me.type('dp.im.zone', 'America/New_York')
    me.shot('data-walk-import')
    # -- its sample rows --
    me.press('dp.samples.edit')
    for i, row in enumerate([('Kettle', 'Market', '4', '18'), ('Lantern', 'Market', '2', '12.5')]):
        me.press('dp.s.add')
        for col, v in zip(('name', 'shop', 'count', 'price'), row):
            me.type('dp.s.%d.%s' % (i, col), v)
    me.shot('data-walk-samples')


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
    query = studio.read(os.path.join(sample, 'queries', 'stock.sql'))
    helper, chrome, tab = None, None, None
    code = 1
    try:
        helper, port = start_helper(copy, a.crow, a.tools, a.drawn)
        print('helper: http://127.0.0.1:%d/studio/design.html (pid %d)' % (port, helper.pid))
        before = ask(port, '/flow/describe?at=0')
        if any(t['id'] == 'stock' for t in before.get('tables', [])) or before.get('sources') or before.get('imports'):
            raise Failed('the copy still has the stock, its source or its import')
        chrome = studio.Chrome(size=(1600, 1000))
        tab = chrome.tab()
        tab.ask('Page.enable')
        tab.ask('Runtime.enable')
        tab.ask('Emulation.setDeviceMetricsOverride', {'width': 1600, 'height': 1000, 'deviceScaleFactor': 1, 'mobile': False})
        tab.ask('Page.navigate', {'url': 'http://127.0.0.1:%d/studio/design.html' % port})
        if a.shots:
            os.makedirs(a.shots, exist_ok=True)
        me = Person(tab, a.shots)
        me.wait('!!(window.LoryData && window.design && window.design.model && LoryFlow.state.apps["kit-sample"] && LoryFlow.state.apps["kit-sample"].desc)', 60, 'the Design page')
        building = time.time()
        make_stock(me, query)
        print('the stock made in %.1f s: %d presses, %d fields typed, %d choices made' % (time.time() - building, me.presses, me.typed, me.chosen))
        changed = me.js('[...window.design.dirty].sort()')
        print('changed, before Save: ' + ', '.join(changed))
        me.press('#save')
        me.wait('document.getElementById("status").textContent.startsWith("saved")', 60, 'Save')
        me.shot('data-walk-saved')
        # (the reader's word, after Save: the table is said to be filled by the import)
        said = me.js('(() => { const d = LoryFlow.state.apps["kit-sample"].desc, t = (d.tables || []).find((x) => x.id === "stock"); return t ? t.fills.how + " " + t.fills.by : "no stock"; })()')
        print('the reader says stock is filled by: ' + said)
        print('the page\'s problems: ' + (me.js('[...document.querySelectorAll("#problems li")].map((x) => x.textContent).join(" | ")') or 'none'))
        # (Build is a flow's: the Data page shut, a flow of the app opened, its Build pressed)
        me.press('#data')
        me.press('flow.add-thing')
        me.press('build')
        me.wait('(() => { const s = document.querySelector(".fv-said"); return s && /^built in|^Build found|^not built/.test(s.textContent) && !document.querySelector(\'[data-k="build"]\').disabled; })()', 180, 'Build')
        print('the page said: ' + me.js('document.querySelector(".fv-said").textContent'))
        for line in tab.said():
            print('  the page logged: ' + line[:300])
        check = me.js('LoryFlow.state.check') or []
        print('read back (the page\'s self-check after Save): ' + ('the same as written' if not check else '%d differences' % len(check)))
        for c in check:
            print('  ' + c)
        fails = 0
        # (the definition described: the sample's own, but for where it is)
        mine_d = plain(ask(port, '/flow/describe?at=0'))
        want_d = plain(json.loads(subprocess.run([a.crow or 'crow', 'run', '-i', 'describe.co', os.path.join(sample, 'design')], cwd=a.tools, capture_output=True, text=True, check=True).stdout))
        for k in sorted(set(want_d) | set(mine_d)):
            if json.dumps(want_d.get(k), sort_keys=True) != json.dumps(mine_d.get(k), sort_keys=True):
                fails += 1
                print('FAIL: the described %s is not the sample\'s:' % k)
                sys.stdout.writelines(difflib.unified_diff(json.dumps(want_d.get(k), indent=1, sort_keys=True).splitlines(True), json.dumps(mine_d.get(k), indent=1, sort_keys=True).splitlines(True), 'sample', 'made', n=2))
        if not fails:
            print('PASS: the definition described is the sample\'s own (%d tables, %d sources, %d imports, %d sample tables)' % (len(mine_d['tables']), len(mine_d['sources']), len(mine_d['imports']), len(mine_d.get('samples') or [])))
        held = ['queries/stock.sql', 'main.co', 'schedules.json']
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
        print('%s: %d of %d files byte for byte the sample\'s (%s)' % ('PASS' if same == len(held) else 'FAIL', same, len(held), ', '.join(held)))
        print('data.yaml as Save wrote it:')
        for l in studio.read(os.path.join(copy, 'design', 'data.yaml')).splitlines()[-40:]:
            print('  | ' + l)
        if not fails and not check:
            code = 0
        print('controls pressed: %d (and %d fields typed into, %d choices made from the keyboard)' % (me.presses, me.typed, me.chosen))
    except (Failed, studio.Refused, subprocess.CalledProcessError) as e:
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
