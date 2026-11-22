"""The designer's palette walk: components picked from the kit's manifests, their looks set in the property panel, and the app's links.

    python3 -I tests/designer_palette_walk.py --scratch FOLDER [--sample KIT-SAMPLE] [--crow CROW] [--tools T] [--drawn D] [--shots S]

1. A working copy of the kit sample is made in a new folder under FOLDER, as
   the acts walk makes it, and with a copy of the kit of its own beside it
   (its crow_modules/kit points there). A manifest the kit does not have is
   put in that copy: a badge (manifests/badge.yaml), with a look, `tone`.
2. A helper of its own (studio.py serve, a free port) is started with the
   copy's design and the Design page opened on the Things page in a headless
   Chrome. In Components (the palette) every manifest's component is listed;
   the badge, which no code of the designer names, is pressed, and its tone
   set in the property panel; a chip is added and its tone set; a notice is
   added and its manifest's sample taken whole. Save writes pages/things.yaml,
   which must hold the three, each with the look picked.
3. The page is opened again on the flow Change thing, which takes from other
   flows, and the app's links shown: Add thing among what it takes from, List
   things among who takes from it; Add thing pressed shows its own links, and
   Open the flow opens it.
4. The helper and Chrome are stopped; the copy is kept, and its place said.
"""
import argparse
import json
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
from designer_walk import Failed, Person, start_helper, stop_helper  # noqa: E402

DEFAULT_SAMPLE = os.path.abspath(os.path.join(STUDIO, '..', 'packages', 'kit', 'sample'))
APP = 'kit-sample'

BADGE = """# A word or two beside a heading. It is not one of the kit's own: the
# palette walk puts it in its copy of the kit, to see a manifest the
# designer's code never names come into its palette. Its look is its tone.
component:
  id: badge
  label: Badge
  draws: badge
  role: shows
  shows: value
  page: "views.chip[{id}, {label}, 'plain']"
  known-by: { class: kit-chip }
  forms:
    web: { of: 'kit.views.chip' }
    mobile: { of: 'kit.views.chip' }
    vr: { lory: display.chip }
    ar: { lory: display.chip }
  looks:
    - id: tone
      label: Tone
      default: quiet
      options: [quiet, loud]
      page:
        quiet: "views.chip[{id}, {label}, 'plain']"
        loud: "views.chip[{id}, {label}, 'accent']"
  sample: { label: New, look: { tone: loud } }
"""


def working_copy(sample, scratch):
    into = tempfile.mkdtemp(prefix='designer-palette-walk-', dir=scratch)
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
    # (a kit of the copy's own, without its sample, and a manifest more in it)
    real = os.path.realpath(os.path.join(sample, 'crow_modules', 'kit'))
    kit = os.path.join(into, 'kit')
    os.makedirs(kit)
    for name in sorted(os.listdir(real)):
        if name not in ('sample', '.crow', '.crow_build'):
            subprocess.run(['cp', '-R', '-P', os.path.join(real, name), kit + '/'], check=True)
    with open(os.path.join(kit, 'manifests', 'badge.yaml'), 'w', encoding='utf-8') as f:
        f.write(BADGE)
    os.remove(os.path.join(mods, 'kit'))
    os.symlink(kit, os.path.join(mods, 'kit'))
    return copy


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
    copy = working_copy(os.path.abspath(a.sample), os.path.abspath(a.scratch))
    print('working copy: ' + copy)
    helper, chrome, faults = None, None, []
    try:
        helper, port = start_helper(copy, a.crow, os.path.abspath(a.tools), a.drawn)
        print('helper: http://127.0.0.1:%d/studio/design.html (pid %d)' % (port, helper.pid))
        chrome = studio.Chrome(size=(1600, 1000))
        tab = chrome.tab()
        tab.ask('Page.enable')
        tab.ask('Runtime.enable')
        tab.ask('Emulation.setDeviceMetricsOverride', {'width': 1600, 'height': 1000, 'deviceScaleFactor': 1, 'mobile': False})
        if a.shots:
            os.makedirs(a.shots, exist_ok=True)
        me = Person(tab, a.shots)

        # -- the palette, from the kit's manifests --
        tab.ask('Page.navigate', {'url': 'http://127.0.0.1:%d/studio/design.html?page=%s.things' % (port, APP)})
        me.wait('!!(window.design && window.design.model && document.querySelector(\'[data-k="part.button"]\'))', 40, 'the Design page and its palette')
        me.press('[data-show="parts"]')
        listed = me.js('[...document.querySelectorAll(\'#parts [data-k^="part."]\')].map((b) => b.dataset.k.slice(5))')
        kit = sorted(n[:-5] for n in os.listdir(os.path.join(copy, 'crow_modules', 'kit', 'manifests')) if n.endswith('.yaml'))
        draws = me.js('design.model.apps.find((a) => a.id === "%s").kit.parts.map((p) => p.draws)' % APP)
        print('the palette lists %d kinds; the kit has %d manifests (%s)' % (len(listed), len(kit), ', '.join(kit)))
        missing = [d for d in draws if d != 'group' and d not in listed]
        if missing:
            faults.append('the palette does not list %s' % ', '.join(missing))
        if 'badge' not in listed:
            faults.append('the badge, a manifest put in the copy\'s kit, is not in the palette')
        picks = [('badge', 'prop.look.tone.loud', None), ('chip', 'prop.look.tone.down', None), ('notice', None, 'prop.sample')]
        for kind, look, sample in picks:
            me.press('part.' + kind)
            sel = me.js('design.sel')
            if look:
                me.press(look)
            if sample:
                me.press(sample)
            print('%s added as %s: its panel offers %s' % (kind, sel, ', '.join(me.js('[...document.querySelectorAll(\'#props [data-k^="prop.look."], #props [data-k="prop.sample"]\')].map((b) => b.dataset.k.slice(5) + (b.getAttribute("aria-pressed") === "true" ? " (on)" : ""))'))))
        me.shot('palette-picked')
        problems = me.js('[...document.querySelectorAll("#problems li")].map((l) => l.textContent)')
        print('Problems: ' + '; '.join(problems))
        me.press('#save')
        me.wait('document.getElementById("status").textContent.startsWith("saved")', 60, 'Save')
        page = studio.read(os.path.join(copy, 'design', 'pages', 'things.yaml'))
        held, at = {}, ''
        for l in page.splitlines():
            m = re.match(r'\s+- id: (\S+)', l)
            if m:
                at = m.group(1)
                held[at] = {}
            m = re.match(r'\s+(type|label|look): (.*)$', l)
            if m and at:
                held[at][m.group(1)] = m.group(2)
        want = {'things-badge-1': {'type': 'badge', 'label': 'Badge', 'look': '{ tone: loud }'},
                'things-chip-1': {'type': 'chip', 'label': 'Chip', 'look': '{ tone: down }'},
                'things-notice-1': {'type': 'notice', 'label': 'Saved', 'look': '{ tone: success }'}}
        for k, v in want.items():
            print('  pages/things.yaml: %s %s' % (k, json.dumps(held.get(k))))
            if held.get(k) != v:
                faults.append('pages/things.yaml holds %s as %s, not %s' % (k, json.dumps(held.get(k)), json.dumps(v)))
        said = studio.read(os.path.join(copy, 'design', 'pages', 'things.yaml')) and me.js('JSON.stringify((LoryFlow.state.apps["%s"].desc.pages || []).flatMap((p) => p.faults || []))' % APP)
        print('the reader\'s faults of the pages after Save: ' + said)

        # -- the app's links, for a flow that takes from another --
        tab.ask('Page.navigate', {'url': 'http://127.0.0.1:%d/studio/design.html?flow=%s.change-thing' % (port, APP)})
        me.wait('!!document.querySelector(\'[data-k="mode.links"]\')', 40, 'the flow Change thing')
        me.press('mode.links')
        me.wait('!!document.querySelector(".fv-lgraph")', 10, 'the links')
        ins = me.js('[...document.querySelectorAll(".fv-lin .fv-lcard")].map((c) => c.innerText.replace(/\\n/g, ": "))')
        outs = me.js('[...document.querySelectorAll(".fv-lout .fv-lcard")].map((c) => c.innerText.replace(/\\n/g, ": "))')
        print('Change thing takes from: ' + ' | '.join(ins))
        print('who takes from Change thing: ' + ' | '.join(outs))
        me.shot('links-change-thing')
        if not any(x.startswith('Add thing') for x in ins):
            faults.append('Add thing is not among what Change thing takes from')
        if not any(x.startswith('List things') for x in outs):
            faults.append('List things is not among who takes from Change thing')
        me.press('links.in.add-thing')
        title = me.js('document.querySelector(".fv-links-view h1").textContent')
        print('pressed Add thing: ' + title)
        if title != 'Links of the flow Add thing':
            faults.append('pressing Add thing showed %r' % title)
        me.press('links.open')
        mode = me.js('LoryFlow.state.mode + " " + LoryFlow.state.open')
        print('Open the flow: ' + mode)
        if mode != 'flow %s::add-thing' % APP:
            faults.append('Open the flow came to %r' % mode)
        for line in tab.said():
            print('  the page logged: ' + line[:300])
        if faults:
            print('FAIL:')
            for f in faults:
                print('  ' + f)
        else:
            print('PASS: the palette lists the kit\'s manifests (the badge too), their looks are set in the property panel and saved, and the links of Change thing are shown')
        print('controls pressed: %d' % me.presses)
    except (Failed, studio.Refused) as e:
        print('FAIL: ' + str(e))
        faults.append(str(e))
    finally:
        if chrome:
            chrome.close()
        stop_helper(helper)
        print('took %.1f s; the helper is stopped; the working copy is kept at %s' % (time.time() - began, copy))
    return 1 if faults else 0


if __name__ == '__main__':
    sys.exit(main())
