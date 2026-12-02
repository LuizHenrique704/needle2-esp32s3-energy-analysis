#!/usr/bin/env python3
"""Coleta simultânea de Needle 2 e INA219; Linux, duas portas USB."""
import argparse
import csv
import hashlib
import json
import math
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from run_inference import ROOT, DATASET, CATEGORIES, plan, send, receive, run_case, utc

FIELDS = ['sample_id','timestamp_us','bus_voltage_v','shunt_voltage_mv','current_ma','power_mw','host_monotonic_ns','host_utc']

class Acquisition:
    def __init__(self, port, folder):
        self.port, self.folder = port, folder
        self.stop = threading.Event()
        self.ready = threading.Event()
        self.error = None
        self.count = self.gaps = self.invalid = 0
        self.last = None
        self.thread = threading.Thread(target=self.run, daemon=True)

    def run(self):
        try:
            with (self.folder/'energy.csv').open('w', newline='') as f, (self.folder/'ina_serial.jsonl').open('w') as raw:
                writer = csv.writer(f); writer.writerow(FIELDS); f.flush()
                buf = bytearray(); last_valid = time.monotonic()
                while not self.stop.is_set():
                    chunk = self.port.read_until(b'\n')
                    buf.extend(chunk)
                    if len(buf)>8192: raise RuntimeError('Linha INA excessiva')
                    if buf.endswith(b'\n'):
                        ns, stamp = time.monotonic_ns(), utc()
                        line = buf.decode('ascii',errors='replace').strip(); buf.clear()
                        raw.write(json.dumps(dict(host_monotonic_ns=ns,host_utc=stamp,rx=line))+'\n'); raw.flush()
                        try:
                            a = line.split(',')
                            if len(a)!=6: raise ValueError()
                            sid, ts = int(a[0]), int(a[1]); vals = list(map(float,a[2:]))
                            if sid<0 or ts<0 or not all(map(math.isfinite,vals)): raise ValueError()
                        except ValueError:
                            if self.count: self.invalid += 1
                        else:
                            if self.last:
                                old_id, old_ts = self.last
                                if sid<=old_id or ts<=old_ts: raise RuntimeError('INA reiniciou ou sequência inválida')
                                self.gaps += sid-old_id-1
                            self.last=(sid,ts); self.count+=1
                            writer.writerow([sid,ts,*vals,ns,stamp]); f.flush()
                            last_valid=time.monotonic(); self.ready.set()
                    if time.monotonic()-last_valid>5: raise RuntimeError('INA sem amostras válidas por 5 s')
        except BaseException as exc:
            self.error=str(exc) or type(exc).__name__; self.ready.set()

    def check(self):
        if self.error: raise RuntimeError(self.error)

class GuardedPort:
    def __init__(self, port, acq): self.port,self.acq=port,acq
    def read_until(self,*a): self.acq.check(); return self.port.read_until(*a)
    def write(self,*a): self.acq.check(); return self.port.write(*a)
    def flush(self): return self.port.flush()

def main(category):
    p=argparse.ArgumentParser(description=f'Experimento energético: {category}')
    cycles=p.add_mutually_exclusive_group()
    cycles.add_argument('--repetition',type=int,choices=range(1,6),help='Executar somente um ciclo')
    cycles.add_argument('--all-repetitions',action='store_true',help='Executar os cinco ciclos (padrão)')
    p.add_argument('--initial-rest',type=float,default=30)
    p.add_argument('--between-rest',type=float,default=10)
    p.add_argument('--final-rest',type=float,default=30)
    p.add_argument('--timeout',type=float,default=240)
    p.add_argument('--limit',type=int,help='Teste preliminar: limitar frases por rodada')
    p.add_argument('--dry-run',action='store_true')
    a=p.parse_args()
    if not all(math.isfinite(x) and x>=0 for x in (a.initial_rest,a.between_rest,a.final_rest)) or not math.isfinite(a.timeout) or a.timeout<=0 or (a.limit is not None and a.limit<1): p.error('Tempos ou limite inválidos')
    raw=DATASET.read_bytes(); cases=json.loads(raw)['casos']
    expected_counts=dict(zip(CATEGORIES,(28,36,40,40,36)))
    if len(cases)!=180 or len({c['id'] for c in cases})!=180 or any(sum(c['categoria']==k for c in cases)!=v for k,v in expected_counts.items()): raise ValueError('Dataset divergente')
    group=[c for c in cases if c['categoria']==category][:a.limit]
    for c in group:
        if len(c['frase'].encode())>255 or any(x in c['frase'] for x in '\r\n'): raise ValueError('Frase incompatível')
    reps=[a.repetition] if a.repetition is not None else range(1,6)
    if a.dry_run:
        for rep in reps:
            print(f'R{rep:02}: {len(group)} frases')
            for c in group: print(c['id'],c['frase'])
        return 0
    import serial
    def open_port(name):
        s=serial.Serial(port=None,baudrate=115200,timeout=.2,write_timeout=5,exclusive=True)
        s.dtr=False; s.rts=False; s.port=name; s.open(); return s
    for rep in reps:
        folder=ROOT/'results'/('energy_pilot' if a.limit is not None else 'raw')/category/f'R{rep:02}'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S_%fZ')
        folder.mkdir(parents=True,exist_ok=False)
        meta=dict(category=category,repetition=rep,planned=len(group),completed=0,correct=0,incorrect=0,invalid=0,protocol_version=2,cycles_per_category=5,status='running',dataset_sha256=hashlib.sha256(raw).hexdigest(),needle_port='/dev/ttyUSB0',ina_port='/dev/ttyUSB1',baud=115200,nominal_sample_hz=100,think=False,parameters=vars(a),start_utc=utc(),alignment='host receipt monotonic clock; approximate, USB buffering not calibrated',calibration='not verified')
        def save(): (folder/'metadata.json').write_text(json.dumps(meta,indent=2,ensure_ascii=False))
        save(); acq=None
        try:
            with open_port('/dev/ttyUSB1') as ina, open_port('/dev/ttyUSB0') as needle, (folder/'needle_serial.jsonl').open('w') as log, (folder/'inference.jsonl').open('w') as results, (folder/'phases.csv').open('w',newline='') as pf:
                phases=csv.writer(pf); phases.writerow(['phase','case_id','start_monotonic_ns','end_monotonic_ns','status']); pf.flush()
                acq=Acquisition(ina,folder); acq.thread.start()
                try:
                    if not acq.ready.wait(8): raise RuntimeError('Sem dados INA')
                    acq.check(); port=GuardedPort(needle,acq)
                    time.sleep(1); send(port,'!think 0',log)
                    for line in receive(port,time.monotonic()+a.timeout,log):
                        if line.strip()=='EVT think=0': break
                    else: raise TimeoutError('Sem confirmação think=0; confira READY')
                    def rest(name, seconds, cid=''):
                        start=time.monotonic_ns(); status='aborted'
                        print(f'{name}: {seconds:g} s',flush=True)
                        try:
                            end=time.monotonic()+seconds
                            while time.monotonic()<end:
                                acq.check(); time.sleep(min(.1,max(0,end-time.monotonic())))
                            acq.check(); status='completed'
                        finally:
                            phases.writerow([name,cid,start,time.monotonic_ns(),status]); pf.flush()
                    rest('initial_rest',a.initial_rest)
                    for i,c in enumerate(group,1):
                        acq.check(); rec=dict(id=c['id'],category=category,repetition=rep,phrase=c['frase'],expected=c['chamadas_esperadas_revisadas'],outcome='invalid',execution_valid=False)
                        print(f'R{rep:02} [{i}/{len(group)}] ID {c["id"]}: {c["frase"]}',flush=True)
                        start=time.monotonic_ns(); phase_status='aborted'
                        try:
                            run_case(port,c,rep,a.timeout,log,rec)
                            if 'done_tokens' not in rec: raise RuntimeError('Sem EVT done')
                            if rec.get('errors')==['ERR invalid_or_incomplete_tool_call'] and rec.get('actual')==[]: rec['status']='invalid_tool_call'
                            elif rec.get('errors'): raise RuntimeError('Erro inesperado do firmware')
                            elif rec.get('actual')==[]: rec['status']='completed_no_action'
                            acq.check(); phase_status='completed'; meta['completed']+=1
                            rec['execution_valid']=True
                            rec['outcome']='correct' if rec['matches_expected'] else 'incorrect'
                            meta[rec['outcome']]+=1
                        except BaseException as exc:
                            rec['failure']=str(exc) or type(exc).__name__; rec['matches_expected']=None; meta['invalid']+=1; raise
                        finally:
                            end=time.monotonic_ns(); rec.update(end_utc=utc(),end_monotonic_ns=end,host_elapsed_s=(end-rec.get('start_monotonic_ns',start))/1e9)
                            results.write(json.dumps(rec,ensure_ascii=False)+'\n'); results.flush()
                            phases.writerow(['inference',c['id'],rec.get('start_monotonic_ns',start),end,phase_status]); pf.flush(); save()
                        print(f'  {rec["host_elapsed_s"]:.2f} s | {rec["status"]} | {rec["outcome"]}',flush=True)
                        if i<len(group): rest('between_rest',a.between_rest,c['id'])
                    rest('final_rest',a.final_rest); acq.check()
                finally:
                    acq.stop.set(); acq.thread.join(6)
                acq.check(); meta['status']='completed'
        except (Exception,KeyboardInterrupt) as exc:
            meta.update(status='aborted',failure=str(exc) or type(exc).__name__); print('Interrompido:',meta['failure'],flush=True)
        finally:
            if acq: meta.update(samples=acq.count,missing_sample_ids=acq.gaps,invalid_serial_lines=acq.invalid)
            meta['end_utc']=utc(); save(); print('Registros:',folder,flush=True)
        if meta['status']!='completed': return 1
    return 0
