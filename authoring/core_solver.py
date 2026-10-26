from __future__ import annotations
import itertools, json, hashlib
from functools import lru_cache


def _mask_ids(mask, n):
    return tuple(i for i in range(n) if mask >> i & 1)

def _rec_key(rec):
    # rec: (raw,memo,due,pending,res,budget[,tag])
    raw,memo,due,pending,res,budget,*rest = rec
    def q(x): return '-' if x is None else str(x)
    due_s = '-' if due is None else f"{due[0]}:{due[1]}"
    pen_s = '-' if pending is None else f"{pending[0]}:{pending[1]}"
    base=f"x={raw}|m={q(memo)}|d={due_s}|p={pen_s}|r={res}|b={budget}"
    if rest:
        base += "|h=" + "/".join(rest[0])
    return base

def public_rec_key(rec):
    raw,memo,due,pending,res,budget,*_ = rec
    def q(x): return '-' if x is None else str(x)
    due_s = '-' if due is None else f"{due[0]}:{due[1]}"
    pen_s = '-' if pending is None else f"{pending[0]}:{pending[1]}"
    return f"x={raw}|m={q(memo)}|d={due_s}|p={pen_s}|r={res}|b={budget}"

def memory_token(code, rec):
    if code.get('forget', False): return None
    raw,memo,due,_,_,_,*_ = rec
    duev = 0 if due is None else int(due[1]) + 1
    memv = 0 if memo is None else int(memo) + 1
    return int((code['bias'] + code['raw_coeff']*int(raw) + code['memo_coeff']*memv + code['due_coeff']*duev) % code['modulus'])

def objective(costs, baselines, weights, policy):
    max_regret=max(c-b for c,b in zip(costs,baselines))
    weighted=sum(w*c for w,c in zip(weights,costs))
    return (max_regret, weighted, policy)

def pareto_prune(cands):
    # exact duplicate cost vectors: keep lexicographically smallest policy
    best={}
    for costs,pol in cands:
        old=best.get(costs)
        if old is None or pol<old: best[costs]=pol
    items=[(c,p) for c,p in best.items()]
    out=[]
    for i,(c,p) in enumerate(items):
        dominated=False
        for j,(d,_) in enumerate(items):
            if i==j: continue
            if all(x<=y for x,y in zip(d,c)) and any(x<y for x,y in zip(d,c)):
                dominated=True; break
        if not dominated: out.append((c,p))
    out.sort(key=lambda z:(z[0],z[1]))
    return tuple(out)

class Solver:
    def __init__(self, inst, mode='exact'):
        self.I=inst; self.mode=mode
        self.W=len(inst['scenarios']); self.T=inst['horizon']
        self.weights=tuple(s['weight'] for s in inst['scenarios'])
        self.base=tuple(s['reference_cost'] for s in inst['scenarios'])
        self.plan_ids=inst['plans']; self.pi={p:i for i,p in enumerate(self.plan_ids)}
        self.res_allow={r['id']:set(r['allowed_plans']) for r in inst['reservations']}
        self.mem={m['id']:m for m in inst['memory_codes']}
        self.audit={a['id']:a for a in inst['audits']}
        self.actions=inst['actions']
        self.stats={'states':0,'profiles':0,'max_pareto':0,'merge_states':0}

    def initial_frontier(self):
        d={}
        B=self.I['initial_audit_budget']
        for w in range(self.W):
            tag=(f"x{self.I['raw'][0][w]}",) if self.mode=='perfect_recall' else None
            rec=(self.I['raw'][0][w],None,None,None,'OPEN',B) + ((tag,) if tag is not None else ())
            d[rec]=d.get(rec,0)|(1<<w)
        return tuple(sorted(((r,m) for r,m in d.items()), key=lambda x:_rec_key(x[0])))

    def feasible(self,t,rec):
        reservation=rec[4]; budget=rec[5]
        allowed=self.res_allow[reservation]
        out=[]
        for a in self.actions[t]:
            if self.mode!='ignore_reservation' and a['plan'] not in allowed: continue
            if a['audit'] is not None and budget<=0: continue
            # no launch so late it cannot reveal; generator normally already avoids this
            if a['audit'] is not None and t+2>=self.T: continue
            out.append(a)
        return out

    def transition(self,t,frontier, profile):
        imm=[0]*self.W
        nxt={}
        entries=[]
        merge_origins={}
        for (rec,mask),a in zip(frontier,profile):
            ids=_mask_ids(mask,self.W)
            entries.append((t, public_rec_key(rec), ids, a['id']))
            plan=a['plan']; pidx=self.pi[plan]
            for w in ids:
                imm[w]=int(self.I['plan_cost'][t][w][pidx])+int(a['fixed_cost'])
            if t==self.T-1: continue
            newmemo=memory_token(self.mem[a['memory']],rec)
            newbudget=rec[5]-(1 if a['audit'] is not None else 0)
            launched=(a['audit'],plan) if a['audit'] is not None else None
            curpending=rec[3]
            for w in ids:
                ndue=None
                if curpending is not None:
                    qid,sampled_plan=curpending
                    q=self.audit[qid]
                    used_plan = 'P0' if self.mode=='wrong_audit_snapshot' else sampled_plan
                    ndue=(qid, int(q['results'][self.pi[used_plan]][w]))
                nraw=int(self.I['raw'][t+1][w])
                if self.mode=='perfect_recall':
                    oldtag=rec[6]
                    tag=oldtag+(f"{public_rec_key(rec)}@{a['id']}",)
                    nrec=(nraw,newmemo,ndue,launched,a['next_reservation'],newbudget,tag)
                else:
                    nrec=(nraw,newmemo,ndue,launched,a['next_reservation'],newbudget)
                if nrec in nxt:
                    merge_origins.setdefault(nrec,0)
                    merge_origins[nrec]+=1
                nxt[nrec]=nxt.get(nrec,0)|(1<<w)
        nf=tuple(sorted(nxt.items(), key=lambda x:_rec_key(x[0])))
        if any(v for v in merge_origins.values()): self.stats['merge_states']+=1
        return tuple(imm), tuple(entries), nf

    def solve(self):
        @lru_cache(maxsize=None)
        def go(t, frontier):
            self.stats['states']+=1
            feas=[self.feasible(t,r) for r,_ in frontier]
            if any(not x for x in feas): return tuple()
            allc=[]
            for prof in itertools.product(*feas):
                self.stats['profiles']+=1
                if self.mode!='ignore_playbook' and len({a['id'] for a in prof}) > self.I['playbook_limit'][t]:
                    continue
                imm,entries,nf=self.transition(t,frontier,prof)
                if t==self.T-1:
                    allc.append((imm,entries))
                else:
                    children=go(t+1,nf)
                    for cc,cp in children:
                        costs=tuple(a+b for a,b in zip(imm,cc))
                        allc.append((costs,entries+cp))
            if self.mode=='local_best':
                if not allc: return tuple()
                z=min(allc,key=lambda cp: objective(cp[0],self.base,self.weights,cp[1]))
                out=(z,)
            else:
                out=pareto_prune(allc)
            self.stats['max_pareto']=max(self.stats['max_pareto'],len(out))
            return out
        f=self.initial_frontier()
        cands=go(0,f)
        if not cands: raise RuntimeError('no feasible policy')
        best=min(cands,key=lambda cp: objective(cp[0],self.base,self.weights,cp[1]))
        costs,policy=best
        obj=objective(costs,self.base,self.weights,policy)
        policy_json=[{'stage':e[0],'record':e[1],'scenarios':[self.I['scenarios'][i]['id'] for i in e[2]],'action':e[3]} for e in policy]
        raw=json.dumps(policy_json,sort_keys=True,separators=(',',':'))
        return {
            'format_version':1,
            'objective':{'max_regret':obj[0],'weighted_cost':obj[1]},
            'scenario_costs':list(costs),
            'policy':policy_json,
            'policy_sha256':hashlib.sha256(raw.encode()).hexdigest(),
        }, self.stats

def solve(inst,mode='exact'):
    return Solver(inst,mode).solve()
