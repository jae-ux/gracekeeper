# Elden Ring Garage, a modified version of Save Garage by NotHGM. GNU GPL v3; see LICENSE and NOTICE.
"""Which saves in a PS5's transfer catalogue are Elden Ring's. Matched by the game's name, never a guessed title ID."""
import re

import gtatitles

NAME_RE = re.compile(r'^elden ring(?!.*nightreign)', re.I)


def find(db, title=None):
    """[(entry ID, owner, folder ID)]. title: a title ID the player picked, for a game the PS5 has no name for.

    A game's saves can sit under another edition's ID (users_savedata_tbl.path_to_title_id), so the folder that is
    looked for is the one the PS5 recorded for that account, which need not be the installed game's own ID."""
    names = gtatitles._rows(db, 'SELECT title_id, title_name FROM app_info_tbl')
    titles = {title} if title else {t for t, n in names
                                    if isinstance(n, str) and NAME_RE.match(re.sub('[™®©]', '', n).strip())}
    moved = set()
    for user, game, folder, _ in _records(db):
        if game in titles:
            moved.add((user, folder))
    folders = titles | {f for _, f in moved}
    return [(i, o, t) for i, o, t in gtatitles.save_entries(db, folders) if t in titles or (o.lower(), t) in moved]


def _records(db):
    """(owner, game ID, folder ID, last written) for each save the PS5 has a record of."""
    for user, game, folder, when in gtatitles._rows(
            db, 'SELECT user_id, title_id, path_to_title_id, last_modified_time FROM users_savedata_tbl'):
        if isinstance(user, int) and isinstance(folder, str) and gtatitles.TITLE_RE.fullmatch(folder):
            yield '%08x' % (user & 0xffffffff), game, folder, when


def saved_times(db):
    """{(owner, folder ID): Unix time the PS5 last wrote that save}."""
    return {(o, f): when for o, _, f, when in _records(db) if isinstance(when, int)}


def report(db):
    """What the catalogue holds when no Elden Ring save was found, so the player can send it back: every save folder
    with its game's name where the PS5 has one, PS4 ones too, and any installed Elden Ring."""
    names = {t: n for t, n in gtatitles._rows(db, 'SELECT title_id, title_name FROM app_info_tbl')
             if isinstance(t, str) and isinstance(n, str)}
    folder = re.compile(r'^/user/home/[0-9a-fA-F]{8}/(savedata[a-z_]*)/([A-Z]{4}[0-9]{5})(?:/|$)')
    found = set()
    for (path,) in gtatitles._rows(db, 'SELECT path FROM dir_entry_info_tbl'):
        m = folder.match(path) if isinstance(path, str) else None
        if m:
            found.add(('PS5' if m.group(1) == 'savedata_prospero' else 'PS4', m.group(2)))
    lines = ['%s save: %s %s' % (kind, title, names.get(title, '(no name)')) for kind, title in sorted(found)]
    lines += ['Installed: %s %s' % (t, n) for t, n in sorted(names.items()) if 'elden' in n.lower()]
    return lines or ['No save folders in the list at all.']
