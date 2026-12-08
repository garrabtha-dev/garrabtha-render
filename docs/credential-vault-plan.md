# Moving the channel credentials into the vault (planned, not done)

Status: **not started.** Deferred on 2026-12-08 by the parent's decision: the urgency
was the leak, the leak's cause is now confirmed (a Studio session, not a stray actor),
and a credential change will not be stacked on top of a scheduled publish. It waits for
a quiet window where the vault gating question can be settled without risking a slot.

## What exists today

Four channel refresh tokens as plaintext JSON in `/downloads/.keys` (`tokw_yt.json`
ezaytekhtar and `tokw_gz.json` ganyahziyada live in `/downloads/.keys`, while
`sk_token.json` سكينة and `tok_aw.json` awelmarra live in the sandbox `/tmp`; the client
id and secret are `WID`/`WSEC` in `/downloads/.keys/wc.env`. A run reads them from disk at
start. GitHub Actions holds the same values as encrypted repo secrets (`YT_`, `GZ_`,
`AW_` prefixes) and that does not change: making the workflow read the vault would mean
passing a token through dispatch inputs, and run metadata is worse than an encrypted
secret.

## The order, each step proven before the next

1. Build the fields files with a python script in the workspace that reads each token
   file and writes `{"username": ..., "password": <refresh token>}` to `/tmp`. No value
   is printed, echoed or typed into a command line.
2. Create one vault login per channel (`garrabtha-ezaytekhtar-oauth`,
   `garrabtha-ganyahziyada-oauth`, `garrabtha-sakina-oauth`,
   `garrabtha-awelmarra-oauth`) with the refresh token in the password subfield, plus
   `garrabtha-oauth-client` for the client id and secret. The vault has no token kind,
   so login is the fit.
3. Prove a real fetch per entry with `tools vault write-file`, checking the returned path
   exists with mode 0600.
4. Prove each token works from the vault and not from the file: one known video id per
   channel through `tools/youtube_video.py --state`, showing the privacy line it answers.
5. Only then delete the four token files (`/downloads/.keys/tokw_yt.json`,
   `/downloads/.keys/tokw_gz.json`, `/tmp/sk_token.json`, `/tmp/tok_aw.json`) and the
   `WID=`/`WSEC=` lines in `wc.env`.
6. Rewrite every wake prompt that reads those files to fetch from the vault, so no wake
   points at a deleted file.
7. Run the audit again and report what moved, the four proven fetches, what was deleted
   and the audit result, with no token values in it.

## The gate to settle first

The vault's sandbox fetch (`write-file`) is the step that can come back
`sandbox_not_allowed` with an approval link, because that is the user allowing a stored
value to be copied into a sandbox file for a CLI tool. Standing access for the four
channel entries was decided (the pipeline has to run unattended at four in the morning,
and a wake that waits for a tap misses its slot), but it has not been exercised. If the
first fetch comes back gated: stop, delete nothing, and report the exact result. The
plaintext stays until all four prove out, so a gate leaves a working pipeline rather
than a broken one.
