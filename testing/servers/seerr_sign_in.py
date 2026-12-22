#!/usr/bin/env python3
"""Sign in to Seerr through a Jellyfin session, then request a film as that user.

Runs the same calls the apps will make, against the test servers from servers.py.
"""
import http.cookiejar
import json
import sys
import urllib.request

from servers import CREDENTIALS, JELLYFIN, SEERR, USERS, call, sign_in

FILM = 603  # TMDB id


def main():
    name = USERS[0]
    session = sign_in(name, json.loads(CREDENTIALS.read_text())[name])
    seerr = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    # 1. Seerr starts a Quick Connect sign-in and hands over the code.
    pending = call("POST", f"{SEERR}/auth/jellyfin/quickconnect/initiate", {}, opener=seerr)
    # 2. The app approves that code with the Jellyfin session it already has.
    if call("POST", f"{JELLYFIN}/QuickConnect/Authorize?code={pending['code']}", token=session["AccessToken"]) is not True:
        sys.exit("Jellyfin did not approve the code")
    # 3. Seerr sees the approval and opens its own session, kept in a cookie.
    state = call("GET", f"{SEERR}/auth/jellyfin/quickconnect/check?secret={pending['secret']}", opener=seerr)
    if not state["authenticated"]:
        sys.exit("Seerr does not see the approval")
    call("POST", f"{SEERR}/auth/jellyfin/quickconnect/authenticate", {"secret": pending["secret"]}, opener=seerr)

    me = call("GET", f"{SEERR}/auth/me", opener=seerr)
    if me["jellyfinUserId"] != session["User"]["Id"]:
        sys.exit(f"Seerr signed in the wrong user: {me['displayName']}")

    request = call("POST", f"{SEERR}/request", {"mediaType": "movie", "mediaId": FILM}, opener=seerr)
    try:
        if request["requestedBy"]["id"] != me["id"]:
            sys.exit(f"The request belongs to {request['requestedBy']['displayName']}, not {name}")
        listed = call("GET", f"{SEERR}/user/{me['id']}/requests", opener=seerr)["results"]
        if request["id"] not in [item["id"] for item in listed]:
            sys.exit("The request is missing from the user's list")
    finally:
        call("DELETE", f"{SEERR}/request/{request['id']}", opener=seerr)
    print(f"Works: Seerr signed in {name} through Quick Connect, and the request carried that user.")


main()
