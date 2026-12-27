# Elden Ring Garage, a modified version of Save Garage by NotHGM. GNU GPL v3; see LICENSE and NOTICE.
"""Area and questline guide. Boss wins and items are read from the newest pulled save; the rest is ticked by hand."""
import json
import os
from functools import lru_cache
from pathlib import Path

import er_read

# things the player has or has done. id: label
FLAGS = {
    'radahn': 'Beat Starscourge Radahn', 'mohg': 'Beat Mohg, Lord of Blood', 'rennala': 'Beat Rennala',
    'morgott': 'Beat Morgott', 'firegiant': 'Beat the Fire Giant', 'tworunes': 'Have 2 Great Runes',
    'academykey': 'Have the Academy Glintstone Key', 'rold': 'Have the Rold Medallion',
    'stonekey': 'Have a Stonesword Key to spare', 'rykard': 'Beat Rykard', 'halig_a': 'Haligtree medallion half: Village of the Albinaurics', 'halig_b': 'Haligtree medallion half: Castle Sol',
}

# (name, needs, how)
AREAS = [
    ('Raya Lucaria Academy', ['academykey'], 'Use the key at the sealed gate.'),
    ('Leyndell, Royal Capital', ['tworunes'], 'Two Great Runes open the way in.'),
    ('Mountaintops of the Giants', ['morgott', 'rold'], 'Take the Grand Lift of Rold.'),
    ("Miquella's Haligtree", ['halig_a', 'halig_b'], 'Use the joined medallion at the Rold lift, then head through the snowfield.'),
    ('Mohgwyn Palace', [], "Two ways in: Varré's invitation item, or the portal in the Consecrated Snowfield."),
    ('Crumbling Farum Azula', ['firegiant'], 'Burn the tree at the Forge of the Giants. This changes Leyndell for good, so finish things there first.'),
    ('Shadow of the Erdtree (DLC)', ['radahn', 'mohg'], "Own the DLC, then touch the arm in the cocoon in Mohg's arena."),
]

# id, name, steps of (step id, text, needs, warning)
QUESTS = [
    ('ranni', 'Ranni the Witch', [
        ('meet', "Meet Ranni at Ranni's Rise (past Caria Manor) and agree to serve her.", [], ''),
        ('team', 'Talk to all of her helpers there, then meet Blaidd in Siofra River.', [], ''),
        ('nokron', 'Go down the crater in east Limgrave into Nokron.', ['radahn'], ''),
        ('blade', 'Take the Fingerslayer Blade from the chest in Nokron.', [], ''),
        ('give', 'Give Ranni the blade. You get the Carian Inverted Statue.', [], "This ends Seluvis's questline. Finish anything you want from him first."),
        ('portal', "Use the statue at the Carian Study Hall, then take the portal in Renna's Rise.", [], ''),
        ('shadow', 'Cross Ainsel River, beat the Baleful Shadow and get the Discarded Palace Key.', [], ''),
        ('ring', "Open the chest in Raya Lucaria's Grand Library for the Dark Moon Ring.", ['rennala'], ''),
        ('astel', 'Go through the Lake of Rot, beat Astel and reach the Moonlight Altar.', [], ''),
        ('end', 'Drop into the hole at the Cathedral of Manus Celes and put the ring on her.', [], 'Reward: Dark Moon Greatsword.'),
    ]),
    ('millicent', 'Millicent', [
        ('needle', 'Beat Commander O\'Neil in the Swamp of Aeonia for the Unalloyed Gold Needle.', [], ''),
        ('gowry', "Give the needle to Gowry at his shack, rest, and talk again to get it fixed.", [], ''),
        ('church', 'Give the needle to Millicent at the Church of the Plague.', [], ''),
        ('arm', "Get the Valkyrie's Prosthesis from a chest in the Shaded Castle.", [], ''),
        ('altus', 'Give it to her in Altus Plateau and hear everything she says.', [], ''),
        ('choice', 'Follow her to the Haligtree and choose: help her or challenge her.', ['halig_a', 'halig_b'], 'The two choices give different rewards. You only pick once.'),
    ]),
    ('alexander', 'Iron-Fist Alexander', [
        ('stuck', 'Free him from the ground near Saintsbridge in Limgrave (hit him from behind).', [], ''),
        ('gael', 'Find him again around Gael Tunnel in Caelid.', [], ''),
        ('festival', 'Talk to him at Redmane Castle and fight Radahn.', [], ''),
        ('gelmir', 'Find him in the lava lake at Mt. Gelmir.', ['radahn'], ''),
        ('farum', 'Meet him in Farum Azula and accept the duel.', ['firegiant'], ''),
    ]),
]

# (id, name, needs: flags or quest steps, how to get it, warning)
_RANNI = ['ranni.' + s[0] for s in QUESTS[0][2]]
GEAR = [
    ('darkmoon', 'Dark Moon Greatsword', _RANNI, "Reward at the end of Ranni's questline.", ''),
    ('gransax', 'Bolt of Gransax', ['tworunes'], 'On the giant spear in Leyndell: from Erdtree Sanctuary, go west and take the lift down.',
     'Missable. Get it before you burn the tree at the Forge of the Giants.'),
    ('mimic', 'Mimic Tear Ashes', ['radahn', 'stonekey'], "A chest behind a Stonesword Key gate in Night's Sacred Ground, Nokron.", ''),
    ('nightflame', 'Sword of Night and Flame', [], 'A chest in a hidden room in Caria Manor, Liurnia. Drop down from the upper walkways.', ''),
    ('rivers', 'Rivers of Blood', ['morgott', 'rold'], 'Beat the invader Okina near the Church of Repose in the Mountaintops.', ''),
    ('blasphemous', 'Blasphemous Blade', ['rykard'], "Trade Rykard's Remembrance to Enia at Roundtable Hold.",
     'Each Remembrance buys only one reward.'),
    ('azur', 'Comet Azur', [], 'Talk to Primeval Sorcerer Azur in Mt. Gelmir.', ''),
]

STEP_IDS = ['%s.%s' % (q, s[0]) for q, _, steps in QUESTS for s in steps]


def data_dir():
    return Path(os.environ.get('SAVEGARAGE_DATA') or Path.home() / '.erdtreegarage')


def progress_file():
    return data_dir() / 'er-progress.json'


def newest_save():
    """The newest unlocked memory.dat: latest session, and in it the live save over its backup. None before a pull."""
    data = data_dir()

    def order(p):
        parts = p.relative_to(data).parts
        return parts[3], not any('_bu_' in x for x in parts)

    return max(data.glob('consoles/*/er/*/unlocked/**/memory.dat'), key=order, default=None)


@lru_cache(maxsize=2)
def _read(path, changed):
    found = er_read.characters(path.read_bytes())
    return max(found, key=lambda c: c['level']) if found else None


def from_save():
    """(character or None, why the save couldn't be read or None)."""
    path = newest_save()
    if not path:
        return None, None
    try:
        return _read(path, path.stat().st_mtime_ns), None
    except (OSError, ValueError) as exc:
        return None, str(exc)


ITEM_IDS = ['gear.' + g[0] for g in GEAR]
KNOWN = set(FLAGS) | set(STEP_IDS) | set(ITEM_IDS)


def ticked():
    """What the player ticked by hand."""
    try:
        saved = json.loads(progress_file().read_text('utf-8'))
    except (OSError, ValueError):
        return []
    return [i for i in saved if i in KNOWN] if isinstance(saved, list) else []


def done():
    """Hand ticks plus everything the save shows."""
    character = from_save()[0]
    return sorted(set(ticked()) | set(character['done'] if character else []))


def tick(item, on):
    """Mark one flag or step. False for an id this guide doesn't have."""
    if item not in KNOWN:
        return False
    items = set(ticked())
    items.add(item) if on else items.discard(item)
    path = progress_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(sorted(items)), 'utf-8')
    tmp.replace(path)
    return True


def guide():
    character, problem = from_save()
    return {'flags': FLAGS, 'areas': AREAS, 'quests': QUESTS, 'gear': GEAR, 'done': done(), 'save': character,
            'saveProblem': problem}
