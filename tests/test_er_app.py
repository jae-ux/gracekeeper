import pytest
from types import SimpleNamespace
import json, threading, time, urllib.request, urllib.error
import er_app


def call(server, path, token='t', body=None, host=None):
    req = urllib.request.Request('http://127.0.0.1:%d%s' % (server.server_port, path),
                                 data=None if body is None else json.dumps(body).encode(), headers={'X-Token': token})
    if host:
        req.add_header('Host', host)
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, None


def wait(server, key, value):
    for _ in range(100):
        state = call(server, '/state')[1]
        if state[key] == value or (value is ... and state[key]):
            return state
        time.sleep(0.02)
    raise AssertionError(state)


def serve(run):
    server = er_app.make_server(er_app.Session(run), 't')
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def test_question_and_result():
    server = serve(lambda ui: [ui.ask('Ready?', ['yes'])])
    assert call(server, '/start', body={})[0] == 200
    wait(server, 'question', ...)
    assert call(server, '/start', body={})[0] == 409
    assert call(server, '/answer', body={'choice': 'nope'})[0] == 409
    assert call(server, '/answer', body={'choice': 'yes'})[0] == 200
    assert wait(server, 'status', 'done')['result'] == ['yes']


def test_outsiders_refused():
    server = serve(lambda ui: [])
    assert call(server, '/state', token='wrong')[0] == 403
    assert call(server, '/start', token='wrong', body={})[0] == 403
    assert call(server, '/state', host='evil.example')[0] == 403


def test_failure_shows_plain_message():
    def run(ui):
        raise SystemExit('No PS5 found.')
    server = serve(run)
    call(server, '/start', body={})
    assert wait(server, 'status', 'error')['error'] == 'No PS5 found.'


def test_guide_ticks_are_kept(tmp_path, monkeypatch):
    monkeypatch.setenv('SAVEGARAGE_DATA', str(tmp_path))
    server = serve(lambda ui: [])
    assert call(server, '/tick', body={'id': 'radahn', 'on': True})[0] == 200
    assert call(server, '/tick', body={'id': 'made-up', 'on': True})[0] == 400
    assert call(server, '/tick', token='wrong', body={'id': 'mohg', 'on': True})[0] == 403
    assert call(server, '/guide')[1]['done'] == ['radahn']


def test_every_requirement_is_a_known_flag():
    import er_guide
    needs = [n for _, ns, _ in er_guide.AREAS for n in ns] + [n for _, _, st in er_guide.QUESTS for s in st for n in s[2]]
    assert set(needs) <= set(er_guide.FLAGS)


def test_gear_needs_exist():
    import er_guide
    for gear in er_guide.GEAR:
        assert set(gear[2]) <= set(er_guide.FLAGS) | set(er_guide.STEP_IDS), gear[1]


def test_newest_live_save_is_zipped_to_desktop(tmp_path, monkeypatch):
    import zipfile
    monkeypatch.setenv('SAVEGARAGE_DATA', str(tmp_path))
    assert er_app.copy_save(tmp_path) is False
    for session, image, body in [('1', 'sdimg_sce_sdmemory', b'old'), ('2', 'sdimg_sce_sdmemory', b'live'),
                                 ('2', 'sdimg_sce_bu_sce_sdmemory', b'backup')]:
        folder = tmp_path / 'consoles/abc/er' / session / 'unlocked' / image
        folder.mkdir(parents=True)
        (folder / 'memory.dat').write_bytes(body)
    assert er_app.copy_save(tmp_path) is True
    assert zipfile.ZipFile(tmp_path / 'elden-save.zip').read('memory.dat') == b'live'


def test_hand_ticks_stay_separate_from_what_the_save_shows(tmp_path, monkeypatch):
    import er_guide
    monkeypatch.setenv('SAVEGARAGE_DATA', str(tmp_path))
    monkeypatch.setattr(er_guide, 'from_save', lambda: ({'done': ['rykard']}, None))
    assert er_guide.tick('radahn', True)
    assert er_guide.done() == ['radahn', 'rykard']
    assert er_guide.ticked() == ['radahn']


def test_a_file_that_is_not_a_save_is_reported(tmp_path, monkeypatch):
    import er_guide
    monkeypatch.setenv('SAVEGARAGE_DATA', str(tmp_path))
    folder = tmp_path / 'consoles/abc/er/1/unlocked/sdimg_sce_sdmemory'
    folder.mkdir(parents=True)
    (folder / 'memory.dat').write_bytes(b'nope')
    character, problem = er_guide.from_save()
    assert character is None and 'Too small' in problem


def test_runes_and_stats_edit_changes_only_those_fields():
    import struct
    import er_read
    size = er_read.SLOT0 + er_read.SLOTS * er_read.SLOT_SIZE + 0x60000
    data = bytearray(size)
    player = er_read.SLOT0 + 0x20 + 0x1400 * 8                       # no weapons or armour: 8 bytes an entry
    struct.pack_into('<8I', data, player + 0x34, 15, 10, 11, 14, 13, 9, 9, 7)
    struct.pack_into('<III', data, player + 0x60, 9, 5, 100)
    data[player + 0x94:player + 0x94 + 6] = 'Ann'.encode('utf-16le')
    end = (player + 0x1B0 + 0xD0 + 292 + (4 + 0xA80 * 12 + 4 + 0x180 * 12 + 8) + 116 + 140 + 24 + 4 + 156 + 8 + 4 + 0x12F
           + (4 + 0x780 * 12 + 4 + 0x80 * 12 + 8) + 0x100 + 4 + 40 + 1 + 0x40 + 12 + 0x1008 + 0x34 + 8 + 0x1B58 * 16
           + 0x408 + 0x1D + er_read.EVENT_FLAGS_SIZE + 1 + 5 * 4 + 12 + 4 + 0x11 + 12 + 0x10 + 0xF)
    struct.pack_into('<I', data, end, 2)
    data = bytes(data)
    new = er_read.edit(data, 'Ann', runes=1000, stats={'vigor': 20})
    who = er_read.characters(new)[0]
    assert (who['runes'], who['stats']['vigor'], who['level']) == (1000, 20, 14)
    assert sum(a != b for a, b in zip(data, new)) <= 8


def test_edits_outside_the_games_limits_are_refused():
    import er_read
    import pytest
    for bad in ({'runes': -1}, {'runes': 10 ** 9}, {'stats': {'vigor': 100}}, {'stats': {'luck': 5}}):
        with pytest.raises(ValueError):
            er_read.edit(b'', 'Ann', **bad)


def test_restore_copies_the_chosen_backup_and_drops_it_if_cancelled(tmp_path, monkeypatch):
    import er_send
    old = tmp_path / 'er' / '20260101-000000'
    (old / 'lib').mkdir(parents=True)
    (old / 'lib/x').write_bytes(b'save')
    monkeypatch.setattr(er_send, 'describe', lambda s: None)
    monkeypatch.setattr(er_send, 'label', lambda s: s.name)
    copy = er_send.working_copy(old)
    assert (copy / 'lib/x').read_bytes() == b'save' and copy.name > old.name
    assert [s.name for _, s in er_send.backups(tmp_path)] == [old.name]


def test_update_installs_only_a_newer_complete_release(tmp_path):
    import hashlib
    import json
    import er_update
    new = b'print(2)'
    def server(name, digest):
        meta = json.dumps({'version': 1, 'files': {name: digest}}).encode()
        return lambda url: meta if url.endswith('version.json') else new
    good = hashlib.sha256(new).hexdigest()
    assert 'Nothing changed' in er_update.update(tmp_path, '', server('er_x.py', 'bad'))
    assert 'Nothing changed' in er_update.update(tmp_path, '', server('../app.py', good))
    assert list(tmp_path.iterdir()) == []
    assert er_update.update(tmp_path, '', server('er_x.py', good)).startswith('Updated')
    assert (tmp_path / 'er_x.py').read_bytes() == new
    assert 'latest' in er_update.update(tmp_path, '', server('er_x.py', good))


def test_only_listed_items_can_be_added():
    import er_unlock
    import pytest
    names = {x['name'] for x in er_unlock.catalog()}
    assert 'Moonveil' in names and 'Smithing Stone [1]' in names and 'Academy Glintstone Key' not in names
    with pytest.raises(ValueError):
        er_unlock.add_items(b'', 'Ann', [{'kind': 'g', 'id': 8109, 'count': 1}])


def test_gear_catalog_has_every_tab_and_boss_warnings():
    import er_unlock
    cat = {x['name']: x for x in er_unlock.catalog()}
    assert {x['cat'] for x in cat.values()} >= {'Weapons', 'Shields', 'Armor', 'Talismans', 'Sorceries', 'Incantations', 'Upgrades'}
    assert cat['Comet Azur']['cat'] == 'Sorceries' and cat['Catch Flame']['cat'] == 'Incantations'
    assert cat['Moonveil']['r']['intelligence'] == 23 and 'Magma Wyrm' in cat['Moonveil']['boss']
    assert cat['Blasphemous Blade']['boss'] == 'Rykard'


def test_extra_item_groups():
    import er_unlock
    cat = {x['name']: x['cat'] for x in er_unlock.catalog()}
    assert cat['Black Knife Tiche'] == 'Spirit Ashes' and cat['Golden Seed'] == 'Flasks'
    assert cat['Blood Grease'] == 'Buffs' and cat['Mushroom'] == 'Materials'
    assert cat['Faith-knot Crystal Tear'] == 'Crystal Tears' and 'Fire Pot' not in cat
    assert cat['Flask of Wondrous Physick'] == 'Flasks' and cat['Sacred Tear'] == 'Flasks'
    assert {cat[n] for n in ('Boiled Crab', 'Exalted Flesh', 'Spellproof Dried Liver', 'Uplifting Aromatic', 'Rune Arc')} == {'Buffs'}


def test_saves_library_only_accepts_real_save_ids(tmp_path, monkeypatch):
    import er_library
    monkeypatch.setenv('SAVEGARAGE_DATA', str(tmp_path))
    assert er_library.saves() == []
    assert not er_library.rename('../x', 'a') and er_library.export('../x', tmp_path) is None
    (tmp_path / 'consoles/c/er/20260101-000000/unlocked/s').mkdir(parents=True)
    (tmp_path / 'consoles/c/er/20260101-000000/unlocked/s/memory.dat').write_bytes(b'x')
    assert er_library.rename('20260101-000000', ' Before Margit ')
    assert er_library._names()['20260101-000000'] == 'Before Margit'
    assert er_library.export('20260101-000000', tmp_path) == 'elden-save-20260101-000000.zip'


def test_messages_use_this_apps_name_but_keep_the_original_authors_credit():
    import er_brand
    assert er_brand.clean('Save Garage is set to wait') == 'Gracekeeper is set to wait'
    assert er_brand.clean('pick Save Garage Pairing') == 'pick Gracekeeper Pairing'
    for kept in ("Save Garage's backup service is busy", 'Based on Save Garage by NotHGM'):
        assert er_brand.clean(kept) == kept


def test_quest_steps_that_write_are_real_steps():
    import er_guide
    import er_read
    steps = er_read.quest_steps()
    assert steps and set(steps) <= set(er_guide.STEP_IDS)
    assert all(v in (0, 1) and 0 <= bit < 8 and 0 <= byte < er_read.EVENT_FLAGS_SIZE for f in steps.values() for byte, bit, v in f)


def test_world_tables_are_in_range():
    import er_read
    t = er_read.world_tables()
    places = [p for b in t['bosses'] for p in b[2]] + t['pools'] + [g[1:] for g in t['graces'] + t['colosseums']]
    assert len(t['bosses']) > 200 and len(t['colosseums']) == 3
    assert all(0 <= byte < er_read.EVENT_FLAGS_SIZE and 0 <= bit < 8 for byte, bit in places)


def test_backup_before_sending_drops_a_half_download_and_asks(tmp_path, monkeypatch):
    import er_pull
    import er_send
    app = SimpleNamespace(console_dir=lambda: tmp_path)
    (tmp_path / 'er' / '20260101-000000').mkdir(parents=True)

    def broken(ui, console=None):
        (tmp_path / 'er' / '20260102-000000' / 'lib').mkdir(parents=True)
        raise SystemExit('Download failed')
    monkeypatch.setattr(er_pull, 'run', broken)
    with pytest.raises(SystemExit, match='Nothing was sent'):
        er_send.back_up(app, SimpleNamespace(say=lambda t: None, ask=lambda q, c: er_send.STOP), {})
    assert [p.name for p in (tmp_path / 'er').iterdir()] == ['20260101-000000']
    er_send.back_up(app, SimpleNamespace(say=lambda t: None, ask=lambda q, c: er_send.NO_BACKUP), {})
