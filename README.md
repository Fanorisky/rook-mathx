# rook-mathx

A small C reference plugin for [Rook](https://github.com/Fanorisky/RookLang). Read [the binding](src/lib.rook) next to [the implementation](native/mathx.c). The compiler checks the binding, and the host checks the descriptor and every signature before calling `create`.

```text
import mathx
fn main() {
    print(mathx.add(20, 22))
    print(mathx.calls())
}
```

The output is 42 then 1. Each runtime has a private counter. Integer overflow raises a runtime error. `pick` accepts a Bool and two Float values. `single`, `echoText` and `echoBytes` round-trip Float32, UTF-8 text and arbitrary bytes. The host copies returned slices before the borrowed input expires.

The [independent consumer](tests/main.rook) also checks the initial state and numeric values. The [negative tests](tests) cover invalid argument types and overflow in both execution backends.

## Install and test

Use a Rook SDK with [native plugin support](https://github.com/Fanorisky/RookLang/blob/main/docs/plugins.md). The consumer needs CMake, Ninja, C17 and C++20. From an application directory, add this library and import it as shown above. Review native code before authorizing compilation or loading. Native code has process privileges.

```sh
rook add Fanorisky/rook-mathx
rook install --frozen
rook run --trust-plugins
rook build --native --trust-plugins
```

For a standalone build, extract the [public plugin SDK](https://github.com/Fanorisky/CastleVM/releases) and set `SDK` to its absolute directory. To run the entire suite, also put the matching standalone Rook SDK on `PATH`. Run these commands from this repository, with build output outside the source tree.

```sh
cmake -S . -B ../mathx-build -G Ninja -DCMAKE_PREFIX_PATH="$SDK" -DCMAKE_BUILD_TYPE=Release
cmake --build ../mathx-build
python3 tests/verify.py --sdk "$SDK"
```

Use `-DROOK_LINK_STATIC=ON` for a static archive. The suite compares independently loaded RBC and C11 with a fresh packaged VM consumer and static native build. CI uses pinned release archives without a sibling source checkout. See [CI](https://github.com/Fanorisky/rook-mathx/actions) and the [release notes](https://github.com/Fanorisky/rook-mathx/releases) for verified targets. Android API 28 and Web use build-time linking. Windows refers to Cygwin x86_64.

Binary downloads contain the independently tested shared and static libraries for one target, along with the bindings and licenses. To load one explicitly, pass its file in `lib` to `castlevm demo.rbc --trust-plugins --plugin PATH`. Use the source package for `rook add`. The binary archive's manifest describes the matching source package. Run `tests/verify.py` with `--dist ../artifacts` to reproduce the archive. CI tests the stable public plugin SDK against the earliest compatible Rook toolchain.

Original code is [MIT licensed](LICENSE).
