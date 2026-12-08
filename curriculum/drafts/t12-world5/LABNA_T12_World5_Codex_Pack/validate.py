import json
from pathlib import Path
from collections import Counter
from itertools import product
P=Path(__file__).resolve().parent
def load(s): return json.loads((P/s).read_text(encoding='utf-8'))
journey=load('content/journey_copy.draft.json'); items=load('content/scenarios.draft.json')['items']; keys=load('server-review/answer_key.protected.json')['items']; chunks=load('knowledge/rag_knowledge.draft.json')['chunks']; mis=load('knowledge/misconceptions.draft.json')['misconceptions']; mappings=load('knowledge/scenario_mapping.review.json')['mappings']; obj=load('objectives.json')['objectives']
def unique(seq,key):
 vals=[x[key] for x in seq]; assert len(vals)==len(set(vals)),key; return set(vals)
I=unique(items,'id'); K=unique(keys,'item_id'); C=unique(chunks,'id'); M=unique(mis,'id'); O=unique(obj,'id'); S=unique(journey['stations'],'id')
assert I==K==unique(mappings,'item_id'); assert len(I)==14 and len(C)==20 and len(M)==14 and len(O)==7 and len(S)==5
assert [sum(x['station_id']==s['id'] for x in items) for s in journey['stations']]==[3,4,3,3,1]
bykey={x['item_id']:x for x in keys}; byitem={x['id']:x for x in items}; bychunk={x['id']:x for x in chunks}; bymis={x['id']:x for x in mis}; combos=0
for i in items:
 k=bykey[i['id']]; assert i['station_id'] in S and i['objective_id'] in O
 assert not {'correct_option_id','correct_part_ids','criteria','reply_examples','feedback_ar'} & i.keys()
 if i['type'] in ('compare','missing_context'):
  assert k['correct_option_id'] in unique(i['options'],'id')
 if i['type']=='build_prompt':
  assert len(i['parts'])==4; assert set(k['correct_part_ids'])==unique(i['parts'],'id')
  for part in i['parts']: assert k['correct_part_ids'][part['id']] in unique(part['options'],'id')
  for choices in product(*[[o['id'] for o in part['options']] for part in i['parts']]):
   d=dict(zip([part['id'] for part in i['parts']],choices)); r=k['reply_spec']; n=r['count_by_option'][d['count']]; pool=r.get('lists',r.get('pools'))[d['audience']]; assert len(pool)>=n; combos+=1
 if i['type'] in ('write_prompt','revise_prompt'):
  assert len(unique(k['criteria'],'id'))>=4; assert k['reply_examples']['on_topic_fit']; assert i['max_chars']==300
  if i['type']=='revise_prompt': assert k['hint_policy']=='none_before_independent_submission'; assert unique(i['justification_options'],'id')==unique(k['criteria'],'id')
for m in mappings:
 i=byitem[m['item_id']]; assert m['objective_id']==i['objective_id'] and m['station_id']==i['station_id'] and not m['student_index']
 assert set(m['knowledge_chunk_ids'])<=C and set(m['misconception_ids'])<=M
 for c in m['knowledge_chunk_ids']: assert bychunk[c]['objective_id']==m['objective_id'] and bychunk[c]['station']==m['station_id']
 for x in m['misconception_ids']: assert bymis[x]['knowledge_chunk_id'] in m['knowledge_chunk_ids']
for x in chunks+mis:
 assert x['objective_id'] in O and x['review_status']=='draft' and x['allowed_contexts']==['general_learning','post_activity_review']
 assert not {'correct_option_id','correct_part_ids','item_id','criteria','reply_examples'} & x.keys()
assert combos==48
report={'status':'PASS','stations':len(S),'scenarios':len(I),'knowledge_chunks':len(C),'misconceptions':len(M),'objectives':len(O),'mappings':len(mappings),'build_combinations_structurally_checked':combos,'scope':'JSON schema-like structure, ID references, option references and reply pool capacity only; no application execution, semantic grading, privacy audit, educator approval or live integration tested.'}
(P/'VALIDATION.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8'); print(json.dumps(report,indent=2))
