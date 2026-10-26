#!/usr/bin/env python3
import json,sys
if len(sys.argv)!=3:
    raise SystemExit('usage: planner INPUT_JSON OUTPUT_JSON')
with open(sys.argv[2],'w') as f:
    json.dump({'error':'retention-limited planner not implemented'},f)
    f.write('\n')
