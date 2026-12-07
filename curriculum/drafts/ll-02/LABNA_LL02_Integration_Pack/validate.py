from pathlib import Path
import json, sys, hashlib
from reference.analyze import analyze, words
p=Path(__file__).parent
load=lambda f:json.loads((p/f).read_text(encoding='utf8'))
books=load('content/books.json')['books']; policy=load('content/analysis_policy.json'); stop=set(policy['stopwords'])
assert len(books)==10 and len({b['id'] for b in books})==10
ids=[s['id'] for b in books for s in b['sentences']]; assert len(ids)==len(set(ids))==200
results={}
for b in books:
    assert (p/b['cover']).is_file() and len(b['sentences'])==20
    a=analyze(b,stop); results[b['id']]=a
    freq={x['word']:x['count'] for x in a['frequency']}
    assert freq[b['anchor']]>=2
    for w,rows in a['relationships'].items():
        for x in rows:
            z=next(z for z in a['relationships'][x['word']] if z['word']==w)
            assert z['count']==x['count']==len(x['sentence_ids'])
            expected=[s['id'] for s in b['sentences'] if {w,x['word']}<=set(words(s['text']))]
            assert expected==x['sentence_ids']
    print(b['id'],b['anchor'],freq[b['anchor']],[(x['word'],x['count']) for x in a['relationships'][b['anchor']][:3]])
assert results['space']['relationships']['نجم']!=results['sports']['relationships']['نجم']
bank=load('server-review/question_bank.draft.json'); keys=load('server-review/answer_key.protected.json'); objectives={o['id'] for o in load('content/objectives.json')}
assert len(bank)==len(keys)==32 and {x['id'] for x in bank}==set(keys)
for o in objectives:
    for t in ['practice','independent']: assert len([x for x in bank if x['objective']==o and x['type']==t])==4
for q in bank:
    assert len({x['id'] for x in q['options']})==3 and keys[q['id']] in {x['id'] for x in q['options']}
assert len(load('content/rag_knowledge.draft.json'))==12 and len(load('content/misconceptions.draft.json'))==6
assert len(load('content/lesson.json')['steps'])==5
(p/'reference/expected_analysis.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf8')
print('PASS: 10 books / 200 sentences / 32 questions / 96 options / 32 key links / 12 knowledge chunks / 6 misconceptions; all pair counts checked against source sentences.')
