#!/usr/bin/env bash
# Offline audio decoding only. No network protocols or system codecs.
set -euo pipefail
cd "$(dirname "$0")/../target/portable"
mkdir -p ffmpeg
bsdtar -C ffmpeg --strip-components=1 -xf debs/ffmpeg_*.orig.tar.xz
cd ffmpeg
export PKG_CONFIG_SYSROOT_DIR="$PWD/../sysroot"
export PKG_CONFIG_LIBDIR="$PKG_CONFIG_SYSROOT_DIR/usr/lib/x86_64-linux-gnu/pkgconfig"
# FFmpeg embeds its configure command in the final executable.
sysroot=../sysroot
ln -sfn ../lib/x86_64-linux-gnu/ld-linux-x86-64.so.2 "$sysroot/lib64/ld-linux-x86-64.so.2"
./configure --sysroot="$sysroot" --extra-cflags="-isystem $sysroot/usr/include/x86_64-linux-gnu" \
  --extra-ldflags="-L$sysroot/usr/lib/x86_64-linux-gnu -L$sysroot/lib/x86_64-linux-gnu" \
  --disable-autodetect --disable-x86asm --disable-doc --disable-network \
  --disable-everything --disable-ffplay --disable-ffprobe --disable-debug --enable-ffmpeg \
  --disable-avdevice --disable-postproc --disable-swscale --enable-libopus \
  --enable-protocol=file,pipe --enable-filter=aresample,aformat,anull,atrim \
  --enable-demuxer=ogg,wav,flac,mp3,aac,mov,matroska,aiff,amr,ac3,asf,caf,flv,avi,mpegts,mpegps \
  --enable-parser=aac,aac_latm,mpegaudio,flac,vorbis,opus,ac3 \
  --enable-decoder='pcm_*,adpcm_*,mp3*,mp2*,aac*,flac,libopus,opus,vorbis,alac,amrnb,amrwb,ac3,eac3,wmav1,wmav2' \
  --enable-encoder=pcm_f32le --enable-muxer=pcm_f32le
make -j6 ffmpeg
