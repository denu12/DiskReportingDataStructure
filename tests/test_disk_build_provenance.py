"""Capture regressions use labelled synthetic records, never native build proof."""
import json,os,struct,subprocess,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import disk_build_provenance as capture

class DiskCapture(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.base=Path(self.tmp.name)
        self.root=self.base/'disk';self.square=self.base/'square';self.report=self.base/'report'
        for root in [self.root,self.square]:
            (root/'src').mkdir(parents=True);(root/'tools').mkdir()
            (root/'src/not_in_catalog.hpp').write_text('/* independent source closure fixture */')
        self.report.mkdir()
    def begin(self,env=None):
        # Version probing is not the subject of these metadata regressions.
        result=subprocess.CompletedProcess([],0,'fixture tool version','')
        with patch.object(capture.subprocess,'run',return_value=result):return capture.begin(self.root,self.square,self.report,env or {})
    def test_existing_outputs_in_either_root_never_count_as_fresh(self):
        for root in [self.root,self.square]:
            for name in ['build','bin','toolchains']:
                path=root/name;path.mkdir()
                self.assertFalse(self.begin()['fresh'],str(path))
                path.rmdir()
        self.assertTrue(self.begin()['fresh'])
    def test_external_targets_are_fresh_only_when_absolute_and_empty(self):
        external=self.base/'outside';external.mkdir()
        for name in ['CARGO_TARGET_DIR','BAZEL_OUTPUT_ROOT']:
            self.assertTrue(self.begin({name:str(external)})['fresh'])
            (external/'compiled.o').write_bytes(b'old compiled output')
            self.assertFalse(self.begin({name:str(external)})['fresh'])
            (external/'compiled.o').unlink()
            self.assertFalse(self.begin({name:'relative-output'})['fresh'])
    def test_snapshot_uses_requested_root_and_has_non_catalogued_headers(self):
        a=capture.source_snapshot(self.root);b=capture.source_snapshot(self.square)
        self.assertEqual(a['root'],str(self.root));self.assertEqual(b['root'],str(self.square))
        self.assertIn('src/not_in_catalog.hpp',a['files'])
        (self.square/'src/not_in_catalog.hpp').write_text('changed')
        self.assertNotEqual(a['files'],capture.source_snapshot(self.square)['files'])
    def test_requirements_and_existing_catalogue_sources_cannot_be_omitted(self):
        names=['src/third_party/esa2026/python-requirements.txt','tools/esa/requirements.txt']
        for name in names:
            path=self.root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text('fixture-dependency==1\n')
        snapshot=capture.source_snapshot(self.root)
        for name in names:self.assertEqual(snapshot['files'][name],capture.sha(self.root/name))
        repo=Path(__file__).resolve().parents[1]
        catalogue=json.loads((repo/'config/reviewed-disk-startup-sources.json').read_text())
        existing={p for p in catalogue['source_fingerprints']if(repo/p).is_file()}
        self.assertFalse(existing-set(capture.source_snapshot(repo)['files']))
    def test_archive_inside_unrelated_git_parent_never_inherits_revision(self):
        subprocess.run(['git','init','-q',str(self.base)],check=True)
        subprocess.run(['git','-C',str(self.base),'-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','--allow-empty','-qm','fixture'],check=True)
        self.assertIsNone(capture.source_snapshot(self.root)['commit'])
    def test_external_bazel_configuration_is_bound_and_missing_config_refused(self):
        path=self.base/'build.bazelrc';path.write_text('build --cxxopt=-O3\n')
        started=self.begin({'BAZEL_EXTRA_RC':str(path)})
        self.assertEqual(started['configuration_files'],[dict(path=str(path),sha256=capture.sha(path))])
        path.unlink()
        with self.assertRaises(ValueError):self.begin({'BAZEL_EXTRA_RC':str(path)})
    def test_finish_tracks_companion_header_changes_and_new_source_initialization(self):
        started=self.begin();(self.square/'src/not_in_catalog.hpp').write_text('tampered consumed header')
        (self.square/'src/new_pinned_dependency.h').write_text('newly initialized source')
        log=self.report/'step.log';log.write_text('fixture only: no compiler was executed')
        summary=dict(steps=[dict(name='fixture',log=str(log),returncode=0)])
        capture.save(self.report/'build.json',summary)
        result=capture.finish(started,summary,{'units':[]})
        self.assertEqual(result['changed_companion_sources'],['src/not_in_catalog.hpp'])
        self.assertEqual(result['changed_preexisting_sources'],[])
        self.assertEqual(result['step_logs']['fixture']['sha256'],capture.sha(log))
        after=json.loads(Path(result['companion_after']['path']).read_text())
        self.assertIn('src/new_pinned_dependency.h',after['files'])
    def test_actual_inventory_schema_and_runtime_artifacts_exclude_relocatable_objects(self):
        executable=self.base/'actual-command';executable.write_text('fixture command bytes')
        build=self.root/'build';build.mkdir()
        for name,kind in [('object.o',1),('program',2),('library.so',3)]:
            header=bytearray(18);header[:4]=b'\x7fELF';header[4]=2;header[5]=1;header[16:18]=struct.pack('<H',kind)
            (build/name).write_bytes(header)
        files=capture.artifact_files(self.root,dict(units=[dict(command_template=[str(executable),'input'])]))
        self.assertIn(str(executable),files);self.assertIn(str(build/'program'),files);self.assertIn(str(build/'library.so'),files)
        self.assertNotIn(str(build/'object.o'),files)

if __name__=='__main__':unittest.main()
