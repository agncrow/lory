"""Lory's drawn page (packages/drawn) against a small served app, in both of
Crow's modes: tests/drawn/app.co is served on a free port, interpreted and
then compiled, with `CROW_DRAWN` naming packages/drawn/web, and Lory
Studio walks its /_drawn/ page in a made-up headset with walk.json — every
control pressed or typed in, the server's answer read back. Compiled, it
then walks walk_cost.json with the page's CPU slowed four times: the
frames with the drawn keyboard up, a field typed in on it and sent once,
and the pager's answers (changes to the tree, under 4 KB) and their time
to be drawn, each held to its bound. Then tests/drawn/charts/app.co, an
app of widgets (charts, a table, words, one with no drawn form, a
picture), is served and walked with walk_charts.json, compiled, and slowed
four times with walk_charts_cost.json.

Usage: python3 -I tests/drawn/walk.py [path to crow]   (from Lory's root)
`CROW_DRAWN` set names another drawn host's folder to serve (a build of
the drawn page being worked on, not packages/drawn/web).
"""
import os
import socket
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CROW = sys.argv[1] if len(sys.argv) > 1 else 'crow'
HERE = os.path.join(ROOT, 'tests', 'drawn')


def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def answers(port):
    try:
        with socket.create_connection(('127.0.0.1', port), timeout=1):
            return True
    except OSError:
        return False


DRAWN = os.environ.get('CROW_DRAWN') or os.path.join(ROOT, 'packages', 'drawn', 'web')


def built():
    # (the drawn page's program, built for the browser: web/build is a link
    # to examples/drawn/main_web)
    at = os.path.join(ROOT, 'examples', 'drawn')
    if os.environ.get('CROW_DRAWN') or os.path.exists(os.path.join(at, 'main_web', 'main.wasm')):
        return True
    return subprocess.run([CROW, 'build', '--target', 'web', 'main.co'], cwd=at).returncode == 0


def walk(mode, where=HERE, steps='walk.json', costs='walk_cost.json'):
    port = free_port()
    env = dict(os.environ, CROW_PORT=str(port), CROW_DRAWN=DRAWN)
    args = [CROW, 'run'] + (['-i'] if mode == 'interpreted' else []) + ['app.co']
    server = subprocess.Popen(args, cwd=where, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        end = time.time() + 300
        while not answers(port):
            if server.poll() is not None or time.time() > end:
                print(f'  the app did not serve ({mode})')
                return False
            time.sleep(0.5)
        print(f'-- {mode}, on {port}')
        done = subprocess.run([sys.executable, '-I', os.path.join(ROOT, 'studio', 'studio.py'), 'walk',
                               os.path.join(HERE, steps), '--at', f'http://127.0.0.1:{port}/_drawn/'], cwd=ROOT)
        if done.returncode != 0:
            return False
        if mode != 'compiled':
            return True
        # (what it costs: the compiled server, as a headset's page meets it)
        print(f'-- {mode}, what it costs, slowed four times')
        cost = subprocess.run([sys.executable, '-I', os.path.join(ROOT, 'studio', 'studio.py'), 'walk',
                               os.path.join(HERE, costs), '--at', f'http://127.0.0.1:{port}/_drawn/',
                               '--throttle', '4'], cwd=ROOT)
        return cost.returncode == 0
    finally:
        server.terminate()
        try:
            server.wait(10)
        except subprocess.TimeoutExpired:
            server.kill()


if not built():
    print('the drawn page did not build')
    sys.exit(1)
failed = [mode for mode in ('interpreted', 'compiled') if not walk(mode)]
print('-- widgets: tests/drawn/charts')
if not walk('compiled', os.path.join(HERE, 'charts'), 'walk_charts.json', 'walk_charts_cost.json'):
    failed.append('widgets, compiled')
if failed:
    print('drawn walk failed: ' + ', '.join(failed))
    sys.exit(1)
print('drawn walk: every control, both modes; what it costs, compiled; widgets drawn, compiled')
