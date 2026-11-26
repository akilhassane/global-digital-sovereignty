"""Step 1: enumerate registrable domains under each government suffix from
Certificate Transparency logs (crt.sh), unexpired certificates only.
Output: data/ct/<suffix>.json (raw name list) and data/domains.csv."""
import json, os, re, sys, time, csv, random
import requests

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, 'data', 'ct')
os.makedirs(OUT, exist_ok=True)
suffixes = [s.strip() for s in open(os.path.join(BASE, 'psl_gov_suffixes.txt')) if s.strip()]
S = requests.Session(); S.headers['User-Agent'] = 'research-measurement/1.0'

def fetch(suf):
    path = os.path.join(OUT, suf + '.json')
    if os.path.exists(path):
        return json.load(open(path))
    for attempt in range(4):
        try:
            r = S.get('https://crt.sh/', params={'q': '%.' + suf, 'output': 'json', 'exclude': 'expired'}, timeout=180)
            if r.status_code == 200:
                names = set()
                for row in r.json():
                    for n in row.get('name_value', '').lower().split('\n'):
                        names.add(n.strip().lstrip('*.'))
                res = {'suffix': suf, 'status': 'ok', 'fetched': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'names': sorted(names)}
                json.dump(res, open(path, 'w'))
                return res
        except Exception as e:
            err = str(e)
        time.sleep(10 * (attempt + 1))
    return {'suffix': suf, 'status': 'failed', 'names': []}

rows = []
for i, suf in enumerate(suffixes):
    res = fetch(suf)
    reg = set()
    pat = re.compile(r'^([a-z0-9-]+)\.' + re.escape(suf) + r'$')
    for n in res['names']:
        if n.endswith('.' + suf):
            lab = n[: -len(suf) - 1].split('.')[-1]
            if re.fullmatch(r'[a-z0-9-]+', lab):
                reg.add(lab + '.' + suf)
    print(i, suf, res['status'], len(res['names']), len(reg), flush=True)
    for d in sorted(reg):
        rows.append({'suffix': suf, 'domain': d, 'ct_status': res['status']})
    time.sleep(3)

with open(os.path.join(BASE, 'data', 'domains.csv'), 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=['suffix', 'domain', 'ct_status']); w.writeheader(); w.writerows(rows)
print('TOTAL', len(rows))
