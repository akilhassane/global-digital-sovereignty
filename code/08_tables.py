"""Step 8: Markdown tables for the paper, generated only from results/*.csv and *.json.
Output: results/tables.md"""
import csv, json, os

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(BASE, 'results')
SERV = (('DNS', 'dns'), ('Mail', 'mail'), ('Web', 'web'))

def read(n): return list(csv.DictReader(open(os.path.join(RES, n), encoding='utf-8')))
def pct(a, b): return f'{100 * a / b:.1f}' if b else '-'
def fmt(n): return f'{int(n):,}'

def main():
    sm = json.load(open(os.path.join(RES, 'summary.json')))
    an = json.load(open(os.path.join(RES, 'analysis.json')))
    hs = json.load(open(os.path.join(RES, 'hygiene_summary.json')))
    out = []
    # Table 1
    out.append('Table: Hosting of government domains by service, all countries. Percentages of domains with at least one resolvable address for that service. {#tbl:services}\n')
    out.append('| Service | Domains | Domestic | Mixed | Foreign | Foreign or mixed |\n|---|---:|---:|---:|---:|---:|')
    for lab, s in SERV:
        d = sm['services'][s]; n = d['n']
        out.append(f"| {lab} | {fmt(n)} | {pct(d['domestic'], n)}% | {pct(d['mixed'], n)}% | {pct(d['foreign'], n)}% | {pct(d['mixed'] + d['foreign'], n)}% |")
    # Table 2 states vs territories
    st = an['states_vs_territories']
    out.append('\nTable: Foreign-or-mixed share for sovereign states and dependent territories. {#tbl:territories}\n')
    out.append('| Group | DNS | Mail | Web |\n|---|---:|---:|---:|')
    for kind, lab in (('state', 'States (incl. Taiwan, Palestine)'), ('territory', 'Dependent territories')):
        cells = [f"{st[f'{kind}_{s}']['foreign_or_mixed_pct']}% (n={fmt(st[f'{kind}_{s}']['n'])})" for _, s in SERV]
        out.append(f'| {lab} | ' + ' | '.join(cells) + ' |')
    # Table 3 host countries
    out.append('\nTable: Registry countries of the foreign networks used by government domains (domains of other countries only). {#tbl:hosts}\n')
    out.append('| Rank | DNS | Mail | Web |\n|---:|---|---|---|')
    th = sm['top_host_countries']
    for i in range(8):
        out.append(f'| {i + 1} | ' + ' | '.join(f"{th[s][i][0]} ({fmt(th[s][i][1])})" for _, s in SERV) + ' |')
    # Table 4 top foreign ASes
    ta = read('top_foreign_as.csv')
    out.append('\nTable: Networks serving the most foreign-hosted government domains, by service. {#tbl:as}\n')
    out.append('| Service | AS | Operator (registry country) | Domains |\n|---|---:|---|---:|')
    for _, s in SERV:
        for r in [r for r in ta if r['service'] == s][:5]:
            name = r['as_name'].split(' - ', 1)[-1]
            out.append(f"| {s.upper() if s == 'dns' else s.capitalize()} | {r['asn']} | {name} | {fmt(r['foreign_gov_domains'])} |")
    # Table 5 providers
    pv = an['providers']
    out.append('\nTable: Share of government domains using Amazon, Microsoft, Google (any of the three) or Cloudflare, by service. {#tbl:providers}\n')
    out.append('| Scope | Service | Domains | Amazon | Microsoft | Google | Any of the three | Cloudflare |\n|---|---|---:|---:|---:|---:|---:|---:|')
    for scope in ('global', 'US', 'GB', 'PH'):
        for lab, s in SERV:
            p = pv[scope][s]
            g = lambda k: f"{p[k][1]}%" if k in p else '0.0%'
            out.append(f"| {scope if scope != 'global' else 'All'} | {lab} | {fmt(p['n'])} | {g('AWS')} | {g('Microsoft')} | {g('Google')} | {g('any_hyperscaler')} | {g('Cloudflare')} |")
    # Table 6 hygiene by continent
    hc = read('hygiene_by_continent.csv')
    out.append('\nTable: Passive security hygiene by continent (% of resolving domains; HTTPS columns are % of domains with a web host). {#tbl:hygiene}\n')
    out.append('| Continent | Domains | DNSSEC | SPF | SPF -all | DMARC | DMARC enforcing | MTA-STS | CAA | Valid HTTPS | Invalid cert | No HTTPS |\n|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
    rows = [r for r in hc if not r['continent'].startswith('SUPPRESSED')]
    rows.append({**{k: hs[k] for k in hs if k in hc[0]}, 'continent': '**All**'})
    for r in rows:
        out.append(f"| {r['continent']} | {fmt(r['n'])} | {r['ds_pct']} | {r['spf_pct']} | {r['spf_hardfail_pct']} | {r['dmarc_pct']} | {r['dmarc_enforcing_pct']} | {r['mta_sts_pct']} | {r['caa_pct']} | {r['https_valid_pct_of_web']} | {r['https_invalid_cert_pct_of_web']} | {r['https_none_pct_of_web']} |")
    # Table 7 domestic vs foreign
    dv = read('hygiene_domestic_vs_foreign.csv')
    out.append('\nTable: Hygiene by hosting class of the website and of the mail servers (% of domains in each class). {#tbl:dvf}\n')
    out.append('| Classified by | Hosting | Domains | DNSSEC | SPF -all | DMARC enforcing | MTA-STS | CAA | Valid HTTPS |\n|---|---|---:|---:|---:|---:|---:|---:|---:|')
    for r in dv:
        out.append(f"| {r['service']} | {r['hosting']} | {fmt(r['n'])} | {r['ds_pct']} | {r['spf_hardfail_pct']} | {r['dmarc_enforcing_pct']} | {r['mta_sts_pct']} | {r['caa_pct']} | {r['https_valid_pct_of_web']} |")
    import re
    txt = '\n'.join(out) + '\n'
    k = iter(range(1, 100))
    txt = re.sub(r'Table: (.*?) \{#tbl:\w+\}', lambda m: f'Table: Table {next(k)}. {m.group(1)}', txt)
    open(os.path.join(RES, 'tables.md'), 'w', encoding='utf-8').write(txt)
    print(txt)

if __name__ == '__main__':
    main()
