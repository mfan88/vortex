# Playback

Rules for the playback session on Mac, iOS and Android TV. Both apps follow this file and share no code.

- **Session**: the only code that talks to the video engine, reports to Jellyfin and stops transcodes. Screens send it commands and render its state.
- **Engine**: the player behind an interface (AetherEngine or plain AVPlayer on Apple, Media3 on Android TV).
- Choosing a step, building the format list and timing reports are pure functions, tested without a device.
- Server behaviour was read from the Jellyfin 12.4 source and its published OpenAPI file. The playback info, reporting and stop controllers are identical in 12.0. It has not been run against a live server yet. Unverified items are under [Open points](#open-points).
- Values marked † are starting values. Phase 2 measurements set the final ones.
- Jellyfin positions are in ticks: 10,000 ticks = 1 ms.

## 1. States

| State | Meaning | Can move to |
|---|---|---|
| `idle` | Nothing loaded | `preparing` |
| `preparing` | Reading the resume point, detecting formats, asking for playback info | `loading`, `recovering`, `suspended`, `failed`, `idle` |
| `loading` | Engine is opening the stream, no first frame yet | `playing`, `paused`, `preparing`, `recovering`, `suspended`, `failed`, `idle` |
| `playing` | Picture and sound are advancing | `paused`, `buffering`, `preparing`, `recovering`, `suspended`, `ended`, `failed`, `idle` |
| `paused` | Stopped by the viewer or the system, stream still open | `playing`, `buffering`, `preparing`, `recovering`, `suspended`, `failed`, `idle` |
| `buffering` | Seeking, or the buffer ran dry while the server is reachable | `playing`, `paused`, `preparing`, `recovering`, `suspended`, `ended`, `failed`, `idle` |
| `recovering` | Server unreachable and the buffer is empty | `loading`, `playing`, `paused`, `preparing`, `suspended`, `failed`, `idle` |
| `suspended` | The system is stopping the app. Engine released, transcode stopped, position kept | `preparing`, `idle` |
| `ended` | Reached the end of the file | `preparing`, `idle` |
| `failed` | Cannot continue without the viewer | `preparing` (retry), `idle` |

1. Any other transition is a bug: log it and ignore it.
2. Stepping down, changing a track that needs a new stream, and retrying all go back through `preparing`.
3. Play or pause is stored as an intent, separate from the state. After `loading`, `buffering`, `recovering` or a step down, the session returns to `playing` or `paused` according to that intent.
4. Commands run one at a time. Each pass through `preparing` gets a new attempt number, and results from an older attempt are discarded.
5. One session exists at a time. Starting another video, including the next episode, first runs the full stop in section 6.

## 2. Commands and observable state

| Command | Effect |
|---|---|
| `start(item, source?, position?, audio?, subtitle?)` | New session. No position means resume (section 8) |
| `play`, `pause` | Set the intent and report at once |
| `seek(position)` | Clamp to the duration, seek in the current stream. Several quick seeks collapse into the last one |
| `selectAudio(index)`, `selectSubtitle(index or off)` | Switch in the engine when the current stream contains the track, otherwise ask for playback info again at the same position |
| `setAudioDelay(ms)` | Android TV only. Applies at once, without restarting the stream |
| `retry` | From `failed` only. Same position. Keeps the floor after a `network` error, otherwise starts again from step 1 |
| `stop` | Accepted in every state, always ends in `idle` |

Screens can observe:

- state, play intent, position, duration, buffered position
- audio and subtitle tracks, and the selected ones
- current step, and the list of step-down records (section 3)
- actual output: container, video codec, resolution, frame rate, HDR format, audio codec, channels, bitrate
- error: `network`, `signIn`, `notAllowed`, `notFound`, `noPlayableStream` or `server`, and whether retry makes sense

## 3. The four steps

| Step | Name | Server work |
|---|---|---|
| 1 | Direct play | None, original file |
| 2 | Remux | New container, picture and sound copied |
| 3 | Audio-only transcode | Picture copied, sound converted |
| 4 | Full transcode | Picture converted. Sound may be too |

### Choosing a step

The session keeps a **floor**: the highest-quality step it may still ask for. It starts at 1 and only moves down.

| Floor | `EnableDirectPlay` | `AllowVideoStreamCopy` | `AllowAudioStreamCopy` |
|---|---|---|---|
| 1 | true | true | true |
| 2 | false | true | true |
| 3 | false | true | false |
| 4 | false | false | false |

Always send `MediaSourceId` and `AudioStreamIndex`, read from the item's media streams. Without them, a file whose audio track has no default flag skips the server's audio check, so it answers direct play even when the profile lacks that codec. Seen on 12.4 with DTS, TrueHD and AC-3.

`EnableDirectStream` and `EnableTranscoding` are always true. The server can answer with a lower step than the floor, never a higher one. Work out the step from the chosen media source:

1. `SupportsDirectPlay` is true: step 1.
2. Otherwise `TranscodingUrl` is set. Take the lower of the floor and:
   - step 4 if `TranscodeReasons` has a video reason (`Video…NotSupported` except `VideoCodecTagNotSupported`, plus `RefFramesNotSupported`, `AnamorphicVideoNotSupported`, `InterlacedVideoNotSupported`) or `ContainerBitrateExceedsLimit`, or if the selected subtitle has `DeliveryMethod` `Encode`
   - step 3 if it has an audio reason (`Audio…`, `SecondaryAudioNotSupported`)
   - step 2 for anything else
3. Neither: `failed` with `noPlayableStream`.

That result is a prediction. Once the stream plays, confirm it from `TranscodingInfo` (`IsVideoDirect`, `IsAudioDirect`) in `GET /Sessions?deviceId=…`. The confirmed step is the one shown and used below.

`SupportsDirectStream` is not a remux signal. The server only sets it together with `SupportsDirectPlay`. A remux always arrives as a `TranscodingUrl`.

### When to step down

Step down when the server is reachable and:

- the engine cannot open, parse or decode the stream, or loses its decoder
- picture or sound is missing although the file has that track
- there is no first frame within 15 s† (30 s† on step 4)
- the stream URL returns an HTTP error other than 401, 403 or 404, twice in a row

Do **not** step down for:

- an unreachable server: recover (section 7)
- 401: `failed` with `signIn`. 403: `notAllowed`. Item gone: `notFound`
- a 404 on a transcode URL: ask for playback info once more at the same floor, then treat it as a failure
- a slow connection: see below

### How to step down

1. Save the position. Before the first frame, use the position that was asked for.
2. Release the engine, then stop the transcode (section 6).
3. Set the floor to the failed step + 1. Past 4, go to `failed` with `noPlayableStream`.
4. Record it: from, to, position, time, cause (`decode`, `open`, `missingTrack`, `timeout`, `http`), engine error code, and the server's `TranscodeReasons`.
5. Ask for playback info with the new floor and open the result at the saved position, with the same tracks and play intent.

Each failure moves down exactly one step. A step that failed is not tried again unless the viewer presses retry, so there are at most three step downs. The server choosing a lower step by itself (for example after a track change) is recorded with its reasons but does not move the floor, so changing back can restore quality.

If the user lacks the server's video transcoding permission, step 4 still copies the picture. When `TranscodingInfo` shows this and the stream fails, go to `failed` with `notAllowed`.

### Slow connection

Measure before playing with `GET /Playback/BitrateTest?size=…` and reuse the result while the network stays the same. Always send `MaxStreamingBitrate`: 80%† of the measurement, or 120 Mbps† if the test fails. The server answers with step 4 when the file exceeds it.

If the buffer runs dry 3 times in 5 minutes† while the server is reachable, measure again and ask for playback info with the lower limit at the same position. Do this at most twice per session. The limit never goes up during a session, and the floor does not change.

## 4. Format detection

Build a new `DeviceProfile` at every `preparing` and always send it. Without one, the server may use an old saved profile or skip the compatibility check.

1. Ask the system what this device, screen and audio output support now. Never look formats up by device model.
2. Keep only what the engine can also play. For AetherEngine that includes what it repackages or decodes itself.
3. Remove formats on the short known-bad device list, and formats the viewer turned off. Neither list may add a format.

| | Apple | Android TV |
|---|---|---|
| Video decoders | `VTIsHardwareDecodeSupported` plus the engine's own decoders | `MediaCodecList` or Media3's `MediaCodecUtil`: profile, level, size, frame rate |
| HDR | `AVPlayer.eligibleForHDRPlayback`. `availableHDRModes` is deprecated since iOS 26 and does not exist on macOS | `Display.Mode.getSupportedHdrTypes()` on API 34+, `Display.getHdrCapabilities()` below |
| Audio output | `AVAudioSession.maximumOutputNumberOfChannels` on iOS | Media3 `AudioCapabilities.getCapabilities(context, attributes, routedDevice)` |
| Refresh rates | Not needed | `Display.getSupportedModes()` |

- `DirectPlayProfiles` and `CodecProfiles` describe the original file. Limit HDR with a `VideoRangeType` condition.
- `TranscodingProfiles` use HLS. The server copies DTS, TrueHD, FLAC, ALAC and Opus into HLS only with `mp4` segments. With `ts` it copies only AAC, AC-3, E-AC-3 and MP3.
- `SubtitleProfiles` list what the app draws itself (SRT, PGS, and ASS where supported) as `Embed` and `External`. Anything else is burned in, which means step 4.
- A screen without Dolby Vision plays profiles 7 and 8 as HDR10 where the file includes it. Profile 5 has no HDR10 layer and needs step 4.
- If the screen or audio output changes during a video, keep playing. If the engine then fails, rebuild the profile and use the normal step-down rules.

Android TV MVP:

- Decode all audio on the device and mix to stereo with the centre channel kept clear. No passthrough, so decoders decide which audio formats are listed, not the output.
- Match the video's frame rate before the first frame, where the display has a matching mode at the same resolution. Media3 only does seamless switches, so for HDMI set its strategy to `VIDEO_CHANGE_FRAME_RATE_STRATEGY_OFF` and set `preferredDisplayModeId`. Restore the original mode on stop.

## 5. Jellyfin calls

Sign requests with `Authorization: MediaBrowser Client="…", Device="…", DeviceId="…", Version="…", Token="…"`. The older headers and `api_key` are off by default in 12.0. The device ID stays the same between launches.

| When | Call |
|---|---|
| Resume point | `GET /UserItems/{itemId}/UserData` → `PlaybackPositionTicks` |
| Every `preparing` | `POST /Items/{itemId}/PlaybackInfo`, everything in the body. Returns `MediaSources`, `ErrorCode` and a new `PlaySessionId` |
| Step 1 stream | `GET /Videos/{itemId}/stream?static=true&mediaSourceId=…&playSessionId=…`. Supports range requests |
| Steps 2 to 4 stream | `TranscodingUrl`, joined to the server address and otherwise unchanged |
| First frame | `POST /Sessions/Playing` |
| During playback | `POST /Sessions/Playing/Progress` |
| Leaving | `POST /Sessions/Playing/Stopped`. Also stops the transcode for its `PlaySessionId` |
| Stopping a transcode without leaving | `DELETE /Videos/ActiveEncodings?deviceId=…&playSessionId=…` |
| Checking the actual step | `GET /Sessions?deviceId=…` → `TranscodingInfo` |
| Checking the server is reachable | `GET /System/Ping` |

- `DELETE /Videos/ActiveEncodings` and the HLS routes still exist in 12.4, but 12.0 removed them from the published API. The Swift (3.4.0) and Kotlin (1.9.4) SDKs do not include the delete call, so write that request by hand. If it returns 404, send `Stopped` with `Failed: true` instead.
- The HLS playlist covers the whole video and ignores a start time. Open it and seek to the position; the server starts encoding there.
- `TranscodingUrl` contains the user's token. Never log or display a stream URL.

### Progress reports

1. Send `Playing` at the first frame, once until the next `Stopped`. Each one adds to the play count, so after a step down send `Progress` with the new `PlaySessionId` instead. After a suspension or a retry, `Stopped` was already sent, so send `Playing` again.
2. Send `Progress` every 5 s in `playing`, `paused` and `buffering`, and at once on play, pause, seek, track change and step change. This saves the position and keeps the transcode alive. The server ends an HLS transcode after 60 s without contact.
3. Send `ItemId`, `MediaSourceId`, `PlaySessionId`, `PositionTicks`, `IsPaused`, `CanSeek`, `AudioStreamIndex`, `SubtitleStreamIndex` (-1 for off) and `PlayMethod` in every report.
4. `PlayMethod` is `DirectPlay` on step 1 and `Transcode` on steps 2 to 4. With any other value the server drops the `TranscodingInfo` the info panel needs.
5. Until the engine has reached the start or seek position, report that target, never 0. A report near 0 erases the resume point.
6. One report in flight at a time. If one fails, drop it and send the current position next time. Reports never block or stop playback.

## 6. Stopping

Order matters, because a late segment request makes the server start the transcode again:

1. Release the engine and cancel its requests.
2. Send `Stopped`, or the `DELETE` call when the session continues.
3. Forget the `PlaySessionId`.

| Event | Call |
|---|---|
| Viewer leaves, next episode, app closes normally | `Stopped` with the position |
| End of the file | `Stopped` with the duration as position |
| `failed` after playback had started | `Stopped` with the last position |
| `failed` before the first frame | `Stopped` with `Failed: true` |
| Suspension | `Stopped` with the position |
| Step down, slow-connection change, or track change needing a new stream | `DELETE` for the old `PlaySessionId`, if it was on steps 2 to 4 |

- `Stopped` without `PositionTicks` marks the video as watched and clears the resume point. Always include it unless `Failed` is true.
- With `Failed: true` the server stops the transcode and leaves the saved position alone.
- **Suspension** means iOS entering the background without playing, Android `onStop`, or Mac sleep. On iOS, wrap the stop in `beginBackgroundTask`. On return, go to `preparing` at the saved position with the same floor, paused.
- If `Stopped` fails, retry for 60 s†. After that send it with `Failed: true` at the next chance, so an old position cannot overwrite a newer one from another device.
- **Crash or power loss**: the server can keep the transcode alive for up to about 11 minutes, because it advances the position itself until its idle check. So save the item ID, media source ID and `PlaySessionId` on the device when a stream opens, and delete them after a successful stop. At launch, if a record exists, send `Stopped` with `Failed: true` for it before anything else plays.

## 7. Network drops

1. Buffer at least 15 s† ahead, with a size limit in bytes on Android TV (2 GB devices). During a drop, keep playing from the buffer. Enter `recovering` only when it is empty.
2. On a connection error or timeout, call `/System/Ping`. If it answers, the server is reachable and section 3 applies.
3. If not, retry after 1, 2, 4 and then every 5 s, and immediately when the system reports a network change.
4. When the server answers, continue in the same stream at the same position. The server restarts a transcode that has ended when the next segment is requested. If the engine cannot continue, reopen the same URL and seek.
5. If the URL no longer works, ask for playback info at the same floor. A network drop never moves the floor or counts as a step down.
6. After 60 s† in `recovering`, go to `failed` with `network` and keep the position for `retry`.
7. Send one `Progress` report as soon as the connection is back.

## 8. Resume

1. Read `PlaybackPositionTicks` from the server at each `start`. Do not trust a cached value from a list screen.
2. 0, or a position past the duration, starts from the beginning. An explicit position always wins.
3. The first frame shown is at the resume position, never a flash of the opening.
4. The server decides what can be resumed. By default it stores 0 below 5% of the running time, marks the video watched above 90%, and never keeps a position for videos under 5 minutes. Test resume with longer files.

## 9. Stability targets

Proposed. Phase 2 sets the final numbers.

| Measure | Target |
|---|---|
| Start of a direct-play video on the home network | Under 3 s |
| Seek in a direct-play video | Under 2 s |
| Dropped frames in a two-hour 4K film | Under 0.1% |
| Sound and picture drift after two hours | Under 40 ms |
| 10-second network drop | Recovers by itself at the same position |
| Resume point after a crash or power loss | Within 10 s, inside the server's resume range (section 8) |
| Transcodes left running after leaving a video | None |

HDR, frame rate, lip sync and dropped frames count as passed only when checked on real hardware.

## Open points

1. Run every call in section 5 against a live 12.4 server, especially the hand-written `DELETE` and the crash clean-up.
2. HLS segments: `mp4` or `ts` for each device. Test both in Phase 2.
3. AetherEngine: which errors it reports for open, decode and network failures, and what it adds to the format list.
4. Channel count of the Mac's audio output: which API to use. `AVAudioSession` does not exist on macOS.
5. iOS: does sound continue when the screen locks or the app goes to the background? Until decided, it stops and section 6 applies.
6. The 5% rule means a crash in the first minutes loses the position (6 minutes of a two-hour film). Accept it, or lower the server's minimum resume percentage.
7. After a crash with no relaunch, the server sends its own stop at the last reported position. It could overwrite newer progress from another device.
