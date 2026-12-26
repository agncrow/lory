"""What the Studio drives, stood in for: a browser's debugging socket whose
answers come in pieces, late, too many or not at all, and a browser and a
headset's cable that are small programs of this file's own.

    python3 -I studio/tests/socket_test.py

No browser is opened and no headset is asked.
"""
import json
import os
import shutil
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import studio  # noqa: E402


def frame(data, op=1, last=True):
    """A server's frame: not masked, its length in one, three or nine bytes."""
    if not isinstance(data, bytes):
        data = json.dumps(data).encode('utf-8')
    n = len(data)
    return bytes([(0x80 if last else 0) | op]) + (bytes([n]) if n < 126 else struct.pack('!BH', 126, n) if n < 65536 else struct.pack('!BQ', 127, n)) + data


class ASocket(unittest.TestCase):
    def tab(self, script):
        """A Tab on a socket where `script(send, asked)` answers: `send` sends bytes, `asked()` is the next thing asked."""
        s = socket.socket()
        s.bind(('127.0.0.1', 0))
        s.listen(1)
        self.addCleanup(s.close)

        def go():
            c, _ = s.accept()
            f = c.makefile('rb')
            while f.readline() not in (b'\r\n', b''):
                pass

            def asked():
                b0, b1 = f.read(2)
                n = b1 & 0x7f
                n = struct.unpack('!H', f.read(2))[0] if n == 126 else struct.unpack('!Q', f.read(8))[0] if n == 127 else n
                f.read(4)
                got = f.read(n)
                return json.loads(got) if b0 & 15 == 1 else (b0 & 15, got)
            try:
                c.sendall(b'HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\n\r\n')
                script(c.sendall, asked, c)
                f.read(1)
            except (OSError, ValueError):
                pass
            c.close()
        threading.Thread(target=go, daemon=True).start()
        tab = studio.Tab('ws://127.0.0.1:%d/devtools/page/1' % s.getsockname()[1])
        self.addCleanup(tab.close)
        return tab

    def test_an_answer_in_pieces_among_others_is_read(self):
        def script(send, asked, c):
            first = asked()
            whole = json.dumps({'id': first['id'], 'result': {'said': 'é' * 40000}}, ensure_ascii=False).encode('utf-8')
            send(frame({'method': 'Page.loaded', 'params': {}}) + frame({'id': 99, 'result': {'said': 'an old one'}}))
            # (cut inside a letter's two bytes, a ping between the pieces, each piece in two sendings)
            for i, piece in enumerate((whole[:30001], whole[30001:30002], whole[30002:])):
                out = frame(piece, 1 if i == 0 else 0, i == 2)
                send(out[:1])
                time.sleep(0.02)
                send(out[1:] + (frame(b'are you there', 9) if i < 2 else b''))
            self.pongs = [asked(), asked()]
            again = asked()
            send(frame({'id': again['id'], 'error': {'message': 'no such thing'}}))
        tab = self.tab(script)
        self.assertEqual(tab.ask('First.ask', {'long': 'x' * 70000}), {'said': 'é' * 40000})
        self.assertEqual([m['method'] for m in tab.events], ['Page.loaded'])
        with self.assertRaisesRegex(studio.Refused, 'Second.ask: no such thing'):
            tab.ask('Second.ask')
        self.assertEqual(self.pongs, [(10, b'are you there')] * 2)

    def test_the_time_given_is_for_the_answer_however_much_is_said_meanwhile(self):
        def script(send, asked, c):
            asked()
            till = time.time() + 15
            while time.time() < till:
                send(frame({'method': 'Runtime.consoleAPICalled', 'params': {}}))
                time.sleep(0.02)
        tab, began = self.tab(script), time.time()
        with self.assertRaisesRegex(studio.Refused, 'Never.answered was not answered in'):
            tab.ask('Never.answered', timeout=0.5)
        self.assertLess(time.time() - began, 5)

    def test_an_asking_given_up_part_way_does_not_spoil_the_next(self):
        def script(send, asked, c):
            late = frame({'id': asked()['id'], 'result': {'said': 'late ' * 1000}})
            send(late[:700])
            again = asked()
            send(late[700:] + frame({'id': again['id'], 'result': {'said': 'mine'}}))
        tab = self.tab(script)
        with self.assertRaises(studio.Refused):
            tab.ask('First.ask', timeout=0.5)
        self.assertEqual(tab.ask('Second.ask', timeout=20), {'said': 'mine'})

    def test_a_large_answer_takes_the_time_its_size_does(self):
        def script(send, asked, c):
            for _ in range(2):
                at = asked()
                send(frame({'id': at['id'], 'result': {'said': 'x' * at['params']['n']}}))
        # (eight times as large: about eight times as long, not sixty-four. The
        # processor's time, which other work on the machine does not lengthen.)
        tab, took = self.tab(script), []
        for n in (4 << 20, 32 << 20):
            began = time.process_time()
            self.assertEqual(len(tab.ask('Say', {'n': n}, 120)['said']), n)
            took.append(time.process_time() - began)
        self.assertLess(took[1], 25 * max(took[0], 0.02), took)

    def test_a_socket_that_ends_is_said_to_have(self):
        def closed(send, asked, c):
            asked()
            send(frame(b'', 8))

        def cut(send, asked, c):
            asked()
            send(frame({'id': 1, 'result': {}})[:5])
            c.shutdown(socket.SHUT_RDWR)

        def reset(send, asked, c):
            asked()
            c.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack('ii', 1, 0))
            c.close()
        for script in (closed, cut, reset):
            with self.assertRaises(studio.Refused):
                self.tab(script).ask('First.ask', timeout=5)


class Programs(unittest.TestCase):
    """Programs stood in for by scripts: what each was given, and which are still running."""

    def setUp(self):
        self.folder = os.path.realpath(tempfile.mkdtemp(prefix='socket-test-'))
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.pids = os.path.join(self.folder, 'pids')
        self.addCleanup(self.ended)

    def ended(self):
        for pid in self.started():
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass

    def script(self, name, text):
        """An executable of `text` (sh, after a line that writes its pid down)."""
        path = os.path.join(self.folder, name)
        with open(path, 'w', encoding='utf-8') as f:
            f.write('#!/bin/sh\necho $$ >> "%s"\n%s\n' % (self.pids, text))
        os.chmod(path, 0o755)
        return path

    def started(self):
        try:
            return [int(x) for x in studio.read(self.pids).split()]
        except OSError:
            return []

    def running(self):
        def there(pid):
            r = subprocess.run(['ps', '-o', 'stat=', '-p', str(pid)], capture_output=True, text=True)
            return r.stdout.strip() not in ('', 'Z', 'Z+')
        return [pid for pid in self.started() if there(pid)]

    def till(self, so, most=30):
        end = time.time() + most
        while not so():
            if time.time() > end:
                raise AssertionError('it never came')
            time.sleep(0.02)

    def shell(self, *args, env=None):
        return subprocess.Popen([sys.executable, '-I', '-B', os.path.join(studio.HERE, 'studio.py')] + list(args), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                env=dict(os.environ, TMPDIR=self.folder, **(env or {})))


class ABrowser(Programs):
    def setUp(self):
        super().setUp()
        # (its folders made here, not among those of browsers others have open)
        self.addCleanup(setattr, tempfile, 'tempdir', tempfile.tempdir)
        tempfile.tempdir = self.folder

    def test_a_browser_is_waited_for_until_it_has_said_its_port(self):
        # (its file is there before what it says is)
        was, studio.CHROME = studio.CHROME, self.script('chrome', 'for a; do case $a in --user-data-dir=*) d=${a#*=};; esac; done; : > "$d/DevToolsActivePort"; sleep 0.4; printf 5 > "$d/DevToolsActivePort"; sleep 0.2; printf "5123\\n/devtools/browser/x" > "$d/DevToolsActivePort"; exec sleep 30')
        try:
            chrome = studio.Chrome()
            self.assertEqual(chrome.port, 5123)
            chrome.close()
            self.assertEqual((self.running(), os.path.exists(chrome.dir)), ([], False))
        finally:
            studio.CHROME = was

    def test_a_browser_that_does_not_start_is_ended(self):
        was, studio.CHROME = studio.CHROME, self.script('chrome', 'exit 1')
        try:
            with self.assertRaisesRegex(studio.Refused, 'Chrome did not start'):
                studio.Chrome()
            self.assertEqual([n for n in os.listdir(self.folder) if n.startswith('lory-studio-')], [])
        finally:
            studio.CHROME = was

    def test_a_walk_ended_by_its_pid_or_with_its_shell_ends_its_browser(self):
        # (a browser that is asked for its pages and never answers)
        s = socket.socket()
        s.bind(('127.0.0.1', 0))
        s.listen(1)
        self.addCleanup(s.close)
        chrome = self.script('chrome', 'for a; do case $a in --user-data-dir=*) d=${a#*=};; esac; done; printf "%d\\n/x" > "$d/DevToolsActivePort"; exec sleep 60' % s.getsockname()[1])
        with open(os.path.join(self.folder, 'walk.json'), 'w', encoding='utf-8') as f:
            f.write('{"at": "http://localhost:1/", "steps": [{"do": "enter"}]}')
        for what in ('walk', 'profile'):
            for how in (signal.SIGTERM, signal.SIGHUP):
                p = self.shell(what, os.path.join(self.folder, 'walk.json'), env={'LORY_CHROME': chrome})
                asked, _ = s.accept()
                self.assertEqual(len(self.running()), 1)
                p.send_signal(how)
                self.assertNotEqual(p.wait(30), 0)
                p.stdout.close()
                asked.close()
                self.assertEqual(self.running(), [], (what, how))
                self.assertEqual([x for x in os.listdir(self.folder) if x.startswith('lory-studio-')], [], (what, how))


class ACable(Programs):
    """`adb` stood in for: what is given to `adb shell` is run by a shell, as the headset runs it."""

    def setUp(self):
        super().setUp()
        self.log = os.path.join(self.folder, 'log')
        adb = self.script('adb', 'case $1 in devices) printf "List of devices attached\\nQ3 device model:Quest_3\\n";; shell) shift; cd "%s"; PATH="%s:$PATH" sh -c "$*";; esac' % (self.folder, self.folder))
        self.script('am', 'printf "%%s\\n" "$@" > "%s"' % self.log)
        self.was = studio.ADB, studio.DEVTOOLS
        with socket.socket() as s:
            s.bind(('127.0.0.1', 0))
            studio.ADB, studio.DEVTOOLS = adb, s.getsockname()[1]
        self.addCleanup(lambda: (setattr(studio, 'ADB', self.was[0]), setattr(studio, 'DEVTOOLS', self.was[1])))

    def test_an_address_is_opened_whole_and_runs_nothing(self):
        for url in ('http://localhost:3800/studio/?at=/a&enter=vr', 'http://localhost:3800/a;touch${IFS}slipped', 'http://localhost:3800/$(touch${IFS}slipped)', "http://localhost:3800/it's?a=1&b=2"):
            h = studio.Headset()
            h.open(url)
            h.unforward()
            self.assertEqual(studio.read(self.log).split('\n')[-2], url)
            self.assertFalse(os.path.exists(os.path.join(self.folder, 'slipped')), url)

    def test_a_page_the_headset_could_not_open_is_not_said_to_be_open(self):
        class Tab:
            def ask(self, method, params=None, timeout=30):
                return {'errorText': 'net::ERR_CONNECTION_REFUSED'} if method == 'Page.navigate' else {}
        h = studio.Headset()
        h.tab = lambda prefix='': (Tab(), {})
        with self.assertRaisesRegex(studio.Refused, 'could not open http://localhost:3800/ .net::ERR_CONNECTION_REFUSED'):
            h.open('http://localhost:3800/')

    def test_the_helper_alone_is_served_by_device_serve(self):
        with socket.socket() as s:
            s.bind(('127.0.0.1', 0))
            port = s.getsockname()[1]
        p = self.shell('device', 'serve', '--port', str(port))
        try:
            self.till(lambda: studio.answers(port) or p.poll() is not None)
            self.assertIsNone(p.poll())
        finally:
            p.terminate()
            self.assertEqual(p.wait(10), 0)
            p.stdout.close()

    def test_what_cannot_be_had_is_said_in_a_line(self):
        # (a folder that is not there to write in, a port past the last)
        for words, args in (('No such file or directory', ('device', 'shot', os.path.join(self.folder, 'no', 'such', 'folder.png'))), ('port 99999 cannot be listened on', ('serve', '--port', '99999'))):
            p = self.shell(*args, env={'LORY_ADB': self.script('adb2', 'printf "\\211PNG"')})
            said = p.communicate(timeout=20)[0]
            self.assertEqual((p.returncode, 'Traceback' in said), (2, False), said)
            self.assertIn(words, said)


class AName(unittest.TestCase):
    def test_a_function_is_named_as_its_source_names_it(self):
        for name, plain in (('_ZN4room12charts_drawn17h0123456789abcdefE', 'room::charts_drawn'), ('_ZN4core3fmt18Formatter$LT$T$GT$3pad17h0123456789abcdefE', 'core::fmt::Formatter<T>::pad'),
                            ('_ZN1a7b$u20$cE', 'a::b c'), ('a$u20', 'a$u20'), ('a$u20bar', 'a$u20bar'), ('a$uffffffffffff$b', 'a$uffffffffffff$b'), ('dlmalloc.123', 'dlmalloc')):
            self.assertEqual(studio.plain(name), plain)


if __name__ == '__main__':
    unittest.main()
