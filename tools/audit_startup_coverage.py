"""Independent definition-derived startup universe and fail-closed receipt audit.

This never launches a benchmark or imports run_benchmark's emitted expectations.
Operation specifications and full-input certificates are separately reviewed
trust inputs. JSON alone cannot prove that a dishonest executable did work.
"""
import argparse
import ast
from collections import Counter
import hashlib
from functools import lru_cache
import json
from pathlib import Path
import re
import sys

DISK_NONCOMPARISON = {'naive', 'brute_force', 'esa_sprk_RUST_EXACT_NOSIMD'}
KEY_FIELDS = ('geometry', 'campaign', 'suite', 'configuration', 'input_instance',
              'case', 'seed', 'seed_parameters', 'dimension', 'algorithm_variant',
              'backend_profile', 'backend_parameters', 'repetition')


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'))


@lru_cache(maxsize=None)
def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def source_policy(root):
    """Compile only source-declared capability constants/function, no runners.

    Its ordinary imports load actual capability modules, including UNSUPPORTED;
    no fabricated module, empty policy override or numpy stub is installed.
    """
    sys.path.insert(0, str(root / 'tools'))
    tree = ast.parse((root / 'tools/esa/run.py').read_text())
    names = {'COMPILED_DIMS', 'SPRK_DIMS', 'DYNAMIC_DIMENSION'}
    nodes = [n for n in tree.body if
             isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in names for t in n.targets)
             or isinstance(n, ast.FunctionDef) and n.name == 'supported']
    namespace = {}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), 'source-capability-policy', 'exec'), namespace)
    return namespace['supported']


def square_policy(root):
    tree = ast.parse((root / 'run_theater.py').read_text())
    return ast.literal_eval(next(n.value for n in tree.body if isinstance(n, ast.Assign)
                                 and any(isinstance(t, ast.Name) and t.id == 'BACKENDS' for t in n.targets)))


def profile(geometry, algorithm, dimension, square=None):
    """Logical source route, independently classified; no executable probing.

    Parameters declared in generation algorithm objects are retained separately.
    This profile is not an assertion that the corresponding binary was built.
    """
    if geometry == 'square':
        return 'square/' + square[algorithm][0]
    if algorithm in {'esa_kiddo', 'esa_nabo'}:
        return 'disk/runner-extension/' + algorithm
    rust = {'esa_neighbourhood', 'esa_vptree', 'esa_orthtree', 'esa_grid', 'esa_snn_rust'}
    if algorithm in rust:
        return ('disk/runner-extension/' if dimension > 32 else 'disk/native-rust/') + algorithm
    if algorithm in {'esa_snn', 'esa_sklearn_kd', 'esa_sklearn_ball', 'brute_force'}:
        return 'disk/python/' + algorithm
    if algorithm == 'postgres_zrange':
        return 'disk/postgresql'
    if algorithm in {'Morton', 'MortonPlusCPP', 'esa_sprk_RUST_EXACT', 'esa_sprk_RUST_EXACT_NOSIMD'}:
        return 'disk/selected-2d/' + algorithm
    if algorithm in {'morton_d_dim', 'MortonPlusDDim', 'Morton3D', 'MortonPlus3D',
                     'esa_sprk_RUST_EXACT_3D', 'esa_sprk_RUST_EXACT_DDIM', 'esa_sprk_CHEATING_IDS_ONLY'}:
        return 'disk/selected-dimensional/' + algorithm
    if dimension == 2 and algorithm in {'boost_lin', 'boost_quad', 'boost_star', 'naive', 'pkd'}:
        return 'disk/legacy-2d/' + algorithm
    if dimension == 2 and algorithm in {'phtree', 'psi_kd', 'psi_orth', 'psi_spac_h', 'psi_spac_z'}:
        return 'disk/frozen/ph-psi/' + algorithm
    if dimension == 2 and (algorithm.startswith(('lsi_', 'indexicon_kdtree_')) or algorithm in {
            'pgm_multidimensional', 'cgal_rt', 'cgal_kd', 'thst_quad', 'thst_rtree', 'pam', 'pargeo',
            'indexicon_quadtree_pseudo_median', 'indexicon_quadtree_longest_axis', 'indexicon_mxcif_quadtree'}):
        return 'disk/frozen/parity/' + algorithm
    if dimension == 3 and (algorithm.startswith(('lsi_', 'indexicon_kdtree_', 'psi_'))
                           or algorithm in {'phtree', 'pgm_multidimensional', 'cgal_kd'}):
        return 'disk/frozen/ph-psi/' + algorithm
    if algorithm == 'pargeo' and dimension >= 3 or dimension > 32 and algorithm in {
            'boost_lin', 'boost_quad', 'boost_star', 'pgm_multidimensional'}:
        return 'disk/runner-extension/' + algorithm
    return 'disk/dimensional/' + algorithm


def definitions(disk, square, repetitions=3, scope='definitions'):
    supported = source_policy(disk)
    box = square_policy(square)
    seen = set()
    for geometry, root in [('disk', disk), ('square', square)]:
        for campaign_file in sorted((root / 'campaigns').glob('*/campaign.json')):
            campaign = read(campaign_file)
            name = campaign.get('name', campaign_file.parent.name)
            if campaign.get('supplementary') or name == 'dynamic-circles':
                continue
            generation = campaign_file.parent / 'generation.json'
            if not generation.exists():
                generation = campaign_file.parent / 'disk-definition.json'
            spec = read(generation)
            roster = spec['algorithms'] if geometry == 'disk' else list(box)
            for suite_ref in campaign['suites']:
                suite_file = campaign_file.parent / suite_ref['path']
                suite = read(suite_file)
                for config_ref in suite['parameter_configurations']:
                    config_file = suite_file.parent / config_ref['path']
                    configuration = read(config_file)
                    for instance_ref in configuration['input_instances']:
                        instance_file = config_file.parent / instance_ref['path']
                        instance = read(instance_file)
                        dimension = instance['dimension']
                        match = re.fullmatch(r'seed-(\d+)', instance['input_instance'])
                        seed = instance.get('seed', int(match[1]) if match else None)
                        seed_parameters = {k: v for source in [instance.get('upstream_metadata') or {},
                                           instance.get('parameters', {}).get('graph_generation') or {}]
                                           for k, v in source.items() if 'seed' in k.lower()}
                        for declared in roster:
                            algorithm = declared['name'] if isinstance(declared, dict) else declared
                            parameters = ({k: v for k, v in declared.items() if k != 'name'}
                                          if isinstance(declared, dict) else {})
                            if not parameters:
                                parameters = {'configuration': 'declared_native_defaults'}
                            # The declared square comparison includes scan. Only
                            # disk's correctness/compiler controls are excluded.
                            if scope == 'paper' and geometry == 'disk' and algorithm in DISK_NONCOMPARISON:
                                continue
                            applicable = (supported(algorithm, instance, dimension == 2) if geometry == 'disk'
                                          else dimension in box[algorithm][1])
                            if not applicable:
                                continue
                            key = dict(geometry=geometry, campaign=name, suite=instance['suite'],
                                       configuration=instance['parameter_configuration'],
                                       input_instance=instance['input_instance'], case=instance['case'],
                                       seed=seed, seed_parameters=seed_parameters, dimension=dimension,
                                       algorithm_variant=algorithm, backend_profile=profile(geometry, algorithm, dimension, box),
                                       backend_parameters=parameters)
                            identity = canonical(key)
                            if identity in seen:
                                raise ValueError('Duplicate definition key: ' + identity)
                            seen.add(identity)
                            yield dict(key=key, repetitions=list(range(repetitions)),
                                       input_sha256=instance.get('input_sha256'), n=instance['n'],
                                       queries=instance['queries'], instance_parameters=instance.get('parameters', {}),
                                       definition_files={str(p.relative_to(root)): digest(p) for p in
                                           [campaign_file, generation, suite_file, config_file, instance_file]})


def receipt_key(value):
    key = value.get('key', {})
    if set(key) != set(KEY_FIELDS):
        raise ValueError('Receipt key fields differ from required full identity')
    return canonical(key)


def timing_payload(value):
    if isinstance(value, dict):
        return any(k.endswith('_seconds') or k in {'timings', 'build_time', 'query_time'}
                   or timing_payload(v) for k, v in value.items())
    return isinstance(value, list) and any(timing_payload(v) for v in value)


def validate_receipt(receipt, expected, certificate, operation_spec, challenge):
    """Validate structure/identity against independent certificate/spec registries.

    Trust boundary: registry signoff and source/build audit establish that the
    instrumentation really executes the claimed operation. Receipt booleans alone
    are not machine-code attestation or proof against a malicious executable.
    """
    errors = []
    if receipt.get('status') != 'startup_complete' or receipt.get('returncode') != 0:
        errors.append('not_clean_startup_complete')
    if receipt.get('timed_out') or timing_payload(receipt):
        errors.append('timeout_or_measurement_payload')
    if receipt.get('challenge') != challenge or not challenge:
        errors.append('wrong_or_missing_challenge')
    if not certificate:
        return errors + ['missing_independent_full_input_certificate']
    if expected.get('input_sha256') and certificate.get('sha256') != expected['input_sha256']:
        errors.append('certificate_disagrees_with_catalog')
    evidence = receipt.get('input_evidence', {})
    for field in ('sha256', 'path', 'size', 'device', 'inode', 'mtime_ns', 'first_record_sha256'):
        if certificate.get(field) is None or evidence.get(field) != certificate.get(field):
            errors.append('input_identity:' + field)
    for field in ('dimension', 'n', 'queries'):
        value = expected['key'][field] if field == 'dimension' else expected[field]
        if certificate.get(field) != value or evidence.get(field) != value:
            errors.append('input_shape:' + field)
    if certificate.get('digest_scope') != 'entire_original_file' or not certificate.get('verified'):
        errors.append('certificate_not_full_file_verified')
    if evidence.get('consumed_records', 0) < 1 or evidence.get('proof_scope') != 'real_record_from_original_fd':
        errors.append('no_real_record_consumed')
    operation = receipt.get('operation', {})
    if not operation_spec or not operation_spec.get('reviewed_real_operation'):
        errors.append('no_reviewed_implementation_operation_spec')
    else:
        for field in ('geometry', 'algorithm_variant', 'dimension', 'backend_profile'):
            if operation_spec.get(field) != expected['key'][field]:
                errors.append('operation_spec_wrong_route:' + field)
        for field in ('name', 'implementation_source', 'implementation_source_sha256', 'binary_sha256'):
            if not operation_spec.get(field) or operation.get(field) != operation_spec[field]:
                errors.append('operation_identity:' + field)
        if operation_spec.get('backend_parameters') != expected['key']['backend_parameters']:
            errors.append('operation_spec_wrong_backend_parameters')
        # A generation string says "defaults", not what those defaults are.
        # Require a separate source-reviewed concrete parameter/flag account.
        if not operation_spec.get('native_default_parameters') or not operation_spec.get('parameter_sources'):
            errors.append('native_defaults_not_source_resolved')
        if operation.get('native_default_parameters') != operation_spec.get('native_default_parameters'):
            errors.append('wrong_native_backend_parameters')
        if not operation_spec.get('build_flags') or operation.get('build_flags') != operation_spec.get('build_flags'):
            errors.append('wrong_or_missing_build_flags')
    if operation.get('phase') != 'first_actual_operation' or not operation.get('consumed_real_record'):
        errors.append('header_wrapper_or_empty_constructor_only')
    native = receipt.get('native_receipt', {})
    if native.get('status') != 'startup_complete' or native.get('phase') != 'first_actual_operation':
        errors.append('missing_raw_native_first_operation_receipt')
    for field, value in [('algorithm', expected['key']['algorithm_variant']),
                         ('dimension', expected['key']['dimension']),
                         ('declared_n', expected['n']), ('declared_queries', expected['queries'])]:
        if native.get(field) != value:
            errors.append('raw_native_identity:' + field)
    raw_context = native.get('context', {})
    if raw_context.get('nonce') != challenge or raw_context.get('key') != receipt.get('key'):
        errors.append('raw_native_context_mismatch')
    if raw_context.get('certificate', {}).get('sha256') != certificate.get('sha256'):
        errors.append('raw_native_certificate_mismatch')
    if native.get('consumed_records', 0) < 1 or native.get('operation') != operation.get('name'):
        errors.append('raw_native_operation_mismatch')
    stat = native.get('input_stat', {})
    for actual, declared in [('dev', 'device'), ('ino', 'inode'), ('size', 'size'), ('mtime_ns', 'mtime_ns')]:
        if stat.get(actual) != certificate.get(declared):
            errors.append('raw_native_fstat:' + declared)
    try:
        first = bytes.fromhex(native.get('first_record_hex', ''))
        if len(first) != 4 * expected['key']['dimension'] or hashlib.sha256(first).hexdigest() != certificate.get('first_record_sha256'):
            errors.append('raw_native_first_record_mismatch')
    except (ValueError, TypeError):
        errors.append('raw_native_first_record_invalid')
    return errors


def launch_identity(receipt):
    # This independently binds the one observed launch. Coverage keys below
    # come from the definition pair, not from a controller-emitted denominator.
    payload = dict(command=receipt.get('command'), input_sha256=receipt.get('input_evidence', {}).get('sha256'),
                   key={k:v for k,v in receipt.get('key', {}).items() if k != 'repetition'},
                   operation=receipt.get('operation'), runtime_environment=receipt.get('runtime_environment', {}),
                   constructor_parameters=receipt.get('native_receipt', {}).get('constructor_parameters', {}),
                   loaded_backend_files=receipt.get('loaded_backend_files', []))
    return hashlib.sha256(canonical(payload).encode()).hexdigest()


def verify(pairs, receipts, certificates, operations, challenge, allow_identical_repetitions=False):
    expected = {}
    for pair in pairs:
        for repetition in pair['repetitions']:
            key = dict(pair['key'], repetition=repetition)
            expected[canonical(key)] = pair
    covered = set()
    seen = set()
    failures = []
    for receipt in receipts:
        try:
            identity = receipt_key(receipt)
        except ValueError as exc:
            failures.append({'reason': str(exc), 'receipt': receipt})
            continue
        if identity in seen:
            failures.append({'key': receipt['key'], 'reason': 'duplicate_observed_key'})
            continue
        seen.add(identity)
        pair = expected.get(identity)
        if pair is None:
            failures.append({'key': receipt['key'], 'reason': 'extra_or_wrong_identity'})
            continue
        key = pair['key']
        cert = certificates.get(canonical([key['geometry'], key['campaign'], key['case']]))
        op = operations.get(canonical([key['geometry'], key['algorithm_variant'], key['dimension'], key['backend_profile']]))
        errors = validate_receipt(receipt, pair, cert, op, challenge)
        identities = [identity]
        equivalence = receipt.get('equivalence')
        if equivalence is not None:
            expected_keys = [dict(pair['key'], repetition=r) for r in pair['repetitions']]
            if not allow_identical_repetitions:
                errors.append('identical_repetition_sharing_not_enabled')
            if receipt['key']['repetition'] != min(pair['repetitions']):
                errors.append('shared_native_event_is_not_first_repetition')
            if not isinstance(equivalence, dict):
                errors.append('malformed_repetition_equivalence')
            else:
                if equivalence.get('basis') != 'same_input_executable_argv_dispatch':
                    errors.append('unknown_repetition_equivalence_basis')
                if equivalence.get('covered_repetitions') != pair['repetitions'] or equivalence.get('covered_keys') != expected_keys:
                    errors.append('shared_keys_differ_from_independent_pair_repetitions')
                if not receipt.get('command') or equivalence.get('launch_identity_sha256') != launch_identity(receipt):
                    errors.append('shared_launch_identity_mismatch')
                identities = [canonical(k) for k in expected_keys]
        if any(k in covered for k in identities):
            errors.append('overlapping_observed_startup_coverage')
        if errors:
            failures.append({'key': receipt['key'], 'reason': errors})
        else:
            covered.update(identities)
    missing = sorted(set(expected) - covered)
    return dict(passed=not failures and not missing, expected_slots=len(expected),
                observed_records=len(receipts), validated_slots=len(covered),
                actual_processes=sum(r.get('returncode') is not None and bool(r.get('command')) for r in receipts),
                covered_slots=len(covered),
                missing_count=len(missing), failures=failures,
                missing_keys=[json.loads(k) for k in missing])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--disk', type=Path, required=True)
    parser.add_argument('--square', type=Path, required=True)
    parser.add_argument('--scope', choices=['definitions', 'paper'], default='definitions')
    parser.add_argument('--repetitions', type=int, default=3)
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--receipts', type=Path)
    parser.add_argument('--certificates', type=Path)
    parser.add_argument('--operation-specs', type=Path)
    parser.add_argument('--challenge')
    parser.add_argument('--report', type=Path)
    parser.add_argument('--allow-identical-repetitions', action='store_true', help='Accept explicit single-launch equivalence; report processes separately from startup slots')
    args = parser.parse_args()
    if args.repetitions < 1:
        parser.error('Positive repetitions required')
    pairs = list(definitions(args.disk.resolve(), args.square.resolve(), args.repetitions, args.scope))
    args.plan.parent.mkdir(parents=True, exist_ok=True)
    with args.plan.open('w', encoding='utf-8') as stream:
        for pair in pairs:
            stream.write(canonical(pair) + '\n')
    summary = dict(pairs=len(pairs), slots=sum(len(p['repetitions']) for p in pairs),
                   by_geometry=dict(Counter(p['key']['geometry'] for p in pairs)), scope=args.scope,
                   plan_sha256=digest(args.plan))
    if args.receipts:
        if not all([args.certificates, args.operation_specs, args.challenge, args.report]):
            parser.error('Verification requires certificates, reviewed operation specs, challenge and report')
        receipts = [json.loads(s) for s in args.receipts.read_text().splitlines() if s.strip()]
        certs = {canonical([r['geometry'], r['campaign'], r['case']]): r for r in read(args.certificates)}
        ops = {canonical([r['geometry'], r['algorithm_variant'], r['dimension'], r['backend_profile']]): r for r in read(args.operation_specs)}
        result = verify(pairs, receipts, certs, ops, args.challenge, args.allow_identical_repetitions)
        args.report.parent.mkdir(parents=True, exist_ok=True)
        missing_path = args.report.with_suffix('.missing.jsonl')
        missing_path.write_text(''.join(canonical(k)+'\n' for k in result.pop('missing_keys')))
        result['missing_keys_file'] = str(missing_path)
        args.report.write_text(json.dumps({**summary, **result}, indent=2)+'\n')
        print(json.dumps({**summary, **result}))
        return int(not result['passed'])
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
