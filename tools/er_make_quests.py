"""Build engine/er_quests.json: what each quest step changes in the save when "count my ticks" is on.

python tools/er_make_quests.py path/to/er-save-manager
Flag data: Hapfel's er-save-manager, last MIT-licensed commit (3117279). Its files are read, never run.
Its MIT notice is in engine/ER-SAVE-EDITOR-LICENSE.txt.
"""
import ast
import json
import subprocess
import sys
from pathlib import Path

# step -> entries in that project's list. Only talking and choosing: steps that hand over an item or are a fight stay out.
STEPS = {
    'Ranni the Witch': {'ranni.meet': [13], 'ranni.team': [14, 15, 16, 17, 18, 19, 20]},
    'Millicent': {'millicent.church': [2, 3, 4, 5], 'millicent.altus': [11, 12, 14]},
    'Iron Fist Alexander': {'alexander.stuck': [1, 2, 3, 4, 5], 'alexander.gael': list(range(11, 21)),
                            'alexander.festival': [6, 7, 8, 9, 10], 'alexander.gelmir': [23, 24, 25]},
    'Sorceress Sellen': {'sellen.meet': [0, 1, 2, 3]},
    'Rya': {'volcano.manor': [4, 5, 6, 7], 'volcano.istvan': [8]},
    'Hyetta': {'hyetta.grapes': list(range(0, 11)), 'hyetta.vyke': [11, 12], 'hyetta.door': [13]},
    'White Mask Varre': {'varre.talk': [0, 1, 2], 'varre.rose': [4, 5]},
    'Brother Corhyn': {'corhyn.hold': [0], 'corhyn.find': [6, 7, 8, 9, 10], 'corhyn.leyndell': [11, 12, 13, 14, 15],
                       'corhyn.mountain': [26, 27, 28, 29]},
    'Nepheli Loux': {'nepheli.castle': [0, 1, 2], 'nepheli.throne': [20]},
    'Dung Eater': {'dung.cell': [6, 7, 8, 9]},
    'Patches': {'patches.lake': list(range(14, 21))},
}


def keep(flag):
    """Never mark a grace, a map piece or a boss as done."""
    return not (70000 <= flag < 80000 or 62000 <= flag < 64000 or 9100 <= flag < 9200 or 800 <= flag % 10000 < 850)


def place(bst, flag):
    block, index = divmod(flag, 1000)
    return (bst[block] * 125 + index // 8, 7 - index % 8) if block in bst else None


def main(repo):
    def show(path):
        return subprocess.run(['git', '-C', repo, 'show', '3117279:' + path], check=True, capture_output=True, text=True).stdout
    tree = ast.parse(show('src/er_save_manager/data/quest_flags_db.py'))
    node = next(n for n in tree.body if isinstance(n, ast.AnnAssign) and n.target.id == 'QUEST_FLAGS')
    quests = ast.literal_eval(node.value)
    bst = dict(tuple(map(int, line.split(','))) for line in show('src/resources/eventflag_bst.txt').split())
    out = {}
    for npc, steps in STEPS.items():
        for step, entries in steps.items():
            flags = {}
            for i in entries:
                for f in quests[npc][i]['flags']:
                    if keep(f['id']) and place(bst, f['id']):
                        flags[place(bst, f['id'])] = int(f['value'])
            out[step] = [[byte, bit, v] for (byte, bit), v in flags.items()]
    path = Path(__file__).resolve().parent.parent / 'engine/er_quests.json'
    path.write_text(json.dumps(out, separators=(',', ':')), 'utf-8')
    for k, v in out.items():
        print(k, len(v))
    # check the position maths against boss flags this app already reads
    for name, flag in (('rennala', 14000800), ('morgott', 11000800), ('mohg', 12050800), ('rykard', 16000800), ('firegiant', 1052520800)):
        print(name, place(bst, flag))


if __name__ == "__main__":
    main(sys.argv[1])
