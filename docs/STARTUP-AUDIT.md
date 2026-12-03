# Independent startup reconciliation protocol

The authoritative expected identities are emitted by `tools/audit_startup_coverage.py`, traversing definitions rather than runner output. `KEY_FIELDS` is the schema: geometry, campaign, suite, configuration, input_instance, case, seed, seed_parameters, dimension, algorithm_variant, backend_profile, backend_parameters, repetition. Profiles are logical source routes, not proof of an executable build.

Independent certificate registry is a JSON array keyed by geometry/campaign/case. Each certificate has sha256, path, size, device, inode, mtime_ns, first_record_sha256, dimension, n, queries, digest_scope=`entire_original_file`, verified=true. SHA is over the complete original input, not a header or synthesized fixture. It must match catalog SHA where present. The certificate supplier must actually hash and parse the file independently; booleans alone cannot establish that fact.

Independent operation registry is a JSON array keyed by geometry/algorithm_variant/dimension/backend_profile. Each reviewed entry supplies reviewed_real_operation=true, backend_parameters (exact expected key value), name, implementation_source, implementation_source_sha256, binary_sha256, native_default_parameters, parameter_sources, build_flags. The source reviewer must confirm the checkpoint follows a nonempty operation of the selected production implementation on a record from the certified original input. Empty constructors, adapter entry and header reads do not qualify. Explicit constructor/type/template/runtime arguments, backend choices and flags must be source resolved. Unpassed options may remain upstream defaults at the captured dependency source identity; an unqualified marker saying defaults is insufficient. A candidate registry emitted by the controller must not authorize itself.

Normalized receipt has key, status=`startup_complete`, returncode=0, timed_out=false, challenge, input_evidence, operation, native_receipt. input_evidence repeats certificate identity plus consumed_records>=1 and proof_scope=`real_record_from_original_fd`. operation repeats source/binary/name/defaults/flags and has phase=`first_actual_operation`, consumed_real_record=true. Any measurement timing payload fails. Raw native_receipt must contain status/phase, literal algorithm, dimension, original declared_n/declared_queries, consumed_records>=1, first_record_hex (uint32 coordinate record bytes), operation name, input_stat={dev,ino,size,mtime_ns}, context={nonce,key,certificate}. These are independently crosschecked, including first record digest and stat. Native raw context.key must equal the complete normalized key, including repetition.

By default the controller launches all three repetitions and the verifier requires their separate events. Optional explicit sharing, described below, can cover identical repetition keys with one successful native event; it never claims three actual launches. A partial first-record constructor establishes only bounded startup; it does not prove complete construction, correctness, timings, or completion of the full workload.

The trust boundary is source/build review plus independent full-input certificates. This is not cryptographic machine-code attestation. The synthetic passing unittest fixture demonstrates the verifier contract, not execution of an algorithm.

Usage from disk: `python3 -B tools/audit_startup_coverage.py --disk . --square ../square --plan /absolute/path/to/NEW_DEFINITION_PLAN.jsonl`. Add `--scope paper` only for the disk-control-excluded comparison universe (square scan remains included). To reconcile add `--receipts receipts.jsonl --certificates certificates.json --operation-specs reviewed-operations.json --challenge SESSION_NONCE --report report.json`. Missing/failed keys remain explicit; missing keys are also persisted beside the report.

## Bind public source reviews to a fresh build

After the common `reproduce.py build`, use the combined public factory from the
disk root in the same provisioned scientific environment:

```sh
python3 tools/bind_disk_operations.py --disk . --square ../square --build-report "$audit_dir/build" --include-square --output "$audit_dir/reviewed-operations.json"
```

The shipped Disk family/source/recipe catalogue and Square templates supply the
reviewed constructor choices. Captured before/after source identities, successful
relevant steps, logs, environment and resulting artifacts bind those choices to
this build. No controller candidate is promoted and no old binary allowlist is
used. Non-CMake flags are **derived declared flags** from successful pinned
recipes/environment, not traced individual compiler executions. The trust
boundary includes an honest compiler/build; source review is not machine-code
attestation. Missing routes are written to `.missing.json` and cause a nonzero
exit. Supply the registry to startup using `--operation-specs`, then reconcile
against the independent definition plan as shown in `REPRODUCING.md`.

For a Square-only build/registry, the narrower CMake workflow remains available:

The public template registry currently reviews 57 square variant/dimension
routes, not every disk route. After the common build in `REPRODUCING.md`, from
the disk root in the same shell:

```sh
python3 tools/bind_reviewed_operations.py --build-receipts "$audit_dir/build/square-build-receipt.json" --square-root ../square --output "$audit_dir/square-reviewed-operations.json"
```

This derives the operation registry from reviewed sources and the fresh build
receipt. Do not promote controller candidates or hand-author binary approvals.
Supply the result to `startup` using `--operation-specs`; it authorizes only
matching square routes. Missing targets, changed dependencies and unreviewed
sources remain failures. Partial builds yield partial registries. Independent
full-file certificates and complete-key reconciliation are still required.

## Optional identical-repetition sharing

Use `--share-identical-repetitions` on the controller and explicitly allow it with `--allow-identical-repetitions` on the independent verifier. The dispatch resolves executable, argv, input certificate and backend before its repetition loop. Repetition only enters the audit context; the reviewed native hooks do not use it to choose constructor arguments, input, algorithm or backend. This is eligibility equivalence for bounded startup, not experimental-run or timing equivalence.

One successful event retains its original repetition-0 key and raw native context. Its separate `equivalence` object lists the covered repetitions and full keys and binds the observed executable/argv/input/source/backend/defaults to a launch-identity hash. No native receipts are cloned. The verifier derives the eligible repetition keys from its own definition pair, requires them to differ only in repetition, checks the original native event and launch identity, and rejects missing/extra/wrong keys, altered dispatch, overlap or failed events. Without the verifier opt-in, shared coverage is rejected. If the first startup fails, the controller retains that failure and attempts the remaining repetitions separately.

From the disk root, after obtaining independently reviewed per-build operations:

```sh
python3 tools/startup_audit.py \
  --square /absolute/path/to/square \
  --data-root /absolute/path/to/prepared/disk \
  --square-data-root /absolute/path/to/prepared/square \
  --report-dir /absolute/path/to/NEW_STARTUP \
  --operation-specs /absolute/path/to/reviewed-operations.json \
  --share-identical-repetitions

python3 tools/audit_startup_coverage.py \
  --disk . --square /absolute/path/to/square \
  --plan /absolute/path/to/NEW_DEFINITION_PLAN.jsonl \
  --receipts /absolute/path/to/NEW_STARTUP/receipts.jsonl \
  --certificates /absolute/path/to/NEW_STARTUP/certificates.json \
  --operation-specs /absolute/path/to/reviewed-operations.json \
  --challenge SESSION_NONCE_FROM_NEW_STARTUP_CHALLENGE_JSON \
  --report /absolute/path/to/NEW_VERIFICATION.json \
  --allow-identical-repetitions
```

`actual_processes` counts observed backend launches; `covered_slots` counts validated repetition keys. One event can therefore report one process and three covered slots. These fields must not be relabelled as three measured processes. Backend helpers such as a private PostgreSQL server are not separate repetition launches. Missing inputs, unsupported routes, absent reviewed build bindings and failures remain explicit; these example commands do not promise a successful complete matrix when those prerequisites are unavailable.
