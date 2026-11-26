"""Step 4: passive security-hygiene indicators for each government domain.
Only public DNS records and one ordinary TLS handshake (what any browser does):
- DNSSEC: DS record published at the parent zone
- Mail: SPF (v=spf1 + its 'all' qualifier), DMARC (_dmarc policy p=), MTA-STS (_mta-sts), TLS-RPT (_smtp._tls)
- CAA records (which CAs may issue)
- HTTPS: whether the certificate on the web host validates against the Mozilla root store (certifi),
  with no AIA fetching, so a server that omits its intermediate counts as 'untrusted' (a limitation)
No port scanning, no vulnerability probing, no login attempts.
Output: data/hygiene/<suffix>.jsonl (kept local; only country/region aggregates are published)."""
import csv, json, os, socket, ssl, time
from concurrent.futures import ThreadPoolExecutor
import dns.resolver, dns.flags, certifi

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, 'data', 'hygiene'); os.makedirs(OUT, exist_ok=True)
R = dns.resolver.Resolver(configure=False); R.nameservers = ['1.1.1.1', '8.8.8.8']; R.lifetime = 8; R.timeout = 4
R.use_edns(0, dns.flags.DO, 1232)

def txt(name):
    try:
        return [b''.join(r.strings).decode('utf-8', 'replace') for r in R.resolve(name, 'TXT')]
    except Exception as e:
        return None if type(e).__name__ == 'NXDOMAIN' else []

def has(name, rtype):
    try:
        return len(R.resolve(name, rtype)) > 0
    except Exception:
        return False

def ad_flag(name):
    try:
        a = R.resolve(name, 'SOA', raise_on_no_answer=False)
        return bool(a.response.flags & dns.flags.AD)
    except Exception:
        return False

def https_valid(host):
    ctx = ssl.create_default_context(cafile=certifi.where())
    try:
        with socket.create_connection((host, 443), timeout=6) as s:
            with ctx.wrap_socket(s, server_hostname=host):
                return 'valid'
    except ssl.SSLCertVerificationError as e:
        m = (e.verify_message or '').lower()
        if 'expired' in m: return 'expired'
        if 'hostname' in m or 'match' in m: return 'name_mismatch'
        if 'self' in m: return 'self_signed'
        return 'untrusted'
    except (socket.timeout, ConnectionError, OSError, ssl.SSLError):
        return 'no_https'

def hyg(row):
    d = row['domain']
    rec = {'suffix': row['suffix'], 'domain': d, 't': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}
    try:
        R.resolve(d, 'NS')
    except dns.resolver.NXDOMAIN:
        rec['nx'] = True; return rec
    except Exception:
        pass
    rec['ds'] = has(d, 'DS')
    spf = [t for t in (txt(d) or []) if t.lower().startswith('v=spf1')]
    rec['spf'] = None if not spf else ('multiple' if len(spf) > 1 else
                 next((q for q in ('-all', '~all', '?all', '+all') if q in spf[0].lower()), 'no_all'))
    dm = [t for t in (txt('_dmarc.' + d) or []) if t.lower().startswith('v=dmarc1')]
    pol = None
    if dm:
        for part in dm[0].replace(' ', '').lower().split(';'):
            if part.startswith('p='): pol = part[2:]
        pol = pol or 'invalid'
    rec['dmarc'] = pol
    rec['mta_sts'] = any(t.lower().startswith('v=stsv1') for t in (txt('_mta-sts.' + d) or []))
    rec['tls_rpt'] = any(t.lower().startswith('v=tlsrptv1') for t in (txt('_smtp._tls.' + d) or []))
    rec['caa'] = has(d, 'CAA')
    web = d if has(d, 'A') else ('www.' + d if has('www.' + d, 'A') else None)
    rec['https'] = https_valid(web) if web else 'no_web'
    return rec

def main():
    rows = list(csv.DictReader(open(os.path.join(BASE, 'data', 'domains.csv'))))
    by = {}
    for r in rows: by.setdefault(r['suffix'], []).append(r)
    for suf, lst in by.items():
        path = os.path.join(OUT, suf + '.jsonl')
        done = set()
        if os.path.exists(path):
            for line in open(path, encoding='utf-8'):
                try: done.add(json.loads(line)['domain'])
                except Exception: pass
        todo = [r for r in lst if r['domain'] not in done]
        if not todo: continue
        with ThreadPoolExecutor(48) as ex, open(path, 'a', encoding='utf-8') as f:
            for rec in ex.map(hyg, todo):
                f.write(json.dumps(rec) + '\n'); f.flush()
        print(suf, len(lst), flush=True)

if __name__ == '__main__':
    main()

