#!/usr/bin/env bash
# Test a fresh consumer against pinned public release archives.
set -euo pipefail
if [[ $1 == cygwin || $1 == mingw ]]; then
    export LANG=C.UTF-8
fi
if [[ $1 == cygwin ]]; then
    export PATH=/usr/bin:/bin TMPDIR=/tmp
fi
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
# Pin the oldest supported compiler for compatibility. Compile distributed
# plugins against the standalone stable ABI, independently of that runtime.
tag=plugin-sdk-v1.0.0
download() {
    local archive="$work/$2"
    curl --retry 3 -fsSL "https://github.com/Fanorisky/$1/releases/download/$tag/$2" -o "$archive"
    printf '%s  %s\n' "$3" "$archive" | "${checksum[@]}"
    tar -C "$work" -xzf "$archive"
}
checksum=(sha256sum -c -)
if ! command -v sha256sum >/dev/null; then checksum=(shasum -a 256 -c -); fi
download CastleVM rook-plugin-sdk-1.0.0.tar.gz fec9116004055a03f994f1bdf905ccac277f1020d195a311150f883abe5734a2
tag=plugin-sdk-v1.0.0-rc.1
if [[ $1 == binary ]]; then
    download RookLang rook-2.0.0-linux-x86_64.tar.gz 6f8bab018297d3a16f4ccd1478b85c5d465aedce89b31ec8387f55f133bd9770
    sdk="$work/rook-2.0.0-linux-x86_64"
else
    if [[ $1 == mingw ]]; then
        # The published preview archive predates the native Windows target.
        git clone --depth 1 --recurse-submodules https://github.com/Fanorisky/RookLang.git "$work/rook-2.0.0"
    else
        download RookLang rook-2.0.0-source.tar.gz 171c489e2f6bef7a10a57a4d1cb1e581d960adf207cca42dca5735d325dcc20a
    fi
    if [[ $1 == cygwin || $1 == mingw ]]; then
        curl --retry 3 -fsSL -o "$work/json.tar.xz" https://github.com/nlohmann/json/releases/download/v3.12.0/json.tar.xz
        echo "42f6e95cad6ec532fd372391373363b62a14af6d771056dbfc86160e6dfff7aa  $work/json.tar.xz" | sha256sum -c
        tar -C "$work" -xf "$work/json.tar.xz"
        cmake -S "$work/json" -B "$work/json-build" -G Ninja -DJSON_BuildTests=OFF
        cmake --install "$work/json-build" --prefix "$work/json-sdk"
        export CMAKE_PREFIX_PATH="$work/json-sdk"
    fi
    sdk="$work/rook-sdk"
    cmake -S "$work/rook-2.0.0" -B "$work/build" -G Ninja -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF
    cmake --build "$work/build" -j3
    cmake --install "$work/build" --prefix "$sdk"
fi
export PATH="$sdk/bin:$PATH"
python3 tests/verify.py --sdk "$work/rook-plugin-sdk-1.0.0" --dist "$PWD/dist"
