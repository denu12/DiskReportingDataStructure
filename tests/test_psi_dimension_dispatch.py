"""Run against an explicitly compiled PSI binary; never launch paper workloads."""
import json,os
from pathlib import Path
import struct,subprocess,tempfile,unittest

@unittest.skipUnless(os.environ.get('PSI_GUARD_BINARY'),'Set PSI_GUARD_BINARY to the newly built combined PSI executable')
class PsiDimensionDispatch(unittest.TestCase):
    def run_case(self,dimension,algorithm):
        # Duplicates, a boundary point, and three small closed-ball queries.
        points=[tuple((1<<31)+offset for _ in range(dimension))for offset in (0,0,256,512,768)]
        queries=[(points[0],0),(points[0],dimension*256**2),(points[-1],0)]
        expected=sum(sum((p[a]-center[a])**2 for a in range(dimension))<=radius
                     for center,radius in queries for p in points)
        with tempfile.TemporaryDirectory()as tmp:
            path=Path(tmp)/'tiny.bin'
            with path.open('wb')as stream:
                stream.write(struct.pack('<IQQ',dimension,len(points),len(queries)))
                for point in points:stream.write(struct.pack('<'+'I'*dimension,*point))
                for center,radius in queries:
                    stream.write(struct.pack('<'+'I'*dimension,*center));stream.write(radius.to_bytes(16,'little'))
            env=dict(os.environ,PARLAY_NUM_THREADS='1',OMP_NUM_THREADS='1')
            env.pop('DRR_STARTUP_CONTEXT',None)
            result=subprocess.run([os.environ['PSI_GUARD_BINARY'],str(path),algorithm],env=env,capture_output=True,text=True,timeout=15)
        return result,expected
    def assert_correct(self,dimension,algorithm):
        result,expected=self.run_case(dimension,algorithm)
        self.assertEqual(result.returncode,0,result.stderr)
        payload=json.loads(result.stdout)
        self.assertEqual(payload['status'],'success');self.assertEqual(payload['dimension'],dimension)
        self.assertEqual(payload['queries'],3);self.assertEqual(payload['answers'],expected)
    def test_default_orth8_reports_correctly(self):self.assert_correct(8,'psi_orth')
    def test_orth9_is_explicitly_unsupported(self):
        result,_=self.run_case(9,'psi_orth')
        self.assertNotEqual(result.returncode,0)
        self.assertIn('Unsupported PSI orth_tree dimension',result.stderr)
    def test_kd9_and16_compile_and_report_correctly(self):
        for dimension in (9,16):
            with self.subTest(dimension=dimension):self.assert_correct(dimension,'psi_kd')
    def test_existing_spac2_and3_report_correctly(self):
        for dimension in (2,3):
            for algorithm in ('psi_spac_z','psi_spac_h'):
                with self.subTest(dimension=dimension,algorithm=algorithm):self.assert_correct(dimension,algorithm)
    def test_spac9_and16_remain_unsupported(self):
        for dimension in (9,16):
            for algorithm in ('psi_spac_z','psi_spac_h'):
                with self.subTest(dimension=dimension,algorithm=algorithm):
                    result,_=self.run_case(dimension,algorithm)
                    self.assertNotEqual(result.returncode,0)

if __name__=='__main__':unittest.main()
