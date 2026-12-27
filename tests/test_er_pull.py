import sqlite3
import er_titles, er_pull


def catalogue(apps, saves):
    db = sqlite3.connect(':memory:')
    db.execute('CREATE TABLE app_info_tbl (title_id, title_name)')
    db.execute('CREATE TABLE dir_entry_info_tbl (id INTEGER, path)')
    db.executemany('INSERT INTO app_info_tbl VALUES (?,?)', apps)
    db.executemany('INSERT INTO dir_entry_info_tbl VALUES (?,?)',
                   [(i, '/user/home/%s/savedata_prospero/%s/' % (o, t)) for i, o, t in saves])
    return db


def test_finds_elden_ring_and_not_nightreign():
    db = catalogue([('PPSA00001', 'ELDEN RING\u2122'), ('PPSA00002', 'ELDEN RING NIGHTREIGN'), ('PPSA00003', 'Other')],
                   [(1, '1000000a', 'PPSA00001'), (2, '1000000a', 'PPSA00002'), (3, '1000000a', 'PPSA00003')])
    assert er_titles.find(db) == [(1, '1000000a', 'PPSA00001')]


def test_uninstalled_game_is_not_guessed():
    db = catalogue([], [(1, '1000000a', 'PPSA00001')])
    assert er_titles.find(db) == []
    assert er_titles.find(db, title='PPSA00001') == [(1, '1000000a', 'PPSA00001')]


def test_unlock_keeps_going_when_one_file_fails(tmp_path):
    for n in ('sdimg_a', 'sdimg_b'):
        (tmp_path / n).write_bytes(b'x')

    def decrypt(image, out):
        if image.endswith('sdimg_a'):
            raise RuntimeError('nope')
        return out + '/b'

    done, failed = er_pull.unlock(sorted(tmp_path.glob('sdimg_*')), tmp_path / 'out', decrypt)
    assert [p.name for p, _ in done] == ['sdimg_b'] and [p.name for p, _ in failed] == ['sdimg_a']


def test_worker_downloads_only_elden_ring(tmp_path, monkeypatch, capsys):
    """The real transfer download() with the PS5 faked out."""
    import json, runpy, sys
    from pathlib import Path
    from poc import dt_backend as B
    fetched, sent = [], []

    class Fake:
        def __init__(self, *a, **k): pass
        def request(self, *a): sent.append(a[0]); return 1
        def response(self, *a): return 0, b''
        def close(self): pass

    def metadata(data, output):
        db = sqlite3.connect(Path(output) / 'metadata.db')
        db.execute('CREATE TABLE app_info_tbl (title_id, title_name)')
        db.execute("INSERT INTO app_info_tbl VALUES ('PPSA00001','ELDEN RING')")
        db.execute('CREATE TABLE user_info_tbl (user_id, user_name, login_id, online_id)')
        db.execute("INSERT INTO user_info_tbl VALUES (268435466,'Jae','','')")
        db.execute('CREATE TABLE dir_entry_info_tbl (id INTEGER, path, actual_size, target_type)')
        for i, t in ((1, 'PPSA00001'), (2, 'PPSA00009')):
            db.execute('INSERT INTO dir_entry_info_tbl VALUES (?,?,1,0)', (i, '/user/home/1000000a/savedata_prospero/%s/' % t))
        db.commit(); db.close()

    monkeypatch.setattr(B, 'launch_console', lambda *a, **k: {})
    monkeypatch.setattr(B, 'channel_host', lambda *a: '1.2.3.4')
    monkeypatch.setattr(B, 'discovery_versions', lambda r: (1, 1))
    monkeypatch.setattr(B, 'open_data_channel', lambda *a: Fake())
    monkeypatch.setattr(B, 'download_metadata', metadata)
    monkeypatch.setattr(B, 'download_entry', lambda data, i, *a, **k: fetched.append(i))
    monkeypatch.setattr(B, 'save_user_registry', lambda *a: None)
    monkeypatch.setattr(B, 'DtChannel', Fake)
    monkeypatch.setattr(B, 'disconnect_console', lambda c: None)
    monkeypatch.setattr(B, 'power_request_prefix', lambda *a, **k: b'x')
    monkeypatch.setattr(B, 'build_power_request_body', lambda *a: b'')
    monkeypatch.setattr(B, 'hardware_id', lambda *a: 0)
    monkeypatch.setattr(B, 'discovery_host_id', lambda r: 'aa')
    monkeypatch.setattr(B, 'emit', B.emit)
    monkeypatch.setattr(sys, 'stdin', sys.stdin)
    monkeypatch.setattr(sys, 'argv', ['er_worker', json.dumps({'oracleHost': 'h', 'clientHost': 'c', 'interface': '',
                                      'output': str(tmp_path), 'waitForSelection': True})])
    runpy.run_module('er_worker', run_name='__main__')
    out = [json.loads(l) for l in capsys.readouterr().out.splitlines() if l.startswith('{')]
    assert fetched == [1]
    assert [e['account'] for e in out if e['type'] == 'picked'] == ['Jae']
    assert not [e for e in out if e['type'] == 'error']


def test_worker_asks_when_two_profiles_have_a_save(tmp_path, monkeypatch, capsys):
    import io, json, runpy, sys
    from pathlib import Path
    from poc import dt_backend as B
    got = []

    def download(opts):
        db = sqlite3.connect(Path(opts['output']) / 'metadata.db')
        db.execute('CREATE TABLE app_info_tbl (title_id, title_name)')
        db.execute("INSERT INTO app_info_tbl VALUES ('PPSA00001','ELDEN RING')")
        db.execute('CREATE TABLE dir_entry_info_tbl (id INTEGER, path)')
        for i, o in ((1, '1000000a'), (2, '1000000b')):
            db.execute('INSERT INTO dir_entry_info_tbl VALUES (?,?)', (i, '/user/home/%s/savedata_prospero/PPSA00001/' % o))
        db.commit(); db.close()
        B.emit('entries', users=[{'id': '1000000a', 'name': 'Jae'}, {'id': '1000000b', 'name': 'Varian'}])
        got.extend(json.loads(line) for line in sys.stdin)

    monkeypatch.setattr(B, 'download', download)
    monkeypatch.setattr(B, 'emit', B.emit)
    monkeypatch.setattr('poc.dt_layout.metadata_file', lambda out: Path(out) / 'metadata.db')
    monkeypatch.setattr(sys, 'stdin', io.StringIO(json.dumps({'choice': 'Varian (PPSA00001)'}) + '\n'))
    monkeypatch.setattr(sys, 'argv', ['er_worker', json.dumps({'output': str(tmp_path)})])
    runpy.run_module('er_worker', run_name='__main__')
    out = [json.loads(l) for l in capsys.readouterr().out.splitlines()]
    assert out[0] == {'type': 'choose', 'labels': ['Jae (PPSA00001)', 'Varian (PPSA00001)']}
    assert got == [{'entryIds': [2]}, {'action': 'finish'}]


def test_revoked_sign_in_is_replaced_and_a_good_one_is_kept():
    from types import SimpleNamespace
    for status_line, expected in (('HTTP 401; GarlicSaves refused the key', ['out', 'start']), ('HTTP 200', [])):
        calls = []
        app = SimpleNamespace(load_signin=lambda: None, ACCOUNT={'signin': {'key': 'old'}}, SIGNIN={'status': 'done', 'code': None},
                              G=SimpleNamespace(account=lambda report: report.append(status_line)),
                              sign_out=lambda: calls.append('out'), signin_start=lambda: calls.append('start'))
        er_pull.sign_in(app, SimpleNamespace(say=lambda t: None))
        assert calls == expected


def test_report_names_ps4_and_ps5_saves():
    db = catalogue([('CUSA00001', 'ELDEN RING')], [])
    db.executemany('INSERT INTO dir_entry_info_tbl VALUES (?,?)',
                   [(1, '/user/home/1000000a/savedata/CUSA00001/x'), (2, '/user/home/1000000a/savedata_prospero/PPSA00009/')])
    assert er_titles.report(db) == ['PS4 save: CUSA00001 ELDEN RING', 'PS5 save: PPSA00009 (no name)', 'Installed: CUSA00001 ELDEN RING']


def test_save_filed_under_another_editions_id_is_found(tmp_path):
    import sqlite3
    import er_titles
    db = sqlite3.connect(':memory:')
    db.executescript('''
        create table app_info_tbl(title_id, title_name);
        create table dir_entry_info_tbl(id, path);
        create table users_savedata_tbl(user_id, title_id, path_to_title_id, last_modified_time);
        insert into app_info_tbl values('PPSA04610', 'ELDEN RING™');
        insert into dir_entry_info_tbl values(1, '/user/home/0a1b2c3d/savedata_prospero/PPSA03169/');
        insert into dir_entry_info_tbl values(2, '/user/home/1974a999/savedata_prospero/PPSA03169/');
        insert into users_savedata_tbl values(427075984, 'PPSA04610', 'PPSA03169', 1798328228);
    ''')
    assert er_titles.find(db) == [(1, '0a1b2c3d', 'PPSA03169')]
    assert er_titles.saved_times(db) == {('0a1b2c3d', 'PPSA03169'): 1798328228}
