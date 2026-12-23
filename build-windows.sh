#!/usr/bin/env bash
# Builds ART for Windows (64-bit) inside an MSYS2 UCRT64 shell.
# Mirrors .github/workflows/windows.yml (x64 job). Run via build-windows.bat.
set -euo pipefail

SRC="$(cd "$(dirname "$0")" && pwd)"
WORK="$SRC/../art-build-work"
mkdir -p "$WORK"
cd "$WORK"
exec > >(tee -a "$WORK/build.log") 2>&1

step() { echo; echo "=================== $* ==================="; }
done_marker() { [ -f "$WORK/.done-$1" ]; }
mark() { touch "$WORK/.done-$1"; }

# FAST=1 (default): skip optional extras (LibRaw, OpenColorIO, CTL, Vulkan).
# The result is a normal, complete ART; only a few niche features are missing
# (newest-camera RAW decoding via LibRaw, OCIO LUTs, ACES CTL, GPU backend).
# Use "build-windows.bat full" to build everything (much slower).
FAST="${FAST:-1}"
if [ "$FAST" = "1" ]; then
  echo ">>> FAST build (optional extras skipped)"
  EXTRA_PKGS=""
  CMAKE_EXTRAS="-DENABLE_LIBRAW=0 -DENABLE_OCIO=0 -DENABLE_CTL=0 -DENABLE_VULKAN=0"
else
  echo ">>> FULL build (all optional extras)"
  EXTRA_PKGS="opencolorio vulkan-headers shaderc"
  CMAKE_EXTRAS="-DENABLE_LIBRAW=1 -DENABLE_OCIO=1 -DENABLE_CTL=1 -DCTL_INCLUDE_DIR=/usr/local/include/CTL -DENABLE_VULKAN=1"
fi

REPO=ucrt64
PFX=mingw-w64-ucrt-x86_64
REPO_VER=1.0.2
LOCAL="$(cygpath -m /usr/local)"
export PKG_CONFIG_PATH="$LOCAL/lib/pkgconfig:${PKG_CONFIG_PATH:-}"

if ! done_marker "packages-$FAST"; then
  step "1/7 Installing build tools and libraries (large download)"
  curl -fL -o "repo-$REPO.tar" \
    "https://github.com/artraweditor/msys2-repo/releases/download/$REPO_VER/repo-$REPO.tar"
  tar xf "repo-$REPO.tar"
  cat > /etc/pacman.conf <<CONF
[options]
HoldPkg     = pacman
Architecture = auto
SigLevel    = Required
LocalFileSigLevel = Optional
[msys]
Include = /etc/pacman.d/mirrorlist.msys
[custom-$REPO]
SigLevel = Optional TrustAll
Server = file://$(pwd)/repo-$REPO
CONF
  pacman --noconfirm -Sy
  pacman --noconfirm -S --needed p7zip xz
  for p in gcc cmake autotools ninja gtkmm3 lcms2 fftw lensfun mimalloc \
           $EXTRA_PKGS; do
    pacman --noconfirm -S --needed "custom-$REPO/$PFX-$p"
  done
  pacman --noconfirm -S --needed "custom-$REPO/$PFX-python" || true
  mark "packages-$FAST"
fi

if ! done_marker exiv2; then
  step "2/7 Building exiv2"
  V=0.28.8
  curl -fL -o exiv2.tar.gz "https://github.com/Exiv2/exiv2/archive/refs/tags/v$V.tar.gz"
  tar xzf exiv2.tar.gz
  mkdir -p build-exiv2 && cd build-exiv2
  cmake -GNinja -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$LOCAL" \
        -DEXIV2_ENABLE_BMFF=1 -DEXIV2_ENABLE_INIH=0 "../exiv2-$V"
  ninja install
  cd ..
  mark exiv2
fi

if [ "$FAST" != "1" ] && ! done_marker libraw; then
  step "3/7 Building LibRaw"
  rm -rf LibRaw LibRaw-master
  curl -fL -o libraw.tar.gz "https://github.com/LibRaw/LibRaw/archive/refs/heads/master.tar.gz"
  tar xzf libraw.tar.gz
  cd LibRaw-master
  autoreconf -i
  CC=gcc CXX=g++ CPPFLAGS=-DUSE_X3FTOOLS ./configure --prefix="$LOCAL"
  make -j"$(nproc)"
  make install
  cd ..
  mark libraw
fi

if [ "$FAST" != "1" ] && ! done_marker ctl; then
  step "4/7 Building CTL"
  rm -rf CTL-master build-CTL
  curl -fL -o ctl.tar.gz "https://github.com/ampas/CTL/archive/refs/heads/master.tar.gz"
  tar xzf ctl.tar.gz
  mkdir -p build-CTL && cd build-CTL
  cmake -GNinja -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$LOCAL" \
        -DCMAKE_CXX_FLAGS="-fpermissive -fms-extensions" \
        -DCTL_BUILD_TESTS=0 -DCTL_BUILD_TOOLS=0 ../CTL-master
  ninja install
  cd ..
  mark ctl
fi

step "5/7 Configuring ART"
# the build folder is kept, so running this again only recompiles what changed
mkdir -p build && cd build
cmake -GNinja -DCMAKE_BUILD_TYPE=Release $CMAKE_EXTRAS \
      -DCMAKE_LIBRARY_PATH=/usr/local/lib \
      -DBUILD_BUNDLE=1 -DENABLE_SIMDE=0 \
      "$SRC"

step "6/7 Compiling ART (this is the long step)"
ninja install

step "7/7 Creating the portable folder"
lensfun-update-data || echo "(lens database update skipped)"
cd Release
rm -rf "$WORK/bundle"
python "$SRC/tools/win/bundle_ART.py" -o "$WORK/bundle" -v -E -I -m "$(cygpath -m /)"

OUT="$SRC/../ART-portable"
rm -rf "$OUT"
cp -r "$WORK/bundle" "$OUT"
echo
echo "================================================================"
echo " DONE.  Your ART is in:  $(cygpath -w "$OUT")"
echo " Run ART.exe from that folder (you can move/copy the folder)."
echo "================================================================"
