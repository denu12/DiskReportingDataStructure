"""Bind independently reviewed Disk source recipes to a captured public build.

No controller candidates are accepted. Compiler/build honesty is assumed;
non-CMake flags are derived declared flags, not an invented compiler exec trace.
"""
import argparse,hashlib,importlib.util,json,os,subprocess,sys
from pathlib import Path
from functools import lru_cache

ROOT=Path(__file__).resolve().parents[1]
SUPPLEMENTAL_REQUIREMENTS={'src/third_party/esa2026/python-requirements.txt','tools/esa/requirements.txt'}
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'tools'))
from audit_startup_coverage import definitions,canonical
from disk_build_provenance import sha

def read(path):return json.loads(Path(path).read_text(encoding='utf-8-sig'))
def require(value,message):
    if not value:raise ValueError(message)
def reference(path):return dict(path=str(Path(path).resolve()),sha256=sha(path))
def checked_reference(value):
    require(sha(value['path'])==value['sha256'],'Changed captured evidence: '+value['path'])
    return read(value['path'])

def family(key):
    a=key['algorithm_variant'];p=key['backend_profile']
    if '/python/' in p:return 'python'
    if p=='disk/postgresql':return 'sql'
    if '/legacy-2d/' in p:return 'legacy'
    if '/frozen/parity/' in p:return 'parity'
    if '/frozen/ph-psi/' in p:return 'ph-psi'
    if '/runner-extension/esa_' in p:return 'rust-extensions'
    if '/runner-extension/' in p:return 'cpp-extensions'
    if '/native-rust/' in p:return 'native-rust'
    if a in ('Morton','MortonPlusCPP'):return 'selected2-cpp'
    if a in ('Morton3D','MortonPlus3D'):return 'selected3-cpp'
    if a in ('esa_sprk_RUST_EXACT','esa_sprk_RUST_EXACT_NOSIMD'):return 'selected2-sprk'
    if a=='esa_sprk_RUST_EXACT_3D':return 'selected3-sprk'
    if a=='esa_sprk_RUST_EXACT_DDIM':return 'sprk-ddim'
    if a=='esa_sprk_CHEATING_IDS_ONLY':return 'sprk-ids'
    if a.startswith('indexicon_'):return 'indexicon'
    if a in ('phtree','pgm_multidimensional','psi_kd','psi_orth','psi_spac_z','psi_spac_h') or a.startswith(('lsi_','chan_sss','stann_fr')):return 'additional'
    return 'dimensional'

def source_file(key,group):
    a=key['algorithm_variant']
    if group=='python':return 'src/runner/dimensional/python_check.py'
    if group=='sql':return 'src/runner/dimensional/postgres_check.py'
    if group=='legacy':return 'src/app/algorithms/static/adapter.hh'
    if group in ('native-rust','rust-extensions'):return 'src/runner/native-rust/main.rs'
    if group=='selected2-cpp':return 'src/runner/morton_2d_campaign.cpp'
    if group=='selected3-cpp':return 'src/runner/dimensional/'+('morton_3d' if a=='Morton3D' else 'morton_plus_3d')+'_campaign.cpp'
    if group=='selected2-sprk':return 'src/third_party/esa2026/sprk/examples/campaign.rs'
    if group=='selected3-sprk':return 'src/third_party/esa2026/sprk/examples/campaign3d.rs'
    if group=='sprk-ddim':return 'src/runner/dimensional/sprk_ddim/main.rs'
    if group=='sprk-ids':return 'src/runner/dimensional/rust/sprk_ids_main.rs'
    if group in ('parity','ph-psi'):return 'reproducibility/2026-11-22/'+('_queue-disk-adapters-parity-20261115/foreign_check.cpp' if group=='parity' else '_queue-ph-psi-2d-3d-20261115/ph_psi_followup.cpp')
    if a in ('morton_d_dim','MortonPlusDDim'):return 'src/runner/dimensional/'+('morton' if a=='morton_d_dim' else 'morton_plus_ddim')+'_campaign.cpp'
    return 'src/runner/dimensional/foreign_check.cpp'

def artifact_path(root,key,group,environment):
    """Independent reviewed location table; never an importing module's ROOT."""
    a=key['algorithm_variant'];d=key['dimension']
    if group in ('python','sql'):return Path(environment.get('PYTHON') or sys.executable).resolve()
    if group=='legacy':return root/'bin/esa2d/esa_runner'
    if group=='selected2-cpp':return root/'bin/esa2d/morton_cpp'
    if group=='selected2-sprk':return root/'bin/esa2d'/('sprk_rust_exact_nosimd' if a.endswith('NOSIMD') else 'sprk_rust_exact')
    if group=='selected3-cpp':return root/'build/dimensional'/('morton_3d_check' if a=='Morton3D' else 'morton_plus_3d_check')
    if group=='selected3-sprk':return root/'build/ddim-rust/release/sprk-adapted-3d-check'
    if group=='sprk-ddim':return root/'build/sprk-ddim/release/sprk-ddim'
    if group=='sprk-ids':return root/'build/ddim-rust/release/ddim-sprk-ids-check'
    if group=='native-rust':return root/'build/native-rust-20261123/target/release/original-range-check'
    if group in ('rust-extensions','cpp-extensions'):return root/'build/runner-extensions/bin'/((('boost' if a.startswith('boost_') else a))+'-d'+str(d))
    if group=='parity':
        name='spatialindex' if a.startswith('lsi_') else 'thst' if a.startswith('thst_') else 'indexicon_kdtree' if a.startswith('indexicon_kdtree_') else 'indexicon_quadtree' if a.startswith('indexicon_quadtree_') else 'indexicon_mxcif' if a=='indexicon_mxcif_quadtree' else a
        return root/'build/frozen-adapters/parity'/name
    if group=='ph-psi':
        name='psi' if a.startswith('psi_') else 'lsi_3d' if a.startswith('lsi_') else 'indexicon_kd_3d' if a.startswith('indexicon_kdtree_') else {'pgm_multidimensional':'pgm_3d','cgal_kd':'cgal_kd_3d'}.get(a,a)
        return root/'build/frozen-adapters/ph-psi'/name
    if a in ('morton_d_dim','MortonPlusDDim'):return root/'build/dimensional'/('morton_ddim_check' if a=='morton_d_dim' else 'morton_plus_ddim_check')
    if group=='indexicon':
        from indexicon_competitors import BACKENDS
        return root/'build/dimensional'/('check_'+BACKENDS[a])
    mapping={'ann_fr':'ann','esa_nanoflann':'nano','cgal_kd':'cgal','phtree':'phtree','pgm_multidimensional':'pgm'}
    name='boost' if a.startswith('boost_') else 'psi' if a.startswith('psi_') else 'spatialindex' if a.startswith('lsi_') else 'reporting' if a.startswith(('chan_sss','stann_fr')) else mapping.get(a,a)
    return root/'build/dimensional'/('check_'+name)

def operation_name(key,group):
    if group=='python':return 'python::brute_force_exact_distance(first_real_point,first_real_query)' if key['algorithm_variant']=='brute_force' else 'python::selected_native_constructor(first_real_point)'
    if group=='sql':return 'postgresql::GenZOrderCode_insert_and_index(first_real_point)'
    if group=='legacy':return 'legacy::Naive_query(first_real_point,first_real_query)' if key['algorithm_variant']=='naive' else 'legacy::selected_DataStructure_constructor(first_real_point)'
    return {'native-rust':'rust::selected_Query_new(first_real_point)','rust-extensions':'rust::selected_Query_new(first_real_point)',
     'selected2-cpp':'disk::selected_2d_native_constructor(first_real_point)','selected3-cpp':'disk::selected_dimensional_native_constructor(first_real_point)',
     'selected2-sprk':'rust::IntegerPointSprk_new(first_real_point)','selected3-sprk':'rust::IntegerPointSprk_new(first_real_point)',
     'sprk-ddim':'rust::Sprk_engine_new(first_real_point)','sprk-ids':'rust::Sprk_engine_new(first_real_point)',
     'parity':'disk::frozen_parity_selected_create(first_real_point)','ph-psi':'disk::frozen_ph_psi_selected_native_constructor(first_real_point)'}.get(group,
     'disk::selected_dimensional_native_constructor(first_real_point)' if key['algorithm_variant'] in ('morton_d_dim','MortonPlusDDim') else 'disk::foreign_selected_create(first_real_point)')

def generated_paths(root,group,binary):
    if group in ('parity','ph-psi'):return [root/'build/frozen-adapters'/group/'audit-sources'/(binary.name+'.cpp')]
    if group=='native-rust':base=root/'build/native-rust-20261123/driver';return [base/n for n in ('main.rs','Cargo.toml','Cargo.lock')]
    if group in ('rust-extensions','cpp-extensions'):
        base=root/'build/runner-extensions/drivers'/binary.name
        return [base/n for n in (('main.rs','Cargo.toml','Cargo.lock') if group=='rust-extensions' else ('foreign_check.cpp','additional_indexes.h'))]+([base/'kiddo.rs'] if binary.name.startswith('esa_kiddo-') else [])
    return []

@lru_cache(None)
def runtime_libraries(binary):
    p=subprocess.run(['ldd',binary],capture_output=True,text=True)
    require(p.returncode==0,'Cannot capture linked runtime: '+binary)
    result=[]
    for line in p.stdout.splitlines():
        require('not found' not in line,'Unresolved native library: '+line)
        words=line.strip().split()
        path=words[words.index('=>')+1] if '=>' in words else words[0] if words and words[0].startswith('/') else None
        if path:result.append(dict(reference(path),soname=words[0]))
    return result

def derived_flags(rule,key,environment):
    values=list(rule['declared_flags']);outer=environment.get('RUSTFLAGS');a=key['algorithm_variant'];group=family(key)
    if rule.get('rust_flags')=='fixed':values.append('RUSTFLAGS='+('-Ctarget-cpu=native' if group=='sprk-ids' else '-C target-cpu=native'))
    elif rule.get('rust_flags'):
        value=outer if outer is not None else ('-C target-cpu=native' if group=='rust-extensions' else '-Ctarget-cpu=native')
        if rule['rust_flags']=='shell-default' and not value:value='-Ctarget-cpu=native'
        values.append('RUSTFLAGS='+value)
    if group=='indexicon':
        from indexicon_competitors import BACKENDS,COMPILED_DIMS
        values+=['-D'+BACKENDS[a].upper(),'-DINDEXICON_DIMS='+','.join(map(str,COMPILED_DIMS))]
    elif group=='dimensional':
        if a in ('morton_d_dim','MortonPlusDDim'):
            values=['CMAKE_BUILD_TYPE=Release','cxx_std_20','-O3','-mavx2','CMAKE_CXX_FLAGS/environment='+str(environment.get('CXXFLAGS'))]
        else:values+=['-DBACKEND_'+('BOOST' if a.startswith('boost_') else {'ann_fr':'ANN','esa_nanoflann':'NANO','cgal_kd':'CGAL','brute_force':'BRUTE'}[a])]+(['-lgmp','-lmpfr'] if a=='cgal_kd' else [])
    elif group=='cpp-extensions':
        values+=['-ftemplate-depth=4096']
        if a.startswith('boost_'):values+=['-DBACKEND_BOOST']
        elif a=='pargeo':values+=['-DBACKEND_PARGEO','-DPARLAY_SEQUENTIAL','-mcx16']
        elif a=='pgm_multidimensional':values+=['-DBACKEND_ADDITIONAL','-DADDITIONAL_PGM','-mbmi2']
        elif a=='psi_orth':values+=['-DBACKEND_ADDITIONAL','-DADDITIONAL_PSI','-DPARLAY_SEQUENTIAL','-mcx16']
    elif group=='additional':
        if a.startswith(('chan_sss','stann_fr')):values+=['-DBACKEND_REPORTING','-ftemplate-depth=2048']
        else:values+=['-DADDITIONAL_'+('PSI' if a.startswith('psi_') else 'SPATIALINDEX' if a.startswith('lsi_') else 'PGM' if a=='pgm_multidimensional' else 'PHTREE')]
        if a.startswith('psi_'):values+=['-DPARLAY_SEQUENTIAL','-mcx16']
        if a=='pgm_multidimensional':values+=['-mbmi2']
        if a.startswith('lsi_'):values+=['-lspatialindex']
    elif group in ('parity','ph-psi'):
        if group=='ph-psi':macro='FOLLOWUP_'+('PSI' if a.startswith('psi_') else 'LSI' if a.startswith('lsi_') else 'INDEXICON' if a.startswith('indexicon_') else {'phtree':'PH','pgm_multidimensional':'PGM','cgal_kd':'CGAL'}[a]);values+=['-D'+macro]
        elif a.startswith('indexicon_'):values+=['-DBACKEND_INDEXICON','-DINDEXICON_DISK_TRAVERSAL','-DINDEXICON_DIMS=2','-DINDEXICON_'+('KDTREE' if 'kdtree_' in a else 'QUADTREE' if 'quadtree_' in a and a!='indexicon_mxcif_quadtree' else 'MXCIF')]
        elif a.startswith('lsi_') or a=='pgm_multidimensional':values+=['-DBACKEND_ADDITIONAL','-DADDITIONAL_'+('SPATIALINDEX' if a.startswith('lsi_') else 'PGM')]
        else:values+=['-DBACKEND_'+({'cgal_kd':'EXACT_CGAL_2D','cgal_rt':'CGAL_RANGE','pam':'STREAM_PAM','pargeo':'EXACT_PARGEO'}.get(a,'THST'))]
        if a.startswith('psi_') or a in ('pam','pargeo'):values+=['-DPARLAY_SEQUENTIAL','-mcx16','-mbmi2']
        if a=='pgm_multidimensional':values+=['-mbmi2']
        if a.startswith('lsi_'):values+=['-lspatialindex']
        if a.startswith('cgal_'):values+=['-frounding-math','-lgmp','-lmpfr']
    if key['algorithm_variant']=='esa_sprk_RUST_EXACT_NOSIMD':values.append('--features=compiler-only')
    return list(dict.fromkeys(s.replace('{D}',str(key['dimension'])).replace('{ALGORITHM}',key['algorithm_variant']) for s in values))

@lru_cache(None)
def python_identity(interpreter,root,algorithm):
    # Imports identify installed code; no synthetic points or index constructor
    # are used to invent a native event.
    code=r'''
import sys,hashlib,json,importlib,importlib.metadata
from pathlib import Path
import numpy
a=sys.argv[1];selected=None
if a in ('esa_sklearn_kd','esa_sklearn_ball'):
 import sklearn.neighbors
 selected=getattr(sklearn.neighbors,'KDTree' if a.endswith('_kd') else 'BallTree')
elif a=='esa_snn':
 import snnpy
 selected=snnpy.build_snn_model
names={'sklearn.neighbors._kd_tree','sklearn.neighbors._ball_tree','snnpy','snnpy.snnpy','scipy.linalg._fblas','scipy.linalg._flapack','numpy._core._multiarray_umath'}
def file(path):
 p=Path(path).resolve()
 with p.open('rb') as f:h=hashlib.file_digest(f,'sha256').hexdigest()
 return dict(path=str(p),sha256=h)
files=[file(sys.modules[n].__file__) for n in sorted(names&set(sys.modules)) if getattr(sys.modules[n],'__file__',None)]
for name in ('numpy','scipy','scikit-learn'):
 if {'scikit-learn':'sklearn'}.get(name,name) not in sys.modules:continue
 dist=importlib.metadata.distribution(name)
 files.extend(file(dist.locate_file(p)) for p in dist.files or [] if str(p).endswith(('.dist-info/RECORD','.dist-info/METADATA','.dist-info/WHEEL')))
identity=dict(constructor='snnpy.build_snn_model') if a=='esa_snn' else dict(module=selected.__module__,qualname=selected.__qualname__) if selected else None
print(json.dumps(dict(files=files,selected_native_type=identity)))
'''
    env=dict(os.environ,PYTHONPATH=str(Path(root)/'src/third_party/esa2026')+os.pathsep+os.environ.get('PYTHONPATH',''))
    env.pop('DRR_STARTUP_CONTEXT',None)
    return json.loads(subprocess.check_output([interpreter,'-c',code,algorithm],env=env,text=True))

def bind(root,square,report,catalogue,supplemental_source_capture=None):
    require(catalogue.get('schema')=='reviewed-disk-startup-sources-v1' and catalogue.get('reviewed_source') is True,'Unreviewed source catalogue')
    record_path=report/'non-cmake-build-provenance.json';record=read(record_path)
    require(record.get('fresh_outputs') is True and not record.get('changed_preexisting_sources') and not record.get('tracked_status_after'),'Build was not fresh/source-stable')
    require(not record.get('changed_companion_sources') and not record.get('changed_configuration_files'),'Companion source/external build configuration changed during build')
    configuration_files=record.get('configuration_files',[])
    for evidence in configuration_files:require(sha(evidence['path'])==evidence['sha256'],'External build configuration changed after build')
    require(Path(record['root']).resolve()==root,'Captured source root differs')
    require(record['producer']['sha256']==catalogue['capture_producer_sha256']==sha(root/record['producer']['path']),'Capture producer changed/unreviewed')
    before=checked_reference(record['source_before']);after=checked_reference(record['source_after'])
    supplemental_records=[];extra_before={};extra_after={}
    if supplemental_source_capture is not None:
        extra=read(supplemental_source_capture)
        require(extra.get('returncode')==0,'Supplemental source capture did not complete successfully')
        require(extra.get('root') and Path(extra['root']).resolve()==root,'Supplemental capture source root differs')
        observed=checked_reference(extra['observed_capture'])
        require(all(observed.get(k)==extra.get(k) for k in ('returncode','public_build_summary','source_before','source_after')),'Supplemental descriptor differs from the original observed capture')
        summary_ref=extra.get('public_build_summary',{})
        require(summary_ref.get('sha256')==record['build_summary']['sha256'] and Path(summary_ref.get('path','')).resolve()==Path(record['build_summary']['path']).resolve(),'Supplemental source capture belongs to another build')
        checked_reference(summary_ref)
        extra_before=checked_reference(extra['source_before'])['disk'];extra_after=checked_reference(extra['source_after'])['disk']
        for snapshot in (before,after,extra_before,extra_after):
            require(snapshot.get('commit')==record['source_revision'] and not (snapshot.get('tracked_status') or '').strip(),'Supplemental capture source revision/status differs')
        for path,fingerprint in extra_before['files'].items():require(extra_after['files'].get(path)==fingerprint,'Supplemental source changed during build: '+path)
        for path,fingerprint in extra_after['files'].items():
            source=(root/path).resolve();require(source.is_relative_to(root),'Supplemental source escapes captured root')
            require(sha(source)==fingerprint,'Supplemental source changed after build: '+path)
        supplemental_records=[reference(supplemental_source_capture),extra['observed_capture'],extra['source_before'],extra['source_after'],summary_ref]
    environment=checked_reference(record['environment'])['environment']
    generated=checked_reference(record['generated_sources']);artifacts=checked_reference(record['artifacts'])
    captured_libraries=checked_reference(record['runtime_libraries'])
    summary=checked_reference(record['build_summary']);steps={s['name']:s for s in summary['steps']}
    for path,fingerprint in catalogue['source_fingerprints'].items():
        # A separate, immutable actual-build capture may fill omissions only;
        # it may never overwrite a mismatching public source fingerprint.
        after_hash=after['files'].get(path,extra_after.get('files',{}).get(path) if path in SUPPLEMENTAL_REQUIREMENTS else None)
        before_hash=before['files'].get(path,extra_before.get('files',{}).get(path) if path in SUPPLEMENTAL_REQUIREMENTS else None)
        require(sha(root/path)==fingerprint and after_hash==fingerprint,'Reviewed source/recipe changed: '+path)
        require(before_hash==fingerprint,'Reviewed source not present at build start: '+path)
    for path,fingerprint in before['files'].items():require(after['files'].get(path)==fingerprint,'Source changed during build: '+path)
    for path,fingerprint in after['files'].items():require(sha(root/path)==fingerprint,'Captured source/dependency changed after build: '+path)
    if record.get('companion_after'):
        companion=checked_reference(record['companion_after'])
        if record.get('companion_before'):
            old_companion=checked_reference(record['companion_before'])
            for path,fingerprint in old_companion['files'].items():require(companion['files'].get(path)==fingerprint,'Companion source changed during build: '+path)
        for path,fingerprint in companion['files'].items():require(sha(square/path)==fingerprint,'Companion source/dependency changed after build: '+path)
    for path,fingerprint in generated.items():require(sha(root/path)==fingerprint,'Captured generated source changed after build: '+path)
    roots={};missing=[]
    for pair in definitions(root,square):
        key=pair['key']
        if key['geometry']!='disk':continue
        identity=canonical([key[k] for k in ('geometry','algorithm_variant','dimension','backend_profile')])
        if identity in roots:require(roots[identity]['backend_parameters']==key['backend_parameters'],'Multiple backend parameter variants need explicit source review')
        else:roots[identity]=key
    operations=[]
    for identity,key in sorted(roots.items()):
        try:
            a=key['algorithm_variant'];group=family(key);rule=catalogue['families'][group]
            require(key['backend_parameters']==catalogue.get('backend_parameters'),'Backend parameters have no independently reviewed constructor choice')
            require(a!='brute_force' or group=='python','Only the reviewed Python brute-force route executes the first real predicate')
            require(a in catalogue['constructors'],'No reviewed constructor: '+a)
            step=steps[rule['step']];require(step.get('returncode')==0,'Relevant build step did not pass: '+rule['step'])
            binary=artifact_path(root,key,group,environment).resolve();require(str(binary) in artifacts and sha(binary)==artifacts[str(binary)],'No current captured artifact: '+str(binary))
            implementation=source_file(key,group);require(implementation in catalogue['source_fingerprints'],'Implementation is unreviewed: '+implementation)
            gens=generated_paths(root,group,binary)
            for path in gens:require(generated.get(path.relative_to(root).as_posix())==sha(path),'Generated driver absent/changed: '+str(path))
            recipe_files=[root/p for p in rule['recipes']]
            parameter_paths=[root/p for p in rule['sources']]+[root/implementation]
            records=[reference(record_path),record['source_before'],record['source_after'],record['environment'],record['generated_sources'],record['artifacts'],record['build_summary']]+supplemental_records
            if step.get('log'):
                log=record.get('step_logs',{}).get(rule['step'])
                require(log and Path(log['path']).resolve()==Path(step['log']).resolve() and sha(log['path'])==log['sha256'],'Missing/changed captured build-step log')
                records.append(log)
            constructor=catalogue['constructors'][a]
            if isinstance(constructor,dict):constructor=constructor.get(group,constructor.get('default'))
            require(constructor,'No reviewed constructor for source family: '+a+'/'+group)
            defaults=dict(dimension=key['dimension'],constructor=constructor.replace('{D}',str(key['dimension'])),source_family=group,
              real_input='first actual record through unchanged production conversion',remaining_options='upstream defaults at captured source/dependency identity')
            libraries=captured_libraries.get(str(binary))
            require(isinstance(libraries,list),'No captured linked-runtime identity: '+str(binary))
            for library in libraries:require('error' not in library and sha(library['path'])==library['sha256'],'Changed/unavailable captured linked runtime')
            provenance=dict(returncode=0,command=step['command'],cwd=step['cwd'],source_revision=record['source_revision'],
             flag_scope='derived declared flags from the successful pinned recipe and captured environment; not an exec trace',
             build_records=records,recipes=[reference(p) for p in recipe_files],generated_sources=[reference(p) for p in gens],
             artifacts=[reference(binary)],dependencies=configuration_files+[dict(path=l['path'],sha256=l['sha256']) for l in libraries])
            runtime_files=[];native_type=None;dynamic_files=[]
            if group=='legacy':
                path=root/'bin/esa2d/libsfc_esa2026.so'
                require(str(path.resolve()) in artifacts and sha(path)==artifacts[str(path.resolve())],'Uncaptured legacy dynamic FFI artifact')
                dynamic_files=[reference(path)];provenance['dependencies']+=dynamic_files
            if group=='python':
                # Resolving a venv symlink is correct for ELF identity, but
                # invoking that resolved path would lose its installed SDK.
                interpreter=environment.get('PYTHON') or sys.executable
                require(Path(interpreter).resolve()==binary,'Selected Python command differs from captured artifact')
                identity=python_identity(str(interpreter),str(root),a);runtime_files=identity['files'];native_type=identity['selected_native_type']
                provenance['dependencies']+=runtime_files
            if group=='sql':
                home=root/'toolchains/postgresql-18.4'
                sql_files=list((root/'src/third_party/psql-refine-z-range/src').glob('*.sql'))
                required=[home/'bin/postgres',home/'bin/pg_ctl',home/'bin/initdb',home/'lib/libpq.so',home/'lib/plpgsql.so']
                for path in required:require(str(path.resolve()) in artifacts and sha(path)==artifacts[str(path.resolve())],'Uncaptured PostgreSQL native artifact')
                provenance['dependencies']+=[reference(p) for p in required+sql_files]
                runtime_files=[reference(home/'lib/libpq.so')]
            operations.append(dict(geometry='disk',algorithm_variant=a,dimension=key['dimension'],backend_profile=key['backend_profile'],
              backend_parameters=key['backend_parameters'],reviewed_real_operation=True,name=operation_name(key,group),
              implementation_source=implementation,implementation_source_sha256=sha(root/implementation),binary_sha256=sha(binary),
              native_default_parameters=defaults,parameter_sources=[reference(p) for p in dict.fromkeys(parameter_paths)],
              build_flags=derived_flags(rule,key,environment),build_provenance=provenance,runtime_libraries=libraries,
              required_runtime_files=runtime_files,required_native_type=native_type,
              allowed_dynamic_backend_files=dynamic_files,
              supplemental_requirement_paths=[p for p in sorted(SUPPLEMENTAL_REQUIREMENTS) if p in catalogue['source_fingerprints'] and (p not in before['files'] or p not in after['files'])] if supplemental_records else [],
              source_review_id=catalogue['review_id'],scope='partial actual first-operation startup only'))
        except (ValueError,KeyError,OSError) as error:missing.append(dict(key=key,status='unbound',reason=str(error)))
    return operations,missing

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--disk',type=Path,default=ROOT);p.add_argument('--square',type=Path,required=True)
    p.add_argument('--build-report',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--catalogue',type=Path,default=ROOT/'config/reviewed-disk-startup-sources.json');p.add_argument('--include-square',action='store_true')
    p.add_argument('--supplemental-source-capture',type=Path,help='Optional independently recorded successful build capture filling omitted source-map entries; never rewrites the original public capture')
    args=p.parse_args();root=args.disk.resolve();square=args.square.resolve();report=args.build_report.resolve()
    try:
        operations,missing=bind(root,square,report,read(args.catalogue),args.supplemental_source_capture)
        if args.include_square:
            from bind_reviewed_operations import bind as square_bind
            operations+=square_bind(read(root/'config/reviewed-startup-sources.json'),[read(report/'square-build-receipt.json')],{'square':square},root)
    except (ValueError,KeyError,OSError,TypeError) as error:p.exit(2,'Refused Disk binding: '+str(error)+'\n')
    args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(operations,indent=2)+'\n')
    args.output.with_suffix('.missing.json').write_text(json.dumps(missing,indent=2)+'\n')
    print(json.dumps(dict(bound_routes=len(operations),unbound_disk_routes=len(missing),output=str(args.output))))
    return int(bool(missing))

if __name__=='__main__':raise SystemExit(main())
