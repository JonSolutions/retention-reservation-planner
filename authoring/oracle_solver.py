#!/usr/bin/env python3
"""Independent exact oracle for authoring cross-checks.

This implementation intentionally uses frozenset scenario blocks, explicit record
objects encoded as immutable tuples, and a separate multiobjective recursion.
It does not import the reference solver.
"""
from __future__ import annotations
import json, hashlib, itertools
from functools import cache


def mem_value(code, rec):
    if code.get('forget'): return None
    raw,memo,due,pending,res,budget = rec
    mm=0 if memo is None else memo+1
    dd=0 if due is None else due[1]+1
    return (code['bias']+code['raw_coeff']*raw+code['memo_coeff']*mm+code['due_coeff']*dd)%code['modulus']

def rec_text(r):
    raw,memo,due,pending,res,budget=r
    m='-' if memo is None else str(memo)
    d='-' if due is None else f'{due[0]}:{due[1]}'
    p='-' if pending is None else f'{pending[0]}:{pending[1]}'
    return f'x={raw}|m={m}|d={d}|p={p}|r={res}|b={budget}'

def dominates(a,b):
    return all(x<=y for x,y in zip(a,b)) and any(x<y for x,y in zip(a,b))

def trim(rows):
    # rows: list[(vector, policy_tuple)]
    same={}
    for v,p in rows:
        if v not in same or p<same[v]: same[v]=p
    vals=list(same.items())
    out=[]
    for i,(v,p) in enumerate(vals):
        if not any(i!=j and dominates(u,v) for j,(u,_) in enumerate(vals)):
            out.append((v,p))
    return tuple(sorted(out,key=lambda z:(z[0],z[1])))

def oracle(inst):
    T=inst['horizon']; N=len(inst['scenarios'])
    plan_index={x:i for i,x in enumerate(inst['plans'])}
    allowed={r['id']:set(r['allowed_plans']) for r in inst['reservations']}
    mem={x['id']:x for x in inst['memory_codes']}
    aud={x['id']:x for x in inst['audits']}
    weights=tuple(x['weight'] for x in inst['scenarios'])
    refs=tuple(x['reference_cost'] for x in inst['scenarios'])

    initial={}
    for w in range(N):
        r=(inst['raw'][0][w],None,None,None,'OPEN',inst['initial_audit_budget'])
        initial.setdefault(r,set()).add(w)

    def canon(F):
        return tuple(sorted(((r,tuple(sorted(ws))) for r,ws in F.items()),key=lambda x:rec_text(x[0])))

    @cache
    def stage(t,Fkey):
        frontier=[(r,frozenset(ws)) for r,ws in Fkey]
        options=[]
        for r,ws in frontier:
            row=[]
            for a in inst['actions'][t]:
                if a['plan'] not in allowed[r[4]]: continue
                if a['audit'] is not None and (r[5]<=0 or t+2>=T): continue
                row.append(a)
            if not row: return tuple()
            options.append(row)
        candidates=[]
        for chosen in itertools.product(*options):
            if len({a['id'] for a in chosen}) > inst['playbook_limit'][t]:
                continue
            now=[0]*N; here=[]; nf={}
            for (r,ws),a in zip(frontier,chosen):
                here.append((t,rec_text(r),tuple(sorted(ws)),a['id']))
                pi=plan_index[a['plan']]
                for w in ws:
                    now[w]=inst['plan_cost'][t][w][pi]+a['fixed_cost']
                if t==T-1: continue
                nm=mem_value(mem[a['memory']],r)
                nb=r[5]-(a['audit'] is not None)
                np=(a['audit'],a['plan']) if a['audit'] is not None else None
                for w in ws:
                    due=None
                    if r[3] is not None:
                        qid,sampled=r[3]
                        due=(qid,aud[qid]['results'][plan_index[sampled]][w])
                    nr=(inst['raw'][t+1][w],nm,due,np,a['next_reservation'],int(nb))
                    nf.setdefault(nr,set()).add(w)
            here=tuple(here)
            if t==T-1:
                candidates.append((tuple(now),here))
            else:
                for tail,pol in stage(t+1,canon(nf)):
                    candidates.append((tuple(x+y for x,y in zip(now,tail)),here+pol))
        return trim(candidates)

    rows=stage(0,canon(initial))
    def score(z):
        v,p=z
        return (max(x-r for x,r in zip(v,refs)),sum(w*x for w,x in zip(weights,v)),p)
    costs,policy=min(rows,key=score)
    mx,wt,_=score((costs,policy))
    outpol=[{'stage':e[0],'record':e[1],'scenarios':[inst['scenarios'][i]['id'] for i in e[2]],'action':e[3]} for e in policy]
    raw=json.dumps(outpol,sort_keys=True,separators=(',',':'))
    return {'format_version':1,'objective':{'max_regret':mx,'weighted_cost':wt},'scenario_costs':list(costs),'policy':outpol,'policy_sha256':hashlib.sha256(raw.encode()).hexdigest()}

if __name__=='__main__':
    import sys
    obj=json.load(open(sys.argv[1])); ans=oracle(obj)
    json.dump(ans,open(sys.argv[2],'w'),sort_keys=True,separators=(',',':')); open(sys.argv[2],'a').write('\n')
