"""Offline reference selector/scorer; not a production security implementation."""
import json, random, itertools, hashlib
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[1]
def load(path): return json.loads((ROOT/path).read_text(encoding='utf8'))
BANK=load('content/assessment-bank.json')['items']; KEYS=load('server-review/assessment-keys.json')['items']; ITEM={i['id']:i for i in BANK}; KEY={k['itemId']:k for k in KEYS}
STRANDS=[s['id'] for s in load('server-review/assessment-rubric.json')['strands']]
class Insufficient(Exception): pass

def plan(seed,exposed=(),targets=None):
    rng=random.Random(seed); selected=[]; excluded=set(exposed)
    targets=targets if targets is not None else [(g,None) for g in STRANDS]
    if not targets or len({g for g,s in targets})!=len(targets): raise ValueError('invalid targets')
    for group,sub in targets:
        available=[k['itemId'] for k in KEYS if k['primaryStrand']==group and (sub is None or k['subskillId']==sub) and k['itemId'] not in excluded]
        if not available: raise Insufficient((group,sub))
        i=rng.choice(available);excluded.add(i);a=[o['id'] for o in ITEM[i]['options']];r=[o['id'] for o in ITEM[i]['reasonOptions']];rng.shuffle(a);rng.shuffle(r)
        selected.append({'itemId':i,'actionOrder':a,'reasonOrder':r,'stage':'action','action':None,'reason':None})
    rng.shuffle(selected)
    return {'version':load('content/lesson.json')['version'],'items':selected}

def score(i,a,r):
    if a is None or r is None:return 'incomplete_not_scored'
    if a not in [o['id'] for o in ITEM[i]['options']] or r not in [o['id'] for o in ITEM[i]['reasonOptions']]:raise ValueError('invalid option')
    return { (True,True):'supported_on_this_item',(True,False):'action_correct_reason_unconfirmed',(False,True):'inconsistent_or_partial',(False,False):'needs_support'}[a==KEY[i]['correctOptionId'],r==KEY[i]['correctReasonOptionId']]

def submit(item,part,option):
    # Simplified model of the stage transition; production event IDs/revisions/auth are not implemented here.
    if part not in ('action','reason') or item['stage']!=part:raise ValueError('stage locked')
    if option not in item[part+'Order']:raise ValueError('invalid option')
    item[part]=option;item['stage']='reason' if part=='action' else 'complete'

def main():
    assert len(BANK)==len(KEYS)==len(ITEM)==len(KEY)==36 and set(ITEM)==set(KEY)
    assert Counter(k['primaryStrand'] for k in KEYS)==dict.fromkeys(STRANDS,6)
    assert len({i['promptAr'] for i in BANK})==36
    all_ids=[];score_cases=0
    for i in BANK:
        k=KEY[i['id']]; assert i['hypothetical']; assert set(i)=={'id','titleAr','promptAr','options','reasonPromptAr','reasonOptions','hypothetical','visualDirectionAr'}
        for field,key in [('options','correctOptionId'),('reasonOptions','correctReasonOptionId')]:
            ids=[o['id'] for o in i[field]];assert len(ids)==len(set(ids))==3 and k[key] in ids;assert len({o['textAr'] for o in i[field]})==3;all_ids+=ids
        for a,r in itertools.product(i['options'],i['reasonOptions']):
            expected=('supported_on_this_item' if a['id']==k['correctOptionId'] and r['id']==k['correctReasonOptionId'] else 'action_correct_reason_unconfirmed' if a['id']==k['correctOptionId'] else 'inconsistent_or_partial' if r['id']==k['correctReasonOptionId'] else 'needs_support')
            assert score(i['id'],a['id'],r['id'])==expected;score_cases+=1
        assert score(i['id'],None,None)=='incomplete_not_scored'
    assert len(all_ids)==len(set(all_ids))
    attempts=0;targeted=0;exhaustions=0;stage_cases=0
    for seed in range(512):
        exposed=set()
        for retry in range(6):
            p=plan(f'{seed}:{retry}',exposed); assert p==plan(f'{seed}:{retry}',exposed)
            restored=json.loads(json.dumps(p)); assert restored==p
            ids={i['itemId'] for i in p['items']}; assert len(ids)==6 and not ids&exposed and {KEY[i]['primaryStrand'] for i in ids}==set(STRANDS)
            exposed|=ids;attempts+=1
            for item in p['items']:
                try:submit(item,'reason',item['reasonOrder'][0]);raise AssertionError('early reason')
                except ValueError:pass
                submit(item,'action',item['actionOrder'][0]);restored=json.loads(json.dumps(item));assert restored==item
                try:submit(item,'action',item['actionOrder'][1]);raise AssertionError('edited action')
                except ValueError:pass
                submit(item,'reason',item['reasonOrder'][0]);assert item['stage']=='complete';stage_cases+=1
        assert len(exposed)==36
        try:plan(seed,exposed);raise AssertionError('reused exposed item')
        except Insufficient:exhaustions+=1
        for g in STRANDS:
            first=next(k for k in KEYS if k['primaryStrand']==g); target=[(g,first['subskillId'])]; available=[k for k in KEYS if k['primaryStrand']==g and k['subskillId']==first['subskillId'] and k['itemId']!=first['itemId']]
            if available:
                result=plan(seed,[first['itemId']],target);new=result['items'][0]['itemId'];assert new!=first['itemId'] and KEY[new]['subskillId']==first['subskillId'];targeted+=1
            else:
                try:plan(seed,[first['itemId']],target);raise AssertionError('substituted subskill')
                except Insufficient:pass
    # Explicitly test exhaustion for all distinct exact subskills, including singleton skills.
    subtests=0
    for g,s in {(k['primaryStrand'],k['subskillId']) for k in KEYS}:
        unavailable=[k['itemId'] for k in KEYS if k['primaryStrand']==g and k['subskillId']==s]
        try:plan(1,unavailable,[(g,s)]);raise AssertionError('subskill substituted')
        except Insufficient:subtests+=1
    report={'status':'passed','scope':'offline structure, reference plan/score and simplified stage transition only; no runtime or educational validity claim','bank':len(BANK),'strands':dict(Counter(k['primaryStrand'] for k in KEYS)),'synthetic_seeds':512,'full_plans_checked':attempts,'six_full_nonrepeating_forms_per_seed':True,'full_exhaustion_checks':exhaustions,'targeted_plans_checked':targeted,'exact_subskill_exhaustion_checks':subtests,'answer_pair_cases_checked':score_cases,'stage_transition_cases_checked':stage_cases,'unique_option_ids':len(all_ids),'runtime_tests':'not run','educator_review':'pending','semantic_independence':'requires review','timing':'unmeasured'}
    print(json.dumps(report,ensure_ascii=False,indent=2)); (ROOT/'VALIDATION.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
if __name__=='__main__':main()
