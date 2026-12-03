"""Honest source/recipe/environment/artifact capture around the public build.

No compiler exec trace is invented. Non-CMake flags are derived from the exact
successful frozen recipes and recorded environment. No benchmark is launched.
"""
import hashlib,json,os,subprocess,sys
from pathlib import Path

SOURCE_SUFFIXES={'.py','.sh','.cpp','.cc','.c','.cxx','.h','.hpp','.hh','.hxx','.ipp','.tpp','.tcc','.cuh','.rs','.bzl','.bazel','.cmake','.toml','.lock','.sql','.inc','.in','.json','.txt','.pyx','.s','.S'}
ENVIRONMENT_KEYS=('PATH','CC','CXX','CFLAGS','CXXFLAGS','CPPFLAGS','LDFLAGS','RUSTFLAGS','CARGO_HOME','CARGO_TARGET_DIR',
 'RUSTUP_HOME','RUSTUP_TOOLCHAIN','PYTHON','PYO3_PYTHON','BAZEL','BAZEL_OUTPUT_ROOT','BAZEL_EXTRA_RC','BUILD_JOBS','OFFLINE',
 'PAM_SOURCE','PAM_PARLAY_INCLUDE','LD_LIBRARY_PATH','LD_PRELOAD','DRR_POSTGRES_HOME','OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','RAYON_NUM_THREADS','PARLAY_NUM_THREADS')

def sha(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()

def save(path,value):
    path=Path(path);path.write_text(json.dumps(value,indent=2)+'\n')
    return dict(path=str(path.resolve()),sha256=sha(path))

def walk(directory):
    for folder,names,files in os.walk(directory,followlinks=False):
        names[:]=[n for n in names if n not in {'.git','__pycache__','target','CMakeFiles','incremental','deps'} and not (Path(folder)/n).is_symlink()]
        for name in files:
            path=Path(folder)/name
            if not path.is_symlink() and path.is_file():yield path

def source_snapshot(root):
    root=Path(root).resolve();files={}
    for name in ('src','tools','config','reproducibility'):
        for path in walk(root/name):
            if (path.suffix in SOURCE_SUFFIXES and not (name=='reproducibility' and path.suffix=='.json')) or path.name in {'BUILD','CMakeLists.txt','.bazelrc'}:files[path.relative_to(root).as_posix()]=sha(path)
    for name in ('CMakeLists.txt','reproduce.py','run_benchmark.py','.gitmodules'):
        path=root/name
        if path.is_file():files[name]=sha(path)
    def git(*args):
        if not (root/'.git').exists():return None
        top=subprocess.run(['git','-C',str(root),'rev-parse','--show-toplevel'],capture_output=True,text=True)
        if top.returncode or Path(top.stdout.strip()).resolve()!=root:return None
        p=subprocess.run(['git','-C',str(root),*args],capture_output=True,text=True)
        return p.stdout.strip() if p.returncode==0 else None
    return dict(root=str(root),commit=git('rev-parse','HEAD'),tracked_status=git('status','--porcelain','--untracked-files=no'),
                submodules=git('submodule','status','--recursive'),files=files)

def generated_sources(root):
    root=Path(root);return {p.relative_to(root).as_posix():sha(p) for p in walk(root/'build')
       if p.suffix in {'.cpp','.cc','.c','.cxx','.h','.hpp','.hh','.hxx','.ipp','.tpp','.tcc','.cuh','.rs','.sql','.patch'} or p.name in {'Cargo.toml','Cargo.lock','compile_commands.json','CMakeCache.txt'}}

def artifact_files(root,inventory):
    root=Path(root);result={}
    for row in inventory.get('units',[]):
        command=row.get('command_template') or []
        if command and Path(command[0]).is_file():result[str(Path(command[0]).resolve())]=sha(command[0])
    for directory in (root/'bin',root/'toolchains',root/'build'):
        for path in walk(directory):
            with path.open('rb') as stream:header=stream.read(18)
            # ET_REL object files are compiler intermediates, not launched or
            # dynamically loaded artifacts. Keep ET_EXEC and ET_DYN only.
            if len(header)>=18 and header[:4]==b'\x7fELF':
                order='little' if header[5]==1 else 'big'
                if int.from_bytes(header[16:18],order) in {2,3}:result[str(path.resolve())]=sha(path)
    return result

def linked_files(artifacts,env):
    result={}
    for binary in artifacts:
        p=subprocess.run(['ldd',binary],env=env,capture_output=True,text=True)
        if p.returncode:
            if 'not a dynamic executable' in p.stdout+p.stderr or 'statically linked' in p.stdout+p.stderr:result[binary]=[];continue
            result[binary]=dict(error=p.stdout+p.stderr);continue
        libraries=[]
        for line in p.stdout.splitlines():
            if 'not found' in line:libraries.append(dict(error=line));continue
            words=line.split();path=words[words.index('=>')+1] if '=>' in words else words[0] if words and words[0].startswith('/') else None
            if path:libraries.append(dict(path=str(Path(path).resolve()),sha256=sha(path),soname=words[0]))
        result[binary]=libraries
    return result

def begin(root,square,report,env):
    root=Path(root).resolve();square=Path(square).resolve();report=Path(report).resolve()
    before=source_snapshot(root)
    keys=set(ENVIRONMENT_KEYS)|{'CARGO_ENCODED_RUSTFLAGS','RUSTC_WRAPPER','AR','AS','LD','NM','MAKEFLAGS','CPATH','CPLUS_INCLUDE_PATH','LIBRARY_PATH','SOURCE_DATE_EPOCH'}
    keys.update(k for k in env if k.startswith(('CARGO_','RUST','PYO3_','CMAKE_','BAZEL','PAM_','PKG_CONFIG_'))or k.endswith('FLAGS'))
    environment={k:('[redacted authentication setting]' if any(s in k for s in ('TOKEN','PASSWORD','SECRET','CREDENTIAL','AUTH')) else env.get(k))for k in sorted(keys)}
    versions={}
    for name,command in [('python',[sys.executable,'--version']),('gcc',['gcc','--version']),('g++',['g++','--version']),
                         ('cargo',['cargo','--version']),('rustc',['rustc','--version']),('cmake',['cmake','--version']),
                         ('packages',[sys.executable,'-m','pip','freeze']),('bazel',['bazel','--version']),
                         ('system_dependencies',['dpkg-query','-W','libboost-dev','libcgal-dev','libspatialindex-dev','libgmp-dev','libmpfr-dev'])]:
        try:
            p=subprocess.run(command,env=env,capture_output=True,text=True)
            versions[name]=dict(command=command,returncode=p.returncode,stdout=p.stdout,stderr=p.stderr)
        except OSError as error:versions[name]=dict(command=command,error=str(error))
    external={key:env.get(key) for key in ('CARGO_TARGET_DIR','BAZEL_OUTPUT_ROOT')}
    # Relative external destinations depend on each recipe's working directory;
    # do not certify them as fresh by inspecting an unrelated current cwd.
    prior_external={k:v for k,v in external.items() if v and (not Path(v).is_absolute()or Path(v).exists() and (not Path(v).is_dir() or any(Path(v).iterdir())))}
    prior_project={geometry:[str(repo/name)for name in ('build','bin','toolchains')if (repo/name).exists()]
                   for geometry,repo in [('disk',root),('square',square)]}
    fresh=not any(prior_project.values()) and not prior_external
    companion_before=source_snapshot(square)
    config_paths=[Path(v)for v in [env.get('BAZEL_EXTRA_RC')]if v]
    if config_paths and (not config_paths[0].is_absolute()or not config_paths[0].is_file()):
        raise ValueError('Build capture requires an existing absolute BAZEL_EXTRA_RC file')
    if env.get('CARGO_HOME'):config_paths += [Path(env['CARGO_HOME'])/n for n in ('config','config.toml')]
    configuration_files=[dict(path=str(p.resolve()),sha256=sha(p))for p in config_paths if p.is_file()]
    return dict(root=root,square=square,report=report,before=before,fresh=fresh,env=dict(env),prior_external=prior_external,
        prior_project=prior_project,companion_before=companion_before,configuration_files=configuration_files,
        before_ref=save(report/'disk-source-before.json',before),
        companion_before_ref=save(report/'companion-source-before.json',companion_before),
        environment_ref=save(report/'disk-build-environment.json',dict(environment=environment,versions=versions,
          configuration_files=configuration_files,
          flag_scope='CMake compiler argv is separately captured. Other flags are declared by frozen successful recipes, not an exec trace.')))

def finish(capture,summary,inventory):
    root=capture['root'];report=capture['report'];after=source_snapshot(root)
    changed=[p for p,h in capture['before']['files'].items() if after['files'].get(p)!=h]
    companion_after=source_snapshot(capture['square'])
    changed_companion=[p for p,h in capture['companion_before']['files'].items() if companion_after['files'].get(p)!=h]
    changed_configuration=[r['path']for r in capture['configuration_files']if not Path(r['path']).is_file()or sha(r['path'])!=r['sha256']]
    # Newly initialized pinned dependencies are expected; pre-existing code may
    # not change while it is being compiled.
    producer=Path(__file__).resolve()
    artifacts=artifact_files(root,inventory)
    runtime_env=dict(capture['env'],LD_LIBRARY_PATH=str(root/'bin/lib')+':'+capture['env'].get('LD_LIBRARY_PATH',''))
    record=dict(schema=1,producer=dict(path='tools/disk_build_provenance.py',sha256=sha(producer)),
        root=str(root),square=str(capture['square']),fresh_outputs=capture['fresh'],prior_external_outputs=capture['prior_external'],prior_project_outputs=capture['prior_project'],
        source_revision=after['commit'] or 'expanded-source-archive',changed_preexisting_sources=changed,
        changed_companion_sources=changed_companion,
        configuration_files=capture['configuration_files'],changed_configuration_files=changed_configuration,
        tracked_status_after=after['tracked_status'],source_before=capture['before_ref'],
        companion_before=capture['companion_before_ref'],companion_after=save(report/'companion-source-after.json',companion_after),
        source_after=save(report/'disk-source-after.json',after),environment=capture['environment_ref'],
        generated_sources=save(report/'disk-generated-sources.json',generated_sources(root)),
        artifacts=save(report/'disk-artifacts.json',artifacts),runtime_libraries=save(report/'disk-runtime-libraries.json',linked_files(artifacts,runtime_env)),
        build_summary=dict(path=str(report/'build.json'),sha256=sha(report/'build.json')),
        step_logs={s['name']:dict(path=str(Path(s['log']).resolve()),sha256=sha(s['log'])) for s in summary['steps'] if s.get('log') and Path(s['log']).is_file()},
        scope='Actual public build steps plus immutable source/recipe/generated-source/artifact identities; honest compiler/build trust.')
    save(report/'non-cmake-build-provenance.json',record)
    return record
