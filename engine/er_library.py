# Gracekeeper, a modified version of Save Garage by NotHGM. GNU GPL v3; see LICENSE and NOTICE.
"""The Saves section: every download kept on this computer, with a name of your choosing and a copy to take away."""
import json
import re
import sqlite3
import time
import zipfile
from pathlib import Path

import er_guide
import er_send

ID = re.compile(r'\d{8}-\d{6}')


def _names_file():
    return er_guide.data_dir() / 'er-library.json'


def _names():
    try:
        saved = json.loads(_names_file().read_text('utf-8'))
    except (OSError, ValueError):
        return {}
    return saved if isinstance(saved, dict) else {}


def saves():
    """[{'id', 'what', 'name'}], newest first."""
    names, found = _names(), []
    for console in er_guide.data_dir().glob('consoles/*'):
        for what, folder in er_send.backups(console):
            found.append({'id': folder.name, 'what': what, 'name': names.get(folder.name, '')})
    return sorted(found, key=lambda s: s['id'], reverse=True)


def _folder(ident):
    if not isinstance(ident, str) or not ID.fullmatch(ident):
        return None
    return next((p for p in er_guide.data_dir().glob('consoles/*/er/' + ident) if p.is_dir()), None)


def rename(ident, name):
    if not _folder(ident) or not isinstance(name, str):
        return False
    names = _names()
    names[ident] = name.strip()[:60]
    path = _names_file()
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(names), 'utf-8')
    tmp.replace(path)
    return True


def export(ident, desktop=None):
    """Zip one kept save's memory.dat onto the Desktop. The file name it wrote, or None."""
    folder = _folder(ident)
    found = sorted(folder.glob('unlocked/**/memory.dat'), key=lambda p: '_bu_' in str(p.relative_to(folder))) if folder else []
    if not found:
        return None
    out = 'elden-save-%s.zip' % ident
    with zipfile.ZipFile(Path(desktop or Path.home() / 'Desktop') / out, 'w', zipfile.ZIP_DEFLATED) as z:
        z.write(found[0], 'memory.dat')
    return out
