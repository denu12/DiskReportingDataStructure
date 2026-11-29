"""Keep default campaign families aligned without launching measurements."""
import json
from pathlib import Path
import sys
import unittest
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'tools'), str(ROOT/'tools/esa')]
from workloads import STATIC, STATIC_3D, DIMENSIONAL, DYNAMIC, validate_roster
from algorithm_labels import metadata
from backends import command
from importlib.util import spec_from_file_location, module_from_spec
spec = spec_from_file_location('esa_runner', ROOT/'tools/esa/run.py')
runner = module_from_spec(spec); spec.loader.exec_module(runner)

class Rosters(unittest.TestCase):
    def test_campaigns_match_defaults(self):
        for theater, expected in [('static',STATIC),('small',STATIC),('static-3d',STATIC_3D),('d-dim',DIMENSIONAL),('dynamic',DYNAMIC)]:
            validate_roster(expected)
            from campaign_paths import campaign_directory, generation_file
            manifest=json.loads((ROOT/'theaters'/theater/'theater.json').read_text())
            for name in manifest['campaigns']:
                path=generation_file(ROOT,name)
                with self.subTest(path=path):
                    definition=json.loads(path.read_text())
                    if 'algorithms' in definition:
                        from indexicon_competitors import VARIANTS, supported
                        dims=definition.get('dimensions',[c['dimension'] for c in definition.get('cases',[])])
                        roster=[a for a in expected if theater!='d-dim' or a not in VARIANTS or any(supported(a,d) for d in dims)]
                        self.assertEqual(definition['algorithms'],roster)
            for name in expected:self.assertTrue(metadata(name)['display_name'])
    def test_invalid_rosters(self):
        for names in [['Morton','Morton'], ['esa_sprk_FAST_EXACT'], ['esa_sprk'], ['MortonPlusRust'], ['Morton','MortonPlusCPP','MortonSplit','MortonTable','MortonBlocks','MortonBlocksSIMD','MortonLookupSplit','Morton3D'], ['esa_sprk_RUST_EXACT','esa_sprk_RUST_EXACT_3D','esa_sprk_CHEATING_IDS_ONLY','esa_sprk_RUST_EXACT_NOSIMD']]:
            with self.subTest(names=names), self.assertRaises(ValueError):validate_roster(names)
    def test_dimension_boundaries(self):
        from runner_dimensions import BOOST, RUST, extension_dimensions
        for algorithm in BOOST+RUST+('pargeo','pgm_multidimensional','psi_orth'):
            for dimension in extension_dimensions(algorithm):
                self.assertTrue(runner.supported(algorithm,{'dimension':dimension},False),
                                (algorithm,dimension))
        for algorithm,dimension in [('esa_orthtree',96),('pgm_multidimensional',96),('psi_orth',32)]:
            self.assertFalse(runner.supported(algorithm,{'dimension':dimension},False))
        for d in [1,2,3,4,16,17,32,33,34,96,100,128,784,960,961]:
            case={'dimension':d}
            self.assertEqual(runner.supported('MortonPlusDDim',case,False),d<=16)
            self.assertEqual(runner.supported('morton_d_dim',case,False),d<=16)
            self.assertEqual(runner.supported('esa_sprk_RUST_EXACT_3D',case,False),d==3)
            self.assertEqual(runner.supported('esa_sprk_CHEATING_IDS_ONLY',case,False),d in set(range(2,17))|{32,34,96,100,128,784,960})
        self.assertNotIn('Morton3D',DIMENSIONAL)
        self.assertNotIn('MortonPlus3D',DIMENSIONAL)
        for name in DIMENSIONAL+STATIC_3D:self.assertTrue(command(name))
    def test_retained_2d(self):
        from algorithm_backends_2d import binary
        for name in ['MortonSIMD','MortonSIMD3D','MortonBlocksSIMD']:
            with self.assertRaises(ValueError):binary(name)
            with self.assertRaises(ValueError):validate_roster([name])
            self.assertFalse(runner.supported(name,{'dimension':2},True))
        self.assertEqual(len(STATIC),49)
        self.assertTrue({'Morton','MortonPlusCPP',
            'esa_sprk_CHEATING_IDS_ONLY','esa_sprk_RUST_EXACT','esa_sprk_RUST_EXACT_NOSIMD',
            'boost_lin','boost_quad','boost_star'} <= set(STATIC))
        self.assertEqual(metadata('Morton')['display_name'],'Morton')
        self.assertEqual(binary('esa_sprk_RUST_EXACT_NOSIMD'),'sprk_rust_exact_nosimd')
        self.assertTrue(runner.supported('esa_sprk_RUST_EXACT_NOSIMD',{'dimension':2},True))
        self.assertFalse(runner.supported('esa_sprk_RUST_EXACT_NOSIMD',{'dimension':3},False))
        for name in ['MortonAutoSIMD','MortonSplit','MortonTable','MortonBlocks','MortonBlocksSIMD','MortonLookupSplit']:
            with self.subTest(name=name),self.assertRaises(ValueError):validate_roster([name])
    def test_all_competitors_enabled(self):
        self.assertEqual(json.loads((ROOT/'config/disabled-algorithms.json').read_text())['algorithms'],[])
        for roster in [STATIC,STATIC_3D,DIMENSIONAL]:
            self.assertTrue({'boost_lin','boost_quad','boost_star'}<=set(roster))

if __name__=='__main__':unittest.main()
