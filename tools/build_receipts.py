"""Compile a fresh CMake tree and bind outputs to unchanged compiler/header bytes.

This records a trusted-compiler build, not a security or timing attestation.
Configure CMake with CMAKE_EXPORT_COMPILE_COMMANDS=ON before invoking it.
"""
import argparse,hashlib,json,os
from pathlib import Path
import shlex,subprocess,time

def digest(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()

def dependency_paths(argv,cwd):
    args=[];skip=False
    for token in argv:
        if skip:skip=False;continue
        if token in ('-o','-MF','-MT','-MQ'):skip=True;continue
        if token in ('-c','-MD','-MMD','-MP'):continue
        args.append(token)
    process=subprocess.run([*args,'-M'],cwd=cwd,check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    text=process.stdout.replace('\\\n',' ')
    if ':' not in text:raise ValueError('Compiler emitted no dependency rule')
    paths=[]
    for value in shlex.split(text.split(':',1)[1]):
        path=Path(value);path=path if path.is_absolute() else Path(cwd)/path
        paths.append(path.resolve(strict=True))
    return sorted(set(paths))

def snapshot(paths):return {str(p):digest(p) for p in paths}

def runtime_libraries(binary):
    process=subprocess.run(['ldd',str(binary)],check=True,text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    libraries=[]
    for line in process.stdout.splitlines():
        parts=line.strip().split()
        if 'not found' in line:raise ValueError('Unresolved linked runtime dependency: '+line)
        if '=>' in parts:
            index=parts.index('=>');soname=parts[0];path=Path(parts[index+1])
        elif parts and parts[0].startswith('/'):
            path=Path(parts[0]);soname=path.name
        else:continue
        path=path.resolve(strict=True)
        libraries.append(dict(path=str(path),sha256=digest(path),soname=soname))
    return libraries

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,required=True);parser.add_argument('--build',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--target',nargs='+',help='Optional explicit native targets; clean-first also removes other build outputs')
    parser.add_argument('--clean-first',action='store_true',required=True);parser.add_argument('--jobs',type=int,default=2)
    args=parser.parse_args(argv);root=args.root.resolve();build=args.build.resolve();output=args.output.resolve()
    if not 1<=args.jobs<=2:parser.error('One or two build CPUs required')
    if output.exists():parser.error('Use a fresh build receipt path')
    commands=json.loads((build/'compile_commands.json').read_text());units=[];paths=set();compilers={}
    for entry in commands:
        command=entry.get('arguments') or shlex.split(entry['command']);cwd=Path(entry['directory']).resolve()
        marker=next((x for x in command if 'CMakeFiles/' in x and '.dir/' in x),None)
        if marker is None:raise ValueError('No native CMake target in compile command')
        target=marker.split('CMakeFiles/',1)[1].split('.dir/',1)[0]
        if args.target and target not in args.target:continue
        compiler=Path(command[0]).resolve();compilers[str(compiler)]=dict(path=str(compiler),sha256=digest(compiler),version=subprocess.check_output([str(compiler),'--version'],text=True))
        dependencies=dependency_paths(command,cwd);paths.update(dependencies)
        source=Path(entry['file']).resolve();paths.add(source)
        units.append(dict(target=target,argv=command,source=str(source),output=next((command[i+1] for i,x in enumerate(command[:-1]) if x=='-o'),None),cwd=str(cwd),dependency_paths=list(map(str,dependencies))))
    if not units:raise ValueError('No requested compiler targets')
    if args.target and set(args.target)!={u['target'] for u in units}:raise ValueError('Unknown requested compiler target')
    paths.update([root/'CMakeLists.txt',build/'compile_commands.json',build/'CMakeCache.txt',Path(__file__).resolve()])
    paths.update((root/'cmake').rglob('*.cmake'))
    before=snapshot(sorted(paths));start=time.time_ns();command=['cmake','--build',str(build),'--clean-first','-j'+str(args.jobs)]
    if args.target:command+=['--target',*args.target]
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.with_suffix('.log').open('w') as stream:returncode=subprocess.run(command,cwd=root,stdout=stream,stderr=subprocess.STDOUT).returncode
    finish=time.time_ns();after=snapshot(sorted(paths));changed=[p for p in before if before[p]!=after[p]]
    sources={str(Path(p).relative_to(root)):sha for p,sha in before.items() if Path(p).is_relative_to(root)}
    dependencies=before.copy()
    changed_compilers=[p for p,info in compilers.items() if digest(p)!=info['sha256']]
    changed+=changed_compilers
    artifacts=[]
    for target in sorted({u['target'] for u in units}):
        path=build/target
        if path.is_file():artifacts.append(dict(target=target,path=str(path),sha256=digest(path),runtime_libraries=runtime_libraries(path)))
    producer=Path(__file__).resolve();record=dict(schema_version=1,producer=dict(path='tools/build_receipts.py',sha256=digest(producer)),producer_path=str(producer),build_id=hashlib.sha256(json.dumps([start,str(root),before],sort_keys=True).encode()).hexdigest(),target='cmake-all',root=str(root),cwd=str(root),command=command,returncode=returncode,fresh_build=True,started_ns=start,finished_ns=finish,compiler=list(compilers.values()),source_fingerprints=sources,dependency_fingerprints=dependencies,compile_commands=units,artifacts=artifacts,changed_during_build=changed,source_snapshot_equal=not changed,complete_dependency_closure='compiler -M with exact per-target preprocessing flags',passed=returncode==0 and not changed and len(artifacts)==len({u['target'] for u in units}))
    output.write_text(json.dumps(record,indent=2)+'\n');print(json.dumps(dict(receipt=str(output),passed=record['passed'],returncode=returncode,artifacts=len(artifacts),changed_sources=changed)));return int(not record['passed'])

if __name__=='__main__':raise SystemExit(main())
