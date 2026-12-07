#!/bin/bash
UA="Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36"
B="https://bdap-opendata.rgs.mef.gov.it/SpodCkanApi/api/3"
curl -s -m 60 -A "$UA" "$B/action/status_show" | head -c 400; echo
for q in "patrimoniale%20enti%20locali" "stato%20patrimoniale%20passivo" "debito%20residuo" "mutui" "indebitamento" "indicatori%20comuni" "RND"; do
echo "===== q=$q"
curl -s -m 120 -A "$UA" "$B/action/package_search?q=$q&rows=60" -o r.json; head -c 200 r.json; echo
python3 - <<'P'
import json
try: d=json.load(open('r.json'))
except Exception as e: print('non json',e); raise SystemExit
r=d.get('result',{}); print('count',r.get('count'))
for p in r.get('results',[]):
    print('*',p.get('name'),'|',p.get('title'))
    for res in p.get('resources',[])[:3]: print('    ',res.get('format'),res.get('url'),res.get('id'))
P
done
