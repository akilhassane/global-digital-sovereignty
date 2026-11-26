# Global Digital Sovereignty: where government domains are hosted

Data and code for the preprint **"Whose Computers Run Your Government? A Global Census of Where Government Domains Are Hosted"** by Akil Hassane (independent researcher, Maputo, Mozambique), doi:[10.5281/zenodo.24550610](https://doi.org/10.5281/zenodo.24550610).

For every government domain we could find, the census records which networks answer its DNS, receive its mail and serve its website, and in which country each network is registered. A domain is *domestic*, *foreign* or *mixed* for each service.

Also on Hugging Face: [datasets/akilhassane/government-domain-hosting](https://huggingface.co/datasets/akilhassane/government-domain-hosting).

## What is here

| Path | Contents |
|---|---|
| `domains/<suffix>.txt` | The government domains measured, one per line, per suffix (`gov.txt` is the US .gov register) |
| `data/measure/<suffix>.jsonl` | One record per domain: NS, MX and A records, each IP's origin AS, AS name and AS registry country, TLS certificate issuer, timestamp |
| `results/` | Aggregates used in the paper (per country, per suffix, foreign ASes, host countries, certificate issuers, hygiene by country, region and continent, domestic vs foreign hygiene) |
| `figures/` | Maps and charts in the paper (PNG and PDF) |
| `code/` | The pipeline, steps 01 to 07 |

Security-hygiene results are published **only as aggregates** (country, UN sub-region, continent, and hosting class), and any group with fewer than 10 domains is merged into one suppressed row. Per-domain hygiene records are not published, so this repository is not a list of weakly protected government domains. The script that produces them (`code/04_hygiene.py`) is included, so the aggregates can be reproduced.

## Sources

- Government suffixes: every ICANN-section second-level suffix in the [Public Suffix List](https://publicsuffix.org/) whose label marks government use (gov, gob, gouv, go, gv, govt, gub): 169 suffixes, 8 of which had no certificates in CT.
- Domains under those suffixes: [crt.sh](https://crt.sh/) Certificate Transparency search, unexpired certificates, collected 25 November 2026. crt.sh answers can differ between queries; `domains/` holds exactly the set that was measured.
- United States: the official .gov register, [cisagov/dotgov-data](https://github.com/cisagov/dotgov-data) `current-full.csv` (snapshot of 25 November 2026). Only domain names are used; contact columns are not stored here.
- DNS: public resolvers 1.1.1.1 and 8.8.8.8 (dnspython).
- IP to AS and AS registry country: [Team Cymru IP-to-ASN mapping](https://www.team-cymru.com/ip-asn-mapping) (DNS interface).
- Certificate validation for hygiene: Mozilla root store via `certifi`.
- Map boundaries: [Natural Earth](https://www.naturalearthdata.com/) 1:50m Admin 0 countries (public domain).

## Method in short

1. `01_ct_enumerate.py`: domains under each suffix from CT. `01b_us_dotgov.py`: US .gov domains from CISA.
2. `02_measure.py`: NS, MX, A, IP to AS, TLS issuer (one handshake per host).
3. `03_aggregate.py`: domestic / mixed / foreign per service, aggregated per suffix and country.
4. `04_hygiene.py`: DS (DNSSEC), SPF and its `all` qualifier, DMARC policy, MTA-STS, TLS-RPT, CAA, HTTPS certificate validity.
5. `05_hygiene_aggregate.py`: hygiene aggregates with small-group suppression.
6. `06_figures.py`: maps and charts.
7. `07_analysis.py`: states vs territories, US-network dependence, cloud-provider shares, rankings, concentration.

Home country of a suffix is its ccTLD (`uk` is GB, `gov` is US). For each service a domain is domestic if every observed IP is announced by an AS registered in the home country, foreign if none is, and mixed otherwise.

**Passive only.** The pipeline sends standard DNS queries and at most one ordinary TLS handshake per host, as a browser would. No port scanning, no vulnerability probing, no login attempts.

## Reproduce

```
pip install dnspython requests cryptography certifi country_converter geopandas matplotlib
python code/01_ct_enumerate.py
python code/01b_us_dotgov.py
python code/02_measure.py
python code/03_aggregate.py
python code/04_hygiene.py
python code/05_hygiene_aggregate.py
python code/06_figures.py      # needs data/ne/ne_50m_admin_0_countries.zip from Natural Earth
python code/07_analysis.py
```

A new run measures the Internet as it is on that day, so numbers will differ somewhat from the snapshot here.

## Limitations

AS registry country is the jurisdiction of the network operator, not the physical location of a server (anycast and cloud regions). One vantage point, IPv4 only, one snapshot. Countries without a PSL government suffix (for example Germany, Switzerland, the Netherlands, Sweden) are not covered. See Section 6 of the paper.

## Licence

Data (`domains/`, `data/`, `results/`, `figures/`): [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Code (`code/`): MIT, see `LICENSE`.

## Cite

Hassane, A. (2026). *Whose Computers Run Your Government? A Global Census of Where Government Domains Are Hosted*. Preprint. Zenodo. https://doi.org/10.5281/zenodo.24550610
