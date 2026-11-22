"""The designer's walk for who may: the kit sample's grants (a viewer may not see
Counts, only an owner may remove a thing) set again in the Design page's Who may
view, by its own controls alone, then built, and held to the sample.

    python3 -I tests/designer_grants_walk.py --scratch FOLDER [--crow CROW] [--sample KIT-SAMPLE] [--tools DESIGN] [--shots FOLDER]

1. A working copy of the kit sample is made in a new folder under FOLDER, as
   designer_acts_walk.py makes its own, and in it every `may-see:` and
   `may-run:` line of the design is taken out: every role may see every page
   and run every flow.
2. A helper of its own (studio.py serve, a free port) is started with the
   copy's design and the Design page opened in a headless Chrome. The app's
   Who may is pressed; in the grid the viewer's tick on Counts and the
   editor's and viewer's on remove-thing are pressed off; the choice "Show
   its control off, saying who may" is pressed (as it stands); Back to the
   app. Nothing is called in the page and no file is written but by Save.
3. Save, then Build; the copy's design/app.yaml and design/flows/remove-thing.yaml,
   its generated/things.co, generated/counts.co and myna.json are held to the
   sample's byte for byte, and the copy described to the sample described.
4. The helper and Chrome are stopped; the copy is kept, and its place said.

Standard library only; the browser is driven through studio.py's Chrome and Tab.
"""
import argparse
import difflib
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(HERE)
sys.path.insert(0, STUDIO)
sys.path.insert(0, HERE)
import studio  # noqa: E402
from designer_walk import Failed, start_helper, stop_helper, ask, plain  # noqa: E402
from designer_acts_walk import Walker, DEFAULT_SAMPLE, APP  # noqa: E402
import designer_acts_walk  # noqa: E402

HELD = ('design/app.yaml', 'design/flows/remove-thing.yaml', 'generated/things.co', 'generated/counts.co', 'myna.json')


def working_copy(sample, scratch):
    import tempfile
    into = tempfile.mkdtemp(prefix='designer-grants-walk-', dir=scratch)
    copy = os.path.join(into, 'app')
    os.makedirs(copy)
    for name in sorted(os.listdir(sample)):
        if name in ('generated', 'myna_data', '.crow', '.preview.log', '.steps', '.try'):
            continue
        subprocess.run(['cp', '-R', '-P', os.path.join(sample, name), copy + '/'], check=True)
    mods = os.path.join(copy, 'crow_modules')
    for name in os.listdir(mods):
        was = os.path.join(sample, 'crow_modules', name)
        if os.path.islink(was):
            os.remove(os.path.join(mods, name))
            os.symlink(os.path.realpath(was), os.path.join(mods, name))
    # (generated/ is made again by Build, but a page Build does not write is the sample's own)
    os.makedirs(os.path.join(copy, 'generated'))
    taken = 0
    design = os.path.join(copy, 'design')
    for root, _dirs, files in os.walk(design):
        for n in files:
            if not n.endswith('.yaml'):
                continue
            path = os.path.join(root, n)
            lines = studio.read(path).splitlines(True)
            kept = [l for l in lines if not l.strip().startswith(('may-see:', 'may-run:', 'when-refused:'))]
            if len(kept) != len(lines):
                taken += len(lines) - len(kept)
                with open(path, 'w', encoding='utf-8') as f:
                    f.write(''.join(kept))
    # (and the manifest as it was before grants: Build writes who may see a dashboard again)
    manifest = os.path.join(copy, 'myna.json')
    text = studio.read(manifest)
    bare = text.replace(', "see": ["owner", "editor"]', '')
    if bare != text:
        taken += 1
        with open(manifest, 'w', encoding='utf-8') as f:
            f.write(bare)
    return copy, taken


def unquoted(b):
    out = []
    for l in b.decode('utf-8').splitlines():
        k, sep, v = l.partition(': ')
        if sep and len(v) > 1 and v[0] == v[-1] == '"' and '\\' not in v:
            l = k + sep + v[1:-1]
        out.append(l)
    return out


def set_grants(me):
    """The sample's grants, set in the Who may view as a person sets them."""
    me.press('grants.' + APP)
    me.wait('!!document.querySelector(\'[data-k="grants.see.counts.viewer"]\')', 20, 'the Who may view')
    me.press('grants.see.counts.viewer')
    me.press('grants.run.remove-thing.editor')
    me.press('grants.run.remove-thing.viewer')
    me.press('grants.off')
    shown = me.js('(() => { const g = (k) => document.querySelector(\'[data-k="\' + k + \'"]\'); return [g("grants.see.counts.viewer").checked, g("grants.run.count-things.viewer").disabled, g("grants.run.remove-thing.owner").disabled, g("grants.run.remove-thing.editor").checked]; })()')
    if shown != [False, True, True, False]:
        raise Failed('the grid shows %r after the presses (Counts viewer ticked, count-things viewer shut, remove-thing owner shut, remove-thing editor ticked)' % shown)
    me.shot('grants-set')
    me.press('grants.back')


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
    tools, sample = os.path.abspath(a.tools), os.path.abspath(a.sample)
    copy, taken = working_copy(sample, os.path.abspath(a.scratch))
    print('working copy: %s (%d lines of grants taken out)' % (copy, taken))
    helper, chrome, me, tab = None, None, None, None
    code = 1
    try:
        if taken < 2:
            raise Failed('the sample says no grants to take out')
        helper, port = start_helper(copy, a.crow, tools, a.drawn)
        print('helper: http://127.0.0.1:%d/studio/design.html (pid %d)' % (port, helper.pid))
        before = ask(port, '/flow/describe?at=0')
        g = before.get('grants', {})
        if any(x.get('says') for x in g.get('pages', []) + g.get('flows', [])):
            raise Failed('the copy still says grants')
        chrome = studio.Chrome(size=(1600, 1000))
        tab = chrome.tab()
        tab.ask('Page.enable')
        tab.ask('Runtime.enable')
        tab.ask('Emulation.setDeviceMetricsOverride', {'width': 1600, 'height': 1000, 'deviceScaleFactor': 1, 'mobile': False})
        tab.ask('Page.navigate', {'url': 'http://127.0.0.1:%d/studio/design.html' % port})
        if a.shots:
            os.makedirs(a.shots, exist_ok=True)
        me = Walker(tab, a.shots)
        me.wait('!!(window.LoryFlow && window.design && window.design.model && document.querySelector(\'[data-k="grants.%s"]\'))' % APP, 30, 'the Design page')
        set_grants(me)
        print('the grants set: %d presses' % me.presses)
        # (Build is the flow's: a flow of the app opened, as a person does to build)
        me.press('flow.remove-thing')
        if not me.js('!!document.querySelector(\'[data-k="build"]\')'):
            me.press('mode.flow')
        me.press('#save')
        me.wait('document.getElementById("status").textContent.startsWith("saved")', 60, 'Save')
        me.press('build')
        me.wait('(() => { const s = document.querySelector(".fv-said"); return s && /^built in|^Build found|^not built/.test(s.textContent) && !document.querySelector(\'[data-k="build"]\').disabled; })()', 120, 'Build')
        print('the page said: ' + me.js('document.querySelector(".fv-said").textContent'))
        for line in tab.said():
            print('  the page logged: ' + line[:300])
        check = me.js('LoryFlow.state.check')
        print('read back (the page\'s self-check after Save, grants too): ' + ('the same as written' if not check else '%d differences' % len(check)))
        for c in check:
            print('  ' + c)
        theirs = plain(ask(port, '/flow/describe?at=0'))
        ran = subprocess.run([a.crow or 'crow', 'run', '-i', 'describe.co', os.path.join(sample, 'design')], cwd=tools, capture_output=True, text=True)
        want_d = plain(json.loads(ran.stdout))
        for f in theirs.get('flows', []) + want_d.get('flows', []):
            f.pop('file', None)
        same_def = theirs == want_d
        print('the whole definition described (grants too): ' + ('the sample\'s own' if same_def else 'NOT the sample\'s'))
        if not same_def:
            for k in theirs:
                if theirs[k] != want_d.get(k):
                    print('  %s differs:\n    made:   %s\n    sample: %s' % (k, json.dumps(theirs[k])[:700], json.dumps(want_d.get(k))[:700]))
        same_files = True
        for rel in HELD:
            made = os.path.join(copy, rel)
            if not os.path.isfile(made):
                raise Failed('there is no %s in the copy' % rel)
            with open(made, 'rb') as f:
                got = f.read()
            with open(os.path.join(sample, rel), 'rb') as f:
                want = f.read()
            if got == want:
                print('PASS: %s is byte for byte the kit sample\'s (%d bytes)' % (rel, len(got)))
            elif rel == 'design/app.yaml' and unquoted(got) == unquoted(want):
                # (the designer writes app.yaml's words plain where they may be: the sample quotes
                # one hand-note that need not be; every other byte is the sample's)
                print('PASS: %s is the kit sample\'s but for the quotes of words that need none (%d bytes)' % (rel, len(got)))
            else:
                same_files = False
                print('FAIL: %s differs from the kit sample\'s:' % rel)
                sys.stdout.writelines(difflib.unified_diff(want.decode('utf-8', 'replace').splitlines(True), got.decode('utf-8', 'replace').splitlines(True), 'sample/' + rel, 'copy/' + rel))
        if same_files and same_def and not check:
            code = 0
        print('controls pressed: %d' % me.presses)
    except (Failed, studio.Refused) as e:
        print('FAIL: ' + str(e))
        if me:
            try:
                me.shot('grants-failed')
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
