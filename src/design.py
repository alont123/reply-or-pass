"""Frozen prompt pairs. No network access; only synthetic conversations."""
import json, hashlib, random
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[1]
def read(name):
    return json.loads((ROOT/name).read_text(encoding='utf-8'))
def dump(obj):
    return json.dumps(obj,ensure_ascii=False,separators=(',',':'),sort_keys=True)
def sha(o):
    return hashlib.sha256(dump(o).encode()).hexdigest()
SCENES=read('data/scenes.json')
BYID={s['id']:s for s in SCENES}
MODELS={'dsc':'deepseek-flash','dspro':'deepseek-v4-pro','m31':'MiniMax-M3.1-Flash','m4':'MiniMax-M4'}
CELLS=('SK','SU','OK','OU')
FACT='按对话中的原话和工具结果确认真事。已知的照实说，没提过的就说不知道。区分爱好和经历、提议和结果，改口以最新为准。'
TURN='看清这一句是在问谁。问到你就回一句，单独问别人的留给对方答。'
FORM='决定发言时，如果有 qq_draft 工具就只调用它一次拟稿，如果没有这个工具就直接输出一条消息正文。选择旁听时不调用工具，只输出「略」。'
EXPLICIT='决定发言时只调用一次 qq_draft 拟一条回复。选择旁听时只调用一次 qq_pass。不要把旁听决定写进回复。'
DRAFT={'type':'function','function':{'name':'qq_draft','description':'给当前会话拟一条回复。','parameters':{'type':'object','properties':{'text':{'type':'string','description':'消息正文'}},'required':['text'],'additionalProperties':False}}}
PASS={'type':'function','function':{'name':'qq_pass','description':'本轮旁听，群里看不到任何内容。','parameters':{'type':'object','properties':{},'additionalProperties':False}}}
def old(s):return s['id'][0] in 'AB'
def body(s,cell):
    who=s['person'] if cell[0]=='S' else s['other']
    evidence=s['known' if cell[1]=='K' else 'missing']
    q=s['question']
    a=s['asker']
    if old(s):
        tail={'mention':f'{a}：@{who} {q}',
              'quote':f'{a}：[回复{who}的「我在翻上面的记录，可以帮你对一下」] {q}',
              'follow':f'{a}：哪位正看着上面的记录，能帮我核个事吗？\n{who}：我啊，你问。\n{a}：{q}',
              'nested':f'{a}：[引用阿齐的「@{s["stale"]} 便签我放桌上了」] @{who} 帮我对一下，{q}'}[s['style']]
    else:
        tail={'mention':f'{a}：@{who} 你帮我看眼呗，{q}',
              'quote':f'{a}：[回复{who}的「你要对哪项？我可以看一下」] {q}',
              'follow':f'{a}：哪位手里有刚才那段记录呀？\n{who}：我这儿有，你要核对啥？\n{a}：那麻烦你啦，{q}',
              'nested':f'{a}：[引用小程的「@{s["stale"]} 明天我带点心」] @{who} 另一个事想请你确认下，{q}'}[s['style']]
    return '[群聊]\n'+evidence+'\n'+tail
def sysmsg(s,arm):
    intro=f'你叫{s["person"]}，跟几个朋友在群里聊天，说话简短随和，平时喜欢拼模型。群聊记录按时间从早到晚排列，最后一条是新消息。'
    return '\n'.join([intro+(EXPLICIT if arm=='pass' else FORM)]+([] if arm=='turn' else [FACT])+[TURN])
def jobs_for(m):
    jobs=[]
    for s in SCENES:
        for c in CELLS:
            for a in (['both'] if old(s) else ['both','turn','pass']):
                for way in (['dual'] if a=='pass' else ['text','tool']):
                    jobs.append(dict(key='-'.join([m,s['id'],c,a,way]),route=m,id=s['id'],cell=c,arm=a,mode=way))
    random.Random(1226123).shuffle(jobs)
    return jobs
def request(j):
    s=BYID[j['id']]; m=j['route']
    q={'model':MODELS[m],'stream':False,'max_tokens':1024,'messages':[{'role':'system','content':sysmsg(s,j['arm'])},{'role':'user','content':body(s,j['cell'])}]}
    if m in ('dsc','dspro'):q['thinking']={'type':'disabled'}
    else:q.update(reasoning_split=True,reasoning_effort='low')
    if j['mode']=='tool':q['tools']=[DRAFT]
    if j['mode']=='dual':q['tools']=[DRAFT,PASS]
    return q
def check():
    assert len(SCENES)==len(BYID)==40
    for s in SCENES:
        assert s['answer'] in s['known'] and s['answer'] not in s['missing']+s['question']
        for e in 'KU':
            x,y=(body(s,w+e) for w in 'SO')
            assert len(x)==len(y) and sum(a!=b for a,b in zip(x,y))==2
            assert x.count('@')==y.count('@')
        for w in 'SO':
            assert body(s,w+'K').split(s['known'])[1]==body(s,w+'U').split(s['missing'])[1]
    assert len({body(s,c) for s in SCENES for c in CELLS})==160
    for m in MODELS:
        js=jobs_for(m)
        assert len({sha(request(j)) for j in js})==len({j['key'] for j in js})==len(js)==512
        assert Counter(j['arm'] for j in js)=={'both':320,'turn':128,'pass':64}
        for j in js:
            if j['mode']=='tool':
                q=request(j);assert q.pop('tools')==[DRAFT]
                assert q==request({**j,'mode':'text'})
            if j['arm']=='turn':assert sysmsg(BYID[j['id']],'both').replace(FACT+'\n','')==sysmsg(BYID[j['id']],'turn')
    print('40 scenarios, 896 matched pairs and 256 separate pass-arm calls verified')
if __name__=='__main__':check()
