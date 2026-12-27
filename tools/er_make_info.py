"""Rebuild engine/er_info.json from a checkout of github.com/deliton/eldenring-api (MIT): python tools/er_make_info.py FOLDER
Keeps numbers, short effects and which boss an item comes from. No descriptions."""
import json
import re
import sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root / 'engine'))
import er_unlock

data = Path(sys.argv[1]) / 'api/public/data'
key = lambda n: re.sub(r'[^a-z0-9]', '', n.lower())
load = lambda n: json.loads((data / (n + '.json')).read_text('utf-8'))
pairs = lambda rows, sep=' ': ', '.join('%s%s%s' % (r['name'], sep, r.get('amount', r.get('scaling'))) for r in rows or []
                                        if r.get('amount', r.get('scaling')) not in (0, None, '', '-'))
found = {}
for name in ('weapons', 'shields', 'armors', 'talismans', 'sorceries', 'incantations'):
    for x in load(name):
        lines, needs = [], {}
        for label, field in (('Attack', 'attack'), ('Scales with', 'scalesWith'), ('Damage blocked', 'dmgNegation'),
                             ('Resistance', 'resistance')):
            if pairs(x.get(field)):
                lines.append('%s: %s' % (label, pairs(x[field])))
        for label, field in (('Effect', 'effect'), ('Effect', 'effects'), ('FP cost', 'cost'), ('Memory slots', 'slots'),
                             ('Weight', 'weight')):
            if x.get(field) not in (None, ''):
                lines.append('%s: %s' % (label, x[field]))
        for r in (x.get('requiredAttributes') or x.get('requires') or []):
            word = {'str': 'strength', 'dex': 'dexterity', 'int': 'intelligence', 'fai': 'faith', 'arc': 'arcane'}.get(
                r['name'][:3].lower())
            if word and r.get('amount'):
                needs[word] = r['amount']
        found[key(x['name'])] = {'t': lines, **({'r': needs} if needs else {})}

for name in ('spirits', 'items'):
    for x in load(name):
        lines = ['%s: %s' % (label, x[field]) for label, field in (('Effect', 'effect'), ('FP cost', 'fpCost'), ('HP cost', 'hpCost'))
                 if x.get(field) not in (None, '', '0')]
        found.setdefault(key(x['name']), {'t': lines})

# bosses that drop an item, or whose remembrance buys it
BOSS = {}
for b in load('bosses'):
    for drop in b.get('drops') or []:
        BOSS.setdefault(key(drop), []).append(b['name'])
for boss, items in {
        'Godrick the Grafted': ['Axe of Godrick', 'Grafted Dragon'],
        'Rennala': ['Carian Regal Scepter', "Rennala's Full Moon"],
        'Starscourge Radahn': ['Starscourge Greatsword', 'Lion Greatbow'],
        'Rykard': ['Blasphemous Blade', "Rykard's Rancor"],
        'Morgott': ["Morgott's Cursed Sword"],
        'Fire Giant': ["Giant's Red Braid", 'Burn, O Flame!'],
        'Maliketh': ["Maliketh's Black Blade", 'Black Blade'],
        'Dragonlord Placidusax': ["Dragon King's Cragblade", "Placidusax's Ruin"],
        'Hoarah Loux': ['Axe of Godfrey', "Hoarah Loux's Earthshaker"],
        'Malenia': ['Hand of Malenia', 'Scarlet Aeonia'],
        'Mohg, Lord of Blood': ["Mohgwyn's Sacred Spear", 'Bloodboon'],
        'Astel': ["Bastard's Stars"],
        'Regal Ancestor Spirit': ['Winged Greathorn', "Ancestral Spirit's Horn"],
        'Lichdragon Fortissax': ["Fortissax's Lightning Spear", 'Death Lightning'],
        'Elden Beast': ["Marika's Hammer", 'Sacred Relic Sword'],
        'Ranni questline (Radahn and Rennala first)': ['Dark Moon Greatsword'],
        'Morgott (Mountaintops)': ['Rivers of Blood'],
        'Radahn (Nokron)': ['Mimic Tear Ashes'],
        'two Great Runes (Leyndell)': ['Bolt of Gransax']}.items():
    for item in items:
        BOSS[key(item)] = [boss]

out = {}
for item in er_unlock.catalog():
    k = key(item['name'])
    info = dict(found.get(k) or found.get(re.sub(r'\d+$', '', k)) or {})
    if k in BOSS:
        info['boss'] = ' or '.join(dict.fromkeys(BOSS[k][:3]))
    if info:
        out[item['name']] = info
(root / 'engine/er_info.json').write_text(json.dumps(out, separators=(',', ':')), 'utf-8')
print(len(out), 'described,', sum('boss' in v for v in out.values()), 'behind a boss')
