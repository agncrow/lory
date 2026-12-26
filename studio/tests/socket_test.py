"""What the Studio drives, stood in for: a browser's debugging socket whose
answers come in pieces, late, too many or not at all.

    python3 -I studio/tests/socket_test.py

No browser is opened.
"""
import json
import os
import socket
import struct
import sys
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


if __name__ == '__main__':
    unittest.main()
