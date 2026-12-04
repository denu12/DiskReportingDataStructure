"""Frozen-source generation keeps an optimizer escape before startup exit."""
import hashlib,importlib.util
from pathlib import Path
import tempfile,unittest
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('instrumentation',ROOT/'tools/startup_instrumentation.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)

class FrozenEscapeTests(unittest.TestCase):
 def check(self,relative,profile,escape,marker):
  source=ROOT/relative;original=source.read_bytes()
  with tempfile.TemporaryDirectory() as directory:
   destination=module.instrument(source,Path(directory)/'driver.cpp',ROOT,profile)
   generated=destination.read_text()
   self.assertLess(generated.index(escape),generated.index(marker))
   self.assertIn('if(drr_audit::enabled())',generated[:generated.index(marker)])
  self.assertEqual(source.read_bytes(),original)
 def test_parity_native_object_escapes(self):
  self.check('reproducibility/2026-11-22/_queue-disk-adapters-parity-20261115/foreign_check.cpp',
   'parity','asm volatile("" :: "r"(&query) : "memory")','disk::frozen_parity_selected_create')
 def test_ph_psi_search_capture_escapes(self):
  self.check('reproducibility/2026-11-22/_queue-ph-psi-2d-3d-20261115/ph_psi_followup.cpp',
   'ph-psi','asm volatile("" :: "r"(&search) : "memory")','disk::frozen_ph_psi_selected_native_constructor')

if __name__=='__main__':unittest.main()
