"""ESA inventory and cached-input preparation must reach metadata publication."""
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'tools/esa'), str(ROOT/'tools')]
spec = importlib.util.spec_from_file_location('esa_preparation', ROOT/'tools/esa/prepare.py')
prepare = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prepare)


class PreparationTests(unittest.TestCase):
    def test_missing_source_inventory_keeps_algorithm_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            data = Path(directory)
            result = prepare.prepare('ESA_clustering', data/'source', data/'archives', data)
            self.assertEqual(result, dict(name='ESA_clustering', ready=0, total=25, status='awaiting_data'))
            manifest = json.loads((data/'ESA_clustering/campaign.json').read_text())
            self.assertEqual(set(manifest['algorithm_metadata']), set(manifest['algorithms']))
            self.assertTrue(all(c['status']=='missing_source' for c in manifest['cases']))
            self.assertFalse((data/'ESA_clustering/prepared').exists())

    def test_ready_and_cached_input_keep_identical_native_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            data=Path(directory)
            recipe=data/'generation.json'
            recipe.write_text(json.dumps(dict(name='minimal',input_format='ddim-u32',algorithms=['boost_lin'],
                cases=[dict(id='case',dimension=3,files=dict(train=dict(path='train.csv'),query=dict(path='query.csv')))])))
            source=data/'source';source.mkdir()
            for name in ['train.csv','query.csv']:(source/name).write_text('0,0,0\n')
            native=b'unchanged native input bytes'
            def convert(case, files, output, is2d):
                output.parent.mkdir(parents=True,exist_ok=True);output.write_bytes(native)
                return dict(n=1,queries=1)
            with patch.object(prepare,'generation_file',return_value=recipe), patch.object(prepare,'convert',side_effect=convert) as conversion:
                first=prepare.prepare('minimal',source,data/'archives',data)
                second=prepare.prepare('minimal',source,data/'archives',data)
            self.assertEqual(first['status'],'ready');self.assertEqual(first,second)
            self.assertEqual(conversion.call_count,1)
            self.assertEqual((data/'minimal/prepared/case.bin').read_bytes(),native)


if __name__=='__main__':unittest.main()
