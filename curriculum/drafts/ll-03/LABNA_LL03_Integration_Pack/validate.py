from pathlib import Path
import json,collections
p=Path(__file__).parent
read=lambda f: json.loads((p/f).read_text(encoding='utf-8'))
c=read('content/context_cards.json')['cards']; assert len(c)==8 and len({x['id'] for x in c})==8
for x in c:
 assert len(x['examples'])==2 and {e['meaning_id'] for e in x['examples']}=={'a','b'}
 for e in x['examples']:
  assert x['word'] in e['sentence_ar']; assert all(s in e['sentence_ar'] for s in e['clues_ar'])
b=read('server-review/question_bank.draft.json'); k=read('server-review/answer_key.protected.json'); assert len(b)==32 and len({q['id'] for q in b})==32 and set(k)=={q['id'] for q in b}
assert len({o['id'] for q in b for o in q['options']})==96
assert all(k[q['id']] in {o['id'] for o in q['options']} and len({o['text_ar'] for o in q['options']})==3 for q in b)
assert all(v==4 for v in collections.Counter((q['objective'],q['type']) for q in b).values())
assert len(read('content/rag_knowledge.draft.json'))==12 and len(read('content/misconceptions.draft.json'))==6
assert all(q['id'] not in (p/'context_preview.html').read_text(encoding='utf-8') for q in b)
print('PASS: 8 pairs, 16 sentence/clue mappings, 32 questions, 96 option IDs, 4 items per objective/type, 12 knowledge entries, 6 misconceptions; no protected question IDs in standalone preview.')
