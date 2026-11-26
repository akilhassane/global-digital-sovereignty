"""Step 1b: add US .gov domains. The .gov zone has no PSL government suffix under a ccTLD,
so its domains come from CISA's official register (cisagov/dotgov-data, current-full.csv,
public domain). Only the domain names are used; contact columns are ignored and not stored.
Appends rows (suffix='gov', ct_status='cisa') to data/domains.csv that are not already there.
Home country for suffix 'gov' is US (see home() in 03/05/07)."""
import csv, io, os, urllib.request

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = 'https://raw.githubusercontent.com/cisagov/dotgov-data/main/current-full.csv'

def main():
    raw = urllib.request.urlopen(URL, timeout=60).read().decode('utf-8')
    names = sorted({r['Domain name'].strip().lower() for r in csv.DictReader(io.StringIO(raw)) if r.get('Domain name')})
    path = os.path.join(BASE, 'data', 'domains.csv')
    have = {r['domain'] for r in csv.DictReader(open(path, encoding='utf-8'))}
    new = [n for n in names if n not in have]
    with open(path, 'a', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        for n in new: w.writerow(['gov', n, 'cisa'])
    print('cisa domains', len(names), 'added', len(new))

if __name__ == '__main__':
    main()
