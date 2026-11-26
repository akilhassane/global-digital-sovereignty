"""Step 6: figures from results/*.csv only (aggregates). Map geometry: Natural Earth 1:50m
admin-0 countries (public domain), data/ne/ne_50m_admin_0_countries.zip.
Outputs: figures/*.png and *.pdf"""
import csv, json, os
import geopandas as gpd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(BASE, 'results'); FIG = os.path.join(BASE, 'figures'); os.makedirs(FIG, exist_ok=True)
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 9, 'axes.spines.top': False,
                     'axes.spines.right': False, 'axes.edgecolor': '#9c9c9c', 'axes.labelcolor': '#333333',
                     'xtick.color': '#555555', 'ytick.color': '#555555'})
SEQ = ['#cce3fd', '#84b9f3', '#338ced', '#1b64be', '#0e3d7e']   # one hue, light -> dark
BINS = [(0, 20), (20, 40), (40, 60), (60, 80), (80, 100.01)]
NODATA = '#e6e6e6'
BLUE, ORANGE, AQUA = '#257de0', '#f47230', '#00b894'

def save(fig, name):
    for ext in ('png', 'pdf'):
        fig.savefig(os.path.join(FIG, f'{name}.{ext}'), dpi=220, bbox_inches='tight')
    plt.close(fig)

def read(name):
    return list(csv.DictReader(open(os.path.join(RES, name), encoding='utf-8')))

def world():
    w = gpd.read_file('zip://' + os.path.join(BASE, 'data', 'ne', 'ne_50m_admin_0_countries.zip'))
    w['iso2'] = w['ISO_A2_EH'].where(w['ISO_A2_EH'] != '-99', w['ISO_A2'])
    return w[w['ADMIN'] != 'Antarctica'].to_crs('ESRI:54030')   # Robinson

def choropleth(values, title, name, note):
    w = world()
    fig, ax = plt.subplots(figsize=(9, 4.6))
    w.plot(ax=ax, color=NODATA, edgecolor='white', linewidth=0.3)
    for (lo, hi), col in zip(BINS, SEQ):
        sel = w[w['iso2'].map(lambda c: c in values and lo <= values[c] < hi)]
        if len(sel): sel.plot(ax=ax, color=col, edgecolor='white', linewidth=0.3)
    ax.set_axis_off()
    ax.set_title(title, loc='left', fontsize=11, color='#111111')
    handles = [Patch(facecolor=c, label=f'{lo:.0f}-{min(hi, 100):.0f}%') for (lo, hi), c in zip(BINS, SEQ)]
    handles.append(Patch(facecolor=NODATA, label='not covered / n<10'))
    ax.legend(handles=handles, loc='lower left', frameon=False, fontsize=8)
    fig.text(0.01, 0.01, note, fontsize=7, color='#555555')
    save(fig, name)

def main():
    bc = read('by_country.csv')
    for s, label in (('web', 'websites'), ('mail', 'mail servers'), ('dns', 'name servers')):
        vals = {r['country']: float(r[f'{s}_foreign_or_mixed_pct']) for r in bc
                if r[f'{s}_foreign_or_mixed_pct'] and int(r[f'{s}_n']) >= 10}
        choropleth(vals, f'Share of government domains whose {label} run on foreign-registered networks',
                   f'fig_map_{s}_foreign', 'Foreign or mixed hosting, by registry country of the announcing AS. Countries with fewer than 10 measured domains are grey.')
    hy = read('hygiene_by_country.csv')
    vals = {r['country']: float(r['dmarc_enforcing_pct']) for r in hy if not r['country'].startswith('SUPPRESSED')}
    choropleth(vals, 'Share of government domains with an enforcing DMARC policy (reject or quarantine)',
               'fig_map_dmarc', 'Countries with fewer than 10 resolving domains are grey.')
    vals = {r['country']: float(r['https_valid_pct_of_web']) for r in hy if not r['country'].startswith('SUPPRESSED')}
    choropleth(vals, 'Share of government websites serving a valid HTTPS certificate',
               'fig_map_https', 'Of domains with a web host. Countries with fewer than 10 resolving domains are grey.')

    # services: domestic / mixed / foreign
    sm = json.load(open(os.path.join(RES, 'summary.json')))
    fig, ax = plt.subplots(figsize=(7, 2.2))
    rows = [('Web', 'web'), ('Mail', 'mail'), ('DNS', 'dns')]
    for y, (lab, s) in enumerate(rows):
        d = sm['services'][s]; n = d['n']; left = 0
        for k, col in (('domestic', BLUE), ('mixed', AQUA), ('foreign', ORANGE)):
            v = 100 * d[k] / n
            ax.barh(y, v, left=left, color=col, edgecolor='white', linewidth=2, height=0.6)
            if v > 6: ax.text(left + v / 2, y, f'{v:.1f}%', ha='center', va='center', color='white', fontsize=8)
            left += v
        ax.text(101, y, f'n = {n:,}', va='center', fontsize=8, color='#555555')
    ax.set_yticks(range(3)); ax.set_yticklabels([r[0] for r in rows]); ax.set_xlim(0, 112)
    ax.set_xlabel('% of government domains'); ax.invert_yaxis()
    ax.legend(handles=[Patch(facecolor=BLUE, label='domestic'), Patch(facecolor=AQUA, label='mixed'),
                       Patch(facecolor=ORANGE, label='foreign')], ncol=3, frameon=False,
              loc='lower left', bbox_to_anchor=(0, 1.0), fontsize=8)
    save(fig, 'fig_services')

    # top foreign ASes
    ta = read('top_foreign_as.csv')
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.2))
    for ax, (lab, s) in zip(axes, (('DNS', 'dns'), ('Mail', 'mail'), ('Web', 'web'))):
        top = [r for r in ta if r['service'] == s][:8][::-1]
        names = [r['as_name'].split(' - ')[-1].replace(', Inc.', '').replace(' LLC', '').replace(' Corporation', '')[:26] for r in top]
        ax.barh(names, [int(r['foreign_gov_domains']) for r in top], color=BLUE, height=0.6)
        ax.set_title(lab, loc='left', fontsize=10)
        ax.tick_params(axis='y', labelsize=7)
        ax.set_xlabel('foreign government domains')
    fig.tight_layout()
    save(fig, 'fig_top_foreign_as')

    # hygiene: domestic vs foreign web hosting
    dv = {(r['service'], r['hosting']): r for r in read('hygiene_domestic_vs_foreign.csv')}
    metrics = [('ds_pct', 'DNSSEC (DS)'), ('spf_hardfail_pct', 'SPF -all'), ('dmarc_enforcing_pct', 'DMARC enforcing'),
               ('caa_pct', 'CAA'), ('https_valid_pct_of_web', 'valid HTTPS')]
    fig, ax = plt.subplots(figsize=(7, 2.8))
    import numpy as np
    x = np.arange(len(metrics)); wd = 0.36
    for off, (k, col) in zip((-wd / 2, wd / 2), (('domestic', BLUE), ('foreign', ORANGE))):
        v = [float(dv[('web', k)][m]) for m, _ in metrics]
        ax.bar(x + off, v, wd, color=col, label=f'website hosted {k}ally' if k == 'domestic' else 'website hosted abroad')
        for xi, vi in zip(x + off, v): ax.text(xi, vi + 1, f'{vi:.0f}', ha='center', fontsize=7, color='#333333')
    ax.set_xticks(x); ax.set_xticklabels([m[1] for m in metrics]); ax.set_ylabel('% of domains'); ax.set_ylim(0, 100)
    ax.legend(frameon=False, fontsize=8, ncol=2, loc='upper left')
    save(fig, 'fig_hygiene_hosting')
    print('figures written to', FIG)

if __name__ == '__main__':
    main()
