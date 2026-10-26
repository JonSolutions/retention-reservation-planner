#!/usr/bin/env python3
from __future__ import annotations
import json, pathlib, random, sys

PLANS=['P0','P1','P2']
RESERVATIONS=[
 {'id':'OPEN','allowed_plans':['P0','P1','P2']},
 {'id':'R01','allowed_plans':['P0','P1']},
 {'id':'R12','allowed_plans':['P1','P2']},
 {'id':'R02','allowed_plans':['P0','P2']},
]
MEMORY=[
 {'id':'F','forget':True},
 {'id':'M1','forget':False,'bias':1,'raw_coeff':1,'memo_coeff':2,'due_coeff':1,'modulus':2},
 {'id':'M2','forget':False,'bias':2,'raw_coeff':2,'memo_coeff':1,'due_coeff':2,'modulus':3},
]
ACTIONS_TEMPLATE=[
 ('P0','R01','F',None,0),
 ('P1','R12','M1',None,1),
 ('P2','R02','F',None,0),
 ('P1','R01','M2','Q1',3),
 ('P0','R02','M1','Q0',2),
]

def actions(T):
    out=[]
    for t in range(T):
        row=[]
        for k,(plan,nres,mem,audit,fixed) in enumerate(ACTIONS_TEMPLATE):
            row.append({'id':f'A{t}{k}','plan':plan,'next_reservation':nres,'memory':mem,'audit':audit,'fixed_cost':fixed})
        out.append(row)
    return out

def audits(W, seed=0):
    rng=random.Random(seed)
    ans=[]
    for qi,qid in enumerate(['Q0','Q1']):
        rows=[]
        for p in range(3):
            rows.append([((w*2+p+qi+rng.randrange(3))%3) for w in range(W)])
        ans.append({'id':qid,'results':rows})
    return ans

def pack(raw, plan_cost, refs, weights=None, seed=0, budget=2, note='', playbook_limit=None):
    T=len(raw); W=len(raw[0])
    if weights is None: weights=[1+(i%3) for i in range(W)]
    if playbook_limit is None: playbook_limit=[3]*T
    return {
      'format_version':1,
      'note':note,
      'horizon':T,
      'initial_audit_budget':budget,'playbook_limit':list(playbook_limit),
      'scenarios':[{'id':f'w{i}','weight':int(weights[i]),'reference_cost':int(refs[i])} for i in range(W)],
      'plans':PLANS,
      'reservations':RESERVATIONS,
      'memory_codes':MEMORY,
      'audits':audits(W,seed),
      'raw':raw,
      'plan_cost':plan_cost,
      'actions':actions(T),
    }

def h_recombine():
    # Earlier feeder-condition classifications age out before stage 1, so two prior restoration histories share the same current operating record.
    raw=[[0,0,1,1],[0,0,0,0]]
    # Stage 0 has a common preferred restoration template. At stage 1 the latent damage trajectories would favor different actions, but the expired condition information cannot be used to distinguish them.
    pc=[
      [[0,30,35],[1,30,35],[0,30,35],[1,30,35]],
      [[0,20,40],[1,20,40],[20,0,40],[20,1,40]],
    ]
    return pack(raw,pc,[0,0,0,0],weights=[1,1,1,1],seed=11,budget=0,note='restoration records recombine after temporary condition information becomes stale',playbook_limit=[2,2])

def h_nonseparable():
    # Accumulated outage/resource costs change the root minimax-regret comparison, so a continuation that is not locally preferred can still be required by the complete restoration policy.
    raw=[[0,0],[0,0]]
    pc=[
      [[10,40,40],[0,40,40]],
      [[0,5,40],[10,5,40]],  # A11/P1 adds fixed 1 -> [6,6]
    ]
    return pack(raw,pc,[0,0],weights=[1,1],seed=17,budget=0,note='complete-policy restoration regret differs from local continuation ranking',playbook_limit=[1,1])

def h_reservation():
    # Crew/mobile-resource capacity is reserved before the next condition update. No reservation admits every restoration template, so the commitment cannot be revised after observing the next condition.
    raw=[[0,0,0,0,0,0],[0,0,1,1,2,2]]
    # Make A00,A01,A02 equal at stage 0 after fixed costs.
    pc0=[[0,0,0] for _ in range(6)]
    # Each raw class wants a different stage-1 plan.
    pc1=[]
    for w in range(6):
        k=w//2
        vals=[25,25,25]; vals[k]=0
        pc1.append(vals)
    return pack(raw,[pc0,pc1],[0]*6,weights=[1,2,1,2,1,2],seed=23,budget=0,note='next-interval restoration resources are committed before the condition update',playbook_limit=[2,2])

def h_audit():
    # A field verification launched at t=0 returns at t=2 and is interpreted under the restoration plan/configuration present when the inspection was initiated.
    W=4; T=3
    raw=[
      [0,0,1,1],
      [0,1,0,1],
      [1,1,1,1],
    ]
    # Costs make early field verification useful and make the later restoration action depend on the returned inspection category.
    pc=[
      [[9,0,20],[10,0,20],[9,0,20],[10,0,20]],
      [[0,10,20],[10,0,20],[0,10,20],[10,0,20]],
      [[0,18,30],[18,0,30],[0,18,30],[18,0,30]],
    ]
    x=pack(raw,pc,[0,0,0,0],weights=[1,2,1,2],seed=31,budget=1,note='delayed field verification remains tied to the sampled restoration plan',playbook_limit=[2,2,2])
    # The Q1 table distinguishes inspection results associated with different sampled restoration plans.
    q1=next(q for q in x['audits'] if q['id']=='Q1')
    q1['results'][0]=[0,0,0,0]
    q1['results'][1]=[0,1,0,1]
    q1['results'][2]=[1,0,1,0]
    return x

def h_combo():
    W=8; T=3; rng=random.Random(69)
    raw=[
      [0,0,1,1,2,2,0,1],
      [0,1,0,1,0,1,1,0],
      [1,1,1,1,1,1,1,1],
    ]
    pc=[]
    for t in range(T):
        row=[]
        for w in range(W):
            ideal=(w + 2*t + (w//2))%3
            vals=[]
            for q in range(3):
                vals.append((1 if q==ideal else 10+3*((q+w+t)%2))+rng.randrange(0,3))
            row.append(vals)
        pc.append(row)
    x=pack(raw,pc,[1,0,2,0,3,1,2,4],weights=[1,2,1,3,2,1,3,2],seed=69,budget=1,note='combined restoration case with telemetry aging, resource commitment, delayed verification, and minimax regret',playbook_limit=[2,2,2])
    q0=next(q for q in x['audits'] if q['id']=='Q0')
    q1=next(q for q in x['audits'] if q['id']=='Q1')
    q0['results'][0]=[0,0,1,1,2,2,1,0]; q0['results'][1]=[0,1,1,2,2,0,2,1]; q0['results'][2]=[2,1,0,2,1,0,0,2]
    q1['results'][0]=[1,1,0,0,2,2,0,1]; q1['results'][1]=[0,2,0,2,1,1,2,0]; q1['results'][2]=[2,0,2,0,1,1,0,2]
    return x

def h_playbook():
    # Three operating records would prefer three different procedures, but only two distinct restoration templates can be pre-certified for the stage.
    raw=[[0,1,2,0,1,2],[0,1,2,0,1,2]]
    pc0=[[0,0,0] for _ in range(6)]
    pc1=[]
    for w in range(6):
        k=w%3; v=[30,30,30]; v[k]=0; pc1.append(v)
    return pack(raw,[pc0,pc1],[0]*6,weights=[1,1,1,2,2,2],seed=41,budget=0,note='stage-wide limit on pre-certified restoration procedures',playbook_limit=[3,2])

def public_case():
    # Small public restoration instance showing temporary-condition aging and a resource reservation restriction.
    raw=[[0,1,1],[0,0,1],[1,1,1]]
    pc=[
      [[1,8,12],[2,7,11],[2,7,10]],
      [[1,6,12],[7,1,12],[6,1,12]],
      [[2,8,10],[7,2,10],[8,2,10]],
    ]
    return pack(raw,pc,[0,0,0],weights=[1,2,1],seed=7,budget=1,note='public restoration smoke instance',playbook_limit=[2,2,2])

CASES={'public':public_case,'h_recombine':h_recombine,'h_nonseparable':h_nonseparable,'h_reservation':h_reservation,'h_audit':h_audit,'h_combo':h_combo,'h_playbook':h_playbook}

if __name__=='__main__':
    name=sys.argv[1]; out=pathlib.Path(sys.argv[2]);
    out.write_text(json.dumps(CASES[name](),indent=2,sort_keys=True))
