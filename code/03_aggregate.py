"""Step 3: aggregate data/measure/*.jsonl into per-country results (aggregate only, no domain lists).
Home country of a suffix = its ccTLD (uk -> GB). For each service (dns, mail, web) a domain is
  domestic : every resolved IP is announced by an AS registered in the home country
  foreign  : every resolved IP is announced by an AS registered elsewhere
  mixed    : both
Domains with no resolvable IP/ASN for a service are excluded from that service's denominator.
AS registry country != physical server location (anycast, cloud regions): stated as a limitation.
Outputs: results/by_suffix.csv, results/by_country.csv, results/top_foreign_as.csv,
         results/top_tls_issuers.csv, results/host_countries.csv, results/summary.json"""
import csv, glob, json, os
from collections import Counter, defaultdict

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(BASE, 'results'); os.makedirs(RES, exist_ok=True)
SERV = ('dns', 'mail', 'web')

def home(suffix):
    cc = suffix.rsplit('.', 1)[-1].upper()
    return {'UK': 'GB', 'GOV': 'US'}.get(cc, cc)

def ips_of(rec, s):
    if s == 'dns': return [i for h in rec.get('ns') or [] for i in h['ips']]
    if s == 'mail': return [i for h in rec.get('mx') or [] for i in h['ips']]
    return rec.get('a') or []

def classify(ips, cc):
    ccs = {i.get('as_cc') for i in ips if i.get('as_cc')}
    if not ccs: return None
    if ccs == {cc}: return 'domestic'
    if cc not in ccs: return 'foreign'
    return 'mixed'

def main():
    cnt = defaultdict(lambda: Counter())          # key (suffix) -> counters
    foreign_as = Counter(); host_cc = Counter(); issuers = Counter()
    as_names = {}
    total = nx = 0; seen = set()
    for p in sorted(glob.glob(os.path.join(BASE, 'data', 'measure', '*.jsonl'))):
        for line in open(p, encoding='utf-8'):
            if not line.strip(): continue
            try: r = json.loads(line)
            except ValueError: continue          # a line cut short when a resumable run was stopped
            if r['domain'] in seen: continue     # resumed runs can repeat a domain; count it once
            seen.add(r['domain'])
            suf = r['suffix']; cc = home(suf); c = cnt[suf]
            total += 1; c['domains'] += 1
            if r.get('nx'): nx += 1; c['nx'] += 1; continue
            for s in SERV:
                ips = ips_of(r, s); k = classify(ips, cc)
                if k is None: continue
                c[s + '_n'] += 1; c[s + '_' + k] += 1
                for asn in {(i['asn'], i['as_cc']) for i in ips if i.get('as_cc')}:
                    as_names[asn[0]] = next((i.get('as_name', '') for i in ips if i.get('asn') == asn[0]), '')
                    if asn[1] != cc:
                        foreign_as[(s, asn[0])] += 1; host_cc[(cc, s, asn[1])] += 1
            t = r.get('tls')
            if t:
                c['tls_n'] += 1; issuers[t.get('issuer_o') or t.get('issuer_cn') or '(none)'] += 1
    # by suffix and by country
    cols = ['domains', 'nx'] + [f'{s}_{k}' for s in SERV for k in ('n', 'domestic', 'mixed', 'foreign')] + ['tls_n']
    with open(os.path.join(RES, 'by_suffix.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['suffix', 'country'] + cols)
        for suf in sorted(cnt): w.writerow([suf, home(suf)] + [cnt[suf][k] for k in cols])
    bc = defaultdict(Counter)
    for suf, c in cnt.items(): bc[home(suf)].update(c)
    with open(os.path.join(RES, 'by_country.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['country'] + cols + [f'{s}_foreign_or_mixed_pct' for s in SERV])
        for cc in sorted(bc):
            c = bc[cc]
            pct = [round(100 * (c[f'{s}_foreign'] + c[f'{s}_mixed']) / c[f'{s}_n'], 1) if c[f'{s}_n'] else '' for s in SERV]
            w.writerow([cc] + [c[k] for k in cols] + pct)
    with open(os.path.join(RES, 'top_foreign_as.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['service', 'asn', 'as_name', 'foreign_gov_domains'])
        for (s, asn), n in foreign_as.most_common(300): w.writerow([s, asn, as_names.get(asn, ''), n])
    with open(os.path.join(RES, 'host_countries.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['gov_country', 'service', 'as_country', 'domains'])
        for (cc, s, hc), n in sorted(host_cc.items()): w.writerow([cc, s, hc, n])
    with open(os.path.join(RES, 'top_tls_issuers.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['issuer_org', 'domains'])
        for k, n in issuers.most_common(100): w.writerow([k, n])
    # global summary
    g = Counter()
    for c in cnt.values(): g.update(c)
    hc_glob = Counter()
    for (cc, s, h), n in host_cc.items(): hc_glob[(s, h)] += n
    summ = {'suffixes': len(cnt), 'countries': len(bc), 'domains': total, 'nxdomain': nx,
            'services': {s: {k: g[f'{s}_{k}'] for k in ('n', 'domestic', 'mixed', 'foreign')} for s in SERV},
            'top_host_countries': {s: [[h, n] for (ss, h), n in hc_glob.most_common() if ss == s][:10] for s in SERV},
            'tls_n': g['tls_n'], 'top_issuers': issuers.most_common(10)}
    json.dump(summ, open(os.path.join(RES, 'summary.json'), 'w'), indent=1)
    print(json.dumps(summ, indent=1))

if __name__ == '__main__':
    main()

