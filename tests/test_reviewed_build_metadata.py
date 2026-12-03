"""Build-provenance transport regressions; fixtures are not compiler evidence."""
import copy,hashlib,importlib.util
from pathlib import Path
import tempfile,unittest
SPEC=importlib.util.spec_from_file_location('startup',Path(__file__).parents[1]/'tools/startup_audit.py')
startup=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(startup)

class ReviewedBuildMetadata(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
  for name in ['driver.cpp','binary','build.json','recipe.py','generated.cpp']:(self.root/name).write_text('fixture '+name)
  def evidence(name):return dict(path=name,sha256=hashlib.sha256((self.root/name).read_bytes()).hexdigest())
  self.key=dict(geometry='disk',algorithm_variant='boost_lin',dimension=4,backend_profile='disk/dimensional/boost_lin',backend_parameters={'configuration':'declared_native_defaults'})
  self.operation=dict(name='disk::foreign_selected_create(first_real_point)',implementation_source='driver.cpp',
   implementation_source_sha256=evidence('driver.cpp')['sha256'],binary_sha256=evidence('binary')['sha256'],
   build_flags=[dict(source='recipe.py',sha256=evidence('recipe.py')['sha256'])])
  self.spec=dict(self.key,**self.operation)
  self.spec.update(reviewed_real_operation=True,build_flags=['g++','-std=c++20','-O3','-DBACKEND_BOOST'],
   native_default_parameters={'constructor':'boost::rtree<Point,linear<16>>','remaining_options':'upstream defaults at captured source'},
   parameter_sources=[evidence('driver.cpp')],build_provenance=dict(returncode=0,command=['python','recipe.py'],cwd=str(self.root),
    source_revision='f'*40,build_records=[evidence('build.json')],recipes=[evidence('recipe.py')],
    generated_sources=[evidence('generated.cpp')],artifacts=[evidence('binary')]))
  self.command=[str(self.root/'binary'),'original.bin','boost_lin','--bench']
 def apply(self,spec=None):return startup.apply_reviewed_operation(self.key,self.operation,self.spec if spec is None else spec,self.root,self.command)
 def test_actual_reviewed_flags_replace_guess_without_promoting_candidate(self):
  result=self.apply();self.assertEqual(result['build_flags'],self.spec['build_flags'])
  self.assertEqual(result['controller_build_labels'],self.operation['build_flags'])
  self.assertIn('reviewed_build_provenance_sha256',result)
 def test_changed_binary_source_record_recipe_or_generated_source_refused(self):
  for name in ['binary','driver.cpp','build.json','recipe.py','generated.cpp']:
   p=self.root/name;before=p.read_bytes();p.write_bytes(before+b'changed')
   with self.assertRaises(ValueError):self.apply()
   p.write_bytes(before)
 def test_unsigned_or_invalid_provenance_never_overrides(self):
  for change in ['review','record','recipe','generated','artifact','failure','dispatch']:
   spec=copy.deepcopy(self.spec)
   if change=='review':spec['reviewed_real_operation']=False
   elif change=='dispatch':spec['algorithm_variant']='boost_star'
   elif change=='failure':spec['build_provenance']['returncode']=1
   else:
    field={'record':'build_records','recipe':'recipes','generated':'generated_sources','artifact':'artifacts'}[change]
    spec['build_provenance'].pop(field)
   with self.assertRaises(ValueError):self.apply(spec)
 def test_no_provenance_no_different_flag_override(self):
  spec=copy.deepcopy(self.spec);spec.pop('build_provenance')
  with self.assertRaises(ValueError):self.apply(spec)
 def test_actual_artifact_must_be_named_in_the_successful_build(self):
  spec=copy.deepcopy(self.spec);spec['build_provenance']['artifacts']=[spec['parameter_sources'][0]]
  with self.assertRaises(ValueError):self.apply(spec)
 def test_required_runtime_must_be_loaded_and_actual_type_must_match(self):
  ref=self.spec['parameter_sources'][0];ref=dict(ref,path=str(self.root/ref['path']))
  self.spec['required_runtime_files']=[ref]
  with self.assertRaises(ValueError):self.apply()
  self.operation['loaded_runtime_identity']={'modules':[ref]}
  self.spec['required_native_type']={'module':'real_native','qualname':'KDTree'}
  with self.assertRaises(ValueError):self.apply()
  self.operation['selected_native_type']=self.spec['required_native_type'];self.apply()
 def test_dlopen_symbol_owner_must_match_reviewed_built_library(self):
  ref=self.spec['parameter_sources'][0];ref=dict(ref,path=str(self.root/ref['path']))
  self.operation['loaded_backend_files']=[ref]
  with self.assertRaises(ValueError):self.apply()
  self.spec['allowed_dynamic_backend_files']=[ref];self.apply()

if __name__=='__main__':unittest.main()
