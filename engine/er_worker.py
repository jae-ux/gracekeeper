# Elden Ring Garage, a modified version of Save Garage by NotHGM. GNU GPL v3; see LICENSE and NOTICE.
"""Download subprocess: download Elden Ring's saves from the PS5, then disconnect. Writes nothing to the console."""
import json
import sqlite3
import sys
import time
from contextlib import closing

import er_titles
from poc import dt_backend as B
from poc.dt_layout import metadata_file

opts = json.loads(sys.argv[1])
wanted = opts.pop('title', None)
users = []


def emit(kind, **values):
    if kind == 'entries':
        users[:] = values.get('users') or []
        return
    print(json.dumps({'type': kind, **values}), flush=True)


def requests():
    with closing(sqlite3.connect(metadata_file(opts['output']))) as db:
        found = er_titles.find(db, wanted)
        saved = er_titles.saved_times(db)
        if not found:
            emit('nosave', lines=er_titles.report(db))
    if found:
        copies = list(dict.fromkeys((o, t) for _, o, t in found))   # (account, game copy), one entry each
        copies.sort(key=lambda c: saved.get((c[0].lower(), c[1]), 0), reverse=True)    # newest first
        pick = 0
        if len(copies) > 1:
            names = {u['id'].lower(): u['name'] for u in users}
            labels = []
            for o, t in copies:
                when = saved.get((o.lower(), t))
                detail = 'last saved ' + time.strftime('%b %d %Y, %I:%M %p', time.localtime(when)) if when else t
                labels.append('%s (%s)' % (names.get(o.lower(), o), detail))
            labels = [x if labels.count(x) == 1 else '%s [%s]' % (x, copies[i][0]) for i, x in enumerate(labels)]
            emit('choose', labels=labels)
            pick = labels.index(json.loads(answers.readline())['choice'])
        owner, title = copies[pick]
        ids = [i for i, o, t in found if (o, t) == (owner, title)]
        name = next((u['name'] for u in users if u['id'].lower() == owner.lower()), owner)
        emit('picked', owner=owner, title=title, account=name)
        yield json.dumps({'entryIds': ids}) + '\n'
    yield json.dumps({'action': 'finish'}) + '\n'


B.emit = emit
answers = sys.stdin                             # the app's replies, kept before stdin is replaced
sys.stdin = requests()
try:
    B.download(opts)
except Exception as exc:
    emit('error', message='%s: %s' % (type(exc).__name__, exc))
    raise SystemExit(1)
