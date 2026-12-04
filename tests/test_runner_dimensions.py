"""Check dispatch extensions without building or editing competitor libraries."""
from pathlib import Path
import sys
import unittest
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from runner_dimensions import extension_dimensions, RUST
from repair_runner_dimensions import rust_source, cpp_sources


class DimensionExtensions(unittest.TestCase):
    def test_kiddo_f64_keeps_native_query_and_ids(self):
        from repair_kiddo_f64 import promote_driver
        source=ROOT/'reproducibility/2026-11-22/original-native/src/third_party/esa2026-workloads/src/kiddo.rs'
        native=(ROOT/'src/runner/native-rust/main.rs').read_text()
        with tempfile.TemporaryDirectory() as directory:
            module=Path(directory)/'kiddo.rs'
            text=promote_driver(rust_source(native,'esa_kiddo',2),source,module)
            self.assertEqual(module.read_text(),source.read_text().replace('f32','f64'))
            self.assertIn('[f64;D]',text)
            self.assertIn('original_f64_api',text)
            self.assertNotIn('as f32',text)
            self.assertIn('within_unsorted::<SquaredEuclidean>',module.read_text())
            self.assertIn('b"D01\\0"',text)

    def test_nabo_only_changes_match_policy(self):
        old=(ROOT/'reproducibility/2026-11-22/original-native/src/third_party/esa2026-workloads/src/nabo.rs').read_text()
        new=(ROOT/'src/runner/native-rust/nabo_reporting.rs').read_text()
        self.assertEqual(old.count('allow_self_match: false'),1)
        self.assertEqual(new,old.replace('allow_self_match: false','allow_self_match: true').replace('include_str!("nabo.rs")','include_str!("nabo_reporting.rs")'))
        self.assertEqual(extension_dimensions('esa_nabo'),tuple(range(2,17))+(32,34,96,100,128,784,960))

    def test_native_integer_encoding_boundaries(self):
        self.assertEqual(extension_dimensions('esa_orthtree'),(34,))
        self.assertEqual(extension_dimensions('pgm_multidimensional'),(34,))
        self.assertEqual(extension_dimensions('psi_orth'),())
        self.assertIn(960,extension_dimensions('esa_grid'))
        self.assertIn(960,extension_dimensions('esa_snn_rust'))

    def test_rust_constructor_isolation_preserves_queries(self):
        original=(ROOT/'src/runner/native-rust/main.rs').read_text()
        query=original[original.index(' let batch='):original.index('fn main()')]
        for algorithm in RUST:
            dimension=extension_dimensions(algorithm)[-1]
            text=rust_source(original,algorithm,dimension)
            self.assertEqual(query,text[text.index(' let batch='):text.index('fn main()')])
            self.assertIn('run::<'+str(dimension)+'>',text)
            for other in RUST:
                self.assertEqual('"'+other+'"=>' in text,other==algorithm)

    def test_cpp_only_replaces_dispatch(self):
        original=(ROOT/'src/runner/dimensional/foreign_check.cpp').read_text()
        header=(ROOT/'src/runner/dimensional/additional_indexes.h').read_text()
        for backend,dimension in [('boost',960),('pargeo',960),('pgm_multidimensional',34),('psi_orth',16)]:
            cpp,hpp=cpp_sources(original,header,backend,dimension)
            self.assertEqual(original[original.index('int main('):],cpp[cpp.index('int main('):])
            if backend=='boost':
                self.assertEqual(original[:original.index('Query create(Data& d,const std::string& a){switch')],
                                 cpp[:cpp.index('Query create(Data& d,const std::string& a){if')])
            if backend not in ('boost','pargeo'):
                self.assertEqual(header[:header.index('#if !defined(ADDITIONAL_SPATIALINDEX)')],
                                 hpp[:hpp.rindex('Query create(')])
            self.assertRegex(cpp if backend in ('boost','pargeo') else hpp,'<'+str(dimension)+'[,>]')

    def test_psi_default_dimension_limit(self):
        from additional_competitors import supported
        self.assertTrue(supported('psi_orth',8))
        self.assertFalse(supported('psi_orth',9))
        self.assertFalse(supported('psi_orth',16))


if __name__=='__main__':unittest.main()
