"""Known upstream and vendored Point repairs must generate identical PAM headers."""
from pathlib import Path
import sys,tempfile,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from prepare_pam_reporting import prepare

class PamPreparation(unittest.TestCase):
    def test_pinned_partial_repairs_equal_upstream_preparation(self):
        square=Path(__file__).resolve().parents[2]/'square'
        vendored=square/'src/third_party/rectangle/PAM/examples/range_query'
        if not vendored.is_dir():self.skipTest('Place the pinned companion checkout at ../square')
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);source=root/'source';examples=source/'examples/range_query'
            examples.mkdir(parents=True)
            originals={name:(vendored/name).read_text() for name in ('range_utils.h','range_tree.h')}
            self.assertIn('  c_type x, y;',originals['range_utils.h'])
            self.assertIn('    int r;',originals['range_tree.h'])
            for name,text in originals.items():(examples/name).write_text(text)
            partial=prepare(root/'partial',source)
            generated={name:(partial/name).read_text() for name in originals}
            # Reconstruct the exact three declared Point edits only. These are
            # the repairs already present in the pinned companion source.
            upstream=originals['range_utils.h'].replace('  c_type x, y;','  data_type x, y;').replace('  w_type w;','  weight w;').replace('  Point(c_type x, c_type y, w_type w)','  Point(data_type x, data_type y, weight w)')
            (examples/'range_utils.h').write_text(upstream)
            unpatched=prepare(root/'upstream',source)
            self.assertEqual(generated,{name:(unpatched/name).read_text() for name in originals})
            self.assertEqual((examples/'range_utils.h').read_text(),upstream)
            self.assertEqual((examples/'range_tree.h').read_text(),originals['range_tree.h'])
            self.assertIn('point_y(e.first.second,e.first.first)',generated['range_tree.h'])
            self.assertIn('a.rank(y2) - a.rank(y1) + size_t(a.contains(y2))',generated['range_tree.h'])
            # Previously generated exact repaired examples are also stable.
            for name,text in generated.items():(examples/name).write_text(text)
            again=prepare(root/'again',source)
            self.assertEqual(generated,{name:(again/name).read_text() for name in originals})
            (examples/'range_utils.h').write_text(upstream.replace('  data_type x, y;','  unexpected_type x, y;'))
            with self.assertRaisesRegex(RuntimeError,'Unexpected PAM source: range_utils.h'):
                prepare(root/'unknown',source)

if __name__=='__main__':unittest.main()
