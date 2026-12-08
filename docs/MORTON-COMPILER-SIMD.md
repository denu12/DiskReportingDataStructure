# Morton: compiler-vectorized scan

The 2D Morton implementation in `src/morton/2d/morton.cc` searches four cells. A 32-point loop
computes independent membership flags; a second loop appends accepted points.
GCC 16 on benchmark-host generates 64-byte vectors for membership at `-O3 -march=native`.
The exact distance helper compares a 64-bit sum and its carry against the
128-bit squared radius. No handwritten SIMD or vectorization pragma is used
in the scan. The encoder retains its scalar BMI2 PDEP.

Validation covers 19,800 independent-oracle queries, duplicates, extremes and
batch tails, plus sanitized execution and the campaign runner's two input
formats. The completed seven-suite campaign has 855 final measurements for
this implementation. Other compilers may choose different instructions.
