import re, unicodedata
from collections import Counter

def words(text):
    text=unicodedata.normalize('NFC',text)
    return re.findall(r'[\u0621-\u063a\u0641-\u064a]+',text)

def predict(sentences, history, order=1):
    if order not in (1,2): raise ValueError('order')
    h=tuple(words(history)[-order:]); c=Counter()
    if len(h)!=order: return {'total':0,'candidates':[]}
    for sentence in sentences:
        w=words(sentence['text'])+['<END>']
        for i in range(len(w)-order):
            if tuple(w[i:i+order])==h: c[w[i+order]]+=1
    total=sum(c.values())
    return {'total':total,'candidates':[{'word':k,'count':v,'probability':v/total} for k,v in sorted(c.items(),key=lambda kv:(-kv[1],kv[0]))]}
