#!/usr/bin/env python3
from __future__ import annotations
import hashlib, itertools, json, sys
from functools import lru_cache


def mask_ids(mask,n):
    return tuple(i for i in range(n) if (mask>>i)&1)

def rec_key(r):
    raw,memo,due,pending,res,budget=r
    m='-' if memo is None else str(memo)
    d='-' if due is None else f'{due[0]}:{due[1]}'
    p='-' if pending is None else f'{pending[0]}:{pending[1]}'
    return f'x={raw}|m={m}|d={d}|p={p}|r={res}|b={budget}'

def memo_value(code,r):
    if code.get('forget'): return None
    raw,memo,due,_,_,_=r
    mm=0 if memo is None else memo+1
    dd=0 if due is None else due[1]+1
    return (code['bias']+code['raw_coeff']*raw+code['memo_coeff']*mm+code['due_coeff']*dd)%code['modulus']

def trim(rows):
    best={}
    for v,p in rows:
        old=best.get(v)
        if old is None or p<old: best[v]=p
    items=list(best.items()); out=[]
    for i,(v,p) in enumerate(items):
        dominated=False
        for j,(u,_) in enumerate(items):
            if i==j: continue
            if all(a<=b for a,b in zip(u,v)) and any(a<b for a,b in zip(u,v)):
                dominated=True; break
        if not dominated: out.append((v,p))
    return tuple(sorted(out,key=lambda z:(z[0],z[1])))

def solve_instance(I):
    W=len(I['scenarios']); T=I['horizon']
    weights=tuple(x['weight'] for x in I['scenarios'])
    refs=tuple(x['reference_cost'] for x in I['scenarios'])
    plan_index={x:i for i,x in enumerate(I['plans'])}
    allowed={x['id']:set(x['allowed_plans']) for x in I['reservations']}
    mem={x['id']:x for x in I['memory_codes']}
    audits={x['id']:x for x in I['audits']}

    d={}
    for w in range(W):
        r=(I['raw'][0][w],None,None,None,'OPEN',I['initial_audit_budget'])
        d[r]=d.get(r,0)|(1<<w)
    initial=tuple(sorted(d.items(),key=lambda z:rec_key(z[0])))

    def feasible(t,r):
        ans=[]
        for a in I['actions'][t]:
            if a['plan'] not in allowed[r[4]]: continue
            if a['audit'] is not None and (r[5]<=0 or t+2>=T): continue
            ans.append(a)
        return ans

    @lru_cache(maxsize=None)
    def go(t,frontier):
        choices=[feasible(t,r) for r,_ in frontier]
        if any(not z for z in choices): return tuple()
        rows=[]
        for profile in itertools.product(*choices):
            if len({a['id'] for a in profile}) > I['playbook_limit'][t]:
                continue
            immediate=[0]*W; entries=[]; nf={}
            for (r,mask),a in zip(frontier,profile):
                ids=mask_ids(mask,W)
                entries.append((t,rec_key(r),ids,a['id']))
                pi=plan_index[a['plan']]
                for w in ids:
                    immediate[w]=I['plan_cost'][t][w][pi]+a['fixed_cost']
                if t==T-1: continue
                nm=memo_value(mem[a['memory']],r)
                nb=r[5]-(1 if a['audit'] is not None else 0)
                np=(a['audit'],a['plan']) if a['audit'] is not None else None
                for w in ids:
                    due=None
                    if r[3] is not None:
                        qid,sampled=r[3]
                        due=(qid,audits[qid]['results'][plan_index[sampled]][w])
                    nr=(I['raw'][t+1][w],nm,due,np,a['next_reservation'],nb)
                    nf[nr]=nf.get(nr,0)|(1<<w)
            entries=tuple(entries)
            if t==T-1:
                rows.append((tuple(immediate),entries))
            else:
                child=tuple(sorted(nf.items(),key=lambda z:rec_key(z[0])))
                for cv,cp in go(t+1,child):
                    rows.append((tuple(a+b for a,b in zip(immediate,cv)),entries+cp))
        return trim(rows)

    candidates=go(0,initial)
    if not candidates: raise RuntimeError('no feasible policy')
    def score(z):
        v,p=z
        return (max(x-r for x,r in zip(v,refs)),sum(w*x for w,x in zip(weights,v)),p)
    costs,policy=min(candidates,key=score)
    mx,wt,_=score((costs,policy))
    outpol=[{'stage':t,'record':r,'scenarios':[I['scenarios'][i]['id'] for i in ids],'action':a} for t,r,ids,a in policy]
    raw=json.dumps(outpol,sort_keys=True,separators=(',',':'))
    return {'format_version':1,'objective':{'max_regret':mx,'weighted_cost':wt},'scenario_costs':list(costs),'policy':outpol,'policy_sha256':hashlib.sha256(raw.encode()).hexdigest()}

def main():
    if len(sys.argv)!=3: raise SystemExit('usage: planner INPUT_JSON OUTPUT_JSON')
    I=json.load(open(sys.argv[1])); ans=solve_instance(I)
    with open(sys.argv[2],'w') as f:
        json.dump(ans,f,sort_keys=True,separators=(',',':')); f.write('\n')
if __name__=='__main__': main()
