"""Run trusted local commands, preserve failures, and shrink counterexamples."""
import argparse
import html
import json
import math
import random
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path

@dataclass
class Result:
    status: str
    stdout: str
    stderr: str
    seconds: float
    code: int | None = None


def run(command, data, timeout, cwd):
    start = time.monotonic()
    try:
        p = subprocess.run(command, input=data.encode(), stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, timeout=timeout, cwd=cwd)
        return Result('ok' if p.returncode == 0 else 'error',
                      p.stdout.decode('utf-8', 'replace'), p.stderr.decode('utf-8', 'replace'),
                      time.monotonic()-start, p.returncode)
    except subprocess.TimeoutExpired as e:
        return Result('timeout', (e.stdout or b'').decode('utf-8', 'replace'),
                      (e.stderr or b'').decode('utf-8', 'replace'), time.monotonic()-start)
    except OSError as e:
        return Result('launch_error', '', str(e), time.monotonic()-start)


def classify(ref, cand, compare='tokens'):
    if ref.status != 'ok': return 'reference_' + ref.status
    if cand.status != 'ok': return 'candidate_' + cand.status
    left, right = ref.stdout, cand.stdout
    if compare == 'tokens': left, right = left.split(), right.split()
    return 'pass' if left == right else 'wrong_answer'


def load_config(path):
    cfg = json.loads(path.read_text(encoding='utf-8'))
    for name in ('generator', 'reference', 'candidate', 'validator'):
        if name == 'validator' and name not in cfg: continue
        cmd = cfg.get(name)
        if not isinstance(cmd, list) or not cmd or not all(isinstance(x, str) and x for x in cmd):
            raise ValueError(f'{name} must be a nonempty JSON array of command arguments')
        cfg[name] = [sys.executable if x == '{python}' else x for x in cmd]
    cfg.setdefault('timeout', 2.0)
    cfg.setdefault('compare', 'tokens')
    cfg.setdefault('shrink', 'none')
    cfg.setdefault('budget', 120)
    if not isinstance(cfg['timeout'], (float, int)) or not math.isfinite(cfg['timeout']) or cfg['timeout'] <= 0:
        raise ValueError('timeout must be positive and finite')
    if cfg['compare'] not in ('tokens', 'exact'): raise ValueError('invalid comparison mode')
    if cfg['shrink'] not in ('none', 'lines', 'counted_ints'): raise ValueError('invalid shrink mode')
    if not isinstance(cfg['budget'], int) or cfg['budget'] < 0: raise ValueError('budget must be a nonnegative integer')
    return cfg


def evaluate(cfg, data, cwd):
    if 'validator' in cfg:
        valid = run(cfg['validator'], data, cfg['timeout'], cwd)
        if valid.status != 'ok': return 'invalid_input', valid, valid
    ref = run(cfg['reference'], data, cfg['timeout'], cwd)
    cand = run(cfg['candidate'], data, cfg['timeout'], cwd)
    return classify(ref, cand, cfg['compare']), ref, cand


def parse_counted(data):
    tokens = data.split()
    if not tokens: raise ValueError('empty input')
    n, *values = map(int, tokens)
    if n != len(values) or n < 1: raise ValueError('expected positive n followed by n integers')
    return values


def encode_counted(values):
    return f'{len(values)}\n' + ' '.join(map(str, values)) + '\n'


def shrink(data, mode, predicate, budget):
    """Greedy chunk deletion + integer simplification. Not guaranteed globally minimal."""
    if mode == 'none' or budget == 0: return data, 0
    try:
        values = parse_counted(data) if mode == 'counted_ints' else data.splitlines(keepends=True)
    except ValueError:
        return data, 0
    encode = encode_counted if mode == 'counted_ints' else ''.join
    used = 0
    best = data
    seen = {data}
    def accept(trial):
        nonlocal used, best
        s = encode(trial)
        if used >= budget or s in seen: return False
        seen.add(s); used += 1
        if predicate(s): best = s; return True
        return False
    # Coarse-to-fine chunk deletion, preserving at least one element.
    granularity = 2
    while len(values) > 1 and used < budget:
        chunk = math.ceil(len(values) / granularity)
        changed = False
        for start in range(0, len(values), chunk):
            trial = values[:start] + values[start+chunk:]
            if trial and accept(trial):
                values = trial; granularity = max(2, granularity-1); changed = True; break
        if not changed:
            if granularity >= len(values): break
            granularity = min(len(values), granularity*2)
    if mode == 'counted_ints':
        for i in range(len(values)):
            while values[i] and used < budget:
                x = values[i]
                choices = (0, 1 if x > 0 else -1, (abs(x)//2)*(1 if x > 0 else -1))
                for y in choices:
                    if abs(y) >= abs(x): continue
                    trial = values.copy(); trial[i] = y
                    if accept(trial): values = trial; break
                else: break
    return best, used


def write_report(out, record):
    out.mkdir(parents=True, exist_ok=True)
    for name, value in [('original.in', record['original']), ('counterexample.in', record['reduced']),
                        ('expected.out', record['reference']['stdout']), ('actual.out', record['candidate']['stdout'])]:
        # Preserve captured line endings on every platform.
        (out/name).write_bytes(value.encode('utf-8'))
    (out/'report.json').write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding='utf-8')
    esc = lambda x: html.escape(str(x))
    block = lambda title, content: f'<section><h2>{esc(title)}</h2><pre>{esc(content)}</pre></section>'
    stats = [('Failure', record['failure'].replace('_',' ').upper()), ('Case seed', record['case_seed']),
             ('Input bytes', f"{len(record['original'].encode())} → {len(record['reduced'].encode())}"),
             ('Shrink attempts', record['shrink_attempts'])]
    cards = ''.join(f'<div class="stat"><small>{esc(k)}</small><strong>{esc(v)}</strong></div>' for k,v in stats)
    sections = ''.join([block('Original input',record['original']), block('Reduced counterexample',record['reduced']),
                        block('Expected output · reference',record['reference']['stdout']),block('Actual output · candidate',record['candidate']['stdout']),
                        block('Candidate stderr',record['candidate']['stderr']),block('Reference stderr',record['reference']['stderr'])])
    report = f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>CaseCrush | Failure report</title><style>
    *{{box-sizing:border-box}}body{{margin:0;background:#0b1120;color:#e2e8f0;font:15px/1.6 system-ui,sans-serif}}main{{max-width:1080px;margin:auto;padding:36px 20px}}header{{border-bottom:1px solid #263348;padding-bottom:22px;margin-bottom:24px}}small{{color:#9cacc2;display:block}}h1{{font-size:32px;line-height:1.15;margin:8px 0}}h2{{font-size:15px;margin:0 0 10px}}.eyebrow{{color:#5eead4;font-weight:700;letter-spacing:2px}}.grid,.stats{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}}.stats{{grid-template-columns:repeat(4,minmax(0,1fr));margin-bottom:24px}}section,.stat{{background:#111b2e;border:1px solid #29374e;border-radius:12px;padding:18px}}strong{{font-size:20px;display:block;overflow-wrap:anywhere;color:#fff}}pre{{white-space:pre-wrap;overflow-wrap:anywhere;background:#080e1a;padding:14px;border-radius:8px;min-height:45px;font:14px/1.5 monospace}}footer{{margin-top:22px;color:#9cacc2}}@media(max-width:650px){{.stats,.grid{{grid-template-columns:1fr 1fr}}}}@media(max-width:400px){{.grid{{grid-template-columns:1fr}}}}</style>
    <main><header><div class="eyebrow">CASECRUSH / DIFFERENTIAL TESTING</div><h1>Counterexample report</h1><small>Reproduce the failure. Inspect the smallest case found within the budget.</small></header><div class="stats">{cards}</div><div class="grid">{sections}</div><footer>Reference: {esc(record['reference']['status'])} · Candidate: {esc(record['candidate']['status'])} · Shrinking is heuristic; rerun to confirm.</footer></main></html>'''
    (out/'report.html').write_text(report, encoding='utf-8')


def main(argv=None):
    p = argparse.ArgumentParser(description='Find and shrink counterexamples by differential testing.')
    p.add_argument('config', type=Path, help='JSON command configuration')
    p.add_argument('--cases', type=int, default=100)
    p.add_argument('--seed', type=int, default=42, help='master random seed')
    p.add_argument('--case-seed', type=int, help='run exactly one generator seed')
    p.add_argument('--replay', type=Path, help='run exactly one existing input file')
    p.add_argument('--out', type=Path, default=Path('casecrush-report'))
    args = p.parse_args(argv)
    if args.cases < 1: p.error('--cases must be positive')
    if args.replay and args.case_seed is not None: p.error('--replay and --case-seed are mutually exclusive')
    try:
        cfg = load_config(args.config.resolve()); cwd = args.config.resolve().parent
        rng = random.Random(args.seed)
        seeds = [None] if args.replay else ([args.case_seed] if args.case_seed is not None else (rng.randrange(2**32) for _ in range(args.cases)))
        for index, seed in enumerate(seeds, 1):
            if args.replay: data = args.replay.read_bytes().decode('utf-8')
            else:
                command = [x.replace('{seed}', str(seed)) for x in cfg['generator']]
                g = run(command, '', cfg['timeout'], cwd)
                if g.status != 'ok': raise ValueError(f'generator {g.status}: {g.stderr}')
                data = g.stdout
            kind, ref, cand = evaluate(cfg,data,cwd)
            if kind == 'pass': continue
            if kind in ('invalid_input', 'candidate_launch_error') or kind.startswith('reference_'):
                raise ValueError(f'configuration/reference failure: {kind}: {ref.stderr} {cand.stderr}')
            print(f'FAIL {kind} | case {index} | seed {seed}')
            if evaluate(cfg,data,cwd)[0] != kind:
                print('Failure is not reproducible on immediate retry; shrink skipped.',file=sys.stderr)
                reduced, attempts = data, 0
            else:
                reduced, attempts = shrink(data,cfg['shrink'],lambda d: evaluate(cfg,d,cwd)[0]==kind,cfg['budget'])
            k, rr, cc = evaluate(cfg,reduced,cwd)
            if k != kind:
                print('Reduced failure not reproduced; preserving original recorded result.',file=sys.stderr)
                reduced, rr, cc = data, ref, cand
            record = dict(failure=kind, case_index=index, master_seed=args.seed, case_seed=seed, original=data,
                          reduced=reduced, shrink_attempts=attempts, reference=asdict(rr), candidate=asdict(cc))
            write_report(args.out,record)
            print(f'Report: {args.out / "report.html"}')
            return 1
        print(f'PASS: {index} case(s)'); return 0
    except (ValueError, OSError, TypeError) as e:
        print(f'CaseCrush: {e}',file=sys.stderr); return 2
