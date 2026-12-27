# Elden Ring Garage, a modified version of Save Garage by NotHGM. GNU GPL v3; see LICENSE and NOTICE.
"""The Update button: fetch this app's own screens and code (the er_ files) from its GitHub repository."""
import hashlib
import json
import os
import re
import urllib.request
from pathlib import Path

BASE = 'https://raw.githubusercontent.com/jae-ux/erdtree-garage/main/'
HERE = Path(__file__).parent
NAME = re.compile(r'er_[a-z_]+\.(py|html|json)|ER-SAVE-EDITOR-LICENSE\.txt')
LIMIT = 2_000_000


def fetch(url):
    with urllib.request.urlopen(url, timeout=20) as r:
        data = r.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError('too big')
    return data


def installed(here):
    try:
        return int(json.loads((here / 'er_version.json').read_text('utf-8'))['version'])
    except (OSError, ValueError, KeyError):
        return 0


def data_folder():
    return Path(os.environ.get('SAVEGARAGE_DATA') or Path.home() / '.erdtreegarage')


def update(here=None, base=BASE, get=fetch):
    """Install a newer version if there is one. Returns the sentence to show. Nothing changes unless every file checks out."""
    running = installed(HERE) if here is None else 0
    here = here or data_folder() / 'update'
    try:
        latest = json.loads(get(base + 'version.json'))
        version, files = int(latest['version']), dict(latest['files'])
        if version <= max(running, installed(here)):
            return 'You have the latest version.'
        if not files or not all(NAME.fullmatch(n) for n in files):
            raise ValueError('unexpected file name')
        new = {}
        for name, digest in files.items():
            new[name] = get(base + 'engine/' + name)
            if hashlib.sha256(new[name]).hexdigest() != digest:
                return 'The update is still uploading. Try again in a few minutes. Nothing changed.'
    except (OSError, ValueError, KeyError, TypeError):
        return 'Could not check for updates. Nothing changed.'
    try:
        here.mkdir(parents=True, exist_ok=True)
        for name, data in new.items():
            (here / (name + '.new')).write_bytes(data)
        for name in new:
            os.replace(here / (name + '.new'), here / name)
        (here / 'er_version.json').write_text(json.dumps({'version': version}), 'utf-8')
    except OSError:
        return 'Could not save the update on this computer. Nothing changed.'
    return 'Updated. Quit the app and open it again.'
