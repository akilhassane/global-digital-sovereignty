"""Step 5: aggregate data/hygiene/*.jsonl into per-country and per-region results ONLY.
No per-domain hygiene row is ever written. Countries with fewer than MIN_N measured domains are
suppressed in the per-country file (their domains still count in their region and in the global totals),
so that no single domain's configuration can be read off a published row.
Regions: UN M49 sub-regions and continents via country_converter.
Also compares hygiene between domains whose web (or mail) service is hosted domestically vs abroad,
using the same domestic/foreign rule as 03_aggregate.py.
Outputs: results/hygiene_by_country.csv, results/hygiene_by_region.csv,
         results/hygiene_by_continent.csv, results/hygiene_domestic_vs_foreign.csv, results/hygiene_summary.json"""
import csv, glob, json, os, sys
from collections import Counter, defaultdict
import country_converter as coco

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, 'code'))
RES = os.path.join(BASE, 'results')
MIN_N = 10

def home(suffix):
    cc = suffix.rsplit('.', 1)[-1].upper()
    return {'UK': 'GB', 'GOV': 'US'}.get(cc, cc)

def classify(ips, cc):
    ccs = {i.get('as_cc') for i in ips if i.get('as_cc')}
    if not ccs: return None
    if ccs == {cc}: return 'domestic'
    if cc not in ccs: return 'foreign'
    return 'mixed'

def hosting():
    out = {}
    for p in glob.glob(os.path.join(BASE, 'data', 'measure', '*.jsonl')):
        for line in open(p, encoding='utf-8'):
            if not line.strip(): continue
            r = json.loads(line); cc = home(r['suffix'])
            web = classify(r.get('a') or [], cc)
            mail = classify([i for h in r.get('mx') or [] for i in h['ips']], cc)
            out[r['domain']] = (web, mail)
    return out

def tally(c, r):
    c['n'] += 1
    c['ds'] += bool(r.get('ds'))
    spf = r.get('spf')
    c['spf_present'] += spf is not None
    c['spf_hardfail'] += spf == '-all'
    c['spf_softfail'] += spf == '~all'
    c['spf_neutral_or_pass'] += spf in ('?all', '+all')
    c['spf_multiple_or_no_all'] += spf in ('multiple', 'no_all')
    d = r.get('dmarc')
    c['dmarc_present'] += d is not None
    c['dmarc_reject'] += d == 'reject'
    c['dmarc_quarantine'] += d == 'quarantine'
    c['dmarc_none'] += d == 'none'
    c['dmarc_invalid'] += d not in (None, 'reject', 'quarantine', 'none')
    c['mta_sts'] += bool(r.get('mta_sts'))
    c['tls_rpt'] += bool(r.get('tls_rpt'))
    c['caa'] += bool(r.get('caa'))
    h = r.get('https')
    if h != 'no_web': c['web_n'] += 1
    c['https_valid'] += h == 'valid'
    c['https_invalid_cert'] += h in ('untrusted', 'expired', 'name_mismatch', 'self_signed')
    c['https_expired'] += h == 'expired'
    c['https_name_mismatch'] += h == 'name_mismatch'
    c['https_none'] += h == 'no_https'

COUNTS = ['n', 'ds', 'spf_present', 'spf_hardfail', 'spf_softfail', 'spf_neutral_or_pass', 'spf_multiple_or_no_all',
          'dmarc_present', 'dmarc_reject', 'dmarc_quarantine', 'dmarc_none', 'dmarc_invalid',
          'mta_sts', 'tls_rpt', 'caa', 'web_n', 'https_valid', 'https_invalid_cert', 'https_expired',
          'https_name_mismatch', 'https_none']
PCTS = [('ds_pct', 'ds', 'n'), ('spf_pct', 'spf_present', 'n'), ('spf_hardfail_pct', 'spf_hardfail', 'n'),
        ('dmarc_pct', 'dmarc_present', 'n'), ('dmarc_enforcing_pct', None, 'n'),
        ('mta_sts_pct', 'mta_sts', 'n'), ('tls_rpt_pct', 'tls_rpt', 'n'), ('caa_pct', 'caa', 'n'),
        ('https_valid_pct_of_web', 'https_valid', 'web_n'), ('https_invalid_cert_pct_of_web', 'https_invalid_cert', 'web_n'),
        ('https_none_pct_of_web', 'https_none', 'web_n')]

def row(c):
    out = [c[k] for k in COUNTS]
    for name, num, den in PCTS:
        v = (c['dmarc_reject'] + c['dmarc_quarantine']) if num is None else c[num]
        out.append(round(100 * v / c[den], 1) if c[den] else '')
    return out

HEAD = COUNTS + [p[0] for p in PCTS]

def write(path, key, groups, suppress=False):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow([key] + HEAD)
        hidden = Counter()
        for k in sorted(groups):
            if suppress and groups[k]['n'] < MIN_N:
                hidden.update(groups[k]); hidden['_countries'] += 1; continue
            w.writerow([k] + row(groups[k]))
        if suppress and hidden['n']:
            w.writerow([f'SUPPRESSED_{hidden["_countries"]}_countries_n<{MIN_N}'] + row(hidden))

def main():
    host = hosting()
    by_cc = defaultdict(Counter); glob_c = Counter(); hv = defaultdict(Counter)
    nx = 0
    for p in sorted(glob.glob(os.path.join(BASE, 'data', 'hygiene', '*.jsonl'))):
        seen = set()
        for line in open(p, encoding='utf-8'):
            if not line.strip(): continue
            r = json.loads(line)
            if r['domain'] in seen: continue
            seen.add(r['domain'])
            if r.get('nx'): nx += 1; continue
            cc = home(r['suffix'])
            tally(by_cc[cc], r); tally(glob_c, r)
            web, mail = host.get(r['domain'], (None, None))
            if web: tally(hv[('web', web)], r)
            if mail: tally(hv[('mail', mail)], r)
    ccs = sorted(by_cc)
    geo = ['SH' if c == 'AC' else c for c in ccs]   # Ascension Island is part of SH (Saint Helena, Ascension and Tristan da Cunha)
    sub = dict(zip(ccs, coco.convert(geo, to='UNregion', not_found='Unknown')))
    cont = dict(zip(ccs, coco.convert(geo, to='continent', not_found='Unknown')))
    by_reg = defaultdict(Counter); by_cont = defaultdict(Counter)
    for cc in ccs:
        by_reg[sub[cc]].update(by_cc[cc]); by_cont[cont[cc]].update(by_cc[cc])
    write(os.path.join(RES, 'hygiene_by_country.csv'), 'country', by_cc, suppress=True)
    write(os.path.join(RES, 'hygiene_by_region.csv'), 'un_subregion', by_reg, suppress=True)
    write(os.path.join(RES, 'hygiene_by_continent.csv'), 'continent', by_cont, suppress=True)
    with open(os.path.join(RES, 'hygiene_domestic_vs_foreign.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['service', 'hosting'] + HEAD)
        for s in ('web', 'mail'):
            for k in ('domestic', 'mixed', 'foreign'): w.writerow([s, k] + row(hv[(s, k)]))
    summ = dict(zip(HEAD, row(glob_c)))
    summ.update({'nxdomain_skipped': nx, 'countries': len(ccs), 'min_n_per_country_row': MIN_N,
                 'unknown_region_codes': sorted(c for c in ccs if sub[c] == 'Unknown')})
    json.dump(summ, open(os.path.join(RES, 'hygiene_summary.json'), 'w'), indent=1)
    print(json.dumps(summ, indent=1))

if __name__ == '__main__':
    main()

