#!/usr/bin/env python3
"""Record sample responses from the test servers into jellyfin/ and seerr/.

Needs servers.py up and the generated clips. Tokens and secrets are replaced before saving.
"""
import http.cookiejar
import json
import re
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "servers"))
from servers import CREDENTIALS, JELLYFIN, SEERR, USERS, call, sign_in  # noqa: E402

FILM = 603  # TMDB id
hidden = {}  # real value -> placeholder


def save(name, body):
    def tidy(value, key=None):
        if isinstance(value, dict):
            return {k: tidy(v, k) for k, v in value.items()}
        if isinstance(value, list):
            return [tidy(v) for v in value]
        if key == "overview":  # written by TMDB contributors, not ours to publish
            return "Overview."
        if key in ("LocalAddress", "RemoteEndPoint"):
            return "http://192.0.2.10:8096" if key == "LocalAddress" else "192.0.2.20"
        return value

    text = json.dumps(tidy(body), indent=2, ensure_ascii=False)
    for real, placeholder in hidden.items():
        text = text.replace(real, placeholder)
    leak = re.search(r"\b(?:10|127|172|192\.168)(?:\.\d+){2,3}\b", text)
    if leak:
        sys.exit(f"{name} still contains the address {leak[0]}")
    path = HERE / f"{name}.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(text + "\n")
    print(f"{name}.json  {len(text) // 1024 + 1} KB")


def record_jellyfin(name, password):
    session = sign_in(name, password)
    token, user = session["AccessToken"], session["User"]["Id"]
    hidden[token] = "SAMPLE_TOKEN"

    def get(path):
        return call("GET", JELLYFIN + path, token=token)

    save("jellyfin/public-info", get("/System/Info/Public"))
    save("jellyfin/sign-in", session)

    views = get("/UserViews")
    save("jellyfin/libraries", views)
    library = {view["Name"]: view["Id"] for view in views["Items"]}
    listing = "sortBy=SortName&fields=Overview&enableTotalRecordCount=true"
    films = f"/Items?parentId={library['Films']}&includeItemTypes=Movie&recursive=true&{listing}&limit=5"
    save("jellyfin/films-page-1", get(films + "&startIndex=0"))
    save("jellyfin/films-page-2", get(films + "&startIndex=5"))
    series = get(f"/Items?parentId={library['Series']}&includeItemTypes=Series&recursive=true&{listing}")
    save("jellyfin/series", series)
    show = series["Items"][0]["Id"]
    seasons = get(f"/Shows/{show}/Seasons")
    save("jellyfin/seasons", seasons)
    save("jellyfin/episodes", get(f"/Shows/{show}/Episodes?seasonId={seasons['Items'][0]['Id']}"))

    every = get(f"/Items?parentId={library['Films']}&includeItemTypes=Movie&recursive=true")["Items"]
    clip = {item["Name"]: item["Id"] for item in every}
    save("jellyfin/film", get(f"/Items/{clip['Several tracks']}"))
    save("jellyfin/user-data", get(f"/UserItems/{clip['Several tracks']}/UserData"))

    # The same device profile gives a direct play for one clip and a transcode for the other.
    profile = {
        "MaxStreamingBitrate": 120_000_000,
        "DirectPlayProfiles": [{"Type": "Video", "Container": "mp4,mkv", "VideoCodec": "h264,hevc", "AudioCodec": "aac"}],
        "TranscodingProfiles": [{"Type": "Video", "Container": "mp4", "Protocol": "hls", "Context": "Streaming",
                                 "VideoCodec": "h264,hevc", "AudioCodec": "aac", "MaxAudioChannels": "2"}],
        "CodecProfiles": [], "ContainerProfiles": [],
        "SubtitleProfiles": [{"Format": "srt", "Method": "Embed"}]}
    for sample, title in (("direct-play", "H264 AAC"), ("transcode", "HEVC DTS 5.1")):
        info = call("POST", f"{JELLYFIN}/Items/{clip[title]}/PlaybackInfo", {
            "UserId": user, "MediaSourceId": clip[title], "AudioStreamIndex": 1, "DeviceProfile": profile, "MaxStreamingBitrate": 120_000_000,
            "EnableDirectPlay": True, "EnableDirectStream": True, "EnableTranscoding": True,
            "AllowVideoStreamCopy": True, "AllowAudioStreamCopy": True}, token)
        save(f"jellyfin/playback-info-{sample}", info)

    # Last, because Jellyfin keeps one token per device: approving this signs out the session above.
    waiting = call("POST", f"{JELLYFIN}/QuickConnect/Initiate")
    hidden[waiting["Secret"]] = "SAMPLE_SECRET"
    save("jellyfin/quick-connect-waiting", waiting)
    call("POST", f"{JELLYFIN}/QuickConnect/Authorize?code={waiting['Code']}", token=token)
    save("jellyfin/quick-connect-approved",
         call("GET", f"{JELLYFIN}/QuickConnect/Connect?secret={waiting['Secret']}"))


def record_seerr(name, password):
    seerr = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    save("seerr/sign-in", call("POST", f"{SEERR}/auth/jellyfin", {"username": name, "password": password}, opener=seerr))
    for sample, query in (("films", "the%20matrix"), ("series", "planet%20earth")):
        found = call("GET", f"{SEERR}/search?query={query}", opener=seerr)
        found["results"] = found["results"][:5]
        save(f"seerr/search-{sample}", found)
    request = call("POST", f"{SEERR}/request", {"mediaType": "movie", "mediaId": FILM}, opener=seerr)
    try:
        save("seerr/request-created", request)
        mine = call("GET", f"{SEERR}/user/{request['requestedBy']['id']}/requests", opener=seerr)
        save("seerr/requests", mine)
    finally:
        call("DELETE", f"{SEERR}/request/{request['id']}", opener=seerr)


user = USERS[0]
password = json.loads(CREDENTIALS.read_text())[user]
record_jellyfin(user, password)
record_seerr(user, password)
