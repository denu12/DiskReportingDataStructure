"""Bind reviewed source templates to independently captured fresh build outputs.

No controller candidates are read. Unreviewed routes cannot be generated.
Build receipts must come from the pinned capture tool and a clean build. This
checks reproducibility provenance, not protection against forged local evidence.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

VERSION = 1


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def tree_sha(root):
    """Versioned tree fingerprint includes relative names and file bytes."""
    root = Path(root)
    require(root.is_dir(), 'Missing reviewed dependency tree: ' + str(root))
    value = hashlib.sha256()
    for path in sorted(p for p in root.rglob('*') if p.is_file()):
        require(not path.is_symlink(), 'Dependency tree contains a symlink: ' + str(path))
        value.update(path.relative_to(root).as_posix().encode() + b'\0')
        value.update(bytes.fromhex(sha(path)))
    return value.hexdigest()


def checked_compile_flags(entry, root, template, compiler):
    argv = entry.get('argv', [])
    require(argv and Path(argv[0]).resolve() == Path(compiler['path']).resolve(), 'Wrong compile compiler')
    require(entry.get('target') == template['target'], 'Wrong compilation target')
    # An inline implementation header is included by the real translation unit;
    # it is not itself the compile-command source file.
    source = (root / template.get('translation_unit', template['implementation_source'])).resolve()
    require(Path(entry.get('source', '')).resolve() == source, 'Wrong compilation source')
    flags = []
    inputs = []
    index = 1
    while index < len(argv):
        item = argv[index]
        if item in {'-o', '-MF', '-MT', '-MQ'}:
            require(index + 1 < len(argv), 'Incomplete compile output option')
            index += 2
            continue
        if item in {'-c', '-MD', '-MMD', '-MP'}:
            index += 1
            continue
        if item == '-isystem':
            index += 1
            require(index < len(argv), 'Incomplete system dependency include')
            include = Path(argv[index]).resolve()
            require((template.get('dependency_parameter_rules') or template.get('library_headers')) and include.is_dir() and
                    any(Path(p).is_relative_to(include) for p in entry.get('dependency_paths', [])),
                    'Unrecorded system dependency include')
            index += 1
            continue
        if item.startswith('-I'):
            include = item[2:]
            if not include:
                index += 1
                require(index < len(argv), 'Incomplete include option')
                include = argv[index]
            allowed = {(root / 'src').resolve()}
            for entry_include in template.get('include_directories', []):
                base = root if entry_include['base'] == 'source' else Path(entry.get('cwd', '')).resolve()
                allowed.add((base / entry_include['path']).resolve())
            require(Path(include).resolve() in allowed, 'Unreviewed include override')
        elif item.startswith('-'):
            flags.append(item)
        else:
            inputs.append(str(Path(item).resolve()))
        index += 1
    require(inputs == [str(source)], 'Unreviewed compilation input')
    require(sorted(flags) == sorted(template['compile_flags']), 'Compile flags differ from reviewed target')
    return argv


def bind(configuration, receipts, roots, producer_root):
    require(configuration.get('schema_version') == VERSION, 'Unsupported template schema')
    producer = configuration.get('build_receipt_producer', {})
    require(producer.get('sha256') and producer.get('path'), 'Build capture source is not reviewed/pinned')
    producer_path = Path(producer_root) / producer['path']
    require(producer_path.is_file() and sha(producer_path) == producer['sha256'], 'Build capture source changed')
    templates = configuration.get('templates', [])
    require(templates, 'No reviewed source routes')
    outputs = []
    used = set()
    tree_cache = {}
    expanded = []
    for original in receipts:
        if original.get('target') == 'cmake-all':
            available = {a.get('target') for a in original.get('artifacts', [])}
            for target in sorted({t['target'] for t in templates if t['geometry'] in roots} & available):
                expanded.append((original, target, True))
        else:
            expanded.append((original, original.get('target'), False))
    for receipt, target, whole_build in expanded:
        require(receipt.get('schema_version') == VERSION, 'Unsupported build receipt schema')
        require(receipt.get('producer') == producer, 'Unreviewed build receipt producer')
        require(receipt.get('returncode') == 0 and receipt.get('fresh_build') is True, 'Build was not fresh/successful')
        require(receipt.get('passed') is True, 'Build capture did not validate all requested artifacts')
        require(receipt.get('source_snapshot_equal') is True, 'Source changed during build or snapshots absent')
        require(receipt.get('started_ns', 0) > 0 and receipt.get('finished_ns', 0) >= receipt['started_ns'], 'Missing build interval')
        command = receipt.get('command', [])
        require(isinstance(command, list) and '--clean-first' in command, 'Build must record actual clean-first command')
        if whole_build:
            if '--target' in command:
                requested = set(command[command.index('--target') + 1:])
                available = {a.get('target') for a in receipt.get('artifacts', [])}
                compiled_targets = {c.get('target') for c in receipt.get('compile_commands', [])}
                require(requested == available == compiled_targets, 'Captured target subset disagrees with command/artifacts')
        else:
            require(target and '--target' in command and command[command.index('--target') + 1] == target, 'Build command target mismatch')
        matches = [t for t in templates if t['target'] == target and t['geometry'] in roots]
        require(matches, 'Target has no independently reviewed source template: ' + str(target))
        geometry = matches[0]['geometry']
        root = Path(roots[geometry]).resolve()
        require(Path(receipt.get('root', '')).resolve() == root, 'Build source root mismatch')
        compile_entries = [c for c in receipt.get('compile_commands', []) if c.get('target') == target]
        require(len(compile_entries) == 1, 'Reviewed target requires its one complete compile command')
        compiler = receipt.get('compiler', {})
        if isinstance(compiler, list):
            matches_compiler = [c for c in compiler if Path(c['path']).resolve() == Path(compile_entries[0]['argv'][0]).resolve()]
            require(len(matches_compiler) == 1, 'Compile command has no unique recorded compiler')
            compiler = matches_compiler[0]
        require(compiler.get('path') and compiler.get('sha256') and compiler.get('version'), 'Missing compiler identity')
        require(sha(compiler['path']) == compiler['sha256'], 'Compiler binary changed')
        dependencies = receipt.get('dependency_fingerprints', {})
        require(dependencies, 'Complete compiled dependency closure was not recorded')
        for path, fingerprint in dependencies.items():
            require(Path(path).is_file() and sha(path) == fingerprint, 'Build dependency changed: ' + path)
        artifacts = [a for a in receipt.get('artifacts', []) if a.get('target') == target]
        require(len(artifacts) == 1, 'Expected exactly one target artifact')
        artifact = artifacts[0]
        require(Path(artifact['path']).name == target, 'Wrong target artifact filename')
        require(Path(artifact['path']).is_file() and sha(artifact['path']) == artifact.get('sha256'), 'Artifact changed or missing')
        runtime_libraries = artifact.get('runtime_libraries', [])
        for library in runtime_libraries:
            require(Path(library['path']).is_file() and sha(library['path']) == library.get('sha256'),
                    'Linked native library changed or missing: ' + library.get('path', ''))
        require(receipt.get('build_id'), 'Missing build identity')
        for template in matches:
            identity = (geometry, template['algorithm_variant'], template['dimension'], template['backend_profile'])
            require(identity not in used, 'Duplicate reviewed target route')
            used.add(identity)
            for name in template.get('runtime_library_names', []):
                require(any(name in library.get('soname', Path(library['path']).name) for library in runtime_libraries),
                        'Actual linked backend library was not captured: ' + name)
            for path, fingerprint in template['source_fingerprints'].items():
                full = root / path
                require(full.is_file() and sha(full) == fingerprint, 'Reviewed source/header changed: ' + path)
                require(receipt.get('source_fingerprints', {}).get(path) == fingerprint, 'Build did not pin reviewed source: ' + path)
                if path.endswith(('.cpp', '.hpp', '.h', '.cc')):
                    require(dependencies.get(str(full.resolve())) == fingerprint, 'Reviewed source absent from compiled dependency closure: ' + path)
            for path, fingerprint in template.get('dependency_tree_fingerprints', {}).items():
                if path not in tree_cache:
                    tree_cache[path] = tree_sha(path)
                require(tree_cache[path] == fingerprint, 'Reviewed dependency tree changed: ' + path)
            for path, fingerprint in template.get('dependency_fingerprints', {}).items():
                require(sha(path) == fingerprint and dependencies.get(path) == fingerprint, 'Reviewed parameter dependency changed/unrecorded: ' + path)
            resolved_parameters = {}
            for rule in template.get('dependency_parameter_rules', []):
                paths = [p for p in dependencies if Path(p).as_posix().endswith('/' + rule['suffix'])]
                require(len(paths) == 1, 'No unique captured parameter header: ' + rule['suffix'])
                text = Path(paths[0]).read_text()
                require(all(re.search(pattern, text, re.S) for pattern in rule['required_regexes']),
                        'Dependency defaults require review: ' + rule['suffix'])
                resolved_parameters[paths[0]] = dependencies[paths[0]]
            library_identities = []
            for suffix in template.get('library_headers', []):
                paths = [p for p in dependencies if Path(p).as_posix().endswith('/' + suffix)]
                require(len(paths) == 1, 'No unique captured native library header: ' + suffix)
                library_identities.append({'header': paths[0], 'sha256': dependencies[paths[0]]})
            argv = checked_compile_flags(compile_entries[0], root, template, compiler)
            row = {k: template[k] for k in ('geometry', 'algorithm_variant', 'dimension', 'backend_profile',
                    'backend_parameters', 'native_default_parameters', 'name', 'implementation_source')}
            row.update(implementation_source_sha256=template['source_fingerprints'][template['implementation_source']],
                       binary_sha256=artifact['sha256'], reviewed_real_operation=True,
                       phase='first_actual_operation', consumed_real_record=True,
                       build_flags=[' '.join(argv)], parameter_sources=[{'path':p,'sha256':h} for p,h in
                           {**template['source_fingerprints'], **template.get('dependency_fingerprints', {}), **resolved_parameters}.items()],
                       source_review_id=template['review_id'], source_review_scope=template['review_scope'],
                       library_identities=library_identities,
                       runtime_libraries=runtime_libraries,
                       build_id=receipt['build_id'], build_receipt_sha256=hashlib.sha256(json.dumps(receipt,sort_keys=True).encode()).hexdigest())
            outputs.append(row)
    require(outputs, 'No operations bound; missing/unreviewed routes remain missing')
    return outputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--templates', type=Path, default=Path(__file__).resolve().parents[1]/'config/reviewed-startup-sources.json')
    parser.add_argument('--build-receipts', type=Path, nargs='+', required=True)
    parser.add_argument('--disk-root', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--square-root', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    roots = {'disk': args.disk_root}
    if args.square_root:
        roots['square'] = args.square_root
    try:
        rows = bind(read(args.templates), [read(p) for p in args.build_receipts], roots, args.disk_root)
    except (ValueError, KeyError, OSError, TypeError, IndexError) as error:
        parser.exit(2, 'Refused operation binding: ' + str(error) + '\n')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(rows, indent=2)+'\n')
    print(json.dumps({'bound_reviewed_routes':len(rows),'output':str(args.output)}))


if __name__ == '__main__':
    main()
