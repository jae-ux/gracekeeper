# Gracekeeper, a modified version of Save Garage by NotHGM. GNU GPL v3; see LICENSE and NOTICE.
"""Read a PS5 Elden Ring save (memory.dat). Changes nothing.

The order and size of a character slot's fields, and the event flag positions, follow ER-Save-Editor by ClayAmore
(https://github.com/ClayAmore/ER-Save-Editor, MIT License, Copyright (c) 2024 ClayAmore)."""
import json
import re
import struct
from pathlib import Path

SLOT0, SLOT_SIZE, SLOTS = 0x70, 0x280000, 10
EVENT_FLAGS_SIZE = 0x1BF99F

# guide id: (byte, bit) in the event flags, set when the boss is beaten
BOSSES = {'rennala': (1409350, 7), 'morgott': (1387975, 7), 'firegiant': (1021225, 7), 'rykard': (1416100, 7),
          'mohg': (1400350, 7)}

GOODS = 0xB0000000
KEYS = {'academykey': (8109, 8174), 'rold': (8107,), 'stonekey': (8000,), 'halig_a': (8176,), 'halig_b': (8175,)}
GREAT_RUNES = [(191, 8148), (192, 8149), (193, 8150), (194, 8151), (195, 8152), (196, 8153)]
BOSS_RUNES = {'radahn': 1, 'morgott': 2, 'rykard': 3, 'mohg': 4}     # owning the rune also proves the win
WEAPONS = {'darkmoon': 3090000, 'gransax': 16090000, 'nightflame': 2140000, 'rivers': 9040000, 'blasphemous': 3140000}
MIMIC = range(207000, 207011)
STATS = ('vigor', 'mind', 'endurance', 'strength', 'dexterity', 'intelligence', 'faith', 'arcane')
MAX_RUNES = 999999999
COMET_AZUR = 4200
GRACES = Path(__file__).with_name('er_graces.json')    # [name, byte, bit] for each site of grace
ITEMS = Path(__file__).with_name('er_items.json')      # names by ID, from ER-Save-Editor's lists
KINDS = (('w', 'Weapons'), ('a', 'Armor'), ('t', 'Talismans'), ('g', 'Items'))


def _items(owned, weapons, armor):
    """[{'kind', 'name', 'count', 'picture'}] for everything held or stored. picture: the name a wiki page would have."""
    names = json.loads(ITEMS.read_text('utf-8'))
    found = {}
    for handle, count in owned.items():
        top, level = handle >> 28, 0
        if handle in weapons:
            full = weapons[handle]
            kind, ident, level = 'w', full // 100 * 100, full % 100
            plain = names['w'].get(str(full // 10000 * 10000))
        elif handle in armor:
            kind, ident, plain = 'a', armor[handle] & 0x0FFFFFFF, None
        elif top in (0xA, 0xB):
            kind, ident, plain = ('t' if top == 0xA else 'g'), handle & 0x0FFFFFFF, None
        else:
            continue
        name = names[kind].get(str(ident)) or (kind == 'w' and plain)
        if not name or name in ('Unarmed', 'Head', 'Body', 'Arms', 'Legs'):
            continue
        key = (kind, name + (' +%d' % level if level else ''), plain or re.sub(r' \+\d+$', '', name))
        found[key] = found.get(key, 0) + count
    order = [k for k, _ in KINDS]
    return [{'kind': dict(KINDS)[k], 'name': n, 'picture': p, 'count': c}
            for (k, n, p), c in sorted(found.items(), key=lambda x: (order.index(x[0][0]), x[0][1]))]


def _slot(data, start):
    """One character: {'name', 'level', 'done'}, or None for an empty or unrecognised slot."""
    u32 = lambda at: struct.unpack_from('<I', data, at)[0]
    pos = start + 0x20
    weapons, armor = {}, {}
    for _ in range(0x1400):
        handle, item = u32(pos), u32(pos + 4)
        pos += 8
        if item and item >> 28 == 0:
            weapons[handle] = item
            pos += 13
        elif item and item >> 28 == 1:
            armor[handle] = item
            pos += 8
    player = pos
    level = u32(player + 0x60)
    name = bytes(data[player + 0x94:player + 0xB4]).decode('utf-16le', 'replace').split('\0')[0]
    if not name or not 1 <= level <= 713:
        return None
    pos = player + 0x1B0 + 0xD0 + 88 + 116 + 88
    owned = {}

    def inventory(at, common, key):
        for first, count in ((at + 4, common), (at + 4 + common * 12 + 4, key)):
            for i in range(count):
                handle, quantity = struct.unpack_from('<II', data, first + i * 12)
                if handle and quantity:
                    owned[handle] = owned.get(handle, 0) + quantity
        return at + 4 + common * 12 + 4 + key * 12 + 8

    held = pos
    pos = inventory(pos, 0xA80, 0x180)
    pos += 116 + 140 + 24
    pos += 4 + u32(pos) * 8                                             # projectiles
    pos += 156 + 8 + 4 + 0x12F
    pos = inventory(pos, 0x780, 0x80)                                   # storage box
    pos += 0x100
    pos += 4 + u32(pos) * 4                                             # regions
    pos += 40 + 1 + 0x40 + 12 + 0x1008 + 0x34 + (8 + 0x1B58 * 16) + 0x408 + 0x1D
    flags = pos
    gdata = flags - 0x1D - 0x408 - (8 + 0x1B58 * 16)

    # the fields after the flags end in a marker that is 2 for a real character: proof that the walk landed right
    pos += EVENT_FLAGS_SIZE + 1
    for _ in range(5):
        pos += 4 + u32(pos)
    pos += 12 + 4 + 0x11 + 12 + 0x10 + 0xF
    if u32(pos) != 2:
        raise ValueError('This save is laid out in a way this app does not know yet.')

    goods = {h - GOODS for h in owned if h >> 28 == 0xB}
    arms = {weapons[h] // 10000 * 10000 for h in owned if h in weapons}
    done = {key for key, (byte, bit) in BOSSES.items() if data[flags + byte] >> bit & 1}
    done |= {key for key, ids in KEYS.items() if goods & set(ids)}
    runes = {i for i, ids in enumerate(GREAT_RUNES) if goods & set(ids)}
    done |= {key for key, i in BOSS_RUNES.items() if i in runes}
    if len(runes) >= 2:
        done.add('tworunes')
    done |= {'gear.' + key for key, base in WEAPONS.items() if base in arms}
    if goods & set(MIMIC):
        done.add('gear.mimic')
    if COMET_AZUR in goods:
        done.add('gear.azur')
    graces = [n for n, byte, bit in json.loads(GRACES.read_text('utf-8')) if data[flags + byte] >> bit & 1]
    return {'name': name, 'level': level, 'done': sorted(done), 'graces': graces, 'runes': u32(player + 0x64),
            'stats': dict(zip(STATS, struct.unpack_from('<8I', data, player + 0x34))), 'at': player, 'start': start, 'held': held, 'gdata': gdata, 'flags': flags, 'marker': pos,
            'runesEver': u32(player + 0x68), 'items': _items(owned, weapons, armor)}


def characters(data):
    """Every character in a memory.dat, in slot order. ValueError when it isn't a save this reads."""
    if len(data) < SLOT0 + SLOTS * SLOT_SIZE:
        raise ValueError('Too small to be an Elden Ring save.')
    try:
        found = [_slot(data, SLOT0 + i * SLOT_SIZE) for i in range(SLOTS)]
    except (struct.error, IndexError):
        raise ValueError('This save is damaged or not laid out as expected.') from None
    return [c for c in found if c]


MAX_RUNES = 999999999


def quest_steps():
    """{step id: [[byte, bit, value]]}, in quest order. Only these steps can be written into a save."""
    return json.loads(Path(__file__).with_name('er_quests.json').read_text('utf-8'))


def world_tables():
    """Bosses, sites of grace, summoning pools and colosseums, each with its place in the event flags."""
    here = Path(__file__)
    tables = json.loads(here.with_name('er_world.json').read_text('utf-8'))
    tables['graces'] = json.loads(GRACES.read_text('utf-8'))
    return tables


def world(data, flags):
    """What is on in this save right now. flags: where the character's event flags start."""
    t = world_tables()
    on = lambda byte, bit: bool(data[flags + byte] >> bit & 1)
    return {'bosses': [[name, region, on(*f[0])] for name, region, f in t['bosses']],
            'graces': [[name, on(byte, bit)] for name, byte, bit in t['graces']],
            'colosseums': [[name, on(byte, bit)] for name, byte, bit in t['colosseums']],
            'pools': [sum(on(*p) for p in t['pools']), len(t['pools'])]}


def _set_world(out, flags, changes):
    """changes: [[kind, index, on]]. For a boss, on means beaten."""
    t = world_tables()
    for change in changes:
        if not (isinstance(change, list) and len(change) == 3 and type(change[1]) is int and type(change[2]) is bool
                and change[0] in ('boss', 'grace', 'colosseum', 'pools')):
            raise ValueError('That change is not one this app makes.')
        kind, i, on = change
        if not 0 <= i < (1 if kind == 'pools' else len(t[kind + ('es' if kind == 'boss' else 's')])):
            raise ValueError('That change is not one this app makes.')
        if kind == 'boss':
            listed = t['bosses'][i][2]
            places = listed[:1] if on else listed  # beating sets only the defeat; reviving clears all that went with it
        elif kind == 'pools':
            places = t['pools']
        else:
            places = [t[kind + 's'][i][1:]]
        for byte, bit in places:
            out[flags + byte] = out[flags + byte] & ~(1 << bit) | on << bit


def edit(data, name, runes=None, stats=None, map=False, add=None, quests=None, world=None):
    """A copy of the save with that character's held runes and/or attributes changed; nothing else is touched.
    stats: {attribute: 1..99} for any of STATS. The level follows the attributes, as the game counts it."""
    if runes is not None and (type(runes) is not int or not 0 <= runes <= MAX_RUNES):
        raise ValueError('Runes must be from 0 to %d.' % MAX_RUNES)
    stats = stats or {}
    if any(k not in STATS or type(v) is not int or not 1 <= v <= 99 for k, v in stats.items()):
        raise ValueError('Each stat must be from 1 to 99.')
    found = [c for c in characters(data) if c['name'] == name]
    if len(found) != 1:
        raise ValueError('Could not tell which character to change.')
    out = bytearray(data)
    at, old = found[0]['at'], found[0]['level']
    if runes is not None:
        held, ever = struct.unpack_from('<II', out, at + 0x64)
        # "runes ever collected" goes up with a raise, so it never reads lower than what is held
        struct.pack_into('<II', out, at + 0x64, runes, min(0xFFFFFFFF, ever + max(0, runes - held)))
    if stats:
        values = [stats.get(k, v) for k, v in zip(STATS, struct.unpack_from('<8I', out, at + 0x34))]
        level = sum(values) - 79
        if not 1 <= level <= 713:
            raise ValueError('Those stats add up to an impossible level.')
        struct.pack_into('<8I', out, at + 0x34, *values)
        struct.pack_into('<I', out, at + 0x60, level)
        # the Load Game list keeps its own copy of the level, after the name, past the ten character slots
        label = name.encode('utf-16le') + b'\0\0'
        i = out.find(label, SLOT0 + SLOTS * SLOT_SIZE)
        while i >= 0:
            if struct.unpack_from('<I', out, i + 0x22)[0] == old:
                struct.pack_into('<I', out, i + 0x22, level)
            i = out.find(label, i + 2)
    if quests:
        known = quest_steps()
        if not set(quests) <= set(known):
            raise ValueError('That quest step cannot be written into a save.')
        flags = found[0]['flags']
        for step in known:  # quest order, so a later step wins over an earlier one
            if step in quests:
                for byte, bit, value in known[step]:
                    out[flags + byte] = out[flags + byte] & ~(1 << bit) | value << bit
    result = bytes(out)
    if map or add:
        import er_unlock
        if map:
            result = er_unlock.unlock_map(result, name)
        if add:
            result = er_unlock.add_items(result, name, add)
    if world:  # last, so a grace switched off here stays off even with the map unlock
        out = bytearray(result)
        _set_world(out, [c for c in characters(result) if c['name'] == name][0]['flags'], world)
        result = bytes(out)
    return result
