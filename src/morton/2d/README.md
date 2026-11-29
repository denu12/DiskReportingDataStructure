# 2D Morton

| File | Implementation | Compiler flags |
|---|---|---|
| [morton.cc](morton.cc) | Morton: 32-point ordinary C++ membership batches and iterator output | `-O3 -march=native` (BMI2) |
| [mortonplus.hpp](mortonplus.hpp) | Morton (plus): prefix lookup, splitting, bulk reporting and SIMD | `-O3 -mavx512f -mbmi2` |

All retain exact closed-ball membership on uint32 coordinates, 65-bit distance
sums, duplicate points and uint128 squared radii. Plain Morton accepts an output
iterator; Plus provides a native output buffer. Clear a reused buffer
between independent queries. The source files are standalone C++20 includes.

Build campaign backends with `bash tools/build_selected_2d.sh` from the repository
root; validate with `python tools/check_selected_2d.py`.
Tests: `morton_test.cc` and `mortonplus_test.cc`.
See the parent [license](../LICENSE) and [credits](../../../docs/THIRD_PARTY.md).
