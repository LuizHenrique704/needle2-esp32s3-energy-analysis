#!/usr/bin/env python3
"""Coleta funcional Needle 2 / Colmeia, sem instrumentação energética."""
import argparse
import hashlib
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CATEGORIES = ('diretos', 'variacoes_fala', 'parametro_implicito', 'ambiguos', 'fora_escopo')
DATASET = ROOT / 'dataset/frozen/colmeia-needle2-sintetico-v1-homologado.json'


def utc():
    return datetime.now(timezone.utc).isoformat()


def plan(cases, mode, category, repetitions):
    for cat in CATEGORIES:
        if category and cat != category:
            continue
        group = [c for c in cases if c['categoria'] == cat]
        if mode == 'piloto':
            group = group[:1]
        for rep in range(1, repetitions + 1):
            for case in group:
                yield rep, case


def parse_action(line):
    parts = line.split()
    if parts[1] == 'none':
        return []
    args = {}
    for field in parts[2:]:
        key, value = field.split('=', 1)
        if key != 'simulated':
            args[key] = int(value)
    return [{'name': parts[1], 'arguments': args}]


def receive(port, deadline, log):
    # Buffer preserves partial lines across serial read timeouts.
    buf = bytearray()
    while time.monotonic() < deadline:
        chunk = port.read_until(b'\n')
        if not chunk:
            continue
        buf.extend(chunk)
        if not buf.endswith(b'\n'):
            continue
        line = buf.decode('utf-8', errors='replace').rstrip('\r\n')
        buf.clear()
        log.write(json.dumps({'utc': utc(), 'monotonic_ns': time.monotonic_ns(), 'rx': line}, ensure_ascii=False)+'\n')
        log.flush()
        yield line


def send(port, text, log):
    payload = (text + '\n').encode('utf-8')
    log.write(json.dumps({'utc': utc(), 'monotonic_ns': time.monotonic_ns(), 'tx': text}, ensure_ascii=False)+'\n')
    log.flush()
    if port.write(payload) != len(payload):
        raise RuntimeError('Escrita serial incompleta')
    port.flush()


def run_case(port, case, rep, timeout, log, record):
    start = time.monotonic_ns()
    record.update(start_utc=utc(), start_monotonic_ns=start, lines=[], status='incomplete')
    send(port, case['frase'], log)
    action = None
    for line in receive(port, time.monotonic() + timeout, log):
        record['lines'].append(line)
        if line.startswith('EVT  READY') or line.startswith('ESP-ROM:'):
            raise RuntimeError('Placa reinicializou durante inferência')
        for kind in ('prefill', 'done'):
            match = re.match(rf'EVT {kind} tokens=(\d+) ms=([\d.]+)', line)
            if match:
                record[kind + '_tokens'] = int(match[1])
                record[kind + '_ms'] = float(match[2])
        if line.startswith('CONF '):
            record['confidence'] = float(line.split()[1])
        if line.startswith('ERR '):
            record.setdefault('errors', []).append(line)
            if line == 'ERR prompt_too_long':
                raise RuntimeError(line)
        if line.startswith('ACT '):
            action = parse_action(line)
            record['actual'] = action
        # EVT done precedes dispatch. Successful ACT has a following RESULT.
        if (action == [] and line.startswith('ACT none')) or (action and line.startswith('RESULT ')):
            record['status'] = 'firmware_error' if record.get('errors') else 'completed'
            record['matches_expected'] = action == record['expected']
            return
    raise TimeoutError('Sem encerramento da inferência; coleta interrompida para evitar dessincronização')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--port', default='/dev/ttyUSB0')
    p.add_argument('--mode', choices=('piloto','completo'), default='piloto')
    p.add_argument('--category', choices=CATEGORIES)
    p.add_argument('--repetitions', type=int)
    p.add_argument('--timeout', type=float, default=240)
    p.add_argument('--sync-timeout', type=float, default=240)
    p.add_argument('--dry-run', action='store_true')
    a = p.parse_args()
    reps = a.repetitions if a.repetitions is not None else (1 if a.mode == 'piloto' else 3)
    if reps < 1 or min(a.timeout,a.sync_timeout) <= 0:
        p.error('Repetições e timeouts devem ser positivos')
    raw = DATASET.read_bytes()
    cases = json.loads(raw)['casos']
    if len(cases) != 180 or len({c['id'] for c in cases}) != 180 or set(c['categoria'] for c in cases) != set(CATEGORIES):
        raise ValueError('Dataset divergente')
    jobs = list(plan(cases, a.mode, a.category, reps))
    for _, c in jobs:
        if len(c['frase'].encode('utf-8')) > 255 or any(x in c['frase'] for x in '\r\n'):
            raise ValueError(f"Frase incompatível com buffer do firmware: {c['id']}")
    print(f'{len(jobs)} inferências planejadas ({a.mode})', flush=True)
    if a.dry_run:
        for rep, c in jobs:
            print(rep, c['id'], c['categoria'], c['frase'])
        return
    import serial
    folder = ROOT / 'results' / 'functional' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S_%fZ')
    folder.mkdir(parents=True)
    meta = dict(mode=a.mode, category=a.category, repetitions=reps, planned=len(jobs), port=a.port, baud=115200, think=False, dataset_sha256=hashlib.sha256(raw).hexdigest(), start_utc=utc(), status='running', energy_measured=False)
    def save_meta():
        (folder/'metadata.json').write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding='utf-8')
    save_meta()
    count = 0
    try:
        with (folder/'serial.jsonl').open('w', encoding='utf-8') as log, (folder/'inference.jsonl').open('w', encoding='utf-8') as results:
            port = serial.Serial(port=None, baudrate=115200, timeout=.25, write_timeout=10, exclusive=True)
            port.dtr = False
            port.rts = False
            port.port = a.port
            with port:
                time.sleep(1)
                print('Sincronizando !think 0; mantenha a placa ligada e sem inferência em andamento.', flush=True)
                send(port, '!think 0', log)
                for line in receive(port, time.monotonic()+a.sync_timeout, log):
                    if line.strip() == 'EVT think=0':
                        break
                else:
                    raise TimeoutError('Sem confirmação EVT think=0. Confira a porta e o READY.')
                for i, (rep, c) in enumerate(jobs, 1):
                    record = dict(id=c['id'], category=c['categoria'], repetition=rep, phrase=c['frase'], expected=c['chamadas_esperadas_revisadas'])
                    print(f"[{i}/{len(jobs)}] R{rep:02} {c['categoria']} ID {c['id']}: {c['frase']}", flush=True)
                    try:
                        run_case(port,c,rep,a.timeout,log,record)
                    except BaseException as exc:
                        record['failure'] = str(exc) or type(exc).__name__
                        raise
                    finally:
                        record['end_utc'] = utc()
                        record['end_monotonic_ns'] = time.monotonic_ns()
                        record['host_elapsed_s'] = (record['end_monotonic_ns']-record['start_monotonic_ns'])/1e9 if 'start_monotonic_ns' in record else None
                        results.write(json.dumps(record,ensure_ascii=False)+'\n'); results.flush()
                    count += 1
                    print(f"  {record['host_elapsed_s']:.2f} s | {record['status']} | esperado: {record['matches_expected']} | ACT: {record['actual']}", flush=True)
        meta['status']='completed'
    except (Exception, KeyboardInterrupt) as exc:
        meta.update(status='aborted', failure=str(exc) or type(exc).__name__)
        print(f'Interrompido: {meta["failure"]}', flush=True)
    finally:
        meta.update(end_utc=utc(), completed=count); save_meta()
        print(f'Registros: {folder}', flush=True)
    return 0 if meta['status']=='completed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
