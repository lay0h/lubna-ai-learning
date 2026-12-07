from pathlib import Path
import json,collections
p=Path(__file__).parent
def read(n):return json.loads((p/n).read_text(encoding='utf-8'))
items=read('server-review/question_bank.draft.json'); keys=read('server-review/answer_key.protected.json'); lesson=read('content/lesson.json')
assert len(items)==len(keys)==16
assert len({x['id'] for x in items})==16
assert collections.Counter(x['strand'] for x in items)=={s['id']:4 for s in lesson['round']['strands']}
ids=[]
for x in items:
    assert x['version']==lesson['version'] and x['mode']=='independent'
    opts=[o['id'] for o in x['options']];ids+=opts
    assert len(opts)==len(set(opts))==3 and keys[x['id']]['correct_option_id'] in opts
assert len(ids)==len(set(ids))==48
assert set(keys)=={x['id'] for x in items}
html=(p/'final_preview.html').read_text(encoding='utf-8')
assert not any(i in html for i in ids)
assert not any(x['prompt_ar'] in html for x in items)
assert len(read('reference/preview_items.json'))==4
assert len(read('content/curated_conversation.draft.json')['items'])==6
print('PASS: 16 independent draft items, 48 unique options, 16 keys, 4 balanced strands, 6 curated starters; no protected items/IDs in demo HTML.')
