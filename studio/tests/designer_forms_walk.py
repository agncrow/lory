"""The designer's forms walk: every flow of the four designs (Myna, finchdash, the
kit's sample, designer-samples) opened in the Design page, none read-only, every
card's panel opened and its fields given their own values again, and Save of
every flow file writing the bytes each was read from.

    python3 -I tests/designer_forms_walk.py --scratch FOLDER [--root ROOT] [--crow CROW]

1. A working copy of each design is made in a new folder under FOLDER: design/,
   custom/, notebooks/, queries/, imports/, the crowfile and crow.lock, and
   crow_modules/ (each a link to the original's own). No data is copied.
2. A helper of its own (studio.py serve, a free port) is started with the four
   copies' designs and the Design page opened in a headless Chrome.
3. No flow of the four opens read-only (`kept`).
4. Each flow is opened; each of its cards is pressed and its panel shown; every
   field of the panel is given the value it holds (an input and a change, as a
   person typing the same words again): no file is marked changed by it.
5. Every flow file is marked and Save writes them all: every file of the four
   definitions is byte for byte as it was read, and the page's own read-back
   check holds.
6. The helper and Chrome are stopped; the copies are kept, and their place said.

Standard library only; the browser is driven through studio.py's Chrome and Tab.
"""
import argparse
import os
import subprocess
import sys
import tempfile
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(HERE)
sys.path.insert(0, STUDIO)
sys.path.insert(0, HERE)
import studio  # noqa: E402
from designer_walk import Failed, helper_up, free_port, stop_helper  # noqa: E402
from designer_acts_walk import Walker  # noqa: E402
from designer_telemetry_walk import files_of, held  # noqa: E402

ROOT = os.path.abspath(os.path.join(STUDIO, '..', '..'))
DESIGNS = (('myna', 'myna'), ('finchdash', 'finchdash'), ('kit-sample', 'lory/packages/kit/sample'), ('designer-samples', 'designer-samples/app'))
PARTS = ('design', 'custom', 'notebooks', 'queries', 'imports', 'crowfile', 'crow.lock')


def working_copy(root, scratch):
    into = tempfile.mkdtemp(prefix='designer-forms-walk-', dir=scratch)
    copies = []
    for name, rel in DESIGNS:
        was = os.path.join(root, rel)
        copy = os.path.join(into, name)
        os.makedirs(copy)
        for part in PARTS:
            if os.path.exists(os.path.join(was, part)):
                subprocess.run(['cp', '-R', '-P', os.path.join(was, part), copy + '/'], check=True)
        mods = os.path.join(was, 'crow_modules')
        if os.path.isdir(mods):
            os.makedirs(os.path.join(copy, 'crow_modules'))
            for m in os.listdir(mods):
                os.symlink(os.path.realpath(os.path.join(mods, m)), os.path.join(copy, 'crow_modules', m))
        copies.append(copy)
    return into, copies


def start(copies, into, crow, tools, drawn):
    port = free_port()
    args = [sys.executable, '-I', os.path.join(STUDIO, 'studio.py'), 'serve', '--port', str(port), '--tools', tools]
    for c in copies:
        args += ['--spec', os.path.join(c, 'design')]
    if crow:
        args += ['--crow', crow]
    if drawn:
        args += ['--drawn', drawn]
    log = open(os.path.join(into, 'helper.log'), 'w')
    p = subprocess.Popen(args, cwd=STUDIO, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    return helper_up(p, port, log.name)


# (every field of the open panel given its own value again, as typed: an input, then a change)
SAME_AGAIN = '''(() => {
  let n = 0;
  for (const e of document.querySelectorAll('.fv-panel input[data-k], .fv-panel select[data-k], .fv-panel textarea[data-k]')) {
    if (e.type === 'checkbox' || e.type === 'radio' || e.type === 'button' || e.disabled) continue;
    const v = e.value;
    e.value = v;
    e.dispatchEvent(new Event('input', { bubbles: true }));
    e.dispatchEvent(new Event('change', { bubbles: true }));
    n += 1;
  }
  return n;
})()'''


def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--scratch', required=True, help='the folder the working copies are made in (a new folder in it)')
    p.add_argument('--root', default=ROOT, help='the folder holding myna/, finchdash/, lory/ and designer-samples/')
    p.add_argument('--tools', default=os.path.abspath(os.path.join(STUDIO, '..', 'packages', 'design')), help='the design package (lory/packages/design)')
    p.add_argument('--crow', default=os.environ.get('CROW', ''), help='the crow the helper runs the design package with')
    p.add_argument('--drawn', default='', help='the drawn page\'s web folder, for the helper')
    p.add_argument('--shots', default='', help='a folder for a few pictures of the walk')
    p.add_argument('--kept', default='', help='flows that are read-only for now, APP:FLOW with commas (their forms came to the package after the controls were made): the walk holds that these and no others are read-only')
    a = p.parse_args()
    began = time.time()
    into, copies = working_copy(os.path.abspath(a.root), os.path.abspath(a.scratch))
    print('working copies: %s' % into)
    first = {}
    for c in copies:
        for rel, b in files_of(c).items():
            first[os.path.join(os.path.basename(c), rel)] = b
    helper, chrome, me, tab = None, None, None, None
    code = 1
    try:
        helper, port = start(copies, into, a.crow, os.path.abspath(a.tools), a.drawn)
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
        me.wait('!!(window.LoryFlow && window.design && window.design.model && LoryFlow.state.apps && Object.keys(LoryFlow.state.apps).length >= 4 && document.querySelector(\'[data-k^="flow."]\'))', 120, 'the Design page with four apps')
        apps = me.js('Object.keys(LoryFlow.state.apps)')
        ok = True
        flows = me.js('Object.entries(LoryFlow.state.apps).map(([a, A]) => [a, A.flows.map((f) => [f.o.id, f.file, !!f.kept])])')
        total = sum(len(fs) for _, fs in flows)
        kept = [(a_, f[0]) for a_, fs in flows for f in fs if f[2]]
        for a_, fs in flows:
            print('%s: %d flows, %d read-only' % (a_, len(fs), sum(1 for f in fs if f[2])))
        # (flows said to be read-only for now, by --kept: exactly those, no other and none of them open)
        waited = sorted(tuple(x.strip().split(':', 1)) for x in a.kept.split(',') if ':' in x)
        if sorted(kept) != waited:
            ok = False
            print('FAIL: read-only: ' + (', '.join('%s %s' % k for k in kept) or 'none') + (' (said to be read-only for now: ' + ', '.join('%s %s' % k for k in waited) + ')' if waited else ''))
        elif kept:
            print('PASS: of the %d flows of %d apps only those said to be read-only for now are: %s' % (total, len(apps), ', '.join('%s %s' % k for k in kept)))
        else:
            print('PASS: none of the %d flows of %d apps opens read-only' % (total, len(apps)))
        cards, fields, marked = 0, 0, []
        for app, fs in flows:
            for fid, ffile, _ in fs:
                key = app + '::' + fid
                # (the app chosen as a person chooses it, its first page opened; then its flow's button)
                me.js('(() => { const a = S.app_of(st.model, %r); if (st.app !== a.id) { open_page(a.id, (a.pages[0] || {}).id); LoryFlow.state.mode = "page"; draw(); } return true; })()' % app)
                me.settle()
                me.press('flow.' + fid)
                me.wait('LoryFlow.state.open === %r' % key, 20, 'flow %s open' % key)
                if me.js('LoryFlow.state.mode') != 'flow':
                    me.press('mode.flow')
                # (a flow of a page by hand has steps alone, and no card)
                me.wait('!!document.querySelector(".fv-add")', 20, 'the flow view of ' + key)
                time.sleep(0.1)
                ks = me.js('[...new Set([...document.querySelectorAll(\'[data-k^="card."]\')].map((e) => e.dataset.k))]')
                for k in ks:
                    me.press(k)
                    me.wait('!!document.querySelector(".fv-panel")', 10, 'the panel of %s in %s' % (k, key))
                    fields += me.js(SAME_AGAIN)
                    me.settle()
                    time.sleep(0.05)
                    cards += 1
                    # (a file marked is written again at Save; what counts is a flow's text changed)
                    d = me.js('(() => { const out = []; for (const key of st.dirty) { const [a, file] = key.split("::"), A = LoryFlow.state.apps[a], fl = A && A.flows.find((x) => x.file === file); if (fl && LoryFlow.text_of(S.app_of(st.model, a), file) !== fl.text) out.push(key); } return out; })()')
                    if d:
                        marked.append('%s %s: %s' % (key, k, ', '.join(d)))
                    # (a flow's mark let go, its text the same; a page or samples file kept marked, so Save writes it and the bytes are held)
                    me.js('(() => { for (const key of [...st.dirty]) if (key.split("::")[1].startsWith("flows/")) st.dirty.delete(key); return true; })()')
        print('cards opened: %d; fields given their own value again: %d' % (cards, fields))
        if marked:
            ok = False
            for m in marked:
                print('FAIL: a flow\'s text changed by its own values: ' + m)
        else:
            print('PASS: no card\'s panel changed a flow\'s text by its own values')
        # (every flow file marked, and saved)
        n = me.js('(() => { let n = 0; for (const [a, A] of Object.entries(LoryFlow.state.apps)) for (const f of A.flows) { st.dirty.add(a + "::" + f.file); n += 1; } return n; })()')
        print('flow files marked for Save: %d (and %d other files a panel marked)' % (n, me.js('[...st.dirty].filter((k) => !k.split("::")[1].startsWith("flows/")).length')))
        me.press('#save')
        me.wait('document.getElementById("status").textContent.startsWith("saved")', 120, 'Save')
        me.wait('!!(window.LoryFlow && LoryFlow.state && Array.isArray(LoryFlow.state.check))', 60, 'the read-back')
        time.sleep(1)
        check = me.js('LoryFlow.state.check')
        print('read back (the page\'s self-check after Save): ' + ('the same as written' if not check else '%d differences' % len(check)))
        for c in check:
            print('  ' + c)
        got = {}
        for c in copies:
            for rel, b in files_of(c).items():
                got[os.path.join(os.path.basename(c), rel)] = b
        bad = [r for r in sorted(set(got) | set(first)) if got.get(r) != first.get(r)]
        for r in bad:
            print('FAIL: %s differs after Save' % r)
        if not bad:
            print('PASS: every one of the four definitions\' %d files is byte for byte as it was read' % len(got))
        ok = ok and not bad and not check
        code = 0 if ok else 1
        print('controls pressed: %d' % me.presses)
    except (Failed, studio.Refused) as e:
        print('FAIL: ' + str(e))
        if me:
            try:
                me.shot('forms-failed')
                for line in tab.said():
                    print('  the page logged: ' + line[:300])
            except Exception:
                pass
    finally:
        if chrome:
            chrome.close()
        stop_helper(helper)
        print('took %.1f s; the helper is stopped; the working copies are kept at %s' % (time.time() - began, into))
    return code


if __name__ == '__main__':
    sys.exit(main())
