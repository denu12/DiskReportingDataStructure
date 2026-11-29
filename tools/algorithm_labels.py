"""Canonical publication labels; machine IDs remain stable for provenance."""
LABELS = {
 'Morton': 'Morton', 'MortonPlusCPP': 'Morton (plus)', 'MortonPlus3D': 'Morton (plus)', 'Morton3D': 'Morton', 'MortonPlusDDim': 'Morton (plus, d-dimensional)', 'morton_d_dim': 'MortonDDim', 'naive': 'Brute force', 'brute_force': 'Brute force',
 'boost_lin': 'Boost linear', 'boost_quad': 'Boost quadratic', 'boost_star': 'Boost R-star',
 'cgal_rt': 'CGAL range tree', 'cgal_kd': 'CGAL k-d tree',
 'thst_quad': 'THST quadtree', 'thst_rtree': 'THST R-tree',
 'pargeo': 'ParGeo', 'pam': 'PAM', 'pkd': 'Pkd-tree',
 'chan_sss': 'Chan', 'chan_sss_ddim_MANUALLY_ADAPTED': 'Chan',
 'chan_sss_dyn_ADAPTED_DYNAMIC': 'Chan',
 'ann_fr': 'ANN', 'stann_fr': 'STANN', 'stann_fr_ddim_MANUALLY_ADAPTED': 'STANN',
 'esa_sprk_RUST_EXACT_NOSIMD': 'SPRK (adapted, no SIMD)', 'esa_sprk_RUST_EXACT': 'SPRK (adapted)', 'esa_sprk_RUST_EXACT_3D': 'SPRK (adapted)',
 'esa_sprk_CHEATING_IDS_ONLY': 'SPRK (original)',
 'esa_kiddo': 'Kiddo', 'esa_nabo': 'Nabo', 'esa_neighbourhood': 'Neighbourhood',
 'esa_vptree': 'Acap VP-tree', 'esa_orthtree': 'Orthtree', 'esa_grid': 'Grid',
 'esa_sklearn_kd': 'scikit-learn k-d tree', 'esa_sklearn_ball': 'scikit-learn ball tree',
 'esa_snn': 'SNN (Python)', 'esa_snn_rust': 'SNN (Rust)', 'esa_nanoflann': 'nanoflann',
 'boost_lin_dyn': 'Boost linear', 'boost_quad_dyn': 'Boost quadratic',
 'boost_star_dyn': 'Boost R-star', 'kiddo_mutable_dyn_UPSTREAM': 'Kiddo mutable',
 'nanoflann_dyn_UPSTREAM': 'nanoflann', 'pkd_dyn_UPSTREAM': 'Pkd-tree',
 'thst_rtree_dyn_UPSTREAM': 'THST R-tree', 'thst_quad_dyn_UPSTREAM': 'THST quadtree',
}
from additional_competitors import LABELS as ADDITIONAL_LABELS, metadata as additional_metadata
LABELS.update(ADDITIONAL_LABELS)
LABELS['esa_sprk_RUST_EXACT_DDIM']='SPRK (native f64, exact d-dimensional)'
LABELS['postgres_zrange']='PostgreSQL Z-range refinement'
LOCAL = {'Morton','Morton3D','morton_d_dim','naive','brute_force'}
REIMPLEMENTED = {'chan_sss','chan_sss_ddim_MANUALLY_ADAPTED','chan_sss_dyn_ADAPTED_DYNAMIC'}
MODIFIED = {'pargeo','stann_fr','stann_fr_ddim_MANUALLY_ADAPTED',
            'esa_sprk_RUST_EXACT','esa_kiddo','esa_grid','esa_neighbourhood'}
PATCHED = {'esa_kiddo','esa_grid','esa_neighbourhood'}

def metadata(algorithm):
    if algorithm == 'esa_sprk_RUST_EXACT_DDIM':
        return dict(display_name=LABELS[algorithm],
                    provenance='unchanged native f64 SPRK with timed exact integer filter and coordinate output',
                    source_repairs=False, output_contract='integer_points', membership_contract='closed_integer_ball')
    if algorithm == 'pam':
        return dict(display_name='PAM (repaired)', provenance='original PAM range tree with documented example repairs and full-width coordinates', source_repairs=True, output_contract='integer_points', membership_contract='closed_integer_ball')
    from original_runner import REPORTING
    if algorithm in REPORTING:
        return dict(display_name=LABELS[algorithm]+' (adapted)', provenance='original search adapted for fixed-radius point-ID reporting; exact integer arithmetic', source_repairs=True, output_contract='point_ids_only', membership_contract='closed_integer_ball')
    if algorithm == 'postgres_zrange':
        return dict(display_name=LABELS[algorithm], provenance='unmodified Sugiura-Ishikawa SQL with PostgreSQL B-tree and exact ball-filter adapter', source_repairs=False, output_contract='point_ids_only', membership_contract='original_sql_refinement_with_exact_integer_ball_filter')
    if algorithm in ADDITIONAL_LABELS: return additional_metadata(algorithm)
    from original_runner import RUST, PYTHON, UNSUPPORTED
    label = LABELS[algorithm]
    if algorithm in UNSUPPORTED and algorithm not in LOCAL and algorithm not in {'esa_sprk_CHEATING_IDS_ONLY','esa_sprk_RUST_EXACT_NOSIMD','esa_sprk_RUST_EXACT','esa_sprk_RUST_EXACT_3D','MortonPlusCPP','MortonPlus3D','MortonPlusDDim'}:
        label += ' (adapted)'
    provenance = ('local d-dimensional extension using the ESA authors MortonPlus techniques' if algorithm == 'MortonPlusDDim' else
                  'local 3D extension of the ESA authors MortonPlus' if algorithm == 'MortonPlus3D' else
                  'local 3D extension of the ESA authors Rust IntegerPointSprk' if algorithm == 'esa_sprk_RUST_EXACT_3D' else
                  'C++ port of the ESA authors MortonPlus' if algorithm == 'MortonPlusCPP' else
                  'ESA authors Rust integer reporting adaptation' if algorithm in {'esa_sprk_RUST_EXACT','esa_sprk_RUST_EXACT_NOSIMD'} else
                  'local implementation' if algorithm in LOCAL else
                  'local implementation of published technique' if algorithm in REIMPLEMENTED else
                  'modified upstream source and local adapter' if algorithm in MODIFIED else
                  'unmodified upstream Boost R-tree with local geometry predicate and native point output' if algorithm.startswith('boost_') else
                  'upstream index with local adapter')
    if algorithm in RUST: provenance='unmodified ESA source modules and unpatched dependencies; native indices'
    if algorithm == 'esa_kiddo': provenance='unpatched Kiddo native API; ESA reporting wrapper promoted to f64; native indices'
    if algorithm == 'esa_nabo': provenance='unpatched Nabo native API; ESA reporting wrapper with self matches enabled; native indices'
    if algorithm in UNSUPPORTED: provenance='original API unsupported for range reporting; adapted implementation excluded'
    return dict(display_name=label, provenance=provenance,
                source_repairs=False if algorithm in RUST | {'pargeo','pam'} else algorithm in PATCHED,
                output_contract=('point_ids_only' if algorithm in RUST | PYTHON | {'ann_fr','pargeo','esa_sprk_CHEATING_IDS_ONLY'} else 'point_ids_and_distances' if algorithm=='esa_nanoflann' else 'floating_points' if algorithm=='cgal_kd' else 'integer_points'),
                membership_contract='expanded_f64_ball' if algorithm == 'esa_sprk_CHEATING_IDS_ONLY' else 'original_f64_api' if algorithm == 'esa_kiddo' else 'original_f32_api' if algorithm in RUST else 'original_f64_api' if algorithm in PYTHON | {'ann_fr','esa_nanoflann','cgal_kd'} else 'original_pargeo_api' if algorithm=='pargeo' else 'original_pam_api' if algorithm=='pam' else 'closed_integer_ball')

def display_name(algorithm):
    return metadata(algorithm)['display_name']
