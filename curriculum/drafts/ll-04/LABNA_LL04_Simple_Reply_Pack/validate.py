import json, pathlib, hashlib, sys
from fractions import Fraction
p=pathlib.Path(__file__).parent
sys.path.insert(0,str(p/'reference'))
from predict import predict
load=lambda f:json.loads((p/f).read_text(encoding='utf8'))
b=load('content/books.json')['books']; policy=load('content/prediction_policy.json'); expected=load('reference/expected_predictions.json'); q=load('server-review/question_bank.draft.json'); keys=load('server-review/answer_key.protected.json')
assert len(b)==10 and sum(len(x['sentences']) for x in b)==200
assert hashlib.sha256((p/'content/books.json').read_bytes()).hexdigest()==policy['source_sha256']
for x in b:
 assert (p/x['cover']).exists()
 assert predict(x['sentences'],policy['seeds'][x['id']])==expected[x['id']]
 assert expected[x['id']]['total']>0
 assert sum(Fraction(c['count'],expected[x['id']]['total']) for c in expected[x['id']]['candidates'])==1
assert predict(b[4]['sentences'],'نجم')['total']==6
assert predict(b[4]['sentences'],'سجل نجم',2)['total']>0
assert predict(b[0]['sentences'],'زركلون')['total']==0
assert predict([{'text':'أ ب.'},{'text':'ج د.'}],'ب')['candidates'][0]['word']=='<END>'
assert len(q)==len(keys)==len(set(x['id'] for x in q))==32
for x in q: assert keys[x['id']] in [o['id'] for o in x['options']]
for typ in ['practice','independent']:
 for obj in ['next_word','frequency','context','limits']: assert sum(x['type']==typ and x['objective']==obj for x in q)==4
assert not any(k in (p/'prediction_preview.html').read_text(encoding='utf8') for k in keys)
assert len(load('content/rag_knowledge.draft.json'))==12
assert len(load('content/misconceptions.draft.json'))==6
print('PASS: corpus hash, 10 books / 200 sentences, reference distributions, zero and END, 32 item/key links, draft knowledge, no protected IDs in preview')

lesson=load('content/lesson.json'); overlay=load('server-review/simple_overlay.protected.json'); assert len(lesson['steps'])==4 and lesson['independent_items_per_attempt']==3
assert len(overlay['assessment']['strands'])==3
index={x['id']:x for x in q}; bank_ids=set()
for strand in overlay['assessment']['strands']:
 for item in strand['eligible_item_ids']:
  assert item not in bank_ids and index[item]['type']=='independent'; bank_ids.add(item)
by={x['id']:x for x in b}; demo=overlay['reply_demo']; history=demo['initial_fragment']; trace=[]
for _ in range(9):
 d=predict(by[demo['book_id']]['sentences'],history,2); assert d['total']; w=d['candidates'][0]['word']; trace.append(w)
 if w=='<END>': break
 history+=' '+w
assert trace==demo['expected_trace'] and trace[-1]=='<END>'
assert 'expected_trace' not in (p/'prediction_preview.html').read_text(encoding='utf8')
print('PASS: four steps, three distinct independent assessment strands, dynamic reply trace and END, protected overlay excluded from preview')
