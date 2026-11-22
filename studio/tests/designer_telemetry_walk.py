"""The designer's Telemetry walk: finchdash's Telemetry flows, whose questions are
asked by custom code and whose Load fills inputs from custom code's answer,
opened in the Design page, changed by its controls, saved, and held to their
files.

    python3 -I tests/designer_telemetry_walk.py --scratch FOLDER [--finchdash FINCHDASH] [--crow CROW]

1. A working copy of finchdash's definition is made in a new folder under
   FOLDER: design/, custom/, the crowfile (its packages named whole),
   crow_modules/ (each a link to finchdash's own) and a link to finch/.
   No data of finchdash's is copied; Try puts the samples' rows into the
   copy's own data folder.
2. A helper of its own (studio.py serve, a free port) is started with the
   copy's design and the Design page opened in a headless Chrome.
3. The three Telemetry flows open editable (none read-only). A question
   asked by custom code shows its panel (its function, what it is handed,
   its columns and key); its label is changed and changed back, and Save
   leaves every file of the definition byte for byte as it was.
4. Load's third fill (Errors only from errors_only) is taken out by its ×,
   and Save writes load-telemetry-controls.yaml as it was less that one
   line, every other file as it was; the page's own read-back check holds.
5. Try on the question The windows (telemetry.window_choices) answers its
   rows.
6. The helper and Chrome are stopped; the copy is kept, and its place said.

Standard library only; the browser is driven through studio.py's Chrome and Tab.
"""
import argparse
import difflib
import os
import re
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(HERE)
sys.path.insert(0, STUDIO)
sys.path.insert(0, HERE)
import studio  # noqa: E402
from designer_walk import Failed, start_helper, stop_helper  # noqa: E402
from designer_acts_walk import Walker  # noqa: E402

DEFAULT_FINCHDASH = os.path.abspath(os.path.join(STUDIO, '..', '..', 'finchdash'))
APP = 'finchdash'
FLOWS = ('read-telemetry', 'keep-telemetry-controls', 'load-telemetry-controls')
LOAD = 'design/flows/load-telemetry-controls.yaml'
GONE = '        - { input: tel-errors-only, column: errors_only }\n'


def working_copy(finchdash, scratch):
    into = tempfile.mkdtemp(prefix='designer-telemetry-walk-', dir=scratch)
    copy = os.path.join(into, 'app')
    os.makedirs(copy)
    for name in ('design', 'custom', 'crowfile', 'crow.lock', 'crow_modules'):
        if os.path.exists(os.path.join(finchdash, name)):
            subprocess.run(['cp', '-R', '-P', os.path.join(finchdash, name), copy + '/'], check=True)
    # (the crowfile's packages named from finchdash's folder: named whole in the copy)
    crowfile = os.path.join(copy, 'crowfile')
    text = studio.read(crowfile)
    whole = re.sub(r"'(\.\./[^']*)'", lambda m: "'" + os.path.realpath(os.path.join(finchdash, m.group(1))) + "'", text)
    with open(crowfile, 'w', encoding='utf-8') as f:
        f.write(whole)
    mods = os.path.join(copy, 'crow_modules')
    for name in os.listdir(mods):
        # (each a link to finchdash's own, so finch/'s modules and the copy's
        # name one magpie, not two)
        was = os.path.join(finchdash, 'crow_modules', name)
        subprocess.run(['rm', '-rf', os.path.join(mods, name)], check=True)
        os.symlink(os.path.realpath(was), os.path.join(mods, name))
    os.symlink(os.path.realpath(os.path.join(finchdash, 'finch')), os.path.join(copy, 'finch'))
    return copy


def files_of(copy):
    out = {}
    design = os.path.join(copy, 'design')
    for root, dirs, files in os.walk(design):
        dirs[:] = [d for d in dirs if not d.startswith('.')]
        for n in files:
            if n.endswith('.yaml'):
                path = os.path.join(root, n)
                with open(path, 'rb') as f:
                    out[os.path.relpath(path, copy)] = f.read()
    return out


def held(copy, want, what):
    """Each file of the definition held to what it should be: the differences said."""
    got, bad = files_of(copy), 0
    for rel in sorted(set(got) | set(want)):
        if got.get(rel) == want.get(rel):
            continue
        bad += 1
        print('FAIL (%s): %s differs:' % (what, rel))
        sys.stdout.writelines(difflib.unified_diff((want.get(rel) or b'').decode('utf-8', 'replace').splitlines(True), (got.get(rel) or b'').decode('utf-8', 'replace').splitlines(True), 'want/' + rel, 'copy/' + rel))
    if not bad:
        print('PASS (%s): every one of the definition\'s %d files is byte for byte as it should be' % (what, len(got)))
    return bad == 0


def saved(me):
    me.press('#save')
    me.wait('document.getElementById("status").textContent.startsWith("saved")', 60, 'Save')
    me.wait('!!(window.LoryFlow && LoryFlow.state && Array.isArray(LoryFlow.state.check))', 30, 'the read-back')
    time.sleep(0.5)
    check = me.js('LoryFlow.state.check')
    print('read back (the page\'s self-check after Save): ' + ('the same as written' if not check else '%d differences' % len(check)))
    for c in check:
        print('  ' + c)
    return not check


def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--scratch', required=True, help='the folder the working copy is made in (a new folder in it)')
    p.add_argument('--finchdash', default=DEFAULT_FINCHDASH, help='finchdash (its design/ and custom/)')
    p.add_argument('--tools', default=os.path.abspath(os.path.join(STUDIO, '..', 'packages', 'design')), help='the design package (lory/packages/design)')
    p.add_argument('--crow', default=os.environ.get('CROW', ''), help='the crow the helper runs the design package with')
    p.add_argument('--drawn', default='', help='the drawn page\'s web folder, for the helper')
    p.add_argument('--shots', default='', help='a folder for a few pictures of the walk')
    a = p.parse_args()
    began = time.time()
    copy = working_copy(os.path.abspath(a.finchdash), os.path.abspath(a.scratch))
    print('working copy: %s' % copy)
    first = files_of(copy)
    helper, chrome, me, tab = None, None, None, None
    code = 1
    try:
        if LOAD not in first or GONE.encode() not in first[LOAD]:
            raise Failed('%s has no line %r' % (LOAD, GONE.strip()))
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
        me = Walker(tab, a.shots)
        me.wait('!!(window.LoryFlow && window.design && window.design.model && document.querySelector(\'[data-k="flow.read-telemetry"]\'))', 60, 'the Design page')
        kept = me.js('LoryFlow.state.apps[%r].flows.filter((f) => f.kept).map((f) => f.o.id)' % APP)
        ok = True
        for f in FLOWS:
            if f in kept:
                ok = False
                print('FAIL: %s opens read-only' % f)
        print('flows open read-only: %s' % (', '.join(kept) or 'none'))
        if not ok:
            raise Failed('a Telemetry flow is read-only')
        print('PASS: the three Telemetry flows open editable')

        # (a question asked by custom code: its panel)
        me.press('flow.read-telemetry')
        if not me.js('!!document.querySelector(\'[data-k="card.ask:performance"]\')'):
            me.press('mode.flow')
        me.press('card.ask:performance')
        me.wait('!!document.querySelector(\'[data-k="q.custom"]\')', 20, 'the custom question\'s panel')
        panel = me.js('(() => { const v = (k) => (document.querySelector(\'[data-k="\' + k + \'"]\') || {}).value; return [v("q.custom"), v("q.cols"), v("q.key"), document.querySelector(".fv-panel .fv-ptop .fv-hint").textContent, [...document.querySelectorAll(\'[data-k="code.takes"] span\')].map((s) => s.textContent).join(" | ")]; })()')
        print('the question Per component: custom code %s, columns %s, key %s (%s); it takes %s' % tuple(panel))
        if panel[0] != 'telemetry.performance' or panel[2] != 'component' or panel[3] != 'Question, asked by custom code':
            raise Failed('the custom question\'s panel shows %r' % panel)
        me.shot('telemetry-question')
        me.type('q.label', 'Per component, changed')
        me.wait('document.getElementById("status").textContent.includes("changed")', 10, 'the change marked')
        me.type('q.label', 'Per component')
        same_back = saved(me)
        ok = held(copy, first, 'a label changed and changed back') and same_back and ok

        # (Load's fills: the third taken out)
        me.press('flow.load-telemetry-controls')
        if not me.js('!!document.querySelector(\'[data-k="card.do:load"]\')'):
            me.press('mode.flow')
        me.press('card.do:load')
        me.wait('!!document.querySelector(\'[data-k="a.fill.2.x"]\')', 20, 'the fills of Load')
        fills = me.js('[0, 1, 2].map((i) => [document.querySelector(\'[data-k="a.fill.\' + i + \'.input"]\').value, document.querySelector(\'[data-k="a.fill.\' + i + \'.column"]\').value].join(" gets "))')
        print('Load fills: ' + '; '.join(fills))
        me.shot('telemetry-fills')
        me.press('a.fill.2.x')
        me.wait('!document.querySelector(\'[data-k="a.fill.2.x"]\')', 10, 'the fill taken out')
        same_fill = saved(me)
        want = dict(first)
        want[LOAD] = first[LOAD].replace(GONE.encode(), b'')
        ok = held(copy, want, 'a fill taken out') and same_fill and ok

        # (Try on a question asked by custom code)
        me.press('flow.read-telemetry')
        me.press('card.ask:window-choices')
        me.press('code.try')
        me.wait('!!document.querySelector(\'[data-k="code.tried"]\')', 180, 'Try')
        said = me.js('document.querySelector(\'[data-k="code.tried"]\').textContent')
        rows = me.js('[...document.querySelectorAll(".fv-code-part table.fv-rows tbody tr")].map((r) => r.textContent)')
        print('Try said: %s; rows: %s' % (said, ', '.join(rows)))
        me.shot('telemetry-try')
        if said.startswith('Refused') or not rows:
            ok = False
            print('FAIL: Try of The windows answered no rows')
        else:
            print('PASS: Try of a question asked by custom code answers %d rows' % len(rows))
        code = 0 if ok else 1
        print('controls pressed: %d, typed into: %d' % (me.presses, me.typed))
    except (Failed, studio.Refused) as e:
        print('FAIL: ' + str(e))
        if me:
            try:
                me.shot('telemetry-failed')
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
