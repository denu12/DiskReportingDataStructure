"""Real-input partial-startup audit; no measurement or generated fixture inputs.

The independent coverage verifier is intentionally a separate command/module.
Native hooks consume the first real record and construct/insert through the
selected implementation. This is not a full-build, query, or correctness test.
"""
import argparse, ast, collections, functools, hashlib, importlib.util, json, os
from pathlib import Path
import re, secrets, signal, struct, subprocess, sys, tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'tools'))
import run_benchmark as runner

def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'))

def observed_launch_identity(receipt):
    payload=dict(command=receipt.get('command'),input_sha256=receipt.get('input_evidence',{}).get('sha256'),
        key={k:v for k,v in receipt.get('key',{}).items() if k!='repetition'},operation=receipt.get('operation'),
        runtime_environment=receipt.get('runtime_environment',{}),
        constructor_parameters=receipt.get('native_receipt',{}).get('constructor_parameters',{}),
        loaded_backend_files=receipt.get('loaded_backend_files',[]))
    return hashlib.sha256(canonical(payload).encode()).hexdigest()
def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
@functools.lru_cache(None)
def digest(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def backend_profile(g,a,d,sq):
    if g=='square':return 'square/'+sq[a][0]
    if a in {'esa_kiddo','esa_nabo'}:return 'disk/runner-extension/'+a
    if a in {'esa_neighbourhood','esa_vptree','esa_orthtree','esa_grid','esa_snn_rust'}:return ('disk/runner-extension/' if d>32 else 'disk/native-rust/')+a
    if a in {'esa_snn','esa_sklearn_kd','esa_sklearn_ball','brute_force'}:return 'disk/python/'+a
    if a=='postgres_zrange':return 'disk/postgresql'
    if a in {'Morton','MortonPlusCPP','esa_sprk_RUST_EXACT','esa_sprk_RUST_EXACT_NOSIMD'}:return 'disk/selected-2d/'+a
    if a in {'morton_d_dim','MortonPlusDDim','Morton3D','MortonPlus3D','esa_sprk_RUST_EXACT_3D','esa_sprk_RUST_EXACT_DDIM','esa_sprk_CHEATING_IDS_ONLY'}:return 'disk/selected-dimensional/'+a
    if d==2 and a in {'boost_lin','boost_quad','boost_star','naive','pkd'}:return 'disk/legacy-2d/'+a
    if d==2 and a in {'phtree','psi_kd','psi_orth','psi_spac_h','psi_spac_z'}:return 'disk/frozen/ph-psi/'+a
    if d==2 and (a.startswith(('lsi_','indexicon_kdtree_')) or a in {'pgm_multidimensional','cgal_rt','cgal_kd','thst_quad','thst_rtree','pam','pargeo','indexicon_quadtree_pseudo_median','indexicon_quadtree_longest_axis','indexicon_mxcif_quadtree'}):return 'disk/frozen/parity/'+a
    if d==3 and (a.startswith(('lsi_','indexicon_kdtree_','psi_')) or a in {'phtree','pgm_multidimensional','cgal_kd'}):return 'disk/frozen/ph-psi/'+a
    if a=='pargeo' and d>=3 or d>32 and a in {'boost_lin','boost_quad','boost_star','pgm_multidimensional'}:return 'disk/runner-extension/'+a
    return 'disk/dimensional/'+a

def square_roster(root):
    tree=ast.parse((root/'run_theater.py').read_text())
    return ast.literal_eval(next(n.value for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='BACKENDS' for t in n.targets)))

@functools.lru_cache(None)
def disk_roster(campaign,dimension):return runner.algorithms(dimension,campaign)

def inputs(args):
    sq=square_roster(args.square)
    for geometry,root,data in [('disk',ROOT,args.data_root),('square',args.square,args.square_data_root)]:
        if args.geometry and geometry!=args.geometry:continue
        for i in read(root/'campaigns/instances.json'):
            if i.get('supplementary') or i['campaign']=='dynamic-circles':continue
            if args.campaign and i['campaign']!=args.campaign:continue
            if args.case and i['case']!=args.case:continue
            d=i['dimension'];campaign=i['campaign']
            specpath=root/'campaigns'/campaign/('generation.json' if geometry=='disk' else 'disk-definition.json')
            spec=read(specpath);params={}
            if geometry=='disk':
                for a in spec['algorithms']:
                    if isinstance(a,dict):params[a['name']]={k:v for k,v in a.items() if k!='name'}
                names=disk_roster(campaign,d)
            else:names=[a for a,(_,dims) in sq.items() if d in dims]
            for a in names:
                if args.algorithm and a!=args.algorithm:continue
                match=re.fullmatch(r'seed-(\d+)',i['input_instance'])
                seed=i.get('seed',int(match[1]) if match else None)
                seedparams={k:v for src in [i.get('upstream_metadata') or {},i.get('parameters',{}).get('graph_generation') or {}] for k,v in src.items() if 'seed' in k.lower()}
                key=dict(geometry=geometry,campaign=campaign,suite=i['suite'],configuration=i['parameter_configuration'],input_instance=i['input_instance'],case=i['case'],seed=seed,seed_parameters=seedparams,dimension=d,algorithm_variant=a,backend_profile=backend_profile(geometry,a,d,sq),backend_parameters=params.get(a) or {'configuration':'declared_native_defaults'})
                yield key,i,root,data,sq

def certify(key,instance,data,cache):
    manifest_path=data/key['campaign']/'campaign.json'
    manifest=read(manifest_path)
    entries=manifest['cases'];entry=next(c for c in entries if c['id']==key['case']) if isinstance(entries,list) else entries[key['case']]
    path=(manifest_path.parent/entry['path']).resolve();st=path.stat()
    stamp=(st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns)
    cert=cache.get(str(path))
    if cert is None or tuple(cert[k] for k in ('device','inode','size','mtime_ns'))!=stamp:
        with path.open('rb') as f:
            prefix=f.read(8)
            if prefix==b'SQUARE1\0':d,n,q=struct.unpack('<IQQ',f.read(20))
            elif prefix==b'ESA2D01\0':d=2;n,q=struct.unpack('<QQ',f.read(16))
            else:f.seek(0);d,n,q=struct.unpack('<IQQ',f.read(20))
            first=f.read(4*d)
            if not n or len(first)!=4*d:raise ValueError('Startup requires one actual nonempty point record')
            f.seek(0);sha=hashlib.file_digest(f,'sha256').hexdigest()
            after=os.fstat(f.fileno())
            if (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns)!=stamp:raise ValueError('Input changed during certificate digest')
        cert=dict(path=str(path),sha256=sha,device=st.st_dev,inode=st.st_ino,size=st.st_size,mtime_ns=st.st_mtime_ns,first_record_sha256=hashlib.sha256(first).hexdigest(),dimension=d,n=n,queries=q,digest_scope='entire_original_file',verified=True)
        cache[str(path)]=cert
    for expected in [instance.get('input_sha256'),entry.get('sha256',entry.get('conversion',{}).get('sha256'))]:
        if expected and cert['sha256']!=expected:raise ValueError('Original input checksum mismatch: '+str(path))
    if (cert['dimension'],cert['n'],cert['queries'])!=(key['dimension'],instance['n'],instance['queries']):raise ValueError('Original input shape differs from expected instance')
    return dict(cert,geometry=key['geometry'],campaign=key['campaign'],case=key['case'])

def source_for(key,cmd,root):
    g,a,d=key['geometry'],key['algorithm_variant'],key['dimension'];profile=key['backend_profile']
    if g=='square':
        family=profile.split('/')[-1]
        rel='src/square/'+('indexicon_backends.hpp' if family.startswith('indexicon_') else 'rectangle_backends.hpp' if family in {'pam','pargeo','pkd'} else 'other_backends.hpp' if family in {'cgal','psi','pgm','spatialindex','thst','nanoflann'} else 'main.cpp')
    elif '/legacy-2d/' in profile:rel='src/app/algorithms/static/adapter.hh'
    elif '/python/' in profile:rel='src/runner/dimensional/python_check.py'
    elif profile=='disk/postgresql':rel='src/runner/dimensional/postgres_check.py'
    elif '/native-rust/' in profile or '/runner-extension/esa_' in profile:rel='src/runner/native-rust/main.rs'
    elif '/selected-2d/' in profile and a.startswith('esa_sprk'):rel='src/third_party/esa2026/sprk/examples/campaign.rs'
    elif a=='esa_sprk_RUST_EXACT_3D':rel='src/third_party/esa2026/sprk/examples/campaign3d.rs'
    elif a=='esa_sprk_RUST_EXACT_DDIM':rel='src/runner/dimensional/sprk_ddim/main.rs'
    elif a=='esa_sprk_CHEATING_IDS_ONLY':rel='src/runner/dimensional/rust/sprk_ids_main.rs'
    elif '/selected-2d/' in profile and a in {'Morton','MortonPlusCPP'}:rel='src/runner/morton_2d_campaign.cpp'
    elif '/selected-dimensional/' in profile and a in {'Morton3D','MortonPlus3D','MortonPlusDDim','morton_d_dim'}:
        rel='src/runner/dimensional/'+{'Morton3D':'morton_3d','MortonPlus3D':'morton_plus_3d','MortonPlusDDim':'morton_plus_ddim','morton_d_dim':'morton'}[a]+'_campaign.cpp'
    elif '/frozen/' in profile:
        rel='reproducibility/2026-11-22/'+('_queue-ph-psi-2d-3d-20261115/ph_psi_followup.cpp' if '/ph-psi/' in profile else '_queue-disk-adapters-parity-20261115/foreign_check.cpp')
    elif '/dimensional/' in profile or '/runner-extension/' in profile:rel='src/runner/dimensional/foreign_check.cpp'
    else:raise ValueError('No reviewed startup hook source mapping for '+profile)
    return rel,digest(root/rel)

def build_flags(key,root,cmd):
    if key['geometry']=='square':
        path=root/'build/compile_commands.json'
        if path.is_file():
            target=Path(cmd[0]).name+'.dir/'
            entries=read(path)
            matching=[' '.join(e.get('arguments') or __import__('shlex').split(e['command'])) for e in entries if target in e.get('command','')]
            if matching:return matching
    profile=key['backend_profile'];a=key['algorithm_variant']
    if a in {'Morton','MortonPlusCPP','Morton3D','MortonPlus3D'}:
        return ['-std=c++20','-O3','-march=native','-mavx512f','-mbmi2','-DNDEBUG']
    if '/native-rust/' in profile or '/runner-extension/esa_' in profile or a.startswith('esa_sprk'):
        return ['cargo build --release --locked','RUSTFLAGS=-Ctarget-cpu=native']+(['--features compiler-only'] if a=='esa_sprk_RUST_EXACT_NOSIMD' else [])
    if '/python/' in profile or profile=='disk/postgresql':return ['interpreter='+str(Path(cmd[0]).resolve()),'no native compiler flag override by startup']
    scripts=['tools/build_arch.sh','tools/build_selected_2d.sh','tools/build_selected_3d.sh','tools/build_frozen_adapters.py','tools/build_ddim.py','tools/build_native_rust.py','tools/build_runner_extensions.py']
    return [dict(source=p,sha256=digest(root/p)) for p in scripts if (root/p).is_file()]

def apply_reviewed_operation(key,operation,spec,root,command):
    """Use independently reviewed build metadata, never candidate self-approval.

    Controller labels are only guesses for non-CMake builds. A different actual
    flag account requires a successful referenced build record, recipe/generated
    inputs and matching actual artifact, all checked against current bytes.
    Honest compiler/build provenance is an explicit trust assumption.
    """
    if not spec.get('reviewed_real_operation'):
        raise ValueError('Operation specification is not independently reviewed')
    for field in ('geometry','algorithm_variant','dimension','backend_profile','backend_parameters'):
        if spec.get(field)!=key.get(field):raise ValueError('Reviewed operation dispatch differs: '+field)
    for field in ('name','implementation_source','implementation_source_sha256','binary_sha256'):
        if operation.get(field)!=spec.get(field):raise ValueError('Reviewed operation spec disagrees with actual source/build/native event: '+field)
    def check(evidence):
        path=Path(evidence['path']);path=path if path.is_absolute() else root/path
        with path.open('rb') as stream:current=hashlib.file_digest(stream,'sha256').hexdigest()
        if current!=evidence.get('sha256'):raise ValueError('Reviewed source/build provenance changed: '+str(path))
        return path.resolve()
    check(dict(path=spec['implementation_source'],sha256=spec['implementation_source_sha256']))
    check(dict(path=command[0],sha256=spec['binary_sha256']))
    if not spec.get('parameter_sources'):raise ValueError('Reviewed constructor/default sources are absent')
    for evidence in spec['parameter_sources']:check(evidence)
    guessed=operation.get('build_flags')
    actual=spec.get('build_flags')
    if not actual:raise ValueError('Reviewed build flags are absent')
    provenance=spec.get('build_provenance')
    if guessed!=actual and not provenance:raise ValueError('Actual flags differ without referenced reviewed build provenance')
    if provenance:
        if provenance.get('returncode')!=0 or not provenance.get('command') or not provenance.get('cwd') or not provenance.get('source_revision'):
            raise ValueError('Reviewed successful build command/source identity is absent')
        for field in ('build_records','recipes','generated_sources','artifacts'):
            if field not in provenance or not isinstance(provenance[field],list):raise ValueError('Reviewed build provenance missing '+field)
        if not provenance['build_records'] or not provenance['recipes'] or not provenance['artifacts']:
            raise ValueError('Reviewed build record/recipe/artifact is absent')
        for field in ('build_records','recipes','generated_sources','artifacts','dependencies'):
            for evidence in provenance.get(field,[]):check(evidence)
        executable=Path(command[0]).resolve()
        if not any((Path(e['path']) if Path(e['path']).is_absolute() else root/e['path']).resolve()==executable and e['sha256']==spec['binary_sha256'] for e in provenance['artifacts']):
            raise ValueError('Reviewed build does not bind the actual launched artifact')
    def observed_files(value):
        if isinstance(value,dict):
            if 'path' in value and 'sha256' in value:yield (str(Path(value['path']).resolve()),value['sha256'])
            for child in value.values():yield from observed_files(child)
        elif isinstance(value,list):
            for child in value:yield from observed_files(child)
    loaded=set(observed_files(operation.get('loaded_runtime_identity',{})))
    allowed_dynamic={(str(check(e)),e['sha256']) for e in spec.get('allowed_dynamic_backend_files',[])}
    for path,fingerprint in observed_files(operation.get('loaded_backend_files',[])):
        if (path,fingerprint) not in allowed_dynamic:raise ValueError('Actual dlopen backend lacks reviewed build identity: '+path)
    for evidence in spec.get('required_runtime_files',[]):
        path=check(evidence)
        if (str(path),evidence['sha256']) not in loaded:raise ValueError('Reviewed native runtime was not actually loaded: '+str(path))
    if spec.get('required_native_type'):
        actual_type=operation.get('selected_native_type') or {}
        if any(actual_type.get(k)!=v for k,v in spec['required_native_type'].items()):raise ValueError('Constructed native type differs from source review')
    result=dict(operation,build_flags=actual,native_default_parameters=spec['native_default_parameters'])
    result['controller_build_labels']=guessed
    if provenance:result['reviewed_build_provenance_sha256']=hashlib.sha256(canonical(provenance).encode()).hexdigest()
    return result

@functools.lru_cache(None)
def resolved_libraries(executable,library_path,preload):
    runtime_env=dict(os.environ,LD_LIBRARY_PATH=library_path,LD_PRELOAD=preload)
    process=subprocess.run(['ldd',executable],env=runtime_env,text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    if process.returncode:
        if 'not a dynamic executable' in process.stdout+process.stderr:return []
        raise ValueError('Cannot resolve native runtime libraries: '+process.stderr)
    rows=[]
    for line in process.stdout.splitlines():
        parts=line.strip().split()
        if 'not found' in line:raise ValueError('Missing native runtime library: '+line)
        if '=>' in parts:
            index=parts.index('=>');name=parts[0];path=Path(parts[index+1])
        elif parts and parts[0].startswith('/'):path=Path(parts[0]);name=path.name
        else:continue
        path=path.resolve(strict=True);st=path.stat()
        rows.append(dict(path=str(path),sha256=digest(path),soname=name,device=st.st_dev,inode=st.st_ino,size=st.st_size,mtime_ns=st.st_mtime_ns))
    return rows

@functools.lru_cache(None)
def hook_present(binary):
    return b'DRR_STARTUP_CONTEXT' in Path(binary).read_bytes()

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--square',type=Path,required=True);p.add_argument('--data-root',type=Path,default=ROOT/'data');p.add_argument('--square-data-root',type=Path)
    p.add_argument('--report-dir',type=Path,required=True);p.add_argument('--geometry',choices=['disk','square']);p.add_argument('--campaign');p.add_argument('--case');p.add_argument('--algorithm')
    p.add_argument('--operation-specs',type=Path,help='Independently reviewed per-build operation metadata; never changes native execution')
    p.add_argument('--share-identical-repetitions',action='store_true',help='One successful native event may cover identical repetition keys explicitly; default launches every repetition')
    p.add_argument('--certificate-cache',type=Path,help='Reuse whole-file certificates only while FD identity remains unchanged')
    p.add_argument('--repetitions',type=int,default=3);p.add_argument('--timeout',type=float,default=30);p.add_argument('--cpu',type=int,default=1);p.add_argument('--limit-pairs',type=int);p.add_argument('--challenge')
    args=p.parse_args(argv);args.square=args.square.resolve();args.data_root=args.data_root.resolve();args.square_data_root=(args.square_data_root or args.square/'data').resolve()
    if sys.platform!='linux':p.error('Real input startup requires Linux/WSL')
    if args.repetitions<1 or args.timeout<=0:p.error('Positive repetitions and timeout required')
    if args.report_dir.exists():p.error('Use a fresh report directory')
    args.report_dir.mkdir(parents=True);nonce=args.challenge or secrets.token_hex(24)
    cache=read(args.certificate_cache) if args.certificate_cache and args.certificate_cache.is_file() else {}
    reviewed={canonical([r['geometry'],r['algorithm_variant'],r['dimension'],r['backend_profile']]):r for r in read(args.operation_specs)} if args.operation_specs else {}
    certificates={};ops={};counts=collections.Counter();pairs=0;actual_processes=0;observed_records=0;shared_pairs=0
    env=dict(os.environ)
    for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','RAYON_NUM_THREADS','PARLAY_NUM_THREADS','OMP_THREAD_LIMIT'):env[k]='1'
    env['PYTHONPATH']=str(ROOT/'src/third_party/esa2026')+os.pathsep+env.get('PYTHONPATH','');env['LD_LIBRARY_PATH']=str(ROOT/'bin/lib')+os.pathsep+env.get('LD_LIBRARY_PATH','');env['SFC_ESA_LIBRARY']=str(ROOT/'bin/esa2d/libsfc_esa2026.so')
    (args.report_dir/'challenge.json').write_text(canonical({'challenge':nonce})+'\n')
    def limits():
        os.setsid();os.sched_setaffinity(0,{args.cpu})
        import resource
        resource.setrlimit(resource.RLIMIT_AS,(4*1024**3,4*1024**3))
    with (args.report_dir/'receipts.jsonl').open('w',buffering=1) as output:
        for basekey,instance,root,data,sq in inputs(args):
            if args.limit_pairs is not None and pairs>=args.limit_pairs:break
            pairs+=1
            try:
                cert=certify(basekey,instance,data,cache);certificates[canonical([basekey['geometry'],basekey['campaign'],basekey['case']])]=cert
                cachefile=args.certificate_cache or args.report_dir/'certificate-cache.json';cachefile.parent.mkdir(parents=True,exist_ok=True);cachefile.write_text(canonical(cache)+'\n')
                with tempfile.TemporaryDirectory(prefix='drr-startup-') as tmp:
                    cmd=runner.command(basekey['algorithm_variant'],basekey['dimension'],Path(cert['path']),Path(tmp),ROOT/'build',True,startup=True) if basekey['geometry']=='disk' else [str(root/'build'/('square_'+sq[basekey['algorithm_variant']][0])),cert['path'],basekey['algorithm_variant'],'--bench']
                    if not Path(cmd[0]).is_file():raise FileNotFoundError('Missing selected executable: '+cmd[0])
                    if not (hook_present(cmd[0]) or len(cmd)>1 and cmd[1].endswith(('python_check.py','postgres_check.py')) and 'native_audit.Probe' in Path(cmd[1]).read_text()):raise ValueError('Selected executable has no startup hook; refusing timed work: '+cmd[0])
                    rel,sourcehash=source_for(basekey,cmd,root);binarysha=digest(cmd[0])
                    for rep in range(args.repetitions):
                        key=dict(basekey,repetition=rep);context=dict(nonce=nonce,key=key,certificate=cert)
                        childenv=dict(env,DRR_STARTUP_CONTEXT=canonical(context),DRR_STARTUP_DEV=str(cert['device']),DRR_STARTUP_INO=str(cert['inode']),DRR_STARTUP_SIZE=str(cert['size']),DRR_STARTUP_MTIME_NS=str(cert['mtime_ns']))
                        libraries=resolved_libraries(cmd[0],childenv.get('LD_LIBRARY_PATH',''),childenv.get('LD_PRELOAD',''))
                        record=dict(key=key,challenge=nonce,command=cmd,status='error',runtime_libraries=libraries,runtime_environment={k:childenv.get(k,'') for k in ('LD_LIBRARY_PATH','LD_PRELOAD')})
                        launchcmd=(['setpriv','--reuid=65534','--regid=65534','--clear-groups',*cmd] if key['algorithm_variant']=='postgres_zrange' and os.geteuid()==0 else cmd)
                        unit=None
                        if key['algorithm_variant']=='postgres_zrange':
                            # PostgreSQL may daemonize into another session. A transient
                            # service owns its complete cgroup, including timeout cleanup.
                            unit='drr-startup-'+secrets.token_hex(8)
                            forwarded=[k+'='+v for k,v in childenv.items() if k.startswith('DRR_STARTUP_') or k in {'PATH','PYTHONPATH','LD_LIBRARY_PATH','SFC_ESA_LIBRARY'} or k.endswith('_NUM_THREADS') or k=='OMP_THREAD_LIMIT']
                            launchcmd=['systemd-run','--user','--quiet','--wait','--pipe','--collect','--unit='+unit,'-p','CPUAffinity='+str(args.cpu),'-p','MemoryMax=4G','-p','MemorySwapMax=0','-p','KillMode=control-group','-p','TimeoutStopSec=2','-p','RuntimeMaxSec='+str(args.timeout),'/usr/bin/env',*forwarded,*launchcmd]
                        record['launch_command']=launchcmd
                        process=subprocess.Popen(launchcmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,env=childenv,preexec_fn=limits)
                        actual_processes+=1
                        try:out,err=process.communicate(timeout=args.timeout)
                        except subprocess.TimeoutExpired:
                            if unit:
                                try:subprocess.run(['systemctl','--user','stop',unit],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=5)
                                except (OSError,subprocess.TimeoutExpired):pass
                            try:os.killpg(process.pid,signal.SIGKILL)
                            except ProcessLookupError:pass
                            out,err=process.communicate();record['timed_out']=True
                        record.update(returncode=process.returncode,stderr_tail=err[-2000:])
                        try:
                            native=json.loads(out);record['native_receipt']=native
                            # dlopen backends are not necessarily in the ELF's
                            # ldd closure. Bind the actual symbol-owner identity
                            # reported inside the native process, not just env.
                            for loaded in native.get('loaded_backend_files',[]):
                                library=Path(loaded['path']);st=library.stat()
                                if (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns)!=(loaded['device'],loaded['inode'],loaded['size'],loaded['mtime_ns']):raise ValueError('Actual loaded backend identity changed')
                                with library.open('rb') as loaded_stream:loaded_sha=hashlib.file_digest(loaded_stream,'sha256').hexdigest()
                                record.setdefault('loaded_backend_files',[]).append(dict(loaded,sha256=loaded_sha))
                            for library in libraries:
                                st=Path(library['path']).stat()
                                if (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns)!=(library['device'],library['inode'],library['size'],library['mtime_ns']):raise ValueError('Native runtime library changed during startup')
                            expectedstat={'dev':cert['device'],'ino':cert['inode'],'size':cert['size'],'mtime_ns':cert['mtime_ns']}
                            good=process.returncode==0 and not record.get('timed_out') and native.get('status')=='startup_complete' and native.get('phase')=='first_actual_operation' and native.get('context')==context and native.get('input_stat')==expectedstat and native.get('algorithm')==key['algorithm_variant'] and native.get('dimension')==key['dimension'] and native.get('declared_n')==instance['n'] and native.get('declared_queries')==instance['queries'] and native.get('consumed_records',0)>=1 and hashlib.sha256(bytes.fromhex(native['first_record_hex'])).hexdigest()==cert['first_record_sha256']
                            if any(k.endswith('_seconds') for k in native):good=False
                            record['status']='startup_complete' if good else 'invalid_native_receipt'
                            record['input_evidence']=dict(cert,consumed_records=native.get('consumed_records',0),proof_scope='real_record_from_original_fd')
                            from startup_parameters import parameters
                            native_defaults=parameters(key)
                            flags=build_flags(key,root,cmd)
                            operation=dict(runtime_libraries=libraries,native_default_parameters=native_defaults,build_flags=flags,name=native.get('operation'),implementation_source=rel,implementation_source_sha256=sourcehash,binary_sha256=binarysha,phase=native.get('phase'),consumed_real_record=good,backend_parameters=key['backend_parameters'])
                            operation['loaded_backend_files']=record.get('loaded_backend_files',[])
                            if '/python/' in key['backend_profile'] or key['backend_profile']=='disk/postgresql':
                                operation['loaded_runtime_identity']=native.get('loaded_runtime_identity',{})
                                operation['selected_native_type']=native.get('selected_native_type')
                            spec=reviewed.get(canonical([key['geometry'],key['algorithm_variant'],key['dimension'],key['backend_profile']]))
                            if spec:
                                operation=apply_reviewed_operation(key,operation,spec,root,cmd)
                                record['reviewed_operation_spec_sha256']=digest(args.operation_specs)
                            if '/python/' in key['backend_profile'] or key['backend_profile']=='disk/postgresql':
                                operation['loaded_runtime_identity']=native.get('loaded_runtime_identity',{})
                            record['operation']=operation
                            if args.share_identical_repetitions and rep==0 and record['status']=='startup_complete':
                                # cmd is resolved before the repetition loop.
                                # Native drivers use repetition only in the
                                # printed audit context, never backend dispatch.
                                repetitions=list(range(args.repetitions))
                                record['equivalence']=dict(basis='same_input_executable_argv_dispatch',
                                    covered_repetitions=repetitions,
                                    covered_keys=[dict(basekey,repetition=r) for r in repetitions],
                                    launch_identity_sha256=observed_launch_identity(record))
                            ops[canonical([key['geometry'],key['algorithm_variant'],key['backend_profile'],key['dimension']])]=dict(operation,geometry=key['geometry'],algorithm_variant=key['algorithm_variant'],backend_profile=key['backend_profile'],dimension=key['dimension'],reviewed_real_operation=False,parameter_sources=[dict(path=rel,sha256=sourcehash)],review_required='Independently inspect concrete constructor/default arguments and compiled flags before signoff')
                        except (ValueError,TypeError,KeyError) as exc:record['status']='invalid_native_receipt';record['detail']='Invalid native JSON/identity: '+str(exc);record['stdout_tail']=out[-2000:]
                        weight=len(record['equivalence']['covered_repetitions']) if 'equivalence' in record and record['status']=='startup_complete' else 1
                        counts[record['status']]+=weight;observed_records+=1;output.write(canonical(record)+'\n')
                        if 'equivalence' in record and record['status']=='startup_complete':shared_pairs+=1;break
            except (OSError,ValueError,StopIteration,KeyError) as exc:
                for rep in range(args.repetitions):
                    record=dict(key=dict(basekey,repetition=rep),challenge=nonce,status='unavailable',returncode=None,detail=str(exc));counts['unavailable']+=1;observed_records+=1;output.write(canonical(record)+'\n')
            if pairs%100==0:print(canonical(dict(pairs=pairs,outcomes=counts)),flush=True)
    (args.report_dir/'certificates.json').write_text(json.dumps(list(certificates.values()),indent=2)+'\n');(args.report_dir/'operation-candidates.json').write_text(json.dumps(list(ops.values()),indent=2)+'\n')
    summary=dict(pairs=pairs,slots=sum(counts.values()),outcomes=counts,actual_processes=actual_processes,observed_records=observed_records,covered_slots=counts['startup_complete'],shared_pairs=shared_pairs,passed=bool(pairs) and counts['startup_complete']==pairs*args.repetitions,scope='partial_first_real_record_only',challenge=nonce,complete_definition_scope=args.repetitions==3 and not any([args.geometry,args.campaign,args.case,args.algorithm,args.limit_pairs]),independent_operation_review='required separately; candidates are not signed coverage')
    (args.report_dir/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(canonical(summary));return int(not summary['passed'])

if __name__=='__main__':raise SystemExit(main())
