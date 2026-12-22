#!/usr/bin/env bash
# Builds the playback test library. See README.md for the clip list.
#   clips.sh generate             make every clip FFmpeg can produce
#   clips.sh download             fetch the Dolby Vision and high-bitrate clips
#   clips.sh cut <film> <name>    copy 60 seconds of your own film into the library
#   clips.sh check                compare the library with the README list
set -euo pipefail
export SVT_LOG=1  # SVT-AV1 ignores FFmpeg's log level
here=$(cd "$(dirname "$0")" && pwd)
media=${VORTEX_MEDIA:-$here/media}
films=$media/Films
mkdir -p "$films"

secs=30
film=24000/1001
colour=(-vf setparams=range=tv:color_primaries=bt2020:color_trc=smpte2084:colorspace=bt2020nc)
x265=log-level=error:keyint=48
hdr10="$x265:hdr10=1:repeat-headers=1:master-display=G(13250,34500)B(7500,3000)R(34000,16000)WP(15635,16450)L(10000000,1):max-cll=1000,400"
hdr10_av1="mastering-display=G(0.265,0.69)B(0.15,0.06)R(0.68,0.32)WP(0.3127,0.329)L(1000,0.0001):content-light=1000,400"

ff() { ffmpeg -nostdin -hide_banner -loglevel error -y "$@"; }

# make <file> <size> <rate> <ffmpeg output options...>
# Test pattern with a running clock, and a tone that beeps every second. An existing file is kept.
make() {
  local out=$films/$1 size=$2 rate=$3; shift 3
  [ -f "$out" ] && { echo "keep  $(basename "$out")"; return; }
  echo "make  $(basename "$out")"
  ff -f lavfi -i "testsrc2=s=$size:r=$rate:d=$secs" \
     -f lavfi -i "sine=f=220:beep_factor=4:r=48000:d=$secs" \
     "$@" "$tmp/${out##*/}"
  mv "$tmp/${out##*/}" "$out"
}

generate() {
  tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
  local h264=(-c:v libx264 -preset fast -pix_fmt yuv420p)
  local hevc=(-c:v libx265 -preset fast -pix_fmt yuv420p10le -x265-params "$x265" -tag:v hvc1)
  local surround=(-af "pan=5.1|c0=c0|c1=c0|c2=c0|c3=c0|c4=c0|c5=c0")

  printf '1\n00:00:01,000 --> 00:00:10,000\nPlain SRT line\n\n2\n00:00:10,000 --> 00:00:28,000\nSecond line, é ü 日本語\n' > "$tmp/s.srt"
  cat > "$tmp/s.ass" <<'ASS'
[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, Bold, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV
Style: Default,Arial,64,&H00FFFFFF,&H00000000,0,1,3,0,2,40,40,60
Style: Sign,Arial,80,&H0000D7FF,&H00203040,-1,1,5,0,7,0,0,0

[Events]
Format: Layer, Start, End, Style, Text
Dialogue: 0,0:00:01.00,0:00:28.00,Default,Plain ASS line at the bottom
Dialogue: 1,0:00:01.00,0:00:28.00,Sign,{\pos(300,250)\frz12\fad(500,500)}Yellow, tilted, top left
ASS

  make "H264 AAC.mp4"            1920x1080 $film "${h264[@]}" -c:a aac -ac 2 -movflags +faststart
  make "H264 AC3 5.1.mkv"        1920x1080 $film "${h264[@]}" "${surround[@]}" -c:a ac3 -b:a 640k
  make "HEVC SDR AAC.mkv"        1920x1080 $film "${hevc[@]}" -c:a aac -ac 2
  make "HEVC 4K HDR10 EAC3.mkv"  3840x2160 $film "${hevc[@]}" -x265-params "$hdr10" "${colour[@]}" "${surround[@]}" -c:a eac3 -b:a 768k
  make "AV1 4K HDR10 AAC.mkv"    3840x2160 $film -c:v libsvtav1 -preset 10 -pix_fmt yuv420p10le -svtav1-params "$hdr10_av1" "${colour[@]}" -c:a aac -ac 2
  make "HEVC TrueHD 5.1.mkv"     1920x1080 $film "${hevc[@]}" "${surround[@]}" -c:a truehd -strict -2
  make "HEVC DTS 5.1.mkv"        1920x1080 $film "${hevc[@]}" "${surround[@]}" -c:a dca -b:a 1509k -strict -2
  make "H264 25 fps.mkv"         1920x1080 25 "${h264[@]}" -c:a aac -ac 2
  make "HEVC 59.94 fps.mkv"      1920x1080 60000/1001 "${hevc[@]}" -c:a aac -ac 2
  make "Subtitles SRT.mkv"       1920x1080 $film -i "$tmp/s.srt" -map 0:v -map 1:a -map 2 "${h264[@]}" -c:a aac -ac 2 -c:s srt -metadata:s:s:0 language=eng
  make "Subtitles ASS.mkv"       1920x1080 $film -i "$tmp/s.ass" -map 0:v -map 1:a -map 2 "${h264[@]}" -c:a aac -ac 2 -c:s ass -metadata:s:s:0 language=eng
  make "Several tracks.mkv"      1920x1080 $film -f lavfi -i "sine=f=660:r=48000:d=$secs" -i "$tmp/s.srt" -i "$tmp/s.srt" \
    -map 0:v -map 1:a -map 2:a -map 3 -map 4 "${h264[@]}" -c:a aac -ac 2 -c:s srt \
    -metadata:s:a:0 language=eng -metadata:s:a:1 language=fre -metadata:s:s:0 language=eng -metadata:s:s:1 language=fre \
    -disposition:a:0 default -disposition:s:1 forced

  # White flash and beep land on the same instant, once a second.
  local sync="$films/Lip sync.mkv"
  if [ -f "$sync" ]; then echo "keep  Lip sync.mkv"; else
    echo "make  Lip sync.mkv"
    ff -f lavfi -i "color=black:s=1920x1080:r=$film:d=$secs,drawbox=c=white:t=fill:enable='lt(mod(t,1),0.05)'" \
       -f lavfi -i "aevalsrc='if(lt(mod(t,1),0.05),0.5*sin(2*PI*1000*t),0)':s=48000:d=$secs" \
       "${h264[@]}" -c:a aac -ac 2 "$tmp/sync.mkv"
    mv "$tmp/sync.mkv" "$sync"
  fi

  # A small series, so the library screens have seasons and episodes to list.
  local s e dir
  for s in 1 2; do for e in 1 2 3; do
    dir="$media/Series/Vortex Test Show/Season 0$s"; mkdir -p "$dir"
    cp "$films/H264 AAC.mp4" "$dir/Vortex Test Show S0${s}E0$e.mp4"
  done; done
}

fetch() {
  local out=$films/$1 url=https://repo.jellyfin.org/test-videos/${2// /%20} sum
  [ -f "$out" ] && { echo "keep  $1"; return; }
  echo "fetch $1"
  curl -fL --progress-bar -o "$out.part" "$url"
  sum=$(curl -fsSL "$url.sha256sum" | cut -d' ' -f1)
  echo "$sum  $out.part" | shasum -a 256 -c - >/dev/null || { rm -f "$out.part"; echo "checksum failed: $1" >&2; return 1; }
  mv "$out.part" "$out"
}

download() {
  fetch "Dolby Vision 5.mp4"        "HDR/Dolby Vision/Test Jellyfin 4K DV P5.mp4"
  fetch "Dolby Vision 8.1.mp4"      "HDR/Dolby Vision/Test Jellyfin 4K DV P8.1.mp4"
  fetch "Dolby Vision 8.4.mp4"      "HDR/Dolby Vision/Test Jellyfin 4K DV P8.4.mp4"
  fetch "HEVC 4K HDR10 80 Mbps.mp4" "HDR/HDR10/HEVC/Test Jellyfin 4K HEVC HDR10 80M.mp4"
}

cut_clip() {
  ff -ss 600 -i "$1" -t 60 -map 0:v:0 -map 0:a -map '0:s?' -c copy "$films/$2.mkv"
  ffprobe -v error -show_entries stream=index,codec_name,profile,channels -of compact "$films/$2.mkv"
}

# Jellyfin strips words like "HDR10" and "AAC" from file names, so give it each clip's full name.
titles() {
  local f
  for f in "$films"/*.m[pk][4v]; do
    [ -f "$f" ] && printf '<movie><title>%s</title></movie>\n' "$(basename "${f%.*}")" > "${f%.*}.nfo"
  done
}

check() {
  local missing=0 name transfer
  while IFS= read -r name; do
    [ -f "$films/$name" ] || { echo "missing  $name"; missing=1; continue; }
    if [[ $name == *HDR10* ]]; then
      transfer=$(ffprobe -v error -select_streams v:0 -show_entries stream=color_transfer -of csv=p=0 "$films/$name")
      [ "$transfer" = smpte2084 ] || { echo "not HDR  $name"; missing=1; continue; }
    fi
    echo "ok       $name"
  done < <(sed -nE 's/^\| `([^`]+)` .*/\1/p' "$here/README.md")
  return $missing
}

case ${1:-} in
  generate) generate; titles ;;
  download) download; titles ;;
  cut) [ $# -eq 3 ] || { echo "usage: clips.sh cut <film> <name>" >&2; exit 2; }; cut_clip "$2" "$3"; titles ;;
  check) check ;;
  *) sed -n '3,6s/^# *//p' "$0"; exit 2 ;;
esac
