"""Queue builds must find restored pinned headers without using the missing workspace."""
from pathlib import Path
from types import SimpleNamespace
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from repair_runner_dimensions import cpp_command


class BuildDependencies(unittest.TestCase):
    def test_restored_pgm_headers_are_selected(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);queue=root/'queue'
            include=queue/'dependencies/pgm/build/pgm-reporting/include'
            header=include/'pgm/pgm_index_variants.hpp';header.parent.mkdir(parents=True);header.touch()
            args=SimpleNamespace(project=root,queue=queue,source=root/'source',dependencies=root/'missing')
            cmd=cpp_command(args,queue/'unit','pgm_multidimensional',queue/'binary')
            self.assertIn('-I'+str(include),cmd)
            self.assertIn('-O3',cmd)
            self.assertIn('-march=native',cmd)

    def test_psi_requires_all_three_dependency_roots(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);queue=root/'queue';include=queue/'dependencies/space-tree-lib/include'
            args=SimpleNamespace(project=root,queue=queue,source=root/'source',dependencies=root/'missing')
            for name in ['psi/kd_tree.h','parlaylib/include/parlay/primitives.h']:
                p=include/name;p.parent.mkdir(parents=True,exist_ok=True);p.touch()
            with self.assertRaisesRegex(FileNotFoundError,'libmorton'):
                cpp_command(args,queue/'unit','psi_orth',queue/'binary')
            p=include/'libmorton/include/libmorton/morton.h';p.parent.mkdir(parents=True);p.touch()
            cmd=cpp_command(args,queue/'unit','psi_orth',queue/'binary')
            for name in ['', 'parlaylib/include','libmorton/include']:
                self.assertIn('-I'+str(include/name),cmd)
            self.assertIn('-DPARLAY_SEQUENTIAL',cmd)
