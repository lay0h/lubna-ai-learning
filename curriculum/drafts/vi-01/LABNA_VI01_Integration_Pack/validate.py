from pathlib import Path
import json, hashlib
from PIL import Image
p=Path(__file__).parent
load=lambda path:json.loads((p/path).read_text(encoding='utf-8'))
bank=load('server-review/scenario_bank.draft.json')['items']; keys=load('server-review/answer_keys.json')['keys']; k={x['item_id']:x['correct_option_id'] for x in keys}
assert len(bank)==len(keys)==len(k)==24
assert len({x['id'] for x in bank})==len({x['family_id'] for x in bank})==24
for mode in ('formative','independent'):
 subset=[x for x in bank if x['mode']==mode]; assert len(subset)==12
 for obj in ('digital_image','rgb','resolution'): assert sum(x['objective_id']==obj for x in subset)==4
for x in bank:
 assert len(x['options'])==4 and len({y['id'] for y in x['options']})==4
 assert len({y['text_ar'] for y in x['options']})==4
 assert k[x['id']] in {y['id'] for y in x['options']}
assert len(load('content/rag_knowledge.draft.json')['chunks'])==12
assert len(load('content/misconceptions.draft.json')['entries'])==6
assert len(load('content/lesson.json')['steps'])==5
assert len(load('content/world_map.draft.json')['stations'])==5
a=p/'assets/T06_Interest_Image_Pack'; m=json.loads((a/'manifest.json').read_text(encoding='utf-8'))
assert len(m['assets'])==16 and len(m['interests'])==8
for x in m['assets']:
 f=a/x['path']; assert hashlib.sha256(f.read_bytes()).hexdigest()==x['sha256']
 with Image.open(f) as im: assert im.size==(128,128) and im.mode=='RGB'
 for n,r in x.get('resolution_paths',{}).items():
  with Image.open(a/r) as im: assert im.size==(int(n),int(n))
for x in m['interests'].values(): assert x['exploration_asset_id']!=x['challenge_asset_id']
assert len(list((a/'resolution').glob('*.png')))==40
assert len(list((p/'references').glob('*.webp')))==5
print('PASS: 24 items / keys, 3 objectives × 4 items per mode, 12 knowledge chunks, 6 misconception signals, 5 scenes, 5 stations, 16 asset hashes/dimensions, 40 resolution dimensions, 5 source screenshots. Content and repo integration NOT validated.')
