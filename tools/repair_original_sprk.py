"""Extend original SPRK dispatch and measure previously excluded ESA instances.

Only the driver dispatch changes. The native library, timed query body, and
declared floating-point/ID output contract are preserved. Never rebuild an
executable referenced by another queue. Run --prepare before starting a service.
"""
import argparse
from collections import Counter
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import time

ALGORITHM = 'esa_sprk_CHEATING_IDS_ONLY'
DIMENSIONS = (34, 96, 100, 128, 784, 960)
PREDECESSORS = ('drr-timeout-repeats-20261124.service',
                'drr-cleanup-overlap-recheck-20261125.service',
                'drr-mortonsimd-cleanup-recheck-20261129.service')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, value):
    tmp = path.with_suffix('.pending')
    tmp.write_text(json.dumps(value, indent=2) + '\n')
    tmp.replace(path)


def prepare(args):
    q, project = args.queue, args.project
    q.mkdir(parents=True, exist_ok=True)
    if (q/'plan.json').exists():
        return json.loads((q/'plan.json').read_text())
    workspace = project/'results/_queue-coverage-completion-20261030/workspace'
    data = project/'results/_queue-indexicon-20261105/workspace/data'
    driver = q/'driver'
    driver.mkdir()
    source = args.source
    # Freeze the public patched dispatch, relocating imports without changing code.
    original = (source/'sprk_ids_main.rs').read_text()
    def relocate(match):
        relative = match[1].split('third_party/', 1)[1]
        return '#[path=' + json.dumps(str(workspace/'src/third_party'/relative)) + ']'
    (driver/'sprk_ids_main.rs').write_text(re.sub(r'#\[path="([^"]+)"\]', relocate, original))
    (driver/'driver.rs').write_bytes((source/'driver.rs').read_bytes())
    frozen = workspace/'src/runner/dimensional/rust'
    manifest = (frozen/'Cargo.toml').read_text()
    manifest = manifest[:manifest.index('[[bin]]')]
    manifest = manifest.replace('../../../third_party/', str(workspace/'src/third_party')+'/')
    manifest += '\n[[bin]]\nname="ddim-sprk-ids-check"\npath="sprk_ids_main.rs"\n'
    (driver/'Cargo.toml').write_text(manifest)
    (driver/'Cargo.lock').write_bytes((frozen/'Cargo.lock').read_bytes())
    pairs = []
    for campaign in ('ESA_clustering', 'ESA_high_dimensional'):
        for case in json.loads((data/campaign/'campaign.json').read_text())['cases']:
            if case['dimension'] not in DIMENSIONS:
                continue
            path = Path(case['path'])
            if not path.is_absolute():
                path = data/campaign/path
            assert path.is_file(), path
            pairs.append(dict(campaign=campaign, case=case['id'], path=str(path),
                              dimension=case['dimension'], algorithm=ALGORITHM,
                              input_sha256=case['sha256'], n=case['n'], queries=case['queries']))
    assert len(pairs) == 35, len(pairs)
    assert {p['dimension'] for p in pairs} == set(DIMENSIONS)
    plan = dict(schema=1, reason='Repair our runner dispatch cap, not upstream SPRK',
                algorithm_changes=False, cpu=1, workers=1, repetitions=3,
                final_timeout_seconds=180, timeout_suppression=False,
                pairs=pairs, scheduled_final_runs=len(pairs)*3,
                predecessors=PREDECESSORS,
                output_contract='point_ids_only', membership_contract='expanded_f64_ball')
    save(q/'plan.json', plan)
    save(q/'source-sha256.json', {str(p): digest(p) for p in driver.iterdir()})
    return plan


def busy():
    return [unit for unit in PREDECESSORS if subprocess.run(
        ['systemctl', '--user', 'is-active', unit], capture_output=True,
        text=True).stdout.strip() in ('active', 'activating', 'deactivating', 'reloading')]


def run(args, plan):
    q, project = args.queue, args.project
    status = lambda stage, **extra: save(q/'status.json', dict(
        status=stage, cpu=1, workers=1, updated_unix=time.time(), **extra))
    runtime = project/'results/_queue-timeout-repeats-20261124/runtime.py'
    spec = importlib.util.spec_from_file_location('sprk_repair_runtime', runtime)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    m.ROOT = q
    signal.signal(signal.SIGTERM, m.stop)
    signal.signal(signal.SIGINT, m.stop)
    while predecessors := busy():
        status('waiting_for_existing_queues', waiting_for=predecessors,
               total_pairs=len(plan['pairs']), scheduled_final_runs=plan['scheduled_final_runs'])
        time.sleep(30)
    with (project/'results/_theater-controller.lock').open('a') as lock:
        while True:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                time.sleep(30)
                continue
            if not busy():
                break
            fcntl.flock(lock, fcntl.LOCK_UN)
            time.sleep(30)
        os.sched_setaffinity(0, {1})
        for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
                    'RAYON_NUM_THREADS', 'PARLAY_NUM_THREADS'):
            os.environ[key] = '1'
        for path, expected in json.loads((q/'source-sha256.json').read_text()).items():
            assert digest(Path(path)) == expected, 'Frozen source changed: '+path
        workspace = project/'results/_queue-coverage-completion-20261030/workspace'
        library = workspace/'src/third_party/esa2026/sprk'
        save(q/'upstream-source-sha256.json',
             {str(p): digest(p) for p in sorted((library/'src').rglob('*.rs'))})
        tools = project.parent/'SFC-Index/toolchains'
        env = dict(os.environ, RUSTUP_TOOLCHAIN='stable', RUSTFLAGS='-C target-cpu=native',
                   CARGO_HOME=str(tools/'cargo'), RUSTUP_HOME=str(tools/'rustup'))
        env['PATH'] = str(tools/'cargo/bin')+':'+env.get('PATH', '')
        status('building_isolated_dispatch')
        with (q/'build.log').open('a') as log:
            subprocess.run([str(tools/'cargo/bin/cargo'), 'build', '--release', '--locked',
                            '--offline', '--manifest-path', str(q/'driver/Cargo.toml'),
                            '--target-dir', str(q/'target'), '-j', '1'], env=env,
                           stdout=log, stderr=subprocess.STDOUT, check=True)
        binary = q/'target/release/ddim-sprk-ids-check'
        save(q/'binary-sha256.json', {str(binary): digest(binary)})
        # Confirm the dispatch extension preserves previously measured behavior.
        import struct
        regression = []
        old = project/'results/_queue-coverage-completion-20261030/workspace/build/ddim-rust/release/ddim-sprk-ids-check'
        (q/'fixtures').mkdir(exist_ok=True)
        for dimension in (2, 3, 32):
            fixture = q/'fixtures'/('regression-d'+str(dimension)+'.bin')
            points = [tuple(((i+1)*(2654435761+j*104729)) & 0xffffffff
                            for j in range(dimension)) for i in range(256)]
            with fixture.open('wb') as out:
                out.write(struct.pack('<IQQ', dimension, len(points), 2))
                for point in points:
                    out.write(struct.pack('<'+'I'*dimension, *point))
                for radius in (0, dimension*(2**32-1)**2):
                    out.write(struct.pack('<'+'I'*dimension, *points[0]))
                    out.write(radius.to_bytes(16, 'little'))
            results = [m.run_job([str(exe), str(fixture), 'esa_sprk'], 180)
                       for exe in (old, binary)]
            fields = ('status', 'queries', 'answers', 'output_contract',
                      'membership_contract', 'integer_mismatch_queries')
            assert results[0].get('status') == 'success', results
            assert {k:results[0].get(k) for k in fields} == {k:results[1].get(k) for k in fields}, results
            regression.append(dict(dimension=dimension, unchanged=True))
        save(q/'lower-dimension-regression.json', regression)
        # Small sampled fixtures verify dispatch and native membership separately
        # from timing. An incorrect output does not suppress measurements.
        diagnostics = []
        for dimension in DIMENSIONS:
            pair = next(p for p in plan['pairs'] if p['dimension'] == dimension)
            fixture = m.fixture(pair)
            result = m.run_job([str(binary), str(fixture), 'esa_sprk'], 180)
            diagnostics.append(dict(dimension=dimension, **result))
            if 'Unsupported dimension' in str(result):
                raise RuntimeError('Dispatch repair failed: '+str(result))
            save(q/'correctness.json', diagnostics)
        rows = [json.loads(line) for line in (q/'jobs.jsonl').read_text().splitlines()] if (q/'jobs.jsonl').exists() else []
        done = {(r['campaign'], r['case'], r['repetition']) for r in rows}
        for repetition in range(3):
            for pair in plan['pairs']:
                key = pair['campaign'], pair['case'], repetition
                if key in done:
                    continue
                status('final', completed=len(rows), total_jobs=plan['scheduled_final_runs'],
                       campaign=pair['campaign'], case=pair['case'], repetition=repetition)
                try:
                    result = m.run_job([str(binary), pair['path'], 'esa_sprk', '--bench'], 180)
                except OSError as exc:
                    result = dict(status='error', detail=str(exc), wall_seconds=0)
                row = dict(result, **pair, repo='disk', phase='final', repetition=repetition,
                           source_run=q.name, adapter_version='original-sprk-dispatch-20261129',
                           cpu=1, workers=1, finished_unix=time.time(), timeout_suppression=False,
                           binary_sha256=digest(binary),
                           output_contract=plan['output_contract'],
                           membership_contract=plan['membership_contract'],
                           correctness_admission=next(r['status'] for r in diagnostics
                                                      if r['dimension'] == pair['dimension']))
                with (q/'jobs.jsonl').open('a') as out:
                    out.write(json.dumps(row)+'\n')
                    out.flush()
                    os.fsync(out.fileno())
                rows.append(row)
                done.add(key)
        status('complete', completed=len(rows), total_jobs=plan['scheduled_final_runs'],
               counts=dict(Counter(r['status'] for r in rows)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', type=Path, required=True)
    parser.add_argument('--queue', type=Path, required=True)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--prepare', action='store_true')
    args = parser.parse_args()
    plan = prepare(args)
    if args.prepare:
        print(json.dumps({k:v for k,v in plan.items() if k != 'pairs'}, indent=2))
        return
    try:
        run(args, plan)
    except Exception as exc:
        save(args.queue/'status.json', dict(status='blocked', detail=repr(exc), updated_unix=time.time()))
        raise


if __name__ == '__main__':
    main()
