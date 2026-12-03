"""Build the extra dimensional dispatches without scheduling measurements."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess

from build_native_rust import prepare as prepare_native
from repair_runner_dimensions import ALGORITHMS, cpp_command, cpp_sources, rust_source, sha
from runner_dimensions import extension_backend, extension_dimensions
from repair_kiddo_f64 import promote_driver

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--algorithms',nargs='+',choices=ALGORITHMS,default=list(ALGORITHMS))
    parser.add_argument('--dimensions',nargs='+',type=int)
    parser.add_argument('--offline',action='store_true',default=os.environ.get('OFFLINE')=='1')
    args=parser.parse_args()
    stage=ROOT/'build/runner-extensions';stage.mkdir(parents=True,exist_ok=True)
    (stage/'bin').mkdir(exist_ok=True)
    prepare_native(ROOT/'src/runner/native-rust/main.rs',stage/'native-source',ROOT)
    native=(stage/'native-source/main.rs').read_text()
    manifest=(stage/'native-source/Cargo.toml').read_text()
    lock=(stage/'native-source/Cargo.lock').read_text()
    original=(ROOT/'src/runner/dimensional/foreign_check.cpp').read_text()
    header=(ROOT/'src/runner/dimensional/additional_indexes.h').read_text()
    args.project=ROOT;args.dependencies=ROOT;args.source=ROOT/'tools'
    units=sorted({(extension_backend(a),d) for a in args.algorithms for d in extension_dimensions(a)
                  if args.dimensions is None or d in args.dimensions})
    results={}
    for backend,d in units:
        name=backend+'-d'+str(d);unit=stage/'drivers'/name;unit.mkdir(parents=True,exist_ok=True)
        binary=stage/'bin'/name
        try:
            if backend.startswith('esa_'):
                text=rust_source(native,backend,d)
                if backend=='esa_kiddo':
                    text=promote_driver(text,ROOT/'reproducibility/2026-11-22/original-native/src/third_party/esa2026-workloads/src/kiddo.rs',unit/'kiddo.rs')
                (unit/'main.rs').write_text(text)
                (unit/'Cargo.toml').write_text(manifest.replace('name = "original-range-check"','name = "'+name+'"'))
                (unit/'Cargo.lock').write_text(lock.replace('name = "original-range-check"','name = "'+name+'"'))
                cmd=['cargo','build','--release','--locked','--manifest-path',str(unit/'Cargo.toml'),
                     '--target-dir',str(stage/'target'),'-j','1']
                if args.offline:cmd.append('--offline')
            else:
                cpp,hpp=cpp_sources(original,header,backend,d)
                cpp=cpp.replace('#include \"../startup_audit.hpp\"','#include \"'+str(ROOT/'src/runner/startup_audit.hpp')+'\"')
                (unit/'foreign_check.cpp').write_text(cpp);(unit/'additional_indexes.h').write_text(hpp)
                cmd=cpp_command(args,unit,backend,binary)
            env=dict(os.environ,RUSTFLAGS=os.environ.get('RUSTFLAGS','-C target-cpu=native'))
            compiler_tmp=stage/'compiler-tmp';compiler_tmp.mkdir(exist_ok=True)
            env['TMPDIR']=str(compiler_tmp.resolve())
            with (unit/'build.log').open('w') as log:
                subprocess.run(cmd,env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
            if backend.startswith('esa_'):
                shutil.copyfile(stage/'target/release'/name,binary);binary.chmod(0o755)
            results[name]=dict(status='success',sha256=sha(binary))
        except Exception as exc:
            results[name]=dict(status='build_failed',detail=repr(exc),log=str(unit/'build.log'))
        (stage/'build-status.json').write_text(json.dumps(results,indent=2)+'\n')
        print(name,results[name]['status'],flush=True)
    if any(r['status']!='success' for r in results.values()):raise SystemExit(1)


if __name__=='__main__':main()
