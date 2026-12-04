"""Detect a Git checkout versus an expanded anonymous source archive honestly."""
from pathlib import Path
import hashlib,subprocess

COMMON=('src/third_party/pgm-index/include/pgm/pgm_index_variants.hpp',
        'src/third_party/phtree-cpp/include/phtree/phtree_multimap.h',
        'src/third_party/space-tree-lib/include/psi/kd_tree.h',
        'src/third_party/space-tree-lib/include/parlaylib/include/parlay/primitives.h',
        'src/third_party/space-tree-lib/include/libmorton/include/libmorton/morton.h')
DISK=('src/third_party/psql-refine-z-range/src/udf_GenZOrderCode.sql',
      'src/third_party/libspatialindex/include/spatialindex/SpatialIndex.h')

def git_checkout(root):return (Path(root)/'.git').exists()

def source_identity(root,geometry):
    root=Path(root)
    if git_checkout(root):
        revision=subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip()
        pins=subprocess.check_output(['git','-C',str(root),'submodule','status','--recursive'],text=True).splitlines()
        return dict(source_kind='git_checkout',git_revision=revision,submodule_status=pins)
    required=COMMON+(DISK if geometry=='disk' else ())
    missing=[p for p in required if not (root/p).is_file()]
    if missing:raise ValueError('Archive lacks required expanded pinned dependencies: '+', '.join(missing))
    return dict(source_kind='expanded_source_archive',git_revision=None,git_revision_status='not exposed by archive',required_vendor_source_sha256={p:hashlib.sha256((root/p).read_bytes()).hexdigest() for p in required})
