# Third-party notices

## PyMatching Sparse Blossom

ChromaLift embeds the Sparse Blossom C++ solver from PyMatching `v2.4.0`, commit
`6f63b2b9474ba0fa7e511fe52bffdce858a06984`. Copyright 2022 PyMatching
Contributors. The source files retain their Apache-2.0 headers. The upstream
license, byte inventories and wrapped-radius patch are included in the source
tree.
[Embedded source inventory](third_party/pymatching/), [pinned PyMatching source](https://github.com/oscarhiggott/PyMatching/tree/6f63b2b9474ba0fa7e511fe52bffdce858a06984).

Higgott and Gidney describe the solver in *Sparse Blossom: correcting a
million errors per core second with minimum-weight matching*, Quantum 9,
1600 (2025). [Paper](https://doi.org/10.22331/q-2025-01-20-1600).

## Stage 1 perturbation adaptation

The seed mixing and probability-to-weight update in ChromaLift's Stage 1
perturbation are adapted from the AKTKN/PyMatching research fork commit
`40ef9296f1d73aa4d629460bdc80bcf57bb1f7b5`. Copyright 2026 PyMatching
Contributors under Apache-2.0. The adaptation keeps fixed-edge draw
positions and uses ChromaLift's private matching workspace.
[Pinned fork source](https://github.com/AKTKN/PyMatching/blob/40ef9296f1d73aa4d629460bdc80bcf57bb1f7b5/src/pymatching/sparse_blossom/driver/perturbation.cc), [fork license](https://github.com/AKTKN/PyMatching/blob/40ef9296f1d73aa4d629460bdc80bcf57bb1f7b5/LICENSE), [adapted source](cpp/search/perturbation.cc).

## pybind11

ChromaLift compiles its Python bindings with pybind11 `v3.1.0`, commit
`97bf890db679505a14dfe547a5e77bb2bd05dc90`. Copyright (c) 2016, 2017 Wenzel
Jakob. The dependency headers also carry copyright notices for the Pybind
Development Team (2016–2025), the pybind Community (2022–2025), Jason
Rhinelander (2017), Dustin Spicuzza (2023), and Hudson River Trading LLC
(2025).
The BSD-3-Clause license and disclaimer accompany source and wheel
distributions. [Bundled license](third_party/pybind11/LICENSE), [pinned pybind11 source](https://github.com/pybind/pybind11/tree/97bf890db679505a14dfe547a5e77bb2bd05dc90).

The dispatch headers `function_ref.h` and `argument_vector.h` carry copyright
notices for Meta Platforms, Inc. and affiliates. `function_ref.h` also
identifies its LLVM origin under Apache-2.0 with the LLVM exception.
[Pinned `function_ref.h`](https://github.com/pybind/pybind11/blob/97bf890db679505a14dfe547a5e77bb2bd05dc90/include/pybind11/detail/function_ref.h), [pinned `argument_vector.h`](https://github.com/pybind/pybind11/blob/97bf890db679505a14dfe547a5e77bb2bd05dc90/include/pybind11/detail/argument_vector.h), [bundled LLVM terms](third_party/pybind11/LICENSE-LLVM.txt), [LLVM license](https://llvm.org/LICENSE.txt).
