"""One public command for builds, real-input startup, and complete paper runs.

No benchmarks run without the explicit `run --execute` action. Preparation and
archived-result regeneration are separate, documented operations.
"""
import argparse, json, os
from pathlib import Path
import subprocess, sys
ROOT=Path(__file__).resolve().parent

def run_campaigns(square, label, cpu):
    """Record failures and continue the complete requested production schedule."""
    folder=ROOT/'results';folder.mkdir(exist_ok=True)
    receipt=folder/(label+'-campaign-outcomes.json')
    if receipt.exists():raise ValueError('Run campaign-outcomes label already exists')
    catalog=json.loads((square/'campaigns/index.json').read_text())
    commands=[('disk', theater, ROOT, [sys.executable,str(ROOT/'run_theater.py'),theater,'--run',label+'-'+theater,'--cpu',str(cpu),'--backend','systemd','--execute'])
              for theater in ('static','static-3d','small','d-dim')]
    commands.extend(('square', campaign['id'], square,
        [sys.executable,str(square/'run_benchmark.py'),'--campaign',campaign['id'],'--run',label+'-square','--execute','--cpu',str(cpu),'--backend','systemd','--repetitions','3'])
        for campaign in catalog['campaigns'] if not campaign.get('supplementary'))
    rows=[]
    for geometry,campaign,cwd,command in commands:
        row=dict(geometry=geometry,campaign=campaign,command=command)
        try:row['returncode']=subprocess.run(command,cwd=cwd,check=False).returncode
        except OSError as exc:row.update(returncode=None,error=str(exc))
        rows.append(row)
        receipt.write_text(json.dumps(dict(status='running',campaigns=rows),indent=2)+'\n')
    passed=all(row['returncode']==0 for row in rows)
    receipt.write_text(json.dumps(dict(status='complete',passed=passed,campaigns=rows),indent=2)+'\n')
    return int(not passed)

def build(args):
    report=args.report_dir.resolve()
    if report.exists():raise ValueError('Use a fresh build report directory')
    report.mkdir(parents=True)
    env=dict(os.environ,BUILD_JOBS='2',PYTHON=sys.executable,PYO3_PYTHON=sys.executable)
    env.update(PAM_SOURCE=str(args.square/'src/third_party/rectangle/PAM'),PAM_PARLAY_INCLUDE=str(args.square/'src/third_party/rectangle/parlaylib/include'))
    for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','RAYON_NUM_THREADS','PARLAY_NUM_THREADS'):env[key]='1'
    sys.path.insert(0,str(ROOT/'tools'))
    from disk_build_provenance import begin as begin_capture,finish as finish_capture
    capture=begin_capture(ROOT,args.square,report,env)
    steps=[('square-submodules',args.square,['git','submodule','update','--init','--recursive']),
           ('disk-submodules',ROOT,['git','submodule','update','--init','--recursive']),
           ('square-configure',args.square,['cmake','-S','.','-B','build','-DCMAKE_BUILD_TYPE=Release','-DBUILD_TESTING=ON','-DCMAKE_EXPORT_COMPILE_COMMANDS=ON']),
           ('square-build',args.square,[sys.executable,str(ROOT/'tools/build_receipts.py'),'--root',str(args.square),'--build',str(args.square/'build'),'--clean-first','--jobs','2','--output',str(report/'square-build-receipt.json')]),
           ('disk-base',ROOT,['bash','tools/build_arch.sh']),
           ('disk-dimensional',ROOT,[sys.executable,'tools/build_ddim.py','--core-only']),
           ('disk-indexicon',ROOT,[sys.executable,'tools/build_indexicon.py']),
           ('disk-sprk-ddim',ROOT,[sys.executable,'tools/build_sprk_ddim.py']),
           ('disk-native-rust',ROOT,[sys.executable,'tools/build_native_rust.py']),
           ('disk-selected3d',ROOT,['bash','tools/build_selected_3d.sh']),
           ('disk-frozen-parity',ROOT,[sys.executable,'tools/build_frozen_adapters.py','--profile','parity','--square',str(args.square),'--algorithms','cgal_rt','cgal_kd','thst','pam','pargeo','spatialindex','pgm_multidimensional','indexicon_kdtree','indexicon_quadtree','indexicon_mxcif']),
           ('disk-frozen-ph-psi',ROOT,[sys.executable,'tools/build_frozen_adapters.py','--profile','ph-psi','--square',str(args.square),'--algorithms','phtree','psi','pgm_3d','lsi_3d','cgal_kd_3d','indexicon_kd_3d']),
           ('disk-postgresql',ROOT,[sys.executable,'tools/build_postgresql.py','--jobs','2']),
           ('disk-runner-extensions',ROOT,[sys.executable,'tools/build_runner_extensions.py'])]
    sys.path.insert(0,str(ROOT/'tools'));from source_checkout import git_checkout,source_identity
    results=[]
    for name,cwd,command in steps:
        print('Building '+name,flush=True)
        if name.endswith('-submodules') and not git_checkout(cwd):
            geometry='square' if name.startswith('square-') else 'disk'
            try:
                from bootstrap_archive_dependencies import bootstrap
                restored=bootstrap(cwd,manifest=cwd/'config/archive-dependencies.json')
                identity=source_identity(cwd,geometry)
                results.append(dict(name=name,command=None,cwd=str(cwd),returncode=0,status='archive_dependencies_verified',archive_dependencies=restored,source_identity=identity))
            except (ValueError,OSError) as exc:results.append(dict(name=name,command=None,cwd=str(cwd),returncode=1,error=str(exc)))
            continue
        log=report/(name+'.log')
        try:
            with log.open('w') as stream:code=subprocess.run(command,cwd=cwd,env=env,stdout=stream,stderr=subprocess.STDOUT).returncode
            row=dict(name=name,command=command,cwd=str(cwd),returncode=code,log=str(log))
        except OSError as exc:row=dict(name=name,command=command,cwd=str(cwd),returncode=None,error=str(exc),log=str(log))
        results.append(row);(report/'build.json').write_text(json.dumps(dict(status='running',steps=results,passed=False),indent=2)+'\n')
    sys.path.insert(0,str(ROOT/'tools'))
    from startup_audit import square_roster
    expected=set(v[0] for v in square_roster(args.square).values())
    missing=[str(args.square/'build'/('square_'+v)) for v in sorted(expected) if not (args.square/'build'/('square_'+v)).is_file()]
    from build_inventory import inventory
    native_inventory=inventory(args.square)
    (report/'native-inventory.json').write_text(json.dumps(native_inventory,indent=2)+'\n')
    summary=dict(status='complete',native_inventory='native-inventory.json',missing_native_executable_units=native_inventory['missing_executable_units'],missing_startup_hook_units=native_inventory['missing_hook_units'],steps=results,missing_square_executables=missing,passed=all(r['returncode']==0 for r in results) and not missing and not native_inventory['missing_executable_units'],source_revisions={str(p):source_identity(p,g) for p,g in ((ROOT,'disk'),(args.square,'square'))},dependency_cache_environment={k:env.get(k) for k in ('CARGO_HOME','CARGO_TARGET_DIR','RUSTUP_HOME','BAZEL_OUTPUT_ROOT','BAZEL_EXTRA_RC','RUSTFLAGS','PYO3_PYTHON')})
    (report/'build.json').write_text(json.dumps(summary,indent=2)+'\n')
    finish_capture(capture,summary,native_inventory)
    print(json.dumps(summary));return int(not summary['passed'])

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='action',required=True)
    b=sub.add_parser('build');b.add_argument('--square',type=Path,required=True);b.add_argument('--report-dir',type=Path,required=True)
    plan=sub.add_parser('plan');plan.add_argument('--square',type=Path,required=True);plan.add_argument('--report-dir',type=Path,required=True)
    st=sub.add_parser('startup',add_help=False);st.add_argument('args',nargs=argparse.REMAINDER)
    r=sub.add_parser('run');r.add_argument('--square',type=Path,required=True);r.add_argument('--run',required=True);r.add_argument('--cpu',type=int,default=1);r.add_argument('--execute',action='store_true',required=True);r.add_argument('--data-root',type=Path);r.add_argument('--square-data-root',type=Path)
    # Let the dedicated startup parser own its options, preserving one front door.
    if len(sys.argv)>1 and sys.argv[1]=='startup':
        sys.path.insert(0,str(ROOT/'tools'));from startup_audit import main as startup
        return startup(sys.argv[2:])
    a=p.parse_args()
    if a.action=='build':a.square=a.square.resolve();return build(a)
    if a.action=='plan':
        from types import SimpleNamespace
        from collections import Counter
        sys.path.insert(0,str(ROOT/'tools'));from startup_audit import inputs,canonical
        a.square=a.square.resolve()
        rows=list(inputs(SimpleNamespace(square=a.square,data_root=ROOT/'data',square_data_root=a.square/'data',geometry=None,campaign=None,case=None,algorithm=None)))
        if a.report_dir.exists():raise ValueError('Use a fresh plan directory')
        a.report_dir.mkdir(parents=True)
        with (a.report_dir/'pairs.jsonl').open('w') as stream:
            for key,instance,root,data,sq in rows:stream.write(canonical(dict(key=key,repetitions=[0,1,2],n=instance['n'],queries=instance['queries'],input_sha256=instance.get('input_sha256')))+'\n')
        summary=dict(pairs=len(rows),scheduled_slots=3*len(rows),by_geometry=dict(Counter(k['geometry'] for k,*_ in rows)),source='campaign definitions plus source capability policy; no executable availability filtering')
        (a.report_dir/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary));return 0
    if hasattr(os,'geteuid') and os.geteuid()==0:raise ValueError('Run full production experiments as an ordinary user; PostgreSQL refuses root')
    if not __import__('re').fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*',a.run):raise ValueError('Unsafe run label')
    # Bind external prepared campaign directories explicitly; never replace any data.
    bindings=[]
    for repo,data in [(ROOT,a.data_root),(a.square.resolve(),a.square_data_root)]:
        if data is None:continue
        data=data.resolve();destination=repo/'data';destination.mkdir(exist_ok=True)
        for campaign in json.loads((repo/'campaigns/index.json').read_text())['campaigns']:
            if campaign.get('supplementary'):continue
            source=data/campaign['id'];target=destination/campaign['id']
            if not (source/'campaign.json').is_file():raise ValueError('Missing prepared manifest: '+str(source))
            if target.exists() or target.is_symlink():
                if target.resolve()!=source.resolve():raise ValueError('Refusing to replace different existing campaign data: '+str(target))
            else:target.symlink_to(source,target_is_directory=True)
            bindings.append(dict(link=str(target),source=str(source),manifest_sha256=__import__('hashlib').sha256((source/'campaign.json').read_bytes()).hexdigest()))
    if bindings:
        folder=ROOT/'results';folder.mkdir(exist_ok=True);receipt=folder/(a.run+'-input-bindings.json')
        if receipt.exists():raise ValueError('Run input-binding label already exists')
        receipt.write_text(json.dumps(bindings,indent=2)+'\n')
    return run_campaigns(a.square.resolve(),a.run,a.cpu)

if __name__=='__main__':
    try:raise SystemExit(main())
    except (ValueError,OSError) as exc:raise SystemExit(str(exc))
