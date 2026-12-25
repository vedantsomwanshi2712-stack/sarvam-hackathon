#!/bin/sh
# Real footage for the second film: free stock clips from mixkit.co (Mixkit Stock Video Free License, checked on each page).
# Put the downloaded files in a folder, named by the number at the end of their page address, then: sh clips.sh <folder>
#   the-hands-of-a-man-taking-notes-with-a-pen-99888      desk-height-view-of-woman-taking-notes-101534
#   close-up-of-hands-typing-and-using-mouse-101553       hands-of-a-person-typing-on-a-cell-phone-4915
# The people are models. Nothing in the film may say or suggest that they are disabled, or that they use the app.
from=$(cd "$1" && pwd) || exit 1
cd "$(dirname "$0")/build" && mkdir -p clips || exit 1
json=""
cut() { # name, clip, first second, frames. One source frame for each film frame, so the movement stays smooth.
  rm -rf "clips/$1"; mkdir -p "clips/$1"
  ffmpeg -y -loglevel error -ss "$3" -i "$from/$2.mp4" -frames:v "$4" -fps_mode passthrough -q:v 2 "clips/$1/%04d.jpg"
  json="$json${json:+,}\"$1\":$(ls "clips/$1" | wc -l)"
}
cut notes 99888 3 150
cut desk 101534 2.5 60
cut keys 101553 0 100
cut phone 4915 11 90
echo "{$json}" > clips/clips.json
