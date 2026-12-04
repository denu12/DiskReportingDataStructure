"""Priority rerun: retain Nabo's native API with self/near matches enabled."""
import argparse
import json
from pathlib import Path
import struct
import repair_runner_dimensions as repair

repair.PREDECESSORS=('drr-timeout-repeats-20261124.service','drr-kiddo-f64-20261129.service')


def validate_binary(binary,backend,dimension,runtime):
    path=binary.parents[1]/'fixtures'/('near-match-d'+str(dimension)+'.bin')
    path.parent.mkdir(exist_ok=True)
    center=[1<<31]*dimension
    # Exact duplicates plus nonzero distances well below sqrt(f32::EPSILON).
    points=[]
    for i in range(64):
        p=center.copy();p[0]+=(i//2)*256;points.append(p)
    with path.open('wb') as out:
        out.write(struct.pack('<IQQ',dimension,len(points),1))
        for p in points:out.write(struct.pack('<'+'I'*dimension,*p))
        out.write(struct.pack('<'+'I'*dimension,*center));out.write((1<<40).to_bytes(16,'little'))
    result=runtime.run_job([str(binary),str(path),'esa_nabo'],60)
    assert result.get('status')=='success' and result.get('answers')==64,result
    repair.save(path.with_suffix('.json'),dict(result,expected_answers=64,
                includes_duplicates=True,includes_nonzero_near_matches=True))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project',type=Path,required=True)
    parser.add_argument('--queue',type=Path,required=True)
    parser.add_argument('--source',type=Path,required=True)
    parser.add_argument('--prepare',action='store_true')
    args=parser.parse_args();args.algorithms=('esa_nabo',);args.include_native_2d=True
    args.adapter_version='nabo-allow-self-match-20261129';args.validate_binary=validate_binary
    plan=repair.prepare(args)
    assert len(plan['pairs'])==819,len(plan['pairs'])
    if args.prepare:
        print(json.dumps({k:v for k,v in plan.items() if k not in ('pairs','units')},indent=2));return
    try:repair.execute(args,plan)
    except Exception as exc:
        repair.save(args.queue/'status.json',dict(status='blocked',detail=repr(exc)));raise


if __name__=='__main__':main()
