# Sample API responses

Responses recorded from the [test servers](../servers/README.md), so both apps can run their tests without a server. Tokens, secrets and addresses are placeholders, and Seerr's film descriptions are removed.

To record them again after a server upgrade:

```sh
testing/samples/record.py
```

IDs change on every recording. Tests should read them from the file, not repeat them.
