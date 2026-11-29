"""Canonical 2D binary routing for preparation, preflight and execution."""
def binary(algorithm):
    from retire_algorithm_data import retired
    if retired(algorithm):raise ValueError('Retired algorithm: '+algorithm)
    from original_runner import TWO_D
    if algorithm in TWO_D: return "original_runner"
    if algorithm in {'Morton3D', 'MortonPlus3D', 'esa_sprk_RUST_EXACT_3D', 'esa_sprk_RUST_EXACT_DDIM', 'MortonPlusDDim'}:
        raise ValueError("Dimensional-runner algorithm: " + algorithm)
    if algorithm in {'Morton', 'MortonPlusCPP'}:
        return 'morton_cpp'
    if algorithm == 'esa_sprk_RUST_EXACT_NOSIMD':
        return 'sprk_rust_exact_nosimd'
    if algorithm == 'esa_sprk_RUST_EXACT':
        return 'sprk_rust_exact'
    if algorithm in {'MortonAutoSIMD','MortonSplit','MortonTable','MortonBlocks','MortonBlocksSIMD','MortonLookupSplit','esa_sprk_MANUALLY_ADAPTED_INTEGER_POINTS', 'esa_sprk_FAST_EXACT', 'MortonPlusRust'}:
        raise ValueError('Retired algorithm: ' + algorithm + '; prepare a fresh campaign')
    return 'esa_runner_pargeo' if algorithm == 'pargeo' else 'esa_runner'
