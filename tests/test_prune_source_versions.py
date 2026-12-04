"""Exact version pruning must respect follow-up provenance and geometry."""
import sys
import gzip
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import prune_superseded_results as prune


class PruneSourceVersions(unittest.TestCase):
    def setUp(self):
        self.geometry=prune.GEOMETRY
        prune.GEOMETRY='disk'
        self.selected={('example','esa_kiddo','case'):'_queue-kiddo-f64-20261129'}

    def tearDown(self):
        prune.GEOMETRY=self.geometry

    def test_timeout_followup_uses_original_implementation_version(self):
        row=dict(campaign='example',algorithm='esa_kiddo',case='case',source_run='_queue-disk-version-repair-20261123')
        self.assertTrue(prune.obsolete(row,None,'_queue-timeout-repeats-20261124',self.selected))
        row['source_run']='_queue-kiddo-f64-20261129'
        self.assertFalse(prune.obsolete(row,None,'_queue-timeout-repeats-20261124',self.selected))

    def test_same_case_in_another_campaign_is_retained(self):
        row=dict(campaign='different',algorithm='esa_kiddo',case='case')
        self.assertFalse(prune.obsolete(row,None,'original-all-2d-20261015',self.selected))

    def test_another_geometry_is_retained(self):
        row=dict(campaign='example',algorithm='esa_kiddo',case='case',repo='square')
        self.assertFalse(prune.obsolete(row,None,'original-all-2d-20261015',self.selected))

    def test_snapshot_prunes_superseded_timeout_followup_rows(self):
        with tempfile.TemporaryDirectory() as directory:
            base=Path(directory);(base/'current').mkdir()
            row=dict(campaign='example',algorithm='esa_kiddo',case='case',source_run='_queue-disk-version-repair-20261123',phase='final',status='timeout')
            content=json.dumps(row)+'\n'
            wrapper=dict(path='_queue-timeout-repeats-20261124/jobs.jsonl',content=content,original_bytes=len(content),original_sha256='source-hash')
            packed=gzip.compress((json.dumps(wrapper)+'\n').encode())
            (base/'current/metadata.jsonl.gz').write_bytes(packed)
            (base/'index.json').write_text(json.dumps(dict(bundles=[dict(path='current/metadata.jsonl.gz',sha256=hashlib.sha256(packed).hexdigest(),files=1,source_bytes=len(content),compressed_bytes=len(packed),unreadable=[])])))
            result=prune.snapshot(base,self.selected,True)
            self.assertEqual(result['stats']['measurement_rows_deleted'],1)
            value=json.loads(gzip.decompress((base/'current/metadata.jsonl.gz').read_bytes()))
            self.assertFalse(value['content'].strip())

    def test_nested_harness_failures_keep_exact_campaign_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            base=Path(directory);(base/'current').mkdir()
            row=dict(algorithm='esa_kiddo',case='case',phase='final',status='error')
            content=json.dumps(row)+'\n'
            wrapper=dict(path='_queue-measure-inexact-and-ddim-20261120/harness-format-failures/example/jobs.jsonl',content=content,original_bytes=len(content),original_sha256='source-hash')
            packed=gzip.compress((json.dumps(wrapper)+'\n').encode())
            (base/'current/metadata.jsonl.gz').write_bytes(packed)
            (base/'index.json').write_text(json.dumps(dict(bundles=[dict(path='current/metadata.jsonl.gz',sha256=hashlib.sha256(packed).hexdigest(),files=1,source_bytes=len(content),compressed_bytes=len(packed),unreadable=[])])))
            result=prune.snapshot(base,self.selected,True)
            self.assertEqual(result['stats']['measurement_rows_deleted'],1)
