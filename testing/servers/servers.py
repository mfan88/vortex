#!/usr/bin/env python3
"""Start the Jellyfin and Seerr test servers, ready for sign-in.

  servers.py up      start both, and set them up on the first run
  servers.py down    stop both, keep their data
  servers.py reset   delete both servers' data and the saved passwords
"""
import http.cookiejar
import json
import os
import secrets
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
CREDENTIALS = HERE / "credentials.json"  # gitignored
MEDIA = Path(os.environ.get("VORTEX_MEDIA", HERE.parent / "clips/media"))
JELLYFIN = "http://localhost:18096"
SEERR = "http://localhost:15055/api/v1"
ADMIN = "vortex-admin"
USERS = ["tester-one", "tester-two"]
CLIENT = 'MediaBrowser Client="Vortex test setup", Device="script", DeviceId="vortex-test-setup", Version="1"'


def compose(*args):
    subprocess.run(["docker", "compose", "-f", HERE / "compose.yaml", *args], check=True)


def call(method, url, body=None, token=None, opener=urllib.request.build_opener()):
    headers = {"Content-Type": "application/json"}
    if url.startswith(JELLYFIN):
        headers["Authorization"] = CLIENT + (f', Token="{token}"' if token else "")
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(url, data, headers, method=method)
    try:
        with opener.open(request, timeout=30) as response:
            text = response.read()
    except urllib.error.HTTPError as error:
        sys.exit(f"{method} {url.split('?')[0]} returned {error.code}: {error.read().decode()[:300]}")
    return json.loads(text) if text else None


def wait_for(name, url, key):
    for _ in range(90):
        try:
            with urllib.request.urlopen(url, timeout=5) as response:
                answer = json.load(response)
            if key in answer:  # Jellyfin answers without it while it is still starting
                return answer
        except (OSError, ValueError):
            pass
        time.sleep(2)
    sys.exit(f"{name} did not answer at {url}. Check: docker compose -f {HERE}/compose.yaml logs")


def sign_in(name, password):
    return call("POST", f"{JELLYFIN}/Users/AuthenticateByName", {"Username": name, "Pw": password})


def set_up_jellyfin(passwords):
    call("GET", f"{JELLYFIN}/Startup/User")  # creates the first user
    call("POST", f"{JELLYFIN}/Startup/Configuration", {
        "ServerName": "Vortex Test", "UICulture": "en-US",
        "MetadataCountryCode": "CA", "PreferredMetadataLanguage": "en"})
    call("POST", f"{JELLYFIN}/Startup/User", {"Name": ADMIN, "Password": passwords[ADMIN]})
    call("POST", f"{JELLYFIN}/Startup/Complete")
    token = sign_in(ADMIN, passwords[ADMIN])["AccessToken"]

    for name in USERS:
        call("POST", f"{JELLYFIN}/Users/New", {"Name": name, "Password": passwords[name]}, token)

    # No online lookups: the clips are not real films, and results should not change between runs.
    offline = [{"Type": kind, "MetadataFetchers": [], "ImageFetchers": []}
               for kind in ("Movie", "Series", "Season", "Episode")]
    for name, kind in (("Films", "movies"), ("Series", "tvshows")):
        call("POST", f"{JELLYFIN}/Library/VirtualFolders?name={name}&collectionType={kind}&refreshLibrary=true",
             {"LibraryOptions": {"PathInfos": [{"Path": f"/media/{name}"}], "TypeOptions": offline}}, token)


def set_up_seerr(passwords):
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    login = {"username": ADMIN, "password": passwords[ADMIN]}
    # The first sign-in also tells Seerr which server to use. A retry must leave that out.
    if wait_for("Seerr", f"{SEERR}/settings/public", "mediaServerType")["mediaServerType"] != 2:
        login |= {"hostname": "jellyfin", "port": 8096, "urlBase": "", "useSsl": False,
                  "email": f"{ADMIN}@example.com", "serverType": 2}
    call("POST", f"{SEERR}/auth/jellyfin", login, opener=opener)

    token = sign_in(ADMIN, passwords[ADMIN])["AccessToken"]
    ids = [user["Id"] for user in call("GET", f"{JELLYFIN}/Users", token=token) if user["Name"] in USERS]
    call("POST", f"{SEERR}/user/import-from-jellyfin", {"jellyfinUserIds": ids}, opener=opener)
    call("POST", f"{SEERR}/settings/initialize", {}, opener=opener)


def up():
    for name in ("Films", "Series"):  # Jellyfin refuses a library whose folder is missing
        (MEDIA / name).mkdir(parents=True, exist_ok=True)
    compose("up", "-d")
    info = wait_for("Jellyfin", f"{JELLYFIN}/System/Info/Public", "StartupWizardCompleted")
    if CREDENTIALS.exists():
        passwords = json.loads(CREDENTIALS.read_text())
    elif info["StartupWizardCompleted"]:
        sys.exit("The first setup did not finish, or credentials.json is gone. Run: servers.py reset")
    else:
        passwords = {name: secrets.token_hex(4) for name in [ADMIN, *USERS]}
        set_up_jellyfin(passwords)
        # Saved last, so a setup that stopped halfway is noticed on the next run.
        with open(os.open(CREDENTIALS, os.O_CREAT | os.O_WRONLY, 0o600), "w") as file:
            json.dump(passwords, file, indent=2)

    if not wait_for("Seerr", f"{SEERR}/settings/public", "initialized")["initialized"]:
        set_up_seerr(passwords)
    print(f"Jellyfin {info['Version']}: {JELLYFIN}\nSeerr: {SEERR.removesuffix('/api/v1')}")
    print(f"Users {', '.join(USERS)}; passwords are in {CREDENTIALS}")


def reset():
    compose("down", "--volumes")
    CREDENTIALS.unlink(missing_ok=True)


if __name__ == "__main__":
    commands = {"up": up, "down": lambda: compose("down"), "reset": reset}
    if len(sys.argv) != 2 or sys.argv[1] not in commands:
        sys.exit(__doc__)
    commands[sys.argv[1]]()
