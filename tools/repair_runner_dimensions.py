"""Build isolated dimension dispatches and queue missing single-core disk runs.

Library sources and query functions are not edited. Each algorithm/dimension
build is independent, so an unsupported instantiation cannot block other work.
Use --prepare to inspect the plan before starting the controller. Builds and
measurements wait for predecessor services and take the benchmark controller lock.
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
import struct
import subprocess
import time

from runner_dimensions import (BOOST, RUST, PREPARED_DIMS, extension_backend,
                               extension_dimensions)

ALGORITHMS = BOOST + RUST + ('pargeo', 'pgm_multidimensional', 'psi_orth')
PREDECESSORS = ('drr-timeout-repeats-20261124.service',
                'drr-cleanup-overlap-recheck-20261125.service',
                'drr-mortonsimd-cleanup-recheck-20261129.service',
                'drr-sprk-original-highdim-20261129.service')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, value):
    temp = path.with_suffix('.pending')
    temp.write_text(json.dumps(value, indent=2)+'\n')
    temp.replace(path)


def rust_source(original, algorithm, dimension):
    """Select a constructor and dimension without editing its implementation."""
    text = original[:original.index('fn main()')]
    branches = re.findall(r'^ "(esa_[^"]+)"=>[^\n]+\n', text, re.M)
    assert set(branches) == set(RUST), branches
    # Omit unrelated constructors: Orthtree's word-size shift otherwise prevents
    # monomorphizing the entire shared runner at D >= 64, even for other indices.
    for other in RUST:
        if other != algorithm:
            text = re.sub(r'^ "'+other+r'"=>[^\n]+\n', '', text, flags=re.M)
    query = original[original.index(' let batch='):original.index('fn main()')]
    assert query == text[text.index(' let batch='):]
    header = ('let prefix=u32_read(&mut f);let d=if prefix==u32::from_le_bytes(*b"ESA2") {'
              'let mut tail=[0;4];f.read_exact(&mut tail).unwrap();assert_eq!(&tail,b"D01\\0");2'
              '}else{prefix};') if dimension==2 else 'let d=u32_read(&mut f);'
    text += ('fn main(){let args:Vec<_>=std::env::args().collect();'
             'startup::bind(&args[1],&args[2]);let mut f=std::fs::File::open(&args[1]).unwrap();'+header+
             f'assert_eq!(d,{dimension});'
             'let bench=args.iter().any(|a|a=="--bench");'
             f'run::<{dimension}>(&mut f,&args[2],bench);}}\n')
    return text


def cpp_sources(original, header, backend, dimension):
    """Replace only dispatch switches; retain native constructors/query bodies."""
    text = original
    if backend == 'boost':
        start = text.index('Query create(Data& d,const std::string& a){switch(d.d){')
        end = text.index('#elif defined(BACKEND_ANN)', start)
        text = text[:start] + ('Query create(Data& d,const std::string& a){'
            f'if(d.d!={dimension})throw std::runtime_error("Wrong runner dimension");'
            f'return select_boost<{dimension}>(d,a);}}\n') + text[end:]
    elif backend == 'pargeo':
        old = 'Query create(Data& d,const std::string&){if(d.d==2)return pargeo_index<2>(d);if(d.d==3)return pargeo_index<3>(d);throw std::runtime_error("Unsupported dimension");}'
        assert old in text
        text = text.replace(old, 'Query create(Data& d,const std::string&){'
            f'if(d.d!={dimension})throw std::runtime_error("Wrong runner dimension");'
            f'return pargeo_index<{dimension}>(d);}}')
    else:
        start = header.index('#if !defined(ADDITIONAL_SPATIALINDEX)')
        header = header[:start] + ('Query create(Data& d,const std::string& a){'
            f'if(d.d!={dimension})throw std::runtime_error("Wrong runner dimension");'
            f'return make_index<{dimension}>(d,a);}}\n')
    return text, header


def prepare(args):
    q = args.queue
    q.mkdir(parents=True, exist_ok=True)
    if (q/'plan.json').exists():
        return json.loads((q/'plan.json').read_text())
    data = args.project/'results/_queue-indexicon-20261105/workspace/data'
    pairs = []
    for manifest in sorted(data.glob('*/campaign.json')):
        campaign = json.loads(manifest.read_text())
        if (getattr(args,'include_native_2d',False) and not campaign.get('input_format')
                and manifest.parent.name in ('static','input_scaling','radius_scaling')):
            campaign['input_format']='ESA2D01'
            campaign['cases']=[dict(case,dimension=2) for case in campaign['cases']]
        if campaign.get('input_format') != 'ddim-u32' and not (
                getattr(args,'include_native_2d',False) and campaign.get('input_format')=='ESA2D01'):
            continue
        for case in campaign['cases']:
            for algorithm in getattr(args,'algorithms',ALGORITHMS):
                if case['dimension'] not in extension_dimensions(algorithm):
                    continue
                path = Path(case['path'])
                if not path.is_absolute():
                    path = manifest.parent/path
                assert path.is_file(), path
                pairs.append(dict(repo='disk', campaign=campaign['name'], case=case['id'],
                    algorithm=algorithm, dimension=case['dimension'], path=str(path),
                    input_sha256=case['sha256'], n=case['n'], queries=case['queries'],
                    input_format=campaign['input_format']))
    assert pairs, 'No prepared instances found'
    assert len({(p['campaign'],p['case'],p['algorithm']) for p in pairs}) == len(pairs)
    units = sorted({(extension_backend(p['algorithm']),p['dimension']) for p in pairs})
    source = args.source
    native = (source/'native.rs').read_text()
    original = (source/'foreign_check.cpp').read_text()
    header = (source/'additional_indexes.h').read_text()
    manifest = (source/'Cargo.toml').read_text()
    for backend, dimension in units:
        unit = q/'drivers'/(backend+'-d'+str(dimension))
        unit.mkdir(parents=True,exist_ok=True)
        if backend in RUST:
            (unit/'main.rs').write_text(rust_source(native, backend, dimension))
            cargo = manifest.replace('path = "main.rs"', 'path = "'+str(unit/'main.rs')+'"')
            # Distinct bin names allow cached dependencies to be shared safely.
            cargo = cargo.replace('name = "original-range-check"', 'name = "'+unit.name+'"')
            (unit/'Cargo.toml').write_text(cargo)
            lock = (source/'Cargo.lock').read_text().replace('name = "original-range-check"', 'name = "'+unit.name+'"')
            (unit/'Cargo.lock').write_text(lock)
        else:
            cpp, hpp = cpp_sources(original, header, backend, dimension)
            (unit/'foreign_check.cpp').write_text(cpp)
            (unit/'additional_indexes.h').write_text(hpp)
    plan = dict(schema=1, cpu=1, workers=1, algorithm_changes=False, repetitions=3,
        final_timeout_seconds=180, timeout_suppression=False, pairs=pairs,
        scheduled_final_runs=3*len(pairs), units=[dict(backend=a,dimension=d) for a,d in units],
        predecessors=PREDECESSORS, by_algorithm=dict(Counter(p['algorithm'] for p in pairs)),
        implementation_limits={
          'esa_orthtree':'D < 64: unchanged usize orthant bit mask; storage is exponential',
          'pgm_multidimensional':'D < 64: existing 64-bit Morton/coarse-cell encoding',
          'psi_orth':'D < 31: unchanged signed-int 1 << D; storage is exponential'})
    save(q/'plan.json', plan)
    save(q/'source-sha256.json', {str(p):sha(p) for p in sorted((q/'drivers').rglob('*')) if p.is_file()})
    return plan


def busy():
    return [u for u in PREDECESSORS if subprocess.run(['systemctl','--user','is-active',u],
        capture_output=True,text=True).stdout.strip() in ('active','activating','deactivating','reloading')]


def cpp_command(args, unit, backend, output):
    dep = getattr(args, 'dependencies', None)
    if dep is None:
        dep = args.project/'results/_queue-indexicon-20261105/workspace'
        if not dep.is_dir():dep=args.project
    third = dep/'src/third_party'
    restored = getattr(args,'queue',args.project/'build/runner-extensions')/'dependencies'
    base = ['g++','-std=c++20','-O3','-march=native','-DNDEBUG','-ftemplate-depth=4096']
    if backend == 'boost':
        base += ['-DBACKEND_BOOST']
        # Reuse the pinned modular Boost headers used by the existing runner.
        external=args.project/'src/bazel-src/external'
        includes=sorted(p/'include' for p in external.glob('boost.*') if (p/'include').is_dir())
        if not any((p/'boost/geometry.hpp').is_file() for p in includes):
            raise FileNotFoundError('Pinned Boost headers missing: '+str(external))
        base += ['-I'+str(p) for p in includes]
    elif backend == 'pargeo':
        candidates=[args.project/'build/audit-dependencies/pargeo/include',
                    args.project/'build/original-deps/pargeo/include',
                    dep/'src/third_party/rectangle/pargeo/include']
        candidates += list((args.project/'src/bazel-src/external').glob('*pargeo*/include'))
        include=next((p for p in candidates if (p/'pargeo/kdTree.h').is_file()), candidates[0])
        assert (include/'pargeo/kdTree.h').is_file(), include
        base += ['-DBACKEND_PARGEO','-DPARLAY_SEQUENTIAL','-mcx16','-I'+str(include)]
    elif backend == 'pgm_multidimensional':
        # Use already prepared PGM headers, including the disclosed iterator fix.
        candidates = [restored/'pgm/build/pgm-reporting/include',
                      dep/'build/pgm-reporting/include', args.project/'build/pgm-reporting/include',
                      args.project/'results/_queue-disk-adapters-parity-20261115/pgm-reporting/include']
        include = next((p for p in candidates if (p/'pgm/pgm_index_variants.hpp').is_file()), None)
        if include is None:
            # Header preparation is permitted here: predecessors are idle and locked.
            helper=args.source/'prepare_pgm_reporting.py'
            if not helper.exists():helper=Path(__file__).with_name('prepare_pgm_reporting.py')
            spec=importlib.util.spec_from_file_location('prepare_pgm', helper)
            mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
            include=mod.prepare(dep)
        base += ['-DBACKEND_ADDITIONAL','-DADDITIONAL_PGM','-mbmi2','-I'+str(include)]
    elif backend == 'psi_orth':
        base += ['-DBACKEND_ADDITIONAL','-DADDITIONAL_PSI','-DPARLAY_SEQUENTIAL','-mcx16']
        candidates = [restored/'space-tree-lib/include', third/'space-tree-lib/include',
                      args.project/'src/third_party/space-tree-lib/include']
        include = next((p for p in candidates if (p/'psi/kd_tree.h').is_file()
                        and (p/'parlaylib/include/parlay/primitives.h').is_file()
                        and (p/'libmorton/include/libmorton/morton.h').is_file()), None)
        if include is None:
            raise FileNotFoundError('Complete pinned PSI, Parlay and libmorton headers are required')
        base += ['-I'+str(include/p) for p in
                 ('','parlaylib/include','libmorton/include')]
    else:
        raise ValueError(backend)
    return base + [str(unit/'foreign_check.cpp'),'-o',str(output)]


def execute(args, plan):
    q=args.queue
    def status(stage, **extra):
        save(q/'status.json',dict(status=stage,cpu=1,workers=1,updated_unix=time.time(),**extra))
    runtime=args.project/'results/_queue-timeout-repeats-20261124/runtime.py'
    spec=importlib.util.spec_from_file_location('dimension_runtime',runtime)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);m.ROOT=q
    original_fixture=m.fixture
    def fixture(pair):
        if pair.get('input_format')!='ESA2D01':return original_fixture(pair)
        path=q/'fixtures/d2.bin';path.parent.mkdir(exist_ok=True)
        if path.exists():return path
        with Path(pair['path']).open('rb') as source,path.open('wb') as out:
            assert source.read(8)==b'ESA2D01\0'
            n,count=struct.unpack('<QQ',source.read(16));small=min(n,2000);queries=min(count,4)
            out.write(struct.pack('<IQQ',2,small,queries));out.write(source.read(small*8))
            for i in range(queries):
                which=i*(count-1)//max(1,queries-1);source.seek(24+n*8+which*24)
                row=source.read(24);assert len(row)==24;out.write(row)
        return path
    m.fixture=fixture
    signal.signal(signal.SIGTERM,m.stop);signal.signal(signal.SIGINT,m.stop)
    while predecessors:=busy():
        status('waiting_for_existing_queues',waiting_for=predecessors,
               total_pairs=len(plan['pairs']),scheduled_final_runs=plan['scheduled_final_runs'])
        time.sleep(30)
    with (args.project/'results/_theater-controller.lock').open('a') as lock:
        while True:
            try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:time.sleep(30);continue
            if not busy():break
            fcntl.flock(lock,fcntl.LOCK_UN);time.sleep(30)
        os.sched_setaffinity(0,{1})
        for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','RAYON_NUM_THREADS','PARLAY_NUM_THREADS'):
            os.environ[key]='1'
        original_limits=m.limits
        def child_limits():
            original_limits()
            Path('/proc/self/oom_score_adj').write_text('500')
        m.limits=child_limits
        for path,expected in json.loads((q/'source-sha256.json').read_text()).items():
            assert sha(Path(path))==expected, 'Frozen source changed: '+path
        tools=args.project.parent/'SFC-Index/toolchains'
        env=dict(os.environ,RUSTUP_TOOLCHAIN='stable',RUSTFLAGS='-C target-cpu=native',
                 CARGO_HOME=str(tools/'cargo'),RUSTUP_HOME=str(tools/'rustup'))
        env['PATH']=str(tools/'cargo/bin')+':'+env.get('PATH','')
        compiler_tmp=q/'compiler-tmp'
        compiler_tmp.mkdir(exist_ok=True)
        env['TMPDIR']=str(compiler_tmp.resolve())
        (q/'bin').mkdir(exist_ok=True)
        builds={}
        diagnostics={}
        resume_path=q/'resume-builds.json'
        reusable=json.loads(resume_path.read_text()) if resume_path.exists() else {}
        for item in plan['units']:
            backend,d=item['backend'],item['dimension'];name=backend+'-d'+str(d)
            unit=q/'drivers'/name;binary=q/'bin'/name
            status('building_isolated_dispatch',unit=name,completed=len(builds),total=len(plan['units']))
            if backend=='psi_orth' and d>8:
                builds[name]=dict(status='unsupported_dimension',
                    detail='PSI orthant-tree default configuration supports dimensions 2 through 8; no constructor override permitted')
                save(q/'build-status.json',builds)
                continue
            try:
                cached=reusable.get(name,{})
                if cached.get('status')=='success' and binary.is_file() and sha(binary)==cached.get('sha256'):
                    builds[name]=dict(cached,reused_verified_binary=True)
                    if getattr(args,'validate_binary',None):args.validate_binary(binary,backend,d,m)
                    save(q/'build-status.json',builds)
                    continue
                if backend in RUST:
                    cmd=[str(tools/'cargo/bin/cargo'),'build','--release','--locked','--offline',
                         '--manifest-path',str(unit/'Cargo.toml'),'--target-dir',str(q/'target'),'-j','1']
                else:cmd=cpp_command(args,unit,backend,binary)
                save(unit/'build-command.json',dict(command=cmd,compiler_tmp=env['TMPDIR']))
                with (unit/'build.log').open('a') as log:
                    m.CHILD=subprocess.Popen(cmd,env=env,stdout=log,stderr=subprocess.STDOUT,
                                             start_new_session=True,preexec_fn=m.limits)
                    try:
                        returncode=m.CHILD.wait(timeout=3600)
                    except subprocess.TimeoutExpired:
                        os.killpg(m.CHILD.pid,signal.SIGKILL);m.CHILD.wait()
                        raise RuntimeError('Build exceeded 3600 seconds; process group stopped')
                    finally:m.CHILD=None
                if returncode:raise RuntimeError('Compiler exited '+str(returncode))
                if backend in RUST:
                    import shutil
                    shutil.copyfile(q/'target/release'/name,binary)
                    binary.chmod(0o755)
                builds[name]=dict(status='success',binary=str(binary),sha256=sha(binary))
                if getattr(args,'validate_binary',None):args.validate_binary(binary,backend,d,m)
            except Exception as exc:
                builds[name]=dict(status='build_failed',detail=repr(exc),log=str(unit/'build.log'))
            save(q/'build-status.json',builds)
        # Validate every constructor/dimension independently; retain incorrect
        # diagnostics and still measure it, as explicitly requested.
        for item in plan['units']:
            backend,d=item['backend'],item['dimension'];name=backend+'-d'+str(d)
            if builds[name]['status']!='success':continue
            algorithms=sorted({p['algorithm'] for p in plan['pairs'] if extension_backend(p['algorithm'])==backend and p['dimension']==d})
            for algorithm in algorithms:
                pair=next(p for p in plan['pairs'] if p['algorithm']==algorithm and p['dimension']==d)
                fixture=m.fixture(pair)
                result=m.run_job([str(q/'bin'/name),str(fixture),algorithm],180)
                diagnostics[algorithm+'-d'+str(d)]=result
                save(q/'correctness.json',diagnostics)
        rows=[json.loads(l) for l in (q/'jobs.jsonl').read_text().splitlines()] if (q/'jobs.jsonl').exists() else []
        done={(r['campaign'],r['algorithm'],r['case'],r['repetition']) for r in rows}
        for repetition in range(3):
            for pair in plan['pairs']:
                key=pair['campaign'],pair['algorithm'],pair['case'],repetition
                if key in done:continue
                name=extension_backend(pair['algorithm'])+'-d'+str(pair['dimension'])
                status('final',completed=len(rows),total_jobs=plan['scheduled_final_runs'],
                       algorithm=pair['algorithm'],case=pair['case'],repetition=repetition)
                if builds[name]['status']!='success':
                    result=dict(status=builds[name]['status'],detail=builds[name]['detail'],wall_seconds=0)
                else:
                    try:result=m.run_job([str(q/'bin'/name),pair['path'],pair['algorithm'],'--bench'],180)
                    except OSError as exc:result=dict(status='error',detail=repr(exc),wall_seconds=0)
                row=dict(result,**pair,phase='final',repetition=repetition,source_run=q.name,
                    adapter_version=getattr(args,'adapter_version','runner-dimensions-20261129'),cpu=1,workers=1,
                    finished_unix=time.time(),timeout_suppression=False,
                    binary_sha256=builds[name].get('sha256'),
                    correctness_admission=diagnostics.get(pair['algorithm']+'-d'+str(pair['dimension']),{}).get('status','not_checked'))
                with (q/'jobs.jsonl').open('a') as out:
                    out.write(json.dumps(row)+'\n');out.flush();os.fsync(out.fileno())
                rows.append(row);done.add(key)
        counts=dict(Counter(r['status'] for r in rows))
        status('complete_with_errors' if any(r['status'] in ('build_failed','error') for r in rows) else 'complete',
               completed=len(rows),total_jobs=plan['scheduled_final_runs'],counts=counts)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project',type=Path,required=True)
    parser.add_argument('--queue',type=Path,required=True)
    parser.add_argument('--source',type=Path,required=True)
    parser.add_argument('--prepare',action='store_true')
    args=parser.parse_args();plan=prepare(args)
    if args.prepare:
        print(json.dumps({k:v for k,v in plan.items() if k not in ('pairs','units')},indent=2));return
    try:execute(args,plan)
    except Exception as exc:
        save(args.queue/'status.json',dict(status='blocked',detail=repr(exc),updated_unix=time.time()));raise


if __name__=='__main__':main()
