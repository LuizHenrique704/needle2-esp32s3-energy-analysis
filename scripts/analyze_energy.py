#!/usr/bin/env python3
"""Integra potência por fase e compara acertos/erros; apenas rodadas v2 completas."""
import argparse, bisect, csv, json, math, statistics as st
from pathlib import Path
from run_inference import ROOT, CATEGORIES


def integrate(t, p, ids, start, end, max_gap):
    if end <= start or not t or start < t[0] or end > t[-1]:
        raise ValueError('sem cobertura temporal')
    lo = max(0, bisect.bisect_right(t, start)-1)
    hi = bisect.bisect_left(t, end)
    energy = 0.0
    for i in range(lo, hi):
        dt = t[i+1]-t[i]
        if dt <= 0 or dt > max_gap or ids[i+1]-ids[i] != 1:
            raise ValueError('lacuna ou sequência inválida')
        a, b = max(start,t[i]), min(end,t[i+1])
        pa = p[i]+(p[i+1]-p[i])*(a-t[i])/dt
        pb = p[i]+(p[i+1]-p[i])*(b-t[i])/dt
        energy += (pa+pb)/2*(b-a)/1e12 # mW * ns -> J
    return energy


def write_csv(path, rows, fields):
    with path.open('w', newline='', encoding='utf-8') as f:
        w=csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(rows)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--category', choices=CATEGORIES, help='Processar somente esta categoria')
    parser.add_argument('--pilot', action='store_true')
    parser.add_argument('--max-gap-ms', type=float, default=100)
    a=parser.parse_args()
    if not math.isfinite(a.max_gap_ms) or a.max_gap_ms<=0: parser.error('lacuna inválida')
    root=ROOT/'results'/('energy_pilot' if a.pilot else 'raw')
    out=ROOT/'results'/'processed'/('energy_pilot_v2' if a.pilot else 'energy_v2'); out.mkdir(parents=True,exist_ok=True)
    rows=[]; selected={}
    for mf in sorted(root.glob('*/R*/*/metadata.json')):
        m=json.loads(mf.read_text())
        if m.get('status')!='completed' or m.get('protocol_version')!=2: continue
        if a.category and m['category'] != a.category: continue
        key=(m['category'],m['repetition'])
        if key in selected: raise SystemExit(f'Rodadas completas duplicadas: {key}. Mantenha apenas uma na pasta de entrada (arquive as demais).')
        selected[key]=mf.parent
    for (cat,rep), folder in selected.items():
        with (folder/'energy.csv').open() as f:
            samples=list(csv.DictReader(f))
        t=[int(x['host_monotonic_ns']) for x in samples]; p=[float(x['power_mw']) for x in samples]; ids=[int(x['sample_id']) for x in samples]
        if any(y<=x for x,y in zip(t,t[1:])): raise SystemExit(f'Timestamps não crescentes: {folder}')
        with (folder/'phases.csv').open() as f: phases=list(csv.DictReader(f))
        baseline=None
        try:
            b=next(x for x in phases if x['phase']=='initial_rest' and x['status']=='completed')
            start,end=int(b['start_monotonic_ns']),int(b['end_monotonic_ns'])
            baseline=integrate(t,p,ids,start,end,a.max_gap_ms*1e6)/((end-start)/1e9)*1000
        except (ValueError,StopIteration): pass
        for line in (folder/'inference.jsonl').read_text().splitlines():
            r=json.loads(line); start=r['start_monotonic_ns']; end=r['end_monotonic_ns']; seconds=(end-start)/1e9
            row=dict(category=cat,repetition=rep,id=r['id'],outcome=r['outcome'],status=r['status'],duration_s=seconds,energy_j=None,mean_power_mw=None,baseline_mw=baseline,net_energy_j=None,measurement_valid=False,reason='',run=str(folder.relative_to(ROOT)))
            try:
                if not r['execution_valid']: raise ValueError('inferência inválida')
                e=integrate(t,p,ids,start,end,a.max_gap_ms*1e6)
                row.update(energy_j=e,mean_power_mw=e/seconds*1000,net_energy_j=None if baseline is None else e-baseline*seconds/1000,measurement_valid=True)
            except ValueError as exc: row['reason']=str(exc)
            rows.append(row)
    fields='category repetition id outcome status duration_s energy_j mean_power_mw baseline_mw net_energy_j measurement_valid reason run'.split()
    summary=[]
    for cat in sorted({r['category'] for r in rows}):
        for rep in [None,*range(1,6)]:
            subset=[r for r in rows if r['category']==cat and (rep is None or r['repetition']==rep)]
            if not subset: continue
            for outcome in ('correct','incorrect'):
                all_group=[r for r in subset if r['outcome']==outcome]; group=[r for r in all_group if r['measurement_valid']]
                e=[r['energy_j'] for r in group]; net=[r['net_energy_j'] for r in group if r['net_energy_j'] is not None]
                mean=lambda v: st.mean(v) if v else None
                summary.append(dict(category=cat,repetition=rep or 'all',outcome=outcome,n_calls=len(all_group),n_valid_energy=len(group),mean_energy_j=mean(e),median_energy_j=st.median(e) if e else None,sd_energy_j=st.stdev(e) if len(e)>1 else None,mean_net_energy_j=mean(net),mean_power_mw=mean([r['mean_power_mw'] for r in group]),mean_duration_s=mean([r['duration_s'] for r in group])))
    summary_fields='category repetition outcome n_calls n_valid_energy mean_energy_j median_energy_j sd_energy_j mean_net_energy_j mean_power_mw mean_duration_s'.split()
    for cat in sorted({r['category'] for r in rows}):
        category_out=out/cat
        category_out.mkdir(parents=True, exist_ok=True)
        write_csv(category_out/'per_inference.csv',[r for r in rows if r['category']==cat],fields)
        write_csv(category_out/'comparison.csv',[r for r in summary if r['category']==cat],summary_fields)
    print(f'{len(selected)} rodadas; {len(rows)} inferências; resultados em {out}')
    if not rows: return 1
    return 0

if __name__=='__main__': raise SystemExit(main())
