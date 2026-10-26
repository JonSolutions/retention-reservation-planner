#!/usr/bin/env python3
import itertools,json

def key(r):
    x,m,d,p,res,b=r
    m='-' if m is None else str(m); d='-' if d is None else f'{d[0]}:{d[1]}'; p='-' if p is None else f'{p[0]}:{p[1]}'
    return f'x={x}|m={m}|d={d}|p={p}|r={res}|b={b}'

def memval(c,r):
    if c.get('forget'): return None
    x,m,d,_,_,_=r
    return (c['bias']+c['raw_coeff']*x+c['memo_coeff']*(0 if m is None else m+1)+c['due_coeff']*(0 if d is None else d[1]+1))%c['modulus']

def run(I, prefer_last=False):
    N=len(I['scenarios']); T=I['horizon']; pi={p:i for i,p in enumerate(I['plans'])}
    allow={r['id']:set(r['allowed_plans']) for r in I['reservations']}; mem={m['id']:m for m in I['memory_codes']}; aud={q['id']:q for q in I['audits']}
    frontier={}
    for w in range(N):
        r=(I['raw'][0][w],None,None,None,'OPEN',I['initial_audit_budget']); frontier.setdefault(r,set()).add(w)
    total=[0]*N; policy=[]
    for t in range(T):
        nodes=sorted(frontier.items(),key=lambda z:key(z[0])); choices=[]
        for r,ws in nodes:
            row=[]
            for a in I['actions'][t]:
                if a['plan'] not in allow[r[4]]: continue
                if a['audit'] is not None and (r[5]<=0 or t+2>=T): continue
                row.append(a)
            choices.append(row)
        profs=itertools.product(*choices)
        legal=[p for p in profs if len({a['id'] for a in p})<=I['playbook_limit'][t]]
        if not legal: raise RuntimeError('no legal baseline profile')
        chosen=legal[-1] if prefer_last else legal[0]
        nf={}
        for (r,ws),a in zip(nodes,chosen):
            ids=sorted(ws); policy.append({'stage':t,'record':key(r),'scenarios':[I['scenarios'][w]['id'] for w in ids],'action':a['id']})
            pidx=pi[a['plan']]
            for w in ids: total[w]+=I['plan_cost'][t][w][pidx]+a['fixed_cost']
            if t==T-1: continue
            nm=memval(mem[a['memory']],r); nb=r[5]-(a['audit'] is not None); np=(a['audit'],a['plan']) if a['audit'] else None
            for w in ids:
                due=None
                if r[3] is not None:
                    qid,sampled=r[3]; due=(qid,aud[qid]['results'][pi[sampled]][w])
                nr=(I['raw'][t+1][w],nm,due,np,a['next_reservation'],int(nb)); nf.setdefault(nr,set()).add(w)
        frontier=nf
    refs=[s['reference_cost'] for s in I['scenarios']]; weights=[s['weight'] for s in I['scenarios']]
    obj={'max_regret':max(c-r for c,r in zip(total,refs)),'weighted_cost':sum(w*c for w,c in zip(weights,total))}
    return {'objective':obj,'scenario_costs':total,'policy_nodes':len(policy)}

if __name__=='__main__':
    import sys
    print(json.dumps(run(json.load(open(sys.argv[1]))),indent=2,sort_keys=True))
