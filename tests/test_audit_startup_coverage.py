"""Receipt rejection tests; synthetic JSON is not native execution evidence."""
import copy
import hashlib
import importlib.util
from pathlib import Path
import unittest

SPEC = importlib.util.spec_from_file_location('coverage_audit', Path(__file__).parents[1]/'tools/audit_startup_coverage.py')
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)


class ReceiptAudit(unittest.TestCase):
    def setUp(self):
        self.pair = dict(key=dict(geometry='disk', campaign='ESA_graph_embeddings', suite='graph',
            configuration='d3', input_instance='export-1', case='embedding-1', seed=None,
            seed_parameters={'pos_seed': '42'}, dimension=3, algorithm_variant='morton_d_dim',
            backend_profile='disk/selected-dimensional/morton_d_dim',
            backend_parameters={'configuration': 'declared_native_defaults'}),
            repetitions=[0], input_sha256='a'*64, n=1000, queries=100)
        self.cert = dict(geometry='disk', campaign='ESA_graph_embeddings', case='embedding-1',
            sha256='a'*64, path='/real/original.bin', size=16020, device=1, inode=2, mtime_ns=3,
            first_record_sha256=hashlib.sha256(bytes(12)).hexdigest(), dimension=3, n=1000, queries=100,
            digest_scope='entire_original_file', verified=True)
        self.op = dict(geometry='disk', algorithm_variant='morton_d_dim', dimension=3,
            backend_profile=self.pair['key']['backend_profile'], reviewed_real_operation=True,
            backend_parameters=self.pair['key']['backend_parameters'],
            name='morton_encode_first_real_point', implementation_source='src/morton/d_dim/morton_d_dim.cc',
            implementation_source_sha256='c'*64, binary_sha256='d'*64,
            native_default_parameters={'dimensions':3,'code_bits_per_coordinate':32},
            parameter_sources=[{'path':'src/morton/d_dim/morton_d_dim.cc','sha256':'c'*64}],
            build_flags=['-O3','-mavx2'])
        self.receipt = dict(status='startup_complete', returncode=0, timed_out=False, challenge='unpredictable-session',
            key=dict(self.pair['key'], repetition=0), input_evidence=dict(self.cert, consumed_records=1,
            proof_scope='real_record_from_original_fd'), operation={k:self.op[k] for k in
            ['name','implementation_source','implementation_source_sha256','binary_sha256']})
        self.receipt['operation'].update(phase='first_actual_operation', consumed_real_record=True)
        self.receipt['operation'].update(native_default_parameters=self.op['native_default_parameters'],
                                          build_flags=self.op['build_flags'])
        self.receipt['native_receipt'] = dict(status='startup_complete', phase='first_actual_operation',
            algorithm='morton_d_dim', dimension=3, declared_n=1000, declared_queries=100,
            consumed_records=1, first_record_hex=bytes(12).hex(), operation=self.op['name'],
            input_stat=dict(dev=1,ino=2,size=16020,mtime_ns=3),
            context=dict(nonce='unpredictable-session',key=self.receipt['key'],certificate=self.cert))

    def run_audit(self, receipts=None, cert=None, op=None):
        cert = self.cert if cert is None else cert
        op = self.op if op is None else op
        return audit.verify([self.pair], [self.receipt] if receipts is None else receipts,
            {audit.canonical(['disk','ESA_graph_embeddings','embedding-1']): cert},
            {audit.canonical(['disk','morton_d_dim',3,self.pair['key']['backend_profile']]): op},
            'unpredictable-session')

    def test_structural_positive_is_not_native_execution(self):
        self.assertTrue(self.run_audit()['passed'])

    def test_missing_launch_fails(self):
        r=self.run_audit([]); self.assertFalse(r['passed']); self.assertEqual(r['missing_count'],1)

    def test_duplicate_fails(self):
        self.assertFalse(self.run_audit([self.receipt,self.receipt])['passed'])

    def test_wrong_variant_same_dimension_fails(self):
        r=copy.deepcopy(self.receipt); r['key']['algorithm_variant']='Morton3D'
        self.assertFalse(self.run_audit([r])['passed'])

    def test_wrong_repetition_or_seed_fails(self):
        for field,value in [('repetition',1),('seed',42),('geometry','square'),('backend_profile','fallback')]:
            r=copy.deepcopy(self.receipt);r['key'][field]=value
            self.assertFalse(self.run_audit([r])['passed'])

    def test_wrong_actual_input_fails(self):
        for field,value in [('sha256','e'*64),('path','/fake/tiny.bin'),('inode',5),('first_record_sha256','0'*64),('n',8)]:
            r=copy.deepcopy(self.receipt);r['input_evidence'][field]=value
            self.assertFalse(self.run_audit([r])['passed'])

    def test_forged_certificate_catalog_mismatch_fails(self):
        cert=dict(self.cert,sha256='f'*64);r=copy.deepcopy(self.receipt);r['input_evidence']['sha256']='f'*64
        self.assertFalse(self.run_audit([r],cert=cert)['passed'])

    def test_header_only_or_empty_constructor_fails(self):
        for op in ['header_read','entered_adapter','empty_constructor']:
            r=copy.deepcopy(self.receipt);r['operation']['name']=op;r['operation']['consumed_real_record']=False
            self.assertFalse(self.run_audit([r])['passed'])
        r=copy.deepcopy(self.receipt);r['input_evidence']['consumed_records']=0
        self.assertFalse(self.run_audit([r])['passed'])

    def test_timeout_nonzero_or_normal_benchmark_fails(self):
        for field,value in [('timed_out',True),('returncode',101),('status','success')]:
            r=copy.deepcopy(self.receipt);r[field]=value
            self.assertFalse(self.run_audit([r])['passed'])
        r=copy.deepcopy(self.receipt);r['native_result']={'query_seconds':0.1}
        self.assertFalse(self.run_audit([r])['passed'])

    def test_unreviewed_operation_or_wrong_binary_fails(self):
        self.assertFalse(self.run_audit(op={})['passed'])
        self.assertFalse(self.run_audit(op=dict(self.op, dimension=2))['passed'])
        r=copy.deepcopy(self.receipt);r['operation']['binary_sha256']='wrong'
        self.assertFalse(self.run_audit([r])['passed'])
        r=copy.deepcopy(self.receipt);r['operation']['native_default_parameters']={'dimensions':2}
        self.assertFalse(self.run_audit([r])['passed'])
        r=copy.deepcopy(self.receipt);r['operation']['build_flags']=['-O0']
        self.assertFalse(self.run_audit([r])['passed'])

    def test_wrong_challenge_fails(self):
        r=copy.deepcopy(self.receipt);r['challenge']='replay'
        self.assertFalse(self.run_audit([r])['passed'])

    def test_controller_only_or_inconsistent_native_evidence_fails(self):
        r=copy.deepcopy(self.receipt);r.pop('native_receipt')
        self.assertFalse(self.run_audit([r])['passed'])
        for field,value in [('algorithm','Morton3D'),('first_record_hex','01'*12),('consumed_records',0)]:
            r=copy.deepcopy(self.receipt);r['native_receipt'][field]=value
            self.assertFalse(self.run_audit([r])['passed'])


if __name__ == '__main__':
    unittest.main()
