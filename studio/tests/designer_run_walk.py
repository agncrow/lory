"""The designer's run walk: a page of the kit sample shown running on Web,
Phone, VR and AR in the Design page, checked against its design, a fault
made and pressed.

    python3 -I tests/designer_run_walk.py --scratch FOLDER --port PORT [--crow CROW] [--drawn DRAWN] [--shots FOLDER]

1. A working copy of the kit sample is made in a new folder under FOLDER
   (`cp -R -P`, without what running makes; its crow_modules/ links named
   whole, so they reach the sample's packages from the copy), served on PORT.
2. A helper of its own (studio.py serve, a free port) is started with the
   copy's design and the Design page opened in a headless Chrome.
3. Looks is picked in Structure; Run the app builds the copy, starts it in a
   preview and shows Looks in four frames: Web, Phone, and the drawn page
   entered in VR and in AR in the made-up headset. Check against the design
   runs the browser checker on those four: it holds.
4. Ask again's label is changed in its details and saved, not built: Check
   finds one fault on each display (the label the page shows is not the
   design's), marks each frame and lists them. A fault is pressed: Ask again
   is picked in Structure and its details shown. The label is put back and
   saved: the definition is byte for byte as it was.
5. The helper and Chrome are stopped (the preview with them); the copy is
   kept, and its place said.

Standard library only; the browser is driven through studio.py's Chrome and Tab.
"""
import argparse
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
from designer_project_walk import Checks  # noqa: E402
from designer_telemetry_walk import files_of  # noqa: E402

DEFAULT_SAMPLE = os.path.abspath(os.path.join(STUDIO, '..', 'packages', 'kit', 'sample'))
FOUR = ['web', 'mobile', 'vr', 'ar']


def working_copy(sample, scratch, port):
    into = tempfile.mkdtemp(prefix='designer-run-walk-', dir=scratch)
    copy = os.path.join(into, 'sample')
    os.makedirs(copy)
    for name in sorted(os.listdir(sample)):
        if name in ('generated', 'scheduled', 'schedules.json', 'myna_data', '.crow', '.crow_build', '.preview.log'):
            continue
        subprocess.run(['cp', '-R', '-P', os.path.join(sample, name), copy + '/'], check=True)
    mods = os.path.join(copy, 'crow_modules')
    for name in os.listdir(mods):
        was = os.path.join(sample, 'crow_modules', name)
        if os.path.islink(was):
            os.remove(os.path.join(mods, name))
            os.symlink(os.path.realpath(was), os.path.join(mods, name))
    app = os.path.join(copy, 'design', 'app.yaml')
    text = studio.read(app)
    with open(app, 'w', encoding='utf-8') as f:
        f.write(re.sub(r'^(    port: )\d+$', r'\g<1>%d' % port, text, count=1, flags=re.M))
    return copy


def checked(me, what):
    # (the last check's answer let go first, so the wait is for this one's)
    me.js('(() => { delete design.checked["kit-sample::looks"]; return 1; })()')
    me.press('page.check')
    me.wait('!!(design.checked && design.checked["kit-sample::looks"] && !design.checking)', 300, what)
    got = me.js('design.checked["kit-sample::looks"]')
    print('%s: checked on %s in %s s, %d faults%s' % (what, ', '.join(got.get('checked') or []), got.get('seconds'), len(got.get('faults') or []), (' (' + got['says'] + ')') if got.get('says') else ''))
    for f in got.get('faults') or []:
        print('  %s %s %s: %s' % (f['surface'], f['kind'], f['at'], f['says']))
    return got


def saved(me):
    me.press('#save')
    me.wait('document.getElementById("status").textContent.startsWith("saved")', 60, 'Save')


def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--scratch', required=True, help='the folder the working copy is made in (a new folder in it)')
    p.add_argument('--port', required=True, type=int, help='the port the copy is served on (free)')
    p.add_argument('--sample', default=DEFAULT_SAMPLE, help='the kit sample (lory/packages/kit/sample)')
    p.add_argument('--tools', default=os.path.abspath(os.path.join(STUDIO, '..', 'packages', 'design')), help='the design package (lory/packages/design)')
    p.add_argument('--crow', default=os.environ.get('CROW', ''), help='the crow the helper runs the design package with')
    p.add_argument('--drawn', default='', help='the drawn page\'s web folder, for the helper')
    p.add_argument('--shots', default='', help='a folder for a few pictures of the walk')
    a = p.parse_args()
    began = time.time()
    copy = working_copy(os.path.abspath(a.sample), os.path.abspath(a.scratch), a.port)
    print('working copy: ' + copy)
    first = files_of(copy)
    helper, chrome, tab, me = None, None, None, None
    ck = Checks()
    code = 1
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
        me = Walker(tab, a.shots)
        me.wait('!!(window.LoryFlow && window.design && window.design.model && document.querySelector(\'[data-k="tree.page.kit-sample.looks"]\'))', 60, 'the Design page')
        me.press('tree.page.kit-sample.looks')
        ck.that(me.js('!document.querySelector(".fv-dev") && !!document.querySelector(\'[data-k="page.run"]\')'), 'before Run, Looks offers Run the app and shows no frame')
        ran = time.time()
        me.press('page.run')
        me.wait('document.querySelectorAll("#pv-frames .fv-dev").length > 0 && !LoryFlow.state.busy', 300, 'the app running')
        shown = me.js('[...document.querySelectorAll("#pv-frames .fv-dev")].map((f) => f.dataset.surface)')
        print('the copy running in %.1f s; Looks shown on: %s' % (time.time() - ran, ', '.join(shown)))
        ck.that(shown == FOUR, 'Looks is shown on Web, Phone, VR and AR')
        srcs = me.js('[...document.querySelectorAll("#pv-frames iframe")].map((f) => f.getAttribute("src"))')
        ck.that(srcs[0].endswith(':%d/looks' % a.port) and '%2F_drawn%2Flooks' in srcs[2] and 'enter=vr' in srcs[2] and 'enter=ar' in srcs[3], 'Web and Phone frame the page, VR and AR the drawn page entered in the made-up headset: ' + ', '.join(srcs))
        time.sleep(4)
        me.shot('run-looks-four')
        got = checked(me, 'the first check')
        ck.that(got.get('checked') == FOUR and not got.get('faults'), 'Looks holds to its design on the four')
        ck.that(me.js('[...document.querySelectorAll("#pv-frames .fv-devmark")].every((m) => m.textContent === "✓")'), 'each frame is marked as held')

        # -- a fault: Ask again's label changed in its details, saved, not built --
        me.press_at('[...document.querySelectorAll("#tree li.leaf")].find((x) => x.firstChild && x.firstChild.textContent === "looks-again")', 'line looks-again in the structure')
        field = '[...document.querySelectorAll("#props input[type=text]")].find((i) => i.value === "Ask again")'
        me.press_at(field, 'the label field of Ask again')
        me.js('(() => { const i = %s; i.select(); return 1; })()' % field)
        me.t.ask('Input.insertText', {'text': 'Ask once more'})
        me.key('Tab', 'Tab', 9)
        me.settle()
        saved(me)
        me.press('tree.page.kit-sample.looks')
        got = checked(me, 'the check after the label changed')
        faults = got.get('faults') or []
        ck.that(sorted(f['surface'] for f in faults) == sorted(FOUR) and all(f['at'] == 'looks-again' and f['kind'] == 'label' for f in faults), 'one label fault on each display, naming looks-again')
        marks = me.js('[...document.querySelectorAll("#pv-frames .fv-devmark")].map((m) => m.textContent)')
        ck.that(marks == ['✗ 1'] * 4, 'each frame is marked with its fault: ' + ', '.join(marks))
        ck.that(me.js('document.querySelectorAll(\'[data-k^="fault."]\').length') == len(faults), 'the faults are listed under the frames, one control each')
        vr = [i for i, f in enumerate(faults) if f['surface'] == 'vr'][0]
        ck.that(me.js('!(document.querySelector("#tree li.on") || {}).textContent.startsWith("looks-again")'), 'before the press, Ask again is not picked')
        me.press('fault.%d' % vr)
        picked = me.js('[...document.querySelectorAll("#tree li.on")].map((l) => l.firstChild.textContent)')
        details = me.js('[...document.querySelectorAll("#props input[type=text]")].map((i) => i.value)')
        ck.that('looks-again' in picked and 'looks-again' in details, 'the VR fault pressed: Ask again is picked in Structure (%s) and its details shown' % ', '.join(picked))
        ck.that(me.js('document.querySelector(\'[data-k="fault.%d"]\').classList.contains("on")' % vr), 'the pressed fault is marked')
        me.shot('run-fault-pressed')

        # -- the label put back: the definition as it was --
        me.press_at(field.replace('Ask again', 'Ask once more'), 'the label field of Ask again')
        me.js('(() => { const i = %s; i.select(); return 1; })()' % field.replace('Ask again', 'Ask once more'))
        me.t.ask('Input.insertText', {'text': 'Ask again'})
        me.key('Tab', 'Tab', 9)
        me.settle()
        saved(me)
        now = files_of(copy)
        ck.that(now == first, 'the label put back and saved: every one of the definition\'s %d files is byte for byte as it was' % len(first))
        code = 0 if not ck.bad else 1
        print('%d checks failed; controls pressed: %d, typed into: %d' % (ck.bad, me.presses, me.typed))
    except (Failed, studio.Refused) as e:
        print('FAIL: ' + str(e))
        if me:
            try:
                me.shot('run-failed')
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
