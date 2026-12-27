# Gracekeeper, a modified version of Save Garage by NotHGM. GNU GPL v3; see LICENSE and NOTICE.
"""Send the pulled Elden Ring save back to the PS5, unchanged or with edits, through the engine's send-back."""
import json
import shutil
import sqlite3
import time
import zipfile
from contextlib import closing
from pathlib import Path

import er_pull
import er_read

GO, STOP = 'I deleted it, send now', 'Cancel'


def newest_session(console_dir):
    found = sorted(p for p in (console_dir / 'er').glob('*') if any(p.glob('lib/Saves/*/*/sdimg_*')))
    if not found:
        raise SystemExit('No pulled save yet. Press Get my save first.')
    return found[-1]


def label(sess):
    """What a backup holds, for the picker: when it was downloaded and who was in it."""
    when = time.strftime('%b %d, %I:%M:%S %p', time.strptime(sess.name, '%Y%m%d-%H%M%S'))
    saves = sorted(sess.glob('unlocked/**/memory.dat'), key=lambda p: '_bu_' in str(p.relative_to(sess)))
    found = er_read.characters(saves[0].read_bytes())
    who = max(found, key=lambda c: c['level'])
    return '%s - %s, level %d, %d runes' % (when, who['name'], who['level'], who['runes'])


def backups(console_dir):
    """(label, folder) of every complete download, newest first. Each one is kept as a backup."""
    found = []
    for sess in sorted((console_dir / 'er').glob('*'), reverse=True):
        if (sess / 'restored-from').exists():
            continue                                    # a working copy made by a restore, not a download of its own
        try:
            describe(sess)
            found.append((label(sess), sess))
        except (SystemExit, OSError, ValueError, IndexError, sqlite3.Error):
            continue                                    # a download that never finished
    return found


def working_copy(chosen):
    """A fresh copy of a backup, now the newest session, so sending and later edits start from it."""
    copy = chosen.parent / time.strftime('%Y%m%d-%H%M%S')
    if copy.exists():
        raise SystemExit('Try again in a second. Nothing was sent.')
    copy.mkdir()
    for part in ('lib', 'orig', 'unlocked'):
        if (chosen / part).is_dir():
            shutil.copytree(chosen / part, copy / part)
    (copy / 'restored-from').write_text(chosen.name, 'utf-8')
    return copy


def describe(sess):
    """(owner, title, entry ID, user name, image files) of a pulled session."""
    images = sorted(sess.glob('lib/Saves/*/*/sdimg_*'))
    if not images:
        raise SystemExit('That download has no save files in it. Press Get my save again.')
    owner, title = images[0].parent.parent.name, images[0].parent.name
    meta = sess / 'lib/Transfer-Metadata'
    manifest = json.loads((meta / 'manifest.json').read_text('utf-8'))
    names = {p.name for p in images}
    entry = next((int(k) for k, v in manifest.items()
                  if k.isdigit() and names <= {r['file'] for r in v.get('files', [])}), None)
    if entry is None:
        raise SystemExit('The download is incomplete. Press Get my save again.')
    with closing(sqlite3.connect((meta / 'metadata.db').resolve().as_uri() + '?mode=ro', uri=True)) as db:
        row = db.execute('SELECT user_name FROM user_info_tbl WHERE user_id = ?', (int(owner, 16),)).fetchone()
    return owner, title, entry, row[0] if row else owner, images


def keep_originals(app, sess, owner, title, entry):
    """Copy the downloaded files aside once, and put them back before every send, so each send starts from them."""
    live, orig = sess / 'lib/Saves' / owner / title, sess / 'orig'
    if not orig.is_dir():
        part = sess / 'orig.part'
        shutil.rmtree(part, ignore_errors=True)
        part.mkdir()
        for f in app.transfer_files(live):
            shutil.copyfile(f, part / f.name)
        part.rename(orig)
    for f in app.transfer_files(orig):
        if (live / f.name).read_bytes() != f.read_bytes():
            app.run_tool(['poc.dt_local_saves', 'import', str(sess / 'lib'), str(entry), f.name, str(f)])


def pack(app, ui, sess, entry, images, edits):
    """Change each image's unlocked copy, lock it again with GarlicSaves and put it into the transfer."""
    out = sess / 'enc'
    out.mkdir(exist_ok=True)
    for image in images:
        saves = sorted((sess / 'unlocked' / image.name).rglob('memory.dat'))
        if len(saves) != 1:
            raise SystemExit('The unlocked copy of %s is missing. Press Get my save again.' % image.name)
        mod = sess / 'mod' / image.name
        shutil.rmtree(mod, ignore_errors=True)
        shutil.copytree(saves[0].parent, mod)
        (mod / 'memory.dat').write_bytes(er_read.edit(saves[0].read_bytes(), **edits))
        report = app.normalize_allocation(mod, image.name)
        workspace = sess / 'mod' / (image.name + '.zip')
        with zipfile.ZipFile(workspace, 'w', zipfile.ZIP_DEFLATED) as z:
            for f in sorted(p for p in mod.rglob('*') if p.is_file()):
                z.write(f, f.relative_to(mod.parent).as_posix())
        account = app.sfo_fields(mod / 'sce_sys' / 'param.sfo')['_account']
        if not account:
            raise SystemExit('Could not find the account in the save, so it was not changed.')
        ui.say('Locking %s with GarlicSaves...' % image.name)
        made = app.G.encrypt(str(workspace), account, str(out / image.name), on_status=ui.say)
        app.allocation_warning(made, report, image.name)
        app.run_tool(['poc.dt_local_saves', 'import', str(sess / 'lib'), str(entry), image.name, str(made)])


def upload(app, ui, sess, owner, title, entry, name):
    with app.LOCK:
        app.STATE.update(session=str(sess), user={'id': owner, 'name': name}, users=[{'id': owner, 'name': name}],
                         entryId=entry, title=title, slots=[], removedSaves=[], readyToUpload=True)
    app.start_job('upload', app.job_upload)
    ui.say('Now on the PS5: Settings > System > System Software > Data Transfer > pick "Gracekeeper" (not the Pairing '
           'one) > Start Transfer. When it asks what to transfer, tick ONLY User data. Leave Console Settings unticked.')
    said = set()
    while True:
        with app.LOCK:
            job = json.loads(json.dumps(app.JOB, default=str))
        for line in job.get('log') or []:
            if (line['t'], line['m']) not in said:
                said.add((line['t'], line['m']))
                ui.say(line['m'])
        if job['status'] != 'running':
            break
        time.sleep(1)
    if job['status'] != 'done':
        raise SystemExit('Send failed: %s\n\nYour original files are still on this computer. Send them again from here.'
                         % json.dumps(job.get('error')))


NO_BACKUP = 'Send without a new backup'


def back_up(app, ui, console):
    """Download what is on the PS5 right now, so there is a copy from before anything is replaced.
    The new download is also the one edits apply to. A half-finished one is removed, so it is never sent."""
    sessions = lambda: {p for p in (app.console_dir() / 'er').glob('*') if p.is_dir()}
    before = sessions()
    ui.say('Backing up what is on your PS5 first...')
    try:
        er_pull.run(ui, console=console)
    except (Exception, SystemExit) as exc:
        ui.say(str(getattr(exc, 'code', None) or exc))
    good = False
    for sess in sessions() - before:
        try:
            describe(sess)
            label(sess)
            good = True
        except (SystemExit, OSError, ValueError, IndexError, sqlite3.Error):
            shutil.rmtree(sess, ignore_errors=True)
    if good:
        ui.say('Backup saved on this computer. It is in Saves.')
    elif ui.ask('Could not back up your PS5 save (there may not be one on it). Send anyway?', [STOP, NO_BACKUP]) != NO_BACKUP:
        raise SystemExit('Cancelled. Nothing was sent.')


def run(ui, edits=None, restore=False, which=None):
    """edits: None to send the save back as it was downloaded, else {'name', 'runes', 'stats'} for er_read.edit.
    restore: ask which backup, and send that one as it was downloaded."""
    import app
    import er_brand
    er_brand.apply(app)
    app.DATA.mkdir(parents=True, exist_ok=True)
    app.private_data_folder()
    er_pull.sign_in(app, ui)
    if not app.backend_reachable():
        raise SystemExit("Can't reach GarlicSaves. Nothing was sent.")
    ui.say('Looking for your PS5 (keep it on, same network)...')
    consoles = app.discover()
    if not consoles:
        raise SystemExit('No PS5 found. Nothing was sent.')
    index = 0
    if len(consoles) > 1:
        labels = ['%s (%s)' % (c['name'], c['host']) for c in consoles]
        index = labels.index(ui.ask('Which PS5?', labels))
    app._select_console(consoles[index])
    if not app.STATE['paired']:
        raise SystemExit('This PS5 is not paired any more. Press Get my save to pair it. Nothing was sent.')
    back_up(app, ui, consoles[index])
    chosen = None
    if restore:
        saved = dict(backups(app.console_dir()))
        if not saved:
            raise SystemExit('No backups yet. Press Back up now first.')
        if which:                                       # picked in the Saves section
            chosen = next((folder for folder in saved.values() if folder.name == which), None)
            if not chosen:
                raise SystemExit('That save belongs to a different PS5. Nothing was sent.')
        else:
            pick = ui.ask('Which backup do you want back on your PS5?', [*saved, STOP])
            if pick == STOP:
                raise SystemExit('Cancelled. Nothing was sent.')
            chosen = saved[pick]
    sess = working_copy(chosen) if chosen else newest_session(app.console_dir())
    sent = False
    try:
        result = send(app, ui, sess, edits)
        sent = True
        return result
    finally:
        # A restore that never reached the PS5 leaves nothing behind. One that failed partway stays, to send again.
        if chosen and not sent and not (sess / 'upload-started').exists():
            shutil.rmtree(sess, ignore_errors=True)


def send(app, ui, sess, edits):
    owner, title, entry, name, images = describe(sess)
    keep_originals(app, sess, owner, title, entry)
    if edits:
        pack(app, ui, sess, entry, images, edits)
    answer = ui.ask('Ready. Now delete the Elden Ring save on your PS5 (Settings > Saved Data and Game/App Settings > '
                    'Saved Data (PS5) > Console Storage > Delete), only for %s. This has never been tested: if the send '
                    'fails and cannot be retried, that save is lost from the PS5.' % name, [GO, STOP])
    if answer != GO:
        raise SystemExit('Cancelled. Nothing was sent.')
    (sess / 'upload-started').touch()
    upload(app, ui, sess, owner, title, entry, name)
    return ['Sent. Open Elden Ring and check the save.']
