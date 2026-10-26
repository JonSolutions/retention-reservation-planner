#!/usr/bin/env python3
import ctypes, os, resource, sys
if len(sys.argv)!=4:
    raise SystemExit(2)
exe, inp, out = sys.argv[1:]

os.environ.clear()
os.environ.update({'PATH':'/usr/local/bin:/usr/bin:/bin','HOME':'/tmp/candidate','TMPDIR':'/tmp/candidate','PYTHONDONTWRITEBYTECODE':'1'})
os.chdir('/app')
os.setgroups([])
os.setgid(65532)
os.setuid(65532)

# Apply hard ceilings after dropping privileges. Lowering these limits does not
# require privilege and avoids inheriting verifier-wide process accounting.
resource.setrlimit(resource.RLIMIT_CPU,(14,14))
resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,2*1024**3))
resource.setrlimit(resource.RLIMIT_NPROC,(8,8))
resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
resource.setrlimit(resource.RLIMIT_FSIZE,(8*1024**2,8*1024**2))
try:
    libc=ctypes.CDLL(None)
    libc.prctl(38,1,0,0,0)  # PR_SET_NO_NEW_PRIVS
except Exception:
    pass
os.execv(exe,[exe,inp,out])
