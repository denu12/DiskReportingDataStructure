"""Exercise archive detection on actual anonymous ZIP member bytes, without builds."""
import hashlib,os
from pathlib import Path
import sys,tempfile,unittest,zipfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from source_checkout import COMMON,DISK,source_identity
from bootstrap_archive_dependencies import bootstrap

class AnonymousArchiveLayout(unittest.TestCase):
    def test_expanded_anonymous_sources_need_no_git_metadata(self):
        evidence={}
        for geometry,requirements in [('disk',COMMON+DISK),('square',COMMON)]:
            value=os.environ.get('DRR_TEST_'+geometry.upper()+'_ARCHIVE')
            if not value:self.skipTest('Set DRR_TEST_DISK_ARCHIVE and DRR_TEST_SQUARE_ARCHIVE to actual anonymous ZIPs')
            with zipfile.ZipFile(value) as archive,tempfile.TemporaryDirectory() as folder:
                root=Path(folder)
                self.assertFalse(any('.git' in Path(n).parts for n in archive.namelist()))
                missing=[]
                for name in requirements+('config/benchmark.json',):
                    choices=[n for n in archive.namelist() if n==name or n.endswith('/'+name)]
                    if not choices:
                        missing.append(name)
                        continue
                    self.assertEqual(len(choices),1,name)
                    data=archive.read(choices[0]);target=root/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
                self.assertEqual(set(missing), {
                    'src/third_party/space-tree-lib/include/parlaylib/include/parlay/primitives.h',
                    'src/third_party/space-tree-lib/include/libmorton/include/libmorton/morton.h'})
                with self.assertRaisesRegex(ValueError,'required expanded'):
                    source_identity(root,geometry)
                # The public archive bootstrap, not fabricated fixture headers,
                # restores the exact checksum-pinned dependency bytes. Set a
                # declared cache for offline/repeated archive tests.
                restored=bootstrap(root,cache=os.environ.get('DRR_TEST_DEPENDENCY_CACHE'),
                                   offline=os.environ.get('DRR_TEST_DEPENDENCY_OFFLINE')=='1')
                self.assertEqual(len(restored),2)
                identity=source_identity(root,geometry)
                self.assertEqual(identity['source_kind'],'expanded_source_archive');self.assertIsNone(identity['git_revision'])
                for name,sha in identity['required_vendor_source_sha256'].items():self.assertEqual(sha,hashlib.sha256((root/name).read_bytes()).hexdigest())
                evidence[geometry]={'identity':identity,'bootstrap':restored}
                (root/requirements[0]).unlink()
                with self.assertRaisesRegex(ValueError,'required expanded'):source_identity(root,geometry)
        output=os.environ.get('DRR_TEST_ARCHIVE_REPORT')
        if output:
            import json
            Path(output).write_text(json.dumps(evidence,indent=2)+'\n')

if __name__=='__main__':unittest.main()
