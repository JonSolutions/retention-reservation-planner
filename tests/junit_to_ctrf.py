#!/usr/bin/env python3
import json,sys,xml.etree.ElementTree as ET
src,dst=sys.argv[1:]
r=ET.parse(src).getroot(); tests=[]
for tc in r.iter('testcase'):
    status='passed'; message=''
    bad=tc.find('failure')
    if bad is None: bad=tc.find('error')
    if bad is not None: status='failed'; message=(bad.get('message') or bad.text or '')[:4000]
    tests.append({'name':tc.get('name','test'),'status':status,'duration':float(tc.get('time','0') or 0),'message':message})
obj={'results':{'tool':{'name':'pytest'},'summary':{'tests':len(tests),'passed':sum(t['status']=='passed' for t in tests),'failed':sum(t['status']=='failed' for t in tests)},'tests':tests}}
open(dst,'w').write(json.dumps(obj,separators=(',',':')))
