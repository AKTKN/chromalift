# Embedded PyMatching Sparse Blossom

The source pin is PyMatching `v2.4.0`, commit
`6f63b2b9474ba0fa7e511fe52bffdce858a06984`. The Apache-2.0 `LICENSE` and the
source headers supply the upstream terms and attribution. [Pinned upstream](https://github.com/oscarhiggott/PyMatching/tree/6f63b2b9474ba0fa7e511fe52bffdce858a06984), [license](LICENSE).

[`UPSTREAM.SHA256SUMS`](UPSTREAM.SHA256SUMS) and [`SHA256SUMS`](SHA256SUMS) record
the upstream and bundled hashes of the license and all 36 source files by
upstream-relative pathname. The source subset comes from
`src/pymatching/sparse_blossom/` and consists of 14 C++ translation units and 22
headers or inline source files.

| Paths | Contents |
|---|---|
| `flooder/` and `flooder_matcher_interop/` | Matching graph, regions, graph flooder, compressed edges and events |
| `matcher/`, `search/` and `tracker/` | Alternating trees, Sparse Blossom, shortest-path reconstruction and event queues |
| `arena.h`, `ints.h` and `driver/implied_weights.h` | Arena, integer types and implied-weight declarations needed by the core |

ChromaLift compiles the solver as position-independent C++20 code in a private,
hidden-visibility static library. The target-scoped definition
`pm=chromalift_private_pymatching` gives the upstream `pm` namespace a
ChromaLift-specific name. The core uses the C++ standard library. The
ChromaLift wrapper constructs matching and search graphs directly.

The ChromaLift patch uses `cumulative_time_int` for the wrapped-radius cache,
calculation and return type in `flooder/detector_node.h` and
`flooder/detector_node.cc`. Long paths can exceed the upstream signed 32-bit
radius range and stall the solver. The regression solves a 200-edge chain
with maximum-weight edges and detection events at the ends. Its correction
contains all 200 edges and has objective `3355443000` before PyMatching's
internal doubling. The two modified files retain the upstream copyright
headers and carry modification notices. The ChromaLift patch has SHA-256
`83dae8f0eb9584741959e8ca959c4874f1d5647f34d052e2a6157a54f8cc992c`.
[Wide-radius patch](patches/wide-radius.patch).

From the ChromaLift root, verify the source checkout, apply the patch and
compare every file against the bundled hashes. The last checksum command
also works offline on its own.

```sh
pymatching_checkout=$(mktemp -d)
pymatching_vendor="$PWD/third_party/pymatching"
git clone --depth 1 --branch v2.4.0 https://github.com/oscarhiggott/PyMatching.git \
  "$pymatching_checkout" &&
  test "$(git -C "$pymatching_checkout" rev-parse HEAD)" = \
    6f63b2b9474ba0fa7e511fe52bffdce858a06984 &&
  (cd "$pymatching_checkout" &&
    sha256sum -c "$pymatching_vendor/UPSTREAM.SHA256SUMS" &&
    git apply "$pymatching_vendor/patches/wide-radius.patch" &&
    sha256sum -c "$pymatching_vendor/SHA256SUMS")
(cd third_party/pymatching && sha256sum -c SHA256SUMS)
```

`LICENSE` has SHA-256
`c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4`.
The commit-qualified GitHub source archive inspected for this import had
SHA-256 `ac874ba7ee38c70a01398b356694d31c1b51a8fddfa56ccdf2378f4aca4a417a`.
The Git commit and per-file hashes identify the bundled bytes. [Source archive](https://codeload.github.com/oscarhiggott/PyMatching/tar.gz/6f63b2b9474ba0fa7e511fe52bffdce858a06984).
