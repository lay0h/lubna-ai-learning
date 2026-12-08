"""Standalone draft checker; no production authorization or educator review implied."""
import collections as C, json, pathlib, random
ROOT=pathlib.Path(__file__).resolve().parents[1]
def read(name):return json.loads((ROOT/name).read_text())
P=read('content/practice-bank.json'); V=P['version']; TAGS=list(P['interestTagAliases']); ITEMS=P['items']; STORIES=read('content/teaching-scenes.json')['scenes']; CONCEPTS=['privacy','agency','ethics','help']; INDEX={i['id']:i for i in ITEMS}; SI={i['id']:i for i in STORIES}
KEYS={k['itemId']:k for k in read('server-review/practice-keys.json')['items']}
def select(interests,seed,seen=(),story_seen=(),difficulty='introductory',allowed_difficulties=None):
    if not set(interests)<=set(TAGS) or difficulty not in ['introductory','intermediate','advanced']:raise ValueError('Unknown interest or difficulty')
    if allowed_difficulties is None:allowed_difficulties={'introductory','intermediate','advanced'}
    if not allowed_difficulties or not set(allowed_difficulties)<={'introductory','intermediate','advanced'}:raise ValueError('Invalid bounds')
    rng=random.Random(seed); interests=set(interests); seen=set(seen); story_seen=set(story_seen)
    def match(i):return bool(interests & set(i['interestTags']))
    def rank(i,prior,is_practice):return (i['id'] in prior, (i.get('difficulty')!=difficulty) if is_practice else False,rng.random())
    def pick(pool,concepts,prior,is_practice,cap):
        # Allocate at most one interest-matching item per concept. This is a conservative cap, not a quota.
        result=[]
        for concept in concepts:
            eligible=[i for i in pool if concept in i['conceptIds'] and (not is_practice or i['difficulty'] in allowed_difficulties)]
            eligible.sort(key=lambda i:rank(i,prior,is_practice))
            candidates=[i for i in eligible if not match(i)]
            if not candidates:raise ValueError('No valid plan within interest/difficulty bounds')
            # Pick two with at least one unmatched, favor unseen, then preferred difficulty; personalization is a tie-breaker.
            first=candidates[0]; others=[i for i in eligible if i['id']!=first['id']]
            if not others:raise ValueError('Insufficient distinct items')
            other=min(others,key=lambda i:(i['id'] in prior, (i.get('difficulty')!=difficulty) if is_practice else False, not match(i),rng.random()))
            result.extend([first,other])
        assert sum(match(i) for i in result)<=cap
        if is_practice:rng.shuffle(result)
        else:
            # Keep the teaching concept sequence, mix the two examples within each concept.
            for k in range(0,len(result),2):
                pair=result[k:k+2];rng.shuffle(pair);result[k:k+2]=pair
        return result
    practice=pick(ITEMS,CONCEPTS,seen,True,4); stories=pick(STORIES,CONCEPTS[:3],story_seen,False,3)
    plan=[]
    for i in practice:
        order=[o['id'] for o in i['options']];rng.shuffle(order);plan.append({'itemId':i['id'],'optionOrder':order})
    return {'version':V,'storyIds':[i['id'] for i in stories],'items':plan}
def resume(plan):
    if plan['version']!=V:raise ValueError('Unknown pinned version')
    if len(plan['storyIds'])!=6 or len(set(plan['storyIds']))!=6 or not set(plan['storyIds'])<=SI.keys():raise ValueError('Invalid stories')
    if len(plan['items'])!=8 or len({p['itemId'] for p in plan['items']})!=8:raise ValueError('Invalid practice plan')
    output=[]
    for p in plan['items']:
        i=INDEX[p['itemId']]; opts={o['id']:o for o in i['options']}
        if len(p['optionOrder'])!=3 or set(p['optionOrder'])!=opts.keys():raise ValueError('Invalid option order')
        output.append({**i,'options':[opts[x] for x in p['optionOrder']]})
    if C.Counter(i['conceptIds'][0] for i in output)!=C.Counter({c:2 for c in CONCEPTS}):raise ValueError('Invalid concept balance')
    if C.Counter(SI[s]['conceptIds'][0] for s in plan['storyIds'])!=C.Counter({c:2 for c in CONCEPTS[:3]}):raise ValueError('Invalid story concepts')
    return {'stories':[SI[s] for s in plan['storyIds']],'practice':output}
def validate():
    assert len(ITEMS)==len(INDEX)==len(KEYS)==96
    assert C.Counter(i['difficulty'] for i in ITEMS)=={'introductory':58,'intermediate':28,'advanced':10}
    assert C.Counter(i['conceptIds'][0] for i in ITEMS)=={c:24 for c in CONCEPTS}
    assert C.Counter(t for i in ITEMS for t in i['interestTags'])=={t:6 for t in TAGS}
    assert sum(not i['interestTags'] for i in ITEMS)==48
    assert len(STORIES)==len(SI)==24 and C.Counter(s['conceptIds'][0] for s in STORIES)=={c:8 for c in CONCEPTS[:3]}
    for s in STORIES:
        assert len(s['branches'])==2 and s['recommendedBranchId'] in {b['id'] for b in s['branches']} and s['graded'] is False
        assert all(b['possibleOutcomeAr'] and b['choiceAr'] for b in s['branches']) and s['castAr'] and s['propsAr']
    knowledge=read('tutor/knowledge-base.json')['records']; kids={k['id'] for k in knowledge};assert len(kids)==14
    profiles=read('server-review/misconceptions.json')['profiles']; mids={m['id'] for m in profiles};assert len(mids)==6
    fbids={f['id'] for f in read('tutor/fallback-messages.json')['messages']};assert len(fbids)==6
    sources={s['id'] for s in read('tutor/sources.json')['sources']}
    for k in knowledge:assert set(k['sourceIds'])<=sources and set(k['relatedKnowledgeIds'])<=kids and set(k['misconceptionIds'])<=mids
    for m in profiles:assert set(m['knowledgeIds'])<=kids and m['fallbackId'] in fbids
    for s in STORIES:assert set(s['knowledgeIds'])<=kids
    allitems=[];positions=C.Counter()
    for name,kname,n in [('practice-bank','practice-keys',96),('formative-assessment','formative-keys',12),('mastery-assessment','mastery-keys',8)]:
        rows=read(f'content/{name}.json')['items']; keys={x['itemId']:x for x in read(f'server-review/{kname}.json')['items']};assert len(rows)==len(keys)==n
        for i in rows:
            k=keys[i['id']];oids=[o['id'] for o in i['options']];assert len(set(oids))==len(oids)==3 and k['correctOptionId'] in oids
            assert len({o['textAr'] for o in i['options']})==3
            assert set(i['conceptIds'])<=set(CONCEPTS) and set(k['knowledgeIds'])<=kids and set(k['possibleMisconceptionIds'])<=mids
            assert 'correctOptionId' not in json.dumps(i) and 'explanationAr' not in i
            positions[oids.index(k['correctOptionId'])]+=1;allitems.append(i)
        if name!='practice-bank':assert C.Counter(i['conceptIds'][0] for i in rows)=={c:n//4 for c in CONCEPTS}
    assert len({i['id'] for i in allitems})==116 and len({i['promptAr'] for i in allitems})==116
    corpus=read('tutor/corpus.draft.json');assert corpus['runtimeAllowed'] is False and {c['id'] for c in corpus['chunks']}==kids
    for c in corpus['chunks']:
        assert c['scope']['version']==V and c['scope']['objectiveId']=='DA-03'
        assert not any(i['promptAr'] in c['textAr'] for i in allitems)
    practice_dist=C.Counter(); story_dist=C.Counter(); num=0
    for mask in range(256):
        interests=[t for n,t in enumerate(TAGS) if mask&(1<<n)]
        for offset in [0,1000]:
            seed=mask+offset; difficulty=['introductory','intermediate','advanced'][seed%3]
            plan=select(interests,seed,difficulty=difficulty);assert plan==select(interests,seed,difficulty=difficulty)
            r=resume(plan); assert len(r['practice'])==8 and len(r['stories'])==6
            m=lambda rows:sum(bool(set(i['interestTags'])&set(interests)) for i in rows)
            assert m(r['practice'])<=4 and m(r['stories'])<=3
            practice_dist[m(r['practice'])]+=1;story_dist[m(r['stories'])]+=1
            assert all([o['id'] for o in i['options']]==p['optionOrder'] for i,p in zip(r['practice'],plan['items']))
            num+=1
    first=select(TAGS,10);second=select(TAGS,11,seen=[x['itemId'] for x in first['items']],story_seen=first['storyIds']);assert not {x['itemId'] for x in first['items']}&{x['itemId'] for x in second['items']};assert not set(first['storyIds'])&set(second['storyIds'])
    for bad in [lambda:resume({**first,'version':'invalid'}),lambda:select(['unknown'],1),lambda:select(TAGS,1,allowed_difficulties=set())]:
        try:bad();raise AssertionError('Expected rejection')
        except ValueError:pass
    # A hard difficulty bound must either return compliant items or explicitly fail, never relax silently.
    bound_count=0; bound_fail=0
    for band in ['introductory','intermediate','advanced']:
        try:p=select(TAGS,2,difficulty=band,allowed_difficulties={band});assert all(i['difficulty']==band for i in resume(p)['practice']);bound_count+=1
        except ValueError:bound_fail+=1
    print(json.dumps({'status':'PASS','syntheticPlans':num,'storyPlans':num,'practiceInterestDistribution':dict(sorted(practice_dist.items())),'storyInterestDistribution':dict(sorted(story_dist.items())),'practiceItems':96,'teachingStories':24,'formativeItems':12,'masteryItems':8,'knowledgeRecords':14,'misconceptions':6,'fallbacks':6,'correctOptionPositions':dict(positions),'hardBoundCompliantPlans':bound_count,'hardBoundExplicitRejections':bound_fail,'checks':['unique IDs and exact prompts','reference integrity','difficulty counts','concept balance','interest caps','distinct items','deterministic resume','unseen preference','key separation','draft-only tutor scope','invalid input rejection'],'limitations':'No educator approval, semantic independence proof, actual runtime integration, production authorization, LLM safety test or measured lesson duration.'},ensure_ascii=False,indent=2))
if __name__=='__main__':validate()
