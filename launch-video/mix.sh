#!/bin/sh
# Puts the sound under the picture at a steady loudness (-15 LUFS) and writes build/launch.mp4.
cd "$(dirname "$0")/$FILM/build" || exit 1
loud=$(ffmpeg -hide_banner -nostats -i sound.wav -af ebur128 -f null - 2>&1 | tail -12 | awk '/I:/{print $2}')
gain=$(awk "BEGIN{print -15 - ($loud)}")
ffmpeg -y -loglevel error -i picture.mp4 -i sound.wav -af "volume=${gain}dB,alimiter=limit=0.8:level=false" \
  -c:v libx264 -crf 18 -preset medium -maxrate 14M -bufsize 28M -pix_fmt yuv420p \
  -colorspace bt709 -color_primaries bt709 -color_trc bt709 -c:a aac -b:a 256k -ar 48000 -movflags +faststart launch.mp4
