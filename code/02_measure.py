"""Step 2: for each government domain from data/domains.csv, measure
- DNS: NS, MX, A records (public resolver 1.1.1.1 and 8.8.8.8)
- IP -> origin ASN and the ASN's registry country (Team Cymru IP-to-ASN DNS service)
- TLS: issuer organisation of the certificate served on port 443 (SNI = domain, then www.domain)
Output: data/measure/<suffix>.jsonl (one record per domain), resumable.
Nothing is sent beyond standard DNS queries and one TLS handshake per name."""
import csv, json, os, socket, ssl, sys, time
from concurrent.futures import ThreadPoolExecutor
import dns.resolver, dns.reversename

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, 'data', 'measure'); os.makedirs(OUT, exist_ok=True)
R = dns.resolver.Resolver(configure=False); R.nameservers = ['1.1.1.1', '8.8.8.8']; R.lifetime = 8; R.timeout = 4
_asn_cache = {}

def q(name, rtype):
    try:
        return [r.to_text().rstrip('.') for r in R.resolve(name, rtype)]
    except Exception as e:
        return None if type(e).__name__ in ('NXDOMAIN',) else []

def ip_asn(ip):
    if ip in _asn_cache: return _asn_cache[ip]
    res = None
    try:
        rev = '.'.join(reversed(ip.split('.'))) + '.origin.asn.cymru.com'
        txt = R.resolve(rev, 'TXT')[0].to_text().strip('"')
        asn, prefix, cc, reg, _ = [x.strip() for x in txt.split('|')]
        asn = asn.split()[0]
        name = R.resolve('AS' + asn + '.asn.cymru.com', 'TXT')[0].to_text().strip('"').split('|')
        res = {'asn': int(asn), 'prefix': prefix, 'ip_cc': cc, 'rir': reg,
               'as_cc': name[1].strip(), 'as_name': name[4].strip() if len(name) > 4 else ''}
    except Exception:
        res = None
    _asn_cache[ip] = res
    return res

def tls_issuer(host):
    ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
    try:
        with socket.create_connection((host, 443), timeout=6) as s:
            with ctx.wrap_socket(s, server_hostname=host) as t:
                der = t.getpeercert(binary_form=True)
        from cryptography import x509
        c = x509.load_der_x509_certificate(der)
        org = [a.value for a in c.issuer if a.oid._name == 'organizationName']
        cn = [a.value for a in c.issuer if a.oid._name == 'commonName']
        return {'issuer_o': org[0] if org else '', 'issuer_cn': cn[0] if cn else ''}
    except Exception:
        return None

def a_ips(name):
    r = q(name, 'A'); return r or []

def measure(row):
    d = row['domain']
    rec = {'suffix': row['suffix'], 'domain': d, 't': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}
    ns = q(d, 'NS')
    if ns is None:
        rec['nx'] = True; return rec
    rec['ns'] = [{'host': h, 'ips': [dict(ip=i, **(ip_asn(i) or {})) for i in a_ips(h)[:2]]} for h in (ns or [])[:4]]
    mx = q(d, 'MX') or []
    mxh = sorted(mx, key=lambda x: int(x.split()[0]) if x.split()[0].isdigit() else 99)[:2]
    rec['mx'] = [{'host': m.split()[-1], 'ips': [dict(ip=i, **(ip_asn(i) or {})) for i in a_ips(m.split()[-1])[:2]]} for m in mxh]
    web = d; ips = a_ips(d)
    if not ips:
        web = 'www.' + d; ips = a_ips(web)
    rec['web_host'] = web
    rec['a'] = [dict(ip=i, **(ip_asn(i) or {})) for i in ips[:2]]
    rec['tls'] = tls_issuer(web) if ips else None
    return rec

def main():
    rows = list(csv.DictReader(open(os.path.join(BASE, 'data', 'domains.csv'))))
    by = {}
    for r in rows: by.setdefault(r['suffix'], []).append(r)
    for suf, lst in by.items():
        path = os.path.join(OUT, suf + '.jsonl')
        done = set()
        if os.path.exists(path):
            done = set()
            for l in open(path, encoding='utf-8'):
                try: done.add(json.loads(l)['domain'])
                except ValueError: pass   # a line cut short when a run was stopped
        todo = [r for r in lst if r['domain'] not in done]
        if not todo: continue
        with ThreadPoolExecutor(128) as ex, open(path, 'a', encoding='utf-8') as f:
            for rec in ex.map(measure, todo):
                f.write(json.dumps(rec) + '\n'); f.flush()
        print(suf, len(lst), flush=True)
    print('DONE', flush=True)

if __name__ == '__main__':
    main()
