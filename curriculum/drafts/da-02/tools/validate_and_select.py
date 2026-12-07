"""Standalone draft reference; NOT production authorization, scoring or curriculum integration."""
from pathlib import Path
import json, random, collections, itertools, hashlib
ROOT=Path(__file__).resolve().parents[1]
def read(p): return json.loads((ROOT/p).read_text(encoding='utf-8'))
P=read('content/practice-bank.json'); V=P['version']; ITEMS=P['items']; IDX={i['id']:i for i in ITEMS}
KEYS={k['itemId']:k for k in read('server-review/practice-keys.json')['items']}
TAGS=sorted(P['interestTagAliases']); CONCEPTS={'capability','emotion','learn','error','agency','context'}
def matches(i, interests):return bool(set(i['interestTags']) & set(interests))
def choose_plan(interests, seed, band='intermediate', seen=(), allowed_bands=None):
    """Deterministic, 4 who-can + 4 situations, all 6 concepts, max 4 matched; never relax teacher hard bounds.
    Unseen preferred; falls back to previously seen only when an unseen valid plan cannot be found.
    Reference uses bounded randomized search; absence of plan is not proof of infeasibility.
    No child identifiers; caller must enforce membership and server authorization.
    """
    if not set(interests)<=set(TAGS):raise ValueError('unknown tag; map production enums before calling')
    bands={'introductory':0,'intermediate':1,'advanced':2};target=bands[band]
    allowed=set(allowed_bands if allowed_bands is not None else bands)
    if not allowed or not allowed<=set(bands):raise ValueError('invalid difficulty bounds')
    pool=[i for i in ITEMS if i['difficulty'] in allowed]
    rng=random.Random(seed);seen=set(seen)
    def weighted_pick(candidates,n):
        # Exponential-race weighted sampling without replacement, no client answer exposure.
        return sorted(candidates,key=lambda i:rng.random()**(1/(1+2*(bands[i['difficulty']]==target)+1.5*matches(i,interests))),reverse=True)[:n]
    for allow_seen in [False,True]:
        eligible=[i for i in pool if allow_seen or i['id'] not in seen]
        groups={c:[i for i in eligible if KEYS[i['id']].get('answerCategory')==c] for c in ['human','ai','both']}
        situations=[i for i in eligible if i['kind']=='situation']; who=[i for i in eligible if i['kind']=='who-can']
        if any(not g for g in groups.values()) or len(situations)<4 or len(who)<4:continue
        for _ in range(3500):
            picked=[weighted_pick(g,1)[0] for g in groups.values()];remaining=[i for i in who if i not in picked];picked+=weighted_pick(remaining,1)+weighted_pick(situations,4)
            if sum(matches(i,interests) for i in picked)>4:continue
            if set(c for i in picked for c in i['conceptIds'])!=CONCEPTS:continue
            if len({i['scenarioGroup'] for i in picked})<4:continue
            rng.shuffle(picked);out=[]
            for i in picked:
                order=[o['id'] for o in i['options']];rng.shuffle(order);out.append({'itemId':i['id'],'optionOrder':order})
            return {'version':V,'items':out,'reusedSeenCount':sum(i['id'] in seen for i in picked)}
    raise ValueError('No valid plan found under requested constraints; do not silently relax teacher bounds')
def resume(plan):
    if plan['version']!=V:raise ValueError('Wrong pinned version; load matching immutable draft')
    if len(plan['items'])!=8 or len({p['itemId'] for p in plan['items']})!=8:raise ValueError('invalid saved plan')
    output=[]
    for p in plan['items']:
        item=IDX[p['itemId']]; options={o['id']:o for o in item['options']}
        if set(p['optionOrder'])!=set(options) or len(p['optionOrder'])!=len(options):raise ValueError('Invalid option order')
        output.append({**item,'options':[options[o] for o in p['optionOrder']]})
    return output

def validate():
    assert len(ITEMS)==96==len(IDX)==len(KEYS)
    assert collections.Counter(i['difficulty'] for i in ITEMS)=={'introductory':58,'intermediate':28,'advanced':10}
    assert sum(not i['interestTags'] for i in ITEMS)==48
    assert collections.Counter(t for i in ITEMS for t in i['interestTags'])=={t:6 for t in TAGS}
    assert collections.Counter(k['answerCategory'] for k in KEYS.values() if 'answerCategory'in k)=={'human':16,'ai':16,'both':16}
    assert collections.Counter(i['kind'] for i in ITEMS)=={'who-can':48,'situation':48}
    knowledge=read('tutor/knowledge-base.json')['records']; kids={k['id'] for k in knowledge};assert len(kids)==14
    mis=read('server-review/misconceptions.json')['profiles']; mids={m['id'] for m in mis};assert len(mids)==6
    fbids={f['id'] for f in read('tutor/fallback-messages.json')['messages']};assert len(fbids)==6
    sources={s['id'] for s in read('tutor/sources.json')['sources']}
    for k in knowledge: assert set(k['sourceIds'])<=sources and set(k['relatedKnowledgeIds'])<=kids and set(k['misconceptionIds'])<=mids
    for m in mis:assert set(m['knowledgeIds'])<=kids and m['fallbackId'] in fbids
    allitems=[];correct_positions=collections.Counter()
    for name,kname,n in [('practice-bank','practice-keys',96),('formative-assessment','formative-keys',12),('mastery-assessment','mastery-keys',8)]:
        items=read(f'content/{name}.json')['items'];keys={x['itemId']:x for x in read(f'server-review/{kname}.json')['items']};assert len(items)==len(keys)==n
        for i in items:
            k=keys[i['id']];oids=[o['id'] for o in i['options']];assert len(set(oids))==len(oids)==3 and k['correctOptionId'] in oids
            assert len(set(o['textAr'] for o in i['options']))==3
            assert set(i['conceptIds'])<=CONCEPTS and set(k['knowledgeIds'])<=kids and set(k['possibleMisconceptionIds'])<=mids
            assert 'correctOptionId' not in json.dumps(i) and 'explanationAr' not in i
            correct_positions[oids.index(k['correctOptionId'])]+=1;allitems.append(i)
    assert len({i['id'] for i in allitems})==116 and len({i['promptAr'] for i in allitems})==116
    corpus=read('tutor/corpus.draft.json');assert corpus['runtimeAllowed'] is False
    assert {c['id'] for c in corpus['chunks']}==kids
    for c in corpus['chunks']:
        assert c['scope']['version']==V and c['scope']['objectiveId']=='DA-02'
        assert not any(i['promptAr'] in c['textAr'] for i in allitems)
    assert len(read('content/teaching-scenes.json')['scenes'])==6
    num=0;matches_count=collections.Counter(); reused=0
    for mask in range(256):
        interests=[tag for n,tag in enumerate(TAGS) if mask & (1<<n)]
        for seed_offset in [0,1000]:
            seed=mask+seed_offset;band=['introductory','intermediate','advanced'][seed%3]
            plan=choose_plan(interests,seed,band);again=choose_plan(interests,seed,band);assert plan==again
            rows=resume(plan);assert len({i['id'] for i in rows})==8
            assert sum(i['kind']=='who-can' for i in rows)==4 and sum(i['kind']=='situation' for i in rows)==4
            assert {KEYS[i['id']]['answerCategory'] for i in rows if i['kind']=='who-can'}=={'human','ai','both'}
            assert {c for i in rows for c in i['conceptIds']}==CONCEPTS
            n=sum(matches(i,interests) for i in rows);assert n<=4;matches_count[n]+=1
            assert [i['id'] for i in rows]==[i['itemId'] for i in plan['items']]
            assert all([o['id'] for o in i['options']]==p['optionOrder'] for i,p in zip(rows,plan['items']))
            num+=1
    first=choose_plan(TAGS,999);second=choose_plan(TAGS,1000,seen=[x['itemId'] for x in first['items']]);assert not {x['itemId'] for x in first['items']} & {x['itemId'] for x in second['items']}
    try:resume({**first,'version':'invalid'});raise AssertionError('version rejection missing')
    except ValueError:pass
    try:choose_plan(['unknown'],1);raise AssertionError('unknown tag rejection missing')
    except ValueError:pass
    print(json.dumps({'status':'PASS','syntheticPlans':num,'interestMatchDistribution':dict(sorted(matches_count.items())),'practiceItems':96,'formativeItems':12,'masteryItems':8,'knowledgeRecords':14,'misconceptions':6,'fallbacks':6,'optionCorrectPositionsStoredAllItems':dict(correct_positions),'checks':'IDs, references, counts, answer separation, exact prompt uniqueness, tutor allowlist and scope, 50% cap, all six concepts, category balance, reproducible resume, unseen preference and input rejection','limitations':'No semantic-leakage proof, human educator validation, real app integration, production access control or LLM test.'},ensure_ascii=False,indent=2))
if __name__=='__main__':validate()
