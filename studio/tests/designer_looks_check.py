"""The look of a button, picked through the Design page's own controls, and
held to what Build writes and what the running app does.

    python3 -I tests/designer_looks_check.py --samples <an app with a design> --scratch FOLDER \
        --crow CROW --tools <lory/packages/design> --drawn <lory/packages/drawn/web>

In a copy of the samples app (its buttons' looks taken out first) it gives
Refresh (sim-past-refresh) the look `icon` with the icon refresh, and Tally
(tally) the look `both` with the icon chart, by pressing the button's card
and its look's choices in the page. It saves and builds there, then holds:

- the page's file: `look: { shows: icon, icon: refresh }` and
  `look: { shows: both, icon: chart }` on those two elements, and no other look;
- the generated page: a `button[icon['refresh'], ...` line, and one for
  chart that keeps its words;

then starts the app in a preview (the helper's Run) and plays the page's
flows with play.py on Web, Phone, VR and AR (the helper's /flow/play), and
says each. It prints PASS or what differs, and stops what it started.
A heavy run: take the machine's turn for it.
"""
import argparse
import json
import os
import re
import shutil
import sys
import tempfile
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import studio  # noqa: E402
import designer_walk as W  # noqa: E402

APP = 'designer-samples'
PICKS = [  # (the flow its card is in, the button, the choice, the icon)
    ('past-sessions', 'sim-past-refresh', 'icon', 'refresh'),
    ('tally-of-the-day', 'tally', 'both', 'chart'),
]


def ask(port, path, body=None, most=900):
    req = urllib.request.Request('http://127.0.0.1:%d%s' % (port, path), data=None if body is None else json.dumps(body).encode(), headers={'X-Lory-Studio': '1', 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=most) as r:
        return json.loads(r.read().decode())


def copy_of(samples, scratch):
    into = tempfile.mkdtemp(prefix='designer-looks-', dir=scratch)
    copy = os.path.join(into, 'app')
    shutil.copytree(samples, copy, symlinks=True, ignore=shutil.ignore_patterns('.preview.log', '.steps', '.try', '.removed'))
    page = os.path.join(copy, 'design', 'pages', 'sim-trial.yaml')
    text = studio.read(page)
    with open(page, 'w', encoding='utf-8') as f:
        f.write(''.join(l for l in text.splitlines(True) if not re.match(r'\s+look:', l)))
    return copy


def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--samples', required=True, help='the samples app (its design/ with the four flows)')
    p.add_argument('--scratch', required=True, help='the folder the copy is made in (a new folder in it)')
    p.add_argument('--crow', default=os.environ.get('CROW', ''))
    p.add_argument('--tools', required=True, help='the design package (lory/packages/design)')
    p.add_argument('--drawn', default='', help='the drawn page\'s web folder (lory/packages/drawn/web)')
    p.add_argument('--shots', default='')
    a = p.parse_args()
    began = time.time()
    copy = copy_of(os.path.abspath(a.samples), os.path.abspath(a.scratch))
    print('working copy: ' + copy)
    helper, chrome, port, faults = None, None, 0, []
    try:
        helper, port = W.start_helper(copy, a.crow, a.tools, a.drawn)
        print('helper: http://127.0.0.1:%d/studio/design.html (pid %d)' % (port, helper.pid))
        chrome = studio.Chrome(size=(1600, 1000))
        tab = chrome.tab()
        tab.ask('Page.enable')
        tab.ask('Runtime.enable')
        tab.ask('Emulation.setDeviceMetricsOverride', {'width': 1600, 'height': 1000, 'deviceScaleFactor': 1, 'mobile': False})
        tab.ask('Page.navigate', {'url': 'http://127.0.0.1:%d/studio/design.html?flow=%s.%s' % (port, APP, PICKS[0][0])})
        me = W.Person(tab, a.shots)
        me.wait('!!(window.LoryFlow && document.querySelector(".fv-graph"))', 40, 'the Design page')
        # -- the looks, picked as a person picks them --
        for flow, button, choice, icon in PICKS:
            me.press('flow.' + flow)
            me.press('card.press:' + button)
            me.press('btn.look.shows.' + choice)
            me.press('btn.look.icon.' + icon)
            got = me.js('[...document.querySelectorAll(\'[data-k^="btn.look."].on\')].map((e) => e.dataset.k)')
            print('%s: %s' % (button, ', '.join(got)))
        me.shot('looks-picked')
        me.press('#save')
        me.wait('document.getElementById("status").textContent.startsWith("saved")', 60, 'Save')
        me.press('build')
        me.wait('(() => { const s = document.querySelector(".fv-said"); return s && /^built in|^Build found|^not built/.test(s.textContent) && !document.querySelector(\'[data-k="build"]\').disabled; })()', 120, 'Build')
        print('the page said: ' + me.js('document.querySelector(".fv-said").textContent'))
        # -- the page's file --
        page = studio.read(os.path.join(copy, 'design', 'pages', 'sim-trial.yaml'))
        looks, at = {}, ''
        for l in page.splitlines():
            m = re.match(r'\s+- id: (\S+)', l)
            if m:
                at = m.group(1)
            m = re.match(r'\s+look: (.*)$', l)
            if m:
                looks[at] = m.group(1)
        want = {b: '{ shows: %s, icon: %s }' % (c, i) for _, b, c, i in PICKS}
        for k, v in sorted(looks.items()):
            print('  page file: %s look: %s' % (k, v))
        if looks != want:
            faults.append('the page file\'s looks are %s, not %s' % (json.dumps(looks), json.dumps(want)))
        # -- the generated page --
        made = studio.read(os.path.join(copy, 'generated', 'sim_trial.co'))
        lines = [l.strip() for l in made.splitlines() if "icon['" in l]
        for l in lines:
            print('  generated: ' + l[:160])
        for _, b, c, i in PICKS:
            hit = [l for l in lines if l.startswith("button[icon['%s']" % i)]
            if not hit:
                faults.append('no generated line starts button[icon[\'%s\'], …' % i)
            elif c == 'both' and not re.search(r"icon\['%s'\][^\]]*'[A-Za-z]" % i, hit[0]):
                faults.append('the line of %s (both) keeps no words: %s' % (b, hit[0][:120]))
            elif c == 'icon' and not re.search(r"aria-label|label", hit[0]):
                print('  (note) the line of %s names no label for its icon: %s' % (b, hit[0][:120]))
        # -- the app run, and its flows played on four displays --
        t0 = time.time()
        ran = ask(port, '/flow/run', {'at': 0})
        print('the preview: %s (in %.1f s)' % ('running at ' + ran['url'] if ran.get('running') else 'not running: ' + json.dumps(ran)[:300], time.time() - t0))
        if not ran.get('running'):
            faults.append('the preview did not start')
        else:
            t1 = time.time()
            played = ask(port, '/flow/play', {'at': 0})
            for r in played.get('results', []):
                print('  %-4s %s on %s%s' % ('ok' if r['ok'] else 'FAIL', r['flow'], r['surface'], '' if r['ok'] else ': ' + r.get('failure', '')))
            print('played %d flow-displays in %.0f s%s' % (len(played.get('results', [])), time.time() - t1, (': ' + played['says']) if played.get('says') else ''))
            if not played.get('results'):
                faults.append('the player answered nothing: ' + played.get('says', ''))
            for r in played.get('results', []):
                if not r['ok']:
                    faults.append('played: ' + r.get('failure', ''))
            ask(port, '/flow/stop', {'at': 0})
        if faults:
            print('FAIL:')
            for f in faults:
                print('  ' + f)
        else:
            print('PASS: the two looks are written on their elements, built into the page, and its flows are played on four displays')
    except (W.Failed, studio.Refused) as e:
        print('FAIL: ' + str(e))
        faults.append(str(e))
    finally:
        if port:
            try:
                ask(port, '/flow/stop', {'at': 0})
            except Exception:
                pass
        if chrome:
            chrome.close()
        W.stop_helper(helper)
        print('took %.1f s; the helper is stopped; the copy is kept at %s' % (time.time() - began, copy))
    return 1 if faults else 0


if __name__ == '__main__':
    sys.exit(main())
