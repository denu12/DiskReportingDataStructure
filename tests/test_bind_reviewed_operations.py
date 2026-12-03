"""Adversarial provenance tests; fabricated fixtures are not build evidence."""
import copy
import importlib.util
from pathlib import Path
import tempfile
import unittest

SPEC=importlib.util.spec_from_file_location('binder',Path(__file__).parents[1]/'tools/bind_reviewed_operations.py')
binder=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(binder)


class BindingTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        for path in ['tools/build_receipts.py','src/square/main.cpp','src/square/case.hpp','compiler','build/square_scan']:
            p=self.root/path;p.parent.mkdir(parents=True,exist_ok=True);p.write_text('fixture '+path)
        producer={'path':'tools/build_receipts.py','sha256':binder.sha(self.root/'tools/build_receipts.py')}
        sources={p:binder.sha(self.root/p) for p in ['src/square/main.cpp','src/square/case.hpp']}
        self.template=dict(geometry='square',algorithm_variant='scan',dimension=2,backend_profile='square/scan',
            target='square_scan',backend_parameters={'configuration':'declared_native_defaults'},
            native_default_parameters={'predicate':'closed_box_contains','index':'none'},
            name='square::Box::contains(first_real_point,first_real_query)',implementation_source='src/square/main.cpp',
            compile_flags=['-O3','-DNDEBUG','-std=gnu++20'],source_fingerprints=sources,
            review_id='synthetic-test-only',review_scope='not native evidence')
        self.config=dict(schema_version=1,build_receipt_producer=producer,templates=[self.template])
        compiler=dict(path=str(self.root/'compiler'),sha256=binder.sha(self.root/'compiler'),version='fixture')
        argv=[compiler['path'],'-I'+str(self.root/'src'),'-O3','-DNDEBUG','-std=gnu++20','-c',str(self.root/'src/square/main.cpp'),'-o','main.o']
        self.receipt=dict(schema_version=1,producer=producer,build_id='synthetic-test-only',target='square_scan',
            root=str(self.root),cwd=str(self.root/'build'),command=['cmake','--build','build','--clean-first','--target','square_scan'],
            returncode=0,fresh_build=True,passed=True,source_snapshot_equal=True,started_ns=1,finished_ns=2,
            compiler=compiler,source_fingerprints=sources,
            dependency_fingerprints={str(self.root/p):h for p,h in sources.items()},
            compile_commands=[dict(target='square_scan',argv=argv,source=str(self.root/'src/square/main.cpp'),output='main.o')],
            artifacts=[dict(target='square_scan',path=str(self.root/'build/square_scan'),sha256=binder.sha(self.root/'build/square_scan'))])

    def bind(self,receipt=None,config=None):
        return binder.bind(self.config if config is None else config,
            [self.receipt if receipt is None else receipt],{'square':self.root},self.root)

    def test_structural_positive_is_not_compilation(self):
        rows=self.bind();self.assertEqual(len(rows),1);self.assertTrue(rows[0]['reviewed_real_operation'])

    def test_inline_implementation_header_is_not_translation_unit(self):
        self.template['implementation_source']='src/square/case.hpp'
        self.template['translation_unit']='src/square/main.cpp'
        row=self.bind()[0]
        self.assertEqual(row['implementation_source'],'src/square/case.hpp')

    def test_changed_source_or_header_fails(self):
        for path in ['src/square/main.cpp','src/square/case.hpp']:
            p=self.root/path;original=p.read_bytes();p.write_bytes(original+b'changed')
            with self.assertRaises(ValueError):self.bind()
            p.write_bytes(original)

    def test_wrong_flags_fails(self):
        r=copy.deepcopy(self.receipt);r['compile_commands'][0]['argv'].insert(1,'-mavx512f')
        with self.assertRaises(ValueError):self.bind(r)

    def test_wrong_target_fails(self):
        for field in ['target','command','compile_commands','artifacts']:
            r=copy.deepcopy(self.receipt)
            if field=='target':r[field]='square_morton'
            elif field=='command':r[field][-1]='square_morton'
            else:r[field][0]['target']='square_morton'
            with self.assertRaises(ValueError):self.bind(r)

    def test_changed_binary_compiler_or_capture_source_fails(self):
        for path in ['build/square_scan','compiler','tools/build_receipts.py']:
            p=self.root/path;original=p.read_bytes();p.write_bytes(original+b'changed')
            with self.assertRaises(ValueError):self.bind()
            p.write_bytes(original)

    def test_missing_dependency_or_source_record_fails(self):
        for field in ['source_fingerprints','dependency_fingerprints']:
            r=copy.deepcopy(self.receipt);r[field]={}
            with self.assertRaises(ValueError):self.bind(r)

    def test_stale_failed_or_unpinned_build_fails(self):
        for field,value in [('returncode',1),('passed',False),('fresh_build',False),('source_snapshot_equal',False),('build_id','')]:
            r=copy.deepcopy(self.receipt);r[field]=value
            with self.assertRaises(ValueError):self.bind(r)
        c=copy.deepcopy(self.config);c['build_receipt_producer']['sha256']=None
        with self.assertRaises(ValueError):self.bind(config=c)
        r=copy.deepcopy(self.receipt);r['command'].remove('--clean-first')
        with self.assertRaises(ValueError):self.bind(r)

    def test_changed_or_unrecorded_parameter_dependency_fails(self):
        p=self.root/'parameters.hpp';p.write_text('reviewed dependency')
        self.template['dependency_fingerprints']={str(p):binder.sha(p)}
        with self.assertRaises(ValueError):self.bind()
        self.receipt['dependency_fingerprints'][str(p)]=binder.sha(p)
        self.assertEqual(len(self.bind()),1)
        p.write_text('changed dependency')
        with self.assertRaises(ValueError):self.bind()

    def test_include_injection_and_duplicate_route_fail(self):
        r=copy.deepcopy(self.receipt);r['compile_commands'][0]['argv'].insert(1,'-I/other/headers')
        with self.assertRaises(ValueError):self.bind(r)
        self.config['templates'].append(copy.deepcopy(self.template))
        with self.assertRaises(ValueError):self.bind()

    def test_all_target_capture_and_compiler_list(self):
        r=copy.deepcopy(self.receipt);r['target']='cmake-all';r['compiler']=[r['compiler']]
        self.assertEqual(len(self.bind(r)),1)
        r['command'][-1]='wrong_target'
        with self.assertRaises(ValueError):self.bind(r)

    def test_cross_version_parameter_rule_records_actual_header(self):
        p=self.root/'boost/parameters.hpp';p.parent.mkdir();p.write_text('default_min_elements = 4;')
        self.template['dependency_parameter_rules']=[dict(suffix='boost/parameters.hpp',required_regexes=['default_min_elements = 4'])]
        with self.assertRaises(ValueError):self.bind()
        self.receipt['dependency_fingerprints'][str(p)]=binder.sha(p)
        self.assertEqual(len(self.bind()),1)
        p.write_text('default_min_elements = 8;')
        self.receipt['dependency_fingerprints'][str(p)]=binder.sha(p)
        with self.assertRaises(ValueError):self.bind()

    def test_native_linked_backend_identity_required(self):
        p=self.root/'libbackend.so';p.write_text('fixture native backend')
        self.template['runtime_library_names']=['libbackend']
        with self.assertRaises(ValueError):self.bind()
        self.receipt['artifacts'][0]['runtime_libraries']=[dict(path=str(p),soname='libbackend.so',sha256=binder.sha(p))]
        self.assertEqual(len(self.bind()),1)
        p.write_text('changed native backend')
        with self.assertRaises(ValueError):self.bind()


if __name__=='__main__':unittest.main()
