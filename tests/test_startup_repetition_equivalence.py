"""Strict sharing-contract tests. Synthetic JSON is not native execution proof."""
import copy
import unittest
import test_audit_startup_coverage as fixtures
audit=fixtures.audit


class RepetitionEquivalence(unittest.TestCase):
 def setUp(self):
  fixtures.ReceiptAudit.setUp(self);self.pair['repetitions']=[0,1,2]
  self.receipt['command']=['/real/bin/morton','/real/original.bin','morton_d_dim','--bench']
 def shared(self):
  r=copy.deepcopy(self.receipt)
  r['equivalence']=dict(basis='same_input_executable_argv_dispatch',covered_repetitions=[0,1,2],
   covered_keys=[dict(self.pair['key'],repetition=i) for i in [0,1,2]],launch_identity_sha256=audit.launch_identity(r))
  return r
 def run_shared(self,records,allow=True):
  return audit.verify([self.pair],records,
   {audit.canonical(['disk','ESA_graph_embeddings','embedding-1']):self.cert},
   {audit.canonical(['disk','morton_d_dim',3,self.pair['key']['backend_profile']]):self.op},
   'unpredictable-session',allow)
 # Override inherited structural-positive expectation: one ordinary receipt
 # does not cover the three-repetition pair without explicit sharing.
 def test_structural_positive_is_not_native_execution(self):
  result=self.run_shared([self.receipt]);self.assertFalse(result['passed']);self.assertEqual(result['missing_count'],2)
 def test_missing_launch_fails(self):
  result=self.run_shared([]);self.assertEqual(result['missing_count'],3)
 def test_one_native_event_explicitly_covers_three_slots(self):
  result=self.run_shared([self.shared()]);self.assertTrue(result['passed'])
  self.assertEqual((result['actual_processes'],result['covered_slots']),(1,3))
 def test_opt_in_required(self):
  result=self.run_shared([self.shared()],False);self.assertFalse(result['passed']);self.assertEqual(result['covered_slots'],0)
 def test_wrong_covered_repetition_set_fails(self):
  for reps in [[0],[0,1],[0,1,1],[0,1,2,3],[2,1,0]]:
   r=self.shared();r['equivalence']['covered_repetitions']=reps
   self.assertFalse(self.run_shared([r])['passed'])
 def test_wrong_covered_key_or_dispatch_fails(self):
  for field,value in [('algorithm_variant','Morton3D'),('seed',1),('dimension',4),('backend_profile','fallback'),('case','other')]:
   r=self.shared();r['equivalence']['covered_keys'][1][field]=value
   self.assertFalse(self.run_shared([r])['passed'])
 def test_changed_observed_launch_fails(self):
  r=self.shared();r['command'][-1]='--different-default';self.assertFalse(self.run_shared([r])['passed'])
 def test_raw_native_context_is_not_cloned_or_rewritten(self):
  r=self.shared();r['native_receipt']['context']['key']['repetition']=1
  self.assertFalse(self.run_shared([r])['passed'])
 def test_overlapping_shared_and_actual_repetition_fails(self):
  other=copy.deepcopy(self.receipt);other['key']['repetition']=1;other['native_receipt']['context']['key']=other['key']
  self.assertFalse(self.run_shared([self.shared(),other])['passed'])
 def test_failed_or_timeout_event_cannot_cover_slots(self):
  for field,value in [('status','invalid_native_receipt'),('timed_out',True),('returncode',101)]:
   r=self.shared();r[field]=value
   self.assertFalse(self.run_shared([r])['passed'])
