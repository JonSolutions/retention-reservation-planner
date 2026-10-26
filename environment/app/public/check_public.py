#!/usr/bin/env python3
import json,hashlib,pathlib,subprocess,tempfile
ROOT=pathlib.Path('/app')
case=ROOT/'public/case.json'; ck=json.loads((ROOT/'public/checkpoints.json').read_text())
with tempfile.TemporaryDirectory() as td:
    out=pathlib.Path(td)/'out.json'
    cp=subprocess.run([str(ROOT/'planner/bin/planner'),str(case),str(out)],text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=20)
    if cp.returncode: raise SystemExit(cp.stderr or f'planner exited {cp.returncode}')
    got=json.loads(out.read_text())
assert got.get('format_version')==1
assert got.get('objective')==ck['objective']
assert got.get('scenario_costs')==ck['scenario_costs']
pol=got.get('policy')
assert isinstance(pol,list)
raw=json.dumps(pol,sort_keys=True,separators=(',',':'))
dig=hashlib.sha256(raw.encode()).hexdigest()
assert dig==got.get('policy_sha256')==ck['policy_sha256']
print('public check passed')
