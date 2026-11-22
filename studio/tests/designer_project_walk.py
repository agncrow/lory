"""The designer's project walk: two projects started in the Design page, one
hosted in Myna and one standing alone, a flow built in the first, the second
run and checked on the device types it is made for, and a project opened.

    python3 -I tests/designer_project_walk.py --scratch FOLDER --ports FROM-TO [--crow CROW] [--drawn DRAWN] [--shots FOLDER]

1. A helper of its own (studio.py serve, a free port) is started with no
   design and a new projects folder under FOLDER (`--projects`), its new
   projects served on the ports said (two at least; none of them in use).
   The Design page opens on the New project screen, as it has no app.
2. Garden notes is made In Myna with the four device types: its app.yaml is
   an embedded app hosted by Myna, made for Web, Phone, VR and AR; Build
   wrote its page, main.co and myna.json. A flow is built on its Home page by
   the page's own controls: an input, a button, an action of custom code
   whose answer the page shows in a stat; Save, then Build: the flow's file,
   the page's code and the custom code's first lines are written.
3. Tide table is made Standalone, AR left out: its app.yaml is an app of its
   own (no host, no services), made for Web, Phone and VR; Build wrote its
   own frame (generated/app_frame.co) and no myna.json. Run the app shows
   Home on Web, Phone and VR alone; the app's page is its own frame, not
   Myna's; Check against the design checks those three and holds.
4. Open a project: a copy of the kit sample's definition, outside the
   projects folder, opened by its folder; the Studio lists it.
5. The helper and Chrome are stopped (the helper's preview with it); the
   folder is kept, and its place said.

Standard library only; the browser is driven through studio.py's Chrome and Tab.
"""
import argparse
import json
import os
import re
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
from designer_acts_walk import Walker, steps  # noqa: E402

DEFAULT_SAMPLE = os.path.abspath(os.path.join(STUDIO, '..', 'packages', 'kit', 'sample'))


def start(projects, ports, crow, tools, drawn, log_into):
    port = free_port()
    args = [sys.executable, '-I', os.path.join(STUDIO, 'studio.py'), 'serve', '--port', str(port), '--projects', projects, '--ports', ports, '--tools', tools]
    if crow:
        args += ['--crow', crow]
    if drawn:
        args += ['--drawn', drawn]
    log = open(os.path.join(log_into, 'helper.log'), 'w')
    p = subprocess.Popen(args, cwd=STUDIO, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    return helper_up(p, port, log.name)


class Checks:
    def __init__(self):
        self.bad = 0

    def that(self, ok, said):
        print(('PASS: ' if ok else 'FAIL: ') + said)
        if not ok:
            self.bad += 1
        return ok


def made(me, name, runs, leave_out, most=420):
    """A project made at the New project screen, as a person makes it."""
    me.wait('!document.getElementById("project").hidden && !!document.querySelector(\'[data-k="np.name"]\')', 30, 'the New project screen')
    me.type('np.name', name)
    me.press('np.runs.' + runs)
    for d in leave_out:
        me.tick('np.device.' + d)
    me.shot('project-new-' + runs)
    began = time.time()
    me.press('np.create')
    # (the screen gone and the new project's design in the page: the status line is written
    # over by what is drawn next, so it is read, not waited on)
    try:
        me.wait('document.getElementById("project").hidden && !!(design.model && design.model.apps && design.model.apps.some((a) => a.name === %s)) && design.app === %s && !!design.page' % (json.dumps(name), json.dumps(re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-'))), most, 'the project made and built')
    except Failed:
        print('  the status line said: ' + str(me.js('document.getElementById("status").textContent')))
        print('  the New project form: ' + json.dumps(me.js('design.project')))
        raise
    print('%s made and built in %.1f s: %s' % (name, time.time() - began, me.js('document.getElementById("status").textContent')))


def yaml_has(path, *lines):
    text = studio.read(path) if os.path.exists(path) else ''
    return all(re.search(r'^' + re.escape(l) + r'\s*$', text, re.M) for l in lines)


def greet_flow(me, app):
    # -- On Home: a name typed, Greet pressed, custom code's greeting shown in a stat --
    me.press('newflow.' + app)
    me.type('nf.name', 'Greet')
    me.type('nf.label', 'A name is typed and the page greets it')
    me.press('nf.page.has')
    me.choose('nf.page', 'Home')
    me.choose('nf.section', 'Start')
    me.press('nf.create')
    me.press('add.input')
    me.type('in.label', 'Name')
    me.type('in.id', 'home-name')
    me.choose('in.kind', 'Text')
    me.type('in.test', 'Ada')
    me.press('add.do')
    me.press('add.press')
    me.type('btn.label', 'Greet')
    me.type('btn.id', 'home-greet')
    me.tick('btn.primary')
    me.press('add.do')
    me.press('add.action')
    me.choose('a.press', 'Greet is pressed')
    me.press('a.kind.custom')
    me.press('a.as.function')
    me.type('a.custom', 'greeting.greeted')
    me.type('a.id', 'greet')
    me.type('a.label', 'Greet the name')
    if me.js('!!document.querySelector(\'[data-k="a.with.home-name"]\')'):
        me.tick('a.with.home-name')
    me.type('a.gives', 'greeting')
    me.choose('a.shape', 'one row')
    me.choose('a.reach', 'to the page')
    me.type('a.columns', 'words')
    me.shot('project-custom-action')
    me.press('add.do')
    me.press('add.component')
    me.choose('c.reads', 'greeting (one row)')
    me.type('c.label', 'Greeting')
    me.type('c.id', 'home-words')
    me.choose('c.column', 'words')
    me.press('add.do')
    steps(me, [('Type into', 'Name (home-name)'), ('Press', 'Greet (home-greet)'), ('See change', 'Greeting (home-words)')])
    me.shot('project-flow')


def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--scratch', required=True, help='the folder the projects folder is made in (a new folder in it)')
    p.add_argument('--ports', required=True, help='FROM-TO: the ports the new projects may be served on (two at least, free)')
    p.add_argument('--sample', default=DEFAULT_SAMPLE, help='the kit sample (lory/packages/kit/sample), whose definition is opened')
    p.add_argument('--tools', default=os.path.abspath(os.path.join(STUDIO, '..', 'packages', 'design')), help='the design package (lory/packages/design)')
    p.add_argument('--crow', default=os.environ.get('CROW', ''), help='the crow the helper runs the design package with')
    p.add_argument('--drawn', default='', help='the drawn page\'s web folder, for the helper')
    p.add_argument('--shots', default='', help='a folder for a few pictures of the walk')
    a = p.parse_args()
    began = time.time()
    into = tempfile.mkdtemp(prefix='designer-project-walk-', dir=os.path.abspath(a.scratch))
    projects = os.path.join(into, 'projects')
    print('projects folder: ' + projects)
    helper, chrome, tab, me = None, None, None, None
    ck = Checks()
    code = 1
    try:
        helper, port = start(projects, a.ports, a.crow, os.path.abspath(a.tools), a.drawn, into)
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
        me.wait('!!(window.design && window.design.offered)', 60, 'the Design page')
        ck.that(me.js('!document.getElementById("project").hidden'), 'with no app, the Design page opens on New project')

        # -- 1. In Myna, all four device types --
        made(me, 'Garden notes', 'myna', [])
        g = os.path.join(projects, 'garden-notes')
        ck.that(yaml_has(os.path.join(g, 'design', 'app.yaml'), '  type: embedded-app', '    application: myna', '  devices: [web, phone, vr, ar]'),
                'Garden notes\' app.yaml: an embedded app, hosted by Myna, made for web, phone, vr, ar')
        ck.that(all(os.path.exists(os.path.join(g, f)) for f in ('main.co', 'myna.json', 'generated/home.co')), 'Build wrote main.co, myna.json and generated/home.co')
        ck.that(me.js('design.app === "garden-notes" && design.page === "home"'), 'the Studio opened Garden notes on Home without a restart')
        built = time.time()
        greet_flow(me, 'garden-notes')
        me.press('#save')
        me.wait('document.getElementById("status").textContent.startsWith("saved")', 60, 'Save')
        me.press('build')
        me.wait('(() => { const s = document.querySelector(".fv-said"); return s && /^built in|^Build found|^not built/.test(s.textContent) && !document.querySelector(\'[data-k="build"]\').disabled; })()', 180, 'Build')
        said = me.js('document.querySelector(".fv-said").textContent')
        print('the flow made, saved and built in %.1f s: %s' % (time.time() - built, said))
        ck.that(said.startswith('built in'), 'Build of the flow: ' + said[:200])
        flow = os.path.join(g, 'design', 'flows', 'greet.yaml')
        ck.that(os.path.exists(flow) and 'custom: greeting.greeted' in studio.read(flow), 'flows/greet.yaml holds the custom action (custom: greeting.greeted)')
        page = studio.read(os.path.join(g, 'generated', 'home.co')) if os.path.exists(os.path.join(g, 'generated', 'home.co')) else ''
        ck.that('home-greet' in page and 'home-words' in page, 'generated/home.co shows Greet and the greeting')
        ck.that(os.path.exists(os.path.join(g, 'custom', 'greeting.co')) and 'greeted' in studio.read(os.path.join(g, 'custom', 'greeting.co')), 'Build wrote custom/greeting.co\'s first lines (greeted)')

        # -- 2. Standalone, AR left out --
        me.press('#projects')
        made(me, 'Tide table', 'none', ['ar'])
        t = os.path.join(projects, 'tide-table')
        app_yaml = os.path.join(t, 'design', 'app.yaml')
        ck.that(yaml_has(app_yaml, '  type: app', '  services: none', '  devices: [web, phone, vr]') and 'host:' not in studio.read(app_yaml),
                'Tide table\'s app.yaml: an app of its own, no host, no services, made for web, phone, vr')
        ck.that(os.path.exists(os.path.join(t, 'generated', 'app_frame.co')) and not os.path.exists(os.path.join(t, 'myna.json')), 'Build wrote its own frame (generated/app_frame.co) and no myna.json')
        ck.that(me.js('design.app === "tide-table"'), 'the Studio opened Tide table without a restart')
        # (shut while the Studio is busy: the project's first Build may still be said)
        me.wait('(() => { const b = document.querySelector(\'[data-k="page.run"]\'); return !!b && !b.disabled; })()', 180, 'Run the app on Tide table\'s page, open to a press')
        ran = time.time()
        me.press('page.run')
        me.wait('document.querySelectorAll("#pv-frames .fv-dev").length > 0', 240, 'the app running')
        shown = me.js('[...document.querySelectorAll("#pv-frames .fv-dev")].map((f) => f.dataset.surface)')
        print('Tide table running in %.1f s, Home shown on: %s' % (time.time() - ran, ', '.join(shown)))
        ck.that(shown == ['web', 'mobile', 'vr'], 'Home is shown on Web, Phone and VR alone (its device types)')
        url = me.js('LoryFlow.state.apps["tide-table"].run.url')
        with urllib.request.urlopen(url + '/home', timeout=30) as r:
            body = r.read().decode('utf-8', 'replace')
        ck.that('Tide table' in body and 'Myna Workbench' not in body, 'its page is its own frame (it names Tide table, not Myna Workbench)')
        me.wait('!!document.querySelector(\'[data-k="page.check"]\') && !document.querySelector(\'[data-k="page.check"]\').disabled', 60, 'Check')
        time.sleep(3)
        me.shot('project-standalone-running')
        me.press('page.check')
        me.wait('!!(design.checked && design.checked["tide-table::home"])', 300, 'the check')
        got = me.js('design.checked["tide-table::home"]')
        print('checked on %s in %s s: %d faults%s' % (', '.join(got.get('checked') or []), got.get('seconds'), len(got.get('faults') or []), (' (' + got['says'] + ')') if got.get('says') else ''))
        for f in got.get('faults') or []:
            print('  %s %s %s: %s' % (f['surface'], f['kind'], f['at'], f['says']))
        ck.that(got.get('checked') == ['web', 'mobile', 'vr'] and not got.get('faults'), 'Check against the design: Home held on Web, Phone and VR')
        me.shot('project-standalone-checked')

        # -- 3. Open a project: the kit sample's definition, outside the projects folder --
        other = os.path.join(into, 'kit-sample')
        os.makedirs(other)
        subprocess.run(['cp', '-R', '-P', os.path.join(os.path.abspath(a.sample), 'design'), other + '/'], check=True)
        me.press('#projects')
        me.type('np.folder', other)
        me.press('np.open')
        me.wait('document.getElementById("project").hidden && design.model.apps.some((x) => x.id === "kit-sample")', 120, 'the project opened')
        ck.that(me.js('JSON.stringify(design.model.apps.map((x) => x.id).sort())') == '["garden-notes","kit-sample","tide-table"]', 'Open a project: the kit sample is listed beside the two made')
        code = 0 if not ck.bad else 1
        print('%d checks failed; controls pressed: %d, typed into: %d, choices: %d' % (ck.bad, me.presses, me.typed, me.chosen))
    except (Failed, studio.Refused) as e:
        print('FAIL: ' + str(e))
        if me:
            try:
                me.shot('project-failed')
                for line in tab.said():
                    print('  the page logged: ' + line[:300])
            except Exception:
                pass
    finally:
        if chrome:
            chrome.close()
        stop_helper(helper)
        print('took %.1f s; the helper is stopped; the folder is kept at %s' % (time.time() - began, into))
    return code


if __name__ == '__main__':
    sys.exit(main())
