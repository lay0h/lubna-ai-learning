from pathlib import Path
import json, hashlib
from collections import Counter
p=Path(__file__).resolve().parent
def get(x): return json.loads((p/x).read_text(encoding='utf-8'))
s=get('content/sentences.json'); o=get('content/objectives.json'); obj={x['id'] for x in o}; l=get('content/lesson.json'); b=get('server-review/question_bank.draft.json'); k=get('server-review/answer_key.protected.json'); r=get('content/rag_knowledge.draft.json'); m=get('content/misconceptions.draft.json'); a=get('content/order_activities.json');
assert len(s)==48 and len({x['id'] for x in s})==48 and set(Counter(x['interest_key_proposed'] for x in s).values())=={6}
assert all(x['word_count']==len(x['text_ar'].split()) for x in s)
assert len(l['scenes'])==5 and len({x['id'] for x in l['scenes']})==5
assert len(r)==12 and len(m)==6 and all(x['objective_id'] in obj for x in r+m)
assert all(x['approval']=='pending' for x in r)
assert len(a)==3 and all(len(x['accepted_orders'])==2 and all(sorted(v)==list(range(len(x['tiles']))) for v in x['accepted_orders']) for x in a)
qs=b['practice']+b['assessment']; assert len(b['practice'])==len(b['assessment'])==12
assert len({x['id'] for x in qs})==24 and set(k)=={x['id'] for x in qs}
assert len({x['prompt_ar'] for x in qs})==24
assert all(x['objective_id'] in obj and len(x['options'])==3 and len({v['text_ar'] for v in x['options']})==3 and k[x['id']]['correct_option_id'] in {v['id'] for v in x['options']} for x in qs)
assert len({v['id'] for x in qs for v in x['options']})==72
assert Counter(x['objective_id'] for x in b['assessment'])=={x:4 for x in l['check_plan']['strands']}
# Exhaustively verify all 4x4x4 distinct-objective plans.
import itertools
plans=list(itertools.product(*[[x['id'] for x in b['assessment'] if x['objective_id']==o] for o in l['check_plan']['strands']]))
assert len(plans)==64 and all(len(set(x))==3 for x in plans)
model=p/'tokenizer/labna_demo_ar.model'; manifest=get('tokenizer/manifest.json'); assert hashlib.sha256(model.read_bytes()).hexdigest()==manifest['model_sha256']
import sentencepiece as spm
sp=spm.SentencePieceProcessor(model_file=str(model)); assert sp.get_piece_size()==manifest['vocab_size']
for v in get('tokenizer/test_vectors.json'):
 ids=sp.encode(v['text_ar'],out_type=int); assert ids==v['ids'] and sp.id_to_piece(ids)==v['pieces'] and sp.decode(ids)==v['decoded_ar']==v['text_ar']
for v in s: assert sp.decode(sp.encode(v['text_ar'],out_type=int))==v['text_ar']
print('PASS: 48 sentences / 8 interests; 5 scenes; 3 order activities; 12 RAG chunks; 6 misconception drafts; 24 questions; 72 option IDs; 64 assessment plans; model SHA-256; 5 tokenizer vectors and 48 sentence round trips.')
print('Scope: package structural validation and local tokenizer computation only. No application integration, RAG retrieval, pedagogical pilot, or mastery approval tested.')
