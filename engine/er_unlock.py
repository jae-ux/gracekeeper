# Elden Ring Garage, a modified version of Save Garage by NotHGM. GNU GPL v3; see LICENSE and NOTICE.
"""Reveal the map and put items in a PS5 Elden Ring save.

How an item is recorded follows ER-Save-Editor by ClayAmore
(https://github.com/ClayAmore/ER-Save-Editor, MIT License, Copyright (c) 2024 ClayAmore)."""
import json
import re
import struct
from pathlib import Path

import er_read

MAP = Path(__file__).with_name('er_map.json')
HANDLE = {'w': 0x80000000, 'a': 0x90000000, 't': 0xA0000000, 'g': 0xB0000000}
EMPTY = 0xFFFFFFFF
# goods that are safe to hand out: upgrade stones, rune items and the like, never quest or key items
GOODS = re.compile(r'(Somber )?(Ancient Dragon )?Smithing Stone( \[\d\])?|Somber Ancient Dragon Smithing Stone|'
                   r'(Golden|Hero\'s|Lord\'s|Numen\'s) Rune( \[\d+\])?|Rune Arc|Larval Tear|(Grave|Ghost) Glovewort \[\d\]|'
                   r'Great (Grave|Ghost) Glovewort')


def catalog():
    """[{'kind', 'id', 'name'}] of everything that can be added."""
    names = json.loads(er_read.ITEMS.read_text('utf-8'))
    out = [{'kind': 'w', 'id': int(i), 'name': n} for i, n in names['w'].items()
           if 1000000 <= int(i) < 50000000 and int(i) % 10000 == 0 and n != 'Unarmed']
    out += [{'kind': 'a', 'id': int(i), 'name': n} for i, n in names['a'].items()
            if int(i) >= 40000 and n not in ('Head', 'Body', 'Arms', 'Legs')]
    out += [{'kind': 't', 'id': int(i), 'name': n} for i, n in names['t'].items()]
    out += [{'kind': 'g', 'id': int(i), 'name': n} for i, n in names['g'].items() if GOODS.fullmatch(n)]
    return sorted(out, key=lambda x: x['name'])


def _who(data, name):
    found = [c for c in er_read.characters(data) if c['name'] == name]
    if len(found) != 1:
        raise ValueError('Could not tell which character to change.')
    return found[0]


def unlock_map(data, name):
    who, out = _who(data, name), bytearray(data)
    flags = json.loads(MAP.read_text('utf-8'))
    for byte, bit in flags['maps'] + flags['graces']:
        out[who['flags'] + byte] |= 1 << bit
    return bytes(out)


def _new_entry(data, name, kind, ident):
    """Give a weapon or armor piece its own record. The record is longer than the empty one it replaces, so what
    follows moves along and the same number of spare bytes at the end of the character's slot are dropped."""
    who = _who(data, name)
    u32 = lambda at: struct.unpack_from('<I', data, at)[0]
    pos, entries = who['start'] + 0x20, []
    for _ in range(0x1400):
        handle, item = u32(pos), u32(pos + 4)
        size = 8 + (13 if item and item >> 28 == 0 else 8 if item and item >> 28 == 1 else 0)
        entries.append((pos, handle, item, size))
        pos += size
    highest = max(range(len(entries)), key=lambda i: entries[i][1] & 0xFFFF)
    spare = [e for e in entries[highest + 1:] if e[1] == 0 and e[2] in (0, EMPTY)]
    if not spare or not entries[0][1]:
        raise ValueError('No room left for another weapon or armor piece.')
    at = spare[0][0]
    handle = HANDLE[kind] | (entries[0][1] & 0x00FF0000) | ((entries[highest][1] & 0xFFFF) + 1)
    if kind == 'w':
        entry = struct.pack('<IIiiIB', handle, ident, -1, -1, EMPTY, 0)
    else:
        entry = struct.pack('<IIii', handle, ident | 0x10000000, -1, -1)
    grow = len(entry) - 8
    used = who['marker'] + 4 + 0x20000 + 12 + 12 + 0x10 + 8 + 0x20 + 0x32 + 0x80
    end = who['start'] + er_read.SLOT_SIZE
    if used + grow > end:
        raise ValueError('This character has no spare room for another weapon or armor piece.')
    out = data[:at] + entry + data[at + 8:used] + data[used + grow:]
    assert len(out) == len(data)
    return out, handle


def _hold(data, name, handle, count, cap):
    """Put handle in the held inventory, or raise how many are held."""
    who, out = _who(data, name), bytearray(data)
    first = who['held'] + 4
    empty = None
    for i in range(0xA80):
        h, q = struct.unpack_from('<II', out, first + i * 12)
        if h == handle and q:
            struct.pack_into('<I', out, first + i * 12 + 4, max(q, min(cap, q + count)))
            return bytes(out)
        if empty is None and (h in (0, EMPTY) or not q):
            empty = first + i * 12
    if empty is None:
        raise ValueError('The inventory is full.')
    keys = first + 0xA80 * 12
    after = keys + 4 + 0x180 * 12                      # next equip index, then next acquisition number
    held = struct.unpack_from('<I', out, who['held'])[0]
    equip, order = struct.unpack_from('<II', out, after)
    struct.pack_into('<III', out, empty, handle, min(cap, count), order)
    struct.pack_into('<I', out, who['held'], held + 1)
    struct.pack_into('<II', out, after, equip + 1, order + 1)
    return bytes(out)


def _remember(data, name, ident):
    """The list of every weapon the character has ever picked up."""
    who, out = _who(data, name), bytearray(data)
    base = who['gdata']
    n = struct.unpack_from('<I', out, base)[0]
    if n >= 0x1B58 or any(struct.unpack_from('<I', out, base + 8 + i * 16)[0] == ident for i in range(n)):
        return data
    struct.pack_into('<IIII', out, base + 8 + n * 16, ident, 0, 0, 0)
    struct.pack_into('<I', out, base, n + 1)
    return bytes(out)


def add_items(data, name, add):
    """add: [{'kind': 'w'|'a'|'t'|'g', 'id', 'count'}], each from catalog()."""
    allowed = {(x['kind'], x['id']) for x in catalog()}
    for item in add:
        kind, ident, count = item.get('kind'), item.get('id'), item.get('count', 1)
        if (kind, ident) not in allowed or type(count) is not int or not 1 <= count <= 99:
            raise ValueError('That item cannot be added.')
        if kind in ('w', 'a'):
            data, handle = _new_entry(data, name, kind, ident)
            data = _hold(data, name, handle, 1, 1)
            if kind == 'w':
                data = _remember(data, name, ident)
        else:
            data = _hold(data, name, HANDLE[kind] | ident, count if kind == 'g' else 1, 99 if kind == 'g' else 1)
    _who(data, name)                                   # the save must still read back as this character
    return data
