"""Resolve current disk campaign entry points; native timing code is unchanged."""
from pathlib import Path
import shutil
import struct
import sys


def prepare_format(source,required,destination):
    """Change only the file header where an inherited driver needs another ABI."""
    source=Path(source)
    with source.open('rb') as stream:
        prefix=stream.read(8)
        actual='esa2d' if prefix==b'ESA2D01\0' else 'ddim'
        if required in ('either',actual):return source
        stream.seek(8 if actual=='esa2d' else 4)
        if actual=='ddim':
            dimension=struct.unpack('<I',prefix[:4])[0]
            if dimension!=2:raise ValueError('Only 2D headers can be converted')
        with Path(destination).open('wb') as out:
            out.write(b'ESA2D01\0' if required=='esa2d' else struct.pack('<I',2))
            shutil.copyfileobj(stream,out)
    return Path(destination)


def resolve(root,algorithm,dimension,case,temporary,bench=True,startup=False):
    root=Path(root);temporary=Path(temporary)
    from runner_dimensions import RUST,extension_dimensions,extension_backend
    from original_runner import PYTHON,FOREIGN
    from indexicon_competitors import BACKENDS as INDEXICON
    frozen=root/'build/frozen-adapters'
    required='ddim';legacy=False
    if algorithm in ('esa_kiddo','esa_nabo') or algorithm in RUST and dimension>32:
        executable=root/'build/runner-extensions/bin'/(extension_backend(algorithm)+'-d'+str(dimension))
        prefix=[str(executable)];required='either' if dimension==2 else 'ddim'
    elif algorithm in RUST:
        prefix=[str(root/'build/native-rust-20261123/target/release/original-range-check')]
    elif algorithm in PYTHON:
        prefix=[sys.executable,str(root/'src/runner/dimensional/python_check.py')]
    elif algorithm=='postgres_zrange':
        prefix=[sys.executable,str(root/'src/runner/dimensional/postgres_check.py')]
    elif algorithm in ('Morton','MortonPlusCPP'):
        prefix=[str(root/'bin/esa2d/morton_cpp')];required='either'
    elif algorithm in ('esa_sprk_RUST_EXACT','esa_sprk_RUST_EXACT_NOSIMD'):
        name='sprk_rust_exact_nosimd' if algorithm.endswith('NOSIMD') else 'sprk_rust_exact'
        prefix=[str(root/'bin/esa2d'/name)];required='either'
    elif algorithm=='esa_sprk_CHEATING_IDS_ONLY':
        prefix=[str(root/'build/ddim-rust/release/ddim-sprk-ids-check')]
    elif dimension==2 and algorithm in ('boost_lin','boost_quad','boost_star','naive','pkd'):
        prefix=[str(root/'bin/esa2d/esa_runner')];required='esa2d';legacy=True
    elif dimension==2 and algorithm in ('phtree','psi_kd','psi_orth','psi_spac_z','psi_spac_h'):
        prefix=[str(frozen/'ph-psi'/('phtree' if algorithm=='phtree' else 'psi'))];required='esa2d'
    elif dimension==2 and (algorithm.startswith('lsi_') or algorithm in ('pgm_multidimensional','cgal_rt','cgal_kd','thst_quad','thst_rtree','pam','pargeo')):
        name='spatialindex' if algorithm.startswith('lsi_') else 'thst' if algorithm.startswith('thst_') else algorithm
        prefix=[str(frozen/'parity'/name)];required='esa2d'
    elif dimension==3 and algorithm in ('phtree','psi_kd','psi_orth','psi_spac_z','psi_spac_h','pgm_multidimensional','cgal_kd'):
        name='psi' if algorithm.startswith('psi_') else 'pgm_3d' if algorithm=='pgm_multidimensional' else 'cgal_kd_3d' if algorithm=='cgal_kd' else algorithm
        prefix=[str(frozen/'ph-psi'/name)]
    elif dimension==3 and algorithm.startswith('lsi_'):
        prefix=[str(frozen/'ph-psi/lsi_3d')]
    elif dimension==2 and (algorithm.startswith('indexicon_kdtree_') or algorithm in ('indexicon_quadtree_pseudo_median','indexicon_quadtree_longest_axis','indexicon_mxcif_quadtree')):
        name='indexicon_kdtree' if algorithm.startswith('indexicon_kdtree_') else 'indexicon_mxcif' if algorithm=='indexicon_mxcif_quadtree' else 'indexicon_quadtree'
        prefix=[str(frozen/'parity'/name)];required='esa2d'
    elif dimension==3 and algorithm.startswith('indexicon_kdtree_'):
        prefix=[str(frozen/'ph-psi/indexicon_kd_3d')]
    elif algorithm in INDEXICON:
        prefix=[str(root/'build/dimensional'/('check_'+INDEXICON[algorithm]))]
    elif dimension>32 and algorithm in ('boost_lin','boost_quad','boost_star') or algorithm=='pargeo' and dimension>=3 or algorithm=='psi_orth' and dimension>8 or algorithm=='pgm_multidimensional' and dimension>32:
        prefix=[str(root/'build/runner-extensions/bin'/(extension_backend(algorithm)+'-d'+str(dimension)))]
    elif algorithm in FOREIGN:
        prefix=[str(root/'build/dimensional'/('check_'+FOREIGN[algorithm]))]
    elif algorithm in ('Morton3D','MortonPlus3D','MortonPlusDDim','morton_d_dim','esa_sprk_RUST_EXACT_3D','esa_sprk_RUST_EXACT_DDIM'):
        from backends import command
        prefix=command(algorithm)
    elif dimension==2:
        prefix=[str(root/'bin/esa2d/esa_runner')];required='esa2d';legacy=True
    else:raise ValueError('No backend for '+algorithm+' at dimension '+str(dimension))
    # Real-input startup hooks read the original ABI directly and never copy full inputs.
    native=Path(case) if startup else prepare_format(case,required,temporary/'native-input.bin')
    if legacy:return prefix+[algorithm,str(native),'bench' if bench else 'verify',str(temporary/'result.json')]
    return prefix+[str(native),algorithm]+(['--bench'] if bench else [])
