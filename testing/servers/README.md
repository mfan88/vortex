# Test servers

Jellyfin 12.4 and Seerr 3.5.2 in Docker, kept apart from any daily server. Generate the [test clips](../clips/README.md) first.

```sh
testing/servers/servers.py up
```

The first run creates an admin, the users `tester-one` and `tester-two`, and the Films and Series libraries. Random passwords go to `credentials.json`, which stays out of the repository.

- Jellyfin: `http://localhost:18096`. Phones and TVs on the same network use this computer's IP address.
- Seerr: `http://localhost:15055`
- `servers.py down` stops both and keeps their data. `servers.py reset` deletes everything, including the passwords.

After adding clips, scan the library from the Jellyfin dashboard.

## Signing in to Seerr

`seerr_sign_in.py` signs a test user in to Seerr with only their Jellyfin session, requests a film, checks who it belongs to, and removes it again. It passed on Jellyfin 12.4 with Seerr 3.5.2, so both apps use this flow:

1. `POST /auth/jellyfin/quickconnect/initiate` on Seerr returns a code and a secret.
2. `POST /QuickConnect/Authorize?code=…` on Jellyfin approves the code with the app's own token.
3. `POST /auth/jellyfin/quickconnect/authenticate` on Seerr, with the secret, returns a session cookie.

If Quick Connect is turned off on the server, the app asks for the Jellyfin password once instead.
