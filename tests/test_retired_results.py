"""Retiring one family must preserve other algorithms in mixed captures."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from retire_algorithm_data import content, retired

class RetiredResults(unittest.TestCase):
    def test_mixed_state_keeps_other_results_and_provenance(self):
        retained=[dict(algorithm=a,query_seconds=1,version='morton-simd-study-20261014')
                  for a in ['Morton','MortonAutoSIMD','MortonPlusCPP','Morton3D','esa_sprk_RUST_EXACT']]
        removed=[dict(algorithm=a,query_seconds=2) for a in ['MortonSIMD','MortonSIMD3D','MortonBlocksSIMD','morton_simd','esa_sprk_RUST_EXACT_NOSIMD']]
        state=dict(results=retained+removed,identity={'input_sha256':'unchanged'})
        filtered=json.loads(content(json.dumps(state),'state.json'))
        self.assertEqual(filtered,dict(results=retained,identity={'input_sha256':'unchanged'}))

    def test_compiler_diagnostic_with_shared_ids(self):
        rows = [dict(algorithm=a,query_seconds=1) for a in ('esa_sprk_RUST_EXACT','esa_sprk_CHEATING_IDS_ONLY')]
        source = json.dumps(dict(results=rows))
        self.assertEqual(json.loads(content(source,'baseline/final/state.json'))['results'],rows)
        filtered = content(source,'sprk-compiler-only-2d-20261014-static/final/state.json')
        self.assertEqual(json.loads(filtered)['results'],rows[1:])

    def test_embedded_output_and_historical_variants_are_filtered(self):
        row=dict(algorithm='MortonSIMD3D',query_seconds=.5)
        self.assertIsNone(content(json.dumps(row),'result.json'))
        self.assertEqual(json.loads(content(json.dumps({'stdout':json.dumps(row)}),'run.json')), {})
        self.assertTrue(retired('Morton (simd, 3D)'))
        self.assertFalse(retired('MortonAutoSIMD'))

if __name__=='__main__':unittest.main()
