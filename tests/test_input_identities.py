"""Paper input identities must be anchored in published complete-file receipts."""
import collections
import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from measurement_bundles import read_bundle


class InputIdentities(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog={(r['campaign'],r['case']):r for r in json.loads((ROOT/'campaigns/instances.json').read_text()) if not r.get('supplementary')}
        cls.identities={(r['campaign'],r['case']):r for r in json.loads((ROOT/'config/input-identities.json').read_text())['identities']}

    def test_every_paper_input_has_its_original_fingerprint(self):
        self.assertEqual(len(self.catalog),819)
        self.assertEqual(set(self.catalog),set(self.identities))
        for key,row in self.catalog.items():
            identity=self.identities[key]
            self.assertEqual(row['input_sha256'],identity['sha256'])
            self.assertRegex(row['input_sha256'],r'^[0-9a-f]{64}$')
            for field in ('dimension','n','queries'):self.assertEqual(row[field],identity[field])

    def test_fingerprints_match_all_published_repetitions(self):
        source=next(iter(self.identities.values()))['source']
        path=Path(source['bundle']);snapshot=ROOT/Path(*path.parts[:2])
        index=json.loads((snapshot/'index.json').read_text())
        bundle=next(b for b in index['bundles'] if b['path']==Path(*path.parts[2:]).as_posix())
        fingerprints=collections.defaultdict(set)
        for line in read_bundle(snapshot,bundle).decode().splitlines():
            envelope=json.loads(line)
            if envelope['path']!=source['path']:continue
            for line in envelope['content'].splitlines():
                row=json.loads(line)
                key=(row.get('campaign'),row.get('case'))
                if key in self.catalog and row.get('repo')=='disk' and row.get('algorithm')=='esa_kiddo' and row.get('phase')=='final':
                    fingerprints[key].add(row['input_sha256'])
        self.assertEqual(set(fingerprints),set(self.catalog))
        for key,hashes in fingerprints.items():self.assertEqual(hashes,{self.identities[key]['sha256']})


if __name__=='__main__':unittest.main()
