"""Reference word-pattern analysis; no model, network or external dependencies."""
import re, unicodedata
from collections import Counter, defaultdict

def words(text):
    text=unicodedata.normalize('NFC',text)
    text=''.join(c for c in text if c!='ـ' and not unicodedata.category(c).startswith('M'))
    return re.findall(r'[\u0621-\u063A\u0641-\u064A]+',text)

def analyze(book,stop):
    counts=Counter(); sentences=defaultdict(list); pairs=defaultdict(Counter); evidence=defaultdict(list)
    for s in book['sentences']:
        ws=[w for w in words(s['text']) if w not in stop]
        counts.update(ws)
        uniq=set(ws)
        for a in uniq:
            sentences[a].append(s['id'])
            for b in uniq-{a}:
                pairs[a][b]+=1; evidence[a,b].append(s['id'])
    sort=lambda c: sorted(c.items(),key=lambda x:(-x[1],x[0]))
    return {'frequency':[{'word':w,'count':n,'sentence_ids':sentences[w]} for w,n in sort(counts)],'relationships':{a:[{'word':b,'count':n,'sentence_ids':evidence[a,b]} for b,n in sort(pairs[a])] for a in sorted(counts)}}
