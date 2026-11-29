"""Prepared dimensions and implementation-aware runner dispatch extensions."""
PREPARED_DIMS = tuple(range(2, 17)) + (32, 34, 96, 100, 128, 784, 960)
HIGH_DIMS = (34, 96, 100, 128, 784, 960)
RUST = ('esa_kiddo', 'esa_nabo', 'esa_neighbourhood', 'esa_vptree',
        'esa_snn_rust', 'esa_grid', 'esa_orthtree')
BOOST = ('boost_lin', 'boost_quad', 'boost_star')


def extension_dimensions(algorithm):
    if algorithm in ('esa_nabo','esa_kiddo'):
        # Corrected self-match configuration needs fresh measurements at every D.
        return PREPARED_DIMS
    if algorithm in BOOST or algorithm in RUST[:-1]:
        return HIGH_DIMS
    if algorithm == 'esa_orthtree':
        # The unchanged implementation shifts a usize by D; D >= 64 is invalid.
        return (34,)
    if algorithm == 'pargeo':
        return tuple(d for d in PREPARED_DIMS if d >= 3)
    if algorithm == 'pgm_multidimensional':
        # Its native Morton encoding needs at least one of 64 bits per axis.
        return (34,)
    if algorithm == 'psi_orth':
        # Native `1 << D` uses signed int, in addition to exponential storage.
        return tuple(d for d in PREPARED_DIMS if 8 < d < 31)
    return ()


def extension_backend(algorithm):
    if algorithm in BOOST:
        return 'boost'
    return algorithm
