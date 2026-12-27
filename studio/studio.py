#!/usr/bin/env python3
"""Lory Studio, from a shell.

    python3 studio.py serve [BUILD]        the Studio's page on http://localhost:3990/studio/ (and a
                                           web build's folder beside it, at /), with the helper the
                                           page's "real headset" panel speaks to
    python3 studio.py walk WALK.json       a walk taken in a headless browser's made-up headset: its
                                           steps told, its pictures held to the ones kept beside it
                                           (WALK.shots/), `--update` to keep the new ones instead,
                                           `--throttle 4` its CPU slowed four times (a headset's)
    python3 studio.py profile WALK.json    where a frame's time goes once the walk is taken: by kind
                                           (memory, JSON, Crow's runtime, the program) and by function
    python3 studio.py device state         the headset on the cable: what it is, what it shows
    python3 studio.py device open URL      a page opened in its browser (this Mac's port reached)
    python3 studio.py device shot FILE     a picture of what its display shows, both eyes
    python3 studio.py device record        its page's doings in VR kept from now on
    python3 studio.py device take FILE     the recording taken (played back in the Studio's page, or
                                           by a walk's `replay` step), and how its frames went
    python3 studio.py device cost          how the frames recorded so far went (how many a second, what each cost)
    python3 studio.py device profile       where its frames' time goes, watched a few seconds (worn, in VR)
    python3 studio.py device eval JS       JavaScript run in its page
    python3 studio.py device awake|rest    its display kept lit off the face, and given back
    python3 studio.py device serve         the helper alone, for a Studio's page that some site serves

Nothing is installed or downloaded: the browser is this Mac's Chrome
(LORY_CHROME names another), held to this machine and to the page it is given
(`held_to`), the cable tool is `adb` where one is installed,
and the rest is Python's own library. The headset tools only read, but for
`open` (a page shown), `record` and `eval` (scripts run in the page shown)
and `awake` (the headset's wear sensor answered for: `rest` gives it back).
"""
import argparse
import atexit
import base64
import http.server
import json
import os
import re
import shlex
import shutil
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
# (run with `python3 -I`, a script's own folder is not looked in)
sys.path.insert(0, HERE)
import flowtools  # noqa: E402
WEB = os.path.join(HERE, 'web')
CHROME = os.environ.get('LORY_CHROME') or '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
ADB = os.environ.get('LORY_ADB') or shutil.which('adb') or '/opt/homebrew/bin/adb'
PORT = 3990
DEVTOOLS = 9333
# (the most the helper takes in one request: a design's file is a few KB, its
# samples a few MB)
MOST_BODY = 64 << 20
TYPES = {'.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8',
         '.wasm': 'application/wasm', '.json': 'application/json', '.png': 'image/png', '.jpg': 'image/jpeg',
         '.svg': 'image/svg+xml', '.ico': 'image/x-icon', '.txt': 'text/plain; charset=utf-8', '.map': 'application/json'}


def read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def write_whole(path, text):
    """A file's text written beside its place, then put there in one step:
    who reads it finds the text it had or the new one, never a part of
    either. Of two saves of it at once each writes a file of its own, so
    the later one stands whole."""
    part = '%s.%d-%d.part' % (path, os.getpid(), threading.get_ident())
    try:
        with open(part, 'w', encoding='utf-8') as f:
            f.write(text)
        os.replace(part, path)
    except BaseException:
        if os.path.isfile(part):
            os.remove(part)
        raise


def yaml_files(folder):
    """A design's files, named from its folder: every .yaml in it, but the
    hidden ones (an editor's lock on a file it has open, macOS's own `._`
    beside one, what .removed/ keeps), which are none of the design's."""
    names = []
    for root, dirs, files in os.walk(folder):
        dirs[:] = sorted(d for d in dirs if not d.startswith('.'))
        names += [os.path.relpath(os.path.join(root, f), folder) for f in sorted(files) if f.endswith('.yaml') and not f.startswith('.')]
    return names


class Refused(Exception):
    """Something that could not be done, said in a line."""


def ended_with(code=None):
    """Ended by its pid (SIGTERM) or with its terminal (SIGHUP), a program of
    the Studio's ends as it does by Ctrl-C: the browser, the previews and the
    folders it made go with it. One told to outlive its terminal (nohup)
    does, and a program with an ending of its own keeps it."""
    def end(n, _):
        # (once: another while it ends would cut that short)
        for one in (signal.SIGTERM, signal.SIGHUP):
            signal.signal(one, signal.SIG_IGN)
        sys.exit(128 + n if code is None else code)
    if threading.current_thread() is threading.main_thread():
        for one in (signal.SIGTERM, signal.SIGHUP):
            if signal.getsignal(one) == signal.SIG_DFL:
                signal.signal(one, end)


# ---- the kit a design is built with ----

def kit_of(design):
    """The kit whose manifests a design's components are read from: the
    app's own link to it (crow_modules/kit beside design/), a kit folder of
    the app's own, else Lory's own kit beside the Studio. The design
    package's describe looks in the same places first."""
    app = os.path.dirname(os.path.abspath(design))
    for one in (os.path.join(app, 'crow_modules', 'kit'), os.path.join(app, 'kit'), os.path.join(HERE, '..', 'packages', 'kit')):
        if os.path.isdir(os.path.join(one, 'manifests')):
            return os.path.realpath(one)
    return ''


def kit_files(design):
    """{'folder': the kit, 'files': {name: text}} of its manifests/*.yaml
    (no folder, and no files, where there is no kit)."""
    kit = kit_of(design)
    files = {}
    if kit:
        folder = os.path.join(kit, 'manifests')
        for name in sorted(os.listdir(folder)):
            if name.endswith('.yaml') and not name.startswith('.'):
                files[name] = read(os.path.join(folder, name))
    return {'folder': kit, 'files': files}


# ---- a browser's page, spoken to over its debugging socket ----

class Tab:
    def __init__(self, ws_url, timeout=30):
        u = urllib.parse.urlparse(ws_url)
        self.rest = bytearray()   # what has come and is not read yet
        self.part = b''           # a message's frames so far, where it comes in several
        self.n = 0
        self.events = []
        till = time.monotonic() + timeout
        try:
            self.s = socket.create_connection((u.hostname, u.port), timeout=timeout)
            key = base64.b64encode(os.urandom(16)).decode()
            self.s.sendall(('GET %s HTTP/1.1\r\nHost: %s:%d\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n'
                            'Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n' % (u.path, u.hostname, u.port, key)).encode())
            while b'\r\n\r\n' not in self.rest:
                self._more(till)
        except OSError as e:
            raise Refused('the browser did not answer on its debugging socket: %s' % e)
        head, _, self.rest = self.rest.partition(b'\r\n\r\n')
        first = bytes(head.split(b'\r\n', 1)[0])
        if b' 101 ' not in first:
            raise Refused('the browser refused its debugging socket: %s' % first.decode('latin-1'))

    def _send(self, op, data):
        n = len(data)
        if n < 126:
            h = struct.pack('!BB', 0x80 | op, 0x80 | n)
        elif n < 65536:
            h = struct.pack('!BBH', 0x80 | op, 0x80 | 126, n)
        else:
            h = struct.pack('!BBQ', 0x80 | op, 0x80 | 127, n)
        # (a client's frame is masked; a mask of zeros leaves the bytes as they are)
        self.s.sendall(h + b'\x00\x00\x00\x00' + data)

    def _more(self, till):
        """What comes next, waited for until `till`."""
        left = till - time.monotonic()
        if left <= 0:
            raise socket.timeout('timed out')
        self.s.settimeout(left)
        got = self.s.recv(1 << 18)
        if not got:
            raise Refused('the browser closed its debugging socket')
        self.rest += got

    def _frame(self, till):
        """The next frame: whether it is its message's last, its kind and its
        bytes. It is taken once all of it has come: an asking given up part
        way leaves what came for the next to read on from."""
        while True:
            r, n, at = self.rest, None, 2
            if len(r) >= 2:
                n = r[1] & 0x7f
                if n >= 126:
                    at = 4 if n == 126 else 10
                    n = int.from_bytes(r[2:at], 'big') if len(r) >= at else None
            if n is not None and len(r) >= at + n:
                first, body = r[0], bytes(r[at:at + n])
                del r[:at + n]
                return bool(first & 0x80), first & 0x0f, body
            self._more(till)

    def _message(self, till):
        while True:
            last, op, body = self._frame(till)
            if op == 9:
                self._send(10, body)
            elif op == 8:
                raise Refused('the browser closed its debugging socket')
            elif op in (0, 1, 2):
                self.part = self.part + body if self.part else body
                if last:
                    whole, self.part = self.part, b''
                    return json.loads(whole.decode('utf-8'))

    # (`timeout` is for the answer, however much the page says meanwhile)
    def ask(self, method, params=None, timeout=30):
        self.n += 1
        mine = self.n
        till = time.monotonic() + timeout
        try:
            self.s.settimeout(timeout)
            self._send(1, json.dumps({'id': mine, 'method': method, 'params': params or {}}).encode('utf-8'))
            while True:
                m = self._message(till)
                if m.get('id') == mine:
                    if 'error' in m:
                        raise Refused('%s: %s' % (method, m['error'].get('message', m['error'])))
                    return m.get('result', {})
                if 'method' in m:
                    self.events.append(m)
        except socket.timeout:
            raise Refused('%s was not answered in %g s' % (method, timeout))
        except OSError as e:
            raise Refused('the browser is gone from its debugging socket: %s' % e)

    def evaluate(self, js, timeout=30, gesture=False):
        """An expression's value (a promise's, once kept), as JSON gives it."""
        r = self.ask('Runtime.evaluate', {'expression': js, 'awaitPromise': True, 'returnByValue': True, 'userGesture': gesture}, timeout)
        if 'exceptionDetails' in r:
            d = r['exceptionDetails']
            raise Refused('the page threw: %s' % (d.get('exception', {}).get('description') or d.get('text') or json.dumps(d)[:400]))
        return r.get('result', {}).get('value')

    def said(self):
        """What the page logged as errors, and what it threw, since last asked."""
        out = []
        for m in self.events:
            if m['method'] == 'Runtime.exceptionThrown':
                d = m['params']['exceptionDetails']
                out.append('threw: ' + (d.get('exception', {}).get('description') or d.get('text', '')))
            elif m['method'] == 'Runtime.consoleAPICalled' and m['params'].get('type') in ('error', 'warning'):
                out.append(m['params']['type'] + ': ' + ' '.join(str(a.get('value', a.get('description', ''))) for a in m['params'].get('args', [])))
        self.events = []
        return out

    def close(self):
        try:
            self.s.close()
        except OSError:
            pass


def pages(port):
    with urllib.request.urlopen('http://127.0.0.1:%d/json/list' % port, timeout=6) as r:
        return [t for t in json.load(r) if t.get('type') == 'page']


# ---- this Mac's Chrome, headless ----

def held_to(*pages):
    """The words that hold a browser to this machine. It uses no proxy, and any other host, named or
    numbered, is one it cannot find: what a page asks for elsewhere (a map's pictures) is refused
    before anything is sent, and so are the browser's own requests to its makers. The hosts of
    `pages`, addresses it is to open besides (an app that another machine serves), are let by."""
    hosts = ['127.0.0.1', 'localhost']
    for page in pages:
        host = urllib.parse.urlsplit(page or '').hostname or ''
        if re.fullmatch('[a-z0-9.:_-]+', host) and host not in hosts:
            hosts.append(host)
    return ['--no-proxy-server', '--host-resolver-rules=MAP * ~NOTFOUND' + ''.join(', EXCLUDE ' + h for h in hosts)]


class Chrome:
    def __init__(self, show=False, size=(1280, 900), at=''):
        if not os.path.exists(CHROME):
            raise Refused('no Chrome at %s (LORY_CHROME names another)' % CHROME)
        ended_with()
        self.p = None
        self.dir = tempfile.mkdtemp(prefix='lory-studio-')
        atexit.register(self.close)
        args = [CHROME, '--remote-debugging-port=0', '--user-data-dir=' + self.dir, '--no-first-run', '--no-default-browser-check',
                '--disable-extensions', '--mute-audio', '--hide-scrollbars', '--window-size=%d,%d' % size, '--ignore-gpu-blocklist',
                '--disable-background-timer-throttling', '--disable-renderer-backgrounding', '--disable-backgrounding-occluded-windows',
                *held_to(at), 'about:blank']
        if not show:
            args.insert(1, '--headless=new')
        self.p = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        # (the port it listens on is the first line of a file it writes: whole once the second line has begun)
        told = os.path.join(self.dir, 'DevToolsActivePort')
        till = time.time() + 20
        said = ''
        while '\n' not in said:
            if time.time() > till or self.p.poll() is not None:
                self.close()
                raise Refused('Chrome did not start')
            time.sleep(0.05)
            said = read(told) if os.path.exists(told) else ''
        self.port = int(said.split('\n')[0])

    def tab(self):
        till = time.time() + 10
        while True:
            found = pages(self.port)
            if found:
                return Tab(found[0]['webSocketDebuggerUrl'])
            if time.time() > till:
                raise Refused('Chrome opened no page')
            time.sleep(0.1)

    def close(self):
        if self.p and self.p.poll() is None:
            self.p.terminate()
            try:
                self.p.wait(5)
            except subprocess.TimeoutExpired:
                self.p.kill()
                self.p.wait()
        self.p = None
        shutil.rmtree(self.dir, ignore_errors=True)


# ---- the headset on the cable ----

def adb(*args, timeout=20, text=True):
    if not ADB or not os.path.exists(ADB):
        raise Refused('no `adb` is installed here (the cable tool: `brew install android-platform-tools` is one way)')
    try:
        r = subprocess.run([ADB] + list(args), capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise Refused('adb %s was not answered' % args[0])
    if r.returncode != 0:
        raise Refused((r.stderr or r.stdout).decode('utf-8', 'replace').strip() or 'adb %s failed' % args[0])
    return r.stdout.decode('utf-8', 'replace') if text else r.stdout


class Headset:
    """The headset's browser page, reached through the cable; one socket kept."""

    def __init__(self):
        self.lock = threading.Lock()
        self.held = None
        self.held_id = ''
        self.forwarded = False

    def name(self):
        for line in adb('devices', '-l').split('\n')[1:]:
            parts = line.split()
            if len(parts) >= 2 and parts[1] == 'device':
                model = [p[6:] for p in parts if p.startswith('model:')]
                return (model[0] if model else parts[0]).replace('_', ' ')
            if len(parts) >= 2 and parts[1] == 'unauthorized':
                raise Refused('the headset is on the cable but has not allowed this Mac (put it on and allow USB debugging)')
        raise Refused('no headset is on the cable (Developer Mode on, the cable in, USB debugging allowed in the headset)')

    def reverses(self):
        out = []
        for line in adb('reverse', '--list').split('\n'):
            parts = line.split()
            if len(parts) >= 3 and parts[1].startswith('tcp:') and parts[1] == parts[2]:
                out.append(int(parts[1][4:]))
        return sorted(out)

    def awake(self):
        return 'mWakefulness=Awake' in adb('shell', 'dumpsys', 'power')

    def forward(self):
        if not self.forwarded:
            adb('forward', 'tcp:%d' % DEVTOOLS, 'localabstract:chrome_devtools_remote')
            self.forwarded = True
            atexit.register(self.unforward)

    def unforward(self):
        if self.forwarded:
            self.forwarded = False
            try:
                adb('forward', '--remove', 'tcp:%d' % DEVTOOLS)
            except Refused:
                pass

    def tabs(self):
        self.forward()
        try:
            return pages(DEVTOOLS)
        except OSError:
            return []

    def tab(self, prefix=''):
        """The page spoken to: the one at `prefix`, else the first one this Mac serves, else the first."""
        found = self.tabs()
        if not found:
            raise Refused('the headset\'s browser shows no page (is the browser open there?)')
        local = [t for t in found if t.get('url', '').startswith(('http://localhost', 'http://127.0.0.1'))]
        pick = ([t for t in found if prefix and t.get('url', '').startswith(prefix)] or local or found)[0]
        if self.held is None or self.held_id != pick['id']:
            if self.held:
                self.held.close()
            self.held = Tab(pick['webSocketDebuggerUrl'], timeout=10)
            self.held_id = pick['id']
        return self.held, pick

    def run(self, js, timeout=15, prefix='', gesture=False):
        with self.lock:
            try:
                tab, _ = self.tab(prefix)
                return tab.evaluate(js, timeout, gesture)
            except (OSError, Refused):
                if self.held:
                    self.held.close()
                self.held = None
                raise

    def state(self):
        out = {'device': None, 'reverses': [], 'tabs': [], 'recording': None}
        try:
            out['device'] = self.name()
            out['reverses'] = self.reverses()
            out['worn'] = self.awake()
            out['tabs'] = [{'url': t.get('url', ''), 'title': t.get('title', '')} for t in self.tabs()]
            if out['tabs'] and out['worn']:
                try:
                    out['recording'] = self.run('window.LoryHeadset && LoryHeadset.kept ? LoryHeadset.told(LoryHeadset.kept) : null', timeout=3)
                except Refused:
                    pass
        except Refused as e:
            out['why'] = str(e)
        return out

    def open(self, url):
        u = urllib.parse.urlparse(url)
        if u.scheme not in ('http', 'https'):
            raise Refused('a page\'s address begins http:// or https://')
        if u.hostname in ('localhost', '127.0.0.1') and u.port and u.port not in self.reverses():
            adb('reverse', 'tcp:%d' % u.port, 'tcp:%d' % u.port)
        missed = ''
        with self.lock:
            try:
                tab, _ = self.tab()
                missed = tab.ask('Page.navigate', {'url': url}, 10).get('errorText', '')
                # (and, once there, loaded again past the browser's cache: a
                # Quest's keeps a page's scripts and its build a while, and a
                # page changed on this Mac would be seen there as it was)
                if not missed:
                    time.sleep(2.0)
                    tab.ask('Page.reload', {'ignoreCache': True}, 10)
            except (OSError, Refused):
                if self.held:
                    self.held.close()
                self.held = None
                # (the headset's own shell reads what `adb shell` is given: the address is one word of it,
                # whatever `&` or `;` it holds)
                adb('shell', 'am', 'start', '-a', 'android.intent.action.VIEW', '-d', shlex.quote(url))
        if missed:
            raise Refused('the headset\'s browser could not open %s (%s)' % (url, missed))
        return {'url': url}

    def record(self, keep=False):
        script = read(os.path.join(WEB, 'headset.js'))
        js = script + '\n;(' + ('(LoryHeadset.kept && LoryHeadset.kept.live) || ' if keep else '') + 'LoryHeadset.record()), location.href'
        return {'url': self.run(js, 15)}

    def take(self):
        got = self.run('window.LoryHeadset ? JSON.stringify(LoryHeadset.take()) : "null"', 60)
        return json.loads(got or 'null')

    def latest(self, since):
        return self.run('window.LoryHeadset ? LoryHeadset.latest(%s) : null' % json.dumps(float(since)), 4)

    def shot(self):
        png = adb('exec-out', 'screencap', '-p', timeout=30, text=False)
        if not png.startswith(b'\x89PNG'):
            raise Refused('the headset gave no picture of its display (asleep it gives none: worn, or kept awake, it does)')
        return png


# ---- the Studio's page served, a build's folder beside it, and the helper ----

def local(origin):
    u = urllib.parse.urlparse(origin or '')
    return u.scheme in ('http', 'https') and u.hostname in ('localhost', '127.0.0.1', '[::1]', '::1')


# ---- projects: a folder new ones are made in, and the designs opened while the Studio runs ----

DEVICES = ('web', 'phone', 'vr', 'ar')


def port_of(design):
    """The port a design's app.yaml serves its app on (serve: port), 0 for none."""
    said = flowtools.app_says(design, 'serve', 'port')
    return int(said) if isinstance(said, str) and re.fullmatch('[0-9]+', said) else 0


def shell_design(design):
    """Whether a design is a shell's (Myna's: `type: shell`), whose design a hosted app's check reads first."""
    return flowtools.app_says(design, 'type') == 'shell'


def hosts_of(design, listed):
    """The shells' designs a hosted app's check reads before its own: those the Studio lists, else
    Myna's own beside the package the app links (crow_modules/myna/../design); none for an app that
    stands alone."""
    if flowtools.app_says(design, 'host', 'application') != 'myna':
        return []
    shells = [d for d in listed if shell_design(d)]
    if shells:
        return shells
    beside = os.path.join(os.path.dirname(os.path.abspath(design)), 'crow_modules', 'myna', '..', 'design')
    return [os.path.realpath(beside)] if os.path.isfile(os.path.join(beside, 'app.yaml')) else []


def answers(port):
    """Whether something listens on a port of this Mac."""
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex(('127.0.0.1', port)) == 0


class Projects:
    """The designs the Design page shows (the `--spec` folders, then each project made or opened since
    the Studio started, in that order: a design's place in the list is its `at`), the folder a new one
    is made in (`--projects`), the ports a new one may take, and the packages new.co links."""

    # (a new one's port is taken once its app.yaml is written: made one at a time, no two are given the same)
    making = threading.Lock()

    def __init__(self, spec, folder='', ports=(4000, 4099), workspaces=(), packages=None):
        self.spec = spec
        self.folder = folder
        self.ports = ports
        self.workspaces = list(workspaces)
        self.packages = packages or {}
        self.lock = threading.Lock()

    def listed(self):
        with self.lock:
            return list(self.spec)

    def of(self, at, folder=''):
        """The design an ask is of: the one at its place in the list, or the FOLDER the page read it
        from, where the ask says that too, wherever it stands now. A page left open while the Studio is
        started again on other designs knows the places of the old ones: what it saves is none of theirs."""
        listed = self.listed()
        if folder:
            for one in listed:
                if os.path.realpath(one) == os.path.realpath(folder):
                    return one
            raise Refused('this Studio does not have %s open now: nothing there is read or written until it is opened again' % folder)
        try:
            return listed[int(at)]
        except (ValueError, IndexError, TypeError):
            raise Refused('there is no design folder ' + str(at))

    def offered(self):
        """What the New project screen offers: where a project is made, the workspaces, the device types."""
        found = []
        if self.folder and os.path.isdir(self.folder):
            for name in sorted(os.listdir(self.folder)):
                design = os.path.join(self.folder, name, 'design')
                if not name.startswith('.') and os.path.isfile(os.path.join(design, 'app.yaml')):
                    found.append({'name': name, 'folder': os.path.join(self.folder, name), 'design': design})
        return {'folder': self.folder, 'designs': self.listed(), 'found': found, 'workspaces': [{'folder': w, 'name': os.path.basename(w.rstrip(os.sep)) or w} for w in self.workspaces],
                'devices': list(DEVICES), 'ports': list(self.ports), 'myna': bool(self.packages.get('myna'))}

    def joined(self, design):
        """A design folder put in the list (once): its place."""
        design = os.path.abspath(design)
        with self.lock:
            for i, one in enumerate(self.spec):
                if os.path.realpath(one) == os.path.realpath(design):
                    return i
            self.spec.append(design)
            return len(self.spec) - 1

    def free_port(self):
        """The first port of the range that no design listed serves on and nothing answers on."""
        taken = {port_of(d) for d in self.listed()}
        if self.folder and os.path.isdir(self.folder):
            for name in os.listdir(self.folder):
                taken.add(port_of(os.path.join(self.folder, name, 'design')))
        for port in range(self.ports[0], self.ports[1] + 1):
            if port not in taken and not answers(port):
                return port
        raise Refused('no port is free from %d to %d for a new project (serve --ports FROM-TO names others)' % self.ports)

    def opened(self, folder):
        """A project's folder (or its design/) opened: it must hold design/app.yaml."""
        folder = os.path.abspath(os.path.expanduser(str(folder or '').strip()))
        design = folder if os.path.basename(folder) == 'design' else os.path.join(folder, 'design')
        if not os.path.isfile(os.path.join(design, 'app.yaml')):
            raise Refused('%s holds no design/app.yaml: a project is a folder with a design/ in it' % folder)
        return {'at': self.joined(design), 'design': design}

    def made(self, tools, body):
        """A new project: new.co writes its skeleton in a folder of its own under the projects folder,
        Build builds it, and its design joins the list."""
        if not self.folder:
            raise Refused('the Studio was given no folder to make projects in: python3 studio.py serve --projects FOLDER')
        name = str(body.get('name', '')).strip()
        pid = re.sub(r'^-+|-+$', '', re.sub(r'[^a-z0-9]+', '-', name.lower()))
        if not name or not pid or not pid[0].isalpha():
            raise Refused('a project is named in words that start with a letter')
        host = 'myna' if body.get('runs') == 'myna' else 'none'
        services = 'myna' if host == 'myna' or body.get('services') == 'myna' else 'none'
        devices = [d for d in DEVICES if d in (body.get('devices') or [])]
        if not devices:
            raise Refused('a project is made for one device type at least: Web, Phone, VR or AR')
        workspace = str(body.get('workspace') or '')
        if workspace and workspace not in self.workspaces:
            raise Refused('%s is not a workspace the Studio was given (serve --workspace FOLDER)' % workspace)
        if services == 'none':
            workspace = ''
        target = os.path.join(self.folder, pid)
        with self.making:
            if os.path.exists(target):
                raise Refused('%s is there already: a new project is made in a folder of its own (open it instead, or give another name)' % target)
            port = self.free_port()
            made = tools.new_project(target, pid, name, port, host, services, devices, workspace, self.packages)
        if not made['ok']:
            return made
        made['at'] = self.joined(os.path.join(target, 'design'))
        made['built'] = tools.build(os.path.join(target, 'design'))
        return made


def handler(build, headset, spec=(), tools=None, projects=None):
    projects = projects or Projects(list(spec))
    spec = projects.spec
    removing = threading.Lock()

    class Handler(http.server.BaseHTTPRequestHandler):
        server_version = 'LoryStudio'
        protocol_version = 'HTTP/1.1'

        def log_message(self, *a):
            pass

        def send(self, code, body, kind='text/plain; charset=utf-8', more=None):
            if isinstance(body, str):
                body = body.encode('utf-8')
            self.send_response(code)
            self.send_header('Content-Type', kind)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            origin = self.headers.get('Origin')
            if origin and local(origin):
                self.send_header('Access-Control-Allow-Origin', origin)
                self.send_header('Vary', 'Origin')
            for k, v in (more or {}).items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != 'HEAD':
                self.wfile.write(body)

        # (the helper is this Mac's alone: asked by its own name, from a
        # page of its own, with a header no other site's page may send)
        def allowed(self):
            host = (self.headers.get('Host') or '').rsplit(':', 1)[0]
            if host not in ('localhost', '127.0.0.1', '[::1]'):
                return False
            origin = self.headers.get('Origin')
            return (not origin or local(origin)) and self.headers.get('X-Lory-Studio') == '1'

        def do_OPTIONS(self):
            origin = self.headers.get('Origin')
            if not local(origin):
                return self.send(403, 'not from here')
            self.send(204, b'', more={'Access-Control-Allow-Methods': 'GET, POST', 'Access-Control-Allow-Headers': 'X-Lory-Studio, Content-Type', 'Access-Control-Max-Age': '600'})

        def device(self, path, query, body):
            if not self.allowed():
                return self.send(403, 'the helper answers the Studio\'s page of this Mac only')
            try:
                if path == '/device/state':
                    out = headset.state()
                elif path == '/device/latest':
                    out = headset.latest(query.get('since', ['0'])[0])
                elif path == '/device/shot.png':
                    return self.send(200, headset.shot(), 'image/png')
                elif self.command != 'POST':
                    return self.send(405, 'that is asked with POST')
                elif path == '/device/open':
                    out = headset.open(str(body.get('url', '')))
                elif path == '/device/record':
                    out = headset.record(bool(body.get('keep')))
                elif path == '/device/take':
                    out = headset.take()
                else:
                    return self.send(404, 'the helper has no ' + path)
            except Refused as e:
                return self.send(409, str(e))
            except (OSError, ValueError) as e:
                return self.send(500, str(e))
            self.send(200, json.dumps(out), 'application/json')

        # (applications' designs: the YAML files of the folders `serve
        # --spec` named, read and written by the Studio's Design page)
        def spec(self, path, query, body):
            if not self.allowed():
                return self.send(403, 'the helper answers the Studio\'s page of this Mac only')
            if not spec and path != '/spec/list':
                return self.send(409, 'no design folder was named: python3 studio.py serve --spec FOLDER (once an application), or a project made or opened')
            def design(at):
                return projects.of(at, str(body.get('of') or query.get('of', [''])[0]))
            def folder_of(at):
                root = os.path.realpath(design(at))
                # (a project moved or thrown away while a page still shows
                # it: a Save would make its folder again, with one file in it)
                if not os.path.isdir(root):
                    raise Refused('there is no design at %s any more' % root)
                return root
            def inside(at, name):
                root = folder_of(at)
                full = os.path.realpath(os.path.join(root, name))
                if not full.startswith(root + os.sep) or not full.endswith('.yaml'):
                    raise Refused('%s: a design\'s file is a .yaml inside %s' % (name, root))
                return root, full
            def text_of(at, name):
                full = inside(at, name)[1]
                # (one that cannot be read keeps its design from being opened: which, is said)
                try:
                    return read(full)
                except (OSError, ValueError) as e:
                    raise Refused('%s cannot be read: %s' % (name, e))
            def queries_of(at):
                # (the app's queries/ folder: beside the design folder)
                root = folder_of(at)
                return root, os.path.join(os.path.dirname(root), 'queries')
            try:
                if path == '/spec/list':
                    out = {'folders': []}
                    for one in spec:
                        out['folders'].append({'folder': one, 'files': yaml_files(one)})
                elif path == '/spec/read':
                    return self.send(200, text_of(query.get('at', ['0'])[0], query.get('name', [''])[0]))
                elif path == '/spec/all':
                    # (every .yaml of design N in one answer, read only:
                    # the page opens in one request a design, not one a file)
                    at = query.get('at', ['0'])[0]
                    one = design(at)
                    out = {'folder': one, 'files': {name: text_of(at, name) for name in yaml_files(one)}}
                    # (and the kit's manifests: what the page's palette and
                    # property panel offer, read from them, never listed in
                    # the page's own code)
                    out['kit'] = kit_files(one)
                elif path == '/spec/kit':
                    out = kit_files(design(query.get('at', ['0'])[0]))
                elif path == '/spec/queries':
                    # (the app's queries: queries/*.sql beside its design,
                    # what an import of data.yaml reads its source with)
                    root, folder = queries_of(query.get('at', ['0'])[0])
                    out = {'folder': folder, 'files': {}}
                    if os.path.isdir(folder):
                        for f in sorted(os.listdir(folder)):
                            if f.endswith('.sql') and os.path.isfile(os.path.join(folder, f)):
                                out['files']['queries/' + f] = read(os.path.join(folder, f))
                elif self.command != 'POST':
                    return self.send(405, 'that is asked with POST')
                elif path == '/spec/query':
                    # (one query written: queries/NAME.sql of the app, a
                    # file the Data page's import says; never elsewhere)
                    root, folder = queries_of(body.get('at', 0))
                    name = str(body.get('name', ''))
                    leaf = name[len('queries/'):] if name.startswith('queries/') else ''
                    if not leaf.endswith('.sql') or '/' in leaf or leaf.startswith('.') or len(leaf) < 5:
                        raise Refused('a query is a file queries/NAME.sql of the app')
                    os.makedirs(folder, exist_ok=True)
                    write_whole(os.path.join(folder, leaf), str(body.get('text', '')))
                    out = {'written': name}
                elif path == '/spec/remove':
                    # (one .yaml of a design taken out: a flow removed or
                    # renamed. It is kept under .removed/ in the design's
                    # folder, which no reader looks in, so a wrong press is
                    # undone by hand: a design need not be under git)
                    root, full = inside(body.get('at', 0), str(body.get('name', '')))
                    if not os.path.isfile(full):
                        raise Refused('there is no ' + os.path.relpath(full, root))
                    rel = os.path.relpath(full, root)
                    kept = os.path.join(root, '.removed', time.strftime('%Y%m%d-%H%M%S') + '-' + rel.replace(os.sep, '-'))
                    os.makedirs(os.path.dirname(kept), exist_ok=True)
                    # (a name taken already, of the same file removed again
                    # within the second or of `a-b.yaml` beside `a/b.yaml`,
                    # is let stand: what was kept is never written over)
                    with removing:
                        n, free = 1, kept
                        while os.path.lexists(free):
                            n += 1
                            free = '%s-%d.yaml' % (kept[:-len('.yaml')], n)
                        os.replace(full, free)
                    out = {'removed': rel, 'kept': os.path.relpath(free, root)}
                elif path == '/spec/write':
                    root, full = inside(body.get('at', 0), str(body.get('name', '')))
                    os.makedirs(os.path.dirname(full), exist_ok=True)
                    write_whole(full, str(body.get('text', '')))
                    out = {'written': os.path.relpath(full, root)}
                else:
                    return self.send(404, 'the helper has no ' + path)
            except Refused as e:
                return self.send(409, str(e))
            except (OSError, ValueError) as e:
                return self.send(500, str(e))
            self.send(200, json.dumps(out), 'application/json')

        # (a definition in the new form: described, built, one question
        # tried, the app run in a preview, a page's tests played. Each is
        # the design package's own program, run by the crow the helper
        # was given; the helper reads no definition itself)
        def flow(self, path, query, body):
            if not self.allowed():
                return self.send(403, 'the helper answers the Studio\'s page of this Mac only')
            if not spec:
                return self.send(409, 'no design folder was named: python3 studio.py serve --spec FOLDER (once an application), or a project made or opened')
            if tools is None:
                return self.send(409, 'the helper was given no design package')
            def design(at):
                return projects.of(at, str(body.get('of') or query.get('of', [''])[0]))
            try:
                if path == '/flow/describe':
                    one = design(query.get('at', ['0'])[0])
                    # (the designs open beside it, which its host is checked among; opened alone, none is)
                    others = [f for f in projects.listed() if f != one]
                    out = tools.describe(one, others or None)
                elif path == '/flow/code':
                    out = tools.code(design(query.get('at', ['0'])[0]), query.get('file', [''])[0], query.get('as', ['function'])[0])
                elif path == '/flow/runs':
                    out = tools.runs(design(query.get('at', ['0'])[0]))
                elif path == '/flow/state':
                    out = tools.state(design(query.get('at', ['0'])[0]))
                elif self.command != 'POST':
                    return self.send(405, 'that is asked with POST')
                elif path == '/flow/build':
                    out = tools.build(design(body.get('at', 0)))
                elif path == '/flow/try':
                    given = body.get('inputs') if isinstance(body.get('inputs'), dict) else {}
                    out = tools.try_question(design(body.get('at', 0)), str(body.get('flow', '')), str(body.get('question', '')), {str(k): str(v) for k, v in given.items()})
                elif path == '/flow/call':
                    given = body.get('inputs') if isinstance(body.get('inputs'), dict) else {}
                    out = tools.call(design(body.get('at', 0)), str(body.get('flow', '')), str(body.get('action', '')), {str(k): str(v) for k, v in given.items()})
                elif path == '/flow/run':
                    out = tools.run(design(body.get('at', 0)))
                elif path == '/flow/steps':
                    out = tools.steps(design(body.get('at', 0)), str(body.get('page', '')))
                elif path == '/flow/play':
                    fl = body.get('flows') if isinstance(body.get('flows'), list) else []
                    sf = body.get('surfaces') if isinstance(body.get('surfaces'), list) else []
                    out = tools.play(design(body.get('at', 0)), [str(x) for x in fl], [str(x) for x in sf])
                elif path == '/flow/conform':
                    sf = body.get('surfaces') if isinstance(body.get('surfaces'), list) else []
                    one = design(body.get('at', 0))
                    out = tools.conform(one, str(body.get('page', '')), hosts_of(one, projects.listed()), [str(x) for x in sf])
                elif path == '/flow/stop':
                    out = tools.stop(design(body.get('at', 0)))
                else:
                    return self.send(404, 'the helper has no ' + path)
            except (Refused, flowtools.Refused) as e:
                return self.send(409, str(e))
            except (OSError, ValueError) as e:
                return self.send(500, str(e))
            self.send(200, json.dumps(out), 'application/json')

        # (projects: what a new one may be, a new one made, one opened; each joins the designs listed)
        def project(self, path, query, body):
            if not self.allowed():
                return self.send(403, 'the helper answers the Studio\'s page of this Mac only')
            try:
                if path == '/project/offered':
                    out = projects.offered()
                elif self.command != 'POST':
                    return self.send(405, 'that is asked with POST')
                elif path == '/project/new':
                    if tools is None:
                        return self.send(409, 'the helper was given no design package')
                    out = projects.made(tools, body)
                elif path == '/project/open':
                    out = projects.opened(body.get('folder', ''))
                else:
                    return self.send(404, 'the helper has no ' + path)
            except (Refused, flowtools.Refused) as e:
                return self.send(409, str(e))
            except (OSError, ValueError) as e:
                return self.send(500, str(e))
            self.send(200, json.dumps(out), 'application/json')

        def file(self, path):
            if path == '/studio':
                return self.send(301, '', more={'Location': '/studio/'})
            if path.startswith('/studio/'):
                root, rel = WEB, path[len('/studio/'):]
            elif build:
                root, rel = build, path[1:]
            else:
                return self.send(404, 'nothing is served at ' + path + ' (the Studio\'s page is at /studio/)')
            try:
                full = os.path.realpath(os.path.join(root, urllib.parse.unquote(rel)))
            except ValueError:
                return self.send(404, 'there is no ' + path)
            if os.path.isdir(full):
                full = os.path.join(full, 'index.html')
            if not (full == os.path.realpath(root) or full.startswith(os.path.realpath(root) + os.sep)) or not os.path.isfile(full):
                return self.send(404, 'there is no ' + path)
            with open(full, 'rb') as f:
                self.send(200, f.read(), TYPES.get(os.path.splitext(full)[1].lower(), 'application/octet-stream'))

        def do_GET(self):
            u = urllib.parse.urlparse(self.path)
            if u.path.startswith('/device/'):
                return self.device(u.path, urllib.parse.parse_qs(u.query), {})
            if u.path.startswith('/spec/'):
                return self.spec(u.path, urllib.parse.parse_qs(u.query), {})
            if u.path.startswith('/flow/'):
                return self.flow(u.path, urllib.parse.parse_qs(u.query), {})
            if u.path.startswith('/project/'):
                return self.project(u.path, urllib.parse.parse_qs(u.query), {})
            self.file(u.path)

        do_HEAD = do_GET

        def do_POST(self):
            u = urllib.parse.urlparse(self.path)
            said = (self.headers.get('Content-Length') or '0').strip()
            if not re.fullmatch('[0-9]{1,12}', said):
                return self.send(400, 'the request does not say how long its body is', more={'Connection': 'close'})
            left = int(said)
            if not any(u.path.startswith(x) for x in ('/device/', '/spec/', '/flow/', '/project/')):
                refused = (404, 'nothing takes a POST at ' + u.path)
            elif not self.allowed():
                refused = (403, 'the helper answers the Studio\'s page of this Mac only')
            elif left > MOST_BODY:
                refused = (413, 'a request\'s body is %d MB at most' % (MOST_BODY >> 20))
            else:
                refused = None
            # (a page of any site open in the browser can send a body here, of
            # any size: one that is refused is let go a piece at a time, never
            # held, and never left to be taken for the next request)
            while refused and left:
                got = self.rfile.read(min(left, 1 << 16))
                if not got:
                    self.close_connection = True
                    return
                left -= len(got)
            if refused:
                return self.send(*refused)
            raw = self.rfile.read(left)
            try:
                body = json.loads(raw.decode('utf-8')) if raw else {}
            except ValueError:
                return self.send(400, 'the body is not JSON')
            ask = self.spec if u.path.startswith('/spec/') else self.flow if u.path.startswith('/flow/') else self.project if u.path.startswith('/project/') else self.device
            ask(u.path, urllib.parse.parse_qs(u.query), body if isinstance(body, dict) else {})

    return Handler


def serving(build, port, headset, spec=(), tools=None, projects=None):
    class Server(http.server.ThreadingHTTPServer):
        daemon_threads = True
        allow_reuse_address = True
    try:
        return Server(('127.0.0.1', port), handler(build, headset, spec, tools, projects))
    except (OSError, OverflowError) as e:
        raise Refused('port %d cannot be listened on: %s' % (port, e))


def design_tools():
    """Where the design package's programs are: Lory's own package
    (packages/design beside this folder)."""
    one = os.path.join(HERE, '..', 'packages', 'design')
    if os.path.isfile(os.path.join(one, 'describe.co')):
        return os.path.abspath(one)
    return ''


def package_beside(*parts):
    """A package's folder found beside the Studio (Lory's and Myna's places in one tree), '' where none is."""
    one = os.path.abspath(os.path.join(HERE, *parts))
    return os.path.realpath(one) if os.path.isdir(one) else ''


def drawn_folder():
    one = os.path.join(HERE, '..', 'packages', 'drawn', 'web')
    return os.path.abspath(one) if os.path.isdir(one) else ''


def serve(args):
    build = os.path.abspath(args.build) if args.build else ''
    if build and not os.path.isdir(build):
        raise Refused('there is no folder ' + build)
    spec = [os.path.abspath(one) for one in args.spec or []]
    for one in spec:
        if not os.path.isdir(one):
            raise Refused('there is no folder ' + one)
    folder = os.path.abspath(args.projects) if args.projects else ''
    if folder:
        if os.path.isdir(os.path.join(folder, 'design')):
            raise Refused('%s holds a design already: --projects names the folder new projects are made in, each in a folder of its own' % folder)
        os.makedirs(folder, exist_ok=True)
    m = re.fullmatch(r'(\d+)-(\d+)', args.ports or '')
    if not m or not 1024 <= int(m.group(1)) <= int(m.group(2)) <= 65535:
        raise Refused('--ports is a range of ports, as 4000-4099')
    for w in args.workspace or []:
        if not os.path.isdir(w):
            raise Refused('there is no workspace folder ' + w)
    packages = {k: v for k, v in (('myna', args.myna or package_beside('..', '..', 'myna', 'myna')), ('magpie', args.magpie or package_beside('..', '..', 'myna', 'crow_modules', 'magpie')), ('kit', package_beside('..', 'packages', 'kit'))) if v}
    projects = Projects(spec, folder, (int(m.group(1)), int(m.group(2))), [os.path.abspath(w) for w in args.workspace or []], packages)
    tools = flowtools.Tools(args.crow, args.tools or design_tools(), args.drawn or drawn_folder())
    atexit.register(tools.stop_all)
    ended_with(0)
    server = serving(build, args.port, Headset(), spec, tools, projects)
    print('Lory Studio: http://localhost:%d/studio/%s' % (args.port, '?at=/index.html' if build else ''))
    if spec or folder:
        print('  the design%s in %s: http://localhost:%d/studio/design.html' % ('s' if len(spec) > 1 else '', ', '.join(spec) or 'no folder yet', args.port))
    if folder:
        print('  new projects are made in %s, on a port from %s' % (folder, args.ports))
    print('  ' + ('the build %s at /' % build if build else 'no build beside it: open the Studio a site serves (its /studio/), and this is its helper'))
    print('  the helper speaks to a headset on the cable, where there is one (Ctrl-C ends it)')
    # (the designs read once as the helper starts, each in a thread of its own: the Design page's
    # first opening finds the reader's answers kept, flowtools' `described`)
    def warm(one, others):
        try:
            tools.describe(one, others or None)
        except Exception:
            pass
    for one in projects.listed():
        threading.Thread(target=warm, args=(one, [f for f in projects.listed() if f != one]), daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()


# ---- a walk, in a headless browser ----

class Walked:
    """A walk's page opened in a headless browser, a made-up headset in it."""

    def __init__(self, args):
        self.path = os.path.abspath(args.walk)
        if not os.path.isfile(self.path):
            raise Refused('there is no walk ' + self.path)
        try:
            self.w = json.loads(read(self.path))
        except ValueError as e:
            raise Refused('the walk is not JSON (%s): %s' % (e, self.path))
        if not isinstance(self.w, dict):
            raise Refused('a walk is an object with its "steps" in it: ' + self.path)
        folder = os.path.dirname(self.path)
        self.kept = os.path.splitext(self.path)[0] + '.shots'
        self.server = None
        self.chrome = None
        at = args.at or self.w.get('at') or ''
        if self.w.get('build') and not args.at:
            build = os.path.normpath(os.path.join(folder, self.w['build']))
            if not os.path.isdir(build):
                raise Refused('the walk\'s build is not there: %s (build it: `crow build --target web …`)' % build)
            self.server = serving(build, 0, Headset())
            threading.Thread(target=self.server.serve_forever, daemon=True).start()
            at = 'http://localhost:%d%s' % (self.server.server_address[1], at or '/index.html')
        if not at.startswith('http'):
            raise Refused('the walk says no page to walk: an "at" that is a whole address, or a "build" folder beside it')
        self.at = at
        self.refs = {}
        if os.path.isdir(self.kept) and not getattr(args, 'update', False):
            for name in os.listdir(self.kept):
                if name.endswith('.png'):
                    with open(os.path.join(self.kept, name), 'rb') as f:
                        self.refs[name[:-4]] = 'data:image/png;base64,' + base64.b64encode(f.read()).decode()
        self.recs = {}
        for name, file in (self.w.get('recordings') or {}).items():
            try:
                self.recs[name] = json.loads(read(os.path.join(folder, file)))
            except (OSError, ValueError) as e:
                raise Refused('the walk\'s recording "%s" cannot be read: %s' % (name, e))
        try:
            self.chrome = Chrome(show=args.show, at=at)
            self.tab = self.chrome.tab()
            self.tab.ask('Page.enable')
            self.tab.ask('Runtime.enable')
            self.tab.ask('Page.addScriptToEvaluateOnNewDocument', {'source': read(os.path.join(WEB, 'headset.js')) + '\n' + read(os.path.join(WEB, 'walk.js')) + '\nLoryHeadset.simulate();'})
            # (a slower machine's frames on this one: a headset's CPU is
            # several times slower than a desk's)
            if getattr(args, 'throttle', 1.0) and args.throttle > 1.0:
                self.tab.ask('Emulation.setCPUThrottlingRate', {'rate': args.throttle})
            # (a page that cannot be reached is said at once: the browser shows a page of its own in its place)
            missed = self.tab.ask('Page.navigate', {'url': at}).get('errorText')
            if missed:
                raise Refused('the page could not be opened (%s): %s' % (missed, at))
            till = time.time() + 30 * max(1.0, getattr(args, 'throttle', 1.0) or 1.0)
            while self.tab.evaluate('document.readyState') != 'complete':
                if time.time() > till:
                    raise Refused('the page did not finish loading: ' + at)
                time.sleep(0.1)
        except Refused:
            self.close()
            raise

    def taken(self, most):
        """The walk's steps taken: what each came to."""
        js = 'LoryWalk.run(%s, {references: %s, recordings: %s}).then(JSON.stringify)' % (json.dumps(self.w), json.dumps(self.refs), json.dumps(self.recs))
        try:
            return json.loads(self.tab.evaluate(js, timeout=most))
        except Refused as e:
            for line in self.tab.said():
                print('  the page: ' + line[:300])
            raise Refused('the walk could not be taken: %s' % e)

    def close(self):
        if self.chrome:
            self.chrome.close()
        if self.server:
            self.server.shutdown()
        self.chrome = self.server = None


def told_steps(got, w):
    for s in got['steps']:
        print('  %s %2d %-8s %s' % ('ok ' if s['ok'] else 'NOT', s['n'], s['do'], (s.get('shot', '') + ': ' if s.get('shot') else '') + s.get('said', '')))
        seen = set()
        for t in (s.get('targets') or {}).get('small', []):
            key = (t['name'], round(t.get('dp_w', 0)), round(t.get('dp_h', 0)))
            if key in seen or len(seen) >= 12:
                continue
            seen.add(key)
            print('             %-30s %4.0f by %3.0f dp (%.1f° by %.1f°), %+.0f° to the side%s' % ((t['name'] or t['kind'])[:30], t.get('dp_w', 0), t.get('dp_h', 0), t['wide'], t['tall'], t['turn'], ', askew' if t.get('askew') else ''))
    if len(got['steps']) < len(w.get('steps', [])):
        print('  the walk ended there: %d steps were not taken' % (len(w['steps']) - len(got['steps'])))


def walk(args):
    page = Walked(args)
    w, at, kept, refs = page.w, page.at, page.kept, page.refs
    out = os.path.abspath(args.out) if args.out else os.path.splitext(page.path)[0] + '.out'
    try:
        if not args.json:
            print('walk "%s" at %s' % (w.get('name') or os.path.basename(page.path), at))
        got = page.taken(args.most)
        said = page.tab.said()
    finally:
        page.close()
    fresh, differed = [], []
    for name, url in got.get('shots', {}).items():
        png = base64.b64decode(url.split(',', 1)[1])
        if name not in refs and not any(s.get('shot') == name and not s['ok'] for s in got['steps']):
            os.makedirs(kept, exist_ok=True)
            with open(os.path.join(kept, name + '.png'), 'wb') as f:
                f.write(png)
            fresh.append(name)
        elif name in got.get('diffs', {}) or any(s.get('shot') == name and not s['ok'] for s in got['steps']):
            os.makedirs(out, exist_ok=True)
            with open(os.path.join(out, name + '.png'), 'wb') as f:
                f.write(png)
            if got['diffs'].get(name):
                with open(os.path.join(out, name + '.diff.png'), 'wb') as f:
                    f.write(base64.b64decode(got['diffs'][name].split(',', 1)[1]))
            differed.append(name)
    if args.json:
        for s in got['steps']:
            s.pop('quad', None)
        print(json.dumps({'name': got.get('name'), 'ok': got['ok'], 'at': at, 'steps': got['steps'], 'kept': kept, 'new': fresh, 'differed': differed, 'page': said}, indent=1))
    else:
        told_steps(got, w)
        for line in said[:12]:
            print('  the page: ' + line[:300])
        if fresh:
            print('  %s: %s in %s' % ('kept anew' if args.update else 'new pictures kept', ', '.join(fresh), kept))
        if differed:
            print('  pictures that differ (and where) are in %s: %s' % (out, ', '.join(differed)))
        print('walked: ' + ('every step held' if got['ok'] else 'a step did not hold'))
    return 0 if got['ok'] else 1


# ---- where a frame's time goes ----

ESCAPES = {'$LT$': '<', '$GT$': '>', '$C$': ',', '$RF$': '&', '$BP$': '*', '$SP$': '@', '$LP$': '(', '$RP$': ')'}


def plain(name):
    """A compiled function's name as its path: `_ZN4room12charts_drawn17h…E` is room::charts_drawn."""
    body = name
    while body and body[-1].isdigit() and '.' in body[-8:]:
        body = body.rsplit('.', 1)[0]
    if body.startswith('_ZN') and body.endswith('E'):
        parts, i, body = [], 0, body[3:-1]
        while i < len(body) and body[i].isdigit():
            j = i
            while j < len(body) and body[j].isdigit():
                j += 1
            n = int(body[i:j])
            parts.append(body[j:j + n])
            i = j + n
        if parts and len(parts[-1]) == 17 and parts[-1][0] == 'h' and all(c in '0123456789abcdef' for c in parts[-1][1:]):
            parts.pop()
        body = '::'.join(parts)
    elif body.startswith('_R'):
        # (the newer naming: the name itself is its last part, its length before it)
        i = 0
        while i < len(body):
            if body[i].isdigit():
                j = i
                while j < len(body) and body[j].isdigit():
                    j += 1
                n, rest = int(body[i:j]), body[j:]
                if len(rest) == n or (rest.startswith('_') and len(rest) - 1 == n):
                    body = rest[len(rest) - n:]
                    break
                i = j
            else:
                i += 1
    for k, v in ESCAPES.items():
        body = body.replace(k, v)
    out, i = '', 0
    while i < len(body):
        if body[i] == '$' and body[i + 1:i + 2] == 'u' and '$' in body[i + 2:]:
            j = body.find('$', i + 2)
            try:
                out += chr(int(body[i + 2:j], 16))
                i = j + 1
                continue
            except (ValueError, OverflowError):
                pass
        out += body[i]
        i += 1
    return out.replace('..', '::').replace('_<', '<')


def kind_of(name, url):
    # (a page may run more programs than one: a function is its own module's)
    program = url.rsplit('/', 1)[-1].split('.wasm')[0] if '.wasm' in url else ''
    if url.endswith('.js') or (url and '.wasm' not in url):
        return 'the loader (crow.js)' if url.endswith('crow.js') else 'the page\'s own script'
    if not url:
        return 'the browser' if name.startswith('(') else 'the page\'s own script'
    if 'dlmalloc' in name or '__rdl_' in name or '__rust_' in name or name.startswith('alloc::alloc'):
        return 'memory taken and given back'
    if 'serde_json' in name:
        return 'JSON written and read'
    if name.startswith('crow_runtime') or '<crow_runtime' in name:
        return 'Crow\'s runtime'
    mine = name.replace('<', '').lstrip('&')
    if mine.startswith(program + '::'):
        rest = mine[len(program) + 2:]
        return '%s: the packages it uses (%s)' % (program, rest.split('·')[0]) if '·' in rest.split('::')[0] else '%s: its own functions' % program
    return 'Rust\'s library'


def profiled(tab, run, seconds=0.0):
    """A profile taken while `run` (JavaScript) runs, or for `seconds`: the time by function."""
    tab.ask('Profiler.enable')
    tab.ask('Profiler.setSamplingInterval', {'interval': 100})
    tab.ask('Profiler.start')
    said = tab.evaluate(run, timeout=300) if run else None
    if seconds:
        time.sleep(seconds)
    p = tab.ask('Profiler.stop', timeout=120)['profile']
    nodes = {n['id']: n['callFrame'] for n in p['nodes']}
    above = {}
    for n in p['nodes']:
        for child in n.get('children', []):
            above[child] = n['id']
    spent, asked = {}, {}
    owners = {}

    # whose work a sample is: the nearest function over it that is the
    # program's own or a package's (not the allocator, not Rust's library),
    # or, where there is none, the page's own script's
    def owner(node):
        if node in owners:
            return owners[node]
        at, found = node, None
        while at is not None:
            f = nodes[at]
            name, url = f['functionName'], f.get('url', '')
            if '.wasm' in url:
                nice = plain(name)
                if kind_of(nice, url).split(':')[0] not in ('memory taken and given back', 'Rust\'s library', 'Crow\'s runtime', 'JSON written and read'):
                    found = nice
                    break
            elif url and name and not found:
                found = name + ' (%s)' % url.rsplit('/', 1)[-1].split('?')[0]
                if not url.endswith('crow.js'):
                    break
            at = above.get(at)
        owners[node] = found or '(the browser)'
        return owners[node]

    for node, us in zip(p.get('samples', []), p.get('timeDeltas', [])):
        f = nodes[node]
        if f['functionName'] in ('(idle)', '(root)'):
            continue
        key = (f['functionName'] or '(a function of no name)', f.get('url', ''))
        spent[key] = spent.get(key, 0) + us
        who = owner(node)
        asked[who] = asked.get(who, 0) + us
    spent['__asked__'] = asked
    return said, spent


def told_profile(spent, most=24):
    asked = spent.pop('__asked__', {})
    total = sum(spent.values()) or 1
    kinds, names = {}, {}
    for (name, url), us in spent.items():
        nice = plain(name) if '.wasm' in url else name + (' (%s)' % url.rsplit('/', 1)[-1].split('?')[0] if url else '')
        k = kind_of(nice, url)
        kinds[k] = kinds.get(k, 0) + us
        names[nice] = names.get(nice, 0) + us
    print('where the time goes:')
    for k, us in sorted(kinds.items(), key=lambda kv: -kv[1]):
        print('  %5.1f%%  %s' % (us * 100.0 / total, k))
    print('the functions that take most of it:')
    for n, us in sorted(names.items(), key=lambda kv: -kv[1])[:most]:
        print('  %5.1f%%  %s' % (us * 100.0 / total, n if len(n) <= 110 else n[:107] + '…'))
    if asked:
        print('whose work it is (a function of the program or its packages, with all it has done for it):')
        for n, us in sorted(asked.items(), key=lambda kv: -kv[1])[:most]:
            print('  %5.1f%%  %s' % (us * 100.0 / total, n if len(n) <= 110 else n[:107] + '…'))


def profile(args):
    page = Walked(args)
    try:
        print('walk "%s" at %s' % (page.w.get('name') or os.path.basename(page.path), page.at))
        got = page.taken(args.most)
        told_steps(got, page.w)
        if len(got['steps']) < len(page.w['steps']) or page.tab.evaluate('!!window.crow.stopped'):
            raise Refused('the walk did not come to its end: a profile is of the frames where it ends')
        if not page.tab.evaluate('!!(LoryHeadset.now && LoryHeadset.now.inside)'):
            raise Refused('the walk did not end in the headset: a profile is of its frames (no `leave` at the walk\'s end)')
        each = (args.each + ';') if args.each else ''
        cost, spent = profiled(page.tab, '(() => { const s = LoryHeadset.now; s.state.cost.length = 0; for (let i = 0; i < %d; i++) { %s s.pump(); } return s.cost(); })()' % (args.frames, each))
    finally:
        page.close()
    print('%d frames profiled where the walk ended: a frame costs %s ms here (95 in 100 under %s)' % (args.frames, cost.get('median'), cost.get('p95')))
    told_profile(spent, args.top)
    return 0


# ---- the headset, a command at a time ----

def device(args):
    h = Headset()
    what = args.what
    if what == 'state':
        s = h.state()
        if not s['device']:
            raise Refused(s.get('why') or 'no headset is on the cable')
        print('%s, %s' % (s['device'], 'awake' if s.get('worn') else 'asleep (worn, it wakes)'))
        print('reaches this Mac\'s ports: %s' % (', '.join(str(p) for p in s['reverses']) or 'none (`device open` a page of this Mac, or `adb reverse tcp:3800 tcp:3800`)'))
        for t in s['tabs']:
            print('shows: %s' % t['url'])
        if s['recording']:
            print('recording: %s' % json.dumps(s['recording']))
        return 0
    if what == 'open':
        print('opened in the headset: ' + h.open(args.rest[0])['url'])
    elif what == 'shot':
        png = h.shot()
        with open(args.rest[0], 'wb') as f:
            f.write(png)
        print('%s: %d bytes (both eyes, as the display shows them)' % (args.rest[0], len(png)))
    elif what == 'eval':
        js = args.rest[0] if args.rest[0] != '-' else sys.stdin.read()
        if os.path.isfile(js):
            js = read(js)
        print(json.dumps(h.run(js, timeout=args.most, gesture=args.gesture), indent=1))
    elif what == 'record':
        print('recording in ' + h.record()['url'])
        print('(put the headset on, enter VR in that page, do what should be seen; then `device take FILE`)')
    elif what == 'take':
        got = h.take()
        if not got or not got['recording']['samples']:
            raise Refused('the headset has recorded no frame (was `device record` given, and the page then in VR?)')
        with open(args.rest[0], 'w', encoding='utf-8') as f:
            json.dump(got, f)
        print('%s: %s' % (args.rest[0], json.dumps(got['told'])))
    elif what == 'cost':
        got = h.run('window.LoryHeadset && LoryHeadset.kept ? LoryHeadset.told(LoryHeadset.kept) : null', 10)
        if not got or not got.get('frames'):
            raise Refused('nothing is recorded to time (`device record`, then the page in VR a while)')
        print(json.dumps(got, indent=1))
    elif what == 'profile':
        with h.lock:
            tab, pick = h.tab()
            print('profiling %s for %g s (worn and in VR, its frames are what is timed)' % (pick.get('url', ''), args.seconds))
            _, spent = profiled(tab, '', args.seconds)
        if not spent:
            raise Refused('the page did nothing in that time (is the headset worn, the page in VR?)')
        told_profile(spent, args.top)
    elif what == 'awake':
        adb('shell', 'am', 'broadcast', '-a', 'com.oculus.vrpowermanager.prox_close')
        adb('shell', 'input', 'keyevent', 'KEYCODE_WAKEUP')
        print('the headset is kept lit off the face: its wear sensor is answered for. Give it back when done: `device rest`')
    elif what == 'rest':
        adb('shell', 'am', 'broadcast', '-a', 'com.oculus.vrpowermanager.automation_disable')
        print('the wear sensor is the headset\'s own again')
    h.unforward()
    return 0


def main():
    p = argparse.ArgumentParser(prog='studio.py', description='Lory Studio from a shell: its page served, walks taken, a headset on the cable spoken to.')
    sub = p.add_subparsers(dest='command', required=True)
    s = sub.add_parser('serve', help='the Studio\'s page, a build beside it, and the helper')
    s.add_argument('build', nargs='?', default='', help='a web build\'s folder (crow build --target web …) served at /')
    s.add_argument('--port', type=int, default=PORT)
    s.add_argument('--spec', action='append', help='an application\'s design folder (app.yaml, pages/, flows/ or journeys/), for the Design page; said again for each application, a host and the apps shown in it')
    s.add_argument('--crow', default='', help='the crow that runs the design package and a preview (the one on PATH unless said, or CROW)')
    s.add_argument('--tools', default='', help='the design package\'s folder (describe.co, generate.co, try.co)')
    s.add_argument('--drawn', default='', help='the drawn page\'s web folder a preview serves VR and AR from (Lory\'s packages/drawn/web unless said)')
    s.add_argument('--projects', default='', help='the folder new projects are made in, each in a folder of its own (a folder that holds a design itself is refused)')
    s.add_argument('--ports', default='4000-4099', help='the ports a new project may be served on, FROM-TO (the first free one is taken)')
    s.add_argument('--workspace', action='append', help='a Myna workspace\'s folder a new project may join; said again for each')
    s.add_argument('--myna', default='', help='Myna\'s package (myna/myna beside Lory unless said), linked into a new project that uses Myna')
    s.add_argument('--magpie', default='', help='Magpie\'s package (Myna\'s crow_modules/magpie unless said), linked into a new project')
    w = sub.add_parser('walk', help='a walk taken in a headless browser')
    w.add_argument('walk', help='the walk, a JSON file')
    w.add_argument('--at', default='', help='the page to walk, in place of the walk\'s own')
    w.add_argument('--update', action='store_true', help='keep this run\'s pictures as the ones to hold to')
    w.add_argument('--out', default='', help='where differing pictures go (WALK.out/ unless said)')
    w.add_argument('--show', action='store_true', help='a browser window, not a headless one')
    w.add_argument('--json', action='store_true', help='the whole result as JSON')
    w.add_argument('--most', type=int, default=600, help='seconds the walk may take')
    w.add_argument('--throttle', type=float, default=1.0, help='the page\'s CPU slowed this many times (Chrome\'s own throttling: a Quest 3 is about 4 to 6 times slower than a desk)')
    d = sub.add_parser('device', help='the headset on the cable')
    d.add_argument('what', choices=['state', 'open', 'shot', 'eval', 'record', 'take', 'cost', 'profile', 'awake', 'rest', 'serve'])
    d.add_argument('rest', nargs='*')
    d.add_argument('--port', type=int, default=PORT)
    d.add_argument('--most', type=int, default=30, help='seconds an `eval` may take')
    d.add_argument('--gesture', action='store_true', help='`eval` as if the wearer had pressed (what entering VR needs)')
    d.add_argument('--seconds', type=float, default=5.0, help='how long `profile` watches')
    d.add_argument('--top', type=int, default=24, help='how many functions `profile` names')
    f = sub.add_parser('profile', help='where a frame\'s time goes, after a walk')
    f.add_argument('walk', help='the walk that brings the page to what is profiled (it ends in the headset)')
    f.add_argument('--at', default='', help='the page to walk, in place of the walk\'s own')
    f.add_argument('--frames', type=int, default=600, help='frames profiled')
    f.add_argument('--top', type=int, default=24, help='how many functions are named')
    f.add_argument('--show', action='store_true', help='a browser window, not a headless one')
    f.add_argument('--most', type=int, default=600, help='seconds the walk may take')
    f.add_argument('--throttle', type=float, default=1.0, help='the page\'s CPU slowed this many times, as for `walk`')
    f.add_argument('--each', default='', help='JavaScript run before each frame profiled (what each frame is to take in)')
    args = p.parse_args()
    # (the helper alone, for a site that serves the Studio's page itself: `serve` with its port said and nothing else)
    if args.command == 'device' and args.what == 'serve':
        args = p.parse_args(['serve', '--port', str(args.port)])
    try:
        if args.command == 'device' and args.what in ('open', 'shot', 'eval', 'take') and not args.rest:
            raise Refused('`device %s` takes %s' % (args.what, {'open': 'a page\'s address', 'shot': 'a file to write', 'eval': 'JavaScript (or a file of it, or - for what is typed)', 'take': 'a file to write'}[args.what]))
        return {'serve': serve, 'walk': walk, 'profile': profile, 'device': device}[args.command](args) or 0
    except (Refused, OSError) as e:
        print('studio: %s' % e, file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
