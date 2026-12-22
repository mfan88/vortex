# Test clips

Short clips that cover every format the apps must play. Video files stay out of the repository.

```sh
testing/clips/clips.sh generate
testing/clips/clips.sh download
testing/clips/clips.sh check
```

`generate` needs FFmpeg with x264, x265 and SVT-AV1. `download` fetches four clips from the [Jellyfin test videos](https://repo.jellyfin.org/test-videos/), made by Gnattu and licensed CC BY-SA 4.0. Files go to `testing/clips/media`, or to the folder in `VORTEX_MEDIA`.

The clips marked "cut" need features FFmpeg can't create. Copy 60 seconds from a disc remux you own, using the name in the table without `.mkv`:

```sh
testing/clips/clips.sh cut "/path/to/film.mkv" "Dolby Vision 7 TrueHD Atmos"
```

## Expected results

These come from engine documentation. Phase 2 replaces them with measured results. "HDR10 screen" means the monitor accepts HDR10 but not Dolby Vision.

| Clip | From | Mac and iPhone | Xiaomi TV Box S |
|---|---|---|---|
| `H264 AAC.mp4` | generate | Direct play | Direct play |
| `H264 AC3 5.1.mkv` | generate | Direct play, 5.1 kept | Direct play, mixed to stereo |
| `HEVC SDR AAC.mkv` | generate | Direct play | Direct play |
| `HEVC 4K HDR10 EAC3.mkv` | generate | Direct play in HDR10 | Direct play, screen switches to HDR10, mixed to stereo |
| `AV1 4K HDR10 AAC.mkv` | generate | Direct play with an AV1 decoder (M3, A17 Pro or newer), otherwise full transcode | Direct play in HDR10 |
| `HEVC TrueHD 5.1.mkv` | generate | Direct play, decoded to 5.1 | Direct play, decoded and mixed to stereo |
| `HEVC DTS 5.1.mkv` | generate | Direct play, decoded to 5.1 | Direct play, decoded and mixed to stereo |
| `H264 25 fps.mkv` | generate | Direct play | Direct play, output at 50 Hz if the screen allows |
| `HEVC 59.94 fps.mkv` | generate | Direct play | Direct play, output at 59.94 Hz |
| `Subtitles SRT.mkv` | generate | Direct play, text drawn on the device | Direct play, text drawn on the device |
| `Subtitles ASS.mkv` | generate | Direct play as plain text, or full transcode with styling burned in | Direct play, yellow tilted sign at top left |
| `Several tracks.mkv` | generate | English low tone by default, French high tone, switch without restarting the film | Same |
| `Lip sync.mkv` | generate | Flash and beep together | Flash and beep together after setting the audio delay |
| `Dolby Vision 5.mp4` | download | Direct play in Dolby Vision | Direct play on a Dolby Vision screen, full transcode on an HDR10 screen |
| `Dolby Vision 8.1.mp4` | download | Direct play in Dolby Vision | Direct play, shown as HDR10 on an HDR10 screen |
| `Dolby Vision 8.4.mp4` | download | Direct play in Dolby Vision | Direct play, shown as HLG on a screen without Dolby Vision |
| `HEVC 4K HDR10 80 Mbps.mp4` | download | Direct play with no rebuffering | Direct play with no rebuffering over Wi-Fi |
| `Dolby Vision 7 TrueHD Atmos.mkv` | cut | Direct play as Dolby Vision 8.1, TrueHD decoded, Atmos objects dropped | Direct play of the HDR10 base layer, mixed to stereo |
| `EAC3 Atmos.mkv` | cut | Direct play, Atmos kept | Direct play, mixed to stereo |
| `DTS-HD MA.mkv` | cut | Direct play, decoded to multichannel | Direct play, decoded and mixed to stereo |
| `Subtitles PGS.mkv` | cut | Direct play, images drawn on the device | Direct play, images drawn on the device |

`generate` also makes a six-episode "Vortex Test Show", so the library has a series to list.
