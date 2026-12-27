# Gracekeeper, a modified version of Save Garage by NotHGM. GNU GPL v3; see LICENSE and NOTICE.
"""The app screen: a page served to this computer only, driving er_pull.run."""
import json
import os
import runpy
import secrets
import sys
import threading
import webbrowser
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
UPDATE = Path(os.environ.get('SAVEGARAGE_DATA') or Path.home() / '.erdtreegarage').resolve() / 'update'


def _version(folder):
    try:
        return int(json.loads((folder / 'er_version.json').read_text('utf-8'))['version'])
    except (OSError, ValueError, KeyError, TypeError):
        return 0


# Updates are kept beside the saves, because macOS does not let an app rewrite itself. A newer one runs instead.
if __name__ == '__main__' and HERE != UPDATE and _version(UPDATE) > _version(HERE):
    sys.path.insert(0, str(UPDATE))
    try:
        runpy.run_path(str(UPDATE / 'er_app.py'), run_name='__main__')
        sys.exit()
    except Exception as e:                      # a broken update: start the copy inside the app
        print('update did not start: %r' % e, flush=True)
        sys.path.remove(str(UPDATE))
        for name in [m for m in sys.modules if m.startswith('er_')]:
            del sys.modules[name]

import er_brand
import er_guide
import er_library
import er_pull
import er_send
import er_unlock
import er_update

PAGE = Path(__file__).with_name('er_app.html')


class Session:
    """One pull at a time. It is er_pull's ui: the page reads state and posts answers."""

    def __init__(self, run=er_pull.run):
        self.run = run
        self.lock = threading.Lock()
        self.answered = threading.Event()
        self.state = {'status': 'idle', 'log': [], 'code': None, 'question': None, 'result': None, 'error': None}
        self.reply = None

    def set(self, **values):
        with self.lock:
            self.state.update(values)

    def snapshot(self):
        with self.lock:
            return json.loads(json.dumps(self.state))

    def say(self, text):
        with self.lock:
            self.state['log'].append(er_brand.clean(text))
            self.state['code'] = None

    def code(self, link, code):
        self.set(code={'link': link, 'code': code})

    def ask(self, question, choices):
        self.answered.clear()
        self.set(question={'text': question, 'choices': choices}, code=None)
        self.answered.wait()
        return self.reply

    def answer(self, choice):
        with self.lock:
            q = self.state['question']
            if not q or choice not in q['choices']:
                return False
            self.reply, self.state['question'] = choice, None
        self.answered.set()
        return True

    def start(self, run=None):
        run = run or self.run
        with self.lock:
            if self.state['status'] == 'running':
                return False
            self.state.update(status='running', log=[], code=None, question=None, result=None, error=None)

        def work():
            try:
                self.set(result=run(self), status='done')
            except BaseException as exc:        # SystemExit carries er_pull's plain messages
                self.set(status='error', error=er_brand.clean(str(getattr(exc, 'code', None) or exc)), code=None, question=None)
        threading.Thread(target=work, daemon=True).start()
        return True


def copy_save(desktop=None):
    """Zip the newest unlocked save (memory.dat) onto the Desktop. False when none has been unlocked yet."""
    found = er_guide.newest_save()
    if not found:
        return False
    desktop = Path(desktop or Path.home() / 'Desktop')
    with zipfile.ZipFile(desktop / 'elden-save.zip', 'w', zipfile.ZIP_DEFLATED) as z:
        z.write(found, 'memory.dat')
    return True


def valid_edits(edits):
    """An edit request is only ever these three fields, checked again by er_read.edit before anything is written."""
    return (isinstance(edits, dict) and set(edits) <= {'name', 'runes', 'stats', 'map', 'add', 'quests', 'world'}
            and isinstance(edits.get('map', False), bool) and isinstance(edits.get('add', []), list) and len(edits.get('add', [])) <= 100
            and isinstance(edits.get('quests', []), list) and all(isinstance(q, str) for q in edits.get('quests', []))
            and isinstance(edits.get('world', []), list) and len(edits.get('world', [])) <= 1000 and isinstance(edits.get('name'), str)
            and isinstance(edits.get('stats', {}), (dict, type(None))))


def make_server(session, token, port=0):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def reply(self, status, body, kind='application/json'):
            data = body if isinstance(body, bytes) else json.dumps(body).encode()
            self.send_response(status)
            self.send_header('Content-Type', kind)
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(data)

        def local(self):                        # a web page elsewhere must not reach this, by name or by guess
            return self.headers.get('Host') == '127.0.0.1:%d' % self.server.server_port

        def allowed(self):
            return self.local() and secrets.compare_digest(self.headers.get('X-Token', ''), token)

        def do_GET(self):
            if self.local() and self.path.split('?')[0] == '/':
                return self.reply(200, PAGE.read_bytes(), 'text/html; charset=utf-8')
            if self.path == '/state' and self.allowed():
                return self.reply(200, session.snapshot())
            if self.path == '/saves' and self.allowed():
                return self.reply(200, er_library.saves())
            if self.path == '/catalog' and self.allowed():
                return self.reply(200, er_unlock.catalog())
            if self.path == '/guide' and self.allowed():
                return self.reply(200, er_guide.guide())
            self.reply(403, {})

        def do_POST(self):
            if not self.allowed():
                return self.reply(403, {})
            try:
                size = int(self.headers.get('Content-Length') or 0)
                body = json.loads(self.rfile.read(min(size, 32768)) or b'{}')
            except ValueError:
                return self.reply(400, {})
            if self.path == '/start':
                return self.reply(200 if session.start() else 409, {})
            if self.path == '/send':
                edits = body.get('edits')
                if edits is not None and not valid_edits(edits):
                    return self.reply(400, {})
                return self.reply(200 if session.start(lambda ui: er_send.run(ui, edits)) else 409, {})
            if self.path == '/restore':
                which = body.get('id')
                return self.reply(200 if session.start(lambda ui: er_send.run(ui, restore=True, which=which)) else 409, {})
            if self.path == '/saves/name':
                return self.reply(200 if er_library.rename(body.get('id'), body.get('name')) else 400, er_library.saves())
            if self.path == '/saves/export':
                try:
                    out = er_library.export(body.get('id'))
                    return self.reply(200 if out else 404, {'file': out})
                except OSError:
                    return self.reply(500, {})
            if self.path == '/update':
                if session.snapshot()['status'] == 'running':
                    return self.reply(200, {'message': 'Wait for the current job to finish first.'})
                return self.reply(200, {'message': er_update.update()})
            if self.path == '/answer':
                return self.reply(200 if session.answer(body.get('choice')) else 409, {})
            if self.path == '/savecopy':
                try:
                    return self.reply(200 if copy_save() else 404, {})
                except OSError:
                    return self.reply(500, {})
            if self.path == '/tick':
                ok = er_guide.tick(body.get('id'), bool(body.get('on')))
                return self.reply(200 if ok else 400, er_guide.guide())
            self.reply(404, {})

    return ThreadingHTTPServer(('127.0.0.1', port), Handler)


def show_window(webview, url):
    """The app's own window. Returns when it is closed."""
    webview.create_window('Gracekeeper', url, width=1040, height=720, min_size=(760, 560), text_select=True)
    webview.start(gui='edgechromium' if sys.platform == 'win32' else None)


def stop_worker():
    """End a transfer still running when the window closes, so it doesn't stay behind."""
    app = sys.modules.get('app')
    worker = app and app.PROC.get('p')
    if worker and worker.poll() is None:
        worker.kill()


def main():
    token = secrets.token_urlsafe(24)
    server = make_server(Session(), token)
    url = 'http://127.0.0.1:%d/#%s' % (server.server_port, token)
    if '--window' in sys.argv:
        import webview
        serving = threading.Thread(target=server.serve_forever, daemon=True)
        serving.start()
        try:
            show_window(webview, url)
        except Exception as e:                  # Windows without the WebView2 runtime: use the web browser
            print('no app window: %r' % e, flush=True)
            webbrowser.open(url)
            serving.join()                      # ends when the computer shuts down or the process is ended
        stop_worker()
        os._exit(0)                             # the pull's thread may still be waiting on an answer
    print('Gracekeeper is at: ' + url, flush=True)
    if '--no-browser' not in sys.argv:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
