"""Exercise archive detection on actual anonymous ZIP member bytes, without builds."""
import hashlib,os
from pathlib import Path
import sys,tempfile,unittest,zipfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from source_checkout import COMMON,DISK,source_identity

class AnonymousArchiveLayout(unittest.TestCase):
    def test_expanded_anonymous_sources_need_no_git_metadata(self):
        evidence={}
        for geometry,requirements in [('disk',COMMON+DISK),('square',COMMON)]:
            value=os.environ.get('DRR_TEST_'+geometry.upper()+'_ARCHIVE')
            if not value:self.skipTest('Set DRR_TEST_DISK_ARCHIVE and DRR_TEST_SQUARE_ARCHIVE to actual anonymous ZIPs')
            with zipfile.ZipFile(value) as archive,tempfile.TemporaryDirectory() as folder:
                root=Path(folder)
                self.assertFalse(any('.git' in Path(n).parts for n in archive.namelist()))
                for name in requirements:
                    choices=[n for n in archive.namelist() if n==name or n.endswith('/'+name)]
                    self.assertEqual(len(choices),1,name)
                    data=archive.read(choices[0]);target=root/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
                identity=source_identity(root,geometry)
                self.assertEqual(identity['source_kind'],'expanded_source_archive');self.assertIsNone(identity['git_revision'])
                for name,sha in identity['required_vendor_source_sha256'].items():self.assertEqual(sha,hashlib.sha256((root/name).read_bytes()).hexdigest())
                evidence[geometry]=identity
                (root/requirements[0]).unlink()
                with self.assertRaisesRegex(ValueError,'required expanded'):source_identity(root,geometry)
        output=os.environ.get('DRR_TEST_ARCHIVE_REPORT')
        if output:
            import json
            Path(output).write_text(json.dumps(evidence,indent=2)+'\n')

if __name__=='__main__':unittest.main()
