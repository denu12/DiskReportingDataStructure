"""Adapter launch plumbing must preserve every coordinate and radius bit."""
from pathlib import Path
import struct
import sys
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from benchmark_backend import prepare_format


class BackendFormat(unittest.TestCase):
    def test_two_dimensional_header_round_trip(self):
        body=struct.pack('<QQIIIIIIQQ',2,1,0,2**32-1,5,7,1,2,3,1)
        original=b'ESA2D01\0'+body
        with tempfile.TemporaryDirectory() as directory:
            directory=Path(directory);source=directory/'original';source.write_bytes(original)
            ddim=prepare_format(source,'ddim',directory/'ddim')
            self.assertEqual(ddim.read_bytes(),struct.pack('<I',2)+body)
            esa=prepare_format(ddim,'esa2d',directory/'esa')
            self.assertEqual(esa.read_bytes(),original)
            self.assertEqual(prepare_format(source,'either',directory/'unused'),source)


if __name__=='__main__':unittest.main()
