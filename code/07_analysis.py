"""Step 7: derived aggregates for the paper, from data/measure/*.jsonl (no per-domain output).
- sovereign states vs dependent territories
- dependence on US-registered networks (excluding US government domains)
- hyperscaler (AWS, Microsoft, Google) and Cloudflare shares, globally and for GB, PH, US
- countries ranked by foreign-or-mixed share (n >= 50 per service)
- concentration: share of foreign classifications covered by the top 5 foreign ASes
Output: results/analysis.json"""
import csv, glob, json, os
from collections import Counter, defaultdict

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(BASE, 'results')
SERV = ('dns', 'mail', 'web')
TERRITORIES = {'AC', 'BM', 'CX', 'GI', 'HK', 'IO', 'MO', 'MS', 'PN', 'PR', 'SH', 'SX'}
HYPER = {'AWS': {16509, 14618}, 'Microsoft': {8075, 8068, 8069}, 'Google': {15169, 396982, 19527}}
CLOUDFLARE = {13335}

def home(suffix):
    cc = suffix.rsplit('.', 1)[-1].upper()
    return {'UK': 'GB', 'GOV': 'US'}.get(cc, cc)

def ips_of(r, s):
    if s == 'dns': return [i for h in r.get('ns') or [] for i in h['ips']]
    if s == 'mail': return [i for h in r.get('mx') or [] for i in h['ips']]
    return r.get('a') or []

def classify(ips, cc):
    ccs = {i.get('as_cc') for i in ips if i.get('as_cc')}
    if not ccs: return None
    if ccs == {cc}: return 'domestic'
    return 'foreign' if cc not in ccs else 'mixed'

def pct(a, b): return round(100 * a / b, 1) if b else None

def main():
    grp = defaultdict(Counter)            # ('state'|'territory', service) -> class counts
    usdep = Counter(); usdep_n = Counter()
    prov = defaultdict(Counter); prov_n = Counter()          # (scope, service) -> provider counts
    cc_c = defaultdict(Counter)
    fas = defaultdict(Counter); fas_total = Counter()
    seen = set()
    for p in sorted(glob.glob(os.path.join(BASE, 'data', 'measure', '*.jsonl'))):
        for line in open(p, encoding='utf-8'):
            if not line.strip(): continue
            try: r = json.loads(line)
            except ValueError: continue
            if r['domain'] in seen or r.get('nx'): continue
            seen.add(r['domain'])
            cc = home(r['suffix']); kind = 'territory' if cc in TERRITORIES else 'state'
            for s in SERV:
                ips = ips_of(r, s); k = classify(ips, cc)
                if k is None: continue
                grp[(kind, s)][k] += 1; grp[(kind, s)]['n'] += 1
                cc_c[cc][s + '_n'] += 1; cc_c[cc][s + '_' + k] += 1
                asns = {i['asn'] for i in ips if i.get('asn')}
                for scope in ('global', cc):
                    prov_n[(scope, s)] += 1
                    for name, nums in HYPER.items():
                        if asns & nums: prov[(scope, s)][name] += 1
                    if asns & set().union(*HYPER.values()): prov[(scope, s)]['any_hyperscaler'] += 1
                    if asns & CLOUDFLARE: prov[(scope, s)]['Cloudflare'] += 1
                if cc != 'US':
                    usdep_n[s] += 1
                    if any(i.get('as_cc') == 'US' for i in ips): usdep[s] += 1
                for a in {(i['asn'], i.get('as_name', '')) for i in ips if i.get('as_cc') and i['as_cc'] != cc}:
                    fas[s][a] += 1
                if k != 'domestic': fas_total[s] += 1
    out = {'domains_resolving': len(seen)}
    out['states_vs_territories'] = {f'{kind}_{s}': dict(c, foreign_or_mixed_pct=pct(c['foreign'] + c['mixed'], c['n']))
                                    for (kind, s), c in sorted(grp.items())}
    out['non_us_domains_using_us_registered_as'] = {s: {'n': usdep_n[s], 'count': usdep[s], 'pct': pct(usdep[s], usdep_n[s])} for s in SERV}
    out['providers'] = {}
    for scope in ('global', 'GB', 'PH', 'US', 'FR', 'AU', 'NZ', 'IN', 'CN', 'BR', 'ZA', 'MZ'):
        out['providers'][scope] = {s: {'n': prov_n[(scope, s)], **{k: [v, pct(v, prov_n[(scope, s)])] for k, v in prov[(scope, s)].items()}} for s in SERV}
    out['top5_foreign_as_share'] = {}
    for s in SERV:
        top = fas[s].most_common(5)
        out['top5_foreign_as_share'][s] = {'foreign_or_mixed_domains': fas_total[s],
                                           'top5': [[a[0], a[1], n, pct(n, fas_total[s])] for a, n in top]}
    rank = {}
    for s in SERV:
        rows = [(cc, c[s + '_n'], pct(c[s + '_foreign'] + c[s + '_mixed'], c[s + '_n'])) for cc, c in cc_c.items() if c[s + '_n'] >= 50]
        rows.sort(key=lambda x: -x[2])
        rank[s] = {'countries_n_ge_50': len(rows), 'most_foreign': rows[:15], 'most_domestic': rows[-15:][::-1],
                   'over_50pct': sum(1 for r in rows if r[2] > 50)}
    out['ranking'] = rank
    json.dump(out, open(os.path.join(RES, 'analysis.json'), 'w'), indent=1)
    print(json.dumps(out, indent=1))

if __name__ == '__main__':
    main()
