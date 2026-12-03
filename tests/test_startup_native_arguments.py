"""Compile/run the real legacy loader; no data structure or timing is exercised."""
import json,os
from pathlib import Path
import struct,subprocess,tempfile,unittest

ROOT=Path(__file__).resolve().parents[1]
CPP=r'''
#include "benchmark/esa_campaign.hh"
#include <bit>
#include <iomanip>
#include <dlfcn.h>
#include <cstdio>
int main(int argc,char** argv){try{
 drr_audit::bind(argv[1],"esa_grid");auto d=esa_campaign::load(argv[1]);
 long double sum=0;for(auto c:d.queries)sum+=std::sqrt(static_cast<long double>(c.radius2()));
 double mean=d.queries.empty()?0:double(sum/d.queries.size());
 if(argc>2){if(std::string(argv[2])=="library"){Dl_info info{};if(!dladdr(reinterpret_cast<void*>(&std::puts),&info))return 3;drr_audit::record_loaded_backend(info.dli_fname);}drr_audit::record_radius_hint(mean,d.queries.size());drr_audit::checkpoint("test::metadata_only_no_backend");}
 std::cout<<std::setprecision(17)<<"{\"points\":"<<d.points.size()<<",\"queries\":"<<d.queries.size()<<",\"mean\":"<<mean<<",\"bits\":"<<std::bit_cast<uint64_t>(mean)<<"}\n";
 return 0;
}catch(const std::exception& e){std::cerr<<e.what();return 2;}}
'''

class RadiusHintTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.tmp=tempfile.TemporaryDirectory();cls.work=Path(cls.tmp.name)
  src=cls.work/'probe.cpp';src.write_text(CPP);cls.exe=cls.work/'probe'
  subprocess.run(['g++','-std=c++20','-O3','-I'+str(ROOT/'src'),str(src),'-o',str(cls.exe)],check=True)
 @classmethod
 def tearDownClass(cls):cls.tmp.cleanup()
 def setUp(self):
  self.input=self.work/'input.bin'
  self.input.write_bytes(struct.pack('<8sQQ4I',b'ESA2D01\0',2,2,1,2,3,4)+
   struct.pack('<IIQQ',5,6,1,0)+struct.pack('<IIQQ',7,8,9,0))
 def env(self):
  st=self.input.stat();env=dict(os.environ,DRR_STARTUP_CONTEXT=json.dumps({'nonce':'regression-only'}))
  for key,value in [('DEV',st.st_dev),('INO',st.st_ino),('SIZE',st.st_size),('MTIME_NS',st.st_mtime_ns)]:env['DRR_STARTUP_'+key]=str(value)
  return env
 def test_original_full_query_hint_preserved_with_one_real_point(self):
  normal=json.loads(subprocess.check_output([str(self.exe),str(self.input)],text=True))
  startup=json.loads(subprocess.check_output([str(self.exe),str(self.input)],env=self.env(),text=True))
  self.assertEqual(normal['mean'],2);self.assertEqual(startup['bits'],normal['bits'])
  self.assertEqual(normal['points'],2);self.assertEqual(startup['points'],1)
  self.assertEqual(startup['queries'],2)
 def test_receipt_records_actual_explicit_hint(self):
  r=json.loads(subprocess.check_output([str(self.exe),str(self.input),'receipt'],env=self.env(),text=True))
  self.assertEqual(r['constructor_parameters'],dict(radius_hint_grid=2,radius_hint_native=2/2**32,radius_hint_queries=2))
  self.assertEqual((r['declared_n'],r['declared_queries'],r['consumed_records']),(2,2,1))
 def test_truncated_remaining_query_metadata_refused(self):
  self.input.write_bytes(self.input.read_bytes()[:-1])
  process=subprocess.run([str(self.exe),str(self.input)],env=self.env(),capture_output=True,text=True)
  self.assertEqual(process.returncode,2);self.assertIn('Truncated startup query metadata',process.stderr)
 def test_inside_process_symbol_owner_is_recorded(self):
  r=json.loads(subprocess.check_output([str(self.exe),str(self.input),'library'],env=self.env(),text=True))
  self.assertEqual(len(r['loaded_backend_files']),1)
  library=r['loaded_backend_files'][0];st=Path(library['path']).stat()
  self.assertEqual((library['device'],library['inode'],library['size'],library['mtime_ns']),
                   (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns))

if __name__=='__main__':unittest.main()
