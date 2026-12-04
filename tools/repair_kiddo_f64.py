"""Priority f64 Kiddo campaign; retain native strict-radius search and ID output."""
import argparse
import json
from pathlib import Path
import re
import struct
import repair_runner_dimensions as repair



def promote_driver(text, module_source, module_target):
    """Promote only coordinates/radius precision; preserve the native API calls."""
    original=module_source.read_text()
    assert 'ImmutableKdTree<f32, D>' in original
    promoted=original.replace('f32','f64')
    module_target.write_text(promoted)
    # The reporting wrapper only needs components and Clone from ESA's vector.
    vector=('pub mod dvec {#[derive(Clone,Copy)] pub struct DVec<const D:usize>{pub components:[f64;D]}'
            'impl<const D:usize>DVec<D>{pub fn new(components:[f64;D])->Self{Self{components}}}}')
    for name in ('nabo','neighbourhood','vptree','orthtree','grid','snn'):
        text=re.sub(r'^#\[path="[^"]+"\] pub mod '+name+r';\n','',text,flags=re.M)
    text,count=re.subn(r'^#\[path="[^"]+"\] pub mod dvec;',vector,text,flags=re.M)
    assert count==1
    text,count=re.subn(r'^#\[path="[^"]+"\] pub mod kiddo;',
                     '#[path='+json.dumps(str(module_target))+'] pub mod kiddo;',text,flags=re.M)
    assert count==1
    conversion='(x as f64/4294967296.0) as f32'
    assert text.count(conversion)==2,text.count(conversion)
    text=text.replace(conversion,'x as f64/4294967296.0')
    text=text.replace('original_f32_api','original_f64_api')
    assert 'within_unsorted::<SquaredEuclidean>' in promoted
    assert 'f32' not in text
    return text


def validate_binary(binary,backend,dimension,runtime):
    path=binary.parents[1]/'fixtures'/('f64-precision-d'+str(dimension)+'.bin')
    path.parent.mkdir(exist_ok=True)
    center=[1<<31]*dimension
    points=[]
    for offset in (0,0,1,2,4,128):
        point=center.copy();point[0]+=offset;points.append(point)
    with path.open('wb') as out:
        out.write(struct.pack('<IQQ',dimension,len(points),1))
        for point in points:out.write(struct.pack('<'+'I'*dimension,*point))
        out.write(struct.pack('<'+'I'*dimension,*center));out.write((9).to_bytes(16,'little'))
    # Radius three: two duplicates, distance-one and distance-two are inside.
    # f32 collapses offsets 4 and 128 at this coordinate scale; f64 must not.
    result=runtime.run_job([str(binary),str(path),'esa_kiddo'],60)
    assert result.get('status')=='success' and result.get('answers')==4,result
    repair.save(path.with_suffix('.json'),dict(result,expected_answers=4,precision='f64'))


def main():
    repair.PREDECESSORS=('drr-timeout-repeats-20261124.service',)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project',type=Path,required=True)
    parser.add_argument('--queue',type=Path,required=True)
    parser.add_argument('--source',type=Path,required=True)
    parser.add_argument('--prepare',action='store_true')
    args=parser.parse_args();args.algorithms=('esa_kiddo',);args.include_native_2d=True
    args.adapter_version='kiddo-f64-20261129';args.validate_binary=validate_binary
    existed=(args.queue/'plan.json').exists()
    plan=repair.prepare(args)
    assert len(plan['pairs'])==819,len(plan['pairs'])
    if not existed:
        for item in plan['units']:
            unit=args.queue/'drivers'/('esa_kiddo-d'+str(item['dimension']))
            driver=unit/'main.rs'
            driver.write_text(promote_driver(driver.read_text(),args.source/'kiddo.rs',unit/'kiddo.rs'))
        plan.update(precision='f64',adapter_version=args.adapter_version,
                    output_contract='point_ids_only',membership_contract='original_f64_api',
                    boundary='strict native radius; no integer post-filter')
        repair.save(args.queue/'plan.json',plan)
        repair.save(args.queue/'source-sha256.json',{str(p):repair.sha(p) for p in
                    sorted((args.queue/'drivers').rglob('*')) if p.is_file()})
    if args.prepare:
        print(json.dumps({k:v for k,v in plan.items() if k not in ('pairs','units')},indent=2));return
    try:repair.execute(args,plan)
    except Exception as exc:
        repair.save(args.queue/'status.json',dict(status='blocked',detail=repr(exc)));raise


if __name__=='__main__':main()
