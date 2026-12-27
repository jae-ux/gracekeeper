"""Write version.json for the next release: python tools/er_release.py NUMBER"""
import hashlib
import json
import sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root / 'engine'))
import er_update

files = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((root / 'engine').iterdir())
         if er_update.NAME.fullmatch(p.name) and p.name != 'er_version.json'}
(root / 'version.json').write_text(json.dumps({'version': int(sys.argv[1]), 'files': files}, indent=1), 'utf-8')
(root / 'engine/er_version.json').write_text(json.dumps({'version': int(sys.argv[1])}), 'utf-8')
