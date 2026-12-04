"""A failed campaign must not prevent later requested campaigns from starting."""
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

spec=importlib.util.spec_from_file_location('public_reproduce',Path(__file__).resolve().parents[1]/'reproduce.py')
reproduce=importlib.util.module_from_spec(spec);spec.loader.exec_module(reproduce)

class CampaignContinuation(unittest.TestCase):
    def test_failed_campaign_and_missing_launcher_do_not_abort_schedule(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);square=root/'square';(square/'campaigns').mkdir(parents=True)
            (square/'campaigns/index.json').write_text(json.dumps({'campaigns':[
                {'id':'first'},{'id':'second'},{'id':'outside-paper','supplementary':True}]}))
            outcomes=[subprocess.CompletedProcess([],2),OSError('unavailable launcher')]+[subprocess.CompletedProcess([],0)]*4
            with patch.object(reproduce,'ROOT',root),patch.object(reproduce.subprocess,'run',side_effect=outcomes) as execute:
                self.assertEqual(reproduce.run_campaigns(square,'bounded-test',1),1)
            self.assertEqual(execute.call_count,6)
            rows=json.loads((root/'results/bounded-test-campaign-outcomes.json').read_text())
            self.assertEqual(rows['status'],'complete');self.assertFalse(rows['passed'])
            self.assertEqual([r['campaign'] for r in rows['campaigns']],['static','static-3d','small','d-dim','first','second'])
            self.assertEqual([r['returncode'] for r in rows['campaigns']],[2,None,0,0,0,0])
            self.assertEqual(rows['campaigns'][1]['error'],'unavailable launcher')
            for call in execute.call_args_list:self.assertFalse(call.kwargs['check'])
            with patch.object(reproduce,'ROOT',root),patch.object(reproduce.subprocess,'run') as execute:
                with self.assertRaisesRegex(ValueError,'label already exists'):
                    reproduce.run_campaigns(square,'bounded-test',1)
                execute.assert_not_called()

if __name__=='__main__':unittest.main()
