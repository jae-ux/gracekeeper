# Gracekeeper, a modified version of Save Garage by NotHGM. GNU GPL v3; see LICENSE and NOTICE.
"""Step 1: pull the Elden Ring save off a PS5 and unlock it. Download only: nothing is sent to the PS5.

    python engine/er_pull.py [PPSAxxxxx]
"""
import json
import sys
import threading
import time
from pathlib import Path


def unlock(images, out, decrypt):
    """Decrypt each image into out/<name>. Returns ([(image, folder)], [(image, why)]): one bad file stops no other."""
    done, failed = [], []
    for image in images:
        try:
            folder = out / image.name
            folder.mkdir(parents=True, exist_ok=True)
            done.append((image, decrypt(str(image), str(folder))))
        except Exception as exc:
            failed.append((image, str(exc)))
    return done, failed


def sign_in(app, ui):
    app.load_signin()
    if app.ACCOUNT['signin']:
        report = []
        app.G.account(report=report)
        if not any('refused the key' in line for line in report):
            return
        ui.say('Your GarlicSaves sign-in was revoked. Signing in again...')
        app.sign_out()
    app.signin_start()
    shown = None
    while app.SIGNIN['status'] not in ('done', 'error'):
        if app.SIGNIN['code'] and app.SIGNIN['code'] != shown:
            shown = app.SIGNIN['code']
            ui.code(app.SIGNIN['link'], shown)
        time.sleep(1)
    if app.SIGNIN['status'] == 'error':
        raise SystemExit('GarlicSaves sign-in failed: %s' % app.SIGNIN['error'])


def run(ui, wanted=None, console=None):
    """The whole pull. ui: say(text), code(link, code), ask(question, choices) -> str. Returns the result lines.
    console: the PS5 already picked, so it isn't looked for twice."""
    import app
    import er_brand
    er_brand.apply(app)
    app.DATA.mkdir(parents=True, exist_ok=True)
    app.private_data_folder()
    sign_in(app, ui)
    if not app.backend_reachable():
        raise SystemExit("Can't reach GarlicSaves. Try again later.")
    if not console:
        ui.say('Looking for your PS5 (keep it on, same network)...')
    consoles = [console] if console else app.discover()
    if not consoles:
        raise SystemExit('No PS5 found. Check it is on and on the same network.')
    index = 0
    if len(consoles) > 1:
        labels = ['%s (%s)' % (c['name'], c['host']) for c in consoles]
        index = labels.index(ui.ask('Which PS5?', labels))
    app._select_console(consoles[index])
    if not app.STATE['paired']:
        ui.say('Pairing: on the PS5 open Settings > System > System Software > Data Transfer and pick '
              '"Gracekeeper Pairing". The PS5 saying it can\'t transfer is expected.')
        app.job_pair()
        ui.say('Paired.')
    ui.ask('Save in Elden Ring, then go to the PS5 home screen.', ["I'm ready"])
    c = app.STATE['console']
    session = app.console_dir() / 'er' / time.strftime('%Y%m%d-%H%M%S')
    lib = session / 'lib'
    lib.mkdir(parents=True)
    opts = {'oracleHost': '127.0.0.1', 'oraclePort': app.relay().port, 'clientHost': c['host'], 'output': str(lib),
            'interface': '', 'hostId': c['hostId'], 'systemVersion': c['firmware'], 'hardware': 0,
            'approvalPrefixPath': str(app.prefix_path()), 'waitForSelection': True, 'title': wanted}
    worker = app.spawn(['er_worker', json.dumps(opts)], env=app.oracle_env())
    picked = missing = None
    for line in worker.stdout:
        try:
            event = json.loads(line)
            kind = event['type']
        except (ValueError, KeyError, TypeError):
            continue
        if kind in ('status', 'powerRequired'):
            ui.say(event.get('message', ''))
        elif kind == 'choose':
            choice = ui.ask('Whose Elden Ring save?', event['labels'])
            worker.stdin.write(json.dumps({'choice': choice}) + '\n')
            worker.stdin.flush()
        elif kind == 'picked':
            picked = event
            ui.say('Found Elden Ring (%s) for %s.' % (event['title'], event['account']))
        elif kind == 'nosave':
            missing = event['lines']
        elif kind == 'error':
            raise SystemExit('Download failed: ' + event['message'])
    if worker.wait() == 0 and missing:
        ui.say('No Elden Ring save found. Copy the Result box and send it in the chat.')
        return missing
    if worker.returncode or not picked:
        raise SystemExit('Nothing was downloaded.')
    images = sorted((lib / 'Saves' / picked['owner'] / picked['title']).glob('sdimg_*'))
    if not images:
        raise SystemExit('The download finished but has no save files in it: %s' % lib)
    ui.say('Unlocking %d save file(s) with GarlicSaves...' % len(images))
    done, failed = unlock(images, session / 'unlocked', app.G.decrypt)
    lines = []
    for image, folder in done:
        lines += ['%s: %s, %d bytes' % (image.name, f.relative_to(folder).as_posix(), f.stat().st_size)
                  for f in sorted(Path(folder).rglob('*')) if f.is_file()]
    lines += ['%s: FAILED, %s' % (image.name, why) for image, why in failed]
    ui.say('Your files are in: %s' % session)
    return lines


class Terminal:
    def say(self, text):
        print(text, flush=True)

    def code(self, link, code):
        self.say('Go to %s and enter this code: %s' % (link, code))

    def ask(self, question, choices):
        for i, c in enumerate(choices):
            print(i, c)
        answer = input(question + ' (Return picks 0) ')
        return choices[int(answer or 0)]


def main():
    lines = run(Terminal(), sys.argv[1] if len(sys.argv) > 1 else None)
    print('\nRESULT (copy this back into the chat)\n  ' + '\n  '.join(lines))


if __name__ == '__main__':
    main()
