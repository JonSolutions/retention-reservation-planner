import hashlib,json,os,pathlib,shutil,signal,stat,subprocess,tempfile,time
import pytest

TESTS=pathlib.Path('/tests')
BIN=pathlib.Path('/app/planner/bin/planner')
CASES=['h_recombine','h_nonseparable','h_reservation','h_audit','h_playbook','h_combo']
CANDIDATE_UID=65532

def canonical_policy_digest(pol):
    raw=json.dumps(pol,sort_keys=True,separators=(',',':'))
    return hashlib.sha256(raw.encode()).hexdigest()

def candidate_processes():
    found=[]
    for ent in pathlib.Path('/proc').iterdir():
        if not ent.name.isdigit():
            continue
        try:
            status=(ent/'status').read_text()
        except (FileNotFoundError,PermissionError,ProcessLookupError):
            continue
        uid_line=next((ln for ln in status.splitlines() if ln.startswith('Uid:')),None)
        state_line=next((ln for ln in status.splitlines() if ln.startswith('State:')), '')
        if not uid_line:
            continue
        ids=[int(x) for x in uid_line.split()[1:5]]
        if ids and ids[0]==CANDIDATE_UID:
            found.append((int(ent.name),state_line))
    return found

def kill_lingering_candidate_processes():
    """Kill any running uid-65532 process that escaped the original process group."""
    for _ in range(6):
        running=[pid for pid,state in candidate_processes() if 'Z' not in state]
        if not running:
            return
        for pid in running:
            try: os.kill(pid,signal.SIGKILL)
            except (ProcessLookupError,PermissionError): pass
        time.sleep(0.05)

def run_sandboxed(inp,out):
    cmd=['python3',str(TESTS/'sandbox_exec.py'),str(BIN),str(inp),str(out)]
    # Do not give the candidate verifier-owned pipes that a detached descendant
    # could keep open after the main process exits.
    p=subprocess.Popen(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
    try:
        p.wait(timeout=20)
    except subprocess.TimeoutExpired:
        try: os.killpg(p.pid,signal.SIGKILL)
        except ProcessLookupError: pass
        kill_lingering_candidate_processes()
        try: p.wait(timeout=2)
        except subprocess.TimeoutExpired: pass
        raise AssertionError('candidate exceeded wall-time limit')
    finally:
        # A candidate may call setsid(2) before its parent exits. Because it is
        # permanently unprivileged, its uid cannot change; clean all survivors.
        kill_lingering_candidate_processes()
    assert p.returncode==0, f'candidate exit {p.returncode}'

def run_case(name):
    hidden=TESTS/'private'/f'{name}.json'
    expected=json.loads((TESTS/'private'/f'{name}.expected.json').read_text())
    with tempfile.TemporaryDirectory(prefix='rrp-',dir='/tmp/candidate') as td:
        td=pathlib.Path(td); os.chmod(td,0o777)
        inp=td/'input.json'; out=td/'output.json'
        shutil.copyfile(hidden,inp); os.chmod(inp,0o644)
        run_sandboxed(inp,out)
        assert out.exists(), 'candidate did not create output'
        st=out.stat(); assert stat.S_ISREG(st.st_mode) and st.st_size<=8*1024**2
        got=json.loads(out.read_text())
    assert got.get('format_version')==1
    assert got.get('objective')==expected['objective']
    assert got.get('scenario_costs')==expected['scenario_costs']
    assert got.get('policy')==expected['policy']
    assert got.get('policy_sha256')==canonical_policy_digest(got['policy'])
    assert got['policy_sha256']==expected['policy_sha256']

@pytest.mark.parametrize('name',CASES)
def test_hidden(name):
    run_case(name)
