"""Build engine/er_world.json: bosses, summoning pools and colosseums (graces come from er_graces.json).

python tools/er_make_world.py path/to/er-save-manager path/to/ER-Save-Editor
Boss flags: Hapfel's er-save-manager, last MIT-licensed commit (3117279). Pools and colosseums: ClayAmore's
ER-Save-Editor (MIT/Apache). Both are read, never run.
"""
import ast
import json
import re
import sys
from pathlib import Path

from er_make_quests import place
import subprocess


def main(manager, editor):
    def show(path):
        return subprocess.run(['git', '-C', manager, 'show', '3117279:' + path], check=True, capture_output=True, text=True).stdout
    bst = dict(tuple(map(int, line.split(','))) for line in show('src/resources/eventflag_bst.txt').split())
    tree = ast.parse(show('src/er_save_manager/data/boss_data.py'))
    node = next(n for n in tree.body if getattr(getattr(n, 'target', None) or getattr(n, 'targets', [None])[0], 'id', '') == 'BOSSES')
    bosses = []
    for name, b in ast.literal_eval(node.value).items():
        flags = [list(place(bst, f)) for f in b['flags'] if place(bst, f)]
        if place(bst, b['flags'][0]):
            bosses.append([name, b['category'], flags])  # the first flag is the defeat itself
        else:
            print('skipped', name)
    db = Path(editor) / 'src/db'
    pools = [list(place(bst, int(f))) for f in re.findall(r'\(SummoningPool::\w+, \((\d+),', (db / 'summoning_pools.rs').read_text('utf-8'))
             if place(bst, int(f))]
    colosseums = [[n, *place(bst, int(f))] for f, n in re.findall(r'\(Colosseum::\w+,\((\d+),"([^"]+)"', (db / 'colosseums.rs').read_text('utf-8'))]
    out = {'bosses': bosses, 'pools': pools, 'colosseums': colosseums}
    (Path(__file__).resolve().parent.parent / 'engine/er_world.json').write_text(json.dumps(out, separators=(',', ':')), 'utf-8')
    print(len(bosses), 'bosses', len(pools), 'pools', colosseums)


main(*sys.argv[1:])
