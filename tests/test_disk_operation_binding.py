"""Synthetic binding fixtures, not evidence that a compiler or backend ran."""
import copy,json,sys,tempfile,unittest,subprocess
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).parents[1]/'tools'))
import bind_disk_operations as binder
import disk_build_provenance as capture

class DiskBinding(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  self.base=Path(self.tmp.name);self.root=self.base/'disk';self.square=self.base/'square';self.report=self.base/'report'
  for p in (self.root,self.square,self.report):p.mkdir()
  def file(root,name,text='fixture'):
   p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(text);return p
  self.impl=file(self.root,'src/runner/dimensional/foreign_check.cpp')
  self.recipe=file(self.root,'tools/build_ddim.py');self.producer=file(self.root,'tools/disk_build_provenance.py')
  self.dep=file(self.root,'src/third_party/dependency.h');self.companion=file(self.square,'src/third_party/PAM/header.h')
  self.binary=file(self.root,'build/dimensional/check_boost');self.generated=file(self.root,'build/generated.h')
  self.log=file(self.report,'disk-dimensional.log')
  self.key=dict(geometry='disk',algorithm_variant='boost_lin',dimension=4,backend_profile='disk/dimensional/boost_lin',backend_parameters={'configuration':'declared_native_defaults'})
  snapshot=lambda root:dict(files={p.relative_to(root).as_posix():capture.sha(p) for p in root.rglob('*') if p.is_file() and 'build' not in p.relative_to(root).parts})
  ref=lambda name,value:capture.save(self.report/name,value)
  before=snapshot(self.root);companion=snapshot(self.square)
  self.record=dict(root=str(self.root),fresh_outputs=True,changed_preexisting_sources=[],tracked_status_after='',source_revision='fixture',
   producer=dict(path='tools/disk_build_provenance.py',sha256=capture.sha(self.producer)),
   source_before=ref('before.json',before),source_after=ref('after.json',before),
   companion_before=ref('companion-before.json',companion),companion_after=ref('companion-after.json',companion),
   environment=ref('env.json',dict(environment={})),generated_sources=ref('generated.json',{'build/generated.h':capture.sha(self.generated)}),
   artifacts=ref('artifacts.json',{str(self.binary):capture.sha(self.binary)}),runtime_libraries=ref('libraries.json',{str(self.binary):[]}),
   build_summary=ref('build.json',dict(steps=[dict(name='disk-dimensional',returncode=0,command=['python','tools/build_ddim.py'],cwd=str(self.root),log=str(self.log))])),
   step_logs={'disk-dimensional':binder.reference(self.log)})
  capture.save(self.report/'non-cmake-build-provenance.json',self.record)
  self.catalogue=dict(schema='reviewed-disk-startup-sources-v1',reviewed_source=True,capture_producer_sha256=capture.sha(self.producer),review_id='synthetic-test',
    backend_parameters={'configuration':'declared_native_defaults'},
    families={'dimensional':dict(step='disk-dimensional',recipes=['tools/build_ddim.py'],sources=['src/runner/dimensional/foreign_check.cpp'],declared_flags=['-O3','-DBACKEND_BOOST'])},
    constructors={'boost_lin':'boost::rtree<Point,linear<16>>(real point range)'},
    source_fingerprints={p.relative_to(self.root).as_posix():capture.sha(p) for p in (self.impl,self.recipe,self.producer)})
 def bind(self):
  with patch.object(binder,'definitions',return_value=[dict(key=self.key)]):return binder.bind(self.root,self.square,self.report,self.catalogue)
 def test_positive_source_recipe_artifact_binding(self):
  rows,missing=self.bind();self.assertEqual(len(rows),1);self.assertFalse(missing)
  self.assertEqual(rows[0]['build_flags'],['-O3','-DBACKEND_BOOST'])
  self.assertIn('not an exec trace',rows[0]['build_provenance']['flag_scope'])
 def test_changed_captured_dependency_in_either_root_rejected(self):
  for path in (self.dep,self.companion,self.generated):
   before=path.read_bytes();path.write_bytes(before+b'changed')
   with self.assertRaises(ValueError):self.bind()
   path.write_bytes(before)
 def test_changed_artifact_or_step_log_never_bound(self):
  for path in (self.binary,self.log):
   before=path.read_bytes();path.write_bytes(before+b'changed');rows,missing=self.bind()
   self.assertFalse(rows);self.assertEqual(len(missing),1);path.write_bytes(before)
 def test_failed_step_cannot_promote_existing_binary(self):
  summary=binder.checked_reference(self.record['build_summary']);summary['steps'][0]['returncode']=1
  self.record['build_summary']=capture.save(self.report/'build.json',summary)
  capture.save(self.report/'non-cmake-build-provenance.json',self.record)
  rows,missing=self.bind();self.assertFalse(rows);self.assertIn('did not pass',missing[0]['reason'])
 def test_unreviewed_producer_or_stale_outputs_rejected(self):
  for field,value in [('fresh_outputs',False),('producer',dict(path='tools/disk_build_provenance.py',sha256='0'*64))]:
   old=self.record[field];self.record[field]=value;capture.save(self.report/'non-cmake-build-provenance.json',self.record)
   with self.assertRaises(ValueError):self.bind()
   self.record[field]=old
  self.catalogue['reviewed_source']=False
  with self.assertRaises(ValueError):self.bind()
 def test_external_requested_root_controls_selected_dimensional_paths(self):
  for a,name in [('Morton3D','morton_3d_check'),('MortonPlus3D','morton_plus_3d_check')]:
   key=dict(self.key,algorithm_variant=a,dimension=3)
   self.assertEqual(binder.artifact_path(self.root,key,'selected3-cpp',{}),self.root/'build/dimensional'/name)
 def test_unknown_backend_parameters_not_given_fixed_reviewed_defaults(self):
  self.key['backend_parameters']['leaf']=99
  rows,missing=self.bind();self.assertFalse(rows);self.assertIn('no independently reviewed',missing[0]['reason'])
 def test_rust_declared_flags_preserve_recipe_empty_and_unset_semantics(self):
  key=dict(self.key,algorithm_variant='esa_sprk_RUST_EXACT')
  rule=dict(declared_flags=['cargo','--release'],rust_flags='shell-default')
  for env in ({},{'RUSTFLAGS':''}):self.assertIn('RUSTFLAGS=-Ctarget-cpu=native',binder.derived_flags(rule,key,env))
  self.assertIn('RUSTFLAGS=-Copt-level=1',binder.derived_flags(rule,key,{'RUSTFLAGS':'-Copt-level=1'}))
 def test_source_archive_nested_under_parent_git_does_not_inherit_identity(self):
  subprocess.run(['git','init','-q',str(self.base)],check=True)
  snapshot=capture.source_snapshot(self.root)
  self.assertIsNone(snapshot['commit']);self.assertIsNone(snapshot['tracked_status'])

if __name__=='__main__':unittest.main()
